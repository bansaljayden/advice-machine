"""Checks for experiments/real_families.py and in_words.py.

- The planner against trying every plan on small made-up problems.
- Its expected loss against following the plan with every family it was built from.
- Nobody is advised by an adviser that saw them.
- Each family's record plus its own private facts gives back the same person.
- The sums in the instructions against mistakes.py.
- The questions the thirty families were asked against the plan.
- README.md's table of advisers against the script.

Run from the repo folder: python -m unittest discover tests     (needs numpy)
"""

import csv
import os
import sys
import unittest
from collections import Counter

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "experiments")]

import in_words as W  # noqa: E402
import real_families as R  # noqa: E402
from families import money  # noqa: E402
from leaving import chance, lost  # noqa: E402
from mistakes import yearly_cost  # noqa: E402
from talk import KINDS, QUESTION_COST, QUESTIONS  # noqa: E402


README = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()


def try_everything(asks, loss, weight, rows, stay, asked):
    """The best plan's loss, with no shortcuts."""
    sums = weight[rows] @ loss[rows]
    here = sums.min()
    best = here * sum(stay.values())
    for q, (effort, answers) in enumerate(asks):
        if q in asked:
            continue
        after = {k: s * (1 - chance(k, not asked, effort)) for k, s in stay.items()}
        v = here * (sum(stay.values()) - sum(after.values())) + QUESTION_COST * effort * weight[rows].sum() * sum(after.values())
        for a in set(answers[rows]):
            v += try_everything(asks, loss, weight, rows[answers[rows] == a], after, asked | {q})
        best = min(best, v)
    return best


class RealFamiliesTests(unittest.TestCase):
    def test_planner_against_trying_everything(self):
        rng = np.random.default_rng(5)
        for _ in range(20):
            n = 12
            asks = [(e, rng.integers(0, k, n)) for e, k in ((1, 2), (1.5, 3), (2.5, 2), (1, 2))]
            loss, weight = rng.exponential(300, (n, 4)), rng.dirichlet(np.ones(n))
            tree = R.Tree(asks, loss, weight, 1)
            small = weight @ loss.min(1)
            self.assertAlmostEqual(tree.points[frozenset()][0] + small,
                                   try_everything(asks, loss, weight, np.arange(n), dict(KINDS), frozenset()), places=6)

    def test_expected_loss_against_following_the_plan(self):
        talks, tree = R.chat(R.OTHERS, R.OTHERS)
        w = R.WEIGHT[R.OTHERS] / R.WEIGHT[R.OTHERS].sum()
        followed = sum(x * R.lose(i, talks[i])[0] for x, i in zip(w, R.OTHERS))
        self.assertAlmostEqual(followed, tree.points[frozenset()][0] + w @ R.LOSS[R.OTHERS].min(1), places=6)

    def test_readme_table(self):
        out = R.everyone()[0]
        for row, name in (("The best single tip for everyone", "The best single tip for everyone"),
                          ("Part 2's adviser, built from ten people", "The ten-person adviser"),
                          ("Built from families", "Built from families, chat only"),
                          ("Built from families, and it can see the card record", "Built from families, with the card record")):
            asked = sum(R.WEIGHT[i] * (len(talk) - 1) for i, talk in out[name].items())
            words = f"| {row} | ${R.average(out[name]):,.0f} | {asked:.1f} |".replace(" 0.0 |", " 0 |")
            self.assertTrue(words in README, words)

    def test_nobody_is_advised_by_an_adviser_that_saw_them(self):
        self.assertEqual(len(R.OTHERS) + len(R.DRAWN), len(R.ROWS))
        self.assertFalse(set(R.OTHERS) & set(R.DRAWN.values()))
        for n, i in list(R.DRAWN.items())[:5]:
            who = R.near(i, R.OTHERS)
            self.assertEqual(len(set(who)), R.NEAREST)
            self.assertLessEqual(set(who), set(R.OTHERS))
        self.assertEqual(set(R.GROUP), set(range(R.GROUPS)))

    def test_record_and_private_facts_give_back_the_person(self):
        for i, person in enumerate(R.PEOPLE):
            self.assertEqual(R.like(i, i), person, i)

    def test_answers_by_rule(self):
        for r in R.ROWS:
            for q, x in QUESTIONS.items():
                self.assertIn(R.by_rule(q, r), x.answers)

    def test_words(self):
        path = W.path()
        self.assertIn("1,043", path)
        self.assertGreater(path.count("That's your advice."), 5)
        works = {"savings": lambda p: p.extra_savings >= p.owed, "three_year": lambda p: p.room, "lower_rate": lambda p: p.approved,
                 "counselor": lambda p: p.stuck, "separate": lambda p: p.other_way}
        for n, i in R.DRAWN.items():
            lines, p = W.sums(n).split("\n")[1:6], R.PEOPLE[i]
            for (a, fits), line in zip(works.items(), lines):
                if fits(p):
                    saves = yearly_cost(p, "nothing") - yearly_cost(p, a)
                    self.assertTrue(line.endswith(": " + (money(saves) if saves >= 1 else "nothing")), (n, a, saves, line))
            self.assertEqual("Missed a payment" in W.record(n), R.ROWS[i]["missed_a_card_payment"] == "True")

    def test_saved_answers_match_the_plan(self):
        with open(os.path.join(ROOT, "evidence", "assistants", "families_adviser.csv"), encoding="utf-8") as f:
            saved = Counter((r["version"], int(r["family"])) for r in csv.DictReader(f))
        for version in ("path", "sums"):
            talks = R.answered(version)
            for n, i in R.DRAWN.items():
                self.assertEqual(len(talks[i]) - 1, saved[version, n], (version, n))


if __name__ == "__main__":
    unittest.main()
