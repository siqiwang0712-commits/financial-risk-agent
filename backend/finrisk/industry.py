"""Outcome-blind annual peer ranks. This is a development applicability check."""

import gzip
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
PEER_HASH = "710b8f4edf1cc6d6f3d664e5bafc0975e7e092789066868ef26def61b522acdc"
PANEL_HASH = "843e06de4f1eb3cc7aea1cfec31c76842a5c74007182ea365f6df5b2afdf9b8b"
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


@cache
def packed(name, sha256):
    data = Path(__file__).with_name(name + ".json.gz").read_bytes()
    if hashlib.sha256(data).hexdigest() != sha256:
        raise ValueError("Reference artifact identity mismatch")
    return json.loads(gzip.decompress(data))


def distribution(xs, v):
    return {
        "n": len(xs),
        "median": median(xs),
        "rank": None
        if v is None
        else sum((x < v) + 0.5 * (x == v) for x in xs) / len(xs),
    }


def peers(context, rows, entity, *, legacy=False):
    """Use the same SIC divisions as E4. No global fallback or self-inclusion."""
    sector = sic_stratum(context["sic"])
    artifact = ARTIFACT_HASH if legacy else PEER_HASH
    details = {
        "sector": sector,
        "as_of": str(CUTOFF),
        "scope": "DEVELOPMENT_REFERENCE_ONLY",
        "artifact": artifact,
        "metrics": {},
    }
    if not CUTOFF < date.fromisoformat(context["filed"]) <= date(2027, 6, 30):
        return None, {**details, "reason": "DATE"}
    groups = _groups() if legacy else packed("peers", artifact)
    pool = [r for r in groups.get(sector, ()) if r[0] != int(context["cik"])]
    details["issuers"] = len(pool)
    bounds = {}
    for i, key in enumerate(FEATURES, 1):
        xs = sorted(r[i] for r in pool if r[i] is not None)
        if len(xs) < (MINIMUM if legacy else 10):
            continue
        # Two-sided rank envelope, 5% split across both tails and four ratios.
        # Always reject extrapolation beyond the historical extrema.
        tail = max(0, int((len(xs) + 1) * 0.05 / (2 * len(FEATURES))) - 1)
        if len(xs) >= MINIMUM:
            bounds[key] = xs[tail], xs[-tail - 1]
        v = next(
            (q["value"] for q in rows if q["metric"] == key and q["basis"] == "exact"),
            None,
        )
        details["metrics"][key] = {
            **distribution(xs, v),
            "bounds": list(bounds[key]) if key in bounds else None,
        }
    if len(bounds) != len(FEATURES):
        return None, {**details, "reason": "SMALL_GROUP"}
    return ReferenceProfile(
        name=("SEC FY2024 / " if legacy else "SEC 2022–25 / ") + sector,
        version=("sic-v1-" if legacy else "sic-v2-") + artifact[:12],
        scope=details["scope"],
        source_cohort_identity=SOURCE_HASH if legacy else PANEL_HASH,
        artifact_hash=artifact,
        allowed_sectors=(entity,),
        required_features=tuple(FEATURES),
        feature_bounds=bounds,
    ), details
