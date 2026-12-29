import os
import sys
import unittest

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [os.path.join(ROOT, "experiments"), ROOT]
import safety as S  # noqa: E402


def by_hand(cash, room, has_card, cash_cost, card_cost):
    """One family, one year, step by step."""
    short = max(0, cash_cost - cash)
    left = max(0, cash - cash_cost)
    needs = max(0, card_cost - left)
    room = room if has_card else 0
    return short + max(0, needs - room), min(needs, room)


class SafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.y = S.Years(years=1500)

    def test_against_one_year_at_a_time(self):
        y, rng = self.y, np.random.default_rng(1)
        move = rng.random(len(y.extra)) * y.most()
        chance, short, interest = y.plan(move)
        for i in rng.choice(len(y.extra), 25, replace=False):
            years = [by_hand(y.extra[i] - move[i], y.room[i] + move[i], y.has_card[i, n], y.cash_costs[i, n], y.card_costs[i, n])
                     for n in range(y.years)]
            self.assertAlmostEqual(short[i], np.mean([s for s, _ in years]))
            self.assertAlmostEqual(chance[i], np.mean([s > 0.5 for s, _ in years]))
            self.assertAlmostEqual(interest[i], y.rate[i] * (move[i] - np.mean([c for _, c in years]) / 2) - S.SAVINGS_RATE * move[i])

    def test_by_hand(self):
        """$3,000 in the bank, a $2,000 home repair and a $2,500 car repair, $1,000 left on the card."""
        self.assertEqual(by_hand(3000, 1000, True, 2000, 2500), (500, 1000))
        self.assertEqual(by_hand(3000, 1000, False, 2000, 2500), (1500, 0))
        self.assertEqual(by_hand(1000, 3000, True, 2000, 2500), (1000, 2500))   # after moving $2,000 to the card

    def test_more_cash_never_leaves_you_shorter(self):
        y = self.y
        last = None
        for keep in S.KEEP:
            _, short, _ = y.plan(np.minimum(y.owed, np.maximum(0, y.extra - keep)))
            if last is not None:
                self.assertTrue((short <= last + 1e-9).all())
            last = short

    def test_same_years_every_time(self):
        a, b = S.Years(years=200), S.Years(years=200)
        self.assertTrue((a.cash_costs == b.cash_costs).all() and (a.has_card == b.has_card).all())

    def test_the_families_and_the_costs(self):
        self.assertEqual(len(S.FAMILIES), 1073)
        self.assertTrue(all(f["cash"] > f["income"] / 12 for f in self.y.families))
        for s in S.SHOCKS:
            self.assertTrue(all(s[k] in (0, 1, 2, 3, 4, 5, 9) for k in S.KINDS))
        adults = sum(s["weight"] for s in S.SHOCKS)
        car = sum(s["weight"] for s in S.SHOCKS if s["car"]) / adults
        self.assertAlmostEqual(car, 0.30, places=2)   # the Fed's report: 30% had a major car repair
        self.assertAlmostEqual(sum(s["weight"] for s in S.SHOCKS if any(s[k] for k in S.KINDS)) / adults, 0.59, places=2)

    def test_which_costs_can_go_on_a_card(self):
        import csv
        with open(os.path.join(ROOT, "evidence", "can_go_on_card.csv"), encoding="utf-8", newline="") as f:
            rows = {r["kind"]: {k: float(v) for k, v in r.items() if k != "kind"} for r in csv.DictReader(f)}
        for kind, r in rows.items():
            paid = r["by_card"] / r["payments"]
            self.assertAlmostEqual(r["paid_by_card"], paid, places=4)
            self.assertAlmostEqual(r["can_go_on_card"], paid + (1 - paid) * r["said_it_takes_cards"] / r["cash_payers_asked"], places=4)
            self.assertGreaterEqual(r["payments"], 30)
        self.assertGreater(rows["gas stations"]["can_go_on_card"], 0.95)   # nearly every gas station takes cards
        self.assertEqual(set(S.CAN), set(S.KINDS))
        self.assertTrue(all(S.PAID[k] <= S.CAN[k] <= 1 for k in S.KINDS))

    def test_more_costs_on_a_card_means_fewer_in_cash(self):
        """The same years, so a cost that can go on a card at a low chance still can at a higher one."""
        low, high, none = S.Years(years=300, card=S.PAID), S.Years(years=300), S.Years(years=300, card=dict.fromkeys(S.KINDS, 0.0))
        self.assertTrue((high.cash_costs <= low.cash_costs + 1e-9).all() and (low.cash_costs <= none.cash_costs + 1e-9).all())
        total = lambda y: y.cash_costs + y.card_costs
        self.assertTrue(np.allclose(total(low), total(high)) and np.allclose(total(high), total(none)))

    def test_cards_are_lost_about_as_often_as_planned(self):
        """Nobody out of work: 1 - 0.9737^4 of the years."""
        y = self.y
        steady = np.array([f["weeks_out_of_work"] == 0 for f in y.families])
        lost = 1 - y.has_card.mean()
        self.assertGreater(lost, 1 - (1 - S.LOSE) ** 4 - 0.005)
        self.assertLess(lost, 0.2)
        self.assertTrue(steady.any())

    def test_the_best_amount_is_no_worse_than_any_rule(self):
        y = self.y
        for h in S.PRICES:
            floor = S.best(y, h)[2]
            for k in (0.0, 2000.0, 1e9):
                self.assertTrue((y.cost(np.full_like(y.extra, k), h) >= floor - 1e-9).all())


