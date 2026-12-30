"""python -m unittest tests.test_one_question"""

import contextlib
import io
import os
import sys
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "experiments"))

import in_dollars as D  # noqa: E402
import one_question as O  # noqa: E402
import safety as S  # noqa: E402
import short_prices as P  # noqa: E402


def made_up(n=60, amounts=7, seed=1):
    """Interest saved and dollars short that both grow with the amount moved."""
    rng = np.random.default_rng(seed)
    step = np.linspace(0, 1, amounts)[:, None]
    return step * rng.uniform(50, 2000, n), step ** rng.uniform(1, 3, n) * rng.uniform(100, 3000, n) + rng.uniform(0, 300, n)


class TheBelief(unittest.TestCase):
    def test_every_method_counts_the_same(self):
        prices, chance = O.belief()
        self.assertEqual(len(prices), 13)
        self.assertAlmostEqual(chance.sum(), 1)
        for values in O.STUDIES.values():
            self.assertAlmostEqual(sum(chance[np.flatnonzero(prices == v)[0]] for v in values), 1 / 6)
        self.assertAlmostEqual(float((prices * chance).sum()), (0.621 / 3 + 1.74 / 3 + 1.87 / 3 + 0.64 / 2 + 0.59 + 1.13) / 6)

    def test_the_prices_are_in_order(self):
        self.assertTrue((np.diff(O.belief()[0]) > 0).all())


class TheNumbersInTheRules(unittest.TestCase):
    def test_they_havent_moved(self):
        self.assertEqual(list(O.STUDIES.values()), [(0.098, 0.204, 0.319), (0.29, 0.58, 0.87), (0.31, 0.62, 0.94), (0.13, 0.51), (0.59,), (1.13,)])
        self.assertEqual(O.PEOPLE, (0.0, 0.80, 1.33, 1.73, 2.03))
        self.assertEqual((O.MODELS, O.WRONG, O.EFFORT, O.LEAVE), (0.25, (0.1, 0.2, 0.3), 2.5, 0.15))
        self.assertEqual((O.RISK, O.MONTHS, round(O.CAN_CUT, 2)), ((2.04, 3.02, 4.52, 6.74, 10.11), (1, 3, 12), 0.42))


class TheQuestion(unittest.TestCase):
    def setUp(self):
        self.saved, self.short = made_up()
        self.prices, self.chance = O.belief()
        self.at = O.break_even(self.saved, self.short)

    def brute(self, f, wrong=0.0, trusts=False):
        """One family, by hand: for each answer, try every amount against what's then believed."""
        saved, short, total = self.saved[:, f], self.short[:, f], 0.0
        for yes in (True, False):
            real, believed = [], []
            for p, c in zip(self.prices, self.chance):
                right = (p > self.at[f]) == yes
                real.append(c * ((1 - wrong) if right else wrong))
                believed.append(c * (float(right) if trusts else (1 - wrong) if right else wrong))
            if sum(believed) == 0:
                believed = list(self.chance)
            pick = min(range(len(saved)), key=lambda m: sum(b * (p * short[m] - saved[m]) for p, b in zip(self.prices, believed)))
            for p, r in zip(self.prices, real):
                costs = [p * short[m] - saved[m] for m in range(len(saved))]
                total += r * (costs[pick] - min(costs))
        return total

    def test_by_hand(self):
        for wrong, trusts in ((0.0, False), (0.2, False), (0.2, True)):
            got = O.asked(self.saved, self.short, self.prices, self.chance, self.at, wrong, trusts)
            for f in range(len(got)):
                self.assertAlmostEqual(got[f], self.brute(f, wrong, trusts), places=6)

    def test_an_answer_never_hurts_an_adviser_who_knows_how_often_answers_are_wrong(self):
        without = O.on_average(self.saved, self.short, O.go_by(self.saved, self.short, (self.prices * self.chance).sum()), self.prices, self.chance)
        last = O.asked(self.saved, self.short, self.prices, self.chance, self.at)
        self.assertTrue((last <= without + 1e-9).all())
        for wrong in O.WRONG:
            now = O.asked(self.saved, self.short, self.prices, self.chance, self.at, wrong)
            self.assertTrue((now <= without + 1e-9).all() and (now >= last - 1e-9).all())
            last = now

    def test_a_coin_toss_is_worth_nothing(self):
        without = O.on_average(self.saved, self.short, O.go_by(self.saved, self.short, (self.prices * self.chance).sum()), self.prices, self.chance)
        np.testing.assert_allclose(O.asked(self.saved, self.short, self.prices, self.chance, self.at, 0.5), without, atol=1e-9)

    def test_no_number_beats_the_best_number(self):
        best = O.best_number(self.saved, self.short, self.prices, self.chance)
        self.assertTrue((best <= O.asked(self.saved, self.short, self.prices, self.chance, self.at) + 1e-9).all())

    def test_with_only_all_or_nothing_the_break_even_is_the_best_number(self):
        saved, short = self.saved[[0, -1]], self.short[[0, -1]]
        np.testing.assert_allclose(O.asked(saved, short, self.prices, self.chance, O.break_even(saved, short)),
                                   O.best_number(saved, short, self.prices, self.chance), atol=1e-9)
        np.testing.assert_allclose(O.asked(saved, short, self.prices, self.chance, O.break_even(saved, short)), 0, atol=1e-9)


