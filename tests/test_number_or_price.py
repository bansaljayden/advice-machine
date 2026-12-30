"""python -m unittest tests.test_number_or_price"""

import contextlib
import csv
import io
import os
import sys
import unittest

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "experiments"))

import in_dollars as D  # noqa: E402
import number_or_price as N  # noqa: E402
import one_question as O  # noqa: E402
import safety as S  # noqa: E402
import short_prices as P  # noqa: E402
import spoken_for as F  # noqa: E402


class TheFamilies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            N.main()
        cls.out, cls.y = out.getvalue(), S.Years()
        cls.kinds, cls.groups = D.kinds(cls.y), N.groups(cls.y)
        with open(os.path.join(ROOT, "evidence", "card_families.csv"), encoding="utf-8", newline="") as f:
            cls.rows = [(row, family) for row, family in zip(csv.DictReader(f), S.FAMILIES) if family["cash"] > family["income"] / 12]

    def test_the_two_files_have_the_same_families(self):
        self.assertEqual([family for _, family in self.rows], list(self.y.families))
        for row, family in self.rows:
            for ours, theirs in ((family["weight"], row["weight"]), (family["cash"], float(row["checking"]) + float(row["savings"])), (family["emergency_number"], row["emergency_number"]), (family["income"], row["income"])):
                self.assertAlmostEqual(ours, float(theirs), delta=1)
        self.assertEqual([row["saving_now_for"] for row, _ in self.rows], list(N.saving_for(self.y)))
        self.assertEqual([row["saving_now_for"] != "" for row, _ in self.rows], [f["saving_for_a_big_expense"] == 1 for f in self.y.families])
        self.assertEqual({f["saving_for_a_big_expense"] for f in S.FAMILIES}, {0, 1, 5, 6})
        self.assertFalse((N.already_saved(self.y) & (N.saving_for(self.y) != "")).any())
        self.assertEqual((sum(f["saving_for_a_big_expense"] == 6 for f in S.FAMILIES), int((N.already_saved(self.y) & self.kinds[0]).sum())), (12, 6))

    def test_one_family_at_a_time(self):
        """What can go, what's spare and what the number says, from the family's own answers."""
        spare, says = N.spare(self.y), N.number_says_pay(self.y)
        for i, (_, f) in enumerate(self.rows):
            month = f["income"] / 12
            bills, most = min(month, f["home_and_loans"] + f["other_spending"]), min(f["cash"] - month, f["bank_card_owed"])
            self.assertAlmostEqual(spare[i], max(0, min(most, f["cash"] - bills - f["emergency_number"])), delta=1)
            self.assertEqual(says[i], f["cash"] - most - bills >= f["emergency_number"], i)

    def test_every_family_is_in_one_group(self):
        np.testing.assert_array_equal(sum(group.astype(int) for group in self.groups.values()), 1)
        saved, shorts = P.amounts(self.y)[0], F.amounts(self.y, F.spoken_for(self.y)[F.SPOKEN_FOR[1]])
        np.testing.assert_array_equal(self.groups["both say pay"] | self.groups["only the price does"], O.moving_wins(saved, shorts, N.PRICE))

    def test_going_by_the_number(self):
        """A family whose number leaves everything free moves all that can go, and one with nothing spare keeps it all."""
        saved, shorts = P.amounts(self.y)[0], F.amounts(self.y, F.spoken_for(self.y)[F.SPOKEN_FOR[1]])
        lost, spare, most = N.goes_by_the_number(self.y, saved, shorts), N.spare(self.y), self.y.most()
        prices, chance = O.belief()
        for amount, who in ((0, spare == 0), (-1, spare == most)):
            self.assertGreater(who.sum(), 50)
            by_hand = sum(c * (p * shorts[amount] - saved[amount] - (p * shorts - saved).min(0)) for p, c in zip(prices, chance))
            np.testing.assert_allclose(lost[who], by_hand[who], atol=1e-6)

    def test_the_first_score(self):
        """cccc's five predictions, as they came out the first time."""
        first, second = self.kinds
        purpose, share = N.saving_for(self.y) != "", lambda x, who: self.y.share(np.asarray(x, float), who)
        both, only = (self.groups[name] for name in ("both say pay", "only the price does"))
        mistake = both & ~purpose
        low, high = S.drawn_again(mistake[first].astype(float), self.y.weight[first])
        none, everything, part = (N.interest(self.y, move) for move in (np.zeros_like(self.y.extra), self.y.most(), N.spare(self.y)))
        of_it = [share(part - none, kind) / share(everything - none, kind) for kind in self.kinds]
        saved, shorts = P.amounts(self.y)[0], F.amounts(self.y, F.spoken_for(self.y)[F.SPOKEN_FOR[1]])
        self.assertEqual([share(purpose, both & first) < .5, share(mistake, first) >= .25 and low >= .15, share(purpose, only & first) - share(purpose, both & first) < .1,
                          of_it[0] < .6 and of_it[1] < .1, share(N.goes_by_the_number(self.y, saved, shorts), first) > 100], [True, True, True, False, True])
        self.assertEqual((int((mistake & first).sum()), round(share(mistake, first), 3), round(low, 2), round(high, 2)), (56, 0.252, 0.18, 0.33))

    def test_the_texts(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f, open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as g:
            readme, notes = f.read(), g.read()
        for where, texts in ((self.out, (N.in_its_own_words(self.y, N.middle_family(self.y)), "both say pay: 44% | 7% (109 and 10 families)", "only the price does: 45% | 46% (113 and 56 families)", "neither does: 11% | 45% (27 and 66 families)", "the price says pay at $2.13: 73% | 22%", "the price says pay at $2.13, with the bigger bills: 69% | 18%", "both say pay: 42% of 109 | 8% of 10",
                                         "and haven't already saved for it (kkkk): 23% | 6% (52 of the first kind, 17% to 30%); 16 of those expect one and aren't saving for it", "saving or already saved for one: both say pay 46%, only the price does 37%",
                                         "only the price does: 37% of 113 | 52% of 56", "25% | 6% ; the families drawn again: 18% to 33% | 2% to 13%", "50% of $1100 a year | 26% of $753 a year", "a year: $482.50 | $372.62", "no question: $2.01 | $11.88", "telling all of them to move all that can go: $4.34 | $25.08")),
                             (readme, ("both say pay for 44%, only the price does for 45%, and neither does for 11%", "Of the 44%, 46% are saving for a big expense or have already saved for one", "The rest are 23% of all who could clear the card (52 families, 17% to 30% with the families drawn again). 16 of those 52 expect a big expense and aren't saving for it.",
                                       "loses the average one $482 a year at the studies' prices. The adviser loses $2 there with no question at all, and telling all of them to pay in full loses $4.", "it's 73% and 22%, and with the bigger bills 69% and 18%.)")),
                             (notes, ("Four of the five held (1, 2, 3 and 5)", "| Both their number and the price say pay | 44% | 7% |", "| Only the price does | 45% | 46% |", "| Neither does | 11% | 45% |", "| Saving now for a big expense, where both say pay | 42% of 109 | 8% of 10 |"))):
            for text in texts:
                self.assertTrue(text in where, text)


if __name__ == "__main__":
    unittest.main()
