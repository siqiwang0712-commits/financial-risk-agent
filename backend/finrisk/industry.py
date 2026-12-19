"""Outcome-blind annual peer ranks. This is a development applicability check."""

import hashlib
import json
from datetime import date
from functools import cache
from pathlib import Path
from statistics import median

from .assurance.shift import ReferenceProfile
from .e4_core import sic_stratum

ARTIFACT = Path(__file__).with_name("industry_2024.json")
SOURCE_HASH = "62e2d3cc1c8fe6152ad6ea1aabd2a4a85863411368effb6aa8769d31ff599801"
ARTIFACT_HASH = "9440471b3793a2d9ece78b0ef0e8d16c1aaa5b2dc10baf078ee4e749883c3b10"
FEATURES = {
    "current_ratio": "current_liabilities",
    "quick_ratio": "current_liabilities",
    "operating_margin": "revenue",
    "cfo_to_net_income": "net_income",
}
CUTOFF = date(2025, 6, 30)
MINIMUM = 80


@cache
def _groups():
    data = ARTIFACT.read_bytes()
    if hashlib.sha256(data).hexdigest() != ARTIFACT_HASH:
        raise ValueError("Peer artifact identity mismatch")
    return json.loads(data)


def peers(context, rows, entity):
    """Use the same SIC divisions as E4. No global fallback or self-inclusion."""
    sector = sic_stratum(context["sic"])
    details = {
        "sector": sector,
        "as_of": str(CUTOFF),
        "scope": "DEVELOPMENT_REFERENCE_ONLY",
        "artifact": ARTIFACT_HASH,
        "metrics": {},
    }
    if not CUTOFF < date.fromisoformat(context["filed"]) <= date(2027, 6, 30):
        return None, {**details, "reason": "DATE"}
    pool = [r for r in _groups().get(sector, ()) if r[0] != int(context["cik"])]
    details["issuers"] = len(pool)
    bounds = {}
    for i, key in enumerate(FEATURES, 1):
        xs = sorted(r[i] for r in pool if r[i] is not None)
        if len(xs) < MINIMUM:
            continue
        # Two-sided rank envelope, 5% split across both tails and four ratios.
        # Always reject extrapolation beyond the historical extrema.
        tail = max(0, int((len(xs) + 1) * 0.05 / (2 * len(FEATURES))) - 1)
        bounds[key] = xs[tail], xs[-tail - 1]
        v = next(
            (q["value"] for q in rows if q["metric"] == key and q["basis"] == "exact"),
            None,
        )
        rank = (
            None if v is None else sum((x < v) + 0.5 * (x == v) for x in xs) / len(xs)
        )
        details["metrics"][key] = {
            "n": len(xs),
            "median": median(xs),
            "rank": rank,
            "bounds": list(bounds[key]),
        }
    if len(bounds) != len(FEATURES):
        return None, {**details, "reason": "SMALL_GROUP"}
    return ReferenceProfile(
        name="SEC FY2024 / " + sector,
        version="sic-v1-" + ARTIFACT_HASH[:12],
        scope=details["scope"],
        source_cohort_identity=SOURCE_HASH,
        artifact_hash=ARTIFACT_HASH,
        allowed_sectors=(entity,),
        required_features=tuple(FEATURES),
        feature_bounds=bounds,
    ), details
