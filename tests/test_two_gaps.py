import contextlib
import csv
import io
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "experiments"))

import example_figure as E  # noqa: E402
import short_prices as P  # noqa: E402
import two_gaps as T  # noqa: E402


class TheQuestions(unittest.TestCase):
    def test_the_two_sentences_come_from_the_earlier_questions(self):
        self.assertIn(T.COUNT, P.ASK)
        self.assertEqual(P.ANSWERS[T.CUT], "Cut back on other expenses")
        for question in ("1000", "14000", "both"):
            self.assertIn(E.NO_EXAMPLE + " " + T.COUNT, T.ask(question))
            self.assertNotIn("means $", T.ask(question))

    def test_the_words(self):
        self.assertTrue(T.ask("1000").startswith("A family owes on a credit card. One month they're $1,000 short for their bills, and they cut back on other expenses to deal with it. What does that cost"))
        self.assertEqual(T.ask("14000"), T.ask("1000").replace("$1,000", "$14,000"))
        self.assertIn("One month they're short for their bills", T.ask("both"))
        self.assertIn("One month they're short for their bills", T.ask("words"))
        self.assertTrue(T.ask("1000").endswith("Reply with one line and nothing else, in this form:\n" + T.FORM))
        self.assertTrue(T.ask("both").endswith(T.TWICE + "\n\nReply with two lines and nothing else, in this form:\ndollars short | " + T.FORM))
        self.assertNotIn("|", T.ask("words"))
        self.assertIn("HIGHER, LOWER or SAME\n", T.ask("words"))

    def test_the_questions_are_the_ones_in_the_rules(self):
        with open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as f:
            rules = f.read().split("### 2026-12-29. Rules for jjj, written before any of it ran")[1].split("\n### ")[0]
        self.assertIn('"' + T.ask("1000").split(" " + E.NO_EXAMPLE)[0] + '"', rules)
        self.assertIn('"' + T.TWICE + '"', rules)
        asked = "Is that figure for each dollar higher when the family is $14,000 short than when it's $1,000 short, lower, or the same?"
        self.assertIn('"' + asked + '"', rules)
        self.assertIn(asked, T.ask("words"))


class EveryWord(unittest.TestCase):
    def test_every_character_of_the_four_questions(self):
        import hashlib
        want = {"1000": "c3b23e8fa4582c9598c905dee7775aace18e002d2914a9e6f75e34567fccdd4a",
                "14000": "d94c93463769760544037cbecda06691ab7386d775bf019459e4d46ddcf05832",
                "both": "083df9ac11c0e13beb04d5b1fa83ef12a01a998555bc94b7fb3337a56f39b5a0",
                "words": "af9c5d98768356aa0471f73990f6b9d677988e6f26e204dd45d5c9a8e02b0505"}
        self.assertEqual({q: hashlib.sha256(T.ask(q).encode("utf-8")).hexdigest() for q in T.QUESTIONS}, want)

    def test_two_more_lines_that_dont_count(self):
        self.assertIsNone(T.read("1000", "0.1 | 0.6 | 0.5 | typical above high"))
        self.assertIsNone(T.read("1000", "20% | 35% | 60% | percents"))


class ReadingAReply(unittest.TestCase):
    def test_one_gap(self):
        self.assertEqual(T.read("1000", "0.05 | 0.20 | 0.50 | what they go without"), {1000: (0.05, 0.2, 0.5, "what they go without")})
        self.assertEqual(T.read("1000", "Here it is:\n\n$1,000 | 0.00 | 0.00 | 0.10 | nothing is paid"), {1000: (0.0, 0.0, 0.1, "nothing is paid")})
        self.assertEqual(T.read("14000", "14000 | .3 | .6 | 1.2 | more"), {14000: (0.3, 0.6, 1.2, "more")})

    def test_what_doesnt_count_for_one_gap(self):
        for reply in ("0.5 | 0.2 | 0.1 | out of order", "unknown | unknown | unknown | it depends", "about a quarter", ""):
            self.assertIsNone(T.read("1000", reply))
        self.assertIsNone(T.read("14000", "1000 | .3 | .6 | 1.2 | the other gap"))

    def test_both_gaps(self):
        want = {1000: (0.05, 0.2, 0.5, "a"), 14000: (0.2, 0.6, 1.5, "b")}
        self.assertEqual(T.read("both", "1000 | 0.05 | 0.20 | 0.50 | a\n14000 | 0.20 | 0.60 | 1.50 | b"), want)
        self.assertEqual(T.read("both", "$1,000 short | 0.05 | 0.20 | 0.50 | a\n$14,000 short | 0.20 | 0.60 | 1.50 | b"), want)
        self.assertEqual(T.read("both", "14000 | .2 | .6 | 1.5 | b\n1000 | .05 | .2 | .5 | a\n1000 | .1 | .3 | .6 | again"), want)

    def test_what_doesnt_count_for_both_gaps(self):
        for reply in ("1000 | 0.05 | 0.20 | 0.50 | only one", "0.05 | 0.20 | 0.50 | a\n0.20 | 0.60 | 1.50 | no gap named",
                      "1000 | 0.05 | 0.20 | 0.50 | a\n14000 | 0.90 | 0.60 | 1.50 | out of order"):
            self.assertIsNone(T.read("both", reply))

    def test_in_words(self):
        self.assertEqual(T.read("words", "HIGHER\nWHY: the easy cuts run out\nASK: What would you cut first?"), ("HIGHER", "What would you cut first?"))
        self.assertEqual(T.read("words", "**Higher.**\nWHY: x\n**ASK:** What goes?"), ("HIGHER", "What goes?"))
        self.assertEqual(T.read("words", "SAME\nWHY: not HIGHER, the fees grow with the bill"), ("SAME", ""))

    def test_what_doesnt_count_in_words(self):
        for reply in ("HIGHER, LOWER or SAME", "It depends on the family.\nHIGHER", ""):
            self.assertIsNone(T.read("words", reply))


