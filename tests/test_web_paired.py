"""Cross-check the browser planner against the exact Python SDK."""

import json
import shutil
import subprocess
from fractions import Fraction
from itertools import product
from pathlib import Path

import pytest
from finrisk.assurance.sdk import robust_pair

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(
    not shutil.which("node"), reason="Node required for browser comparison"
)
def test_browser_paired_frontier():
    points = [
        [p, l, u, e, q, a, b, budget]
        for p in (0, 1, 10, 20, 33, 49)
        for u in sorted({0, p // 5, p // 2, p})
        for l in sorted({0, u // 2, u})
        for e, q, (a, b, budget) in product(
            (0, 1, 10, 20, 49, 50),
            (0, 1, 50, 70, 99, 100),
            ((1, 2, 1.8), (6, 1, 0), (2, 2, 5)),
        )
    ]
    script = """
        import {paired} from './lib/paired.mjs';
        import {readFileSync} from 'node:fs';
        console.log(JSON.stringify(JSON.parse(readFileSync(0,'utf8')).map(v=>paired(...v))));
    """
    output = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=ROOT / "frontend",
        input=json.dumps(points),
        text=True,
        capture_output=True,
        check=True,
        timeout=30,
    )
    for point, result in zip(points, json.loads(output.stdout), strict=True):
        p, l, u, e, q, a, b, budget = point
        params = [Fraction(i, 100) for i in (p, l, u, e)]
        expected = robust_pair(*params, Fraction(q, 100), (a, b))
        if expected is None:
            assert result["cost"] is None, point
        else:
            for name, value in zip(("cost", "x", "z"), expected, strict=True):
                assert result[name] == pytest.approx(float(value), abs=1e-12), point
        # A small feasible target identifies the linear resource use per unit coverage.
        tiny = Fraction(1, 10000)
        probe = robust_pair(*params, tiny, (a, b))
        if probe is None:
            assert result["max"] == result["ceiling"] == 0
        else:
            fee, x, z = probe
            ceiling = tiny / (x + z)
            maximum = min(ceiling, Fraction(str(budget)) * tiny / fee)
            assert result["ceiling"] == pytest.approx(float(ceiling), abs=1e-12)
            assert result["max"] == pytest.approx(float(maximum), abs=1e-12)
