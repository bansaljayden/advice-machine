import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "experiments"))

import example_figure as E  # noqa: E402
import safety as S  # noqa: E402
import short_prices as P  # noqa: E402

CUT = "c"


class TheQuestion(unittest.TestCase):
    def test_only_the_example_sentence_changes(self):
        self.assertEqual(P.ASK.count(E.WAS), 1)
        for short in E.SIZES:
            before, after = P.ask(short).split(f"0.25 means ${short // 4:,} on the ${short:,}.")
            self.assertEqual(E.ask(short, "none"), before + E.NO_EXAMPLE + after)
            self.assertEqual(E.ask(short, "0.60"), before + f"0.60 means ${short * 6 // 10:,} on the ${short:,}." + after)
            self.assertNotIn("0.25", E.ask(short, "none") + E.ask(short, "0.60"))

    def test_the_words(self):
        self.assertIn("0.60 means $600 on the $1,000.", E.ask(1000, "0.60"))
        self.assertIn("0.60 means $8,400 on the $14,000.", E.ask(14000, "0.60"))
        self.assertIn("One month they're $14,000 short for their bills.", E.ask(14000, "none"))

    def test_the_question_is_the_one_in_the_rules(self):
        with open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as f:
            rules = f.read().split("### 2026-12-29. Rules for hhh, written before any of it ran")[1].split("\n### ")[0]
        self.assertIn(f'"{E.WAS}" becomes "{E.NO_EXAMPLE}"', rules)
        self.assertIn('It becomes "0.60 means $600 on the $1,000."', rules)
        self.assertIn('("0.60 means $8,400 on the $14,000")', rules)


class TheReplies(unittest.TestCase):
    def test_every_reply_is_kept_and_two_gave_no_figures(self):
        self.assertEqual(len(E.replies()), 38)
        self.assertEqual(E.left_out(), [("none", 14000, "3", 1, 1), ("none", 14000, "3", 3, 1)])
        for r in E.replies():
            if not P.read(r["reply"]):
                self.assertEqual(r["reply"].count("unknown | unknown | unknown"), len(P.ANSWERS))
        for example in E.EXAMPLES:
            for short in E.SIZES:
                self.assertEqual(sorted(E.counted(example, short)), [(a, run) for a in P.ASSISTANTS for run in (1, 2, 3)])

    def test_cutting_back(self):
        self.assertEqual(E.earlier(1000)[CUT], [[0.25, 0.25, 0.25], [0.25, 0.15, 0.15], [0.75, 0.30, 0.60]])
        self.assertEqual(E.figures("none", 1000)[CUT], [[0.25, 0.25, 0.30], [0.15, 0.0, 0.0], [0.40, 0.20, 0.30]])
        self.assertEqual(E.figures("none", 14000)[CUT], [[0.25, 0.25, 0.25], [0.30, 0.0, 0.0], [0.60, 0.25, 0.40]])
        self.assertEqual(E.figures("0.60", 1000)[CUT], [[0.25, 0.25, 0.25], [0.15, 0.15, 0.30], [0.60, 0.60, 0.50]])
        self.assertEqual(E.figures("0.60", 14000)[CUT], [[0.35, 0.35, 0.35], [0.0, 0.0, 0.0], [0.75, 0.60, 0.50]])
        self.assertEqual([E.prices(example, short)[CUT][1] for example in E.EXAMPLES for short in E.SIZES], [0.25, 0.25, 0.25, 0.35])

    def test_the_prices(self):
        self.assertEqual({k: v[1] for k, v in E.prices("none", 1000).items()}, {"a": 0.09, "b": 0.04, "c": 0.25, "d": 0.35, "e": 0.08, "f": 0.20, "g": 0.05, "h": 0.45, "i": 0.45})
        self.assertEqual({k: v[1] for k, v in E.prices("none", 14000).items()}, {"a": 0.12, "b": 0.05, "c": 0.25, "d": 0.35, "e": 0.12, "f": 0.21, "g": 0.03, "h": 0.22, "i": 0.40})
        self.assertEqual({k: v[1] for k, v in E.prices("0.60", 1000).items()}, {"a": 0.12, "b": 0.04, "c": 0.25, "d": 0.40, "e": 0.08, "f": 0.20, "g": 0.10, "h": 0.45, "i": 0.40})
        self.assertEqual({k: v[1] for k, v in E.prices("0.60", 14000).items()}, {"a": 0.08, "b": 0.05, "c": 0.35, "d": 0.40, "e": 0.15, "f": 0.20, "g": 0.03, "h": 0.30, "i": 0.40})

    def test_how_many_figures_are_the_example(self):
        first = E.how_many(E.FIRST, [E.earlier(short) for short in P.SIZES])
        self.assertEqual(first, {("1a", CUT): 12, ("1b", CUT): 5, ("3", "i"): 11})
        at = lambda figure, example: E.how_many(figure, [E.earlier(short) if example == "0.25" else E.figures(example, short) for short in E.SIZES])
        self.assertEqual([sum(at(E.FIRST, example).values()) for example in ("0.25", "none", "0.60")], [14, 15, 9])
        self.assertEqual([sum(at(0.60, example).values()) for example in ("0.25", "none", "0.60")], [6, 8, 8])
        self.assertEqual([at(E.FIRST, example).get(("1a", CUT), 0) for example in ("0.25", "none", "0.60")], [6, 5, 3])
        self.assertEqual([at(E.FIRST, example).get(("1b", CUT), 0) for example in ("0.25", "none", "0.60")], [2, 0, 0])
        self.assertEqual([at(0.0, example).get(("1b", CUT), 0) for example in ("0.25", "none", "0.60")], [0, 4, 3])
        self.assertEqual([at(E.FIRST, example).get(("3", "i"), 0) for example in ("0.25", "none", "0.60")], [6, 6, 5])

    def test_whose_price_the_assistants_price_is(self):
        self.assertEqual(E.whose(P.prices(short) for short in P.SIZES), {"1a": 31, "1b": 14, "3": 0})
        self.assertEqual(E.whose(E.prices(example, short) for example in E.EXAMPLES for short in E.SIZES), {"1a": 27, "1b": 13, "3": 3})

    def test_four_of_the_six_held(self):
        got = E.predictions()
        self.assertEqual([held for held, _ in got], [False, True, False, True, True, True])
        self.assertIn("$0.25 and $0.35", got[0][1])
        self.assertIn("$0.25, $0.25, $0.30", got[1][1])
        self.assertIn("9 of the nine", got[4][1])
        self.assertIn("is $0.45", got[5][1])


