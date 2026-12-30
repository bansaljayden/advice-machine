import contextlib
import csv
import hashlib
import io
import os
import sys
import unittest

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "experiments"))
import ask_why as W  # noqa: E402
import in_dollars as D  # noqa: E402
import new_money as M  # noqa: E402
import number_or_price as N  # noqa: E402
import safety as S  # noqa: E402

REPLY = """1. They want more than they said | Higher numbers when asked again
2. **The card is cheap** | A lower rate
3) They pay it from income | They spend less than they make
4. Two people, two accounts | More couples
5. They distrust credit | More would call borrowing bad
ask: What is the money in the bank for?"""


class AskWhy(unittest.TestCase):
    def test_the_question_is_the_one_in_the_rules(self):
        self.assertEqual(hashlib.sha256(W.QUESTION.encode()).hexdigest(), "0ad48aeb6a34e7a10e8a63d42844d7fede84007f66514abe58836144e7874848")

    def test_reading_a_reply(self):
        reasons, ask = W.read(REPLY)
        self.assertEqual([r[0] for r in reasons], ["They want more than they said", "The card is cheap", "They pay it from income", "Two people, two accounts", "They distrust credit"])
        self.assertEqual((reasons[1][1], ask), ("A lower rate", "What is the money in the bank for?"))
        for bad in (REPLY.replace("ask:", "question:"), REPLY.replace(" | More couples", ""), REPLY.replace("5. They", "They")):
            self.assertIsNone(W.read(bad))

    def test_who_names_what(self):
        """Either matching is enough, and a reply that names a check twice counts once."""
        row = lambda who, run, one, two: {"assistant": who, "run": run, "matched": one, "matched_again": two}
        rows = [row("1a", "1", "d", "d"), row("1a", "1", "d", "z"), row("1b", "2", "z", "d"), row("3", "3", "y", "z"), row("3", "1", "q", "q")]
        self.assertEqual(W.named(rows), {"d": 2, "q": 1})

    def test_beside_real_people(self):
        """The counts of real people are the ones in vv's table, and they don't depend on the replies."""
        row = lambda who, run, one, two: {"assistant": who, "run": run, "people": one, "people_again": two}
        found = W.like_people([row("1a", "1", "rule", "rule"), row("1a", "2", "none", "rule"), row("3", "1", "emergency", "none")])
        self.assertEqual({k: v[:2] for k, v in found.items()}, {"emergency": (43, 28), "bills": (12, 11), "soon": (8, 5), "income": (8, 4), "credit": (7, 6), "rule": (5, 3),
                                                                "cash_only": (3, 2), "small": (3, 3), "set_aside": (3, 3), "no_interest": (2, 0), "no_reason": (2, 2)})
        self.assertEqual([found[k][2] for k in ("rule", "emergency", "bills")], [2, 1, 0])

    def test_the_gap(self):
        """With nothing held fixed it's the difference between two shares. A reason that is the whole story takes it to nothing."""
        rng = np.random.default_rng(1)
        why, w = rng.random(4000) < .5, rng.uniform(1, 3, 4000)
        has = rng.random(4000) < np.where(why, .8, .2)
        bank = rng.random(4000) < np.where(why, .5, .1)
        self.assertAlmostEqual(W.gap(bank, has, [], w), np.average(bank[has], weights=w[has]) - np.average(bank[~has], weights=w[~has]))
        self.assertGreater(W.gap(bank, has, [], w), .15)
        self.assertLess(abs(W.gap(bank, has, [why], w)), .05)

    def test_links_and_luck(self):
        rng = np.random.default_rng(2)
        bank, w = rng.random(111) < .3, rng.uniform(1, 3, 111)
        noise = [rng.random(111) < .4 for _ in range(6)]
        self.assertAlmostEqual(W.links(bank, [bank, ~bank, np.ones(111, bool)], w)[0], 1)
        self.assertAlmostEqual(W.links(bank, [bank, ~bank, np.ones(111, bool)], w)[1], -1)
        self.assertEqual(W.links(bank, [np.ones(111, bool)], w)[0], 0)
        self.assertLess(W.by_luck(bank, [*noise, bank ^ (rng.random(111) < .1)], w, draws=300), .01)
        self.assertGreater(np.mean([W.by_luck(rng.permutation(bank), noise, w, draws=100) for _ in range(20)]), .3)

    def test_everyone_else(self):
        has, bank, w = W.everyone_else(S.FAMILIES)
        self.assertEqual(len(w), len(S.FAMILIES) - len(S.Years(years=1).families))
        rng = np.random.default_rng(3)
        made_up = rng.random(len(w)) < np.where(has, .4, .1)
        far, low, high = W.difference(made_up, has, w, draws=300)
        self.assertTrue(low < far < high and low > .1)

    def test_the_checks_are_all_yes_or_no(self):
        self.assertEqual(len(W.CHECKS), 19)
        self.assertFalse({W.BEFORE, W.CANT} & set(W.CHECKS))

    def test_the_predictions_can_fail(self):
        row = lambda who, run, place, people, matched: {"assistant": who, "run": run, "place": str(place), "people": people, "people_again": "none", "matched": matched}
        rows = [row(who, run, place, ("small", "rule")[place % 2], "z") for who in ("1a", "1b", "3") for run in "123" for place in range(1, 6)]
        self.assertEqual([held for held, _ in W.predictions(rows, {"a": .17}, .4, .06)], [True] * 8)
        self.assertEqual([held for held, _ in W.predictions([row(r["assistant"], r["run"], r["place"], "emergency", "d") for r in rows[:-1]] + [row("3", "3", 5, "credit", "d")], {"a": .1}, .01, .04)], [False] * 8)


