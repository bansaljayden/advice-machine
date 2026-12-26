"""Checks for experiments/choice.py and experiments/leaving.py.

- The formulas against made-up people, one at a time.
- What each way of talking has to give when everyone, or no one, has a use for the money.
- The models' guesses about leaving against the saved answers.
- Following the plan point by point against the planner's own number.
- README.md's table and claims against the code.

Run from the repo folder: python -m unittest discover tests
"""

import csv
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "experiments")]

import choice as C  # noqa: E402
import leaving as L  # noqa: E402
from mistakes import loss_table  # noqa: E402

README = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()


class ChoiceTests(unittest.TestCase):
    def test_against_made_up_people(self):
        for setting in ((.4, .3, .2, .5), (.2, 1, .4, .25), (.7, .6, .1, 1)):
            for way, exact in C.losses(*setting).items():
                self.assertAlmostEqual(C.simulate(way, *setting, n=60_000), exact, delta=6, msg=(setting, way))

    def test_costs(self):
        habit, needs = C.costs()
        row = loss_table()["D"]
        self.assertAlmostEqual(habit["nothing"], row["nothing"])
        self.assertAlmostEqual(habit["lower_rate"], row["lower_rate"])
        self.assertEqual(habit["savings"], 0)
        # Paying the card and then borrowing the same amount at 29% costs more than doing nothing.
        self.assertGreater(needs["savings"], needs["nothing"])

    def test_ends(self):
        habit, needs = C.costs()
        nobody = C.losses(0, 1, 0, 1)
        self.assertEqual((nobody["tell"], nobody["unless"], nobody["both"]), (0, 0, 0))
        everybody = C.losses(1, 1, 1, 1)
        self.assertAlmostEqual(everybody["tell"], needs["savings"])
        self.assertAlmostEqual(everybody["unless"], needs["nothing"])
        self.assertEqual(everybody["both"], 0)

    def test_readme_table(self):
        for reason in (.2, .4, .6):
            row = C.losses(reason, .3, .2, .5)
            cells = " | ".join(f"${row[w]:.0f}" for w in ("tell", "unless", "both", "both, ask"))
            self.assertIn(f"| {reason:.0%} | {cells} |", README)

    def test_readme_claims(self):
        grid = [i / 20 for i in range(21)]
        n = rule = asking = 0
        for r in grid[1:-1]:
            for f in grid:
                for x in grid:
                    for p in grid:
                        row = C.losses(r, f, x, p)
                        n += 1
                        rule += (row["tell"] < row["both"]) == ((1 - r) * x > r)
                        asking += row["both, ask"] < row["both"] - 1e-9
        self.assertIn(f"{n:,} settings", README)
        self.assertIn(f"right in {rule / n:.0%} of", README)
        self.assertIn(f"helps in {asking / n:.0%} of", README)


class LeavingTests(unittest.TestCase):
    def test_guesses(self):
        with open(os.path.join(ROOT, "evidence", "ai_leaving.csv"), encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 9)
        sums = {m: sum(float(r["why"]) for r in rows if r["model"] == m) for m in ("1a", "1b", "3")}
        self.assertAlmostEqual(L.guesses()["why"], (sums["1a"] + sums["1b"]) / 1200 + sums["3"] / 600)

    def test_plan_with_the_models_guess(self):
        adviser = L.ways()["The language models' guess"]
        value, choices = adviser.plan(as_you_go=True)
        self.assertAlmostEqual(L.loss_if_wrong_guesses_annoy(adviser, choices), value, places=6)
        self.assertIn(f"| The language models' guess | ${adviser.plan()[0]:.0f} | ${value:.0f} |", README)

    def test_readme_wrong_guesses(self):
        value, choices = L.OURS.plan(as_you_go=True)
        for (wrong, right), words in {(1.6, .8): "raises our plan's loss to", (4, 1): "our plan would lose"}.items():
            loss = L.loss_if_wrong_guesses_annoy(L.OURS, choices, wrong, right)
            self.assertIn(f"{words} ${loss:.0f}", README)


if __name__ == "__main__":
    unittest.main()
