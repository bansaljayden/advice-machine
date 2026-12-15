"""Does asking about patience pay when hard questions put hurried people off
much more than patient people?

In quitting.py both kinds are put off by hard questions in the same
proportion, so the same order is best for both and knowing someone's kind is
worth almost nothing. Here they differ:

- patient people leave with the same chance (3%) before every question
- hurried people leave with chance 10% before a yes/no question, 10% times
  `hard` before a debt question or the broad question, and halfway between
  before the spending amount. With hard = 10 they never answer a hard one.

Then the best order can differ by kind, and the patience question might pay
for the turn it uses.

Sections (run one or several):

- steep: hard from 1 to 10
- accuracy: how often the patience question gets the true answer
- base: hurried people who never answer a hard question but rarely leave
  before an easy one
- share: more or fewer hurried people
- patient: patient people who leave more or less often

Columns, in dollars a year per customer:

- Knows: the adviser knows each person's kind in advance (best case).
- Plans for the mix: the best plan without the patience question.
- May ask: the best plan that may also ask "do you have a few minutes?"
- Worth knowing: Plans for the mix minus Knows.
- Gain from asking: Plans for the mix minus May ask.
- Asking it first costs: open with the patience question, then the best
  plan, minus May ask.
- Better at: points the plan without the patience question reaches where
  asking about patience instead beats the best card question, out of all of
  them, and the largest gain.
- First question: of May ask, then of the best plans for a known hurried
  person and a known patient person.

Every loss is worked out backward from beliefs and forward type by type
(quitting.two_ways). The script stops if the two differ.

- flip: settings where asking about patience gains, and their edges
- check: where it gains, simulate people who each meet both plans

Run: python experiments/quitting_flip.py steep accuracy       (about 1.5 minutes)
     python experiments/quitting_flip.py base share patient   (about 1.5 minutes)
     python experiments/quitting_flip.py flip                 (about 1.5 minutes)
     python experiments/quitting_flip.py check                (about 1.5 minutes)
"""

import math
import random
import sys

from model import PATIENCE_Q, TOL, USEFUL
from quitting import (DIFFICULTY, KINDS, ROOT, SAME, Quitting, patience_vs_cards,
                      reachable, same, two_ways)

FLAT = dict.fromkeys(DIFFICULTY, 1.0)
HEADER = ("| Setting | Knows | Plans for the mix | May ask | Worth knowing | Gain from asking "
          "| Asking it first costs | Better at | First question |\n"
          "|---|---:|---:|---:|---:|---:|---:|---|---|")


def steep(hard):
    """Hurried people's difficulty: hard questions count `hard` times a
    yes/no question, the spending amount halfway between."""
    d = dict.fromkeys(DIFFICULTY, 1.0)
    d["spend"] = (1 + hard) / 2
    for q in ("months", "size", "broad"):
        d[q] = hard
    return d


def settings(hard=10, hurried=0.10, patient=0.03, **more):
    return dict(hurried=hurried, patient=patient, difficulty=steep(hard),
                patient_difficulty=FLAT, **more)


def summary(**s):
    qm = Quitting(**s)
    best = qm.planner(USEFUL)
    option = qm.planner(USEFUL + [PATIENCE_Q])
    knows = {k: qm.planner(USEFUL, kind=k) for k in KINDS}

    def ask_first(h):
        return PATIENCE_Q if not h else option.choose(h)

    mixed = two_ways(qm, same(best.choose))
    may = two_ways(qm, same(option.choose))
    first = two_ways(qm, same(ask_first))
    known = two_ways(qm, lambda k: knows[k].choose)
    for name, a, b in (("mix", mixed[2], best.value(ROOT)), ("may ask", may[2], option.value(ROOT)),
                       ("ask first", first[2], option.q_value(ROOT, PATIENCE_Q)),
                       ("knows hurried", known[0], knows["hurried"].value(ROOT)),
                       ("knows patient", known[1], knows["patient"].value(ROOT))):
        if abs(a - b) > SAME:
            raise AssertionError((name, a, b))
    return dict(qm=qm, best=best, option=option, knows=knows, ask_first=ask_first,
                mixed=mixed, may=may, first=first, known=known,
                vs=patience_vs_cards(qm, option, reachable(best.choose, qm.answer_probs)),
                opens=(option.choose(ROOT), knows["hurried"].choose(ROOT), knows["patient"].choose(ROOT)))


def full_row(label, **s):
    """The table row, and the summary behind it."""
    r = summary(**s)
    vs = r["vs"]
    of = vs["worse"] + vs["tied"] + vs["better"]
    better = f"{vs['better']:,} of {of:,}" + (f" (up to ${vs['top']:.4f})" if vs["better"] else "")
    return (f"| {label} | ${r['known'][2]:.2f} | ${r['mixed'][2]:.2f} | ${r['may'][2]:.2f} | "
            f"${max(r['mixed'][2] - r['known'][2], 0):.4f} | ${max(r['mixed'][2] - r['may'][2], 0):.4f} | "
            f"${r['first'][2] - r['may'][2]:.2f} | {better} | {' / '.join(r['opens'])} |"), r


