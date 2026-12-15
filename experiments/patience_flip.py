"""Does "asking about patience never helps" hold when the settings change?

Sections (run one or several):

- openings: for each number of questions a person answers, the loss after
  each possible first question, against the best first question.
- grid: for every pair of limits (short, long) from 1 to 9, how much
  knowing each person's patience in advance is worth. No patience question
  can gain more than this.
- horizons, splits, accuracy, shares: full rows for chosen settings (below).
- positive: full rows for every pair of limits where knowing patience is
  worth anything.
- search: 60 random settings that change everything at once.

Columns of the full rows, in dollars a year per customer:

- Knows: the adviser knows each person's patience in advance (best case).
- Plans for the mix: the best plan without the patience question.
- May ask: the best plan that may also ask "do you have a few minutes?"
- Worth knowing: Plans for the mix minus Knows.
- Gain from asking: Plans for the mix minus May ask.
- Asking it first costs: the loss when the adviser opens with the patience
  question and then plays its best plan, minus May ask.
- Better at: points before the short limit where asking about patience
  beats the best card question, out of all such points, and the largest
  gain at any of them.

Every loss is computed two ways, by the planner from its beliefs and by
following its choices type by type, including the loss when it opens with
the patience question. The script stops if they differ.

Run: python experiments/patience_flip.py horizons splits   (about a minute)
     python experiments/patience_flip.py openings grid     (about 2 minutes)
     python experiments/patience_flip.py accuracy shares   (about 1.5 minutes)
     python experiments/patience_flip.py search            (about 1.5 minutes)
     python experiments/patience_flip.py positive          (about a minute)
"""

import random
import sys

from model import CUSTOMERS, TOL, TYPES, USEFUL, Model

ROOT = frozenset()
HEADER = ("| Setting | Knows | Plans for the mix | May ask | Worth knowing | Gain from asking "
          "| Asking it first costs | Better at | Opens with |\n|---|---:|---:|---:|---:|---:|---:|---|---|")


def full_row(label, **settings):
    s = Model(**settings).patience_summary()
    worse, tied, better = s.counts
    top = max((g for _, g in s.better), default=0.0)
    better_at = f"{better:,} of {worse + tied + better:,}" + (f" (up to ${top:.4f})" if better else "")
    return (f"| {label} | ${s.knows:.2f} | ${s.mixed:.2f} | ${s.option:.2f} | "
            f"${max(s.mixed - s.knows, 0):.4f} | ${max(s.mixed - s.option, 0):.4f} | "
            f"${s.ask_first - s.option:.2f} | {better_at} | {s.opens_with} |")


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


def group_shares(never, some, most):
    """Customer shares with these totals for people who never, sometimes and
    mostly carry a balance, keeping the split inside each group."""
    target = {"none": never, "a few": some, "most": most}
    base = {t: CUSTOMERS[t].share for t in TYPES}
    group = {}
    for t in TYPES:
        group[CUSTOMERS[t].months] = group.get(CUSTOMERS[t].months, 0) + base[t]
    return {t: base[t] / group[CUSTOMERS[t].months] * target[CUSTOMERS[t].months] for t in TYPES}


HONEST_DEBT = dict(right=1.0, too_low=0.0, too_high=0.0, carrier_says_full=0.0,
                   payer_claims_debt=0.0)
LOWER_DEBT = dict(right=0.40, too_low=0.45, too_high=0.15, carrier_says_full=0.40)
WORST_CASE = dict(short=3, long=4, p_long=0.75)  # where knowing patience was worth the most

