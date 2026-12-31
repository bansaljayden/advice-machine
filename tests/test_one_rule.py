"""Tests for experiments/one_rule.py. Run from the main folder: python -m unittest discover tests   (needs numpy)"""

import os
import sys
import unittest

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
for folder in (os.path.join(ROOT, "experiments"), os.path.join(ROOT, "evidence"), ROOT):
    sys.path.insert(0, folder)

import number_or_price as N
import one_rule as R
import safety as S
import spoken_for as F


def text(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


class TheRule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.y = S.Years()
        cls.worth = R.Worth(cls.y)

    def test_what_it_leaves(self):
        y, move = self.y, R.rule(self.y)
        pays = move > 0
        self.assertTrue((move[pays] <= y.owed[pays]).all())
        self.assertTrue(((y.cash - move)[pays] >= (R.month(y) + R.KEEP)[pays] - 1e-6).all())
        self.assertTrue((move[y.rate <= R.LOW_RATE] == 0).all())
        no_reason = (move == 0) & (y.rate > R.LOW_RATE)
        self.assertTrue((y.cash[no_reason] <= (R.month(y) + R.KEEP)[no_reason] + 1e-6).all())

    def test_getting_to_the_next_payday(self):
        """Day by day for every family: with what it needs it never runs out, whatever day the rent is due. With $1 less it does on some day."""
        y = self.y
        loans, home = R.get(y, "home_and_loans"), R.COMES_HOME * R.get(y, "income") / 12
        a_day = np.maximum(0, R.month(y) - loans) / 30
        for paid, days in R.PAID.items():
            need, lowest = R.needs(y, days), np.full(len(y.families), np.inf)
            for due in range(1, 31):
                bank = need.copy()
                for day in range(1, 31):
                    bank -= a_day + (loans if day == due else 0)
                    lowest = np.minimum(lowest, bank)
                    bank += home * days / 30 * (day % days == 0)
            self.assertTrue(np.allclose(lowest[need > 0], 0, atol=1e-6), paid)

    def test_the_same_as_the_other_files(self):
        y, bills = self.y, np.minimum(self.y.locked, R.needs(self.y, 14))
        short = lambda move: F.left(y.year_by_year(move)[0], y, bills).mean(1)
        nothing = np.zeros_like(y.cash)
        for move in (R.rule(y), np.minimum(y.owed, y.cash), y.most() / 2):
            by_hand = N.interest(y, move) - N.interest(y, nothing) - 2.13 * (short(move) - short(nothing))
            self.assertTrue(np.allclose(self.worth(move, "every two weeks", 2.13), by_hand))

    def test_one_year_at_a_time(self):
        """The same for a few families with nothing but plain sums, one made-up year at a time."""
        y = S.Years(years=150)
        worth, move = R.Worth(y), R.rule(y)
        for i in (0, 57, 123, 200, 311, 385):
            f, total = y.families[i], []
            stays = min(f["income"] / 12, f["cash"], R.needs(y, 30)[i])
            for paid_off in (move[i], 0.0):
                saved = short = 0
                for year in range(150):
                    free = f["cash"] - min(f["cash"], f["income"] / 12) - paid_off
                    needs_cash, can_go_on_card = y.cash_costs[i, year], y.card_costs[i, year]
                    gap = max(0, needs_cash - free)
                    rest = max(0, can_go_on_card - max(0, free - needs_cash))
                    room = max(0, f["limit"] - f["bank_card_owed"] + paid_off) * y.has_card[i, year]
                    gap += max(0, rest - room)
                    short += max(0, gap - (min(f["cash"], f["income"] / 12) - stays)) / 150
                    saved += (f["rate"] * (paid_off - min(rest, room) / 2) - y.savings * paid_off) / 150
                total.append(saved - 1.13 * short)
            self.assertAlmostEqual(worth(move, "once a month", 1.13)[i], total[0] - total[1], places=6)

    def test_the_table(self):
        notes, readme = text("NOTES.md"), text("README.md")
        for name, move in R.ways(self.y).items():
            row = " | ".join(f"{100 * share:.0f}% ({100 * worse:.0f})" for _, share, worse in R.scores(self.worth, move).values())
            label = "**The rule**" if name == "the rule" else name[0].upper() + name[1:]
            self.assertIn(f"\n| {label} | {row} |\n", notes)
        for t in (notes, readme):
            self.assertIn(f'"{R.IN_WORDS}"', t)
        ours = R.scores(self.worth, R.rule(self.y))
        self.assertEqual({f"{ours[k][1]:.0%}" for k in ours} & {"90%", "96%"}, {"90%", "96%"})
        self.assertTrue(all(.9 <= round(s, 2) <= .96 for _, s, _ in ours.values()))
        self.assertIn("It gets between 90% and 96% of what the best amount for each family would.", readme)
        self.assertEqual({round(100 * ours[k][2]) for k in ours if k[1] == N.PRICE}, {1, 2})
        self.assertEqual(sorted({round(100 * ours[k][2]) for k in ours if k[1] == N.BEFORE}), [10, 12, 16])
        bills = [100 * self.y.share(R.needs(self.y, d) / np.maximum(R.month(self.y), 1), R.month(self.y) > 0) for d in R.PAID.values()]
        self.assertIn("it takes {:.0f}% of a month's bills if they're paid every week, {:.0f}% every two weeks, {:.0f}% twice a month and {:.0f}% once a month".format(*bills), notes)
        move = R.rule(self.y)
        shares = [100 * self.y.share(x) for x in (move >= self.y.owed - 1, (move > 0) & (move < self.y.owed - 1), move == 0)]
        self.assertIn("It pays all of the card for {:.0f}% of the families, part of it for {:.0f}% and nothing for {:.0f}%.".format(*shares), notes)

    def test_against_the_assistants(self):
        notes, move, paid = text("NOTES.md"), R.rule(self.y), "every two weeks"
        ours, a, b = (R.scores(self.worth, m) for m in (move, R.said(self.y, "1a"), R.said(self.y, "1b")))
        self.assertIn("At $1.13 the rule gets the average family ${:.0f}, 1a's advice ${:.0f} and 1b's ${:.0f}.".format(*(s[paid, N.PRICE][0] for s in (ours, a, b))), notes)
        self.assertIn("At $2.13 it's ${:.0f} for the rule, ${:.0f} for 1a and ${:.0f} for 1b, so ${:.0f} more ({:.0f} to {:.0f}) and ${:.0f} more ({:.0f} to {:.0f})".format(
            *(s[paid, N.BEFORE][0] for s in (ours, a, b)), *R.drawn_again(self.worth, move, R.said(self.y, "1a"), paid, N.BEFORE), *R.drawn_again(self.worth, move, R.said(self.y, "1b"), paid, N.BEFORE)), notes)
        self.assertIn("the rule gets ${:.0f} more at $1.13 ({:.0f} to {:.0f}) and ${:.0f} more at $2.13 ({:.0f} to {:.0f})".format(
            *(x for price in R.PRICES for x in R.drawn_again(self.worth, move, R.said(self.y, "3"), paid, price))), notes)

    def test_the_amount(self):
        """Picked on the families that aren't in the talks: the best worst case is $5,000, with $4,000 next to it."""
        outside = ~R.in_the_talks(self.y)
        self.assertEqual(outside.sum(), 338)
        lowest = dict(zip(R.AMOUNTS, R.shares(self.worth, outside).min(1)))
        self.assertEqual(max(lowest, key=lowest.get), R.KEEP)
        self.assertEqual([f"{lowest[k]:.0%}" for k in (3000, 4000, 5000, 6000, 10000)], ["86%", "91%", "91%", "88%", "79%"])
        half = R.on_the_other_half(self.worth, outside, splits=60)
        self.assertTrue((half[:, 0] >= 2000).all() and (half[:, 0] <= 6000).all())
        self.assertAlmostEqual(half[:, 1:].mean(), .94, delta=.015)

    def test_no_card(self):
        y = S.Years(**R.OTHER["Nothing can go on a card"])
        worth = R.Worth(y)
        got = [R.scores(worth, R.rule(y, keep))["every two weeks", price][1] for keep in (R.KEEP, 10000) for price in R.PRICES]
        self.assertEqual([f"{x:.0%}" for x in got], ["94%", "53%", "95%", "90%"])


if __name__ == "__main__":
    unittest.main()
