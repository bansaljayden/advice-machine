"""Does "asking about patience never helps" hold when the settings change?

Sections (run one or several):

- openings: for each number of questions a person answers, the loss after
  each possible first question, against the best first question.
- grid: for every pair of limits (short, long) from 1 to 9, how much
  knowing each person's patience in advance is worth. No patience question
  can gain more than this.
- horizons, splits: full rows for chosen settings (below).

Columns of the full rows, in dollars a year per customer:

- Knows: the adviser knows each person's patience in advance (best case).
- Plans for the mix: the best plan without the patience question.
- May ask: the best plan that may also ask "do you have a few minutes?"
- Worth knowing: Plans for the mix minus Knows.
- Gain from asking: Plans for the mix minus May ask.
- Better at: points before the short limit where asking about patience
  beats the best card question, out of all such points, and the largest
  gain at any of them.

Every loss is computed two ways, by the planner from its beliefs and by
following its choices type by type. The script stops if they differ.

Run: python experiments/patience_flip.py horizons splits   (about a minute)
     python experiments/patience_flip.py openings grid     (about 2 minutes)
"""

import sys

from model import TYPES, USEFUL, Model

ROOT = frozenset()
HEADER = ("| Setting | Knows | Plans for the mix | May ask | Worth knowing | Gain from asking "
          "| Better at | Opens with |\n|---|---:|---:|---:|---:|---:|---|---|")


def full_row(label, **settings):
    s = Model(**settings).patience_summary()
    worse, tied, better = s.counts
    top = max((g for _, g in s.better), default=0.0)
    better_at = f"{better:,} of {worse + tied + better:,}" + (f" (up to ${top:.4f})" if better else "")
    return (f"| {label} | ${s.knows:.2f} | ${s.mixed:.2f} | ${s.option:.2f} | "
            f"${max(s.mixed - s.knows, 0):.4f} | ${max(s.mixed - s.option, 0):.4f} | "
            f"{better_at} | {s.opens_with} |")


def openings():
    m = Model()
    print("| Questions answered | Best loss | Extra loss for each first question |\n|---:|---:|---|")
    for n in range(1, len(USEFUL) + 1):
        plan = m.planner(USEFUL, n)
        best = plan.value(ROOT, False)
        # second way: follow the plan type by type
        scored = sum(m.prior[t] * m.expected_loss(lambda p: plan.choose, t, n) for t in TYPES)
        if abs(scored - best) > 1e-7:
            raise AssertionError((n, best, scored))
        extra = {q: plan.q_value(ROOT, q, False) - best for q in USEFUL}
        cells = ", ".join(f"{q} +${extra[q]:.2f}" for q in sorted(extra, key=extra.get))
        print(f"| {n} | ${best:.2f} | {cells} |")


def worth_knowing(short, long_, p_long=0.5):
    """Plans for the mix minus Knows, computed two ways."""
    m = Model(short=short, long=long_, p_long=p_long)
    mixed = m.planner(USEFUL, None)
    ks, kl = m.planner(USEFUL, short), m.planner(USEFUL, long_)
    by_value = mixed.value(ROOT, False) - ((1 - p_long) * ks.value(ROOT, False)
                                           + p_long * kl.value(ROOT, False))
    by_scoring = (m.score(lambda p: mixed.choose)[2]
                  - m.score(lambda p: (ks if p == short else kl).choose)[2])
    if abs(by_value - by_scoring) > 1e-7:
        raise AssertionError((short, long_, by_value, by_scoring))
    return max(by_value, 0.0)


def grid():
    longs = range(2, len(USEFUL) + 1)
    print("Worth knowing each person's patience, in cents a year per customer (50/50)\n")
    print("| Short \\ long | " + " | ".join(map(str, longs)) + " |")
    print("|---:|" + "---:|" * len(longs))
    for short in range(1, len(USEFUL)):
        cells = [f"{100 * worth_knowing(short, lg):.2f}" if lg > short else "" for lg in longs]
        print(f"| {short} | " + " | ".join(cells) + " |", flush=True)


SECTIONS = {
    "horizons": [(f"answers {s} or {lg}", dict(short=s, long=lg))
                 for s, lg in [(5, 8), (3, 6), (4, 8), (5, 10), (1, 4), (3, 4), (4, 5), (5, 6)]],
    "splits": [(f"answers 5 or 8, {p:.0%} answer 8", dict(p_long=p))
               for p in (0.1, 0.25, 0.75, 0.9)]
              + [(f"answers 3 or 4, {p:.0%} answer 4", dict(short=3, long=4, p_long=p))
                 for p in (0.1, 0.25, 0.5, 0.75, 0.9)],
}


def main(names):
    for name in names:
        print(f"\n## {name}\n")
        if name == "openings":
            openings()
        elif name == "grid":
            grid()
        else:
            print(HEADER)
            for label, settings in SECTIONS[name]:
                print(full_row(label, **settings), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:] or ["horizons", "splits"])
