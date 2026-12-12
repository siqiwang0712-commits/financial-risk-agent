"""Request-scoped public annual review. No workspace principal or stored result."""

import json
import re
from dataclasses import asdict

from .acquire import SelectionError, annual
from .agent import FinancialRiskAgent
from .enterprise.decision_bundle import DecisionBundle, verify_decision_bundle
from .llm import StructuredLLMProvider
from .metrics import calculate_metrics
from .workspace import Excerpts

PROVIDERS = {
    "openai": ("gpt-4.1-mini", "https://api.openai.com/v1/chat/completions"),
    "deepseek": ("deepseek-flash", "https://api.deepseek.com/chat/completions"),
}


class DisclosureProvider(StructuredLLMProvider):
    PROMPT_VERSION = "annual-disclosures-v1"

    def __init__(self, service, key):
        if service not in PROVIDERS or not re.fullmatch(
            r"sk-[a-zA-Z0-9_-]{20,300}", key
        ):
            raise SelectionError("Check the selected provider and API key.")
        model, endpoint = PROVIDERS[service]
        super().__init__(
            api_key=key,
            model=model,
            endpoint=endpoint,
            max_tokens=2200,
            max_retries=0,
            max_input_chars=24000,
        )
        self.http_timeout = 55

    def _payload(self, pages, document, year):
        body = super()._payload(pages, document, year)
        body["messages"][0]["content"] += (
            " Return JSON with at most five distinct claims. Prioritize specific causes of changes in margins, liquidity, refinancing, debt maturities, audit findings and accounting changes. "
            "Include management's mitigating evidence. Retain conditions and negations. Use short verbatim clauses for claims and exact quotes of 10-50 words. Never issue a recommendation."
        )
        if self.model == "deepseek-flash":
            body["thinking"] = {"type": "disabled"}
            body["response_format"] = {"type": "json_object"}
            body["messages"][0]["content"] += (
                " Output JSON matching this schema: "
                + json.dumps(self.SCHEMA["schema"])
            )
        else:
            body["store"] = False
        return body


TOPICS = {
    "Going concern": r"substantial doubt|going concern",
    "Internal controls": r"material weakness",
    "Liquidity": r"liquidity and capital resources|liquidity management",
    "Financing": r"commercial paper|debt maturities|credit facilit|covenants",
    "Operations": r"gross margin (?:decreased|increased)|operating income (?:decreased|increased)|results of operations",
    "Cash flow": r"cash (?:provided by|used in) operating activities|capital expenditures",
    "Accounting": r"recent accounting pronouncements|changes in accounting|critical accounting estimates",
    "Risk": r"risk factors",
    "Audit": r"critical audit matters|opinion on the financial statements",
}


def excerpts(pages):
    selected = {}
    quotes = []
    for topic, pattern in TOPICS.items():
        best = None
        for n, block in pages.items():
            for m in re.finditer(pattern, block, re.IGNORECASE):
                start = m.start()
                snippet = block[max(0, start - 360) : start + 1750]
                score = len(
                    re.findall(
                        r"\b(?:million|billion|due to|believes|increased|decreased|outstanding|expects|maturities)\b",
                        snippet,
                        re.IGNORECASE,
                    )
                )
                candidate = (score, n, start)
                if best is None or candidate > best:
                    best = candidate
        if best is not None:
            _, n, start = best
            block = pages[n]
            selected[n] = block
            left = block.rfind(". ", max(0, start - 150), start)
            right = block.find(". ", start + 65, start + 480)
            if right > 0:
                quotes.append(
                    {
                        "topic": topic,
                        "page": n,
                        "text": block[left + 2 if left >= 0 else start : right + 1],
                    }
                )
        if len(selected) == 4:
            break
    return dict(sorted(selected.items())), quotes


class Review(Excerpts):
    def __init__(self, provider, progress):
        super().__init__(provider)
        self.progress = progress
        self.claims = []

    def extract(self, pages, document, year):
        self.progress("Reviewing company disclosures")
        try:
            self.claims = self.provider.extract(pages, document, year)
            self.status = "excerpts reviewed"
            return self.claims
        except Exception as exc:  # noqa: BLE001 - no provider payload leaves the adapter
            cause = exc.__cause__ or exc
            self.status = {
                401: "invalid credential",
                402: "insufficient balance",
                403: "access denied",
                429: "quota or rate limit",
                404: "model unavailable",
            }.get(
                getattr(cause, "code", None),
                "timeout"
                if isinstance(cause, TimeoutError)
                else "provider unavailable or invalid output",
            )
            raise RuntimeError(self.status) from None
        finally:
            self.progress("Checking supporting evidence")


