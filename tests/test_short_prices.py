import importlib.util
import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "experiments"))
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


if __name__ == "__main__":
    unittest.main()
