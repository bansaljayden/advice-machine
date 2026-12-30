import csv
import os
import sys
import unittest

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [os.path.join(ROOT, "experiments"), ROOT]
import safety as S  # noqa: E402


def by_hand(cash, room, has_card, cash_cost, card_cost, lends=None):
    """One family, one year, step by step. Returns dollars short, put on the card, and taken as a cash advance."""
    room = room if has_card else 0
    gap = max(0, cash_cost - cash)
    left = max(0, cash - cash_cost)
    needs = max(0, card_cost - left)
    on_card = min(needs, room)
    lent = 0 if lends is None else min(gap, room - on_card, lends if has_card else 0)
    return gap - lent + needs - on_card, on_card, lent


class SafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.y = S.Years(years=1500)

    def test_against_one_year_at_a_time(self):
        y, rng = self.y, np.random.default_rng(1)
        move = rng.random(len(y.extra)) * y.most()
        for advance in (None, 1.0, 0.3):
            chance, short, interest = y.plan(move, advance)
            for i in rng.choice(len(y.extra), 20, replace=False):
                lends = None if advance is None else advance * y.limit[i]
                room = max(0, y.limit[i] - y.owed[i] + move[i])
                years = [by_hand(y.extra[i] - move[i], room, y.has_card[i, n], y.cash_costs[i, n], y.card_costs[i, n], lends)
                         for n in range(y.years)]
                self.assertAlmostEqual(short[i], np.mean([s for s, _, _ in years]))
                self.assertAlmostEqual(chance[i], np.mean([s > 0.5 for s, _, _ in years]))
                self.assertAlmostEqual(interest[i], y.rate[i] * (move[i] - np.mean([c for _, c, _ in years]) / 2) - S.SAVINGS_RATE * move[i]
                                       - S.ADVANCE * np.mean([a for _, _, a in years]))

    def test_by_hand(self):
        """$3,000 in the bank, a $2,000 home repair and a $2,500 car repair, $1,000 left on the card."""
        self.assertEqual(by_hand(3000, 1000, True, 2000, 2500), (500, 1000, 0))
        self.assertEqual(by_hand(3000, 1000, False, 2000, 2500), (1500, 0, 0))
        self.assertEqual(by_hand(1000, 3000, True, 2000, 2500), (1000, 2500, 0))      # after moving $2,000 to the card
        self.assertEqual(by_hand(1000, 3000, True, 2000, 2500, 5000), (500, 2500, 500))   # and the card lends what room is left

    def test_over_the_limit(self):
        """A family that owes more than its limit gets no room on the card until it's back under it."""
        y = self.y
        over = np.flatnonzero(y.owed > y.limit)
        self.assertEqual(len(over), 1)
        i, move = int(over[0]), np.zeros_like(y.extra)
        self.assertEqual(y.room[i], 0)
        move[i] = min(y.extra[i], (y.owed[i] - y.limit[i]) / 2)
        self.assertGreater(move[i], 0)
        costs = y.cash_costs[i] + y.card_costs[i]
        self.assertAlmostEqual(y.plan(move)[1][i], np.maximum(0, costs - (y.extra[i] - move[i])).mean())   # the card pays for nothing
        self.assertGreater(y.plan(move)[1][i], y.plan(np.zeros_like(y.extra))[1][i])

    def test_nothing_to_move_has_no_price(self):
        """With a month of rent, loans and food kept back, a few families have no extra cash. They're left out of the share."""
        b = S.Years(years=300, lock="bills")
        price = b.price()[0]
        none = b.most() <= 0
        self.assertTrue(0 < none.sum() < 10 and np.isnan(price[none]).all() and not np.isnan(price[~none]).any())
        self.assertAlmostEqual(S.above(b, price, S.PAYDAY), b.share(price > S.PAYDAY, ~none))
        self.assertFalse(np.isnan(self.y.price()[0]).any())

    def test_a_move_that_costs_interest_is_never_worth_it(self):
        """With nothing more short, the price is above every price if the move saves interest, and below every price if it costs interest."""
        self.assertEqual(S.for_each_dollar(np.array([5.0, -5.0, 0.0, 6.0, -6.0]), np.array([0.0, 0.0, 0.0, 2.0, 2.0])).tolist(), [np.inf, -np.inf, 0.0, 3.0, -3.0])
        y = S.Years(years=300, savings=0.04)
        price, keeps, moves = y.price()
        loses = (moves[2] < keeps[2]) & ~(moves[1] - keeps[1] > 1e-9)     # the card's rate is below what savings earn, and the cash was never needed
        self.assertGreaterEqual(loses.sum(), 1)
        self.assertTrue((price[loses] == -np.inf).all())
        self.assertAlmostEqual(S.above(y, price, S.PAYDAY, loses), 0)

    def test_part_or_all(self):
        """Just below the first price, moving it all is the best of the amounts. Just above the second, keeping it all is. A family's own price is between the two."""
        y, steps = self.y, 12
        below, above = S.part_or_all(y, steps=steps)
        plans = [y.plan(share * y.most()) for share in np.linspace(0, 1, steps)]
        short, saved = (np.array([p[i] for p in plans]) for i in (1, 2))
        price = y.price()[0]
        real = np.isfinite(price) & np.isfinite(below) & np.isfinite(above) & (below > 0.02)
        self.assertGreater(real.sum(), 100)
        self.assertTrue((below[real] <= price[real] + 1e-9).all() and (price[real] <= above[real] + 1e-9).all())
        cost = lambda hurts: hurts[real] * short[:, real] - saved[:, real]
        self.assertTrue((cost(below - 0.01).argmin(0) == steps - 1).all())
        self.assertTrue((cost(above + 0.01).argmin(0) == 0).all())
        nothing_to_move = S.Years(years=300, lock="bills")
        self.assertTrue(np.array_equal(np.isnan(S.part_or_all(nothing_to_move, steps=4)[0]), nothing_to_move.most() <= 0))

    def test_the_dollars_what_stays_would_cover(self):
        y = self.y
        before, after = y.year_by_year(np.zeros_like(y.extra))[0], y.year_by_year(y.most())[0]
        extra = (after - before) * y.weight[:, None]
        covered = (after > 0.5) & (after <= y.locked[:, None])
        self.assertAlmostEqual(S.dollars_what_stays_would_cover(y), float(extra[covered].sum() / extra.sum()))
        self.assertTrue(0 < S.dollars_what_stays_would_cover(y) < 1)
        self.assertTrue((after >= before - 1e-9).all())        # moving cash never leaves a family less short

    def test_what_is_best(self):
        """Nothing, part and all add up, and nobody who'd use all of the cash does best using all of it."""
        for z in (self.y, S.Years(years=300, lock="none")):
            top = S.what_is_best(z)
            for shares in top.values():
                self.assertAlmostEqual(sum(shares), 1)
                self.assertTrue(all(-1e-9 <= x <= 1 + 1e-9 for x in shares))
        keep = S.best(self.y, S.PAYDAY)[1]
        clears = self.y.owed < self.y.extra
        self.assertAlmostEqual(S.what_is_best(self.y)["uses all"][0], self.y.share(keep >= self.y.extra, ~clears))
        self.assertAlmostEqual(S.what_is_best(self.y)["clears"][2], self.y.share(self.y.extra - keep >= self.y.owed, clears))

    def test_the_price_in_the_middle(self):
        """At its own price a family loses the same whether it moves the cash or not. Half of each kind, by weight, is on each side of the middle price."""
        y = self.y
        price, keeps, moves = y.price()
        real = np.isfinite(price)
        self.assertTrue(np.allclose(price[real] * moves[1][real] - moves[2][real], price[real] * keeps[1][real] - keeps[2][real]))
        clears = y.owed < y.extra
        for kind, mid in zip((clears, ~clears), S.middle_price(y)):
            self.assertLessEqual(y.share(price < mid, kind), 0.5)
            self.assertGreaterEqual(y.share(price <= mid, kind), 0.5)
        self.assertGreater(*S.middle_price(y))
        for low, mid, high in zip(S.middle_price(y, q=0.25), S.middle_price(y), S.middle_price(y, q=0.75)):
            self.assertLess(low, mid)
            self.assertLess(mid, high)
        b = S.Years(years=300, lock="bills")
        self.assertFalse(np.isnan(S.middle_price(b)).any())   # the families with nothing to move are left out

    def test_the_price_if_nothing_can_go_on_a_card(self):
        """Then the cash saves them from more dollars short, so it's worth keeping at a lower price."""
        nothing = S.Years(years=1500, **S.SETTINGS["Nothing can go on a card"])
        for a, b in zip(S.middle_price(nothing), S.middle_price(self.y)):
            self.assertLess(a, b)

    def test_what_stays_would_cover(self):
        """Of the short years, the ones where the cash that has to stay in the bank is at least the gap."""
        y = self.y
        move = y.most()
        short = y.year_by_year(move)[0]
        self.assertTrue(np.allclose(short.mean(1), y.plan(move)[1]))
        years = covered = 0.0
        for i in range(len(y.extra)):
            for n in np.flatnonzero(short[i] > 0.5):
                years += y.weight[i]
                covered += y.weight[i] * (short[i, n] <= y.locked[i])
        self.assertAlmostEqual(S.what_stays_would_cover(y, move), covered / years)
        none = S.Years(years=300, lock="none")
        self.assertEqual(S.what_stays_would_cover(none, none.most()), 0)

    def test_the_best_amount_for_each_answer(self):
        """With one answer for everyone it's the best single amount, and each answer's amount is the best one for the families who gave it."""
        y = self.y
        table = S.best(y, S.PAYDAY)[0]
        owns = np.array([int(f["owns_home"]) for f in y.families])
        for answer, amount in S.amount_for_each(y, "Do you own your home?").items():
            cost = (table[:, owns == answer] * y.weight[owns == answer]).sum(1)
            self.assertEqual(S.KEEP[int(np.argmin(cost))], amount)

    def test_more_cash_never_leaves_you_shorter(self):
        y = self.y
        for advance in (None, 1.0):
            last = None
            for keep in S.KEEP:
                _, short, _ = y.plan(np.minimum(y.owed, np.maximum(0, y.extra - keep)), advance)
                if last is not None:
                    self.assertTrue((short <= last + 1e-9).all())
                last = short

    def test_a_card_that_lends_never_leaves_you_shorter(self):
        y = self.y
        move = y.most()
        none, some, all_of_it = (y.plan(move, a)[1] for a in (None, 0.3, 1.0))
        self.assertTrue((all_of_it <= some + 1e-9).all() and (some <= none + 1e-9).all())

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

    def test_out_of_work_costs_no_more_than_the_income_lost(self):
        """With every cost on a card, what needs cash is only rent and loans while out of work."""
        for work, most in ((S.WORK, S.WORK[1]), (None, 1 - S.STILL_COMES_IN), ((S.WORK[1], S.WORK[1]), S.WORK[1])):
            y = S.Years(years=300, card=dict.fromkeys(S.KINDS, 1.0), work=work)
            for j, f in enumerate(y.families):
                self.assertLessEqual(y.cash_costs[j].max(), most * f["income"] + 1e-6)
                self.assertLessEqual(y.cash_costs[j].max(), 12 * f["home_and_loans"] + 1e-6)
                if f["income"] == 0:
                    self.assertEqual(y.cash_costs[j].max(), 0)

    def test_out_of_work_by_hand(self):
        """$60,000 a year: three months out of work cost 3 x 7.4% x $5,000, and a whole year 6 x 7.4% + 6 x 25%."""
        month = 60000 / 12
        gap = lambda weeks: (min(weeks, S.INSURED_WEEKS) * S.WORK[0] + max(0, weeks - S.INSURED_WEEKS) * S.WORK[1]) * 12 / 52 * month
        self.assertAlmostEqual(gap(13), 3 * 470 / 6334 * month)
        self.assertAlmostEqual(gap(52), (6 * 470 + 6 * 470 * 64 / 19) / 6334 * month)
        self.assertEqual([round(x, 2) for x in S.WORK + S.WORK_WITH_CUTS + S.WORK_OF_PAY], [0.07, 0.25, 0.05, 0.19, 0.12, 0.39])
        y = S.Years(years=400, card=dict.fromkeys(S.KINDS, 1.0))
        none = S.Years(years=400, card=dict.fromkeys(S.KINDS, 1.0), work=(0.0, 0.0))
        extra = (y.cash_costs + y.card_costs) - (none.cash_costs + none.card_costs)
        for j, f in enumerate(y.families):
            self.assertLessEqual(extra[j].max(), gap(52) / month * f["income"] / 12 + 1e-6)
        self.assertGreater(extra.max(), 0)

    def test_cards_are_lost_about_as_often_as_planned(self):
        """Nobody out of work would be 1 - 0.9737^4 of the years. Time out of work adds a little."""
        lost = 1 - self.y.has_card.mean()
        self.assertGreater(lost, 1 - (1 - S.LOSE) ** 4)
        self.assertLess(lost, 0.14)

    def test_the_best_amount_is_no_worse_than_any_rule(self):
        y = self.y
        for h in S.PRICES:
            floor = S.best(y, h)[2]
            for k in (0.0, 2000.0, 1e9):
                self.assertTrue((y.cost(np.full_like(y.extra, k), h) >= floor - 1e-9).all())

    def test_their_numbers(self):
        """The sentence for one family says what the plan says."""
        y = self.y
        before, after = y.plan(np.zeros_like(y.extra)), y.plan(y.most())
        for i in (0, 5, int(np.argmax(y.owed < y.extra))):
            words = S.their_numbers(y, i)
            self.assertIn(f"put ${y.most()[i]:,.0f} on the card", words)
            self.assertIn(f"about ${after[2][i] - before[2][i]:,.0f} a year", words)
            self.assertIn(f"from {before[0][i]:.0%} to {after[0][i]:.0%}", words)
            self.assertEqual("the card is paid off" in words, bool(y.owed[i] <= y.extra[i]))
            self.assertTrue(words.endswith("Would you keep the cash or move it?"))

    def test_what_stays_in_the_bank(self):
        """The same families and the same years in every version. What changes is the cash that counts as extra:
        that's what a family can move, and it's also what's there when a cost comes."""
        a, b, c = (S.Years(years=300, lock=k) for k in ("income", "bills", "none"))
        self.assertTrue(len(a.families) == len(b.families) == len(c.families))
        self.assertTrue(np.array_equal(a.cash_costs, b.cash_costs) and np.array_equal(a.has_card, c.has_card))
        self.assertTrue(np.allclose(a.extra, a.cash - a.income / 12) and np.allclose(c.extra, c.cash))
        for j, f in enumerate(b.families):
            self.assertAlmostEqual(b.extra[j], max(0, f["cash"] - f["home_and_loans"] - f["food"]))
        self.assertTrue((a.extra + a.locked == a.cash).all() and (b.locked <= b.cash).all())
        self.assertLess((a.owed < a.extra).sum(), (c.owed < c.extra).sum())   # more of them could clear the card

    def test_learning_uses_only_its_half(self):
        """Changing the other half's costs doesn't change the amounts that were learned."""
        y = self.y
        table = S.best(y, S.PAYDAY)[0]
        train = S.halves(len(y.weight), 1)[0]
        groups = S.groupings(y, train)["Do you own your home?"]
        other = table.copy()
        other[:, ~train] += 1e6 * np.arange(len(S.KEEP))[:, None]
        self.assertTrue((S.learn([table], groups, y.weight, train) == S.learn([other], groups, y.weight, train)).all())

    def test_the_cutoffs_use_only_the_learning_half(self):
        """Changing the other half's answers doesn't move the cutoffs for the thirds."""
        x = np.arange(100.0)
        train = np.arange(100) < 50
        other = x.copy()
        other[~train] += 1e6
        self.assertTrue((S.thirds(x, train)[train] == S.thirds(other, train)[train]).all())
        self.assertEqual(sorted(set(S.thirds(x, train)[train])), [0, 1, 2])
        self.assertTrue((S.thirds(x, train)[~train] == 2).all())


