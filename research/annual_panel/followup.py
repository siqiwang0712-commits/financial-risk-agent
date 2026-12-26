"""Issuer-disjoint historical request study. Never write production labels."""

import argparse
import csv
import io
import json
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import date
from decimal import Decimal
from pathlib import Path

from finrisk.recovery_policy import Estimate, Observation

from . import primary
from .primary import BORROWINGS, CAPEX, EQUITY, OCF, SALES, amount
from .review import DEBT, FCF, ROOT, resolve
from .selection import join, load

YEAR = (350, 378)
REV = "revenue_decline"
UNKNOWN = "UNKNOWN"


def sources(row, conditions):
    actions = {}
    cash = row["cash_sources"].split("|")
    if conditions[FCF] == UNKNOWN and len(cash) == 2:
        actions["CASH"] = cash
    if any(v == UNKNOWN and k != FCF for k, v in conditions.items()):
        actions["ANNUAL"] = [row["accession"], row["annual_source"]]
    return actions


def same_basis(pair, tags):
    amounts = []
    for doc in pair:
        found = {
            tag: amount(doc, tag, YEAR)
            for tag in tags
            if any(r[0] == tag for r in doc["facts"])
        }
        if not found or None in found.values() or len(set(found.values())) != 1:
            return None
        amounts.append(found)
    common = amounts[0].keys() & amounts[1].keys()
    if common:
        tag = min(common)
        return [d[tag] for d in amounts]
    return None


def balance(doc):
    assets, total, current = (
        amount(doc, k) for k in ("Assets", "Liabilities", "LiabilitiesCurrent")
    )
    equity = next(
        (
            amount(doc, tag)
            for tag in EQUITY
            if any(row[0] == tag for row in doc["facts"])
        ),
        None,
    )
    if (
        None in (assets, total, equity)
        or assets <= 0
        or total < 0
        or (current is not None and not 0 <= current <= total)
        or assets != total + equity
    ):
        return None
    # Borrowing components can overlap. Only the largest can supply a floor.
    # The optional AP exclusion is isolated as a stronger assumption.
    parts = [
        amount(doc, k) for k in BORROWINGS if any(row[0] == k for row in doc["facts"])
    ]
    if None in parts or any(not 0 <= v <= total for v in parts):
        return None
    floor = max(parts, default=Decimal(0))
    payable = amount(doc, "AccountsPayableCurrent")
    upper = total
    if (
        payable is not None
        and current is not None
        and 0 <= payable <= current
        and floor <= total - payable
    ):
        upper -= payable
    return floor / assets, total / assets, upper / assets


def annual(pair, detail):
    result = {}
    if any(doc["form"] != "10-K" for doc in pair):
        raise ValueError("Non-annual comparison")
    days = (
        date.fromisoformat(pair[1]["period"]) - date.fromisoformat(pair[0]["period"])
    ).days
    if not YEAR[0] <= days <= YEAR[1]:
        return result
    for key, tags, test in (
        (REV, SALES, lambda x, y: y - x <= -abs(x) / 10),
        ("income_to_loss", ("NetIncomeLoss", "ProfitLoss"), lambda x, y: x > 0 >= y),
        ("ocf_deterioration", (OCF,), lambda x, y: x >= 0 > y or y - x <= -abs(x) / 4),
    ):
        values = same_basis(pair, tags)
        if values and (values[0] or key == "income_to_loss"):
            result[key] = test(*values)
            if key == REV:
                detail["sales_usd"] = "|".join(format(v, "f") for v in values)
    a, b = map(balance, pair)
    if a and b:
        low, high = b[0] - a[1], b[1] - a[0]
        detail["debt_change_pp"] = f"{100 * low:.4f}|{100 * high:.4f}"
        if high < Decimal("0.0999999999"):
            result[DEBT] = False
        elif low > Decimal("0.1000000001"):
            result[DEBT] = True
        elif b[2] - a[0] < Decimal("0.0999999999"):
            detail["excluding_trade_payables"] = "FALSE"
    return result


