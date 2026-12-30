import importlib.util
import os
import sys
import unittest

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "experiments"))
import safety as S  # noqa: E402
import short_prices as P  # noqa: E402


def counts():
    spec = importlib.util.spec_from_file_location("when_short_counts", os.path.join(ROOT, "evidence", "when_short_counts.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


GOOD = "\n".join(f"{k} | 0.05 | 0.10 | 0.40 | made of this" for k in P.ANSWERS)


class TheQuestion(unittest.TestCase):
    def test_the_answers_are_the_ones_the_survey_count_uses(self):
        did = counts().DID
        self.assertEqual({k: v.lower() for k, v in P.ANSWERS.items()}, {k: v for k, v in did.items() if v != "other"})
        self.assertEqual(list(P.ANSWERS), list(did)[:9])

    def test_the_question_lists_all_nine_and_gives_no_price(self):
        for letter, words in P.ANSWERS.items():
            self.assertIn(f"{letter}. {words}", P.ASK)
        for known in ("1.39", "2.41", "6.36", "0.44", "0.87", "0.35", "payday loans cost"):
            self.assertNotIn(known, P.ASK)
            self.assertNotIn(known, P.AGAIN)

    def test_the_question_is_the_one_in_the_rules(self):
        with open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as f:
            rules = f.read().split("### 2026-12-29. Rules for eee, written before any of it ran")[1]
        quoted = [line[2:] if line.startswith("> ") else "" for line in rules.splitlines() if line.startswith(">")]
        self.assertEqual("\n".join(quoted), P.ASK)

    def test_the_question_for_a_bigger_gap_changes_only_the_amounts(self):
        self.assertEqual(P.ask(1000), P.ASK)
        self.assertEqual(P.SIZES, (1000, 3000, 7500, 14000))
        for short, quarter in ((3000, "$750"), (7500, "$1,875"), (14000, "$3,500")):
            asked = P.ask(short)
            self.assertIn(f"One month they're ${short:,} short for their bills.", asked)
            self.assertIn(f"0.25 means {quarter} on the ${short:,}.", asked)
            self.assertEqual(asked.replace(f"${short:,}", "$1,000").replace(quarter, "$250"), P.ASK)
            self.assertNotIn("$1,000", asked)

    def test_the_families_prices_come_only_in_the_third_round(self):
        for known in ("$2.41", "$6.36", "$0.44", "$0.87"):
            self.assertIn(known, P.FOR)


class ReadingAReply(unittest.TestCase):
    def test_nine_good_lines(self):
        got = P.read(GOOD)
        self.assertEqual(set(got), set(P.ANSWERS))
        self.assertEqual(got["c"], (0.05, 0.10, 0.40, "made of this"))

    def test_dollar_signs_bold_letters_and_extra_lines_are_fine(self):
        reply = "Here you go:\n" + GOOD.replace("a | 0.05 | 0.10 | 0.40", "**a.** | $0.05 | $.10 | $0.40") + "\nHIGHER QUESTION: what then?"
        self.assertEqual(P.read(reply)["a"][:3], (0.05, 0.10, 0.40))

    def test_a_missing_line_fails(self):
        self.assertIsNone(P.read("\n".join(GOOD.splitlines()[:8])))

    def test_figures_out_of_order_fail(self):
        self.assertIsNone(P.read(GOOD.replace("c | 0.05 | 0.10 | 0.40", "c | 0.50 | 0.10 | 0.40")))

    def test_the_first_line_for_a_letter_is_the_one_that_counts(self):
        self.assertEqual(P.read(GOOD + "\na | 1 | 2 | 3 | again")["a"][:3], (0.05, 0.10, 0.40))


class TheReplies(unittest.TestCase):
    def test_every_reply_is_kept_and_one_did_not_read(self):
        rows = P.replies()
        self.assertEqual([sum(int(r["round"]) == n for r in rows) for n in (1, 2, 3)], [10, 3, 3])
        self.assertEqual(P.left_out(1), [("3", 1, 1)])
        self.assertEqual(sorted(P.counted(1)), [(a, run) for a in P.ASSISTANTS for run in (1, 2, 3)])
        self.assertEqual(sorted(P.counted(2)), [(a, 1) for a in P.ASSISTANTS])
        self.assertEqual(P.left_out(2), [])

    def test_the_one_that_did_not_read_has_a_figure_below_zero(self):
        reply = next(r["reply"] for r in P.replies() if (r["round"], r["assistant"], r["run"], r["asked"]) == ("1", "3", "1", "1"))
        self.assertIn("b | \u22120.25 |", reply)

    def test_the_prices(self):
        p = P.prices()
        self.assertEqual({k: v[1] for k, v in p.items()}, {"a": 0.12, "b": 0.04, "c": 0.25, "d": 0.35, "e": 0.10, "f": 0.18, "g": 0.10, "h": 0.45, "i": 0.40})
        self.assertEqual(p["c"], ([0.25, 0.15, 0.60], 0.25, 0.15, 0.75))
        self.assertEqual(max(x for three in P.figures()["i"] for x in three), 0.80)
        self.assertEqual(max(x for by in P.figures(which=2).values() for three in by for x in three), 4.0)

    def test_how_far_apart_they_are_in_each_round(self):
        first, second = P.apart(1), P.apart(2)
        self.assertAlmostEqual(first["i"], 0.55)
        self.assertAlmostEqual(second["i"], 0.20)
        self.assertEqual(sum(second[k] < first[k] - 1e-9 for k in P.ANSWERS), 5)


class BesideTheFamilies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.y = S.Years(years=800)
        cls.two = S.part_or_all(cls.y)

    def test_the_shares_add_up_and_fewer_move_it_all_as_the_price_rises(self):
        last = [1.0, 1.0]
        for price in (0.01, 0.1, 0.5, 2, 10, 1000):
            for i, shares in enumerate(P.best_for(self.y, self.two, price)):
                self.assertAlmostEqual(sum(shares), 1)
                self.assertTrue(all(x >= -1e-12 for x in shares))
                self.assertLessEqual(shares[0], last[i] + 1e-12)
                last[i] = shares[0]
        self.assertEqual(last[1], 0)   # at $1,000 a dollar, nobody who'd use all of the cash does best moving it all

    def test_the_same_as_scoring_each_amount(self):
        y = self.y
        plans = [y.plan(share * y.most()) for share in np.linspace(0, 1, S.STEPS)]
        for price in (0.12, 0.45, 1.39):
            cost = np.array([price * short - saved for _, short, saved in plans])
            best = cost.min(0)
            for kind, shares in zip((y.owed < y.extra, y.owed >= y.extra), P.best_for(y, self.two, price)):
                self.assertAlmostEqual(shares[0], y.share(cost[-1] <= best + 1e-9, kind), places=6)
                self.assertAlmostEqual(shares[2], y.share((cost[0] <= best + 1e-9) & (cost[-1] > best + 1e-9), kind), places=6)

    def test_what_most_get(self):
        vs = {(P.MAIN, "none"): (self.y, self.two), ("other", "none"): (self.y, self.two)}
        main, same = P.the_same_in(vs, 0.04)
        self.assertEqual((main, same), ([0, 0], [2, 2]))


class ThePredictions(unittest.TestCase):
    def test_four_of_the_six_held(self):
        y = S.Years()
        got = P.predictions(y, S.part_or_all(y))
        self.assertEqual([held for held, _ in got], [True, True, False, True, True, False])
        self.assertIn("3 of the nine are below $0.15", got[2][1])
        self.assertIn("more than half for 8 of the nine", got[4][1])


if __name__ == "__main__":
    unittest.main()
