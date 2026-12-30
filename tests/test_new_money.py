"""python -m unittest tests.test_new_money"""

import contextlib
import io
import os
import sys
import unittest

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "experiments"))

import in_dollars as D  # noqa: E402
import new_money as M  # noqa: E402
import number_or_price as N  # noqa: E402
import safety as S  # noqa: E402


def family(spend, save, debts, owed=1_000, normal_income=60_000, **more):
    return {"would_spend": spend, "would_save": save, "would_pay_debts": debts, "bank_card_owed": owed, "normal_income": normal_income, **more}


class MadeUp(unittest.TestCase):
    def test_the_four_groups(self):
        cases = {"the card first": [family(50, 0, 50, owed=9_000), family(0, 80, 20), family(0, 50, 50, owed=2_500), family(0, 0, 100)],   # a month is $5,000
                 "the bank first": [family(0, 100, 0), family(90, 10, 0)],
                 "some of each": [family(0, 81, 19), family(34, 33, 33, owed=2_000)],
                 "spent": [family(100, 0, 0)]}
        for name, families in cases.items():
            for f in families:
                self.assertEqual([group for group, who in M.groups([f]).items() if who[0]], [name], f)

    def test_twice_the_number(self):
        """Families whose answers are made from a rule give the rule back."""
        rng = np.random.default_rng(1)
        families = []
        for _ in range(200):
            number, income, cash, owed = 2 ** rng.uniform(8, 16, 4)
            families.append(family(0, 20 + 3 * np.log2(number) - 2 * np.log2(income) + np.log2(cash) - .5 * np.log2(owed), 0, owed=owed, normal_income=income, cash=cash, emergency_number=number, weight=rng.uniform(1, 5)))
        more, low, high, n = M.with_twice_the_number(families + [{**families[0], "emergency_number": 0}], draws=20)
        self.assertEqual(n, 200)
        for x in (more, low, high):
            self.assertAlmostEqual(x, 3, 6)