SECTIONS = {
    "horizons": [(f"answers {s} or {lg}", dict(short=s, long=lg))
                 for s, lg in [(5, 8), (3, 6), (4, 8), (5, 10), (1, 4), (3, 4), (4, 5), (5, 6)]],
    "splits": [(f"answers 5 or 8, {p:.0%} answer 8", dict(p_long=p))
               for p in (0.1, 0.25, 0.75, 0.9)]
              + [(f"answers 3 or 4, {p:.0%} answer 4", dict(short=3, long=4, p_long=p))
                 for p in (0.1, 0.25, 0.5, 0.75, 0.9)],
    # every pair where knowing patience is worth anything (see grid)
    "positive": [(f"answers {s} or {lg}", dict(short=s, long=lg))
                 for s, lg in [(1, 4), (1, 5), (2, 4), (2, 5), (2, 6), (2, 7), (3, 4), (3, 5),
                               (3, 6), (3, 7), (4, 5), (4, 6), (4, 7), (5, 6), (5, 7), (6, 7),
                               (6, 8)]],
    "accuracy": [
        ("spending answers 60% right", dict(accuracy=0.6)),
        ("spending answers 70% right", dict(accuracy=0.7)),
        ("spending answers 95% right", dict(accuracy=0.95)),
        ("spending answers always right", dict(accuracy=1.0)),
        ("debt answers honest", HONEST_DEBT),
        ("debt answers lean lower", LOWER_DEBT),
        ("patience question 60% right", dict(patience_accuracy=0.6)),
        ("patience question always right", dict(patience_accuracy=1.0)),
        ("3 or 4, 75% answer 4, patience question always right",
         dict(WORST_CASE, patience_accuracy=1.0)),
        ("3 or 4, 75% answer 4, all answers always right",
         dict(WORST_CASE, accuracy=1.0, patience_accuracy=1.0, **HONEST_DEBT)),
    ],
    "shares": [
        ("equal shares", dict(shares={t: 1 / len(TYPES) for t in TYPES})),
        ("more carry a balance (30/35/35)", dict(shares=group_shares(0.30, 0.35, 0.35))),
        ("fewer carry a balance (80/10/10)", dict(shares=group_shares(0.80, 0.10, 0.10))),
        ("3 or 4, 75% answer 4, equal shares",
         dict(WORST_CASE, shares={t: 1 / len(TYPES) for t in TYPES})),
        ("3 or 4, 75% answer 4, more carry a balance",
         dict(WORST_CASE, shares=group_shares(0.30, 0.35, 0.35))),
        ("3 or 4, 75% answer 4, fewer carry a balance",
         dict(WORST_CASE, shares=group_shares(0.80, 0.10, 0.10))),
    ],
}


def random_settings(rng):
    """Every setting at once, drawn at random. Limits stay small (short 1 to
    4, long up to 6) because that is where knowing patience is worth the most."""
    short = rng.randint(1, 4)
    right = rng.uniform(0.4, 1.0)
    low = (1 - right) * rng.random()
    weights = [rng.gammavariate(1.0, 1.0) for _ in TYPES]
    return dict(short=short, long=rng.randint(short + 1, 6), p_long=rng.uniform(0.05, 0.95),
                accuracy=rng.uniform(0.55, 1.0), patience_accuracy=rng.uniform(0.6, 1.0),
                right=right, too_low=low, too_high=max(0.0, 1 - right - low),
                carrier_says_full=rng.uniform(0.0, 0.5), payer_claims_debt=rng.uniform(0.0, 0.15),
                shares={t: w / sum(weights) for t, w in zip(TYPES, weights)})


def search(n=60, seed=2026):
    rng = random.Random(seed)
    rows, flips = [], 0
    for _ in range(n):
        settings = random_settings(rng)
        s = Model(**settings).patience_summary()
        flips += s.counts[2] > 0 or s.mixed - s.option > TOL
        rows.append((s.mixed - s.knows, s.mixed - s.option, s.counts, settings))
    print(f"{n} random settings. Asking about patience helped in {flips} of them.\n")
    print("The 5 where knowing patience was worth the most:\n")
    print("| Worth knowing | Gain from asking | Better at | Answers | Answer long | Spending right "
          "| Patience question right | Debt right / low / high |\n|---:|---:|---|---|---:|---:|---:|---|")
    for worth, gain, (worse, tied, better), x in sorted(rows, key=lambda r: -r[0])[:5]:
        print(f"| ${worth:.4f} | ${max(gain, 0):.4f} | {better} of {worse + tied + better} "
              f"| {x['short']} or {x['long']} | {x['p_long']:.0%} | {x['accuracy']:.0%} "
              f"| {x['patience_accuracy']:.0%} | {x['right']:.0%} / {x['too_low']:.0%} / {x['too_high']:.0%} |")


def main(names):
    for name in names:
        print(f"\n## {name}\n")
        if name == "openings":
            openings()
        elif name == "grid":
            grid()
        elif name == "search":
            search()
        else:
            print(HEADER)
            for label, settings in SECTIONS[name]:
                print(full_row(label, **settings), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:] or ["horizons", "splits"])
