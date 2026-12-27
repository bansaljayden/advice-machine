"""Would they use the money they'd want for an emergency? When is it worth asking?

Every family from real_families.py comes in two versions. One only uses savings
beyond its own emergency number. The other would use everything but a month of
card purchases. The adviser knows how common each kind is, but not which one it's
talking to. It can guess, ask, or say what to do either way.

Run: python experiments/would_you.py     (about five minutes, needs numpy)
"""

import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import real_families as R

WOULD = R.willing()
LOSS = np.vstack([R.LOSS, R.losses(WOULD)])          # rows 0 to 1,072 wouldn't, the rest would
KIND = np.repeat([0, 1], len(R.ROWS))
SAVINGS = R.NAMES.index("savings")
CAN = np.array([p.extra_savings > 0 for p in WOULD])
EITHER = np.where((np.r_[CAN, CAN] & (KIND == 1))[:, None], LOSS[:, [SAVINGS]], LOSS)   # "if you'd use it, do that; if not, do this"
WAYS = {"can't ask": (False, False), "can ask": (True, False), "says both": (False, True), "says both, can ask": (True, True)}
ASKS = [(effort, np.r_[answers, answers]) for effort, answers, _ in R.ASK.values()]
NEW = len(ASKS)
SHARES = (.1, .25, .5, .75, .9)


def weight(share):
    return np.r_[R.WEIGHT * (1 - share), R.WEIGHT * share]


def plan(way, share, train):
    """The best path when `share` of families would use their emergency money."""
    ask, both = WAYS[way]
    rows = np.r_[train, train + len(R.ROWS)]
    asks = [(effort, answers[rows]) for effort, answers in ASKS] + ([(2.5, KIND[rows])] if ask else [])
    loss, w = np.hstack([LOSS, EITHER]) if both else LOSS, weight(share)[rows]
    keep = R.LEAST * 2                                # rows, so still thirty families before the new question
    return R.Tree(asks, loss[rows], w / w.sum(), keep), loss


def test(job):
    """(loss, share who hear the new question if they stay, whether it comes first), over one tenth of the families"""
    way, share, g = job
    tree, loss = plan(way, share, np.flatnonzero(R.GROUP != g))
    w, out = weight(share), np.zeros(3)
    for i in np.flatnonzero(np.r_[R.GROUP, R.GROUP] == g):
        talk = tree.talk(lambda q: int(KIND[i] if q == NEW else ASKS[q][1][i]))
        out += w[i] * np.array([R.lose(i, talk, loss)[0], any(q == NEW for q, *_ in talk), talk[0][0] == NEW])
    return way, share, out


def as_it_is(share):
    """The path from real_families.py, which assumes nobody would."""
    out, w = 0.0, weight(share)
    for g in range(R.GROUPS):
        talks = R.chat(np.flatnonzero(R.GROUP != g), np.flatnonzero(R.GROUP == g))[0]
        out += sum(w[i + k * len(R.ROWS)] * R.lose(i + k * len(R.ROWS), talk, LOSS)[0] for i, talk in talks.items() for k in (0, 1))
    return out


def main(workers=4):
    jobs, total = [(way, share, g) for way in WAYS for share in SHARES for g in range(R.GROUPS)], {}
    with ProcessPoolExecutor(workers) as pool:
        for way, share, x in pool.map(test, jobs):
            total[way, share] = total.get((way, share), 0) + x
    print("Dollars lost a year, by the share of families who would use the money\n")
    print("| | " + " | ".join(f"{s:.0%}" for s in SHARES) + " |\n|---|" + "---:|" * len(SHARES))
    none = LOSS[:, R.NAMES.index("nothing")]
    print("| No adviser | " + " | ".join(f"${weight(s) @ none:,.0f}" for s in SHARES) + " |")
    print("| The path as it is | " + " | ".join(f"${as_it_is(s):,.0f}" for s in SHARES) + " |")
    for way in WAYS:
        print(f"| Planned for it, {way} | " + " | ".join(f"${total[way, s][0]:,.0f}" for s in SHARES) + " |")
    for way in ("can ask", "says both, can ask"):
        print(f"Hears the new question, {way}:", ", ".join(f"{total[way, s][1]:.0%}" for s in SHARES), "| first:", ", ".join(f"{total[way, s][2]:.0%}" for s in SHARES))


if __name__ == "__main__":
    main(int(sys.argv[1]) if sys.argv[1:] else 4)
