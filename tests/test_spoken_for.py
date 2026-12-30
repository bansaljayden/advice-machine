"""python -m unittest tests.test_spoken_for"""

import contextlib
import csv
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
        family = lambda loans, other, food: {"home_and_loans": loans, "other_spending": other, "food": food}
        y = SimpleNamespace(families=[family(1500, 2000, 600), family(3000, 4000, 600)], locked=np.array([5000.0, 5000.0]))
        spoken = F.spoken_for(y)
        self.assertEqual(tuple(spoken), F.SPOKEN_FOR)
        np.testing.assert_allclose(np.array(list(spoken.values())), [[5000, 5000], [3500, 5000], [2100, 3600], [0, 0]])

    def test_their_own_number(self):
        y = SimpleNamespace(cash=np.array([9000.0, 9000.0, 9000.0]), extra=np.array([4000.0, 4000.0, 4000.0]), owed=np.array([1000.0, 1000.0, 1000.0]), says=np.array([3000.0, 8000.0, 9000.0]))
        self.assertEqual([list(can) for can in F.by_their_own_number(y).values()], [[True, True, False], [True, False, False], [True, True, False]])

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
        y, spoken = self.y, F.spoken_for(self.y)["rent, loans and all their other spending"]
        short = F.amounts(y, spoken)[-1]
        for i in (3, 77, 200, 385):
            cash, limit = y.extra[i] - y.most()[i], y.limit[i] - y.owed[i] + y.most()[i]
            total = 0
            for needs_cash, can_go, has in zip(y.cash_costs[i], y.card_costs[i], y.has_card[i]):
                after = cash - needs_cash
                rest = max(0, can_go - max(0, after) - (max(0, limit) if has else 0))
                total += max(0, max(0, -after) + rest - (y.locked[i] - spoken[i]))
            self.assertAlmostEqual(short[i], total / S.YEARS, places=6)

    def test_their_own_numbers_from_the_file(self):
        counts = {}
        with open(os.path.join(ROOT, "evidence", "safety_families.csv"), encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                cash, owed, says, month, w = (float(r[k]) for k in ("cash", "bank_card_owed", "emergency_number", "income", "weight"))
                if cash > month / 12:
                    count = counts.setdefault(owed < cash - month / 12, [0, 0, 0.0, 0.0])
                    could = cash - owed >= says
                    count[0] += 1; count[1] += could; count[2] += w; count[3] += w * could
        self.assertEqual({clears: (n, could, f"{part / whole:.0%}") for clears, (n, could, whole, part) in counts.items()}, {True: (251, 158, "63%"), False: (135, 20, "12%")})

    def test_what_it_prints(self):
        for line in ("rent, loans and all their other spending: 68% | 69% of it on average\n  a dollar short has to cost, in the middle: $5.07 | $1.27\n  do better moving all that can go: at $0.58 95% | 76%; at $1.13 89% | 53%",
                     "none of it: 0% | 0% of it on average\n  a dollar short has to cost, in the middle: $10.67 | $2.51",
                     "at most $5.00: 52% to 90%, under half for 0 of 15",
                     "loses $2.01 | $11.88, and the yes or no is worth $1.40 | $8.53. After patience and leaving $-1.31 | $4.75",
                     "knowing neither the bills nor the price loses $2.88 | $22.38",
                     "what the bills are: $0.87 | $8.63", "what the price is: $1.24 | $9.32", "both of those: $1.81 | $14.74",
                     "pay all of it: 63% (158 of 251) | 12% (20 of 135)", "with a month's income on top: 38% (97 of 251) | 0% (0 of 135)", "pay some of it: 74% (182 of 251) | 40% (60 of 135)",
                     "when bills take all of it: 87% of the ones who could pay all of it and 69% of the rest", "reasons for saving: 49% | 38%",
                     "of the 207 | 96 who were asked:\n  use savings or investments: 53% | 37%\n  work more: 33% | 29%\n  borrow: 8% | 24%\n  put off paying bills: 6% | 6%\n  cut back: 1% | 5%",
                     "of the 44 | 39 who were asked:\n  used savings or investments: 73% | 51%\n  borrowed, and that includes using a card: 25% | 42%"):
            self.assertIn(line, self.out)

    def test_the_readme_says_so(self):
        for text in ("- **How much of the money is already spoken for matters as much as the price.**", "a bit under a third of it on average isn't", "$5.07 and $1.27 in place of $3.54 and $0.66",
                     "(53% of the first kind and 37% of the second), and 73% and 51% of the ones who spent more than they made in the past year did",
                     "for 89% and 53% of the two kinds of family, where it was 80% and 19%", "from $28 a year to $9", "worth about $9 a year to the second kind of family, and so is knowing the price",
                     "158 of the 251 (63%) could pay off the card and still have that much in the bank", "it's 20 (12%), and 60 (40%) could pay some of it", "it's 38% and none", "beats keeping for 69% of them", "49% and 38% of them give the survey"):
            self.assertIn(text, self.words)


if __name__ == "__main__":
    unittest.main()