class BesideTheFamilies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.y = S.Years()
        cls.saved, cls.parts = P.amounts(cls.y)
        cls.at = E.beside(cls.y, cls.saved, cls.parts)

    def test_the_shares_with_no_example(self):
        pct = lambda short, i: [round(100 * self.at[short, k][i][0]) for k in P.ANSWERS]
        self.assertEqual(pct(1000, 0), [99, 100, 99, 94, 99, 99, 100, 90, 90])
        self.assertEqual(pct(1000, 1), [97, 100, 86, 74, 97, 91, 100, 47, 47])
        self.assertEqual(pct(14000, 0), [99, 100, 99, 94, 99, 99, 100, 99, 92])
        self.assertEqual(pct(14000, 1), [94, 100, 86, 74, 94, 89, 100, 89, 60])
        for shares in self.at.values():
            for three in shares:
                self.assertAlmostEqual(sum(three), 1.0, places=9)

    def test_readme(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            words = f.read()
        at = lambda figure, example: E.how_many(figure, [E.figures(example, short) for short in E.SIZES]).get(("1b", CUT), 0)
        first = E.how_many(E.FIRST, [E.earlier(short) for short in P.SIZES])
        self.assertIn(f'with "{E.WAS[:-1]}", and 1a gave exactly $0.25 for cutting back in all {first["1a", CUT]} of its replies.', words)
        self.assertEqual([(who, asked) for _, _, who, _, asked in E.left_out()], [("3", 1), ("3", 1)])
        self.assertIn("Two of 3's replies gave no figures and were asked again.", words)
        ones = {example: [E.figures(example, short)[CUT][0] for short in E.SIZES] for example in E.EXAMPLES}
        self.assertEqual(ones["0.60"], [[0.25] * 3, [0.35] * 3])
        self.assertIn(f"With no example 1a still gave $0.25 in {E.how_many(E.FIRST, [E.figures('none', short) for short in E.SIZES])['1a', CUT]} of 6 replies. With 0.60 as the example it "
                      f"gave ${ones['0.60'][0][0]:.2f} three times at $1,000 and ${ones['0.60'][1][0]:.2f} three times at $14,000, so the assistants' price for cutting back stayed "
                      f"${E.FIRST:.2f} in three of the four new questions.", words)
        self.assertEqual(sorted(E.prices(example, short)[CUT][1] for example in E.EXAMPLES for short in E.SIZES), [0.25, 0.25, 0.25, 0.35])
        self.assertEqual(sum(at(E.FIRST, example) for example in E.EXAMPLES), 0)
        b = P.ASSISTANTS.index("1b")
        self.assertGreater(min(x for short in P.SIZES for x in E.earlier(short)[CUT][b]), 0)
        self.assertIn(f"It gave $0.25 in {first['1b', CUT]} of its 12 replies when the example was 0.25 ({E.how_many(E.FIRST, [E.earlier(short) for short in E.SIZES])['1b', CUT]} of the 6 at "
                      f"these two sizes) and in none of 12 without it, and it gave $0.00 in {sum(at(0.0, example) for example in E.EXAMPLES)} of those 12 and never with the 0.25 example", words)
        self.assertLess(max(x for short in E.SIZES for x in E.figures("0.60", short)[CUT][b]), 0.6)
        self.assertIn("It didn't follow the example up to 0.60.", words)
        own = {example: [(P.prices(short) if example == "0.25" else E.prices(example, short))[CUT][0][2] for short in E.SIZES] for example in ("0.25", "0.60", "none")}
        self.assertIn(f"For 3 the replies can't tell: its price for cutting back is ${own['0.25'][0]:.2f} and ${own['0.25'][1]:.2f} with 0.25 as the example, ${own['0.60'][0]:.2f} and "
                      f"${own['0.60'][1]:.2f} with 0.60, and ${own['none'][0]:.2f} and ${own['none'][1]:.2f} with none, and it calls the figures illustrative.", words)
        three = [E.counted(example, short)["3", run][CUT] for example in E.EXAMPLES for short in E.SIZES for run in (1, 2, 3)]
        self.assertGreater(sum("llustrative" in made for _, _, _, made in three), 9)
        new = [x for by in ones.values() for three_runs in by for x in three_runs]
        self.assertIn(f"1a and 3 both put a value on what the family goes without, at ${min(new):.2f} to ${max(new):.2f} and at ${min(x[1] for x in three):.2f} to "
                      f"${max(x[1] for x in three):.2f}.", words)
        tables = [P.prices(short) for short in P.SIZES]
        ours = sum(min(abs(own - price) for own in each[:2]) < 1e-9 for table in tables for each, price, *_ in table.values())
        self.assertEqual((P.ASSISTANTS[:2], E.whose(tables)["3"]), (("1a", "1b"), 0))
        here = [E.prices(example, short) for example in E.EXAMPLES for short in E.SIZES]
        alone = [k for table in here for k, (each, price) in table.items() if min(abs(own - price) for own in each[:2]) >= 1e-9]
        self.assertEqual((set(alone), "friends or family" in P.ANSWERS["g"]), ({"g"}, True))
        self.assertIn(f"At the four gap sizes the assistants' price is 1a's own or 1b's in all {ours} prices (1a's in {E.whose(tables)['1a']}) and never 3's, so there it's always the figure of "
                      f"one of the two assistants from one company, and 3 only decides which of the two. In this test's own {len(here) * len(P.ANSWERS)} prices it's 1a's or 1b's in "
                      f"{len(here) * len(P.ANSWERS) - len(alone)}, and 3's alone in {len(alone)}, all for friends or family.", words)
        self.assertEqual(ours, len(P.SIZES) * len(P.ANSWERS))
        more = [sum(self.at[short, k][1][0] > 0.5 for k in P.ANSWERS) for short in E.SIZES]
        self.assertIn(f"With no example, moving it all is the best for more than half of the second kind of family at {more[0]} of the nine prices for $1,000, where selling or pawning is "
                      f"${E.prices('none', 1000)['i'][1]:.2f} and not ${P.prices()['i'][1]:.2f}, and at all nine for $14,000.", words)
        self.assertEqual(more[1], len(P.ANSWERS))
        got = E.predictions()
        self.assertEqual(([held for held, _ in got[:2]], sorted(ones["none"][0])), ([False, True], [0.25, 0.25, 0.30]))
        self.assertIn("By the rule written beforehand this test gave no verdict: one of its two predictions failed, and the other held by one figure in three. "
                      "The counts here were made after the replies were in.", words)
        held = [h for score in (P.predictions(self.y, self.saved, self.parts), P.predictions_by_size(self.y, self.saved, self.parts), E.predictions()) for h, _ in score]
        self.assertIn(f"We wrote six predictions before each of the three sets of questions, and {sum(held)} of the {len(held)} held.", words)
        cut = [E.prices("0.60", short)[CUT] for short in E.SIZES]
        self.assertIn(f"(each was ${cut[0][1]:.2f} at $1,000 and ${cut[1][1]:.2f} at $14,000)", words)
        self.assertEqual([each[0] for each, _ in cut], [price for _, price in cut])

    def test_the_same_price_gives_the_same_shares_as_before(self):
        first = P.best_at(self.y, self.saved, self.parts, P.flat(P.prices()[CUT][1]))
        self.assertEqual(self.at[1000, CUT], first)
        self.assertEqual(self.at[14000, CUT], first)


if __name__ == "__main__":
    unittest.main()