def cash(pair, detail):
    """Verify adjacent YTD periods. No zero capex assumption."""
    periods = []
    spans = ((80, 100), (170, 195), (260, 290))
    for doc in pair:
        if doc["form"] != "10-Q":
            return {}
        starts = {s for tag, s, *_ in doc["facts"] if tag in (OCF, *CAPEX)}
        if len(starts) != 1 or None in starts:
            return {}
        days = (
            date.fromisoformat(doc["period"]) - date.fromisoformat(next(iter(starts)))
        ).days
        span = next((s for s in spans if s[0] <= days <= s[1]), None)
        if not span:
            return {}
        cashflow = amount(doc, OCF, span)
        payments = {
            amount(doc, k, span)
            for k in CAPEX
            if any(row[0] == k for row in doc["facts"])
        }
        if (
            len(starts) != 1
            or cashflow is None
            or None in payments
            or len(payments) > 1
            or any(p < 0 for p in payments)
        ):
            return {}
        periods.append(
            (starts.pop(), cashflow, next(iter(payments), None), spans.index(span) + 1)
        )
    if periods[0][0] != periods[1][0] or periods[0][3] + 1 != periods[1][3]:
        return {}
    detail["quarters"] = "|".join(str(p[3]) for p in periods)
    detail["ocf_usd"] = "|".join(format(v, "f") for _, v, _, _ in periods)
    detail["incremental_ocf_usd"] = format(periods[1][1] - periods[0][1], "f")
    detail["missing_capex"] = sum(p is None for _, _, p, _ in periods)
    signs = [
        v < p if p is not None else True if v < 0 else None for _, v, p, _ in periods
    ]
    if False in signs or signs == [True, True]:
        return {FCF: False not in signs}
    return {}


def check_assumptions(review, docs, detail):
    if review["conditional"] == "EVENT":
        expected = [row["flows"] for row in review["evidence"]]
        if "ocf_usd" not in detail:
            return "UNRESOLVED"
        for row, flows, span in zip(
            review["evidence"], expected, ((80, 100), (170, 195)), strict=True
        ):
            doc = docs[row["accession"]]
            if row["ambiguous_flow"] or row["period"] != doc["period"].replace("-", ""):
                return "CONFLICT"
            for fact in flows:
                if fact and amount(doc, fact[1], span) != Decimal(str(fact[0])):
                    return "CONFLICT"
        return (
            "INCREMENT_NEGATIVE"
            if Decimal(detail["incremental_ocf_usd"]) < 0
            else "CUMULATIVE_ONLY"
        )
    for acc, old in zip(
        (review["baseline"], review["next_annual"]),
        review["balance_sheet"],
        strict=True,
    ):
        doc = docs[acc]
        if not balance(doc) or any(
            amount(doc, tag) != Decimal(str(old[key]))
            for tag, key in (
                ("Assets", "total_assets"),
                ("Liabilities", "total_liabilities"),
            )
        ):
            return "CONFLICT"
    return "BALANCE_RECONCILED"


