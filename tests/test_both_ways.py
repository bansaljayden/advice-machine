"""Checks for experiments/both_ways.py and the instructions that go with it.

- The planner against trying every plan on small made-up problems.
- One best guess with every question gives the same loss as real_families.py.
- The other ways against 40,000 people walking through the talk one at a time.
- Every answer in the written instructions comes with the plan's own advice.

Run from the repo folder: python -m unittest discover tests     (needs numpy)
"""

import os
import sys
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "experiments")]

import both_ways as B  # noqa: E402
import in_words as W  # noqa: E402
import real_families as R  # noqa: E402
from leaving import chance  # noqa: E402
from talk import KINDS, LEAVE, OPENING, QUESTION_COST  # noqa: E402


def try_everything(asks, loss, weight, rows, stay, asked):
    """The best plan's loss when people who leave do the best advice for their own answer."""
    total = sum(stay.values())
    best = (weight[rows] @ loss[rows]).min() * total
    for q, (effort, answers) in enumerate(asks):
        if q in asked:
            continue
        after = {k: s * (1 - chance(k, not asked, effort)) for k, s in stay.items()}
        left = sum(after.values())
        v = QUESTION_COST * effort * weight[rows].sum() * left
        for a in set(answers[rows]):
            group = rows[answers[rows] == a]
            v += (weight[group] @ loss[group]).min() * (total - left) + try_everything(asks, loss, weight, group, after, asked | {q})
        best = min(best, v)
    return best


class BothWaysTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = B.everyone()

    def test_planner_against_trying_everything(self):
        rng = np.random.default_rng(6)
        for _ in range(20):
            n = 12
            asks = [(e, rng.integers(0, k, n)) for e, k in ((1, 2), (1.5, 3), (2.5, 2), (1, 2))]
            loss, weight = rng.exponential(300, (n, 4)), rng.dirichlet(np.ones(n))
            tree = B.EitherWay(asks, loss, weight, 1)
            self.assertAlmostEqual(tree.points[frozenset()][0] + weight @ loss.min(1),
                                   try_everything(asks, loss, weight, np.arange(n), dict(KINDS), frozenset()), places=6)

    def test_one_guess_is_the_path(self):
        talks = R.everyone()[0]["Built from families, chat only"]
        ours = self.out[list(B.WAYS)[0]]
        for i in range(0, len(R.ROWS), 7):
            self.assertAlmostEqual(B.lose(i, ours[i])[0], R.lose(i, talks[i])[0], places=8)

    def test_against_people_one_at_a_time(self):
        rng = np.random.default_rng(12)
        people, kinds = rng.choice(len(R.ROWS), size=40000, p=R.WEIGHT), rng.choice(list(KINDS), size=40000, p=list(KINDS.values()))
        for name, how in ((list(B.WAYS)[1], {"wrong": 1}), (list(B.WAYS)[2], {"wrong": 1}), (list(B.WAYS)[2], {"wrong": 3, "mixed": .2})):
            silent, x = B.WAYS[name][1] == "wait", []
            for i, kind in zip(people, kinds):
                paid, talk = 0, self.out[name][i]
                for n, (effort, advice, others) in enumerate(talk):
                    if effort is None:
                        break
                    go = 1 - (1 - LEAVE[kind] * effort) * (1 - (0 if n else OPENING[kind]))
                    if R.LOSS[i][advice] > 25 and not (silent and n == 0):
                        go = min(1, go * how["wrong"])
                    if rng.random() < go:
                        if rng.random() < how.get("mixed", 0):
                            advice = others[rng.integers(len(others))]
                        break
                    paid += QUESTION_COST * effort
                x.append(paid + R.LOSS[i][advice])
            self.assertLess(abs(np.mean(x) - B.average(self.out[name], silent=silent, **how)), 4 * np.std(x) / len(x) ** .5, name)

    def test_saying_both_wins(self):
        path, _, both, again = self.out.values()
        for wrong, right in B.SPEEDS.values():
            self.assertLess(B.average(both, wrong=wrong, right=right), B.average(path, wrong=wrong, right=right) - 40)
        self.assertLess(B.average(both, mixed=.2), B.average(path))
        self.assertLess(abs(B.average(again) - B.average(both)), 20)
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            words = f.read()
        fast = [B.average(x, wrong=2) for x in (path, both)]
        self.assertIn(f"the loss goes from ${B.average(path):,.0f} to ${B.average(both):,.0f}.", words)
        self.assertIn(f"twice as fast after advice that doesn't fit, it goes from ${fast[0]:,.0f} to ${fast[1]:,.0f}", words)
        times = B.break_even(both, B.average(path))
        self.assertAlmostEqual(B.average(both, faster=times), B.average(path), places=1)

    def test_instructions(self):
        for train in (R.OTHERS, R.REST):
            tree, lines = R.chat(train, [])[1], W.either_way(train).split("\n\nHow to talk")[0].splitlines()[1:]
            asks, checked = [(q, words) for q, (_, _, words) in R.ASK.items()], 0
            self.assertEqual(lines[0], "Ask: " + asks[tree.points[frozenset()][2]][0])
            at = {-1: frozenset()}
            for line in lines[1:]:
                depth = (len(line) - len(line.lstrip())) // 2
                answer, rest = line.strip()[2:].split(": ", 1)
                before = at[depth - 1]
                _, advice, q = tree.points[before]
                after = before | {(q, asks[q][1].index(answer))}
                _, advice, then = tree.points.get(after, (None, advice, None))
                self.assertTrue(rest.startswith(W.SAY[R.NAMES[advice]] + "."), line)
                self.assertTrue(rest.endswith("That's your advice." if then is None else asks[then][0]), line)
                at[depth], checked = after, checked + 1
            self.assertGreater(checked, 20)


if __name__ == "__main__":
    unittest.main()
