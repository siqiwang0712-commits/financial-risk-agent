"""Run from repository root with python -m research.v050.run."""

import hashlib
import itertools
import json
import random
from pathlib import Path

import numpy as np
from finrisk.assurance.acquisition import METHODS, AcquisitionPlanner, World
from finrisk.assurance.evidence_graph import EvidenceGraph, Node
from finrisk.assurance.risk_control import upper
from scipy.stats import beta

from .occupancy import value

HERE = Path(__file__).parent


def e6():
    nodes = tuple(
        Node(str(i), "raw", "SEC", "filing", "2025-01-01T00:00:00Z", "1")
        for i in range(4)
    )
    g = EvidenceGraph(nodes)

    def gate(live):
        return len(live) >= 2

    actions = {n.key: (1, {n.key}) for n in nodes}
    return {
        "identifiers": len(nodes),
        "raw_single_flips": sum(not gate(g.active({n.key})) for n in nodes),
        "shared_flip": not gate(g.active(g.group("source", "filing"))),
        "min_items": g.minimum(actions, gate),
        "min_with_outage": g.minimum(
            {**actions, "outage": (1, g.group("provider", "SEC"))}, gate
        ),
        "occupancy": [
            list(map(float, value((8, 1, 1, 1), b, 3, 0.8))) for b in range(12)
        ],
    }


def e7():
    rng = random.Random(507)
    results = []
    for i in range(20):
        worlds = tuple(
            World(rng.randint(1, 9), x, bool(x[0] * x[1] or x[2] * x[3]))
            for x in itertools.product((0, 1), repeat=4)
        )
        planner = AcquisitionPlanner((1, 2, 1, 1), ({0, 1}, {2, 3}), worlds)
        for b in range(1, 6):
            cell = {m: planner.solve(b, 4, m, seed=i) for m in METHODS}
            assert cell["dp"] == cell["oracle"]
            assert all(
                v.coverage <= cell["dp"].coverage + 1e-12 and v.cost <= b + 1e-12
                for v in cell.values()
            )
            results.append({m: [v.coverage, v.cost] for m, v in cell.items()})
    return {
        m: np.array([row[m] for row in results]).reshape(20, 5, 2).tolist()
        for m in METHODS
    }


def e8():
    f = HERE.parent / "strong_tabular_reference/artifacts/oof_predictions.json"
    out = {}
    for model, rows in json.loads(f.read_bytes())["candidates"].items():
        assert len(rows) == len({r["cik"] for r in rows}) == 675
        labels = np.array([r["label"] for r in rows])
        scores = np.array([r["score"] for r in rows])
        for shift in (0, 1):
            w = 1 + shift * labels
            cells = []
            for t in [0, 0.1, 0.2, 0.3, 0.4, 0.5]:
                issued = np.abs(scores - 0.5) >= t
                errors = w @ (issued & ((scores >= 0.5) != labels))
                m = w @ issued
                cells.append(
                    {
                        "margin": t,
                        "coverage": float(m / w.sum()),
                        "risk": float(errors / m) if m else None,
                        "review": float(1 - m / w.sum()),
                        "loss": float((errors + 0.2 * (w.sum() - m)) / w.sum()),
                    }
                )
            out[model + ("/2x" if shift else "")] = cells
    return {"sha256": hashlib.sha256(f.read_bytes()).hexdigest(), "curves": out}


def simulation():
    rng = np.random.default_rng(507)
    m = rng.binomial(300, [0.3, 0.5, 0.7, 0.9], (20000, 4))
    x = rng.binomial(m, [0.101, 0.11, 0.13, 0.15])
    stats = {}
    for k in (1, 4):
        lookup = {
            (int(a), int(b)): upper(int(b), int(a), 0.05 / k)
            for a, b in set(zip(m.flat, x.flat))
        }
        passed = np.array(
            [lookup[a, b] <= 0.1 for a, b in zip(m.flat, x.flat)]
        ).reshape(m.shape)
        count = int(passed.any(axis=1).sum())
        stats[str(k)] = {
            "false_pass": count,
            "rate": count / len(m),
            "interval": [
                float(beta.ppf(0.025, count, len(m) - count + 1)) if count else 0.0,
                float(beta.isf(0.025, count + 1, len(m) - count))
                if count < len(m)
                else 1.0,
            ],
        }
    return stats


def plot(out):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "font.size": 8,
            "svg.fonttype": "none",
            "svg.hashsalt": "finrisk507",
            "axes.spines.top": False,
            "axes.spines.right": False,
        }
    )
    colors = [
        "#0072B2",
        "#D55E00",
        "#009E73",
        "#CC79A7",
        "#E69F00",
        "#222222",
        "#56B4E9",
        "#666666",
    ]
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.85))
    a, b, c = axes
    for i, name in enumerate(["Hidden", "Visible"]):
        a.plot(
            range(12),
            np.array(out["E6"]["occupancy"])[:, i],
            ".-",
            label=name,
            color=colors[i],
        )
    a.set(
        xlabel="Unit queries",
        ylabel="Gate completion probability",
        title="A   Source identity • exact game",
    )
    for i, m in enumerate(METHODS):
        x = np.array(out["E7"][m])[:, :, 0]
        y = x.mean(axis=0)
        b.plot(
            range(1, 6),
            y,
            ["-", "--", ":", "-."][i % 4],
            label=m,
            color=colors[i],
            marker="o" if i < 6 else ("+" if i == 6 else "x"),
            ms=4,
        )
        if m == "dp":
            band = 1.96 * x.std(axis=0, ddof=1) / np.sqrt(len(x))
            b.fill_between(range(1, 6), y - band, y + band, color=colors[i], alpha=0.18)
    b.set(
        xlabel="Budget cap",
        ylabel="Mean support coverage",
        title="B   Acquisition • 20 synthetic tables",
        xticks=range(1, 6),
    )
    for i, (name, rows) in enumerate(out["E8"]["curves"].items()):
        if "/" in name:
            continue
        c.plot(
            [r["coverage"] for r in rows],
            [r["risk"] for r in rows],
            marker="o",
            ms=3,
            color=colors[i // 2],
            label=name.replace("histogram_gradient_boosting__", "HGB ").replace(
                "logistic_regression__", "LR "
            ),
        )
    c.set(
        xlabel="Issued fraction",
        ylabel="Conditional error",
        title="C   Historical OOF • 675 firms",
        xlim=(0, 1.04),
    )
    for ax in axes:
        ax.legend(
            loc="upper center",
            bbox_to_anchor=(0.5, -0.26),
            ncol=2,
            frameon=False,
            fontsize=7,
        )
        ax.grid(axis="y", alpha=0.2)
    fig.subplots_adjust(left=0.06, right=0.99, top=0.89, bottom=0.37, wspace=0.33)
    fig.savefig(HERE / "frontiers.svg", metadata={"Date": None})
    path = HERE / "frontiers.svg"
    path.write_text(
        "\n".join(line.rstrip() for line in path.read_text().splitlines()) + "\n"
    )
    plt.close(fig)


if __name__ == "__main__":
    out = {"E6": e6(), "E7": e7(), "E8": e8(), "simulation": simulation()}
    (HERE / "results.json").write_text(
        json.dumps(out, indent=1, sort_keys=True, allow_nan=False) + "\n"
    )
    plot(out)
    print(out["simulation"], out["E6"])
    for m, x in out["E7"].items():
        print(m, np.array(x).mean(axis=0).round(5).tolist())
    for m, x in out["E8"]["curves"].items():
        print(m, x[2])