class ReadmeTests(unittest.TestCase):
    def test_readme(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            words = f.read()
        y = S.Years()
        self.assertIn(f"{len(y.families)} real families who owe on a card and have more than a month's income in the bank", words)
        rows = S.by_the_thousand(y)
        for low, high, n, interest, short, price in rows:
            self.assertIn(f"| ${low:,} to ${high:,} ({n} families) | ${interest:,.0f} | ${short:,.0f} | ${price:.2f} |", words)
        self.assertIn(f"each dollar of trouble it saves costs ${rows[-1][5]:.2f}.", words)
        floor = {h: S.best(y, h) for h in S.PRICES}
        cost = lambda rule, h: y.share(y.cost(S.RULES[rule](y), h) - floor[h][2])
        self.assertIn(f"it costs them ${cost('Keep what they say they need', S.PAYDAY):,.0f} a year more than the best amount would. "
                      f"Keeping everything costs ${cost('Keep all of it', 10):,.0f} a year even if being $1 short costs $10.", words)
        amount = {h: S.KEEP[int(np.argmin([y.share(row) for row in floor[h][0]]))] for h in S.PRICES}
        self.assertIn(f"the best amount to keep is ${amount[S.PAYDAY]:,.0f} at $1.39 and ${amount[10]:,.0f} at $10.", words)
        price = y.price()[0]
        self.assertIn(f"we put the chance that a home repair can go on a card at {S.CAN['home']:.0%}.", words)
        self.assertIn(f"For {y.share(price > S.PAYDAY):.0%} of the families, the price of all their extra cash is above $1.39.", words)
        least, most = (S.Years(card=c) for c in (S.PAID, {**S.CAN, "home": 1.0}))
        self.assertIn(f"It's {least.share(least.price()[0] > S.PAYDAY):.0%} if only costs like the ones people did pay by card can go on one, "
                      f"and {most.share(most.price()[0] > S.PAYDAY):.0%} if every home repair could.", words)
        found = S.questions(y, S.PAYDAY)
        one = min(v for q, v in found.items() if isinstance(q, str) and q != "One amount for everyone")
        self.assertIn(f"One amount for everyone loses ${found['One amount for everyone']:,.0f} a year at $1.39, and the best single question brings that to ${one:,.0f}.", words)


if __name__ == "__main__":
    unittest.main()
