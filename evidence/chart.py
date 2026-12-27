"""Draw the README's two charts.

- lists-vs-cost.png: how many expert lists name a mistake, next to what it costs
  Americans a year. README.md says where each number comes from.
- assistants/path.png: what the average family loses a year when an assistant
  talks normally, and when it has our question path (experiments/assistants.py).

Run: python evidence/chart.py   (needs matplotlib and numpy)
"""

import csv
import os
import sys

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


def draw(axes, panels, rows, bold):
    """One bar chart per panel. A value of None leaves a gap."""
    for ax, (values, title, top, label, ticks) in zip(axes, panels):
        ax.barh(range(len(rows)), [v or 0 for v in values], height=0.42, color=[ACCENT if b else GRAY for b in bold], zorder=3)
        for i, v in enumerate(values):
            ax.text((v or 0) + top * 0.015, i, "not tested" if v is None else label.format(v), va="center", fontsize=12,
                    color=SOFT if v is None else INK, fontweight="bold" if bold[i] and v is not None else "normal",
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
    axes[0].set_yticks(range(len(rows)), rows)
    axes[0].invert_yaxis()


def family_losses():
    """(row, is it the path, what the first thirty lose, what the new thirty lose), each without the family that loses the most"""
    sys.path[:0] = [os.path.join(HERE, "..", "experiments")]
    import assistants as A
    first, new = A.families(), A.families(group=A.NEW)
    nothing = {n: A.extra_cost(A.FAMILIES[n], "nothing", False) for n in A.FAMILIES}
    rows = [("No adviser", False, A.averages(nothing, A.FIRST)[1], A.averages(nothing, A.NEW)[1])]
    for version, words in (("plain", "Normal chat"), ("path", "With our path")):
        for a in sorted(a for v, a in first if v == version):
            rows.append((f"{words}, {a}", version == "path", *(A.averages({n: x[0] for n, x in w[version, a].items()}, g)[1] if (version, a) in w else None
                                                              for w, g in ((first, A.FIRST), (new, A.NEW)))))
    return rows


def path():
    rows = family_losses()
    fig, axes = plt.subplots(1, 2, figsize=(11, 1.6 + 0.62 * len(rows)), sharey=True, gridspec_kw={"wspace": 0.12})
    ticks = (0, 250, 500, 750, 1000, 1250)
    draw(axes, [([r[2] for r in rows], "Dollars lost a year, first thirty families", 1330, "${:,.0f}", ticks),
                ([r[3] for r in rows], "Dollars lost a year, thirty new families", 1330, "${:,.0f}", ticks)],
         [r[0] for r in rows], [r[1] for r in rows])
    fig.suptitle("With our question path, the same assistants fix most of the loss", x=0.012, y=0.98, ha="left", fontsize=16, fontweight="bold")
    fig.subplots_adjust(left=0.2, right=0.985, top=0.79, bottom=0.1)
    fig.savefig(os.path.join(HERE, "assistants", "path.png"), dpi=150, facecolor="white")


def main():
    plt.rcParams.update({"font.family": ["Segoe UI", "Arial", "DejaVu Sans"], "text.color": INK})
    counts = lists_naming()
    codes = list(COSTS)
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.8), sharey=True, gridspec_kw={"wspace": 0.12})
    draw(axes, [([counts[c] for c in codes], "Expert lists that name it, out of 34", 34, "{:.0f}", (0, 10, 20, 30)),
                ([COSTS[c][1] for c in codes], "Cost a year, billions of dollars", 21, "${:.1f}", (0, 5, 10, 15, 20))],
         [COSTS[c][0] for c in codes], [c in HARDLY_NAMED for c in codes])
    fig.suptitle("Two of the costliest card mistakes are almost never on the experts' lists",
                 x=0.012, y=0.985, ha="left", fontsize=16, fontweight="bold")
    fig.subplots_adjust(left=0.2, right=0.985, top=0.84, bottom=0.08)
    fig.savefig(os.path.join(HERE, "lists-vs-cost.png"), dpi=150, facecolor="white")


if __name__ == "__main__":
    main()
    path()
