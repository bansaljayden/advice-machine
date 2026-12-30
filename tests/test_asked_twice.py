"""evidence/asked_twice.py: the parts by hand, and what asked_twice.csv says against the notes and the README."""

import csv
import os
import sys
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "evidence"))

import asked_twice as A  # noqa: E402

with open(os.path.join(ROOT, "evidence", "asked_twice.csv"), encoding="utf-8", newline="") as f:
    ROWS = {(r["what"], r["who"]): r for r in csv.DictReader(f)}
FIGURE = {k: float(r["figure"]) for k, r in ROWS.items()}


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return " ".join(f.read().split())


def four(**change):
    """Four made-up families, one weight each, in 2007 dollars with no inflation. The first three could clear the card and keep a
    month's income, and the last one can't."""
    p = dict(weight=np.ones(4), then=1.0, number=[1000, 3000, 9000, 500], number_later=[1000, 4500, 2000, 500], given=[True] * 4, given_later=[True] * 4,
             same_person=[True] * 4, cash=[5000, 5000, 8000, 5000], cash_later=[600, 2500, 9000, 2000], owed=[1000, 1000, 2000, 4000],
             owed_later=[1500, 0, 1000, 3500], month=[2000] * 4, normal=[24000, 30000, 40000, 20000], normal_later=[26000, 30000, 41000, 35000], pays_in_full=[False] * 4,
             bank_limit=[4000, 5000, 6000, 5000], limit_later=[2000, 5000, 3000, 1000], invested_later=[500, 0, 0, 0])
    p.update(change)
    return {k: np.array(v) if isinstance(v, list) else v for k, v in p.items()}


def named(rows):
    return {(what, who): (n, float(x[0])) for what, who, n, x in rows}


