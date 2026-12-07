"""Out-of-band registry for an observational sidecar. No production keys shipped."""

import hmac
import re
from dataclasses import asdict, dataclass
from datetime import datetime

from .risk_control import BudgetDesign, Row, digest, qualify_budget


@dataclass(frozen=True)
class Record:
    model: str
    prompt: str
    selector_code: str
    acquisition: str
    verification: str
    stopping: str
    label_source: str
    sampling: str
    cost_unit: str
    frozen: str
    start: str
    end: str
    expires: str
    design_hash: str
    data_hash: str
    schema: str = "shadow/1"

    def selector(self):
        return digest(
            [
                self.model,
                self.prompt,
                self.selector_code,
                self.acquisition,
                self.verification,
                self.stopping,
            ]
        )


@dataclass(frozen=True)
class Registry:
    record: Record
    mac: str


def inspect_shadow(
    registry: Registry | None,
    key: bytes,
    design: BudgetDesign,
    rows: tuple[Row, ...],
    fees: tuple[tuple[int, ...], ...],
    *,
    now: datetime,
    scope: str,
    selector: str,
    applicable: bool,
    spent: int,
    revoked: frozenset[str] = frozenset(),
):
    """Registry and secret are loaded by the operator, outside the submitted packet."""
    invalid = {"mode": "SHADOW_MODE", "status": "UNCALIBRATED", "eligible": False}
    if registry is None:
        return invalid
    try:
        r = registry.record
        s = design.study
        dates = [
            datetime.fromisoformat(x) for x in (r.frozen, r.start, r.end, r.expires)
        ]
        companies = [*s.development_ids, *(row.company for row in rows)]
        if (
            len(key) < 32
            or digest(asdict(r)) in revoked
            or selector in revoked
            or r.schema != "shadow/1"
            or not all(v.strip() for v in asdict(r).values())
            or not hmac.compare_digest(
                registry.mac,
                hmac.digest(key, digest(asdict(r)).encode(), "sha256").hex(),
            )
            or not all(d.tzinfo for d in dates)
            or not dates[0] < dates[1] <= dates[2] < now < dates[3]
            or any(not re.fullmatch("[0-9]{10}", c) or int(c) == 0 for c in companies)
            or len(companies) != len(set(companies))
            or applicable is not True
            or scope != s.scope
            or r.selector() != selector
            or s.policies != (selector,)
            or type(spent) is not int
            or not 0 <= spent <= design.max_fee
        ):
            return invalid
        artifact = qualify_budget(
            design, rows, fees, trusted_design=r.design_hash, trusted_data=r.data_hash
        )
        return {
            "mode": "SHADOW_MODE",
            "status": "REPLAYED",
            "selector": selector,
            "expires": r.expires,
            "data": r.data_hash,
            "design": r.design_hash,
            "authority": False,
            "eligible": artifact["selected"] == selector,
            "registry": digest(asdict(r)),
            "artifact": artifact,
            "scope": scope,
            "spent": spent,
        }
    except (ValueError, TypeError, AttributeError, ArithmeticError, ImportError):
        return invalid


def observe(pipeline, assessment, *, trace, active, qualification=None):
    """Run the real decision first. Keep diagnostics outside the signed payload."""
    formal = pipeline.decide(assessment)
    side = {"mode": "SHADOW_MODE", "status": "UNCALIBRATED", "eligible": False}
    if qualification is not None:
        side = inspect_shadow(**qualification, spent=sum(step["fee"] for step in trace))
    return formal, {
        **side,
        "formal": formal["final_decision"],
        "policy": formal["assurance"]["policy_hash"],
        "proposal": formal["proposed_decision"],
        "actions": trace,
        "active": sorted(active),
        "spent": sum(step["fee"] for step in trace),
        "authority": False,
    }