class HowPeopleAnswer(unittest.TestCase):
    def test_a_coin_toss_is_a_wrong_answer_half_the_time(self):
        saved, short = made_up(seed=7)
        for prices, chance in (O.belief(), O.between_people()):
            for wrong in (0.0, 0.1, 0.2):
                np.testing.assert_allclose(O.asked_people(saved, short, prices, chance, 0.6, guess=2 * wrong),
                                           O.asked(saved, short, prices, chance, np.full(saved.shape[1], 0.6), wrong), atol=1e-9)

    def test_roughly_right_against_a_simulation(self):
        rng = np.random.default_rng(8)
        prices = np.array(O.PEOPLE)
        for off, guess in ((0.25, 0.0), (0.5, 0.2)):
            yes = O.says_yes(prices, 0.6, off, guess)
            for p, got in zip(prices, yes):
                thinks = p * np.exp(off * rng.standard_normal(200_000)) > 0.6
                tossed = rng.random(200_000) < guess
                self.assertAlmostEqual(got, np.where(tossed, rng.random(200_000) < 0.5, thinks).mean(), delta=0.005)

    def test_by_hand(self):
        saved, short = made_up(n=9, seed=9)
        prices, chance = O.between_people()
        got, yes = O.asked_people(saved, short, prices, chance, 0.6, 0.5, 0.1), O.says_yes(prices, 0.6, 0.5, 0.1)
        for f in range(9):
            total = 0.0
            for said in (yes, 1 - yes):
                pick = min(range(len(saved)), key=lambda m: sum(c * s * (p * short[m, f] - saved[m, f]) for p, c, s in zip(prices, chance, said)))
                for p, c, s in zip(prices, chance, said):
                    costs = [p * short[m, f] - saved[m, f] for m in range(len(saved))]
                    total += c * s * (costs[pick] - min(costs))
            self.assertAlmostEqual(got[f], total, places=9)

    def test_no_when_it_should_be_yes_by_hand(self):
        saved, short = made_up(n=9, seed=11)
        for prices, chance in (O.belief(), O.between_people()):
            for shy in (0.0, 0.3, 1.0):
                for trusts in (False, True):
                    got = O.asked_people(saved, short, prices, chance, 0.6, shy=shy, trusts=trusts)
                    for f in range(9):
                        cost = lambda p, m: p * short[m, f] - saved[m, f]
                        total = 0.0
                        for yes in (True, False):
                            says = [(1 - shy if yes else shy) if p > 0.6 else float(not yes) for p in prices]
                            thinks = [float((p > 0.6) == yes) for p in prices] if trusts else says
                            if sum(says) == 0:
                                continue
                            pick = min(range(len(saved)), key=lambda m: sum(c * t * cost(p, m) for p, c, t in zip(prices, chance, thinks)))
                            total += sum(c * s * (cost(p, pick) - min(cost(p, m) for m in range(len(saved)))) for p, c, s in zip(prices, chance, says))
                        self.assertAlmostEqual(got[f], total, places=9)

    def test_if_everybody_says_no_its_worth_nothing(self):
        saved, short = made_up(seed=12)
        for prices, chance in (O.belief(), O.between_people()):
            without = O.on_average(saved, short, O.go_by(saved, short, (prices * chance).sum()), prices, chance)
            np.testing.assert_allclose(O.asked_people(saved, short, prices, chance, 0.6, shy=1.0), without, atol=1e-9)
            self.assertGreater(O.asked_people(saved, short, prices, chance, 0.6, shy=1.0, trusts=True).mean(), without.mean())

    def test_a_number_nobody_says_yes_to_is_worth_nothing(self):
        saved, short = made_up(seed=10)
        prices, chance = O.belief()
        without = O.on_average(saved, short, O.go_by(saved, short, (prices * chance).sum()), prices, chance)
        np.testing.assert_allclose(O.asked_people(saved, short, prices, chance, 5.0), without, atol=1e-9)


