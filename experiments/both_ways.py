"""A best guess with every question, or what to do either way?

The path from real_families.py gives its best guess before it asks anything, so
everyone first hears the same advice. Here are three other ways to talk:

- No advice until the first answer.
- With each question, what to do for each answer. Someone who leaves without
  answering can still do the half that fits them.
- The same, with the questions planned again for it.

It also counts people who leave sooner after advice that doesn't fit them,
people who mix up the halves, people who don't do the hard fixes, and what
happens if our rules are wrong.

Run: python experiments/both_ways.py     (about a minute, needs numpy)
"""

import numpy as np

import real_families as R
from follow_through import PUBLISHED, WORST, followed
from leaving import OURS, chance
from talk import QUESTION_COST

FITS = 25   # a year, against the best single advice
SPEEDS = {"Only questions make people leave": (1, 1), "1.5 times as fast after advice that doesn't fit, 0.8 times after advice that does": (1.5, .8),
          "2 times as fast after advice that doesn't fit": (2, 1), "3 times": (3, 1), "4 times": (4, 1)}
NOTHING = R.NAMES.index("nothing")


class EitherWay(R.Tree):
    """The best order to ask when people who leave do the half for their own answer."""

    def value(self, point, rows, stay):
        if point in self.points:
            return self.points[point][0]
        w = self.weight[rows]
        sums = w @ self.loss[rows]
        advice = int(sums.argmin())
        total = stay.sum()
        found, ask = sums[advice] * total, None
        asked = {q for q, _ in point}
        for q, (effort, answers) in enumerate(self.asks):
            if q in asked:
                continue
            after = stay * self.stays[q, not point]
            left = after.sum()
            v = QUESTION_COST * effort * w.sum() * left
            said = answers[rows]
            for a in np.unique(said):
                if v >= found:
                    break
                group = rows[said == a]
                each = self.weight[group] @ self.loss[group]
                if len(group) < self.least:
                    v += each[advice] * total
                else:
                    v += each.min() * (total - left) + self.value(point | {(q, int(a))}, group, after)
            if v < found - 1e-12:
                found, ask = v, q
        self.points[point] = (found, advice, ask)
        return found


def halves(tree, i):
    """Family i's talk: (effort, the best guess so far, the advice for its own
    answer, the advice for the other answers). The last one has no question."""
    every = [answers for _, answers, _ in R.ASK.values()]
    names = [words for _, _, words in R.ASK.values()]
    point, out = frozenset(), []
    for q, effort, advice in tree.talk(lambda q: int(every[q][i])):
        if q is None:
            return [*out, (None, advice, advice, [])]
        each = [tree.points.get(point | {(q, a)}, (None, advice))[1] for a in range(len(names[q]))]
        mine = int(every[q][i])
        out.append((effort, advice, each[mine], [x for a, x in enumerate(each) if a != mine]))
        point |= {(q, mine)}


def messages(talk, way):
    """(effort, the advice someone who leaves now would do, what they'd do if they mix it up)"""
    out = []
    for n, (effort, guess, own, others) in enumerate(talk):
        if way == "guess" or effort is None:
            out.append((effort, guess, [guess]))
        elif way == "wait":
            out.append((effort, guess if n else NOTHING, [guess if n else NOTHING]))
        else:
            out.append((effort, own, others))
    return out


def lose(i, said, wrong=1, right=1, mixed=0, faster=1, silent=False, loss=R.LOSS):
    """(expected loss, chance of leaving early) for family i.
    `silent`: the first message gives no advice, so it can't put anyone off."""
    total = gone = 0.0
    for kind, weight in OURS.kinds.items():
        stay = 1.0
        for n, (effort, advice, others) in enumerate(said[:-1]):
            speed = 1 if silent and not n else right if loss[i][advice] <= FITS else wrong
            go = min(1.0, chance(kind, not n, effort) * speed * faster)
            now = (1 - mixed) * loss[i][advice] + mixed * np.mean(loss[i][others])
            total += weight * stay * (go * now + (1 - go) * QUESTION_COST * effort)
            stay *= 1 - go
        total += weight * stay * loss[i][said[-1][1]]
        gone += weight * (1 - stay)
    return total, gone


WAYS = {"A best guess with every question (the path)": ("plan", "guess"), "No advice until the first answer": ("plan", "wait"),
        "What to do for each answer": ("plan", "both"), "... with the questions planned for it": ("again", "both")}


def everyone():
    """way -> family -> its talk, each family advised without its tenth"""
    talks = {"plan": {}, "again": {}}
    for g in range(R.GROUPS):
        train, test = np.flatnonzero(R.GROUP != g), np.flatnonzero(R.GROUP == g)
        asks = [(effort, answers[train]) for effort, answers, _ in R.ASK.values()]
        for name, kind in (("plan", R.Tree), ("again", EitherWay)):
            tree = kind(asks, R.LOSS[train], R.WEIGHT[train] / R.WEIGHT[train].sum(), R.LEAST)
            talks[name].update({i: halves(tree, i) for i in test})
    return {name: {i: messages(t, way) for i, t in talks[plan].items()} for name, (plan, way) in WAYS.items()}


def average(talks, of=0, **how):
    return float(sum(R.WEIGHT[i] * lose(i, said, **how)[of] for i, said in talks.items()))


def how(name):
    return {"silent": WAYS[name][1] == "wait"}


def break_even(talks, target):
    """How much faster everyone would have to leave for `talks` to lose `target`."""
    low, high = 1.0, 20.0
    if average(talks, faster=high) < target:
        return high
    for _ in range(20):
        middle = (low + high) / 2
        low, high = (middle, high) if average(talks, faster=middle) < target else (low, middle)
    return low


def main():
    out = everyone()
    path, both = (out[n] for n in list(WAYS)[0::2])
    print("| Loses a year | " + " | ".join(SPEEDS) + " | Leave early | Questions |\n|---|" + "---:|" * (len(SPEEDS) + 2))
    for name, talks in out.items():
        print(f"| {name} | " + " | ".join(f"${average(talks, wrong=w, right=r, **how(name)):,.0f}" for w, r in SPEEDS.values())
              + f" | {average(talks, 1, **how(name)):.0%} | {sum(R.WEIGHT[i] * (len(t) - 1) for i, t in talks.items()):.1f} |")
    first = sum(R.WEIGHT[i] for i, t in path.items() if R.LOSS[i][t[0][1]] <= FITS), sum(R.WEIGHT[i] for i, t in both.items() if R.LOSS[i][t[0][1]] <= FITS)
    print(f"The first advice fits {first[0]:.0%} of families with one guess, and {first[1]:.0%} with the half for their own answer")
    for w, r in ((1, 1), (2, 1)):
        print(f"What to do for each answer, if some mix up the halves ({w} times as fast after advice that doesn't fit): "
              + ", ".join(f"{m:.0%}: ${average(both, wrong=w, right=r, mixed=m):,.0f}" for m in (0, .1, .2, .3, .5)))
    print(f"Saying what to do for each answer is no better than one guess once everyone leaves {break_even(both, average(path)):.1f} times as fast")
    print("\n| If this were true | A best guess with every question | What to do for each answer |\n|---|---:|---:|")
    others = {"Hard fixes get done at the published rates": followed(PUBLISHED), "14% of every hard fix gets done": followed(WORST),
              **{name: R.losses(people) for name, people in R.other_rules().items() if name != "Our rules"}}
    for name, loss in others.items():
        print(f"| {name} | ${average(path, loss=loss):,.0f} | ${average(both, loss=loss):,.0f} |")


if __name__ == "__main__":
    main()
