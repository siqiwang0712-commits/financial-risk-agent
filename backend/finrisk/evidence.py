from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import replace
from typing import Protocol

from .domain import Evidence, NarrativeClaim

# Version of the matching algorithm below. It is co-located with the code it
# describes so a change to the algorithm and the recorded version stay in sync.
# `orchestrator.component_versions` must reference this constant, never a copy.
VERIFIER_VERSION = "exact-page-quote:v2"

# "This number can be traced to a source location." `located` qualifies.
PROVENANCE_COVERED_STATUSES = frozenset({"located", "verified"})
# "This number may support a material conclusion." Only `verified` qualifies.
PROOF_COVERED_STATUSES = frozenset({"verified"})


class HasVerificationStatus(Protocol):
    verification_status: str


def coverage_ratio(
    refs: Iterable[HasVerificationStatus], allowed: frozenset[str]
) -> float:
    """Fraction of references whose status is in `allowed`; 0.0 when empty."""
    items = list(refs)
    if not items:
        return 0.0
    return sum(item.verification_status in allowed for item in items) / len(items)


class EvidenceVerifier:
    def verify(self, evidence: Evidence, page_texts: dict[int, str]) -> Evidence:
        source = " ".join(evidence.source_text.split())
        page = " ".join(page_texts.get(evidence.page, "").split())
        exact = bool(source) and source.casefold() in page.casefold()
        return replace(
            evidence,
            confidence=evidence.confidence if exact else min(evidence.confidence, 0.25),
            verified=exact,
            verification_status="verified" if exact else "unverified",
        )

    def verify_claims(self, claims: Iterable[NarrativeClaim], pages: dict[int, str]):
        accepted, verifications = [], []
        for claim in claims:
            ev = self.verify(claim.evidence, pages)
            if ev.verified and not claim_is_grounded(
                claim.claim, ev.source_text, pages[ev.page]
            ):
                ev = replace(
                    ev,
                    verified=False,
                    verification_status="unverified",
                    confidence=min(ev.confidence, 0.25),
                )
            claim.evidence = ev
            verifications.append(ev)
            if ev.verified:
                accepted.append(claim)
        return accepted, verifications


# Language the pipeline turns into a narrative risk signal. If a document contains
# it and extraction returns nothing, the most likely cause is a suppressed
# extraction rather than an absence of risk.
_RISK_LANGUAGE = re.compile(
    r"going concern|substantial doubt|material weakness|refinanc",
    re.IGNORECASE,
)


def has_risk_language(pages: dict[int, str]) -> bool:
    """True when the supplied page text carries language the pipeline scores as risk."""
    return any(_RISK_LANGUAGE.search(text) for text in pages.values())


# Terms too common to distinguish one claim from another.
_CLAIM_STOPWORDS = frozenset(
    {
        "that",
        "this",
        "with",
        "from",
        "have",
        "will",
        "been",
        "were",
        "they",
        "their",
        "which",
        "there",
        "these",
        "those",
        "into",
        "over",
        "such",
        "also",
        "than",
        "then",
        "when",
        "what",
        "while",
        "would",
        "could",
        "should",
        "about",
        "after",
        "before",
        "under",
        "other",
        "some",
        "more",
        "most",
        "only",
        "very",
        "each",
        "because",
        "however",
        "therefore",
        "company",
        "issuer",
        "financial",
    }
)


def _claim_terms(value: str) -> set[str]:
    return {
        token
        for token in re.findall(r"[a-z0-9]+", value.casefold())
        if len(token) >= 4 and token not in _CLAIM_STOPWORDS
    }


_NEGATION = re.compile(
    r"\b(?:no|not|never|without|neither|nor|none|remediated|resolved)\b|n['’]t\b",
    re.IGNORECASE,
)
_CONDITIONAL = re.compile(
    r"\b(?:if|unless|may(?!\s+(?:[12]\d{3}|[12]?\d|3[01])\b)|might|could|potential(?:ly)?|would)\b", re.IGNORECASE
)
_DIRECTION = re.compile(
    r"\b(?P<up>increas\w*|rose|rises?|rising|grew|growth|higher|improv\w*)\b"
    r"|\b(?P<down>decreas\w*|declin\w*|fell|fall\w*|lower|drop\w*|reduc\w*)\b",
    re.IGNORECASE,
)


def _directions(text):
    return [match.lastgroup for match in _DIRECTION.finditer(text)]


_AMOUNT = re.compile(
    r"(?<!\w)[+-]?\d[\d,]*(?:\.\d+)?(?:%|\s+(?:million|billion|thousand))?",
    re.IGNORECASE,
)
_CLAUSE = re.compile(r"(?<=[.!?;])\s+|\s+(?:but|however|whereas)\s+", re.IGNORECASE)


def qualified_risk(text: str) -> bool:
    """Negated or hypothetical disclosures need interpretation before scoring."""
    return bool(_NEGATION.search(text) or _CONDITIONAL.search(text))


def claim_is_grounded(claim_text: str, evidence_text: str, page_text: str = "") -> bool:
    """Conservatively screen a claim against its exact quote, not the entire page.

    Surrounding words can veto a clipped quote but cannot supply missing terms.
    This is a lexical safeguard, not a general entailment model.
    """
    claim, quote, page = (
        " ".join(t.casefold().split()) for t in (claim_text, evidence_text, page_text)
    )
    terms = _claim_terms(claim)
    if not terms or len(terms & _claim_terms(quote)) / len(terms) < 0.6:
        return False
    if _directions(claim) and _directions(claim) != _directions(quote):
        return False
    if not set(_AMOUNT.findall(claim)) <= set(_AMOUNT.findall(quote)):
        return False
    if any(
        bool(pattern.search(claim)) != bool(pattern.search(quote))
        for pattern in (_NEGATION, _CONDITIONAL)
    ):
        return False
    if not set(_RISK_LANGUAGE.findall(claim)) <= set(_RISK_LANGUAGE.findall(quote)):
        return False
    if _RISK_LANGUAGE.search(quote):
        if qualified_risk(quote):
            return False
        if page:
            # A provider can quote "material weakness" verbatim from "no
            # material weakness". Do not let a cropped span reverse the meaning.
            start = page.find(quote)
            if start >= 0:
                before = _CLAUSE.split(page[:start])[-1]
                after = _CLAUSE.split(page[start + len(quote) :], maxsplit=1)[0]
                if qualified_risk(before) or qualified_risk(after):
                    return False
                if page.find(quote, start + len(quote)) >= 0:
                    # Ambiguous short quotations cannot identify which mention was cited.
                    return False
    return True
