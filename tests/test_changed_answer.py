"""python -m unittest tests.test_changed_answer"""

import os
import sys
import unittest

try:
    import numpy as np
except ImportError:
    raise unittest.SkipTest("needs numpy")

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "experiments"))

import changed_answer as C  # noqa: E402


def text(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


class WhatItsWorth(unittest.TestCase):
    def test_by_asking_a_million_people(self):
        rng = np.random.default_rng(1)
        n = 1_000_000
        for kinds in (C.slips(C.seen()), C.no_side(C.seen())):
            kind = rng.choice(len(kinds), n, p=np.array([k for k, _ in kinds]) / sum(k for k, _ in kinds))
            debts = np.array([d for _, d in kinds])
            turned = (kind == 0) & (rng.random(n) < 0.2)
            for before, after in C.ASKED:
                said = (rng.random((n, before)) >= debts[kind][:, None]).all(1)
                then = (rng.random((n, after)) < np.where(turned, debts[-1], debts[kind])[:, None]).all(1)
                self.assertAlmostEqual((said & then & turned).sum() / (said & then).sum(), C.really_turned(kinds, 0.2, before, after), delta=0.01)
                self.assertAlmostEqual((said & then).sum() / said.sum(), C.test_size(kinds, 0.2, before, after)[1], delta=0.004)

    def test_nobody_is_ever_wrong(self):
        """If every answer shows the real view, everyone who changes was turned."""
        self.assertEqual([C.really_turned([(0.5, 0), (0.5, 1)], 0.1, b, a) for b, a in C.ASKED], [1] * 4)
        self.assertEqual(C.test_size([(0.5, 0), (0.5, 1)], 0.1, 1, 1)[:2], (0, 0.1))

    def test_how_many_people(self):
        """With that many in each group, 8 of 10 tests find it."""
        n = C.in_each_group(0.223, 0.323)
        self.assertEqual(n, 308)
        rng = np.random.default_rng(2)
        a, b = rng.binomial(n, 0.223, 200_000) / n, rng.binomial(n, 0.323, 200_000) / n
        found = abs(b - a) > 1.96 * np.sqrt((a * (1 - a) + b * (1 - b)) / n)
        self.assertAlmostEqual(found.mean(), 0.8, delta=0.01)

    def test_the_text_has_them(self):
        notes = text("NOTES.md").split("### 2026-12-30. yyyy: ")[1].split("\n### ")[0]
        slips, none = C.slips(C.seen()), C.no_side(C.seen())
        names = {(1, 1): "Once before, once after", (1, 2): "Once before, twice after", (2, 1): "Twice before, once after", (2, 2): "Twice before, twice after"}
        for asked, name in names.items():
            row = f"| {name} | " + " | ".join(f"{100 * C.really_turned(slips, t, *asked):.0f}" for t in C.TURNS) + f" | {100 * C.really_turned(none, 0.1, *asked):.0f} |"
            self.assertIn(row, notes)
            sizes = " | ".join(str(C.test_size(kinds, 0.1, *asked)[2]) for kinds in (slips, none))
            self.assertIn(f"| {name} | {sizes} |", notes)
        self.assertLess(C.really_turned(slips, 0.1, 1, 1), 0.5)         # prediction 6 held
        self.assertLess(C.really_turned(slips, 0.1, 1, 2), 0.75)        # prediction 7 didn't
        alone = C.seen()["from savings to debts in four months"]
        ours, clear = C.like_ours()
        self.assertEqual((round(100 * ours), round(100 * clear)), (10, 7))
        self.assertEqual([C.in_each_group(alone, alone + gap) for gap in (0.1, 0.2)], [308, 82])
        self.assertIn("A gap of 10 points takes 308 people in each group, and a gap of 20 takes 82.", notes)
        readme = text("README.md")
        between = lambda *asked: f"{100 * C.really_turned(none, 0.1, *asked):.0f} to {100 * C.really_turned(slips, 0.1, *asked):.0f}"
        self.assertIn(f"only {between(1, 1)} of 100 who change were turned by the talk", readme)
        self.assertIn(f"on two days after it, it's {between(2, 2)}.", readme)
        self.assertIn(f"({between(2, 2, 1)} if they all do)", readme)

    def test_repeating_themselves(self):
        """If everyone repeats their first answer, asking twice before the talk is worth as much as asking once."""
        for kinds in (C.slips(C.seen()), C.no_side(C.seen())):
            self.assertAlmostEqual(C.really_turned(kinds, 0.1, 2, 2, repeats=1), C.really_turned(kinds, 0.1, 1, 2))
            self.assertTrue(C.really_turned(kinds, 0.1, 2, 2, 1) < C.really_turned(kinds, 0.1, 2, 2, 0.5) < C.really_turned(kinds, 0.1, 2, 2))
        self.assertEqual([round(x, 1) for k in (C.slips(C.seen()), C.no_side(C.seen())) for x in C.fewer(k)], [4.0, 3.2, 3.3, 2.6])


if __name__ == "__main__":
    unittest.main()