class TwoQuestions(unittest.TestCase):
    def test_by_hand(self):
        saved, short = made_up(n=8, seed=4)
        prices, chance = O.between_people()
        got = O.two_questions(saved, short, prices, chance)
        for f in range(8):
            cost = lambda p, m: p * short[m, f] - saved[m, f]
            def loses(group):
                if not group:
                    return 0.0
                pick = min(range(len(saved)), key=lambda m: sum(cost(p, m) for p in group))
                return sum(cost(p, pick) - min(cost(p, m) for m in range(len(saved))) for p in group) / 5
            split = lambda group, t: ([p for p in group if p > t], [p for p in group if p <= t])
            numbers = [-1, 0.4, 1, 1.5, 1.9]
            slow = min(sum(loses(g) for g in split(split(prices, a)[0], b)) + sum(loses(g) for g in split(split(prices, a)[1], c)) for a in numbers for b in numbers for c in numbers)
            self.assertAlmostEqual(got[f], slow, places=9)

    def test_a_second_question_never_hurts(self):
        saved, short = made_up(seed=6)
        for belief in (O.belief(), O.between_people()):
            self.assertTrue((O.two_questions(saved, short, *belief) <= O.best_number(saved, short, *belief) + 1e-9).all())


class TheWorstCase(unittest.TestCase):
    def test_against_a_fine_grid_of_prices(self):
        saved, short = made_up(seed=2)
        grid = np.linspace(0.1, 1.13, 400)
        c = grid[:, None, None] * short - saved
        slow = (c - c.min(1, keepdims=True)).max(0).min(0)
        np.testing.assert_allclose(O.worst(saved, short, 0.1, 1.13), slow, atol=1e-9)

    def test_a_question_never_makes_it_worse(self):
        saved, short = made_up(seed=3)
        self.assertTrue((O.worst_if_asked(saved, short, 0.1, 1.13, O.break_even(saved, short)) <= O.worst(saved, short, 0.1, 1.13) + 1e-9).all())


class Cutting(unittest.TestCase):
    def test_adding_up_dollar_by_dollar(self):
        for risk in O.RISK:
            for gap in (50, 700, 3000, 20000):
                cuts = np.arange(0, gap, 0.5) + 0.25
                left = 1 - np.minimum(cuts / 4000, 0.999999)
                slow = np.minimum(left ** -risk - 1, S.PAYDAY).sum() * 0.5
                self.assertAlmostEqual(float(O.cutting(np.array(float(gap)), 4000.0, risk)), slow, delta=max(0.02, slow * 1e-3))

    def test_no_gap_costs_nothing_and_a_dollar_never_costs_more_than_a_payday_loan(self):
        gaps = np.array([0.0, 1, 100, 5000, 1e6])
        for risk in O.RISK:
            hurts = O.cutting(gaps, 2500.0, risk)
            self.assertEqual(hurts[0], 0)
            self.assertTrue((np.diff(hurts) >= 0).all() and (hurts <= S.PAYDAY * gaps + 1e-9).all())

    def test_with_no_spending_to_cut_all_of_it_is_borrowed(self):
        gaps = np.array([0.0, 1, 100, 5000])
        for risk in O.RISK:
            np.testing.assert_allclose(O.cutting(gaps, 0.0, risk), S.PAYDAY * gaps)
            np.testing.assert_allclose(O.cutting(gaps, np.array([0.0, 0, 2000, 0]), risk)[[0, 1, 3]], S.PAYDAY * gaps[[0, 1, 3]])


