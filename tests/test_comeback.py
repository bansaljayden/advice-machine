"""Checks evidence/comeback.py on made-up families whose answers are known. The survey files aren't needed."""

import csv
import os
import sys
import tempfile
import unittest

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "evidence"))

import comeback as c


def person(home, number, december, card, bank, month=3000, relation=1, weight=1.0, **flags):
    row = dict.fromkeys(c.BANK + c.CARD + c.LOANS, np.nan) | dict.fromkeys(c.FLAGS + c.LOAN_FLAGS, 1)
    row |= {"TAGE": 40, "EEDENROLL": 2, "SSUID": home, "PNUM": number, "ERESIDENCEID": "1", "ERELRPE": relation, "WPFINWGT": weight, "month": month, "december": december,
            "TOCCDEBTVAL": card, "TOSAVVAL": bank}
    return row | flags


def alone(home, cards, banks, start=2017, **more):
    return [person(home, 101, start + k, card, bank, **more) for k, (card, bank) in enumerate(zip(cards, banks))]


class Families(unittest.TestCase):
    def test_two_people_are_added_up_and_a_new_partner_is_a_new_family(self):
        d = pd.DataFrame([person("a", 101, 2017, 1000, 5000, weight=7), person("a", 102, 2017, 500, 2000, relation=3, weight=9),
                          person("a", 101, 2018, 1000, 5000), person("a", 201, 2018, 0, 100, relation=4)])
        f = c.families(d).set_index("december")
        self.assertEqual((f.loc[2017, "card"], f.loc[2017, "bank"], f.loc[2017, "month"], f.loc[2017, "weight"]), (1500, 7000, 6000, 7))
        self.assertEqual(len(set(f["family"])), 2)
        self.assertEqual(len(c.in_a_row(c.families(d), 2)), 0)

    def test_a_filled_in_amount_leaves_the_family_out(self):
        d = pd.DataFrame(alone("a", [2000, 0], [9000, 7000]) + [person("b", 101, 2017, 2000, 9000), person("b", 101, 2018, 0, 7000, AOSAVVAL=2)]
                         + [person("c", 101, 2017, 2000, 9000, AOCHKVAL=3, AJSCHKVAL=0), person("c", 101, 2018, 0, 7000)])
        self.assertEqual(sorted(c.in_a_row(c.families(d), 2)["family"]), ["a 101", "c 101"])

    def test_the_head_can_change_and_a_missing_year_breaks_the_row(self):
        d = pd.DataFrame([person("a", 101, 2017, 1000, 0), person("a", 102, 2017, 0, 0, relation=3),
                          person("a", 101, 2018, 1000, 0, relation=3), person("a", 102, 2018, 0, 0)] + alone("b", [1, 2], [0, 0]) + alone("b", [3], [0], 2020))
        f = c.families(d)
        self.assertEqual(len(c.in_a_row(f, 2)), 2)
        self.assertEqual(len(c.in_a_row(f, 3)), 0)

    def test_two_heads_or_three_people_are_left_out(self):
        d = pd.DataFrame([person("a", 101, 2017, 1, 1), person("a", 102, 2017, 1, 1),
                          person("b", 101, 2017, 1, 1), person("b", 102, 2017, 1, 1, relation=3), person("b", 103, 2017, 1, 1, relation=4)])
        self.assertEqual(len(c.families(d)), 0)


