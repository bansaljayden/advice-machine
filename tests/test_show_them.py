"""python -m unittest tests.test_show_them"""

import contextlib
import io
import itertools
import os
import sys
import unittest

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "experiments"))

import in_dollars as D  # noqa: E402
import one_question as O  # noqa: E402
import safety as S  # noqa: E402
import short_prices as P  # noqa: E402
import show_them as T  # noqa: E402
import spoken_for as F  # noqa: E402


class MadeUp(unittest.TestCase):
    """Two families and five amounts, one price at a time in plain loops."""

    def setUp(self):
        rng = np.random.default_rng(1)
        self.saved, self.short = (np.sort(rng.uniform(0, top, (5, 2)), 0) for top in (500, 900))
        self.saved[0] = 0
        self.prices, self.chance = O.belief()

    def slow(self, f, amount, real=None):
        """amount: what's moved at a price, for this family."""
        saved, short = real or (self.saved, self.short)
        cost = lambda i, p: p * short[i, f] - saved[i, f]
        return sum(c * (cost(amount(p), p) - min(cost(i, p) for i in range(5))) for p, c in zip(self.prices, self.chance))

    def test_the_menus(self):
        real = self.saved * 0.9, self.short * 1.7
        for menu in ([0, 4], [0, 2, 4]):
            for times in (0.5, 1, 2):
                for truth in (None, real):
                    pick = lambda f: lambda p: min(menu, key=lambda i: p * times * self.short[i, f] - self.saved[i, f])
                    np.testing.assert_allclose(T.from_a_menu(self.saved, self.short, menu, times, truth), [self.slow(f, pick(f), truth) for f in (0, 1)])

    def test_the_best_three(self):
        best = [min(self.slow(f, lambda p: min(menu, key=lambda i: p * self.short[i, f] - self.saved[i, f])) for menu in itertools.combinations(range(5), 3)) for f in (0, 1)]
        np.testing.assert_allclose(T.from_a_menu(self.saved, self.short, T.best_three(self.saved, self.short)), best)

    def test_the_yes_or_no(self):
        np.testing.assert_allclose(T.yes_or_no(self.saved, self.short), O.asked_people(self.saved, self.short, self.prices, self.chance, O.NUMBER))
        yes, no = T.for_each_answer(self.saved, self.short)
        np.testing.assert_allclose(T.yes_or_no(self.saved, self.short, times=2), [self.slow(f, lambda p: (yes if 2 * p > 0.6 else no)[f]) for f in (0, 1)])

    def test_errors_of_the_same_size(self):
        loses = lambda times: T.yes_or_no(self.saved, self.short, times=times)
        np.testing.assert_allclose(T.with_errors(0, loses), loses(1))
        self.assertAlmostEqual(float(T.with_errors(0.3, lambda times: np.array([times]))[0]), np.exp(0.3 ** 2 / 2), 2)
        self.assertAlmostEqual(float(np.quantile(np.exp(0.2 * np.random.default_rng(1).standard_normal(200000)), 0.84)), 1.22, 2)   # a fifth either way

    def test_take_it_or_keep_it_all(self):
        felt, answers = self.short * [[1], [1.8], [1.5], [1.2], [1.1]], T.for_each_answer(self.saved, self.short)
        for f in (0, 1):
            cost = lambda short, i, p: p * short[i, f] - self.saved[i, f]
            advice = lambda p: answers[0 if p > O.NUMBER else 1][f]
            self.assertAlmostEqual(T.take_it_or_keep(self.saved, self.short, felt)[f], self.slow(f, lambda p: min((0, advice(p)), key=lambda i: cost(felt, i, p))))
            self.assertAlmostEqual(T.by_coin(self.saved, self.short)[f], (self.slow(f, lambda p: answers[0][f]) + self.slow(f, lambda p: answers[1][f])) / 2)
            wrong = sum(c for p, c in zip(self.prices, self.chance) if (cost(felt, 0, p) <= cost(felt, 4, p)) != (cost(self.short, 0, p) <= cost(self.short, 4, p)))
            self.assertAlmostEqual(T.not_its_own_best(self.saved, self.short, felt)[f], wrong)

    def test_the_pick_as_a_clue(self):
        felt, menu = self.short * [[1], [1.8], [1.5], [1.2], [1.1]], [0, 2, 4]
        for thinks in (self.short, felt):
            for f in (0, 1):
                pick = lambda short, p: min(menu, key=lambda i: p * short[i, f] - self.saved[i, f])
                same = lambda p: [(q, c) for q, c in zip(self.prices, self.chance) if pick(thinks, q) == pick(felt, p)] or list(zip(self.prices, self.chance))
                middle = lambda p: sum(q * c for q, c in same(p)) / sum(c for _, c in same(p))
                amount = lambda p: min(range(5), key=lambda i: middle(p) * self.short[i, f] - self.saved[i, f])
                self.assertAlmostEqual(T.as_a_clue(self.saved, self.short, felt, menu, thinks)[f], self.slow(f, amount))

    def test_the_curve(self):
        self.assertAlmostEqual(float(T.weighs(np.array(0.05), 0.61)), 0.1316, 3)   # small chances count for more
        self.assertAlmostEqual(float(T.weighs(np.array(0.05), 0.69)), 0.1115, 3)
        self.assertLess(T.weighs(np.array(0.9), 0.69), 0.9)
        np.testing.assert_allclose(T.weighs(np.array([0.0, 0.3, 1.0]), 1.0), [0, 0.3, 1])
        np.testing.assert_allclose(T.as_felt(np.array([[0.0, 100.0]]), np.array([[0.0, 0.05]]), 0.61), [[0, 100 * T.weighs(0.05, 0.61) / 0.05]])

    def test_the_curve_on_every_year(self):
        np.testing.assert_allclose(T.each_year(50, 1.0), np.full(50, 1 / 50))
        for curve in T.CURVES.values():
            weights = T.each_year(4000, curve)
            self.assertAlmostEqual(weights.sum(), 1)
            self.assertAlmostEqual(weights[:200].sum(), float(T.weighs(np.array(0.05), curve)))   # one size of bad year is one chance

    def test_why_every_year_counts(self):
        """Both lose $100 in 40 of 4,000 years, and one of them loses $1 more in 1,960 others. On one chance times the average loss that one looks better."""
        plain, worse = np.repeat([100.0, 0], [40, 3960]), np.repeat([100.0, 1, 0], [40, 1960, 2000])
        one_chance = [float(T.as_felt(np.array([[x.mean()]]), np.array([[(x > 0).mean()]]), 0.69)[0, 0]) for x in (plain, worse)]
        every_year = [float(T.each_year(4000, 0.69) @ x) for x in (plain, worse)]
        self.assertGreater(one_chance[0], one_chance[1])
        self.assertLess(every_year[0], every_year[1])

    def test_evenly(self):
        self.assertEqual([list(T.evenly(n)) for n in (2, 3, 5)], [[0, 39], [0, 20, 39], [0, 10, 20, 29, 39]])


