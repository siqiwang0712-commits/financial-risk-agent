"""Render the complete development sweep and a model frontier."""

import json
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from finrisk.assurance.race import robust_pair

root = Path(__file__).parent
rows = json.loads((root / "results.json").read_text())["development"]["results"]
mpl.rcParams.update(
    {
        "svg.fonttype": "none",
        "svg.hashsalt": "paired",
        "font.size": 9,
        "axes.spines.right": False,
        "axes.spines.top": False,
    }
)
fig, axes = plt.subplots(
    1,
    2,
    figsize=(9, 3.65),
    layout="constrained",
    gridspec_kw={"width_ratios": [1, 1.5]},
)
a, b = axes
for l, color, name in (
    (0.04, "#0068ad", "Known joint error 4%"),
    (0, "#ae4b00", "Interval [0%, 4%]"),
):
    x = [i / 400 for i in range(401)]
    y = [robust_pair(0.2, l, 0.04, 0.1, v) for v in x]
    a.plot(x, [float(v[0]) if v else float("nan") for v in y], color=color, label=name)
    a.scatter(
        [max(q for q, v in zip(x, y, strict=True) if v)],
        [max(float(v[0]) for v in y if v)],
        color=color,
        s=18,
    )
a.set(
    xlim=(0, 1),
    ylim=(0, 3),
    xlabel="Required coverage",
    ylabel="Minimum expected fee",
    title="A   Exact cost at 10% risk",
)
a.legend(frameon=False, fontsize=8)
for i, (color, marker) in enumerate(
    zip(
        ("#0072B2", "#CC79A7", "#009E73", "#D55E00", "#333333"),
        ("o", "s", "^", "D", "v"),
        strict=True,
    )
):
    sub = rows[i::5]
    for j, r in enumerate(sub):
        b.scatter(
            [j + 0.14 * (i - 2)],
            [r["coverage"]],
            edgecolors=color,
            facecolors=color if r["valid"] else "none",
            marker=marker,
            s=25,
            label=r["method"] if not j else None,
        )
b.set(
    ylim=(-0.06, 1.07),
    ylabel="Realized coverage",
    xlabel="Risk cap (%) / fee budget",
    title="B   Exposed companies · hollow = failed gate",
)
b.set_xticks(range(9), [f"{round(r['epsilon'] * 100)}\n{r['budget']}" for r in sub])
b.legend(
    loc="lower center", bbox_to_anchor=(0.5, -0.53), frameon=False, ncol=3, fontsize=8
)
for ax in axes:
    ax.grid(axis="y", color="#d6dce0", linewidth=0.5)
    ax.set_axisbelow(True)
out = root / "frontier.svg"
fig.savefig(out, metadata={"Date": None})
out.write_text("\n".join(s.rstrip() for s in out.read_text().splitlines()) + "\n")
