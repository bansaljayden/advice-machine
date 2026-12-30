"""python -m unittest tests.test_how_far_off"""

import contextlib
import io
import os
import sys
import unittest

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "experiments"))

import how_far_off as W  # noqa: E402
import how_much as M  # noqa: E402
import in_dollars as D  # noqa: E402
import one_question as O  # noqa: E402
import safety as S  # noqa: E402
import show_them as T  # noqa: E402
import spoken_for as F  # noqa: E402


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

    def test_everybody_leaning_the_same_way(self):
        """No lean is the plain error. With one, against answers drawn one at a time."""
        plain = W.knowing_what_it_says(self.costs, W.says(self.plans, 0.14))
        np.testing.assert_allclose(W.leaning(self.costs, self.plans, 0, 0.14, 0.14), plain)
        rng, thinks = np.random.default_rng(3), W.says(self.plans, 0.14)
        drawn = np.round(np.clip(self.plans + 900 + 420 * rng.standard_normal((40_000, 4, 3)), 0, 3000) / 500).astype(int)
        for f in range(3):
            moves = [(self.costs[:, :, f] * thinks[a, :, f][:, None]).sum(0).argmin() for a in range(7)]
            lost = np.mean([self.costs[k, np.array(moves)[drawn[:, k, f]], f].mean() - self.costs[k, :, f].min() for k in range(4)])
            self.assertAlmostEqual(W.leaning(self.costs, self.plans, 0.3, 0.14, 0.14)[f], lost, delta=3)

    def test_the_amounts_after_each_answer(self):
        menu, said = W.after_each_answer(self.costs, self.plans), np.round(self.plans / 500)
        for f in range(3):
            for a in range(7):
                same = [k for k in range(4) if said[k, f] == a] or range(4)
                self.assertEqual(menu[a, f], min(range(6), key=lambda i: sum(self.costs[k, i, f] for k in same)))
        columns = np.repeat(np.array([[0], [2], [5]]), 3, 1)
        np.testing.assert_array_equal(W.picks(self.hurts, self.saved, self.often, columns, 0.69), W.picks(self.hurts, self.saved, self.often, [0, 2, 5], 0.69))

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

    def test_the_results(self):
        """hhhh's seven predictions as they came out the first time, and the figures in the texts."""
        with contextlib.redirect_stdout(io.StringIO()) as out:
            W.main()
        out, y = out.getvalue(), S.Years()
        second = D.kinds(y)[1]
        gets = []
        for spoken in (F.spoken_for(y)[F.SPOKEN_FOR[1]], None):
            found = W.compared(y, spoken)
            gets.append({name: 1 - y.share(x, second) / y.share(found["no question"], second) for name, x in found.items()})
        split = lambda g, error: next(v for name, v in g.items() if name.endswith(f"({error})"))
        shown, clue = "shown five, the curve for losses", "shown five, the curve for losses, and the adviser takes the pick as a clue"
        better = lambda g: split(g, "14%") >= g[shown] + 0.2 and split(g, "35%") > g[shown]
        bills, never = gets
        self.assertEqual([split(bills, "8%") >= 0.75, split(bills, "14%") >= 0.65, split(bills, "35%") >= 0.35, bills[shown] < 0.4, better(bills), bills[shown] < bills[clue] < split(bills, "14%"), better(never)], [True] * 7)
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f, open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as g:
            readme, notes = f.read(), g.read()
        for where, texts in ((out, ("no question: $1.28, 0% | $6.35, 0%", "the split, nobody off: $0.10, 92% | $0.53, 92%", "off like the middle person (8%): $0.17, 87% | $0.87, 86%", "allowing for the close fit (14%): $0.26, 80% | $1.27, 80%",
                                    "off like all but 1 in 20 (20%): $0.38, 70% | $1.81, 71%", "allowing for the close fit (35%): $0.69, 46% | $3.42, 46%", "the chances read as they are: $1.29, -1% | $2.94, 54%",
                                    "the curve for losses: $10.44, -716% | $39.28, -519%", "takes the pick as a clue: $0.92, 28% | $5.27, 17%", "allowing for the close fit (14%): $1.02, 75% | $5.11, 72%", "the curve for losses: $20.62, -411% | $130.41, -618%",
                                    "1 96% | 96%; 0.95 88% | 83%; 0.9 50% | 47%", "0.69 -163% | -223%", "-33% 14% | 26%; -20% 57% | 61%", "+20% 62% | 64%; +33% 37% | 37%; +50% -0% | -2%", "when the adviser thinks it's 14%: 34% | 38%")),
                             (readme, ("8% of the whole sum for the middle person, and at most 20% for 95% of them", "the split then gets 86% and 71% of what knowing the person would be worth, or 46% if those errors are really bigger",
                                       "gets 96% if they read the chances right, and does worse than no question if they read them by that curve", "lean the same way by 20% of the sum it still gets about 60%, and by half it's no better than nothing")),
                             (notes, ("All seven held.", "| Off by 8%, like the middle person | 87% | 86% |", "| Off by 14%, the same with the close fit allowed for | 80% | 80% |", "| Off by 35%, the same with the close fit allowed for | 46% | 46% |",
                                      "| Shown five, the curve for losses | -716% | -519% |", "| The same picks, taken as a clue | 28% | 17% |", "at 0.95, where 1 is no curve at all, showing gets 88% and 83%, and at 0.9 it's 50% and 47%",
                                      "still gets 57% to 64%. At a third it's 14% to 37%", "the split gets 34% and 38%"))):
            for text in texts:
                self.assertTrue(text in where, text)


if __name__ == "__main__":
    unittest.main()