class ReadmeTests(unittest.TestCase):
    def test_readme(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            words = f.read()
        y = S.Years()
        price, now, then = y.price()
        w, clears = y.weight, y.owed < y.extra
        self.assertIn(f"{len(y.families)} real families who owe on a card and have more than a month's income in the bank", words)
        rows = S.by_the_thousand(y)
        for low, high, n, interest, short, tag, below in rows:
            self.assertIn(f"| ${low:,} to ${high:,} ({n} families) | ${interest:,.0f} | ${short:,.0f} | ${tag:.2f} | {below} |", words)
            self.assertLessEqual(below, n)
        change = lambda m: 100 * S.middle((then[0] - now[0])[m], w[m])
        self.assertIn(f"{int(clears.sum())} of the families could clear the card and still have more than a month's income in the bank. For {y.share(price > S.PAYDAY, clears):.0%} of them, "
                      f"that cash costs more than $1.39 for each dollar of trouble it saves, and their chance of a short year goes up by {change(clears):.1f} points "
                      f"in the middle. For the {int((~clears).sum())} who'd have to use all of their extra cash it's {y.share(price > S.PAYDAY, ~clears):.0%}, "
                      f"and {change(~clears):.1f} points.", words)
        top = S.what_is_best(y)
        self.assertIn(f"clearing the card is the best for {top['clears'][2]:.0%} of the {int(clears.sum())}, paying part for {top['clears'][1]:.0%} and paying nothing "
                      f"for {top['clears'][0]:.0%}. Of the {int((~clears).sum())}, paying nothing is best for {top['uses all'][0]:.0%} and paying part for {top['uses all'][1]:.0%}.", words)
        self.assertLess(top["uses all"][2], 0.005)
        in_bank = round((S.middle(y.locked, w) + S.one_amount(y, S.PAYDAY)) / 100) * 100
        self.assertIn(f"The best single amount is ${S.one_amount(y, S.PAYDAY):,.0f}. For the family in the middle, a month's income plus ${S.one_amount(y, S.PAYDAY):,.0f} "
                      f"is about ${in_bank:,.0f}. If a working card can also lend cash, at a 5% fee and 30% interest, it's ${S.one_amount(y, S.PAYDAY, 0.3):,.0f} when the card lends up to 30% of its limit "
                      f"and ${S.one_amount(y, S.PAYDAY, 1.0):,.0f} when it lends all of its unused room. "
                      f"The cash from $5,000 to $10,000 costs ${rows[-1][5]:.2f} for each dollar of trouble it saves, on average.", words)
        self.assertEqual(rows[-1][:2], (5000, 10000))
        floor = {h: S.best(y, h) for h in S.PRICES}
        cost = lambda rule, h: y.share(y.cost(S.RULES[rule](y), h) - floor[h][2])
        self.assertIn(f"it costs them ${cost('Keep what they say they need', S.PAYDAY):,.0f} a year more than the best amount would. "
                      f"Keeping everything costs ${cost('Keep all of it', 10):,.0f} a year even if being $1 short costs $10.", words)
        each, one, _ = S.questions(y, S.PAYDAY)
        by_home, (blind, asked, knows) = S.amount_for_each(y, "Do you own your home?"), S.not_knowing(y)
        self.assertIn(f"**Sorting the families by their accounts changes the amount, but hardly what they lose.** The best amount to keep is ${by_home[0]:,.0f} for renters and "
                      f"${by_home[1]:,.0f} for owners. One amount for everyone loses ${each[S.NO_QUESTION]:,.0f} a year at $1.39, and the question that did best on one half of "
                      f"the families loses ${one:,.0f} on the other half. What being short costs matters more: the best single amount is ${S.one_amount(y, S.PAYDAY):,.0f} at $1.39 "
                      f"and ${S.one_amount(y, 10):,.0f} at $10. If a third of the families were at each of our three prices, one amount for everyone would lose ${blind:,.0f} a year, "
                      f"the best account question ${asked:,.0f}, and knowing each family's price ${knows:,.0f}.", words)
        self.assertNotEqual(by_home[0], by_home[1])
        self.assertLess(each[S.NO_QUESTION] - one, 0.1 * (blind - knows) + 10)
        mid, cheap = S.middle_price(y), S.what_is_best(y, S.ADVANCE)
        below, over = S.part_or_all(y)
        self.assertIn(f"In the middle of the {int(clears.sum())} it's ${mid[0]:.2f}, and in the middle of the {int((~clears).sum())} it's ${mid[1]:.2f}. The spread is wide: a quarter of the "
                      f"{int(clears.sum())} are below ${S.middle_price(y, q=0.25)[0]:.2f} and a quarter above ${S.middle_price(y, q=0.75)[0]:.2f}. A cash advance on a card "
                      f"costs about ${S.ADVANCE:.2f} for each dollar. If that's all a dollar short costs, moving all of it beats keeping all of it for "
                      f"{S.above(y, price, S.ADVANCE, clears):.0%} of the {int(clears.sum())} and {S.above(y, price, S.ADVANCE, ~clears):.0%} of the {int((~clears).sum())}, "
                      f"and moving all of it is the best of the {len(S.KEEP)} amounts to keep that we tried for {cheap['clears'][2]:.0%} and {cheap['uses all'][2]:.0%}. "
                      f"Of the {S.STEPS} evenly spaced amounts in the next line, it's the best for {y.share(S.ADVANCE < below, clears):.0%} and {y.share(S.ADVANCE < below, ~clears):.0%}.", words)
        self.assertLess(cheap["uses all"][2], S.above(y, price, S.ADVANCE, ~clears) - 0.05)   # a price above 35 cents isn't "move it all"
        never = np.isinf(price) & (price > 0)
        self.assertIn(f"{int(never.sum())} of the {int(clears.sum())} have no such price: moving all that can go never left them more short in any of the {S.YEARS:,} made-up years, "
                      f"so it beats keeping all of it whatever a dollar short costs.", words)
        self.assertFalse((never & ~clears).any())
        (all_1, all_2), (keep_1, keep_2) = (S.middle_of(y, x) for x in (below, over))
        part = lambda at, kind: y.share((below < at) & (at < over), kind)
        self.assertIn(f"Moving it all is the best of {S.STEPS} amounts only if a dollar short costs less than the first, and keeping it all only if it costs more than the second. "
                      f"Between a family's own two, moving part is the best. For the {int(clears.sum())} the middle first price is ${all_1:.2f} and the middle second price is ${keep_1:.2f}, "
                      f"and for the {int((~clears).sum())} they're ${all_2:.2f} and ${keep_2:.2f}. Each of those is the middle of all the families, so they aren't one family's rule: "
                      f"at ${mid[0]:.2f}, moving part is the best for {part(mid[0], clears):.0%} of the {int(clears.sum())}, and at ${mid[1]:.2f} for {part(mid[1], ~clears):.0%} "
                      f"of the {int((~clears).sum())}.", words)
        self.assertTrue(all_1 < mid[0] < keep_1 and all_2 < mid[1] < keep_2)
        draws, again = S.other_draws(), S.middle_drawn_again(y)
        ends = lambda i: f"${min(d[i] for d in draws):.2f} to ${max(d[i] for d in draws):.2f}"
        self.assertIn(f"Five other draws of the made-up years put the two middle prices at {ends(0)} and {ends(1)}, and the price that a quarter of the {int(clears.sum())} are above "
                      f"at {ends(2)}. With the families drawn again, the middle 95% is ${again[0][0]:.2f} to ${again[0][1]:.2f} and ${again[1][0]:.2f} to ${again[1][1]:.2f}.", words)
        self.assertEqual(len(draws), 5)
        quarter = S.middle_drawn_again(y, q=0.75)[0]
        self.assertIn(f"The price that a quarter of the {int(clears.sum())} are above is much less firm: with the families drawn again it's ${quarter[0]:.2f} to ${quarter[1]:.2f}. "
                      f"Drawing again means picking {len(y.families)} of the families with replacement and keeping their weights, which isn't the survey's own margin of error.", words)
        self.assertGreater(quarter[1] - quarter[0], 10 * (again[0][1] - again[0][0]))
        self.assertTrue(again[0][0] < mid[0] < again[0][1] and again[1][0] < mid[1] < again[1][1])
        self.assertIn(f"we put the chance that a home repair can go on a card at {S.CAN['home']:.0%}.", words)
        self.assertIn(f"For {y.share(price > S.PAYDAY):.0%} of the families, the price of the cash that would go on the card is above $1.39.", words)
        least, most = (S.Years(card=c) for c in (S.PAID, {**S.CAN, "home": 1.0}))
        self.assertIn(f"It's {S.above(least, least.price()[0], S.PAYDAY):.0%} if only costs like the ones people did pay by card can go on one, "
                      f"and {S.above(most, most.price()[0], S.PAYDAY):.0%} if every home repair could.", words)
        self.assertEqual(words.count("- Losing a card: Fulford"), 1)
        bills, nothing = (S.Years(lock=k) for k in ("bills", "none"))
        self.assertIn(f"If only a month of rent, loans and food has to stay, {S.above(bills, bills.price()[0], S.PAYDAY):.0%} of the families have a price above $1.39, "
                      f"and if nothing has to, {S.above(nothing, nothing.price()[0], S.PAYDAY):.0%}.", words)
        mids = {(k, lends): S.middle_price(z, a) for k, z in (("income", y), ("bills", bills), ("none", nothing)) for lends, a in S.LENDS.items()}
        still = np.zeros_like(y.extra)
        others = S.other_settings()
        lowest = S.middle_price(others["Nothing can go on a card"])
        every = [S.middle_price(z, a) for z in others.values() for a in S.LENDS.values()] + list(mids.values())
        self.assertEqual([min(v[i] for v in every) for i in (0, 1)], list(lowest))
        kept = [S.middle_price(z, a) for name, z in others.items() if "lock" not in S.SETTINGS[name] for a in S.LENDS.values()] + [v for (k, _), v in mids.items() if k == "income"]
        self.assertEqual(len(kept) + 2 * len(S.LENDS), 45)
        together = S.middle_price(S.Years(savings=0.04, **S.SETTINGS["Nothing can go on a card"]))
        self.assertTrue(together[0] < lowest[0] and together[1] < lowest[1])   # two changes together land outside the versions
        near = [S.middle_price(z) for z in others.values()] + [mids["income", lends] for lends in S.LENDS]
        self.assertIn(f"The two middle prices are ${mids['bills', 'none'][0]:.2f} and ${mids['bills', 'none'][1]:.2f} with a month of rent, loans and food, and "
                      f"${mids['none', 'none'][0]:.2f} and ${mids['none', 'none'][1]:.2f} with nothing. If a working card can also lend cash, they go as high as "
                      f"${max(v[0] for v in every):.2f} and ${max(v[1] for v in every):.2f}. Those two are with nothing kept back, where the groups are "
                      f"{int((nothing.owed < nothing.extra).sum())} and {int((~(nothing.owed < nothing.extra)).sum())} families. Over the {len(kept)} versions that keep a month's income back, "
                      f"they go as high as ${max(v[0] for v in kept):.2f} and ${max(v[1] for v in kept):.2f}. The lowest we found are ${lowest[0]:.2f} and ${lowest[1]:.2f}, "
                      f"if no cost at all can go on a card. The {(len(others) + 1) * len(S.LENDS)} versions are the main one and {len(others)} that each change one thing, "
                      f"each with the three ways a card can lend cash, so {len(others) * (len(S.LENDS) - 1)} of them change two things at once. Over the {len(near)} that are "
                      f"no more than one change from the main version, the two middle prices run from ${min(v[0] for v in near):.2f} to ${max(v[0] for v in near):.2f} and from "
                      f"${min(v[1] for v in near):.2f} to ${max(v[1] for v in near):.2f}. Two of the {len(others)} changes together can land outside all "
                      f"{(len(others) + 1) * len(S.LENDS)}.", words)
        self.assertEqual((max(v[0] for v in every), max(v[1] for v in every)), mids["none", "all of its unused room"])
        self.assertIn(f"With a month's income kept back, these families come up short in "
                      f"{y.share(now[0]):.1%} of the years if they move nothing and {y.share(then[0]):.1%} if they move what can go on the card, and that month's income would have "
                      f"covered the gap in {S.what_stays_would_cover(y, still):.0%} and {S.what_stays_would_cover(y, y.most()):.0%} of those years. Of the extra dollars short that "
                      f"a family's price counts, {S.dollars_what_stays_would_cover(y):.0%} fall in such years.", words)
        self.assertIn("Their income fell by $470 a month while unemployment insurance was paid, which is 7% of what they made before taxes. "
                      "Once it ran out we put the fall at 25%, which is the $470 scaled by the study's own percentages.", words)
        self.assertEqual((round(470 / 6334, 2), round(470 * 64 / 19 / 6334, 2)), (0.07, 0.25))
        with open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as f:
            self.assertIn(f'For a family near the middle: "{S.example(y)}"', f.read())
        self.assertIn(f"Paying down a card frees up room on it, once the balance is under the limit (one of the {len(y.families)} families owes more than its limit).", words)
        self.assertEqual(int((y.owed > y.limit).sum()), 1)


class NothingToCompare(unittest.TestCase):
    def test_a_move_that_changes_neither_has_no_price_of_its_own(self):
        saved, short = np.array([5.0, -5.0, 0.0, 6.0]), np.array([0.0, 0.0, 0.0, 2.0])
        self.assertEqual(S.for_each_dollar(saved, short).tolist(), [np.inf, -np.inf, 0.0, 3.0])
        self.assertEqual(S.for_each_dollar(saved, short, np.inf).tolist(), [np.inf, -np.inf, np.inf, 3.0])

    def test_amounts_that_all_do_the_same_are_not_rivals(self):
        class Same:
            def most(self):
                return np.array([1000.0, 0.0])

            def plan(self, move, advance=None):
                return np.zeros(2), np.zeros(2), np.zeros(2)

        below, above = S.part_or_all(Same())
        self.assertEqual((below[0], above[0]), (np.inf, -np.inf))   # every amount is the best at every price
        self.assertTrue(np.isnan(below[1]) and np.isnan(above[1]))   # nothing to move


if __name__ == "__main__":
    unittest.main()