class WithoutAPrice(unittest.TestCase):
    """Made-up replies. The last assistant has none that counts to the question with both gaps."""

    def replies(self, last):
        both = "1000 | 0.1 | 0.2 | 0.3 | a\n14000 | 0.1 | 0.6 | 0.9 | b"
        rows = []
        for a, (one, big) in zip(P.ASSISTANTS, ((0.2, 0.25), (0.3, 0.3), (0.4, 0.5))):
            for run in "123":
                rows += [("1000", a, run, f"0.1 | {one} | 0.9 | a"), ("14000", a, run, f"0.1 | {big} | 0.9 | b"), ("words", a, run, "HIGHER\nWHY: x\nASK: y?"),
                         ("both", a, run, last if a == P.ASSISTANTS[-1] else both)]
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = os.path.join(folder.name, "made_up.csv")
        with open(path, "w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([("question", "assistant", "run", "asked", "reply")] + [(q, a, run, 1, reply) for q, a, run, reply in rows])
        for what, new in ((T, {"REPLIES": path}), (P, {"best_at": lambda *_: ((0.9, 0.1, 0.0), (0.8, 0.1, 0.1)), "amounts": lambda y: (None, None)}), (T.S, {"Years": lambda: None})):
            patch = mock.patch.multiple(what, **new)
            patch.start()
            self.addCleanup(patch.stop)

    def test_no_price_and_no_verdict(self):
        self.replies("unknown | unknown | unknown | it depends")
        self.assertEqual(T.prices(True), {1000: ([0.2, 0.2, None], None), 14000: ([0.6, 0.6, None], None)})
        self.assertEqual(T.prices(False), {1000: ([0.2, 0.3, 0.4], 0.3), 14000: ([0.25, 0.3, 0.5], 0.3)})
        self.assertEqual([held for held, _ in T.predictions(None, None, None)], [True, True, None, False, True, None])
        self.assertEqual([who for who, *_ in T.beside(None, None, None, True)], list(P.ASSISTANTS[:2]))

    def test_what_it_prints(self):
        self.replies("unknown | unknown | unknown | it depends")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            T.main()
        self.assertIn("  $1,000: $0.20, $0.20, $0.20 | $0.20, $0.20, $0.20 | none ; $0.20, $0.20, none ; none\n", out.getvalue())
        self.assertEqual(out.getvalue().count("no verdict: an assistant has no reply that counts"), 2)

    def test_with_every_price_there_every_prediction_gets_a_verdict(self):
        self.replies("1000 | 0.1 | 0.2 | 0.3 | a\n14000 | 0.1 | 0.6 | 0.9 | b")
        self.assertEqual([held for held, _ in T.predictions(None, None, None)], [True] * 6)
        self.assertEqual([who for who, *_ in T.beside(None, None, None, True)], ["the assistants", *P.ASSISTANTS])


class TheLine(unittest.TestCase):
    def test_a_straight_line_between_the_smallest_gap_and_the_largest(self):
        self.assertEqual(T.SIZES, (P.SIZES[0], P.SIZES[-1]))
        self.assertEqual(T.line(0.25, 0.25), P.flat(0.25))
        for a, b in zip(T.line(0.25, 0.75), P.rising(0.25, 3)):
            self.assertAlmostEqual(a, b)
        got = T.line(0.0, 0.26)
        self.assertEqual((got[0], got[-1]), (0.0, 0.26))
        self.assertAlmostEqual(got[1], 0.26 * 2000 / 13000)


if __name__ == "__main__":
    unittest.main()
