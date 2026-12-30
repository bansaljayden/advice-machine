import csv
import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [os.path.join(ROOT, "experiments"), os.path.join(ROOT, "evidence"), ROOT]
import when_short as W  # noqa: E402
import when_short_counts as C  # noqa: E402

NEVER = "Never carried an unpaid balance (always pay in full)"


def person(weight=1.0, carried="Some of the time", fund="Yes", pay="c", full="Yes", hard="No", did="", most="$2,000 or more"):
    """One made-up answer sheet."""
    r = {"weight_pop": str(weight), "C2A": "Yes", "C4A": carried, "EF1": fund, "EF5C": full, "EF5D": hard, "EF7": most, "EF7A": ""}
    r.update({f"EF3_{k}": "Yes" if k in pay else "No" for k in C.PAY})
    r.update({f"EF8_{k}": ("" if not C.trouble(r) else "Ticked" if k in did else "Not selected") for k in C.DID})
    return r


def counted(rows):
    return {(r["group"], r["question"], r["answer"]): r for r in C.shares(rows)}


class CountingTests(unittest.TestCase):
    def test_made_up_people(self):
        """Two people with both, weighted 3 and 1. One with card debt and no fund, one with a fund and no card debt."""
        out = counted([person(3, pay="b"), person(1, pay="c", most="$500 to $999"), person(fund="No"), person(carried=NEVER)])
        both = lambda q, a: out["both", q, a]
        self.assertEqual((both("$400", W.OVER_TIME)["share"], both("$400", W.BANK)["share"]), (0.75, 0.25))
        self.assertEqual((both("$400", W.OVER_TIME)["people"], both("$400", W.OVER_TIME)["ticked"]), (2, 1))
        self.assertEqual(both("$400", W.BANK)["effective_people"], 1.6)   # (3 + 1) squared, over 9 + 1
        self.assertEqual(both("$400", W.BANK)["standard_error"], round((0.75 * 0.25 / 1.6) ** 0.5, 4))
        self.assertEqual(both("largest from savings", "under $2,000")["share"], 0.25)
        self.assertEqual(both("group", "of all adults")["share"], round(4 / 6, 4))
        self.assertEqual([out[g, "group", "of all adults"]["ticked"] for g in W.GROUPS], [2, 1, 1, 4])
        self.assertNotIn(("both", "did", W.CARD), out)   # nobody had trouble, so nobody was asked

    def test_who_had_trouble_and_what_they_did(self):
        """Trouble is a bill not paid in full, or one that was hard to pay. Someone who used both counts for neither side."""
        out = counted([person(full="No", did="ef"), person(hard="Yes", did="f"), person(hard="Yes", did="c"), person()])
        both = lambda q, a: out["both", q, a]["share"]
        self.assertEqual(both("last month", "had trouble with a bill"), 0.75)
        self.assertEqual(out["both", "did", W.CARD]["people"], 3)
        self.assertEqual((both("did", W.CARD), both("did", W.SAVINGS)), (round(2 / 3, 4), round(1 / 3, 4)))
        self.assertEqual((both("did", W.ONLY_CARD), both("did", W.ONLY_SAVINGS)), (round(1 / 3, 4), 0))

    def test_the_ones_who_used_neither_savings_nor_a_card(self):
        """Four people with trouble: one used savings, one a card, two neither. Of those two, one paid late and one cut back."""
        out = counted([person(hard="Yes", did="e", most="$500 to $999"), person(hard="Yes", did="fa"), person(hard="Yes", did="a", most="Under $100"),
                       person(hard="Yes", did="c"), person()])
        both = lambda q, a: out["both", q, a]
        self.assertEqual((both("did", W.EITHER)["share"], both("did", W.EITHER)["people"]), (0.5, 4))
        self.assertEqual((both(W.NEITHER, W.LATE)["share"], both(W.NEITHER, W.LATE)["people"], both(W.NEITHER, W.LATE)["ticked"]), (0.5, 2, 1))
        self.assertEqual(both(W.NEITHER, W.CUT_BACK)["share"], 0.5)
        self.assertEqual(both(W.NEITHER, W.LOAN)["ticked"], 0)
        self.assertEqual((both(*W.SMALL_FUND)["share"], both(*W.SMALL_FUND)["people"]), (0.5, 4))   # of the four with trouble
        self.assertEqual(both("largest from savings", "under $2,000")["share"], 0.4)                # of all five
        self.assertNotIn(("both", W.NEITHER, W.SAVINGS), out)

    def test_people_with_a_balance_once_are_in_neither_group(self):
        out = counted([person(carried="Once"), person()])
        self.assertEqual(out["both", "group", "of all adults"]["ticked"], 1)
        self.assertEqual(out["everyone", "group", "of all adults"]["ticked"], 2)
        self.assertFalse(any(group in ("card debt, no fund", "fund, no card debt") for group, _, _ in out))


class FileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = W.read()
        with open(os.path.join(ROOT, "evidence", "when_short.csv"), encoding="utf-8", newline="") as f:
            cls.lines = list(csv.DictReader(f))

    def test_the_counts_file(self):
        rows = self.rows
        self.assertEqual(len(rows), len(self.lines))
        self.assertEqual(sorted({g for g, _, _ in rows}), sorted(W.GROUPS))
        answers = {(q, a) for _, q, a in rows}
        self.assertEqual(len(rows), len(W.GROUPS) * len(answers))
        self.assertEqual(len([1 for q, _ in answers if q == "$400"]), 8)
        for (group, question, answer), (share, error, people, ticked, size) in rows.items():
            self.assertTrue(0 <= share <= 1 and 0 <= ticked <= people and size <= people + 0.05, (group, answer))
            if question != "group":
                self.assertAlmostEqual(error, (share * (1 - share) / size) ** 0.5, places=3)
        for g in W.GROUPS:
            trouble = rows[g, "last month", "had trouble with a bill"]
            self.assertEqual({rows[g, "did", a][2] for _, q, a in rows if q == "did"}, {trouble[3]})   # only they were asked what they did
            self.assertEqual(rows[g, "$400", W.BANK][2], rows[g, "group", "of all adults"][3])
            self.assertEqual(rows[g, W.NEITHER, W.LATE][2], trouble[3] - rows[g, "did", W.EITHER][3])   # the ones who used neither are the rest
            self.assertEqual(rows[(g,) + W.SMALL_FUND][2], trouble[3])
        self.assertEqual(rows["everyone", "group", "of all adults"][0], 1)
        self.assertEqual(rows["everyone", "$400", W.BANK][2], 12932)

    def test_the_gap(self):
        made_up = {("both", "did", W.ONLY_CARD): (0.3, 0, 100, 30, 100.0), ("both", "did", W.ONLY_SAVINGS): (0.1, 0, 100, 10, 100.0)}
        diff, error = W.gap(made_up)
        self.assertAlmostEqual(diff, 0.2)
        self.assertAlmostEqual(error, 0.06)   # the square root of (0.3 + 0.1 - 0.04) / 100
        diff, error = W.gap(self.rows)
        self.assertAlmostEqual(diff, self.rows["both", "did", W.CARD][0] - self.rows["both", "did", W.SAVINGS][0], places=3)
        self.assertGreater(error, 0.02)

    def test_the_predictions(self):
        said = W.predictions(self.rows)
        self.assertEqual(len(said), 5)
        share = lambda q, a: self.rows["both", q, a][0]
        self.assertEqual([held for _, held, _ in said],
                         [share("$400", W.OVER_TIME) >= 0.15, share("$400", W.BANK) < 0.6, share("largest from savings", "under $2,000") >= 0.1,
                          share("last month", "had trouble with a bill") >= 0.1, share("did", W.CARD) > share("did", W.SAVINGS)])
        flipped = dict(self.rows)
        flipped["both", "$400", W.BANK] = (0.5, 0, 1, 1, 1.0)
        self.assertTrue(W.predictions(flipped)[1][1])


class ReadmeTests(unittest.TestCase):
    def test_readme(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            words = f.read()
        rows = W.read()
        both = lambda q, a: f"{rows['both', q, a][0]:.0%}"
        group, trouble = rows["both", "group", "of all adults"], rows["both", "last month", "had trouble with a bill"]
        self.assertIn(f"counts what {group[2]:,} adults told the Fed in its 2025 household survey. {group[3]:,} of them have both", words)
        self.assertIn(f"That's {group[0]:.0%} of adults.", words)
        self.assertIn(f"{both('$400', W.BANK)} of them would pay with money in the bank or cash, and {both('$400', W.OVER_TIME)} would put it on a card and pay it off over time.", words)
        self.assertIn(f"Another {both('$400', 'card, paid in full at the next statement')} would put it on a card and pay it in full at the next statement.", words)
        self.assertIn(f"{both('$400', 'payday loan, deposit advance or overdraft')} would use a payday loan or an overdraft.", words)
        self.assertIn(f"{both('largest from savings', 'under $2,000')} say the largest emergency they could handle right now from savings alone is under $2,000", words)
        self.assertIn(f"Of those {trouble[3]} people, {both('did', 'cut back on other expenses')} cut back on other spending, {both('did', W.SAVINGS)} used savings or a retirement account, "
                      f"{both('did', W.CARD)} used a credit card that they'll pay off over time, {both('did', 'paid a bill late')} paid a bill late and "
                      f"{both('did', 'took out another loan, such as a payday or personal loan')} took out another loan, such as a payday or personal loan.", words)
        held = [h for _, h, _ in W.predictions(rows)]
        numbers = {2: "two", 3: "three", 4: "four", 5: "five", 1: "one", 0: "none"}
        self.assertIn(f"We wrote five predictions before counting. {numbers[sum(held)].capitalize()} held", words)
        diff, error = W.gap(rows)
        self.assertIn(f"a gap of {100 * diff:+.1f} points, give or take {100 * 1.96 * error:.1f}", words)
        self.assertIn(f"{trouble[0]:.0%} had trouble with a bill last month", words)
        neither = rows["both", W.NEITHER, W.LATE]
        self.assertIn(f"What the {trouble[3]} did most was cut back on other spending, then use savings or a card. {both('did', W.EITHER)} used savings or a card. "
                      f"Of the {neither[2]} who used neither, {both(W.NEITHER, W.CUT_BACK)} cut back, {neither[0]:.0%} paid a bill late and "
                      f"{rows['both', W.NEITHER, W.LOAN][3]} took out a loan.", words)
        did = sorted((rows["both", "did", a][0], a) for a in C.DID.values())
        self.assertEqual({a for _, a in did[-3:]}, {W.CUT_BACK, W.SAVINGS, W.CARD})   # the three they did most
        self.assertEqual(did[-1][1], W.CUT_BACK)
        import safety
        families = [f for f in safety.FAMILIES if f["cash"] > f["income"] / 12]
        self.assertIn(f"{both(*W.SMALL_FUND)} of the {trouble[3]} say the largest emergency they could handle from savings is under $2,000, and "
                      f"{sum(f['cash'] < 2000 for f in families)} of the model's {len(families)} families have less than $2,000 in the bank. "
                      f"{sum(f['cash'] - f['income'] / 12 < 2000 for f in families)} of them have less than $2,000 above the month's income the model keeps back.", words)


if __name__ == "__main__":
    unittest.main()
