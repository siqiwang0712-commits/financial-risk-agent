"""Read-only numerical and certificate replay. Requires the research extra."""

import json
from math import isclose
from pathlib import Path
from tempfile import TemporaryDirectory

from finrisk.assurance import verify_decision_certificate

from research.finriskbench.bench import CORPUS, REFERENCE, build, score, sha
from research.finriskbench.slices import slices

from .cases import generate
from .run import e6, e7, e8, simulation

HERE = Path(__file__).parent


def same(a, b):
    if isinstance(a, dict):
        return (
            isinstance(b, dict)
            and a.keys() == b.keys()
            and all(same(a[k], b[k]) for k in a)
        )
    if isinstance(a, list):
        return (
            isinstance(b, (tuple, list))
            and len(a) == len(b)
            and all(same(x, y) for x, y in zip(a, b, strict=True))
        )
    if type(a) is float:
        return isclose(a, b, rel_tol=1e-12, abs_tol=1e-14)
    return type(a) is type(b) and a == b


def main():
    expected = json.loads((HERE / "results.json").read_bytes())
    for key, fn in [("E6", e6), ("E7", e7), ("E8", e8), ("simulation", simulation)]:
        if not same(expected[key], fn()):
            raise ValueError(f"{key} reproducibility mismatch")
    base = HERE.parent / "finriskbench"
    manifest = json.loads((base / "manifest.json").read_bytes())
    if manifest["sources"] != {p.name: sha(p) for p in (CORPUS, REFERENCE)}:
        raise ValueError("input drift")
    _, answers, reference = build()
    if score(answers, reference) != manifest["baseline"] or slices() != json.loads(
        (base / "slices.json").read_bytes()
    ):
        raise ValueError("scoring drift")
    with TemporaryDirectory() as tmp:
        generate(Path(tmp))
        for p in Path(tmp).glob("*.json"):
            stored = json.loads((HERE / "cases" / p.name).read_bytes())
            fresh = json.loads(p.read_bytes())
            for item in (stored, fresh):
                cert = item["certificate"]
                if not verify_decision_certificate(cert):
                    raise ValueError("invalid certificate")
                for k in ("created_at", "bundle_id"):
                    cert.pop(k)
            if stored != fresh:
                raise ValueError(f"{p.name} replay mismatch")
    print("Preview replay passed. No external validation.")


if __name__ == "__main__":
    main()