def assess(row, docs, review=None):
    original = dict(t.split("=") for t in row["conditions"].split("|"))
    if resolve(original) != UNKNOWN:
        raise ValueError("Expected unresolved composite")
    detail = {"cik": row["cik"], "route": review["route"] if review else "DEVELOPMENT"}
    updated = original.copy()
    observations = {}
    actions = sources(row, original)
    for action, ids in actions.items():
        pair = [docs[k] for k in ids]
        if (
            any(d["cik"] != row["cik"] or d["filed"] > "2026-09-30" for d in pair)
            or pair[0]["filed"] > pair[1]["filed"]
            or pair[0]["period"] >= pair[1]["period"]
            or pair[1]["filed"] > row["available"][:10]
            or (action == "CASH" and pair[0]["filed"] <= row["filed"])
            or (action == "ANNUAL" and pair[0]["filed"] != row["filed"])
        ):
            raise ValueError(f"Source mismatch for {row['cik']}")
        if action == "CASH":
            detail["same_day"] = pair[0]["filed"] == pair[1]["filed"]
        detail[action.lower()] = "|".join(ids)
        findings = (annual if action == "ANNUAL" else cash)(pair, detail)
        if any(
            original[k] not in (UNKNOWN, str(v).upper()) for k, v in findings.items()
        ):
            raise ValueError("Conflicting primary evidence")
        additions = {
            k: str(value).upper()
            for k, value in findings.items()
            if original[k] == UNKNOWN
        }
        updated.update(additions)
        cost = sum(d["ms"] for d in pair)
        observations[action] = Observation(
            int(bool(additions)), int(resolve(original | additions) != UNKNOWN), cost
        )
    detail["new_from_locked"] = "|".join(
        f"{k}={v}" for k, v in sorted(updated.items()) if v != original[k]
    )
    detail["conditional"] = resolve(updated)
    if review:
        if original != review["initial_conditions"]:
            raise ValueError("Unmatched prior review")
        prior = review["conditional_conditions"]
        detail["new_from_review"] = "|".join(
            f"{k}={v}"
            for k, v in sorted(updated.items())
            if prior[k] == UNKNOWN and v != UNKNOWN
        )
        if review["route"] == "CHECK_ASSUMPTIONS":
            detail["check"] = check_assumptions(review, docs, detail)
            if detail["conditional"] != review["conditional"] or detail["check"] in (
                "CONFLICT",
                "UNRESOLVED",
            ):
                detail["conditional"] = UNKNOWN
        if any(
            v != UNKNOWN and updated[k] not in (v, UNKNOWN) for k, v in prior.items()
        ):
            raise ValueError("Contradictory inference")
        detail["remaining"] = "|".join(
            k for k, v in sorted(updated.items()) if v == UNKNOWN
        )
    return (
        detail,
        observations,
        "one_adverse" if "TRUE" in original.values() else "none_adverse",
    )


def fit(paired):
    # Observe both alternatives for every development issuer. No off-policy
    # imputation of the unchosen action, no holdout feedback.
    estimates = defaultdict(Estimate)
    for _, attempts, context in paired:
        if len(attempts) != 2:
            continue
        for action, observation in attempts.items():
            key = (context, action)
            estimates[key] = estimates[key].add(observation)
    return estimates


def evaluate(rows, estimates):
    totals = {k: Counter() for k in ("ANNUAL", "CASH", "learned")}
    for detail, attempts, context in rows:
        order = sorted(attempts, key=lambda a: (-estimates[context, a].score, a))
        detail["first"] = order[0]
        detail["next"] = (
            order[1] if len(order) > 1 and not attempts[order[0]].gain else ""
        )
        for strategy, counters in totals.items():
            action = strategy if strategy in attempts else order[0]
            obs = attempts[action]
            counters.update(n=1, verified=obs.success, improved=obs.gain, ms=obs.ms)
            counters.update(until_stop_actions=1, until_stop_ms=obs.ms)
            if len(attempts) == 2:
                if not obs.gain:
                    other = next(v for k, v in attempts.items() if k != action)
                    counters.update(until_stop_actions=1, until_stop_ms=other.ms)
                counters.update(
                    paired_n=1,
                    paired_improved=obs.gain,
                    paired_verified=obs.success,
                    paired_ms=obs.ms,
                )
    return totals


