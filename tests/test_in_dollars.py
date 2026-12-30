import contextlib
import io
import os
import sys
import unittest

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "experiments"))

import in_dollars as D  # noqa: E402
import safety as S  # noqa: E402
import short_prices as P  # noqa: E402


class InDollars(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.y = S.Years()
        cls.saved, cls.parts = P.amounts(cls.y)
        cls.got = {price: D.at_a_price(cls.y, cls.saved, cls.parts, P.flat(price)) for price in D.PRICES}

    def test_a_second_way_from_each_years_dollars_short(self):
        y, most = self.y, self.y.most()
        short, saved = [], []
        for share in np.linspace(0, 1, S.STEPS):
            short.append(y.year_by_year(share * most)[0].mean(1))
            saved.append(y.plan(share * most)[2])
        short, saved = np.array(short), np.array(saved)
        for price in D.PRICES:
            cost = price * short - saved
            for amount in (D.ALL, D.NONE):
                np.testing.assert_allclose(D.lost(self.saved, self.parts, P.flat(price), amount), cost[amount] - cost.min(0), atol=1e-6)

    def test_a_price_that_rises_with_the_gap(self):
        y, most = self.y, self.y.most()
        for times in (2, 3):
            cost = []
            for share in np.linspace(0, 1, S.STEPS):
                short = y.year_by_year(share * most)[0]
                price = 0.25 * (1 + (times - 1) * np.clip((short - 1000) / 13000, 0, 1))
                cost.append((price * short).mean(1) - y.plan(share * most)[2])
            cost = np.array(cost)
            for amount in (D.ALL, D.NONE):
                np.testing.assert_allclose(D.lost(self.saved, self.parts, P.rising(0.25, times), amount), cost[amount] - cost.min(0), atol=1e-6)

    def test_who_loses_nothing_by_moving_it_all_is_who_does_best_to(self):
        for price in D.PRICES:
            move = D.lost(self.saved, self.parts, P.flat(price), D.ALL)
            for kind, shares in zip(D.kinds(self.y), P.best_at(self.y, self.saved, self.parts, P.flat(price))):
                self.assertAlmostEqual(self.y.share(move <= 1e-9, kind), shares[0], places=9)

    def test_the_dollars(self):
        at = lambda kind, which, who: [round(self.got[price][kind][which][who]) for price in D.PRICES]
        self.assertEqual(D.PRICES, (0.15, 0.25, 0.35, 0.45, 0.60, 0.75, 1.00, 520 / 375))
        self.assertEqual(at(0, 0, 0), [0, 0, 1, 2, 5, 11, 25, 59])
        self.assertEqual(at(0, 0, 1), [0, 0, 0, 0, 0, 0, 0, 0])
        self.assertEqual(at(0, 1, 0), [1063, 1038, 1014, 990, 955, 923, 875, 813])
        self.assertEqual(at(0, 1, 1), [450, 418, 378, 338, 302, 249, 184, 148])
        self.assertEqual(at(1, 0, 0), [1, 5, 12, 25, 58, 111, 225, 441])
        self.assertEqual(at(1, 0, 1), [0, 0, 0, 1, 20, 72, 149, 349])
        self.assertEqual(at(1, 1, 0), [644, 574, 507, 446, 370, 312, 241, 173])
        self.assertEqual(at(1, 1, 1), [267, 194, 147, 102, 36, 7, 0, 0])
        self.assertEqual(at(1, 2, 0), [645, 578, 516, 465, 407, 381, 399, 521])
        self.assertEqual(at(1, 2, 1), [267, 194, 164, 154, 140, 127, 228, 365])
        self.assertEqual([[round(100 * self.got[price][kind][3]) for price in D.PRICES[:-1]] for kind in (0, 1)], [[1, 1, 4, 4, 8, 11, 17], [3, 9, 15, 29, 43, 62, 78]])

    def test_the_worse_of_the_two_costs_the_middle_family_over_a_hundred_dollars_wherever_the_middle_answer_flips(self):
        for price in np.arange(0.60, 0.7501, 0.01):
            self.assertGreater(D.at_a_price(self.y, self.saved, self.parts, P.flat(price))[1][2][1], 100)

    def test_going_by_the_wrong_price(self):
        tight = D.kinds(self.y)[1]
        for price, real in ((0.25, 0.75), (0.75, 0.25)):
            cost = lambda p: p * self.parts.sum(1) - self.saved
            slow = [cost(real)[min(range(S.STEPS), key=lambda m: cost(price)[m, f]), f] - cost(real)[:, f].min() for f in range(0, len(self.y.owed), 40)]
            np.testing.assert_allclose(D.goes_by(self.saved, self.parts, P.flat(price), P.flat(real))[::40], slow, atol=1e-6)
        self.assertEqual([round(self.y.share(D.goes_by(self.saved, self.parts, P.flat(a), P.flat(b)), tight)) for a, b in ((0.25, 0.75), (0.75, 0.25), (0.25, 0.25))], [79, 92, 0])

    def test_who_has_the_most_to_lose(self):
        tight = D.kinds(self.y)[1]
        weight, loss, most, rest = D.most_to_lose(self.y, self.saved, self.parts, P.flat(0.75), tight, 13)
        self.assertEqual((round(weight, 3), round(loss, 2), round(most, -2), round(rest, -2)), (0.106, 0.68, 11100, 1900))
        keep = D.lost(self.saved, self.parts, P.flat(0.75), D.NONE)
        self.assertEqual(sum(keep[tight] >= np.sort(keep[tight])[-13]), 13)

    def test_what_it_prints(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            D.main()
        lines = out.getvalue().split("\n")
        has = lambda *words: any(all(w in line for w in words) for line in lines)
        self.assertTrue(has("| $0.75 | $111 | $72 | $312 | $7 | $381 | $127 | 62% |"))
        self.assertTrue(has("the same at $4.40 a dollar (could clear the card) and $1.02 (would use all of their extra cash)"))
        self.assertTrue(has("by moving it all, and by keeping it all: could clear the card | would use all of their extra cash"))
        self.assertTrue(has("to 2 times as much", "| $16 and $469") and has("to 3 times as much", "| $40 and $377"))
        self.assertTrue(has("goes by $0.25", "at $0.75 $3 | $79") or has("goes by $0.25", "at $0.75", "| $79"))

    def test_readme(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            words = f.read()
        usd = lambda price, kind, which, who=0: f"${round(self.got[price][kind][which][who]):,}"
        self.assertIn(f"At ${P.prices()['c'][1]:.2f}, moving it all costs the average one of the second kind {usd(0.25, 1, 0)} a year and keeping it all {usd(0.25, 1, 1)}. At a payday loan's "
                      f"${S.PAYDAY:.2f} it's {usd(S.PAYDAY, 1, 0)} and {usd(S.PAYDAY, 1, 1)}.", words)
        low = min(self.got[price][1][2][1] for price in (0.60, 0.75))
        self.assertGreater(low, 100)
        self.assertIn(f"At $0.75 the worse of the two moves costs the middle family {usd(0.75, 1, 2, 1)}.", words)
        keep = [self.got[price][0][1][0] for price in D.PRICES]
        self.assertIn(f"keeping it all costs the average one ${min(keep):,.0f} to ${max(keep):,.0f} a year at every price from ${D.PRICES[0]:.2f} up to that, and moving it all "
                      f"${max(self.got[price][0][0][0] for price in D.PRICES):,.0f} or less.", words)

    def test_the_family_in_the_middle(self):
        x = np.arange(len(self.y.weight), dtype=float)
        everyone = np.ones(len(x), bool)
        below = self.y.weight[x < D.middle(self.y, x, everyone)].sum() / self.y.weight.sum()
        upto = self.y.weight[x <= D.middle(self.y, x, everyone)].sum() / self.y.weight.sum()
        self.assertLess(below, 0.5)
        self.assertGreaterEqual(upto, 0.5)

    def test_the_price_at_which_they_cost_the_same(self):
        same = D.the_same(self.y, self.saved, self.parts)
        self.assertEqual([round(x, 2) for x in same], [4.40, 1.02])
        for price, kind in zip(same, D.kinds(self.y)):
            cost = D.cost(self.saved, self.parts, P.flat(price))
            self.assertAlmostEqual(self.y.share(cost[D.ALL], kind), self.y.share(cost[D.NONE], kind), places=6)


if __name__ == "__main__":
    unittest.main()
