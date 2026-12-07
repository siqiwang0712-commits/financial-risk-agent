"""Offline selective risk qualification. Never returns an AssuranceResult."""

import hashlib
import json
import math
from collections.abc import Sequence
from dataclasses import asdict, dataclass


def digest(value: object) -> str:
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, allow_nan=False, separators=(",", ":")
        ).encode()
    ).hexdigest()


def upper(errors: int, m: int, alpha: float) -> float | None:
    if (
        type(errors) is not int
        or type(m) is not int
        or not 0 <= errors <= m
        or not 0 < alpha < 1
    ):
        raise ValueError("invalid binomial inputs")
    if not m:
        return None
    if errors == m:
        return 1.0
    if errors == 0:
        return -math.expm1(math.log(alpha) / m)
    from scipy.special import betainccinv

    u = float(betainccinv(errors + 1, m - errors, alpha))
    if not 0 < u <= 1:
        raise ArithmeticError("unresolved upper bound")
    return u


@dataclass(frozen=True)
class Study:
    scope: str
    source: str
    policies: tuple[str, ...]  # SHA-256 of complete frozen selectors
    epsilon: float
    delta: float
    iid_attested: bool
    locked_before_sampling: bool
    development_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class Row:
    company: str
    outcome: bool
    decisions: tuple[bool | None, ...]


def calibrate(
    study: Study, rows: Sequence[Row], *, trusted_design: str, trusted_data: str
) -> dict:
    """Trusted pins come from separate pre-sampling and data-custodian records."""
    rows = tuple(rows)
    ids = [r.company for r in rows]
    data = [asdict(r) for r in rows]
    k = len(study.policies)
    if (
        not k
        or not rows
        or type(study.policies) is not tuple
        or type(study.development_ids) is not tuple
        or not study.scope.strip()
        or not study.source.strip()
        or study.iid_attested is not True
        or study.locked_before_sampling is not True
        or not 0 < study.epsilon < 1
        or not 0 < study.delta < 1
        or not 0 < study.delta / k < 1
        or len(set(study.policies)) != k
        or any(len(p) != 64 or set(p) - set("0123456789abcdef") for p in study.policies)
        or len(set(ids)) != len(ids)
        or set(ids).intersection(study.development_ids)
        or any(not isinstance(i, str) or not i.strip() or i != i.strip() for i in ids)
        or any(
            type(r.outcome) is not bool
            or type(r.decisions) is not tuple
            or len(r.decisions) != k
            or any(d is not None and type(d) is not bool for d in r.decisions)
            for r in rows
        )
        or digest(asdict(study)) != trusted_design
        or digest(data) != trusted_data
    ):
        raise ValueError("unqualified design, rows or provenance")
    scores: list[dict] = []
    for j, policy in enumerate(study.policies):
        issued = [r for r in rows if r.decisions[j] is not None]
        m = len(issued)
        x = sum(r.decisions[j] != r.outcome for r in issued)
        u = upper(x, m, study.delta / k)
        scores.append(
            {
                "policy": policy,
                "m": m,
                "errors": x,
                "coverage": m / len(rows),
                "risk": x / m if m else None,
                "upper": u,
                "passes": u is not None
                and math.nextafter(u, math.inf) <= study.epsilon,
            }
        )
    best = max((s for s in scores if s["passes"]), key=lambda s: s["m"], default=None)
    return {
        "schema": "selective-cp/1",
        "mode": "RESEARCH_ONLY",
        "design": trusted_design,
        "data": trusted_data,
        "study": asdict(study),
        "scores": scores,
        "selected": best["policy"] if best else None,
    }


def replay(
    artifact: dict,
    study: Study,
    rows: Sequence[Row],
    *,
    trusted_design: str,
    trusted_data: str,
) -> bool:
    try:
        return digest(artifact) == digest(
            calibrate(
                study, rows, trusted_design=trusted_design, trusted_data=trusted_data
            )
        )
    except (ValueError, TypeError, AttributeError, ArithmeticError):
        return False


def validate_selected(
    artifact: dict,
    study: Study,
    rows: Sequence[Row],
    holdout: Sequence[Row],
    *,
    trusted_design: str,
    trusted_data: str,
    validation_study: Study,
    validation_design: str,
    validation_data: str,
) -> dict:
    """Fresh single-policy validation. Both studies must have separate trusted records."""
    if not replay(
        artifact, study, rows, trusted_design=trusted_design, trusted_data=trusted_data
    ):
        raise ValueError("invalid selection")
    if (
        not artifact["selected"]
        or validation_study.policies != (artifact["selected"],)
        or validation_study.scope != study.scope
        or validation_study.source == study.source
        or validation_study.epsilon != study.epsilon
        or validation_study.delta != study.delta
        or not (set(study.development_ids) | {r.company for r in rows})
        <= set(validation_study.development_ids)
    ):
        raise ValueError("invalid validation boundary")
    return calibrate(
        validation_study,
        holdout,
        trusted_design=validation_design,
        trusted_data=validation_data,
    )


@dataclass(frozen=True)
class BudgetDesign:
    study: Study
    max_fee: int
    expected_budget: float
    minimum_coverage: float


def qualify_budget(
    design: BudgetDesign,
    rows: Sequence[Row],
    fees: Sequence[tuple[int, ...]],
    *,
    trusted_design: str,
    trusted_data: str,
) -> dict:
    """Simultaneous conditional risk, mean fee and population coverage constraints."""
    from dataclasses import replace

    study = design.study
    k = len(study.policies)
    rows = tuple(rows)
    fees = tuple(fees)
    data = [asdict(r) for r in rows]
    if (
        type(design.max_fee) is not int
        or not 0 < design.max_fee <= 10**12
        or not 0 <= design.expected_budget <= design.max_fee
        or not 0 < design.minimum_coverage <= 1
        or not 0 < study.delta < 1
        or len(fees) != len(rows)
        or any(
            type(f) is not tuple
            or len(f) != k
            or any(type(c) is not int or not 0 <= c <= design.max_fee for c in f)
            for f in fees
        )
        or trusted_design != digest(asdict(design))
        or trusted_data != digest([data, fees])
    ):
        raise ValueError("unqualified cost contract")
    risk_design = replace(study, delta=study.delta / 3)
    scores = calibrate(
        risk_design,
        rows,
        trusted_design=digest(asdict(risk_design)),
        trusted_data=digest(data),
    )["scores"]
    radius = math.sqrt((math.log(3 * k) - math.log(study.delta)) / (2 * len(rows)))
    for j, s in enumerate(scores):
        avg = sum(f[j] for f in fees) / len(rows)
        hi = min(design.max_fee, avg + design.max_fee * radius)
        lo = max(0.0, s["coverage"] - radius)
        s.update(
            mean_fee=avg,
            fee_upper=hi,
            coverage_lower=lo,
            passes=s["passes"]
            and hi <= design.expected_budget
            and lo >= design.minimum_coverage,
        )
    winner = max(
        (s for s in scores if s["passes"]),
        key=lambda s: (s["coverage_lower"], -s["mean_fee"]),
        default=None,
    )
    return {
        "schema": "joint/1",
        "mode": "RESEARCH_ONLY",
        "design": trusted_design,
        "data": trusted_data,
        "scores": scores,
        "selected": winner["policy"] if winner else None,
    }