def overview(current, previous, metrics, old):
    rows = []
    for key in (
        "revenue",
        "net_income",
        "operating_cash_flow",
        "capital_expenditure",
        "free_cash_flow",
        "current_assets",
        "current_liabilities",
        "working_capital",
        "total_debt",
        "current_ratio",
        "debt_to_assets",
        "gross_margin",
        "operating_margin",
        "net_margin",
        "receivable_days",
        "inventory_days",
    ):
        a, b = (
            (metrics[key]["value"], old[key].value)
            if key in metrics
            else (current.get(key), (previous or {}).get(key))
        )
        # With two filings only the current period has an opening balance.
        # A prior closing-balance proxy would create a spurious change in days.
        if key.endswith("_days"):
            b = None
        if a is None:
            continue
        unit = (
            "pp"
            if key.endswith("_margin") or key == "debt_to_assets"
            else "x"
            if key == "current_ratio"
            else "days"
            if key.endswith("days")
            else "USD m"
        )
        scale = 100 if unit == "pp" else 1e-6 if unit == "USD m" else 1

        def fmt(x, delta=False, unit=unit, scale=scale):
            if x is None:
                return "—"
            suffix = ("%" if not delta else " pp") if unit == "pp" else " " + unit
            return (
                f"{x * scale:+,.2f}" + suffix if delta else f"{x * scale:,.2f}" + suffix
            )

        rows.append(
            [
                key.replace("_", " ").capitalize(),
                fmt(a),
                fmt(b),
                fmt(a - b if b is not None else None, True),
            ]
        )
    return rows


def findings(a, old=None):
    m = {k: v["value"] for k, v in a["metrics"].items()}
    lines = []
    ratio = m["current_ratio"]
    if ratio is not None:
        lines.append(
            f"Current assets covered {ratio:.2f}x current liabilities. "
            + (
                "Check near-term maturities against available credit and collections."
                if ratio < 1
                else f"Working capital was USD {m['working_capital'] / 1e6:,.1f} million."
            )
        )
    if old:
        for key, label, scale, unit in (
            ("current_ratio", "Current ratio", 1, "x"),
            ("operating_margin", "Operating margin", 100, "%"),
            ("debt_to_assets", "Debt as a share of assets", 100, "%"),
        ):
            before, after = old[key].value, m[key]
            if before is None or after is None:
                continue
            left, right = f"{before * scale:.2f}", f"{after * scale:.2f}"
            if left == right:
                lines.append(f"{label} held near {right}{unit}.")
            else:
                verb = "rose" if after > before else "fell"
                lines.append(f"{label} {verb} from {left}{unit} to {right}{unit}.")
    fcf = m["free_cash_flow"]
    if fcf is not None:
        lines.append(
            (
                "Operating cash flow covered capital spending with "
                if fcf >= 0
                else "Capital spending exceeded operating cash flow by "
            )
            + f"USD {abs(fcf) / 1e6:,.1f} million"
            + (" left over." if fcf >= 0 else ". Review financing needs.")
        )
    if m["cfo_to_net_income"] is not None:
        lines.append(
            f"Operating cash flow was {m['cfo_to_net_income']:.2f}x net income."
        )
    for k in ("revenue", "net_income", "operating_cash_flow", "total_debt"):
        v = m.get(k + "_growth")
        if v is not None:
            lines.append(
                f"{k.replace('_', ' ').capitalize()} changed {v:+.1%} year over year."
            )
    return lines or [
        "Insufficient comparable data. Check the issuer's original statements."
    ]


def analyze(client, company, year=None, provider=None, progress=lambda _: None):
    progress("Retrieving financial statements")
    name, y, current, prior, refs, f, pages = annual(
        client, company, year, progress=progress
    )
    selected, quotes = excerpts(pages)
    review = Review(provider, progress)
    progress("Calculating financial indicators")
    agent = FinancialRiskAgent(provider=review)
    state = agent.run(
        name,
        y,
        current,
        prior,
        selected if provider else {},
        f["url"],
        f["entity_type"],
        refs,
    )
    if not state.decision_bundle or not verify_decision_bundle(
        DecisionBundle(**state.decision_bundle), agent.pipeline.assurance.policy
    ):
        raise SelectionError("The decision record could not be verified.")
    a = state.assessment
    f.update(
        narrative=review.status,
        model=review.model_id,
        requests=len(review.call_logs),
        reported_tokens=sum(x.input_tokens + x.output_tokens for x in review.call_logs)
        or None,
    )
    core = [v for k, v in a["metrics"].items() if not k.endswith("_growth")]
    old = calculate_metrics(prior or {}, y - 1)
    progress("Preparing the report")
    return {
        "id": state.decision_bundle["bundle_id"],
        "assessment": a,
        "certificate": state.decision_bundle,
        "filing": f,
        "inputs": state.analysis_snapshot["frozen_input"],
        "overview": overview(current, prior, a["metrics"], old),
        "management": {
            "findings": findings(a, old if prior else None),
            "coverage": sum(x["value"] is not None for x in core),
            "total": len(core),
        },
        "excerpts": quotes,
        "disclosures": [
            asdict(c)
            for c in review.claims
            if c.evidence.verified
            and c.evidence.source_text in selected.get(c.evidence.page, "")
        ],
    }