class TheFamilies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            T.main()
        cls.out, cls.y = out.getvalue(), S.Years()
        cls.saved, cls.short, cls.often = T.years(cls.y)

    def test_the_years_are_the_ones_the_other_scripts_use(self):
        own = F.spoken_for(self.y)[F.SPOKEN_FOR[1]]
        np.testing.assert_allclose(self.saved, P.amounts(self.y)[0])
        np.testing.assert_allclose(self.short, F.amounts(self.y, own))
        gap = F.left(self.y.year_by_year(self.y.most())[0], self.y, own)
        np.testing.assert_allclose(self.often[-1], (gap > 0.5).mean(1))
        plain, curved = T.felt_by_rank(self.y, (1.0, 0.69))
        np.testing.assert_allclose(plain, self.short)
        np.testing.assert_allclose(curved[-1, :3], [sum(w * x for w, x in zip(T.each_year(gap.shape[1], 0.69), sorted(row, reverse=True))) for row in gap[:3]])

    def test_the_first_score(self):
        """aaaa's seven predictions, as they came out the first time."""
        y, saved, short, kinds = self.y, self.saved, self.short, D.kinds(self.y)
        both = lambda x: [y.share(x, kind) for kind in kinds]
        nothing, asked = both(T.no_question(saved, short)), both(T.yes_or_no(saved, short))
        two, five = (both(T.from_a_menu(saved, short, T.evenly(n))) for n in (2, 5))
        off = [both(T.from_a_menu(saved, short, T.evenly(5), times))[1] for times in T.MISREAD]
        held = [two[1] > nothing[1], five[0] < asked[0] and five[1] < asked[1], both(T.from_a_menu(saved, short, T.best_three(saved, short)))[1] < five[1], two[0] - five[0] <= 5,
                "shown five 62% | 80%" not in self.out, max(off) < asked[1], "shown five $19.18 | $55.33" in self.out and "the yes or no $20.50 | $62.32" in self.out]
        self.assertEqual(held, [False, True, True, True, False, False, True])

    def test_the_texts(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f, open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as g:
            readme, notes = f.read(), g.read()
        for where, texts in ((self.out, ("no question $2.01 | $11.88", "the yes or no at $0.60 $0.61 | $3.35", "shown two amounts $1.07 | $5.34", "shown three $0.65 | $2.72", "shown five $0.35 | $1.03", "shown three picked for it $0.02 | $0.13",
                                         "shown five $1.86 | $12.01", "shown five $10.27 | $34.88", "the split to $500 85% | 84%", "shown five $3.11 | $11.99", "shown five $3.88 | $15.42",
                                         "half and twice as big: $0.36 | $2.12, $2.13 | $12.19, $1.51 | $9.49", "half and twice what it does: $2.72 | $16.64, $2.17 | $12.25",
                                         "$2.74 | $10.07 if it thinks they read the chances right, $1.63 | $7.29 if it knows the curve",
                                         "someone who flips a coin loses $3.78 | $22.39 with the yes or no, and someone who picks any of the five amounts $494.41 | $254.70",
                                         "a spread of 0.1: the yes or no $0.77 | $4.24; shown five $0.46 | $1.47", "a spread of 0.3: the yes or no $0.97 | $5.41; shown five $1.27 | $5.21", "a spread of 0.7: the yes or no $1.62 | $9.36; shown five $6.92 | $22.95",
                                         "with the curve for losses: 4% | 13%", "as twice as big: 8% | 23%", "can take it or keep it all: $1.03 | $3.15",
                                         "the curve for losses: shown two amounts $3.63 | $13.13; shown three $3.98 | $9.10; shown five $4.18 | $9.36", "the curve for gains: shown two amounts $5.83 | $16.57; shown three $8.32 | $16.52; shown five $6.28 | $12.97",
                                         "$1.05 | $3.77 if the adviser thinks they read the chances right, $0.05 | $0.63 if it knows the curve", "isn't the better one: 3% | 7%; the yes or no, then what the advice does, to take or to keep it all: $2.94 | $9.63",
                                         "studies': $-152.72 | $-73.76 before; $-1.38 | $4.31 after", "people': $-134.56 | $-25.23 before; $4.19 | $26.57 after")),
                             (readme, ("reads the chances as they are loses $1 a year against its best amount, where it's $3 with the yes or no and $12 with no question", "the average one loses $9 to $13, about as much as with no question", "it's $1 when it knows how they weigh chances, and $4 when it thinks they read them right", "(the second kind then loses $10 a year, and $3 if they follow the advice)", "half or twice what it does loses $17 or $12",
                                       "costs the average one $74 before the advice and is worth $4 after it, and with prices as far apart as people were it costs $25 before and is worth $27 after")),
                             (notes, ("Four of the seven held (2, 3, 4 and 7)", "| No question | $2.01 | $11.88 |", "| The yes or no at 60 cents | $0.61 | $3.35 |", "| Shown five | $0.35 | $1.03 |", "| Shown five, and they take the differences as twice as big | $10.27 | $34.88 |",
                                      "| 0.1 | $4.24 | $1.47 |", "| 0.2 | $4.66 | $2.88 |", "| 0.3 | $5.41 | $5.21 |", "| 0.5 | $7.34 | $12.51 |", "| 0.7 | $9.36 | $22.95 |", "loses $22.39 with the yes or no and someone who picks an amount at random $254.70",
                                      "4% of the time if it could clear the card, and 13% if it's one of the others (3% and 7% with the curve on every year, see kkkk). If it takes the differences as twice as big it's 8% and 23%",
                                      "it's $9.36 or $12.97 for the second kind and $4.18 or $6.28 for the first", "| Shown five, and the adviser does what they pick | $4.18 | $9.36 |", "| The pick as a clue, if it thinks they read the chances right | $1.05 | $3.77 |",
                                      "| The pick as a clue, if it knows the curve | $0.05 | $0.63 |", "that loses the second kind $9.63 a year, where following the advice loses $3.35"))):
            for text in texts:
                self.assertTrue(text in where, text)


if __name__ == "__main__":
    unittest.main()