class Counts(unittest.TestCase):
    def rows(self, *each):
        return pd.DataFrame([{"family": str(k), "weight": w, "card1": a, "card2": b, "card3": d} for k, (w, a, b, d) in enumerate(each)])

    def test_how_much_is_back(self):
        got = c.back(self.rows((1, 4000, 0, 2000), (1, 2000, 0, 2000)), "card1", "card2", "card3")
        self.assertAlmostEqual(got["back"][0], 4000 / 6000)
        self.assertAlmostEqual(got["three quarters is back"][0], 0.5)
        got = c.back(self.rows((3, 4000, 0, 0), (1, 4000, 0, 8000)), "card1", "card2", "card3")
        self.assertAlmostEqual(got["back"][0], 8000 / 16000)
        self.assertAlmostEqual(got["back, none to all"][0], 4000 / 16000)
        self.assertLessEqual(got["back"][1], got["back"][0])
        self.assertGreaterEqual(got["back"][2], got["back"][0])

    def test_the_middle_one_uses_the_weights(self):
        r = self.rows((1, 0, 0, 0), (1, 0, 0, 0), (5, 0, 0, 0))
        self.assertEqual(c.middle(r, [1, 2, 3])[0], 3)
        self.assertEqual(c.middle(r, [1, 2, 3], np.ones(3))[0], 2)

    def test_a_slip_isnt_taken_for_a_change_that_faded(self):
        rng, n = np.random.default_rng(1), 200_000
        for kept in (0.4, 0.8):
            level, y, p = rng.normal(8000, 1500, n), [], rng.normal(0, 1000 / np.sqrt(1 - kept ** 2), n)
            for _ in range(4):
                y.append(level + p + rng.normal(0, 1000, n))
                p = kept * p + rng.normal(0, 1000, n)
            r = pd.DataFrame({f"card{k + 1}": x for k, x in enumerate(y)}).assign(family=np.arange(n) % 500, weight=1.0)
            self.assertAlmostEqual(c.left_after_a_year(r)[0], kept, delta=0.04)
            self.assertGreater(c.left_if_no_usual_amount(r, 4)[0], kept + 0.05)   # too high when people have a usual amount
            flat = r.assign(**{f"card{k + 1}": x - level for k, x in enumerate(y)})
            self.assertAlmostEqual(c.left_if_no_usual_amount(flat, 3)[0], kept, delta=0.02)

    def test_the_gap_a_year_later(self):
        paid, kept = self.rows(*[(1, 4000, 0, 1000), (3, 4000, 1000, 2000)] * 20), self.rows(*[(1, 4000, 4750, 4750)] * 20)
        self.assertAlmostEqual(c.gap_left(kept, paid)[0], (4750 - 1750) / (4750 - 750))
        self.assertAlmostEqual(c.gap_left(kept, paid, np.ones(60))[0], (4750 - 1500) / (4750 - 500))


    def test_whose_debt_closes_the_gap(self):
        """The ones who paid owe $1,000 more a year later and the others $3,000 less, so three quarters of it is the others."""
        paid, kept = self.rows(*[(1, 9000, 0, 1000)] * 30), self.rows(*[(2, 9000, 9000, 6000)] * 30)
        for got in c.others_part(kept, paid), c.others_part(kept, paid, np.ones(60)):
            np.testing.assert_allclose(got, 0.75)

    def test_the_most_alike(self):
        pool = pd.DataFrame({"bank2": [100.0 * 1.2 ** k for k in range(60)], "month2": 3000.0 + np.arange(60) % 2})
        rows = pd.DataFrame({"bank2": [100.0, pool["bank2"][59]], "month2": 3000.0})
        got = c.most_alike(pool, rows, ["bank2"])
        self.assertEqual([sorted(x) for x in got.tolist()], [list(range(20)), list(range(40, 60))])


    def test_similar_families_are_drawn_again_too(self):
        """Ten families are all held against the same 20, and half of those did it. Drawing only the ten again would give no range at all."""
        rows, pool = (pd.DataFrame({"family": [f"{name}{k}" for k in range(n)], "weight": 1.0}) for name, n in (("a", 10), ("b", 20)))
        alike = np.tile(np.arange(20), (10, 1))
        value, low, high = c.like_them(rows, pool, alike, alike < 10)
        self.assertAlmostEqual(value, 0.5)
        self.assertTrue(0.2 < low < 0.35 and 0.65 < high < 0.8)

    def test_wrong_answers_taken_out(self):
        """Half of 100 families pay it all and none of it comes back, but one answer in five is a $0 by mistake. So 60 seem to have paid, 8 of
        them seem to owe it all again, and the gap seems to close by a third."""
        after = [(0, 0)] * 50 + [(0, 5000)] * 8 + [(0, 0)] * 2 + [(5000, 5000)] * 32 + [(5000, 0)] * 8
        one = lambda name: pd.DataFrame([(f"{name}{k}", 1.0, 5000, *x) for k, x in enumerate(after)], columns=["family", "weight", "card1", "card2", "card3"])
        cards = one("card")
        self.assertAlmostEqual(c.gap_left(cards[cards["card2"] > 0], cards[cards["card2"] == 0])[0], 2 / 3)
        got = c.without_wrong_answers(cards, one("loan"))
        self.assertAlmostEqual(got["how many answers that is"][0], 0.2)
        self.assertAlmostEqual(got["share of the gap left for cards with as many taken out"][0], 1)
        self.assertAlmostEqual(got["share of the gap left for cards with half as many taken out"][0], 0.8)

    def test_how_many_were_never_paid(self):
        """The loans are like the ones above: one answer in five is a $0 by mistake, and nothing really comes back. The cards have the same
        mistakes, and 10 of the 50 that were really paid come back, 2 of them with a $0. So 16 seem to come back, and 8 of those were never paid."""
        kept = [(5000, 5000)] * 32 + [(5000, 0)] * 8
        one = lambda name, after: pd.DataFrame([(f"{name}{k}", 1.0, 5000, *x) for k, x in enumerate(after + kept)], columns=["family", "weight", "card1", "card2", "card3"])
        got = c.never_paid(one("card", [(0, 5000)] * 16 + [(0, 0)] * 44), one("loan", [(0, 5000)] * 8 + [(0, 0)] * 52))
        for how in ("all still there", "like the others"):
            self.assertAlmostEqual(got[f"of the ones that came back, as many wrong answers, {how}"][0], 0.5)
            self.assertAlmostEqual(got[f"how many of the rest came back, as many wrong answers, {how}"][0], 8 / 50)
        self.assertAlmostEqual(got["of the ones that came back, half as many, all still there"][0], 0.25)
        self.assertAlmostEqual(got["of the ones that came back, half as many, like the others"][0], 0.1 / 0.9 * 0.4 * 0.8 / 0.16)

    def test_the_december_before_stands_in(self):
        """Half of a difference is left after a year. Half of the people say $0 by mistake in the middle December and half in the last one."""
        rows = pd.DataFrame([(f"{a}{b}{c}", 1.0, a, a * b, (1000 + a / 2) * c) for a in (2000, 4000) for b in (0, 1) for c in (0, 1)], columns=["family", "weight", "card1", "card2", "card3"])
        self.assertAlmostEqual(c.first_stands_in(rows)[0], 0.5)

    def test_who_would_have_used_it_up(self):
        """The first has used up its $20,000 by the next December, and owes nothing the year after. The second is short by $100 in the end, and
        the interest covers that. The third can only pay $2,000 of its $6,000, and has $1,000 in the end. The last one has no month's income."""
        rows = pd.DataFrame([(4000, 4000, 0, 20000, 3000, 3000), (1000, 1000, 1000, 20000, 5000, 900), (6000, 6000, 6000, 5000, 2500, 1000), (500, 500, 500, 2000, 0, 0)],
                            columns=["card1", "card2", "card3", "bank1", "bank2", "bank3"]).assign(month=3000)
        got = c.used_up(rows)
        self.assertEqual(got[["clears", "either", "two_years", "saved"]].values.tolist(), [[True, True, False, True], [True, True, True, False], [False, True, True, True]])
        self.assertEqual(got["takes"].tolist(), [0.2, 0.05, 1.2])


