"""Re-open the frozen disagreement set, without training or rewriting any label."""

import argparse
import csv
import io
import json
from collections import Counter, defaultdict
from pathlib import Path

from finrisk.sec_bulk import build_deterioration_labels

from .extract import ROOT, digest, records
from .selection import MODELS, join, load

ARCHIVES = {
    name: sha
    for name, sha in json.loads((ROOT / "sources.json").read_bytes()).items()
    if "2024q3.zip" <= name <= "2026q3.zip"
}
HORIZON = "2026-09-30T23:59:59Z"
FCF = "two_period_negative_fcf"
DEBT = "debt_to_assets_increase"


def cohort():
    rows = list(join(load("predictions"), load("labels")))
    left, right = [
        {r["cik"] for r in sorted(rows, key=lambda r: -float(r[key]))[:165]}
        for key in MODELS
    ]
    selected = {
        r["cik"]: (r, "trees" if r["cik"] in left else "logistic")
        for r in rows
        if not r["y"] and r["cik"] in left ^ right
    }
    if len(rows) != 823 or len(selected) != 130:
        raise ValueError("Unexpected study population")
    return selected


def material(folder):
    """Read the original SEC archives in chronology, retaining only selected issuers."""
    panel = defaultdict(list)
    issuers = cohort().keys()
    for name, sha in ARCHIVES.items():
        path = folder / name
        if digest(path) != sha:
            raise ValueError(f"Archive mismatch: {name}")
        for r in records(path, issuers=issuers):
            panel[r["ticker"]].append(r)
    return panel


def signed_flow(row):
    """A negative operating flow suffices if capex is a nonnegative payment."""
    ocf, capex = row["flows"]
    if row["ambiguous_flow"] or not ocf:
        return None
    if capex:
        if capex[2] != ocf[2] or capex[0] < 0:
            return None
        return ocf[0] - capex[0] < 0
    return True if ocf[0] < 0 else None


def resolve(conditions):
    values = list(conditions.values())
    if len(values) != 5 or set(values) - {"TRUE", "FALSE", "UNKNOWN"}:
        raise ValueError("Malformed endpoint")
    if values.count("TRUE") >= 2:
        return "EVENT"
    if values.count("FALSE") >= 4:
        return "NON_EVENT"
    return "UNKNOWN"


def sensitivity(conditions, flows, before, after):
    """Separate inference with explicit additional sign and balance assumptions."""
    result = conditions.copy()
    if result[FCF] == "UNKNOWN" and len(flows) == 2:
        signs = [signed_flow(r) for r in flows]
        if False in signs:
            result[FCF] = "FALSE"
        elif signs == [True, True]:
            result[FCF] = "TRUE"
    # 0 <= carrying debt <= total liabilities. Only use this cap when it
    # establishes a result for every admissible amount. Strict boundary.
    if result[DEBT] == "UNKNOWN":
        a, b = before.get("total_assets"), after.get("total_assets")
        d0, d1 = before.get("total_debt"), after.get("total_debt")
        l0, l1 = before.get("total_liabilities"), after.get("total_liabilities")
        if (
            a
            and b
            and min(a, b) > 0
            and l0 is not None
            and l1 is not None
            and 0 <= (d0 or 0) <= l0
            and 0 <= (d1 or 0) <= l1
        ):
            if (d1 if d1 is not None else l1) / b - (d0 or 0) / a < 0.1 - 1e-10:
                result[DEBT] = "FALSE"
            elif (d1 or 0) / b - (d0 if d0 is not None else l0) / a > 0.1 + 1e-10:
                result[DEBT] = "TRUE"
    return result


