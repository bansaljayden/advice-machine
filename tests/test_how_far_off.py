"""python -m unittest tests.test_how_far_off"""

import os
import sys
import unittest

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "experiments"))

import how_far_off as W  # noqa: E402
import how_much as M  # noqa: E402
import one_question as O  # noqa: E402
import safety as S  # noqa: E402
import show_them as T  # noqa: E402


class MadeUp(unittest.TestCase):
    """Four kinds of people, six amounts and three families, with random costs."""

    def setUp(self):
        rng = np.random.default_rng(1)
        self.saved = np.sort(rng.uniform(0, 500, (6, 3)), 0)
        self.hurts = np.sort(rng.uniform(0, 900, (4, 6, 3)), 1)
        self.often = np.sort(rng.uniform(0, 0.4, (6, 3)), 0)
        self.often[0] = self.hurts[:, 0] = 0
        self.costs = self.hurts - self.saved
        self.plans = rng.uniform(0, M.GAP, (4, 3))

    def test_what_people_say(self):
        """Against answers drawn one at a time."""
        chance = W.says(self.plans, 0.2)
        np.testing.assert_allclose(chance.sum(0), 1)
        drawn = np.round(np.clip(self.plans + 600 * np.random.default_rng(2).standard_normal((100_000, 4, 3)), 0, 3000) / 500)
        np.testing.assert_allclose([(drawn == a).mean(0) for a in range(7)], chance, atol=0.01)

    def test_nobody_off_is_the_plain_split(self):
        np.testing.assert_allclose(W.knowing_what_it_says(self.costs, W.says(self.plans, 1e-6)), M.knowing_the_answer(self.costs, np.round(self.plans / 500)))

    def test_everybody_off_is_no_question(self):
        same = np.full((7, 4, 3), 1 / 7)
        np.testing.assert_allclose(W.knowing_what_it_says(self.costs, same), M.knowing_the_answer(self.costs, np.zeros((4, 3))))

    def test_the_answers_one_at_a_time(self):
        chance = W.says(self.plans, 0.3)
        for f in range(3):
            total = 0
            for a in range(7):
                amount = min(range(6), key=lambda i: sum(chance[a, k, f] * self.costs[k, i, f] for k in range(4)))
                total += sum(chance[a, k, f] * (self.costs[k, amount, f] - min(self.costs[k, :, f])) for k in range(4)) / 4
            self.assertAlmostEqual(W.knowing_what_it_says(self.costs, chance)[f], total)

    def test_what_people_pick(self):
        menu = [0, 2, 5]
        lost = lambda curve: W.loses(self.costs, W.picks(self.hurts, self.saved, self.often, menu, curve))
        np.testing.assert_allclose(lost(1), T.with_a_price_that_rises(self.costs, menu))
        np.testing.assert_allclose(lost(0.69), self.by_hand(menu, 0.69))

    def by_hand(self, menu, curve):
        out = []
        for f in range(3):
            total = 0
            for k in range(4):
                felt = lambda i: (self.hurts[k, i, f] * T.weighs(self.often[i, f], curve) / self.often[i, f] if i else 0) - self.saved[i, f]
                total += self.costs[k, min(menu, key=felt), f] - min(self.costs[k, :, f])
            out.append(total / 4)
        return out


class TheFamilies(unittest.TestCase):
    def test_the_costs_are_the_ones_the_split_was_counted_with(self):
        y = S.Years(years=200)
        hurts, saved, often = W.what_it_costs(y, steps=6)
        np.testing.assert_allclose(hurts - saved, np.array([c for c, _ in O.when_cutting_hurts_more(y, saved, 6).values()]))
        np.testing.assert_allclose(often[-1], y.plan(y.most())[0])


if __name__ == "__main__":
    unittest.main()
