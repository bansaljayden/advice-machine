"""Tests for experiments/two_questions.py. Run from the main folder: python -m unittest discover tests   (needs numpy)"""

import os
import sys
import unittest

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
for folder in (os.path.join(ROOT, "experiments"), os.path.join(ROOT, "evidence"), ROOT):
    sys.path.insert(0, folder)

import one_rule as R
import two_questions as Q


def text(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


class ByHand(unittest.TestCase):
    """Two of the amounts matter and the rest get nothing: $0 is best at the lowest price and $20,000 at the other two."""

    def setUp(self):
        self.got = np.zeros((len(Q.AMOUNTS), 3))
        self.got[0], self.got[-1] = (90, 30, 0), (60, 60, 60)

    def test_one_amount_and_asking(self):
        self.assertEqual(Q.one_amount(self.got), (20000, 60))
        self.assertEqual(Q.asked(self.got), ([0, 20000, 20000], 70))
        # never right: at $0.58 it picks $20,000 and gets 60, at the others half the time $0 (30, 0) and half $20,000
        self.assertAlmostEqual(Q.asked(self.got, 0)[1], (60 + 45 + 30) / 3)
        self.assertAlmostEqual(Q.asked(self.got, .5)[1], (70 + 45) / 2)
        self.assertAlmostEqual(Q.has_to_be_right(self.got, 60), .6)


class InTheNotes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = {card: Q.table(card) for card in Q.CARDS}
        cls.spending = {card: Q.table(card, how=R.rule) for card in Q.CARDS}

    def test_the_same_as_the_rule(self):
        y = Q.S.Years()
        worth = R.Worth(y)
        self.assertAlmostEqual(self.t["a card works"][0][Q.AMOUNTS.index(R.BETTER), 1], np.average(worth(R.by_pay(y), Q.PAID, 1.13), weights=y.weight))

    def test_the_table(self):
        notes = text("NOTES.md")
        for t, amounts in ((self.t, (0, 1000, 2000, 3000, 5000, 8000, 10000)), (self.spending, (0, 1000, 2000, 5000, 8000, 10000, 15000))):
            for keep in amounts:
                i = Q.AMOUNTS.index(keep)
                cells = [f"${t[c][0][i].mean():,.0f} ({', '.join(f'{x:.0f}' for x in t[c][1][i])})" for c in Q.CARDS]
                self.assertIn(f"\n| ${keep:,} | {' | '.join(cells)} |\n", notes)

    def test_the_sentences(self):
        notes, readme = text("NOTES.md"), text("README.md")
        rule, five, ten = (Q.AMOUNTS.index(k) for k in (R.BETTER, 5000, 10000))
        works, gone = (self.t[c][0] for c in Q.CARDS)
        self.assertEqual(Q.one_amount(gone)[0], 5000)
        self.assertIn(f"keeping $5,000 on top is worth ${gone[five].mean() - gone[rule].mean():.0f} a year more than keeping $2,000", readme)
        self.assertIn(f"asking what being short costs them is worth ${Q.asked(works)[1] - works[rule].mean():.0f} a year at most", readme)
        works, gone = (self.spending[c][0] for c in Q.CARDS)
        self.assertIn(f"$10,000 on top is worth ${gone[ten].mean() - gone[rule].mean():.0f} a year more", notes)
        self.assertIn("it's worth ${:.0f} a year at most, and ${:.0f} if the answer is right 8 times in 10".format(Q.asked(works)[1] - works[rule].mean(), Q.asked(works, .8)[1] - works[rule].mean()), notes)
        self.assertIn("It has to be right {:.0f}% of the time".format(100 * Q.has_to_be_right(works, Q.one_amount(works)[1])), notes)


if __name__ == "__main__":
    unittest.main()