def review_one(raw, filings):
    filings = sorted(
        filings, key=lambda r: (r["source_available_time"], r["accession"])
    )
    filings = [dict(r, source_hash=ARCHIVES[r["archive"]]) for r in filings]
    by_id = {r["accession"]: r for r in filings}
    if len(by_id) != len(filings) or any(
        r["ticker"] != raw["cik"] or r["source_available_time"] > HORIZON
        for r in filings
    ):
        raise ValueError("Duplicate, future or misassigned source")
    now = by_id[raw["accession"]]
    annuals = [r for r in filings if "facts" in r]
    obs = build_deterioration_labels([now], filings, annuals, HORIZON)[0]
    conditions = obs.get("condition_statuses", {})
    sources = obs.get("fcf_outcome_sources", [])
    if (
        raw["filed"] != now["filing_date"]
        or raw["status"] != obs["label_status"]
        or raw["annual_source"] != obs.get("outcome_source_observation", "")
        or raw["available"] != obs.get("outcome_available_at", "")
        or raw["conditions"]
        != "|".join(f"{k}={v}" for k, v in sorted(conditions.items()))
        or raw["cash_sources"] != "|".join(sources)
        or obs["financial_deterioration_12m"] is not None
    ):
        raise ValueError(f"Locked label mismatch for {raw['cik']}")
    next_year = next(
        (r for r in annuals if r["fiscal_year"] == now["fiscal_year"] + 1), None
    )
    result = {
        "cik": raw["cik"],
        "baseline": raw["accession"],
        "filed": raw["filed"],
        "window_end": now["outcome_window_end"],
        "original": raw["status"],
        "next_annual": next_year["accession"] if next_year else "",
        "available": next_year["source_available_time"] if next_year else "",
        "route": "",
        "conditional": "UNKNOWN",
        "remaining": "",
        "evidence": [],
    }
    if not conditions:
        result["route"] = (
            "NO_NEXT_FY_IN_ARCHIVE"
            if not next_year
            else "LATE"
            if result["available"] > result["window_end"]
            else "CHECK_TIMING"
        )
        return result
    flows = [by_id[acc] for acc in sources]
    new = sensitivity(conditions, flows, now["facts"], next_year["facts"])
    result["conditional"] = resolve(new)
    result["route"] = (
        "CHECK_ASSUMPTIONS" if result["conditional"] != "UNKNOWN" else "NEED_FACTS"
    )
    result["remaining"] = "|".join(sorted(k for k, v in new.items() if v == "UNKNOWN"))
    result["initial_conditions"] = conditions
    result["conditional_conditions"] = new
    result["evidence"] = [
        {k: r[k] for k in ("accession", "archive", "period", "flows", "ambiguous_flow")}
        for r in flows
    ]
    result["balance_sheet"] = [
        {
            k: r["facts"].get(k)
            for k in ("total_assets", "total_debt", "total_liabilities")
        }
        for r in (now, next_year)
    ]
    return result


def report(panel):
    # Scores and list membership never enter adjudication.
    rows = [
        {**review_one(raw, panel[cik]), "side": side}
        for cik, (raw, side) in cohort().items()
    ]
    counts = {
        s: Counter(r["conditional"] for r in rows if r["side"] == s)
        for s in ("trees", "logistic")
    }
    difference = 16 - 18 + counts["trees"]["EVENT"] - counts["logistic"]["EVENT"]
    summary = {
        "scope": "POST_HOC_SIGN_AND_LIABILITY_BOUNDS",
        "n": len(rows),
        "routes": dict(Counter(r["route"] for r in rows)),
        "conditional": counts,
        "original_bounds": [-65, 65],
        "conditional_bounds": [
            difference - counts["logistic"]["UNKNOWN"],
            difference + counts["trees"]["UNKNOWN"],
        ],
    }
    return {"summary": summary, "archives": ARCHIVES, "rows": rows}


def outputs(data):
    buf = io.StringIO()
    keys = [
        "cik",
        "baseline",
        "filed",
        "window_end",
        "original",
        "next_annual",
        "available",
        "route",
        "conditional",
        "remaining",
        "side",
    ]
    writer = csv.DictWriter(
        buf, fieldnames=keys, extrasaction="ignore", lineterminator="\n"
    )
    writer.writeheader()
    writer.writerows(data["rows"])
    return {
        ROOT / "review.json": json.dumps(
            data, indent=2, sort_keys=True, allow_nan=False
        )
        + "\n",
        ROOT / "review.csv": buf.getvalue(),
        ROOT.parents[1] / "frontend/lib/review.json": json.dumps(
            data["summary"], indent=2, sort_keys=True
        )
        + "\n",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    data = report(material(args.archives))
    for path, text in outputs(data).items():
        if args.write:
            path.write_text(text)
        elif text != path.read_text():
            raise SystemExit(f"Drift in {path.name}")
    print(json.dumps(data["summary"], indent=2))