class Parts(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(8)

    def test_rank_correlation(self):
        """With whole-number weights it's the same as writing each person down that many times."""
        x = self.rng.normal(size=50).round(1)
        y, w = (x + self.rng.normal(size=50)).round(1), self.rng.integers(1, 4, 50)
        a, b = np.repeat(x, w), np.repeat(y, w)
        place = lambda v: [(v < q).sum() + ((v == q).sum() + 1) / 2 for q in v]
        self.assertAlmostEqual(A.together(x, y, w[None].astype(float))[0], np.corrcoef(place(a), place(b))[0, 1])

    def test_slope(self):
        x, z = self.rng.normal(size=(2, 80))
        y, w = 2 * x - z + self.rng.normal(size=80), self.rng.random(80) + 0.5
        s = np.sqrt(w)
        want = np.linalg.lstsq(np.column_stack([x, z, np.ones(80)]) * s[:, None], y * s, rcond=None)[0][0]
        self.assertAlmostEqual(A.slope(y, [x, z], np.array([w, 2 * w]))[1], want)

    def test_middle(self):
        x, among = np.array([5.0, 1, 9, 3, 7]), np.array([True, True, True, True, False])
        self.assertEqual(A.middle(x, among, np.array([[1.0, 1, 1, 1, 9], [1, 1, 5, 1, 9]])).tolist(), [3, 9])

    def test_split(self):
        """Half of the differences come from the situation, a quarter from the person and a quarter from the day."""
        n = 40000
        situation, person, one, two = self.rng.normal(size=(4, n)) * np.sqrt([[0.5], [0.25], [0.25], [0.25]])
        got = A.split(situation + person + one, 3 + situation + person + two, [situation], np.ones((1, n)))
        np.testing.assert_allclose([g[0] for g in got], [0.5, 0.25, 0.25], atol=0.01)


class ByHand(unittest.TestCase):
    def test_who_counts(self):
        g = A.groups(four())
        self.assertEqual(g["first kind"].tolist(), [True, True, True, False])
        self.assertEqual(g["second kind"].tolist(), [False, False, False, True])
        self.assertFalse(A.groups(four(pays_in_full=[True] * 4))["keepers"].any())

    def test_the_answer_turns(self):
        """After paying they have $4,000, $4,000 and $6,000. The second one's number goes from $3,000 to $4,500, so a yes turns to a no.
        The third one's falls from $9,000 to $2,000, so a no turns to a yes."""
        got = named(A.steady(four(), np.ones((1, 4))))
        self.assertEqual(got["the number says pay, nothing set aside", "first kind"], (3, 2 / 3))
        self.assertEqual(got["yes turns to no, nothing set aside", "first kind"], (2, 0.5))
        self.assertEqual(got["no turns to yes, nothing set aside", "first kind"], (1, 1.0))
        self.assertEqual(got["owes half or less two years later, the number says pay", "first kind"], (2, 0.5))
        self.assertEqual(got["owes half or less two years later, the number says keep", "first kind"], (1, 1.0))

    def test_paid_before_the_crash(self):
        """The first one could have paid $1,000 and still owes it, with $600 in the bank. The second paid it anyway. The third still owes
        $1,000 of its $2,000 and has $9,000. The last one could have paid $3,000, owes $3,500 and has $2,000 and a limit of $1,000."""
        p, w = four(), np.ones((1, 4))
        self.assertEqual(A.still_owed(p).tolist(), [1000, 0, 1000, 3000])
        got = named(A.crash(p, w))
        self.assertAlmostEqual(got["has to borrow some back", "first kind"][1], 1 / 3)
        self.assertEqual(got["stuck", "first kind"][1], 0)
        self.assertEqual((got["has to borrow some back", "second kind"][1], got["stuck", "second kind"][1]), (1, 1))
        self.assertAlmostEqual(got["below a month, as it went", "first kind"][1], 1 / 3)
        self.assertEqual(got["half the limit or less two years later", "had a bank card with a limit"], (4, 0.75))

    def test_no_card_is_no_room(self):
        got = named(A.crash(four(limit_later=[0, 0, 0, np.inf]), np.ones((1, 4))))
        self.assertAlmostEqual(got["stuck", "first kind"][1], 1 / 3)
        self.assertEqual(got["stuck", "second kind"][1], 0)

    def test_cards_with_nothing_on_them(self):
        """Two more families owed nothing both times. One's limit fell to a fifth, the other's went up. To borrow back what it needs the
        first family would owe $900 of a $4,000 limit, and the last one $1,500 of $5,000. Both are more than a fifth."""
        p, more = four(), dict(owed=[0, 0], owed_later=[0, 0], cash_later=[100, 100], bank_limit=[1000, 1000], limit_later=[200, 1500])
        p.update({k: np.append(p[k], v) for k, v in more.items()})
        self.assertEqual(A.no_room(p, np.ones((1, 6)))[0, [0, 3]].tolist(), [0.5, 0.5])
        self.assertEqual(A.no_room(p, np.array([[1.0, 1, 1, 1, 3, 1]]))[0, 0], 0.75)
        p["cash_later"] = np.array([800, 0, 0, 0, 0, 0])
        self.assertEqual(A.no_room(p, np.ones((1, 6)))[0, 0], 0)


    def test_other_ways_to_count(self):
        """The four families, beside many made-up ones that hardly weigh anything (the slopes need them)."""
        rng, n = np.random.default_rng(3), 60
        p = four()
        more = dict(cash=rng.uniform(1e4, 3e4, n), owed=rng.uniform(500, 5000, n), month=rng.uniform(1e3, 3e3, n), number=rng.uniform(500, 9e3, n), given_later=np.zeros(n, bool), given=np.ones(n, bool))
        p = {k: v if np.isscalar(v) else np.concatenate([v, more.get(k, np.zeros(n, v.dtype))]) for k, v in p.items()}
        p |= {"known": list(rng.normal(size=(5, n + 4))), "trouble": {"any": rng.random(n + 4) < 0.5}}
        got = named(A.fourth_check(p, np.concatenate([np.ones(4), np.full(n, 1e-9)])[None]))
        back = "has to borrow some back, "
        value = lambda what, who="first kind": round(got[back + what, who][1], 5)
        self.assertEqual(value("the card takes a tenth to three tenths of the bank money"), 0.33333)
        self.assertEqual([value("with the interest and what they have in CDs, funds, stocks and bonds counted", w) for w in ("first kind", "second kind")], [0, 1])
        self.assertEqual([value("with the interest at today's rates still there", w) for w in ("first kind", "second kind")], [0, 0])
        self.assertEqual([value("and they keep $500 in the bank", w) for w in ("first kind", "second kind")], [0.33333, 1])
        self.assertEqual([value("and they keep half a month's income in the bank", w) for w in ("first kind", "second kind")], [0.33333, 1])
        self.assertEqual(got["the answer turns with somebody else's later number, nothing set aside", "first kind"], (3, 0.5))
        self.assertAlmostEqual(got["the answer turns with somebody else's later number, a month's income set aside", "first kind"][1], 2 / 3)

    def test_somebody_elses_number_counts_by_weight(self):
        """The first would turn with the second's number and not the other way round. The pair counts 2 x 3 both ways."""
        self.assertAlmostEqual(A.somebody_elses(np.array([True, True]), np.array([[True, False], [True, True]]), np.array([[2.0, 3]]))[0], 0.5)


def share(what, who, wide=True):
    r = ROWS[what, who]
    return f"{float(r['figure']):.0%}" + (f" ({float(r['low']):.0%} to {float(r['high']):.0%})" if wide else "")


def number(what, who, by=1.0, digits=1):
    return "{:.{d}f}".format(float(ROWS[what, who]["figure"]) * by, d=digits)


def ends(what, who, by=1.0, digits=1):
    return "({:.{d}f} to {:.{d}f})".format(float(ROWS[what, who]["low"]) * by, float(ROWS[what, who]["high"]) * by, d=digits)


ALL, KEEP, FIRST, SECOND, GAVE = "everybody", "keepers", "first kind", "second kind", "number given"


class WhatItSays(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        notes, cls.readme = read("NOTES.md"), read("README.md")
        part = lambda letter: notes.split(f"### 2026-12-30. {letter}: ")[1].split(" ### ")[0]
        cls.steady, cls.crash, cls.knows, cls.fourth = (part(x) for x in ("ssss", "tttt", "uuuu", "xxxx"))

    def has(self, where, *texts):
        for t in texts:
            with self.subTest(t):
                self.assertTrue(t in where)

    def test_predictions(self):
        self.assertEqual(A.predictions(FIGURE), {"ssss": [False, True, True, False, False, True], "tttt": [True, True, True, False, False, False], "uuuu": [True, True, True]})
        self.has(self.steady, "Three of six held")
        self.has(self.crash, "Three of six held: the first three.")
        self.has(self.knows, "All three held.")

    def test_steady(self):
        s, near, far = "steady: the number", "within a quarter of the first number", "more than three times as high, or less than a third"
        change, across = "follows the bank: change on change", "follows the bank: across families"
        self.has(self.steady,
                 f"| | Everybody ({int(ROWS[s, ALL]['families']):,}) | Keepers ({ROWS[s, KEEP]['families']}) |",
                 f"| Rank correlation of the two numbers | {number(s, ALL, digits=2)} {ends(s, ALL, digits=2)} | {number(s, KEEP, digits=2)} {ends(s, KEEP, digits=2)} |",
                 f"| The same for cash in the bank | {number('steady: cash', ALL, digits=2)} | {number('steady: cash', KEEP, digits=2)} |",
                 f"| The same for a normal year's income | {number('steady: normal income', ALL, digits=2)} | {number('steady: normal income', KEEP, digits=2)} |",
                 f"| Within a quarter of the first number | {share(near, ALL, False)} | {share(near, KEEP)} |",
                 f"| {far[0].upper() + far[1:]} | {share(far, ALL, False)} | {share(far, KEEP, False)} |",
                 f"goes up by about | {number(change, ALL, 10)}% | {number(change, KEEP, 10)}% ({10 * float(ROWS[change, KEEP]['low']):.1f}% to {10 * float(ROWS[change, KEEP]['high']):.1f}%) |",
                 f"says about this much more | {number(across, ALL, 10)}% | {number(across, KEEP, 10)}% ({10 * float(ROWS[across, KEEP]['low']):.1f}% to {10 * float(ROWS[across, KEEP]['high']):.1f}%) |")
        none, month = A.ASIDE
        cell = lambda what, aside, wide: f"{share(f'{what}, {aside}', FIRST, False)} of {ROWS[f'{what}, {aside}', FIRST]['families']}" + (share(f"{what}, {aside}", FIRST)[share(f"{what}, {aside}", FIRST).index(" "):] if wide else "")
        self.has(self.steady,
                 f"| Their 2007 number says pay | {cell('the number says pay', none, False)} | {cell('the number says pay', month, False)} |",
                 f"| A yes turns to a no | {cell('yes turns to no', none, True)} | {cell('yes turns to no', month, True)} |",
                 f"| A no turns to a yes | {cell('no turns to yes', none, False)} | {cell('no turns to yes', month, False)} |",
                 f"| It turns either way | {share(f'the answer turns either way, {none}', FIRST)} | {share(f'the answer turns either way, {month}', FIRST)} |",
                 f"{share('owes half or less two years later, the number says pay', FIRST, False)} of the 107 whose number said pay owed half or less two years later, and "
                 f"{share('owes half or less two years later, the number says keep', FIRST, False)} of the 62 whose number said keep. That's {number('the gap between those two', FIRST, 100, 0)} points, "
                 f"and it could be anything from {100 * float(ROWS['the gap between those two', FIRST]['low']):.0f} to {100 * float(ROWS['the gap between those two', FIRST]['high']):.0f}.",
                 f"{share('the same dollars both times', ALL, False)} gave the same number of dollars both times.")
        said = [float(r["figure"]) for (what, _), r in ROWS.items() if what.startswith("the middle second answer")]
        self.assertEqual(said, [2000, 5000, 5000, 10000, 20000, 50000])
        why = "why the numbers differ: "
        self.has(self.steady,
                 f"a spell without work) | {share(why + 'their situation', ALL, False)} | {share(why + 'their situation', KEEP, False)} |",
                 f"with the situation taken out | {share(why + 'the person, the same both times', ALL, False)} | {share(why + 'the person, the same both times', KEEP)} |",
                 f"or something that changed | {share(why + 'neither', ALL, False)} | {share(why + 'neither', KEEP)} |")

    def test_crash(self):
        both = lambda what, wide=False: " | ".join(f"{float(ROWS[what, who]['figure']):.1%}" + (f" ({float(ROWS[what, who]['low']):.0%} to {float(ROWS[what, who]['high']):.0%})" if wide else "") for who in (FIRST, SECOND))
        back, paid = "has to borrow some back", "below a month, if they'd paid"
        self.has(self.crash,
                 f"| | First kind ({ROWS[back, FIRST]['families']}) | Second kind ({ROWS[back, SECOND]['families']}) |",
                 f"| Has to borrow some back | {both(back, True)} |",
                 f"| The same, with the interest they'd have saved still there | {both(back + ', with the interest saved still there')} |",
                 f"| The same, with CDs, funds, stocks and bonds counted | {both(back + ', with what they have in CDs, funds, stocks and bonds counted')} |",
                 f"| Stuck: the card has no room for it | {both('stuck')} |",
                 f"| Less than a month's income in the bank, as it went | {both('below a month, as it went')} |",
                 f"| If they'd paid | {both(paid)} |")
        still = FIGURE["still owes some of what they'd have paid", FIRST]
        self.assertEqual([round(100 * (1 - still)), round(100 * (still - FIGURE[back, FIRST])), round(100 * FIGURE[back, FIRST])], [28, 60, 12])
        self.has(self.crash, "Two years later 28 owed nothing on their cards. 60 still owed some of it and still had the money for it. 12 had less than that left in the bank.",
                 f"it would have been {number('that many more below a month', FIRST, 100, 0)} points more",
                 f"{share('half the limit or less two years later', 'had a bank card with a limit', False)} of the families with a bank card had half their limit or less",
                 f"{share('no card or no limit left two years later', 'owed nothing both times', False)} had no card or no limit left",
                 f"{share('twice the limit or more two years later', 'had a bank card with a limit', False)} had twice the limit or more",
                 f"needs ${number('dollars to borrow back, the middle one who has to', FIRST, digits=0)} of it ({ROWS['dollars to borrow back, the middle one who has to', FIRST]['families']} families",
                 f"${number('interest saved in two years, average', FIRST, digits=0)} in interest over the two years on average, and ${number('interest saved in two years, middle', FIRST, digits=0)} in the middle")
        full = "stuck, if their limit had gone the way of cards with nothing on them"
        self.has(self.crash, f"{float(ROWS[full, FIRST]['figure']):.1%} of the first kind ({float(ROWS[full, FIRST]['low']):.1%} to {float(ROWS[full, FIRST]['high']):.1%}) and {float(ROWS[full, SECOND]['figure']):.1%} of the second would have been stuck")

    def test_knows(self):
        twice = "trouble when they say twice as much: "
        for name, kind in (("Someone was out of work in the past year", "out of work"), ("Income down by a fifth or more", "income down by a fifth"),
                           ("Unusually high spending", "unusually high spending"), ("Any of the three", "any of the three")):
            self.has(self.knows, f"| {name} | {float(ROWS['trouble: ' + kind, GAVE]['figure']):.1%} | {number(twice + kind, GAVE, 100)} points {ends(twice + kind, GAVE, 100)} |".replace("-0.0", "0.0"))
        ten = 100 * np.log2(10)
        self.has(self.knows, f"{int(ROWS[twice + 'out of work', GAVE]['families']):,} families gave a number.",
                 f"{number(twice + 'out of work', GAVE, ten)} points for being out of work {ends(twice + 'out of work', GAVE, ten)}, and {number(twice + 'any of the three', GAVE, ten)} for any of the three {ends(twice + 'any of the three', GAVE, ten)}")
        keep, pay, more = "has to borrow some back, the number says keep", "has to borrow some back, the number says pay", "that much more often when it says keep"
        self.has(self.knows, f"{share(keep, FIRST, False)} of the {ROWS[keep, FIRST]['families']} whose number said keep would have had to borrow some back, and {share(pay, FIRST, False)} of the {ROWS[pay, FIRST]['families']} whose number said pay",
                 f"That's {number(more, FIRST, 100, 0)} points more, and it could be anything from {-100 * float(ROWS[more, FIRST]['low']):.0f} points less to {100 * float(ROWS[more, FIRST]['high']):.0f} more")

    def test_the_fourth_check(self):
        back = "has to borrow some back"
        of_100 = lambda what, who: "{:.0f} ({:.0f} to {:.0f})".format(*(100 * float(ROWS[what, who][k]) for k in ("figure", "low", "high")))
        for row, what, who in (("Could clear the card (first kind)", back, FIRST), ("and it takes under a tenth of the bank money", f"{back}, the card takes under a tenth of the bank money", FIRST),
                               ("and it takes a tenth to three tenths", f"{back}, the card takes a tenth to three tenths of the bank money", FIRST),
                               ("and it takes three tenths or more", f"{back}, the card takes three tenths or more of the bank money", FIRST), ("Would use all of their extra cash (second kind)", back, SECOND)):
            line = self.fourth.split(f"| {row} |")[1]
            self.assertTrue(line.split("|")[2].strip() == of_100(what, who), (row, of_100(what, who)))
        for row, what in (("As counted", back), ("With the interest they'd have saved, and their CDs, funds, stocks and bonds", f"{back}, with the interest and what they have in CDs, funds, stocks and bonds counted"),
                          ("With the interest at today's rates", f"{back}, with the interest at today's rates still there"), ("And they keep $500 in the bank", f"{back}, and they keep $500 in the bank"),
                          ("And they keep half a month's income", f"{back}, and they keep half a month's income in the bank")):
            self.has(self.fourth, f"| {row} | {float(ROWS[what, FIRST]['figure']):.1%} | {float(ROWS[what, SECOND]['figure']):.1%} |")
        more, other = "trouble when they say twice as much: any of the three", "the answer turns with somebody else's later number, "
        less, up = (abs(100 * float(ROWS[more, KEEP][k])) for k in ("low", "high"))
        self.has(self.fourth, f"from {less:.0f} points less trouble to {up:.0f} more ({ROWS[more, KEEP]['families']} families)",
                 f"it's {-100 * float(ROWS[more, FIRST]['low']):.0f} less to {100 * float(ROWS[more, FIRST]['high']):.0f} more ({ROWS[more, FIRST]['families']})",
                 f"it turns for {share(other + A.ASIDE[0], FIRST)} with nothing set aside, and {share(other + A.ASIDE[1], FIRST)} with a month's income",
                 f"With their own it was {share('the answer turns either way, ' + A.ASIDE[0], FIRST, False)} and {share('the answer turns either way, ' + A.ASIDE[1], FIRST, False)}",
                 "it's {} {} in the same year".format(*(f("steady: the number against the bank money of the same year", GAVE, digits=2) for f in (number, ends))))
        self.has(self.readme, f"we can't tell ({less:.0f} points less to {up:.0f} more)", "With another family's number it turns for about 1 in 3",
                 f"at most {100 * float(ROWS[more, GAVE]['high']):.1f} points more likely")
        self.assertTrue(all(0.28 < FIGURE[other + a, FIRST] < 0.37 for a in A.ASIDE))

    def test_the_readme(self):
        s, back = "steady: the number", "has to borrow some back"
        self.has(self.readme,
                 f"so {int(ROWS[s, ALL]['families']):,} people gave their number twice. Only {share('within a quarter of the first number', ALL, False)} were within a quarter of their first one, and "
                 f"{share('more than three times as high, or less than a third', ALL, False)} were more than three times as high or less than a third",
                 "Take the 147 who could clear the card", "For about 1 in 4 the answer turns",
                 "Two years later 28 owed nothing on their cards, and 60 still owed some of it and still had the money for it. The other 12 (7 to 18 with the families drawn again)",
                 "it would be 3 in 100 if their limits had changed", "44 in 100 would have had less than a month's income, where 31 did anyway", "21 in 100 would have had to borrow some back",
                 "For whether the number is steady three of six held.", "For the crash three of six held.", "For whether the number knows what's coming all three held.")
        self.assertEqual([round(100 * float(ROWS[back, FIRST][k])) for k in ("figure", "low", "high")], [12, 7, 18])
        self.assertTrue(all(0.2 < FIGURE[f"the answer turns either way, {a}", FIRST] < 0.3 and ROWS[f"the answer turns either way, {a}", FIRST]["families"] == "147" for a in A.ASIDE))


if __name__ == "__main__":
    unittest.main()