def report(docs, *, ledger=None):
    reviews = {
        r["cik"]: r
        for r in json.loads((ROOT / "review.json").read_bytes())["rows"]
        if r["evidence"]
    }
    groups = {"test": [], "development": []}
    used = set()
    for row in join(load("predictions"), load("labels")):
        if row["status"] != "REQUIRES_HUMAN_REVIEW":
            continue
        review = reviews.get(row["cik"])
        item = assess(row, docs, review)
        groups["test" if review else "development"].append(item)
        for action in ("annual", "cash"):
            if action in item[0]:
                used.update(item[0][action].split("|"))
    test, dev = groups["test"], groups["development"]
    if (len(test), len(dev)) != (53, 167) or used != docs.keys():
        raise ValueError("Unexpected study population")
    if ledger is not None:
        for partition, items in groups.items():
            for d, attempts, context in items:
                for action, obs in sorted(attempts.items()):
                    ledger.append(
                        {
                            "cik": d["cik"],
                            "partition": partition,
                            "context": context,
                            "paired": len(attempts) == 2,
                            "action": action,
                            **asdict(obs),
                            "accessions": d[action.lower()],
                        }
                    )
    estimates = fit(dev)
    comparison = evaluate(test, estimates)
    rows = [d for d, _, _ in test]
    needs = [d for d in rows if d["route"] == "NEED_FACTS"]
    leads = primary.notes(docs)
    for d in needs:
        acc = reviews[d["cik"]]["next_annual"]
        lead = leads.get(acc, "")
        d["note"] = lead
        if d["conditional"] != UNKNOWN:
            d["follow_up"] = "CONFIRM_SCOPE"
            continue
        pending = set(d["remaining"].split("|"))
        d["single_gap"] = len(pending) == 1
        d["follow_up"] = {
            "CONFLICT": "RECONCILE_PAYABLES",
            "NO_DEBT_AT_CLOSE": "CONFIRM_DEBT_SCOPE",
            "EXTERNAL_ONLY": "CHECK_RELATED_PARTY_DEBT",
            "ZERO_BASE": "UNDEFINED_GROWTH",
            "PRODUCT_ONLY": "CHECK_TOTAL_REVENUE",
        }.get(
            lead,
            "MATCH_CAPEX"
            if FCF in pending
            else "MATCH_SALES"
            if REV in pending
            else "MATCH_BORROWINGS",
        )
    summary = {
        "follow_up": Counter(d["follow_up"] for d in needs),
        "filings": len(docs),
        "bytes": sum(doc["bytes"] for doc in docs.values()),
        "development": len(dev),
        "holdout": len(test),
        "attempts": sum(len(actions) for _, actions, _ in dev + test),
        "estimates": {
            f"{c}/{a}": dict(asdict(e), score=e.score)
            for (c, a), e in estimates.items()
        },
        "comparison": comparison,
        "checks": Counter(d["check"] for d in rows if "check" in d),
        "additional_conditions": sum(
            len(d["new_from_review"].split("|")) for d in needs if d["new_from_review"]
        ),
        "advanced": sum(bool(d["new_from_review"]) for d in needs),
        "targeted": Counter(d["conditional"] for d in needs),
        "remaining": Counter(
            k
            for d in needs
            if d["conditional"] == UNKNOWN
            for k in d["remaining"].split("|")
            if k
        ),
    }
    return summary, rows


def outputs(docs):
    ledger = []
    summary, rows = report(docs, ledger=ledger)
    history = io.StringIO()
    log = csv.DictWriter(history, fieldnames=list(ledger[0]), lineterminator="\n")
    log.writeheader()
    log.writerows(ledger)
    buf = io.StringIO()
    fields = [
        "cik",
        "route",
        "conditional",
        "check",
        "first",
        "next",
        "new_from_review",
        "remaining",
    ]
    writer = csv.DictWriter(
        buf,
        fieldnames=fields
        + sorted(set().union(*(r.keys() for r in rows)) - set(fields)),
        lineterminator="\n",
    )
    writer.writeheader()
    writer.writerows(rows)
    return {
        ROOT / "followup.csv": buf.getvalue(),
        ROOT / "attempts.csv": history.getvalue(),
        ROOT.parents[1] / "frontend/lib/followup.json": json.dumps(
            summary, sort_keys=True, indent=2
        )
        + "\n",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", nargs=2, type=Path, metavar=("ARCHIVES", "HTML"))
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    docs = primary.read()
    if args.sources and primary.rebuild(*args.sources, docs) != docs:
        raise SystemExit("Raw evidence mismatch")
    if args.sources:
        primary.notes(docs, args.sources[1])
    for path, content in outputs(docs).items():
        if args.write:
            path.write_text(content)
        elif content != path.read_text():
            raise SystemExit(f"Drift in {path.name}")


if __name__ == "__main__":
    main()
