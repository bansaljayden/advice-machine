"""python -m unittest tests.test_cut_off"""

import csv
import os
import sys
import unittest

try:
    import numpy as np
    import pandas as pd
except ImportError:
    raise unittest.SkipTest("needs numpy and pandas")

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
for folder in ("evidence", "experiments"):
    sys.path.insert(0, os.path.join(ROOT, folder))

import cut_off as K  # noqa: E402
import no_card as C  # noqa: E402
import number_or_price as N  # noqa: E402
import safety as S  # noqa: E402

AFTER, DURING, EITHER = "the four months after they paid", "the four months in which they paid", "something new: a closed account or a lower limit"


def text(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


def figures():
    with open(K.OUT, encoding="utf-8", newline="") as f:
        return {(r["when"], r["who"], r["what"], r["people"]): tuple(100 * float(r[k]) for k in ("value", "low", "high")) for r in csv.DictReader(f)}


def interview(family, when, card, closed=0, cut=0, score=2):
    return {"family": family, "when": when, "weight": 1.0, "N1_1": 1, "score": score, "card": card, "closed": closed, "cut": cut, "either": float(closed or cut)}


class ByHand(unittest.TestCase):
    def test_something_new(self):
        """It has to be neither the time before. The second one had it before, and the third never says if they paid."""
        rows = [interview(1, 0, 2000), interview(1, 4, 1000), interview(1, 8, 900, closed=1), interview(2, 0, 2000), interview(2, 4, 1500, cut=1), interview(2, 8, 1500, cut=1),
                interview(3, 0, 2000), interview(3, 4, np.nan), interview(3, 8, 0), interview(4, 0, 900), interview(4, 4, 0), interview(4, 8, 0)]
        r = K.in_a_row(pd.DataFrame(rows), 3)
        self.assertEqual(r[["family", "paid"]].values.tolist(), [[1, True], [2, False]])
        self.assertEqual(K.new(r, "either", "2", "3").fillna(-1).tolist(), [1, -1])
        self.assertEqual(K.new(r, "cut", "2", "3").fillna(-1).tolist(), [0, -1])
        self.assertEqual(K.new(r, "either", "", "2").fillna(-1).tolist(), [0, 1])

    def test_the_others_are_made_alike(self):
        """The ones who paid have score 2 and owed $2,000. Of the others like that 1 in 4 had something new, and of the ones with score 1 all did."""
        rows = []
        for k in range(40):
            rows += [interview(k, 0, 2000), interview(k, 4, 500), interview(k, 8, 500, closed=int(k % 2 == 0))]
            rows += [interview(100 + k, 0, 2000), interview(100 + k, 4, 2000), interview(100 + k, 8, 2000, closed=int(k % 4 == 0))]
            rows += [interview(200 + k, 0, 2000, score=1), interview(200 + k, 4, 2000, score=1), interview(200 + k, 8, 2000, closed=1, score=1)]
        r = K.in_a_row(pd.DataFrame(rows), 3)
        n, others, (paid, like, gap) = K.like(r, K.new(r, "either", "2", "3"), r["paid"])
        self.assertEqual((n, others), (40, 80))
        self.assertEqual([round(x[0], 9) for x in (paid, like, gap)], [0.5, 0.25, 0.25])


class TheFigures(unittest.TestCase):
    def setUp(self):
        self.f = figures()

    def test_the_predictions(self):
        paid, gap, zero = (self.f[AFTER, who, EITHER, n] for who, n in (("paid it down", "994"), ("the gap", "994"), ("the gap, owes nothing any more", "419")))
        self.assertEqual([paid[0] < 5, gap[0] <= 1, gap[2] < 3, zero[0] <= 1], [True] * 4)
        self.assertGreater(paid[0], 4.95)        # by a hair

    def test_the_text_has_them(self):
        notes = text("NOTES.md").split("### 2026-12-30. zzzz: ")[1].split("\n### ")[0]
        cell = lambda *key: "{:.1f} ({:.1f} to {:.1f})".format(*self.f[key]).replace("-0.0", "0.0")
        for name, when, n, who in (("After they paid it down (994 people)", AFTER, "994", ("paid it down", "the others", "the gap")), ("After they paid all of it (419 people)", AFTER, "419", ("owes nothing any more", "the others", "the gap, owes nothing any more")),
                                   ("While they paid it down (2,418 answers)", DURING, "2418", ("paid it down", "the others", "the gap"))):
            self.assertIn(f"| {name} | " + " | ".join(cell(when, w, EITHER, n) for w in who) + " |", notes)
        self.assertEqual([C.after_paying(x) for x in ("paid it down", "owes nothing any more", "paid part of it")], [(5, 5), (2, 5), (7, 5)])
        self.assertIn(f'"{C.if_they_take_it(True)}"', text("NOTES.md"))
        self.assertIn(f'"{C.HOW_LIKELY}"', text("NOTES.md"))
        self.assertIn("Of 100 people who paid a card down, 5 said in the next four months that a lender had closed one of their accounts or cut a limit, and it was 5 of 100 for the ones who'd owed as much and didn't pay", text("README.md"))


class IfItDid(unittest.TestCase):
    def test_no_chance_and_certain(self):
        y, gone = S.Years(years=1000), S.Years(years=1000, **C.NO_CARD)
        for g in (y.extra >= y.owed, y.extra < y.owed):
            better = C.if_paying_costs_it(y, gone, g)
            self.assertAlmostEqual(better[0], y.share(N.price_says_pay(y), g), places=9)
            keep, pay = np.zeros_like(y.extra), y.most()
            by_hand = N.interest(gone, pay) - N.interest(y, keep) > N.PRICE * (N.short(gone, pay) - N.short(y, keep))
            self.assertAlmostEqual(better[-1], y.share(by_hand, g), places=9)
            self.assertTrue(all(a >= b - 1e-12 for a, b in zip(better, better[1:])))        # the likelier it is, the fewer should pay
        self.assertEqual(C.up_to([0.9, 0.5, 0.49]), 1)
        self.assertIsNone(C.up_to([0.4]))

    def test_one_familys_line(self):
        """Just under its own line paying is better, and just over it keeping the money is."""
        y, gone = S.Years(years=1000), S.Years(years=1000, **C.NO_CARD)
        keep, pay = np.zeros_like(y.extra), y.most()
        stays, goes = (N.interest(a, pay) - N.interest(y, keep) - N.PRICE * (N.short(a, pay) - N.short(y, keep)) for a in (y, gone))
        line = C.own_line(y, gone)
        gain = lambda chance: (1 - chance / 100) * stays + chance / 100 * goes
        between = (line > 0) & (line < 100)
        self.assertTrue(between.sum() > 100)
        self.assertTrue((gain(line - 0.5)[between] > 0).all() and (gain(line + 0.5)[between] < 0).all())
        self.assertTrue((stays[line == 0] <= 1e-9).all() and (goes[line == 100] > 0).all())
        self.assertEqual(C.quarters(np.array([3.0, 1, 2, 4]), np.ones(4)), [1, 2, 3])

    def test_the_table(self):
        y, gone = S.Years(), S.Years(**C.NO_CARD)
        clears, says = y.extra >= y.owed, N.number_says_pay(y)
        notes = text("NOTES.md").split("### 2026-12-30. zzzz: ")[1].split("\n### ")[0]
        held = []
        for name, g in (("Could clear the card (251)", clears), ("Would use all of their extra cash (135)", ~clears), ("Could clear it, and their own number says pay (111)", clears & says)):
            better = C.if_paying_costs_it(y, gone, g)
            keep, pay = C.what_paying_does(y, g)[0], C.what_paying_does(gone, g)[1]
            self.assertIn(f"| {name} | {100 * keep:.1f}% and {100 * pay:.1f}% | {100 * better[0]:.0f}% | {100 * better[-1]:.0f}% | {C.up_to(better)} in 100 |", notes)
            held.append(C.up_to(better))
        self.assertTrue(held[0] >= 80 and held[1] < 20)        # the last two predictions
        self.assertEqual([round(100 * x) for x in C.how_much(gone, ~clears)], [74, 22, 4])
        quarter, half, _ = C.quarters(C.own_line(y, gone)[clears], y.weight[clears])
        self.assertIn(f"still do better paying at $1.13 at a chance of {held[0]} in 100, but for a quarter of them it stops at {quarter:.0f}.", text("README.md"))
        self.assertTrue(half >= held[0])


if __name__ == "__main__":
    unittest.main()
