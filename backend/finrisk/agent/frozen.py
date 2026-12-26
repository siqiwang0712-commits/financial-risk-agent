"""Material needed to recompute an assessment without invoking a provider."""

from dataclasses import asdict
from math import isfinite

from ..domain import Evidence, NarrativeClaim
from ..evidence import EvidenceVerifier

VERSION = "verified-claims/v1"


def freeze(claims, verifications, failed, cost):
    # Retain the confidence denominator, never ungrounded prose or provider errors.
    return {
        "version": VERSION,
        "failed": failed,
        "accepted": [asdict(c) for c in claims],
        "rejected": len(verifications) - len(claims),
        "estimated_cost_usd": cost,
    }


def restore(packet, pages):
    if (
        packet["version"] != VERSION
        or type(packet["failed"]) is not bool
        or type(packet["rejected"]) is not int
        or not 0 <= packet["rejected"] <= 10000
        or not isinstance(packet["accepted"], list)
        or type(packet["estimated_cost_usd"]) not in (float, int)
        or not isfinite(packet["estimated_cost_usd"])
        or packet["estimated_cost_usd"] < 0
    ):
        raise ValueError("Invalid frozen disclosure record")
    claims = [
        NarrativeClaim(
            **{
                **c,
                "evidence": Evidence(**c["evidence"]),
                "qualifiers": tuple(c["qualifiers"]),
                "required_evidence_types": tuple(c["required_evidence_types"]),
            }
        )
        for c in packet["accepted"]
    ]
    admitted, refs = EvidenceVerifier().verify_claims(claims, pages)
    if len(admitted) != len(claims) or (packet["failed"] and claims):
        raise ValueError("Frozen disclosure evidence mismatch")
    # Rejections affect confidence only. Their content is intentionally discarded.
    refs.extend([Evidence("", 0, "")] * packet["rejected"])
    return admitted, refs, packet["failed"]