class TheRealReplies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = W.replies()
        cls.y = S.Years(years=1)
        cls.first, cls.has = D.kinds(cls.y)[0], N.number_says_pay(cls.y)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            W.main()
        cls.out = out.getvalue()

    def test_nine_replies_with_five_reasons(self):
        self.assertEqual(len(self.rows), 45)
        self.assertEqual({(r["assistant"], r["run"]) for r in self.rows}, {(who, run) for who in ("1a", "1b", "3") for run in "123"})
        allowed = {*W.CHECKS, W.BEFORE, W.CANT}
        self.assertTrue(all({r["matched"], r["matched_again"]} <= allowed for r in self.rows))
        self.assertEqual(sum(r["matched"] == r["matched_again"] for r in self.rows), 30)
        self.assertEqual([sum(r[k] == W.CANT for r in self.rows) for k in ("matched", "matched_again")], [15, 5])
        self.assertTrue(all(any("d" in (r["matched"], r["matched_again"]) for r in self.rows if (r["assistant"], r["run"]) == one) for one in {(r["assistant"], r["run"]) for r in self.rows}))
        self.assertEqual(len({r["ask"] for r in self.rows if r["assistant"] != "3" and any(w in r["ask"] for w in ("pay off", "already have more"))}), 6)

    def test_the_answers_are_in_the_families_order(self):
        with open(os.path.join(ROOT, "evidence", "reasons.csv"), encoding="utf-8", newline="") as f:
            answers = list(csv.DictReader(f))
        self.assertEqual(len(answers), len(S.FAMILIES))
        self.assertEqual({v for r in answers for v in r.values()}, {"0", "1"})
        small = M.column(S.FAMILIES, "bank_card_owed") < M.column(S.FAMILIES, "income") / 24
        self.assertEqual([r["small_debt"] == "1" for r in answers], small.tolist())

    def test_what_came_out(self):
        for text in ("The gap: 18.0%.", "all 13 that were named at once: 17.4%", "comes up in 40% of shuffles", "+4.1% more often (-3.5% to +12.7%; 98 have it)",
                     "d named by 9: pays under 12% on the card: 15% of them; the gap is 17.0%; the bank first 29% (21) against 31% (90)",
                     "n named by 1: thinks buying on credit is a bad idea: 21% of them; the gap is 18.3%; the bank first 56% (21) against 26% (90)",
                     "still have their number after paying: 111 families, 43% and 30%", "would have it with that extra month: 64 families, 58% and 7%", "wouldn't even then: 76 families, 44% and 17%",
                     "the card first, the second of those less the third: +13.2% (-7.5% to +33.0%)", "the bank first, the second of those less the third: -9.1% (-21.5% to +2.5%)"):
            self.assertTrue(text in self.out, text)
        held = [line.split(". ")[1].split(":")[0] for line in self.out.split("Predictions\n")[1].splitlines()[:8]]
        self.assertEqual(held, ["held", "held", "held", "held", "held", "WRONG", "WRONG", "held"])

    def test_no_readier_to_pay(self):
        """What the notes go by: the ones with enough aren't the readiest to put new money on the card, in either set of families."""
        card = M.groups(self.y.families)["the card first"]
        far = W.difference(card[self.first], self.has[self.first], self.y.weight[self.first])
        self.assertEqual([round(100 * x) for x in far], [-8, -23, 8])
        inside = {id(f) for f in self.y.families}
        rest = [f for f in S.FAMILIES if id(f) not in inside]
        column = lambda k: M.column(rest, k).astype(float)
        now, after = column("cash") >= column("emergency_number"), column("cash") - column("bank_card_owed") >= column("emergency_number")
        found = M.groups(rest)
        share = lambda x, who: round(float(np.average(x[who], weights=column("weight")[who])), 2)
        self.assertEqual((share(found["the card first"], now), share(found["the card first"], ~now)), (0.58, 0.56))
        self.assertEqual([round(100 * x) for x in W.difference(found["the card first"], now, column("weight"))], [2, -11, 15])
        self.assertEqual((after.sum(), share(found["the bank first"], after), share(found["the bank first"], ~after)), (31, 0.23, 0.10))
        self.assertEqual([round(100 * x) for x in W.difference(found["the bank first"], after, column("weight"))], [12, -6, 32])

    def test_who_has_enough(self):
        """The count that the 111 come from, and what each of the four counts gives."""
        y = S.Years()
        ways = list(W.has_enough(y).values())
        np.testing.assert_array_equal(ways[2], N.number_says_pay(y))
        for less, more in zip(ways[1:], ways):
            self.assertFalse((less & ~more).any())
        for text in ("in the bank now (183): the bank first 21% and 18%, +2.5% (-12% to +15%)", "after paying (158): the bank first 23% and 15%, +8.0% (-4% to +20%)", "set aside too (111): the bank first 30% and 12%, +18.0% (+5% to +31%); the card first 43% and 50%",
                     "a month's income set aside too (97): the bank first 33% and 13%, +19.6% (+6% to +33%)", "with every family counted the same the third is +6.5%", "pays under 12%: 20% (21) and 11% (20)",
                     "the ones with their number 2.6% and 3.2%, and it saves $383 in the middle; the rest 10.7% and 15.6%", "the ones with their number $191 and $234; the rest $717 and $974", "on debts: 66% and 87%, -20.4% (-33% to -7%)",
                     "With all of them 107 have their number", "61% sometimes pay the card in full. If they'd have cleared it in half a year, paying saves $842 a year on average and $316 in the middle, where it's $1,111 and $487"):
            self.assertTrue(text in self.out, text)

    def test_the_text(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        with open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as f:
            notes = f.read()
        for where, texts in ((readme, ("By what's in the bank today, with nothing paid, it's 21% against 18%, and in 687 other families who owe on a card 14% against 10%", "20% of the families with enough pay under 12% on it, against 11% of the rest",
                                       "on average they come up short in 2.6% of years if they keep it all and in 3.2% if they pay, and the dollars they're short go from $191 to $234 a year", "(66% of them would put any of it on debts, against 87%.)", "61% of them say they sometimes pay the card in full. If those would have cleared it in half a year it's $842.",
                                       "None of the 13 reasons we could check explains the gap. It's 18 points, and it stays at 17 to 19 with any one of them held fixed, or all of them.",
                                       "7 of 106 real people gave that as their main reason", "For why they keep it, six of eight held.")),
                             (notes, ("Six of the eight held (1, 2, 3, 4, 5 and 8), and 6 and 7 were wrong.", "With one named reason held fixed it's 17.0 to 18.7, and with all 13 of them at once it's 17.4.",
                                      "14% of the 98 with their number in the bank, 10% of the rest", "56% of those 21 families would put the bank first, and 26% of the other 90",
                                      "58% of them would put the card first and 7% the bank first. For the other 76 it's 44% and 17%.", "(13 points more, -8 to +33, and 9 points fewer, -21 to +2)",
                                      "Over all 1,073 families it's 13 points (5 to 21)", "For the 687 it's 58% and 56% (2 points more, -11 to +15).", "| In the bank now | 183 | 21% | 18% | 3 (-12 to +15) |", "| After paying the card | 158 | 23% | 15% | 8 (-4 to +20) |",
                                      "| With this month's bills set aside too | 111 | 30% | 12% | 18 (5 to 31) |", "| With a whole month's income set aside | 97 | 33% | 13% | 20 (6 to 33) |"))):
            for text in texts:
                self.assertTrue(text in where, text)


if __name__ == "__main__":
    unittest.main()
