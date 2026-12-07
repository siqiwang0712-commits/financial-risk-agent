"""Vector plots of the exact two-signal law and the entire exposed grid."""

import json
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from finrisk.assurance.frontier import paired_cost

HERE = Path(__file__).parent


def plot():
    mpl.rcParams.update(
        {
            "svg.hashsalt": "core-1",
            "font.size": 9,
            "svg.fonttype": "none",
            "axes.spines.right": False,
            "axes.spines.top": False,
        }
    )
    data = json.loads((HERE.parents[1] / "frontend/lib/core.json").read_bytes())
    fig, axes = plt.subplots(2, 3, figsize=(10, 5.3), sharex=True, layout="constrained")
    for i, c in enumerate((1, 2)):
        for j, e in enumerate((0.1, 0.2, 0.3)):
            ax = axes[i, j]
            for method, color, marker in zip(
                ("exact", "information", "gain", "static"),
                ("#0072B2", "#D55E00", "#009E73", "#6C498C"),
                ("o", "s", "^", "x"),
                strict=True,
            ):
                rows = [
                    r
                    for r in data["grid"]
                    if r["rule"] == method and r["fees"][1] == c and r["epsilon"] == e
                ]
                ax.plot(
                    [r["budget"] for r in rows],
                    [100 * r["coverage"] for r in rows],
                    marker=marker,
                    color=color,
                    label=method,
                    markersize=5,
                    fillstyle="none",
                    linewidth=1.2,
                )
            ax.set_title(f"Fees 1/{c}/1/{c}   ·   Risk cap {e:.0%}")
            ax.set_ylim(-0.6 if not j else -4, 14 if not j else 106)
            ax.grid(axis="y", alpha=0.25)
            if not j:
                ax.set_ylabel("Issue coverage (%)")
            if i:
                ax.set_xlabel("Expected spend cap")
    axes[0, 0].legend(frameon=False, fontsize=7)
    fig.savefig(HERE / "core.svg", metadata={"Date": None})
    plt.close(fig)
    svg = HERE / "core.svg"
    svg.write_text(
        "\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n"
    )
    print("Paired minimum cost at q=.5, risk .1")
    for t in (0, 0.04, 0.10, 0.20):
        print(t, paired_cost(0.2, t, 0.1, 0.5))


if __name__ == "__main__":
    plot()