class TheCheck(unittest.TestCase):
    def test_sorted_by_answer_by_hand(self):
        rng = np.random.default_rng(5)
        costs, price, at = rng.uniform(0, 100, (6, 4, 30)), rng.uniform(0, 2, (6, 30)), rng.uniform(0, 2, 30)
        lone, both = O.sorted_by_answer(costs, price, at)
        for f in range(30):
            c = costs[:, :, f]
            pick = min(range(4), key=lambda m: c[:, m].sum())
            self.assertAlmostEqual(lone[f], np.mean([c[k, pick] - c[k].min() for k in range(6)]))
            total = 0.0
            for group in ([k for k in range(6) if price[k, f] > at[f]], [k for k in range(6) if price[k, f] <= at[f]]):
                if group:
                    pick = min(range(4), key=lambda m: sum(c[k, m] for k in group))
                    total += sum(c[k, pick] - c[k].min() for k in group)
            self.assertAlmostEqual(both[f], total / 6)

    def test_a_quarter_of_the_weight(self):
        class Y:
            weight = np.array([1.0, 1, 1, 1, 100])
        among = np.array([True, True, True, True, False])
        self.assertAlmostEqual(O.top_quarter(Y, np.array([1.0, 5, 2, 2, 900]), among), 0.5)
        Y.weight = np.array([2.0, 1, 1, 4, 100])   # a quarter is 2 of the 8: all of the second, and half of what the first weighs
        self.assertAlmostEqual(O.top_quarter(Y, np.array([4.0, 5, 0, 0, 900]), among), (5 + 4) / (8 + 5))

    def test_the_gap_in_the_question(self):
        class Y:
            def most(self):
                return None

            def year_by_year(self, move):
                return (np.array([[0, 0, 0, 940.0, 1260, 90000], [0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 12]]),)
        got = O.middle_gap(Y())
        self.assertEqual(got[0], 1300)
        self.assertTrue(np.isnan(got[1]))
        self.assertEqual(got[2], 100)


class LostYeses(unittest.TestCase):
    def test_by_hand(self):
        prices, chance = np.array([0.2, 0.7, 0.9, 2.0]), np.array([0.4, 0.3, 0.2, 0.1])
        for share, highest, left in ((0.5, True, [0, 0.3, 0, 0]), (0.5, False, [0, 0, 0.2, 0.1]), (0.25, True, [0, 0.3, 0.15, 0]), (0.0, True, [0, 0.3, 0.2, 0.1])):
            np.testing.assert_allclose(O.yeses_left(prices, chance, 0.6, share, highest), left, atol=1e-12)
        np.testing.assert_allclose(chance, [0.4, 0.3, 0.2, 0.1])   # not changed

    def test_moving_wins(self):
        saved, short = np.array([[0.0, 0.0], [100.0, 100.0]]), np.array([[0.0, 0.0], [50.0, 200.0]])
        self.assertEqual(O.moving_wins(saved, short, 1.0).tolist(), [True, False])
        self.assertEqual(O.moving_wins(saved, short, 2.0).tolist(), [False, False])   # a tie isn't a win