def paired_check(flipped, n=150_000, seed=2026):
    """Where asking about patience gains, simulate people who each meet both
    plans (the same answers and the same moments they would leave), so the
    gain itself is measured, not just each loss."""
    rng = random.Random(seed)
    print(f"\nWhere it gains: {n:,} simulated people of each kind meet both plans.\n")
    print("| Setting | Kind | Plans for the mix | May ask | Gain, exact | Gain, simulated |\n"
          "|---|---|---:|---:|---:|---:|")
    for label, r in flipped:
        qm, sims = r["qm"], []
        for i, k in enumerate(KINDS):
            m, se = qm.simulate_gain(r["best"].choose, r["option"].choose, k, n, rng)
            sims.append((m, se))
            print(f"| {label} | {k} | ${r['mixed'][i]:.2f} | ${r['may'][i]:.2f} | "
                  f"${r['mixed'][i] - r['may'][i]:.4f} | ${m:.4f} +/- {se:.4f} |")
        w = (1 - qm.p0, qm.p0)
        m = sum(wi * mi for wi, (mi, _) in zip(w, sims))
        se = math.sqrt(sum((wi * si) ** 2 for wi, (_, si) in zip(w, sims)))
        print(f"| {label} | average | ${r['mixed'][2]:.2f} | ${r['may'][2]:.2f} | "
              f"${r['mixed'][2] - r['may'][2]:.4f} | ${m:.4f} +/- {se:.4f} |")


FLIP = [  # (label, settings, whether asking about patience gains there)
    ("hurried leave 2%, never answer a hard one; patience question 100% right",
     settings(hard=50, hurried=0.02, patience_accuracy=1.0), True),
    ("hurried leave 2%, never answer a hard one; patience question 98% right",
     settings(hard=50, hurried=0.02, patience_accuracy=0.98), True),
    ("hurried leave 2%, never answer a hard one; patience question 95% right",
     settings(hard=50, hurried=0.02, patience_accuracy=0.95), False),
    ("hurried leave 2%, never answer a hard one; patience question 90% right",
     settings(hard=50, hurried=0.02, patience_accuracy=0.9), False),
    ("hurried leave 5%, never answer a hard one; patience question 100% right",
     settings(hard=20, hurried=0.05, patience_accuracy=1.0), True),
    ("hurried leave 7.5%, never answer a hard one; patience question 100% right",
     settings(hard=1 / 0.075, hurried=0.075, patience_accuracy=1.0), False),
    ("hard x10; patient people leave 6%; patience question 100% right",
     settings(patient=0.06, patience_accuracy=1.0), False),
    ("hurried leave 2%, never answer a hard one; patient people leave 6%",
     settings(hard=50, hurried=0.02, patient=0.06), False),
    ("hurried leave 2%, never answer a hard one; patient people leave 6%; patience question 100% right",
     settings(hard=50, hurried=0.02, patient=0.06, patience_accuracy=1.0), True),
]

SECTIONS = {
    "steep": [(f"hard x{h}", settings(hard=h)) for h in (1, 2, 4, 6, 8, 10)],
    "accuracy": [(f"hard x10, patience question {a:.0%} right", settings(patience_accuracy=a))
                 for a in (0.9, 0.95, 1.0)],
    "base": [(f"hurried leave {b:.0%} before a yes/no question, never answer a hard one",
              settings(hard=1 / b, hurried=b)) for b in (0.02, 0.05, 0.20)],
    "share": [(f"hard x10, {p:.0%} hurried", settings(p_patient=1 - p)) for p in (0.25, 0.75)],
    "patient": [(f"hard x10, patient people leave {r:.0%}", settings(patient=r)) for r in (0.01, 0.06)],
    "flip": [(label, s) for label, s, _ in FLIP],
}


def gains(r):
    return r["mixed"][2] - r["may"][2] > TOL


def main(names):
    for name in names:
        if name == "check":
            found = []
            for label, s, expected in FLIP:
                if expected:
                    r = full_row(label, **s)[1]
                    if not gains(r):
                        raise AssertionError(f"expected a gain from asking about patience: {label}")
                    found.append((label, r))
            paired_check(found)
            continue
        print(f"\n## {name}\n\n{HEADER}")
        for label, s in SECTIONS[name]:
            text, r = full_row(label, **s)
            print(text, flush=True)
            if name == "flip" and gains(r) != dict((x, e) for x, _, e in FLIP)[label]:
                raise AssertionError(f"FLIP's expectation is out of date: {label}")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or ["steep"]))