class WholeThing(unittest.TestCase):
    def test_against_student_loans_and_similar_families(self):
        """Ten families pay $4,000 from savings, and it's all back a year later. The bank goes up by $2,000 for two of them, and for half of
        the others. Student loans are half gone and all back for 5 of 20, and only count when everybody is 30 or older and out of school."""
        d = []
        for k in range(10):
            d += alone(f"paid{k}", [4000, 0, 4000], [20000, 16000, 18000 if k < 2 else 16000])
        for k in range(20):
            d += alone(f"kept{k}", [4000, 4000, 3000], [20000, 16000 if k < 4 else 20000, 22000 if k % 2 else 16000])
            loans = [9000, 3000, 9000 if k < 5 else 3000]
            for more in ({}, {"TAGE": 25}, {"EEDENROLL": 1}):
                d += [row | {"TOEDDEBTVAL": owed} for row, owed in zip(alone(f"loan{k}{more}", [0, 0, 0], [9000] * 3, **more), loans)]
        got = {(r["who"], r["what"]): r for r in c.compared(c.families(pd.DataFrame(d))) if r["how"] == "weighted"}
        value = lambda who, what: (got[who, what]["families"], round(got[who, what]["value"], 4))
        loans, cards = "owes $1,000 or more on student loans, all 30 or older and out of school", "owes $1,000 or more on cards"
        self.assertEqual(value(loans + ", and it fell by half or more", "owed: three quarters is back"), (20, 0.25))
        self.assertEqual(value(loans + ", and it fell by half or more", "a quarter or less is back"), (20, 0.75))
        self.assertEqual(value(cards + ", and it fell by half or more", "owed: three quarters is back"), (10, 1))
        self.assertEqual(value("could clear it, owes $1,000 or more, all years", "the part of the gap closing that's the others paying theirs down"), (30, 0.2))
        who = "could clear it and paid it down, and three quarters or more is back"
        self.assertEqual(value(who, "their bank had gone down by half to twice what they paid"), (10, 1))
        self.assertEqual(value(who, "the bank of similar families who never paid it down went up by that much"), (10, 0.5))
        who = "has that much in the bank and paid it down, owes $1,000 or more, all years"
        self.assertEqual(value(who, "the bank of similar families who didn't pay it down went down by that much"), (10, 0.2))

    def test_the_third_check(self):
        """20 of 40 families with the money for it pay two thirds of their student loans, and 5 of those owe it all again. 10 more look the same
        around December 2022, and 10 don't have the money. On the cards, half pay, and the year after both halves move $1,000 closer."""
        d = []
        for k in range(40):
            d += [row | {"TOEDDEBTVAL": owed} for row, owed in zip(alone(f"loan{k}", [0] * 3, [20000] * 3), [9000, 3000, 9000 if k < 5 else 3000] if k < 20 else [9000] * 3)]
        for name, bank, start in (("late", 20000, 2021), ("thin", 5000, 2017)):
            for k in range(10):
                d += [row | {"TOEDDEBTVAL": owed} for row, owed in zip(alone(f"{name}{k}", [0] * 3, [bank] * 3, start), [9000, 0, 9000])]
        for k in range(20):
            d += alone(f"card{k}", [4000, 0, 0, 1000] if k < 10 else [4000, 4000, 4000, 3000], [20000] * 4)
        got = {(r["who"], r["what"]): r for r in c.third_check(c.families(pd.DataFrame(d))) if r["how"] == "weighted"}
        value = lambda who, what: (got[who, what]["families"], round(got[who, what]["value"], 4))
        fell, most, not_2022 = ", and it fell by half or more", "three quarters is back", ", without December 2022 in the middle"
        self.assertEqual(value("student loans they could clear" + fell, most), (30, 0.5))
        self.assertEqual(value("student loans they could clear" + not_2022 + fell, most), (20, 0.25))
        self.assertEqual(value("student loans" + not_2022 + fell, most), (30, 0.5))
        self.assertEqual(value("student loans they could clear" + not_2022, "share of the gap left after a year"), (40, 0.75))
        self.assertEqual(value("could clear it, owes $1,000 or more, four Decembers", "the others' part of the gap closing in the year after"), (20, 0.5))

    def test_the_home_survey_from_start_to_end(self):
        """Ten families pay $4,000 from savings and get half of the debt and a quarter of the savings back. Ten keep both."""
        d = []
        for k in range(10):
            d += alone(f"paid{k}", [4000, 0, 2000, 2000], [20000, 16000, 17000, 17000])
            d += alone(f"kept{k}", [4000, 4000, 4000, 4000], [20000, 20000, 20500, 21000])
            d += alone(f"cannot{k}", [4000, 0, 4000, 4000], [5000, 1000, 5000, 5000])
        got = {(r["who"], r["what"]): r for r in c.home_survey(c.families(pd.DataFrame(d))) if r["how"] == "weighted"}
        tag = "owes $1,000 or more, all years"
        value = lambda who, what: round(got[f"{who}, {tag}", what]["value"], 4)
        self.assertEqual(value("could clear it", "still owes half as much a year later"), 0.8)   # 40 of 50, because a later December counts as a start too
        self.assertEqual(value("could clear it and paid from savings", "card: back"), 0.5)
        self.assertEqual(value("could clear it and paid from savings", "bank: back"), 0.25)
        self.assertEqual(value("could clear it and paid from savings", "middle change in bank less card, the year after"), -1000)
        self.assertEqual(value("could clear it and didn't pay it down", "middle change in bank less card, the year after"), 500)
        self.assertEqual(got["could clear it and paid it down, " + tag, "card: back"]["families"], 10)
        self.assertEqual(got["has that much in the bank and paid it down, " + tag, "card: back"]["families"], 20)
        between = "could clear it and paid it down, and between a quarter and three quarters is back"
        self.assertEqual([got[between, what]["value"] for what in ("middle change on the card, the year after", "middle change in the bank, the year after", "the bank went up by at least half of what came back")], [2000, 1000, 1])

    def test_last_time(self):
        d = []
        for k in range(30):
            d += alone(f"up{k}", [0, 4000, 0, 4000 if k < 15 else 0], [20000] * 4) + alone(f"there{k}", [4000, 4000, 1000, 1000 if k < 24 else 2500], [20000] * 4)
        got = {(r["who"], r["what"]): r for r in c.last_time(c.in_a_row(c.families(pd.DataFrame(d)), 4)) if r["how"] == "weighted"}
        value = lambda who, what: round(got["could clear it and paid it down" + who, what]["value"], 4)
        self.assertEqual(value(", it had filled up before", "three quarters is back"), 0.5)
        self.assertEqual(value(", it had been there", "three quarters is back"), 0)
        self.assertEqual(value(", it had been there", "back, none to all"), 0.1)
        self.assertEqual(value("", "filled up before less been there: three quarters is back"), 0.5)
        self.assertEqual(value("", "filled up before less been there: back, none to all"), 0.4)

    def test_three_answers_four_months_apart(self):
        d = pd.DataFrame({"family": [1, 1, 1, 2, 2, 2, 3, 3], "when": [0, 4, 8, 0, 4, 12, 0, 4], "weight": 1.0,
                          "card": [2000, 0, 500, 2000, 0, 500, 2000, np.nan]})
        r = c.three_times(d)
        self.assertEqual(list(r["family"]), [1])
        self.assertEqual(list(r.loc[0, ["card1", "card2", "card3"]]), [2000, 0, 500])

    def test_the_two_boxes_that_changed_places(self):
        import openpyxl
        names = ["userid", "date", "weight", "N1_1", "N2_1", "N9_1", "N9_4", "N14_2", "N14_3", "N14_4"]
        book = openpyxl.Workbook()
        book.active.title = "Data"
        for row in ([""] * len(names), names, [1, 202006, 1, 1, 5000, None, None, 0, 1, 0], [2, 202006, 1, 1, 5000, None, 3, 0, 0, 1],
                    [3, 202010, 1, 1, 5000, None, None, 0, 0, 1], [4, 202010, 1, 1, 5000, 2, None, 0, 1, 0], [5, 202010, 1, 0, None, None, None, 0, 0, 1]):
            book.active.append(row)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "book.xlsx")
            book.save(path)
            book.close()
            d = c.credit_survey(path)
        self.assertEqual(list(d["cut"]), [0, 1, 0, 1, 0])
        self.assertEqual(list(d["card"]), [5000, 5000, 5000, 5000, 0])


