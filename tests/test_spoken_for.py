"""python -m unittest tests.test_spoken_for"""

import contextlib
import io
import itertools
import os
import sys
import unittest
from types import SimpleNamespace

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "experiments"))

import in_dollars as D  # noqa: E402
import one_question as O  # noqa: E402
import safety as S  # noqa: E402
import short_prices as P  # noqa: E402
import spoken_for as F  # noqa: E402


class MadeUp(unittest.TestCase):
    def test_what_is_left(self):
        y = SimpleNamespace(locked=np.array([1000.0, 1000.0]))
        gap = np.array([[0.0, 600.0, 900.0], [0.0, 600.0, 900.0]])
        np.testing.assert_array_equal(F.left(gap, y, np.array([400.0, 1000.0])), [[0, 0, 300], [0, 600, 900]])

    def test_the_bills(self):
        family = lambda loans, food: {"home_and_loans": loans, "food": food}
        y = SimpleNamespace(families=[family(1500, 600), family(9000, 600)], income=np.array([60000.0, 60000.0]), locked=np.array([5000.0, 5000.0]))
        spoken = F.spoken_for(y)
        self.assertEqual(tuple(spoken), F.SPOKEN_FOR)
        np.testing.assert_allclose(np.array(list(spoken.values())), [[5000, 5000], [1500 + O.CAN_CUT * 5000, 5000], [2100, 5000], [0, 0]])

    def test_which_to_ask_the_long_way(self):
        saved = np.array([[0.0, 0.0], [300.0, 500.0], [500.0, 800.0]])
        shorts = [np.array([[100.0, 0.0], [400.0, 900.0], [1200.0, 2500.0]]) / k for k in (1, 2, 4, 9)]
        prices, chance = O.belief()
        cases = list(itertools.product(range(4), range(len(prices))))
        loss = lambda f, amount, s, p: (prices[p] * shorts[s][amount, f] - saved[amount, f]) - min(prices[p] * shorts[s][a, f] - saved[a, f] for a in range(3))
        def loses(f, group):
            total = 0
            for g in {group(*case) for case in cases}:
                inside = [case for case in cases if group(*case) == g]
                total += min(sum(chance[p] / 4 * loss(f, amount, s, p) for s, p in inside) for amount in range(3))
            return total
        nothing, worth = F.which_to_ask(saved, shorts)
        groups = (lambda s, p: s, lambda s, p: prices[p], lambda s, p: s < 2, lambda s, p: prices[p] > 0.6, lambda s, p: (s < 2, prices[p] > 0.6))
        for f in range(2):
            self.assertAlmostEqual(nothing[f], loses(f, lambda s, p: 0))
            for (name, x), group in zip(worth.items(), groups):
                self.assertAlmostEqual(x[f], nothing[f] - loses(f, group), msg=name)


class TheFamilies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            F.main()
        cls.out = out.getvalue()
        cls.y = S.Years()
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            cls.words = f.read()

    def test_with_all_of_it_spoken_for_its_the_main_version(self):
        saved, parts = P.amounts(self.y)
        short = F.amounts(self.y, self.y.locked)
        ends = [self.y.plan(move)[1] for move in (np.zeros_like(self.y.extra), self.y.most())]
        np.testing.assert_allclose(short[[0, -1]], ends)
        price = self.y.price()[0]
        np.testing.assert_allclose(O.break_even(saved, short), price)
        self.assertEqual([f"{D.middle(self.y, price, kind):.2f}" for kind in D.kinds(self.y)], ["3.54", "0.66"])

    def test_one_family_a_year_at_a_time(self):
        y, spoken = self.y, F.spoken_for(self.y)["rent, loans and all other spending"]
        short = F.amounts(y, spoken)[-1]
        for i in (3, 77, 200, 385):
            cash, limit = y.extra[i] - y.most()[i], y.limit[i] - y.owed[i] + y.most()[i]
            total = 0
            for needs_cash, can_go, has in zip(y.cash_costs[i], y.card_costs[i], y.has_card[i]):
                after = cash - needs_cash
                rest = max(0, can_go - max(0, after) - (max(0, limit) if has else 0))
                total += max(0, max(0, -after) + rest - (y.locked[i] - spoken[i]))
            self.assertAlmostEqual(short[i], total / S.YEARS, places=6)

    def test_what_it_prints(self):
        for line in ("rent, loans and all other spending: 66% | 64% of it on average\n  a dollar short has to cost, in the middle: $5.10 | $1.22\n  do better moving all that can go: at $0.58 98% | 85%; at $1.13 91% | 57%",
                     "none of it: 0% | 0% of it on average\n  a dollar short has to cost, in the middle: $10.67 | $2.51",
                     "at most $5.00: 51% to 89%, under half for 0 of 15",
                     "loses $1.30 | $9.23, and the yes or no is worth $1.00 | $6.81. After patience and leaving $-1.65 | $3.29",
                     "knowing neither the bills nor the price loses $2.60 | $20.95",
                     "what the bills are: $0.76 | $7.86", "what the price is: $1.10 | $8.75", "both of those: $1.57 | $13.57"):
            self.assertIn(line, self.out)

    def test_the_readme_says_so(self):
        for text in ("- **How much of the money is already spoken for matters as much as the price.**", "a third of it on average isn't", "$5.10 and $1.22 in place of $3.54 and $0.66",
                     "for 91% and 57% of the two kinds of family, where it was 80% and 19%", "from $28 a year to $7", "worth $8 a year to the second kind of family, and what the price is $9"):
            self.assertIn(text, self.words)


if __name__ == "__main__":
    unittest.main()
