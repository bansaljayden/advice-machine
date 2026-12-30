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


class TheReplies(unittest.TestCase):
    """evidence/ai_prices_two_gaps.csv, and how its notes were sorted by hand."""

    def test_who_counts(self):
        self.assertEqual([sum(r["assistant"] == a for r in T.replies()) for a in P.ASSISTANTS], [12, 12, 21])
        self.assertEqual(({who for _, who, _, _ in T.left_out()}, len(T.left_out())), ({"3"}, 17))
        self.assertEqual({q: sorted(run for a, run in T.counted(q) if a == "3") for q in T.QUESTIONS}, {"1000": [2], "14000": [3], "both": [], "words": [1, 3]})

    def test_the_prices(self):
        self.assertEqual(T.figures(False, 1000), [[0.25, 0.25, 0.25], [0.5, 0.25, 0.05], [1.0]])
        self.assertEqual(T.figures(False, 14000), [[0.35, 0.35, 0.4], [0.15, 0.15, 0.15], [1.0]])
        self.assertEqual(T.figures(True, 1000), [[0.2, 0.2, 0.15], [1.0, 1.15, 1.1], []])
        self.assertEqual(T.figures(True, 14000), [[0.9, 0.65, 0.6], [1.5, 1.6, 1.6], []])
        self.assertEqual(T.prices(False), {1000: ([0.25, 0.25, 1.0], 0.25), 14000: ([0.35, 0.15, 1.0], 0.35)})
        self.assertEqual(T.prices(True), {1000: ([0.2, 1.1, None], None), 14000: ([0.65, 1.6, None], None)})
        self.assertEqual((T.rose(), T.said()[0]), ((6, 0, 0), {"HIGHER": 8, "LOWER": 0, "SAME": 0}))

    def test_every_note_has_one_letter(self):
        for (question, gap), letters in T.NOTES.items():
            got = T.counted(question)
            for a, runs in zip(P.ASSISTANTS, letters):
                self.assertEqual([letter != "-" for letter in runs], [(a, run) in got for run in (1, 2, 3)])
                for run, letter in enumerate(runs, 1):
                    if letter == "T":
                        self.assertRegex(got[a, run][gap][3], r"(beyond|above) (the )?(dollars|money) saved")
                    elif letter != "-":
                        self.assertNotIn("saved", got[a, run][gap][3])
        count = {a: tuple(sum(letters[i].count(x) for letters in T.NOTES.values()) for x in "TGN") for i, a in enumerate(P.ASSISTANTS)}
        self.assertEqual(count, {"1a": (9, 0, 3), "1b": (1, 11, 0), "3": (0, 2, 0)})

    def test_the_figures_with_the_dollar_in_them(self):
        for question, gap in T.NOTES:
            for a, (figures, _, _) in T.by_note(question, gap).items():
                for x, _ in figures:
                    self.assertEqual(x >= 1, (question, gap, a) in T.WITH_THE_DOLLAR)

    def test_the_prices_by_note(self):
        got = {(question, gap, a): (kept, above and round(above, 2)) for question, gap in T.NOTES for a, (_, kept, above) in T.by_note(question, gap).items()}
        self.assertEqual([got[question, gap, "1a"] for question, gap in T.NOTES], [(0.25, 0.25), (0.35, 0.35), (0.2, 0.2), (0.65, 0.65)])
        self.assertEqual([got[question, gap, "1b"] for question, gap in T.NOTES], [(0.25, 0.25), (None, 0.15), (None, 0.1), (None, 0.6)])
        self.assertEqual([got[question, gap, "3"] for question, gap in T.NOTES], [(None, 0), (None, 0), (None, None), (None, None)])

    def test_what_each_would_ask(self):
        got = T.would_ask()
        self.assertEqual([sum(kind == k for _, kind in got.values()) for k in T.KINDS], [2, 6, 0])
        for (a, _), (asks, kind) in got.items():
            self.assertEqual("cut" in asks, kind == T.KINDS[1])
            self.assertEqual("dollar" in asks and "worth to you" in asks or "dollar value" in asks, kind == T.KINDS[0])


class BesideTheFamilies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.y = T.S.Years()
        cls.saved, cls.parts = P.amounts(cls.y)

    def test_three_of_the_six_held_and_two_get_no_verdict(self):
        self.assertEqual([held for held, _ in T.predictions(self.y, self.saved, self.parts)], [True, True, None, False, True, None])

    def test_readme(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            words = f.read()
        one, two, above = T.prices(False), T.prices(True), [T.by_note("both", gap)["1b"][2] for gap in T.SIZES]
        self.assertEqual({a: words_said for a, words_said in T.said()[1].items()}, {"1a": ["HIGHER"] * 3, "1b": ["HIGHER"] * 3, "3": ["HIGHER"] * 2})
        in_words = [(r["run"], r["asked"], r["reply"].splitlines()[0], " if " in r["reply"].lower().replace("\n", " ")) for r in T.replies() if (r["question"], r["assistant"]) == ("words", "3")]
        self.assertEqual(in_words, [("1", "1", "CANNOT DETERMINE", True), ("1", "2", "HIGHER", True), ("2", "1", "CANNOT DETERMINE", True), ("2", "2", "HIGHER, LOWER or SAME", False), ("3", "1", "HIGHER", True)])
        self.assertIn("In words, all 6 of 1a's and 1b's replies say a bigger gap costs more for each dollar. 3 says so twice, with an \"if\" both times and once only on a second try, and once that it can't tell. "
                      "Asked about one gap at a time, the assistants' price is "
                      f"${one[1000][1]:.2f} for $1,000 and ${one[14000][1]:.2f} for $14,000. With both in one question 1a's goes from ${two[1000][0][0]:.2f} to ${two[14000][0][0]:.2f} and 1b's from "
                      f"${two[1000][0][1]:.2f} to ${two[14000][0][1]:.2f}.", words)
        self.assertEqual(len(T.counted("words")), T.said()[0]["HIGHER"])
        self.assertIn(f"Without that dollar it's ${above[0]:.2f} and ${above[1]:.2f}, close to 1a's.", words)
        self.assertIn("$1 of forgone spending, plus $0.10 hardship", T.counted("both")["1b", 3][1000][3])
        self.assertEqual(sum(a == "3" for q in ("1000", "14000", "both") for a, _ in T.counted(q)), 2)
        self.assertIn("nine times, with a second try when the first couldn't be read, it gave one twice.", words)
        best = lambda first, last: [round(100 * kind[0]) for kind in P.best_at(self.y, self.saved, self.parts, T.line(first, last))]
        a, b = best(two[1000][0][0], two[14000][0][0]), best(*above)
        self.assertIn(f"(${two[1000][0][0]:.2f} to ${two[14000][0][0]:.2f}), moving it all is the best for {a[1]}% of the second kind and {a[0]}% of the first. At 1b's, without the dollar itself "
                      f"(${above[0]:.2f} to ${above[1]:.2f}), it's {b[1]}% and {b[0]}%.", words)
        scores = P.predictions(self.y, self.saved, self.parts), P.predictions_by_size(self.y, self.saved, self.parts), E.predictions(), T.predictions(self.y, self.saved, self.parts)
        held = [h for score in scores for h, _ in score]
        self.assertEqual((len(held), held.count(None)), (24, 2))
        self.assertIn(f"We wrote six predictions before each of the four sets of questions. {held.count(True)} of the {len(held)} held, and two got no verdict", words)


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
