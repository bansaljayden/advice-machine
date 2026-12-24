"""Real people are messier than the ten in mistakes.py. Two questions:

two:    what if many people make two mistakes at once?
honest: what if some people make their answers sound better than the truth?

Each is run twice: with an adviser who knows nothing about it, and with one
who plans for it. The gap is what it would be worth to build it in.

How many people make two mistakes, and how often people shade an answer, are
guesses, so both are tried at several levels.

Run: python experiments/messier.py   (about two minutes)
"""

import os
import sys
from itertools import combinations

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import talk as T  # noqa: E402
from mistakes import ADVICE, EFFORT, PEOPLE, yearly_cost  # noqa: E402

# Pairs that contradict each other: spare savings or a balance left on purpose,
# in someone who can't cover their bills.
NEVER = {("D", "H"), ("C", "H")}
SOUNDS_BEST = {"full": 0, "last": 0, "why": 0, "when": 1, "late": 1, "deal": 1, "savings": 1, "bills": 2,
               "bigger": 0}


class Crowd(T.Adviser):
    """An adviser for any list of people: name -> (share, losses, answer chances)."""

    def __init__(self, crowd):
        super().__init__()
        self.people = list(crowd)
        self.shares = {p: c[0] for p, c in crowd.items()}
        self.losses = {p: c[1] for p, c in crowd.items()}
        self._loss = [[self.losses[p][a] for p in self.people] for a in self.advice]
        self._none = [self.losses[p]["nothing"] for p in self.people]
        self._likely = {q: [[crowd[p][2][q][a] for p in self.people] for a in range(len(self.questions[q].answers))]
                        for q in self.keys}

    def meet(self, adviser, choices):
        """Send this crowd through someone else's plan and advice. Returns
        (loss, share with a mistake who end with their best advice, questions)."""
        loss = right = wrong = asked = 0.0
        todo = [((), [self.shares[p] for p in self.people], list(self.kinds.values()))]
        best = [min(self.losses[p], key=self.losses[p].get) for p in self.people]
        while todo:
            point, w, stay = todo.pop()
            q, say = choices[point], adviser.recommend(point)
            still = [s * (1 - self.leaves(k, q, not point)) for s, k in zip(stay, self.kinds)] if q else [0.0]
            gone = sum(stay) - sum(still)
            loss += gone * sum(x * self.losses[p][say] for x, p in zip(w, self.people))
            right += gone * sum(x for x, b in zip(w, best) if b == say != "nothing")
            wrong += gone * sum(x for x, b in zip(w, best) if b != "nothing")
            if q:
                loss += self.cost(q) * sum(w) * sum(still)
                asked += sum(w) * sum(still)
                for a, row in enumerate(self._likely[q]):
                    todo.append((self.after(point, q, a), [x * y for x, y in zip(w, row)], still))
        return loss, right / wrong, asked


def ways():
    return {q: T.QUESTIONS[q].chances for q in T.QUESTIONS}


def two_mistakes(share):
    """A `share` of the people with a mistake have a second one. They answer
    each question like one or the other, half the time each."""
    chances, base = ways(), T.Adviser()
    crowd = {p: (base.shares[p] * (1 if p == "A" else 1 - share), base.losses[p], {q: chances[q][p] for q in chances})
             for p in base.people}
    pairs = [x for x in combinations([p for p in PEOPLE if p != "A"], 2) if x not in NEVER]
    weight = {x: base.shares[x[0]] * base.shares[x[1]] for x in pairs}
    total = sum(weight.values())
    for x, y in pairs if share else ():
        costs = {a: yearly_cost(PEOPLE[x], a) + yearly_cost(PEOPLE[y], a) - EFFORT * (a != "nothing") for a in ADVICE}
        crowd[x + y] = (share * (1 - base.shares["A"]) * weight[x, y] / total,
                        {a: c - min(costs.values()) for a, c in costs.items()},
                        {q: tuple((i + j) / 2 for i, j in zip(chances[q][x], chances[q][y])) for q in chances})
    return Crowd(crowd)


def shaded(share, how_often=0.5):
    """A `share` of people swap an answer for the best-sounding one, `how_often`
    of the times it isn't already that."""
    chances, base, crowd = ways(), T.Adviser(), {}
    for p in base.people:
        crowd[p] = (base.shares[p] * (1 - share), base.losses[p], {q: chances[q][p] for q in chances})
        rosy = {}
        for q in chances:
            row = list(chances[q][p])
            if q in SOUNDS_BEST:
                row = [(1 - how_often) * x for x in row]
                row[SOUNDS_BEST[q]] += how_often
            rosy[q] = tuple(row)
        crowd[p + ", shading"] = (base.shares[p] * share, base.losses[p], rosy)
    return Crowd(crowd)


def compare(name, crowds):
    base = T.Adviser()
    _, choices = base.plan(as_you_go=True)
    tip = base.recommend(())
    print(f"\n| {name} | One tip | Our adviser | Gets the best fix | One who plans for it | Gets the best fix |")
    print("|---|---:|---:|---:|---:|---:|")
    for share, crowd in crowds:
        one = sum(crowd.shares[p] * crowd.losses[p][tip] for p in crowd.people)
        loss, right, _ = crowd.meet(base, choices)
        value, better = crowd.plan(as_you_go=True)
        again, right2, asked = crowd.meet(crowd, better)
        assert abs(value - again) < 1e-6
        print(f"| {share:.0%} | ${one:.0f} | ${loss:.0f} | {right:.0%} | ${value:.0f} | {right2:.0%} |"
              f"   opens with {better[()]}, {asked:.1f} questions", flush=True)


if __name__ == "__main__":
    compare("People with a mistake who have a second one", [(s, two_mistakes(s)) for s in (0, 0.25, 0.5, 1)])
    compare("People who shade their answers", [(s, shaded(s)) for s in (0, 0.26, 0.5, 1)])