class OnTheRealFamilies(unittest.TestCase):
    """Dollars a year. The first kind of family could clear the card, and the second would use all of its extra cash."""

    @classmethod
    def setUpClass(cls):
        cls.y = S.Years()
        cls.saved, cls.parts = P.amounts(cls.y)
        cls.short = cls.parts.sum(1)
        cls.r = O.results(cls.y, cls.saved, cls.short)
        cls.kinds = D.kinds(cls.y)

    def on(self, x, kind=1):
        return round(self.y.share(x, self.kinds[kind]), 2)

    def test_the_table(self):
        got = {name: {what: [f(self.r[name][what], kind) for kind in (0, 1) for f in (self.on, lambda x, k: round(D.middle(self.y, x, self.kinds[k]), 2))]
                      for what in ("keeps it all", "models", "without", "asked", "best number")} for name in ("studies", "people")}
        self.assertEqual(got["studies"], {"keeps it all": [966.17, 304.74, 418.74, 97.27], "models": [8.54, 0, 66.49, 49.22], "without": [5.26, 0, 37.74, 33.47],
                                          "asked": [1.61, 0, 14.98, 2.99], "best number": [0.49, 0, 4.55, 1.16]})
        self.assertEqual(got["people"], {"keeps it all": [867.82, 216.46, 294.98, 78.15], "models": [59.39, 0, 354.07, 290.79], "without": [22.75, 0, 89.75, 74.65],
                                         "asked": [6.46, 0, 20.52, 0.56], "best number": [1.46, 0, 10.48, 0.56]})
        self.assertEqual([round(D.middle(self.y, self.r["at"], kind), 2) for kind in self.kinds], [3.54, 0.66])

    def test_wrong_answers_and_what_asking_costs(self):
        s, p = self.r["studies"], self.r["people"]
        self.assertEqual([self.on(s["wrong"][w]) for w in O.WRONG] + [self.on(s["trusts"])], [23.93, 30.28, 34.46, 36.44])
        self.assertEqual([self.on(b[when], kind) for b in (s, p) for when in ("before", "after") for kind in (0, 1)], [-143.54, -40.30, 0.60, 16.85, -115.41, 25.56, 11.35, 56.34])

    def test_the_two_checks(self):
        self.assertEqual([self.on(self.r[x], kind) for x in ("worst", "worst if asked") for kind in (0, 1)], [14.31, 93.43, 6.98, 49.45])
        self.assertEqual([self.on(x, kind) for x in self.r["curved"] for kind in (0, 1)], [4.03, 18.16, 2.38, 12.47])

    def test_the_predictions(self):
        got = O.predictions(self.y, self.r)
        self.assertEqual([held for _, _, held in got], [True, False, False, True, False, True, False, False, True, True])
        self.assertEqual([tuple(round(float(g), 2) for g in np.atleast_1d(x)) for _, x, _ in got],
                         [(3.65,), (22.76,), (0.69,), (0.60,), (0.33,), (0.62,), (0.47,), (0.31,), (3.04,), (-40.30, 16.85)])
        for bar in ("under $10", "at least $25", "at least 80%", "at least half", "still a third", "more than half", "at least twice", "at least $15"):
            self.assertTrue(any(bar in text for text, _, _ in got), bar)

    def test_the_bars(self):
        """Each bar is the one in the rules: a made-up set of results just on either side of it."""
        class Y:
            weight = np.ones(4)
            share = staticmethod(lambda x, among: float(np.mean(np.broadcast_to(x, 4)[among])))
        def held(first, second, best=0.0, wrong=0.5, before=-1.0, after=15.0, people=60.0, curved=0.5, worst=0.49):
            worth = np.array([first, first, second, second])
            s = {"without": worth + 10, "asked": np.full(4, 10.0), "best number": np.full(4, 10.0 - best), "wrong": {0.2: 10 + worth * (1 - wrong)}, "before": np.full(4, before), "after": np.full(4, after)}
            r = {"studies": s, "people": {"without": np.full(4, people), "asked": np.zeros(4)}, "worst": np.ones(4), "worst if asked": np.full(4, worst), "curved": (np.ones(4), np.full(4, 1 - curved))}
            kinds = np.array([True, True, False, False]), np.array([False, False, True, True])
            real = D.kinds
            D.kinds = lambda y: kinds
            try:
                return [h for _, _, h in O.predictions(Y, r)]
            finally:
                D.kinds = real
        good = held(9.99, 25)
        self.assertEqual([good[i] for i in (0, 1, 2, 3, 4, 6, 7, 8, 9)], [True] * 9)
        self.assertFalse(held(10, 25)[0])
        self.assertFalse(held(9, 24.99)[1])
        self.assertEqual([held(9, 25, best=b)[2] for b in (6.2, 6.3)], [True, False])   # 25 of 31.2 is just over 80%
        self.assertEqual([held(9, 25, wrong=w)[4] for w in (0.334, 0.333)], [True, False])
        self.assertEqual([held(9, 25, worst=w)[6] for w in (0.499, 0.5)], [True, False])
        self.assertEqual([held(9, 25, curved=c)[7] for c in (0.5, 0.499)], [True, False])
        self.assertEqual([held(9, 25, people=p)[8] for p in (50, 49.9)], [True, False])
        self.assertEqual([held(9, 25, before=b, after=a)[9] for b, a in ((-0.01, 15), (0, 15), (-1, 14.99))], [True, False, False])

    def test_one_number_for_everyone(self):
        same = np.full(len(self.y.weight), O.NUMBER)
        for name, worth, wrong, off, guess, shy, blanket, two in (("studies", 28.40, (18.54, 10.71), 25.70, 18.54, (20.46, 19.76), 101.95, 37.60), ("people", 74.42, (33.43, 13.35), 72.38, 33.43, (22.77, -4.43), 144.30, 89.40)):
            prices, chance = O.belief() if name == "studies" else O.between_people()
            without, asks = self.r[name]["without"], lambda **how: O.asked_people(self.saved, self.short, prices, chance, O.NUMBER, **how)
            self.assertEqual(self.on(without - O.asked(self.saved, self.short, prices, chance, same)), worth)
            self.assertEqual(tuple(self.on(without - O.asked(self.saved, self.short, prices, chance, same, w)) for w in (0.1, 0.2)), wrong)
            self.assertEqual((self.on(without - asks(off=0.25)), self.on(without - asks(guess=0.2))), (off, guess))
            self.assertEqual((self.on(without - asks(shy=0.2)), self.on(without - asks(shy=0.2, trusts=True))), shy)
            self.assertEqual(self.on(O.blanket(self.saved, self.short, prices, chance, O.NUMBER)), blanket)
            self.assertEqual(self.on(without - O.two_questions(self.saved, self.short, prices, chance)), two)

    def test_a_blanket_rule_by_hand(self):
        prices, chance = O.between_people()
        got = O.blanket(self.saved, self.short, prices, chance, O.NUMBER)
        for f in range(0, len(got), 60):
            slow = sum(c * ((p * self.short[m, f] - self.saved[m, f]) - min(p * self.short[:, f] - self.saved[:, f])) for p, c in zip(prices, chance) for m in ([0] if p > 0.6 else [-1]))
            self.assertAlmostEqual(got[f], slow, places=6)

    def test_other_beliefs(self):
        got = {}
        for name, (prices, chance) in O.other_beliefs().items():
            self.assertAlmostEqual(chance.sum(), 1)
            loses = lambda price: self.y.share(O.on_average(self.saved, self.short, O.go_by(self.saved, self.short, price), prices, chance), self.kinds[1])
            got[name] = [round(loses(O.MODELS)), round(loses((prices * chance).sum())), round(self.y.share(O.asked_people(self.saved, self.short, prices, chance, O.NUMBER), self.kinds[1]))]
        self.assertEqual(list(got.values()), [[39, 28, 5], [57, 29, 11], [69, 31, 6], [85, 55, 16], [162, 86, 20]])

    def test_the_gap_in_the_question(self):
        curved = O.when_cutting_hurts_more(self.y, self.saved)
        costs, own = np.array([c for c, _ in curved.values()]), np.array([p for _, p in curved.values()])
        np.testing.assert_allclose(O.for_each_dollar_of(self.y, np.nan_to_num(O.middle_gap(self.y), nan=100.0)), own)
        same, lone = np.full(len(self.y.weight), O.NUMBER), self.r["curved"][0]
        worth = lambda price: self.y.share(lone - O.sorted_by_answer(costs, price, same)[1], self.kinds[1]) / self.y.share(lone, self.kinds[1])
        self.assertEqual([round(worth(x), 2) for x in (own, *(O.for_each_dollar_of(self.y, np.full(len(same), float(g))) for g in O.GAPS), O.for_each_dollar_of(self.y, np.maximum(100, self.y.income / 24)))], [0.64, 0.24, 0.63, 0.77])

    def test_readme(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            words = f.read().split("#### What studies say it costs, and one question to ask")[1].split("\n### ")[0]
        has = lambda text: self.assertIn(text, words)
        usd = lambda x: f"${round(float(x)):,}"
        mean = lambda x, kind=1: self.y.share(x, self.kinds[kind])
        for values, row in zip(O.STUDIES.values(), [line for line in words.splitlines() if line.startswith(("| US", "| Sweden"))]):
            self.assertIn(", ".join(f"${v:.2f}" for v in values), row)
        has(f"Without that it's ${O.UNADJUSTED:.2f}.")
        every = [D.at_a_price(self.y, self.saved, self.parts, P.flat(p))[0] for values in O.STUDIES.values() for p in values]
        has(f"costs the average one {usd(max(move for (move, _), *_ in every))} a year or less against its own best amount, and keeping it all {usd(min(keep for _, (keep, _), *_ in every))} or more.")
        lost = lambda price, amount: D.lost(self.saved, self.parts, P.flat(price), amount)
        wins = {price: O.moving_wins(self.saved, self.short, price) for price in (0.13, 1.13, S.PAYDAY)}
        first = {price: self.y.share(x.astype(float), self.kinds[0]) for price, x in wins.items()}
        self.assertTrue(first[0.13] > first[1.13] > first[S.PAYDAY])
        has(f"At $1.13 it does for {wins[1.13][self.kinds[0]].sum()} of the {self.kinds[0].sum()}, which is {first[1.13]:.0%} by their weight in the survey, and at the lower prices for more of them. At a payday loan's $1.39 it's still {first[S.PAYDAY]:.0%}.")
        has(f"At $0.58, close to the average when every row counts the same, moving it all costs the average one {usd(mean(lost(0.58, D.ALL)))} a year and keeping it all {usd(mean(lost(0.58, D.NONE)))}. "
            f"At $1.13 it's {usd(mean(lost(1.13, D.ALL)))} and {usd(mean(lost(1.13, D.NONE)))}.")
        self.assertEqual(round(self.r["studies"]["mean"], 2), 0.58)
        s, p = self.r["studies"], self.r["people"]
        asks = lambda belief, **how: mean(O.asked_people(self.saved, self.short, *belief, O.NUMBER, **how))
        studies, people = O.belief(), O.between_people()
        has(f"$3,000 short one month, and the only way through was to cut back. Someone covers it for you now, and you pay back ${3000 * (1 + O.NUMBER):,.0f} once things are back to normal.")
        has(f"loses the average one {usd(mean(s['models']))} a year. One that goes by the average of the studies loses it {usd(mean(s['without']))} without asking anything, and one that asks and gets the right answer {usd(asks(studies))}.")
        has(f"it's {usd(mean(p['models']))}, {usd(mean(p['without']))} and {usd(asks(people))}.")
        has(f"the average one would lose {usd(mean(O.blanket(self.saved, self.short, *studies, O.NUMBER)))} a year, more than with no question.")
        worth = lambda b, belief, **how: mean(b["without"]) - asks(belief, **how)
        has(f"worth {usd(worth(s, studies))} a year. If people are out by about a quarter on their own price it's still worth {usd(worth(s, studies, off=0.25))}. If 1 in 5 toss a coin it's {usd(worth(s, studies, guess=0.2))}.")
        has(f"because it sounds like an expensive loan for example, it's {usd(worth(s, studies, shy=0.2))}.")
        has(f"the {usd(worth(p, people))} becomes {usd(worth(p, people, off=0.25))}, {usd(worth(p, people, guess=0.2))} and {usd(worth(p, people, shy=0.2))}.")
        has(f"there the question loses them {usd(-worth(p, people, shy=0.2, trusts=True))}.")
        left = {}
        for name, belief, r in (("s", studies, s), ("p", people, p)):
            for highest in (True, False):
                yes = O.yeses_left(*belief, O.NUMBER, 0.5, highest)
                left[name, highest] = [mean(r["without"] - O.by_answer(self.saved, self.short, *belief, yes, held)) for held in (yes, belief[1] * (belief[0] > O.NUMBER))]
        with open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as f:
            notes = f.read()
        self.assertIn(f"from {usd(worth(s, studies))} a year to {usd(worth(s, studies, shy=0.5))}, and from {usd(worth(p, people))} to {usd(worth(p, people, shy=0.5))} with prices as far apart as people were in the last study.", notes)
        self.assertIn(f"it's {usd(worth(s, studies, shy=0.5, trusts=True))} and a loss of {usd(-worth(p, people, shy=0.5, trusts=True))}.", notes)
        self.assertIn(f"If only the ones with the highest prices do, the {usd(worth(s, studies))} falls to {usd(left['s', True][0])} and the {usd(worth(p, people))} to {usd(left['p', True][0])}, or to losses of {usd(-left['s', True][1])} and {usd(-left['p', True][1])} if the adviser doesn't know. "
                      f"If only the ones just over 60 cents do, it's {usd(left['s', False][0])} and {usd(left['p', False][0])}, or {usd(left['s', False][1])} and a loss of {usd(-left['p', False][1])}.", notes)
        kept = {w: mean(s["without"] - x) / mean(s["without"] - s["asked"]) for w, x in s["wrong"].items()}
        self.assertIn(f"With 1 in 10 wrong it keeps {kept[0.1]:.0%} and with 3 in 10 {kept[0.3]:.0%}. With 2 in 10 wrong and an adviser who doesn't know it, it's worth ${mean(s['without'] - s['trusts']):.2f} a year.", notes)
        has(f"the question costs the average one {usd(-mean(s['before']))} a year")
        has(f"Asked after, it's worth {usd(mean(s['after']))} with")
        got = O.predictions(self.y, self.r)
        self.assertEqual(sum(held for _, _, held in got), 5)
        has("We wrote ten predictions before it ran, and five held.")
        for text in (f"the family's own break-even ({usd(got[1][1])})", f"what the best number would ({got[2][1]:.0%})", f"a third of its worth ({got[4][1]:.1%})", f"by more than half ({got[6][1]:.0%})", f"what knowing the person would ({got[7][1]:.0%})"):
            has(text)
        gap = O.middle_gap(self.y)
        month = O.CAN_CUT * self.y.income / 12
        never = np.isnan(gap)
        self.assertFalse((never & self.kinds[1]).any())
        usual = [D.middle(self.y, np.nan_to_num(gap) / np.where(month > 0, month, 1), kind & (month > 0) & ~never) for kind in self.kinds]
        words_for = f"{usual[1]:.0%} of a month's spending for the second kind of family, and {usual[0]:.0%} for the ones of the first kind that ever come up short"
        has(f"The usual gap here is {words_for}.")
        self.assertIn(f"where the usual gap here is {words_for} ({(never & self.kinds[0]).sum()} of the {self.kinds[0].sum()} never do).", notes)
        rows = [(mean(O.on_average(self.saved, self.short, O.go_by(self.saved, self.short, (b[0] * b[1]).sum()), *b)), asks(b)) for b in O.other_beliefs().values()]
        self.assertEqual(len(rows), 5)
        has(f"loses the average one {usd(min(a for a, _ in rows))} to {usd(max(a for a, _ in rows))} a year, and the question leaves {usd(min(b for _, b in rows))} to {usd(max(b for _, b in rows))} of that.")
        has("asking everybody about $1,000 gets 24% of what knowing the person would be worth. $3,000 gets 63%, and half a month's income 77%.")   # pinned to the code in the test above

    def test_the_table_in_the_notes(self):
        with open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as f:
            words = f.read().split("### 2026-12-30. nnn: one yes or no gets most of it")[1].split("\n### ")[0]
        real = []
        for name, belief in (("studies", O.belief()), ("people", O.between_people())):
            r = self.r[name]
            for x in (r["keeps it all"], r["models"], r["without"], r["asked"], O.asked_people(self.saved, self.short, *belief, O.NUMBER)):
                real.append(" | ".join(f"${self.y.share(x, k):.0f} (${D.middle(self.y, x, k):.0f})" for k in self.kinds))
        self.assertEqual([line.split(" | ", 1)[1].rstrip(" |") for line in words.splitlines() if line.startswith("| ") and "($" in line], real)

    def test_what_it_prints_after_the_results(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            O.after_the_results(self.y, self.saved, self.short, self.r)
        for line in ("$0.60: $3.91 | $28.40; with 10% of the answers wrong $18.54, with 20% $10.71", "$0.60: $15.76 | $74.42; with 10% of the answers wrong $33.43, with 20% $13.35",
                     "$0.60, yes (33% of the time): a dollar short then costs $0.97 on average, and the best amount is 28% of what can go, middle 0%",
                     "$0.60, no (67% of the time): a dollar short then costs $0.38 on average, and the best amount is 81% of what can go, middle 100%",
                     "$0.60, people are out by 25% (16% of the answers wrong): $25.70", "$0.60, 20% of the ones who should say yes say no: $22.77, and $-4.43 if nobody knows it",
                     "two questions, each family's best numbers: $5.25 | $37.60", "$0.60 as a blanket rule, yes keeps it all and no moves it all: loses $101.95",
                     "the US rows only: $38.97 | $27.87 | $22.54, 81% | $5.33", "$0.40: $12.99", "the gap in the question is $1,000 for everyone (middle $1,000), at $0.60: $4.34, 24%"):
            self.assertIn(line, out.getvalue())


if __name__ == "__main__":
    unittest.main()