class Texts(unittest.TestCase):
    def test_last_time_in_the_notes(self):
        with open(os.path.join(ROOT, "evidence", "comeback.csv"), encoding="utf-8", newline="") as f:
            rows = {(r["who"], r["what"]): r for r in csv.DictReader(f) if r["how"] == "weighted"}
        with open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as f:
            notes = f.read()
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        paid, most, some = "could clear it and paid it down", "three quarters is back", "back, none to all"
        cell = lambda who, what: "{:.0%} ({:.0%} to {:.0%})".format(*(float(rows[who, what][k]) for k in ("value", "low", "high")))
        for name, end in (("It had filled up the year before", ", it had filled up before"), ("It had been there", ", it had been there")):
            self.assertIn(f"| {name} | {rows[paid + end, most]['families']} | {cell(paid + end, most)} | {cell(paid + end, some)} |", notes)
        points = lambda who, what: "{:.0f} points ({:.0f} to {:.0f})".format(*(100 * float(rows[who, "filled up before less been there: " + what][k]) for k in ("value", "low", "high")))
        self.assertIn(f"| The first less the second | | {points(paid, most)} | {points(paid, some)} |", notes)
        wide = "has that much in the bank and paid it down"
        families = [rows[wide + end, most]["families"] for end in (", it had filled up before", ", it had been there")]
        shares = [f"{float(rows[wide + end, most]['value']):.0%}" for end in (", it had filled up before", ", it had been there")]
        self.assertIn(f"({families[0]} and {families[1]} families) it's {shares[0]} and {shares[1]}, a gap of {points(wide, most)}", notes)
        value = lambda what: float(rows["could clear it and paid it down, owes $1,000 or more, all years", what]["value"])
        self.assertTrue(0.65 < value("a quarter or less is back") < 0.75 and 0.15 < value("three quarters or more is back") < 0.25)
        self.assertIn("A year later 7 in 10 of them still had it down, and 1 in 5 had nearly all of it back.", readme)
        loans = float(rows["owes $1,000 or more on student loans, all 30 or older and out of school, and it fell by half or more", "owed: three quarters is back"]["value"])
        could = rows["student loans they could clear, and it fell by half or more", "three quarters is back"]
        self.assertTrue(0.15 < loans < 0.25 and 0.09 < float(could["value"]) < 0.11)
        self.assertIn("the same count gives 1 in 5 for those too. (It's 1 in 10 for the ones who had the money to clear their student loans, but that's only 62 payoffs.)", readme)

    def test_the_outside_checks_in_the_notes(self):
        with open(os.path.join(ROOT, "evidence", "comeback.csv"), encoding="utf-8", newline="") as f:
            rows = {(r["who"], r["what"]): r for r in csv.DictReader(f) if r["how"] == "weighted"}
        with open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as f:
            entry = f.read().split("### 2026-12-30. qqqq: ")[1].split("\n### ")[0]
        one = lambda who, what: "{:.0%}".format(float(rows[who, what]["value"]))
        ends = lambda who, what: "{:.0%} to {:.0%}".format(float(rows[who, what]["low"]), float(rows[who, what]["high"]))
        many = lambda who, what: "{:,}".format(int(rows[who, what]["families"]))
        loans, cards = "owes $1,000 or more on student loans, all 30 or older and out of school", "owes $1,000 or more on cards"
        most, left, fell = "owed: three quarters is back", "share of the gap left after a year", ", and it fell by half or more"
        self.assertIn(f"for {one(loans + fell, most)} of those ({ends(loans + fell, most)}, {many(loans + fell, most)} families), and for {one(cards + fell, most)} of the cards ({ends(cards + fell, most)}, {many(cards + fell, most)})", entry)
        self.assertIn(f"{one(loans, left)} of it is left after a year, and {one(cards, left)} for cards", entry)
        back = "could clear it and paid it down, and three quarters or more is back"
        never = "the bank of similar families who never paid it down went up by that much"
        self.assertIn(f"For {one(back, 'the bank went up by at least half of what came back')} of those families", entry)
        self.assertIn(f"it's {one(back, never)} ({ends(back, never)}). Only {one(back, 'their bank had gone down by half to twice what they paid')} of them", entry)
        paid = "has that much in the bank and paid it down, owes $1,000 or more, all years"
        went = "their bank went down by half to twice what they paid"
        similar = "the bank of similar families who didn't pay it down went down by that much"
        self.assertIn(f"for {one(paid, went)} of the families who paid a card down ({ends(paid, went)}), and for {one(paid, similar)} of similar families", entry)
        can, part = "could clear it, owes $1,000 or more, all years", "the part of the gap closing that's the others paying theirs down"
        self.assertIn(f"{one(can, part)} of that is the others paying theirs down ({ends(can, part)})", entry)
        dollars = lambda who: "{:,.0f} {:,.0f} {:,.0f}".format(*(abs(float(rows[f"could clear it and {who}, owes $1,000 or more, all years", "middle change in bank less card, the year after"][k])) for k in ("value", "low", "high"))).split()
        used, kept = dollars("paid from savings"), dollars("didn't pay it down")
        self.assertIn(f"up ${used[0]} (-${used[1]} to ${used[2]}) against ${kept[0]} (-${kept[1]} to ${kept[2]})", entry)

    def test_the_third_check_in_the_notes(self):
        with open(os.path.join(ROOT, "evidence", "comeback.csv"), encoding="utf-8", newline="") as f:
            rows = {(r["who"], r["what"]): r for r in csv.DictReader(f) if r["how"] == "weighted"}
        with open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as f:
            entry = f.read().split("### 2026-12-30. vvvv: ")[1].split("\n### ")[0]
        one = lambda who, what: "{:.0%}".format(float(rows[who, what]["value"]))
        ends = lambda who, what: "{:.0%} to {:.0%}".format(float(rows[who, what]["low"]), float(rows[who, what]["high"]))
        against, could = "cards they could clear against everybody's student loans", "cards they could clear against student loans they could clear"
        start = "if the loans only came back by wrong answers: "
        wrong, full, half = start + "how many answers that is", start + "share of the gap left for cards with as many taken out", start + "share of the gap left for cards with half as many taken out"
        left = "share of the gap left after a year"
        self.assertIn(f"{one('could clear it, owes $1,000 or more, all years', 'share of the gap in card debt left after a year')} of the gap in card debt was left", entry)
        self.assertIn(f"it's {one('owes $1,000 or more on student loans, all 30 or older and out of school', left)}.", entry)
        self.assertIn(f"{one(against, wrong)} ({ends(against, wrong)})", entry)
        self.assertIn(f"{one(against, full)} of the gap is really left ({ends(against, full)}). With half as many it's {one(against, half)} ({ends(against, half)}).", entry)
        self.assertIn(f"it's {one(could, full)} and {one(could, half)}, but that rests on 62 payoffs", entry)
        back = "could clear it and paid it down, and three quarters or more is back"
        never, stayed = (f"the bank of similar families who {who} went up by that much" for who in ("never paid it down", "paid it down, with a quarter or less back"))
        self.assertIn(f"for {one(back, 'the bank went up by at least half of what came back')} of the families, and for {one(back, never)} of similar families who never paid a card down", entry)
        self.assertIn(f"only {one(back, 'their bank had gone down by half to twice what they paid')} of them had paid from savings", entry)
        self.assertIn(f"it's {one(back, stayed)} ({ends(back, stayed)})", entry)
        self.assertIn(f"Now they do both: {ends(back, never)}, where", entry)
        fell, most, not_2022 = ", and it fell by half or more", "three quarters is back", ", without December 2022 in the middle"
        loans = "student loans they could clear"
        self.assertIn(f"it's {one(loans + fell, most)} ({ends(loans + fell, most)}, 62 payoffs)", entry)
        self.assertIn(f"it's {one(loans + not_2022 + fell, most)}, and {one('student loans' + not_2022 + fell, most)} for everybody's", entry)
        four, later = "could clear it, owes $1,000 or more, four Decembers", "the others' part of the gap closing in the year after"
        self.assertIn(f"is {one(four, later)}, from {rows[four, later]['families']} families", entry)
        self.assertTrue(float(rows[four, later]["low"]) < 0.455 and float(rows[four, later]["high"]) > 1)

    def test_the_fourth_check_in_the_notes(self):
        with open(os.path.join(ROOT, "evidence", "comeback.csv"), encoding="utf-8", newline="") as f:
            rows = {(r["who"], r["what"]): r for r in csv.DictReader(f) if r["how"] == "weighted"}
        with open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as f:
            entry = f.read().split("### 2026-12-30. xxxx: ")[1].split("\n### ")[0]
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        of_100 = lambda who, what, wide=True: ("{:.0f} ({:.0f} to {:.0f})" if wide else "{:.0f}").format(*(100 * float(rows[who, what][k]) for k in ("value", "low", "high")))
        used, all_cash = "if they'd paid, the rest would be used up ", "would use all of their extra cash"
        for row, who in (("Could clear the card (first kind)", "could clear it"), ("and it takes under a tenth of the bank money", "could clear it, and it takes under a tenth of the bank money"),
                         ("and it takes a tenth to three tenths", "could clear it, and it takes a tenth to three tenths of the bank money"),
                         ("and it takes three tenths or more", "could clear it, and it takes three tenths or more of the bank money"), ("Would use all of their extra cash (second kind)", all_cash)):
            self.assertIn(f"| {row} | {of_100(who, used + 'within two years')} | {of_100(who, used + 'two years later')} | ", entry)
        nine, saved = [of_100(who, used + "within two years", False) for who in ("could clear it", all_cash)], [of_100(who, used + "within two years, with the interest saved still there", False) for who in ("could clear it", all_cash)]
        self.assertIn(f"In ordinary years {nine[0]} and {nine[1]} of 100 within two years become {saved[0]} and {saved[1]} with the interest at today's rates.", entry)
        self.assertIn(f"**If they'd paid, {nine[0]} in 100 would have had some of it back on the card within two years.**", readme)
        self.assertIn(f"it's {saved[0]} if the interest they'd have saved is still there", readme)
        low, middle, high = (of_100(f"could clear it, and it takes {name} of the bank money", used + "within two years", False) for name in c.TAKES)
        self.assertIn(f"{low} in 100 if it's under a tenth, {middle} if it's a tenth to three tenths, and {high} if it's more. For the ones who'd use all of their extra cash it's {nine[1]}.", readme)
        self.assertIn(f"Counted about the same way it's {of_100('could clear it', used + 'two years later', False)} in ordinary years", readme)
        against = "cards they could clear against everybody's student loans"
        never = lambda what: float(rows[against, "never paid: " + what]["value"])
        came, rest, one, two = "of the ones that came back, ", "how many of the rest came back, ", ", all still there", ", like the others"
        many, half = "as many wrong answers", "half as many"
        low, high = (float(rows[against, "never paid: " + came + many + one][k]) for k in ("low", "high"))
        self.assertIn(f"Then {never(came + many + one):.0%} of those cards were never paid down ({low:.0%} to {high:.0%}), and about 1 in {1 / never(rest + many + one):.0f} of the rest came back. "
                      f"With half as many wrong answers it's {never(came + half + one):.0%}, and about 1 in {1 / never(rest + half + one):.0f}.", entry)
        self.assertIn(f"it's {never(came + many + two):.0%} and {never(came + half + two):.0%}", entry)
        self.assertTrue(all(0.25 < never(came + x + y) < 0.62 for x in (many, half) for y in (one, two)))
        self.assertIn("If wrong answers explain all of the loans that came back, 5 to 6 in 10 of the cards that filled up again were never paid down. If they explain half of them it's about 3 in 10.", readme)
        could, loans = "could clear it, owes $1,000 or more", "owes $1,000 or more on student loans, all 30 or older and out of school"
        left = lambda who, what: "{:.0%}".format(float(rows[who, what]["value"])), lambda who, what: "({:.0%} to {:.0%})".format(*(float(rows[who, what][k]) for k in ("low", "high")))
        before, usual = "left of a difference after a year, going by the year before", "share of a real change left after a year, if nobody has a usual amount"
        self.assertIn(f"{left[0](could, before)} of a difference in card debt is left a year later for the ones who could clear the card {left[1](could, before)}. For student loans it's {left[0](loans, before)} {left[1](loans, before)}. "
                      f"The way mmmm did it gives {left[0](could, usual)} for the same families {left[1](could, usual)}, and 64% for the broader group", entry)

    def test_the_notes(self):
        with open(os.path.join(ROOT, "evidence", "comeback.csv"), encoding="utf-8", newline="") as f:
            rows = {(r["who"], r["what"]): r for r in csv.DictReader(f) if r["how"] == "weighted"}
        with open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as f:
            notes = f.read()

        def line(who, what, tag=", owes $1,000 or more, all years"):
            r = rows[who + tag, what]
            return "{:,} | {:.0%} ({:.0%} to {:.0%})".format(int(r["families"]), *(float(r[k]) for k in ("value", "low", "high")))

        def said(who, what, tag=", owes $1,000 or more, all years"):
            return "{:.0%} {:.0%} {:.0%}".format(*(float(rows[who + tag, what][k]) for k in ("value", "low", "high"))).split()

        can, paid, used = "could clear it", "could clear it and paid it down", "has that much in the bank and paid from savings"
        for name, who, what in (("and still owe at least half as much", can, "still owes half as much a year later"), ("the same two years later", can, "still owes half as much two years later"),
                                ("Of the dollars they paid, back", paid, "card: back"), ("each family kept between none and all of it", paid, "card: back, none to all"),
                                ("families with three quarters or more back", paid, "card: three quarters is back"), ("Of the savings they used, back", used, "bank: back"),
                                ("each family kept between none and all of it", used, "bank: back, none to all"), ("families with three quarters or more back", used, "bank: three quarters is back"),
                                ("the same families' debt, back in dollars", used, "card: back")):
            self.assertIn(f"{name} | {line(who, what)} |", notes)
        owes = "owes $1,000 or more"
        for name, who, what in (("back four months later", owes + " and paid it down", "card: back"), ("cut a limit in the past year", owes, "a lender closed an account or cut a limit in the past year"),
                                ("got at least part of it", owes + " and asked for a card or a higher limit", "got at least part of it")):
            self.assertIn(f"{name} | {line(who, what, '')} |", notes)
        few, some, most = (said(paid, name) for name in ("a quarter or less is back", "between a quarter and three quarters is back", "three quarters or more is back"))
        self.assertIn(f"{few[0]} of the families who paid the card down ({few[1]} to {few[2]}) had a quarter or less of it back a year later. {most[0]} had three quarters or more, and {some[0]} were in between.", notes)
        who = "owed $1,000 or more in one of {} Decembers and had more in the bank"
        three, four = (said(who.format(n), "share of a real change left after a year, if nobody has a usual amount", "") for n in ("three", "four"))
        gap = said(can, "share of the gap in card debt left after a year")
        self.assertIn(f"{three[0]} of a real change is left after a year with three Decembers ({three[1]} to {three[2]}), and {four[0]} with four ({four[1]} to {four[2]})", notes)
        self.assertIn(f"a year later {gap[0]} of that gap was left ({gap[1]} to {gap[2]})", notes)
        capped = said(owes + " and paid it down, amounts up to $25,000", "card: back", "")
        self.assertIn(f"{capped[0]} of the dollars are back after four months ({capped[1]} to {capped[2]})", notes)
        back = rows["could clear it and paid it down, and three quarters or more is back", "middle change on the card, the year after"], rows["could clear it and paid it down, and three quarters or more is back", "middle change in the bank, the year after"]
        self.assertIn("card went up ${:,.0f}, and their bank money went down ${:,.0f} (from down ${:,.0f} to up ${:,.0f})".format(float(back[0]["value"]), *(abs(float(back[1][k])) for k in ("value", "low", "high"))), notes)


if __name__ == "__main__":
    unittest.main()
