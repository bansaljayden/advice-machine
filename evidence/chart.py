"""Draw lists-vs-cost.png: how many expert lists name a mistake, next to what it
costs Americans a year. README.md says where each number comes from.

Run: python evidence/chart.py   (needs matplotlib)
"""

import csv
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
INK, SOFT, GRID, GRAY, ACCENT = "#191919", "#666666", "#e6e6e6", "#b8b8b8", "#257de0"

# code in expert_lists.csv -> (label, billions of dollars a year)
COSTS = {
    "new_purchases": ("Still buying on the card\nyou're paying off", 17.4),
    "late": ("Paying late", 17.0),
    "savings_while_debt": ("Keeping spare savings\nnext to card debt", 14.2),
    "promo_end": ("Letting a \"no interest\"\nor 0% deal run out", 3.8),
    "minimum": ("Paying only the minimum\n(2013, middle estimate)", 3.7),
    "cash_advance": ("Taking a cash advance", 0.8),
    "unused_rewards": ("Losing rewards", 0.5),
}
HARDLY_NAMED = ("new_purchases", "savings_while_debt")


def lists_naming():
    """code -> how many of the expert lists name that mistake."""
    with open(os.path.join(HERE, "expert_lists.csv"), encoding="utf-8") as f:
        named = {(row["code"], row["list_id"]) for row in csv.DictReader(f)}
    return {code: sum(c == code for c, _ in named) for code in COSTS}


def main():
    plt.rcParams.update({"font.family": ["Segoe UI", "Arial", "DejaVu Sans"], "text.color": INK})
    counts = lists_naming()
    codes = list(COSTS)
    colors = [ACCENT if c in HARDLY_NAMED else GRAY for c in codes]
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.8), sharey=True, gridspec_kw={"wspace": 0.12})
    panels = (([counts[c] for c in codes], "Expert lists that name it, out of 34", 34, "{:.0f}", (0, 10, 20, 30)),
              ([COSTS[c][1] for c in codes], "Cost a year, billions of dollars", 21, "${:.1f}", (0, 5, 10, 15, 20)))
    for ax, (values, title, top, label, ticks) in zip(axes, panels):
        ax.barh(range(len(codes)), values, height=0.42, color=colors, zorder=3)
        for i, v in enumerate(values):
            ax.text(v + top * 0.015, i, label.format(v), va="center", fontsize=12,
                    fontweight="bold" if codes[i] in HARDLY_NAMED else "normal",
                    bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.5}, zorder=2)
        ax.set_title(title, loc="left", fontsize=12, color=SOFT, pad=10)
        ax.set_xlim(0, top * 1.08)
        ax.set_xticks(ticks)
        ax.tick_params(axis="x", colors=SOFT, labelsize=10, length=0)
        ax.tick_params(axis="y", length=0, labelsize=12, labelcolor=INK)
        ax.grid(axis="x", color=GRID, linewidth=1, zorder=0)
        for side in ("top", "right", "bottom"):
            ax.spines[side].set_visible(False)
        ax.spines["left"].set_color(GRID)
    axes[0].set_yticks(range(len(codes)), [COSTS[c][0] for c in codes])
    axes[0].invert_yaxis()
    fig.suptitle("Two of the costliest card mistakes are almost never on the experts' lists",
                 x=0.012, y=0.985, ha="left", fontsize=16, fontweight="bold")
    fig.subplots_adjust(left=0.2, right=0.985, top=0.84, bottom=0.08)
    fig.savefig(os.path.join(HERE, "lists-vs-cost.png"), dpi=150, facecolor="white")


if __name__ == "__main__":
    main()