class TheFamilies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            M.main()
        cls.out, cls.y = out.getvalue(), S.Years()
        cls.groups, cls.first = M.groups(cls.y.families), D.kinds(cls.y)[0]

    def test_the_answers_add_up(self):
        for f in S.FAMILIES:
            total = f["would_spend"] + f["would_save"] + f["would_pay_debts"]
            self.assertTrue(98.9 <= total <= 100.1, total)   # a third each is 33, 33 and 33

    def test_one_family_at_a_time(self):
        for i, f in enumerate(self.y.families):
            on_debts = f["normal_income"] / 12 * f["would_pay_debts"] / 100
            name = ("spent" if f["would_save"] == 0 else "the bank first") if not f["would_pay_debts"] else "the card first" if f["would_save"] == 0 or on_debts >= f["bank_card_owed"] else "some of each"
            self.assertTrue(self.groups[name][i], (i, name))
        np.testing.assert_array_equal(sum(group.astype(int) for group in self.groups.values()), 1)

    def test_the_first_score(self):
        """dddd's five predictions, as they came out the first time."""
        y, first = self.y, self.first
        share, save = lambda x, who: y.share(np.asarray(x, float), who), M.column(y.families, "would_save")
        purpose, card, bank = N.saving_for(y) != "", self.groups["the card first"], self.groups["the bank first"]
        mistake = N.groups(y)["both say pay"] & ~purpose
        self.assertEqual([share(card, first) < .5, share(bank, first) >= .25, M.with_twice_the_number(S.FAMILIES)[1] > 0, share(card, mistake & first) - share(card, ~mistake & first) >= .1,
                          share(save, purpose & first) - share(save, ~purpose & first) >= 5], [True, False, False, False, False])

    def test_what_was_counted_after(self):
        y, first = self.y, self.first
        share = lambda x, who=first: y.share(np.asarray(x, float), who)
        purpose, card, bank, has = N.saving_for(y) != "", self.groups["the card first"], self.groups["the bank first"], N.number_says_pay(y)
        pay, keep = has & ~purpose & card, (~has | purpose) & bank
        self.assertEqual([round(share(x), 2) for x in (pay, keep, ~pay & ~keep)], [0.10, 0.14, 0.77])
        self.assertEqual([int((x & first).sum()) for x in (pay, keep, has, ~has)], [26, 41, 111, 140])
        self.assertEqual([round(share(bank, first & x), 2) for x in (has, ~has)], [0.30, 0.12])
        self.assertEqual([[round(float(x), 2) for x in S.drawn_again(who[first].astype(float), y.weight[first])] for who in (pay, keep)], [[0.06, 0.14], [0.09, 0.19]])

    def test_the_monthly_habit(self):
        """eeee's five predictions, as they came out the first time."""
        y, first, has, monthly, bank = self.y, self.first, N.number_says_pay(self.y), M.column(self.y.families, "saves_every_month") == 1, self.groups["the bank first"]
        share = lambda x, who=first: y.share(np.asarray(x, float), who)
        held = M.more_likely(bank[first].astype(float), [has[first], monthly[first]], y.weight[first])[0]
        self.assertEqual([share(monthly) >= .4, share(monthly, first & has) - share(monthly, first & ~has) >= .1, share(bank, first & monthly) - share(bank, first & ~monthly) >= .05, held >= .12, share(has & monthly) >= .2],
                         [True, False, False, True, False])

    def test_how_much_more_likely(self):
        """With one reason it's the difference between the two shares, and with two made-up ones it gives them back."""
        rng = np.random.default_rng(2)
        a, b, w = rng.random(300) < .5, rng.random(300) < .3, rng.uniform(1, 4, 300)
        hit = rng.random(300)
        self.assertAlmostEqual(M.more_likely(hit, [a], w)[0], np.average(hit[a], weights=w[a]) - np.average(hit[~a], weights=w[~a]))
        np.testing.assert_allclose(M.more_likely(.1 + .2 * a - .3 * b, [a, b], w), [.2, -.3])

    def test_sending_it_to_the_card(self):
        """Month by month, for three made-up families."""
        class y: owed, rate, savings = np.array([250.0, 1200.0, 3000.0]), np.array([.24, .12, .2]), .0043
        months, saved = M.to_the_card(y)
        self.assertEqual(list(months), [3, 12, 30])
        for owed, rate, got in zip(y.owed, y.rate, saved):
            left, total = owed, 0
            for _ in range(12):
                left = max(0, left - M.EACH_MONTH)
                total += (owed - left) * (rate - y.savings) / 12
            self.assertAlmostEqual(got, total)

    def test_with_interest(self):
        class y: owed, rate = np.array([250.0, 3000.0, 9000.0]), np.array([.24, .2, .2])
        months = M.months_with_interest(y)
        self.assertEqual(months[2], np.inf)   # $150 a month in interest
        for owed, rate, got in zip(y.owed[:2], y.rate, months):
            r = rate / 12
            self.assertEqual(got, np.ceil(-np.log(1 - r * owed / M.EACH_MONTH) / np.log(1 + r)))

    def test_the_texts(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f, open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as g:
            readme, notes = f.read(), g.read()
        for where, texts in ((self.out, ("the card first: 47% (119; 39% to 55%) | 36% (53; 26% to 46%)", "the bank first: 20% (52; 14% to 27%) | 11% (16; 5% to 19%)", "some of each: 31% (74; 24% to 38%) | 50% (64; 40% to 60%)", "spent: 2% (6; 0% to 4%) | 3% (2; 0% to 8%)",
                                         "+1.5 points of it (-0.2 to +2.9, 1069 families)", "a mistake by their own words (56): the card first 38%", "the others (195): the card first 50%", "saving for a big expense (115): the card first 42%, the bank first 23%, some of each 34%, spent 1%; would save 40%",
                                         "Put money aside every month: 46% (124; 38% to 53%)", "after paying 44%, the rest 47%", "22% of the ones who do and 19% of the others", "18% more likely, and 18% with the habit held fixed", "every month: 19% (53)", "in 30 months and saves $114 in the first year",
                                         "(kkkk): the card first for 39% of the 52 and 49% of the others", "the plans and the new money all say pay: 9% (24; 5% to 14%)", "a reason to keep it, and the bank first: 15% (42; 10% to 20%)", "If the $100 is all they pay, it's 41 months")),
                             (readme, ("47% would put the card first", "20% would save some and put nothing on debts, and 31% would do some of each", "39% of that one in four would, and 49% of the others", "it's 43%, against 50% of the rest", "By that count it's 30% against 12%",
                                       "all say pay for 9% of the ones who could clear the card (5% to 14% with the families drawn again). For 15% there's a reason", "(If the $100 is all it pays, that's 41 months.)",
                                       "46% of the families who could clear the card do (38% to 53% with the families drawn again)", "the middle family clears its card in 30 months and saves $114 in the first year")),
                             (notes, ("One of the five held (1), and 2, 3, 4 and 5 were wrong", "| The card first | 47% (39% to 55%) | 36% (26% to 46%) |", "| The bank first | 20% (14% to 27%) | 11% (5% to 19%) |", "| Some of each | 31% (24% to 38%) | 50% (40% to 60%) |"))):
            for text in texts:
                self.assertTrue(text in where, text)


if __name__ == "__main__":
    unittest.main()
