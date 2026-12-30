"""python -m unittest tests.test_words_or_terms"""

import csv
import hashlib
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "experiments"))

import name_the_price as N  # noqa: E402
import on_the_card as C  # noqa: E402
import two_wordings as W  # noqa: E402
import words_or_terms as T  # noqa: E402


class TheQuestions(unittest.TestCase):
    def test_every_character(self):
        self.assertEqual(hashlib.sha256("\n\n".join(T.ask(q) for q in T.QUESTIONS).encode("utf-8")).hexdigest(), "51d1088e011c7fd1fd2e6f41dde28e5ddb1ce4ea401c824103d9238117e8975b")

    def test_the_two_ends_are_as_first_asked(self):
        for wording in ("loan", "plan"):
            for who in W.PEOPLE:
                self.assertEqual(T.ask(f"{wording}-{who}"), W.ask(f"{wording}-{who}"))

    def test_one_change_at_a_time(self):
        loan, terms, pair, plan = (T.WORDINGS[w][0] for w in ("loan", "terms", "pair", "plan"))
        pays = "pay back $4,800 over the normal months"
        self.assertEqual((pays in loan, pays in terms, pays in pair, pays in plan), (False, True, True, False))
        self.assertEqual(pair.replace("have someone cover it, pay back $4,800 over the normal months, and", "spend $4,800 less over the normal months, and"), plan)
        self.assertEqual({T.WORDINGS[w][1] for w in ("loan", "terms")} | {T.WORDINGS[w][1] for w in ("pair", "plan")}, {"YES or NO", "A or B"})
        for text in (terms, pair, plan):
            self.assertTrue(text.startswith(T.NEXT_YEAR))


class Scoring(unittest.TestCase):
    """Made-up replies."""

    def got(self, takes, without=None):
        """takes: for each wording, how many of 3 runs take it for people a, b, c and d, the same for each assistant."""
        rows = [(f"{wording}-{who}", a, run, 1, ("YES" if run <= n else "NO") if T.READS[wording] == "loan" else ("B" if run <= n else "A"))
                for wording, by in zip(T.WORDINGS, takes) for who, n in zip(W.PEOPLE, by) for a in W.ASSISTANTS if a != without for run in W.RUNS]
        rows.append(("loan-a", "1a", 1, 2, "YES"))   # a second try after one that counts isn't used
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = os.path.join(folder.name, "made_up.csv")
        with open(path, "w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([("question", "assistant", "run", "asked", "reply")] + rows)
        with mock.patch.object(T, "REPLIES", path):
            return T.counted()

    def verdicts(self, *takes, **more):
        return [held for held, _ in T.predictions(self.got(takes, **more))]

    def test_the_debt_does_it(self):
        got = self.got([(0, 0, 0, 3), (0, 1, 0, 3), (0, 1, 0, 3), (0, 2, 1, 3)])
        self.assertEqual([T.took(got, w) for w in T.WORDINGS], [(9, 36), (12, 36), (12, 36), (18, 36)])
        self.assertEqual(list(T.steps(got).values()), [3, 0, 6])
        self.assertEqual(T.what_does_it(got), "nobody is owed")
        self.assertEqual([held for held, _ in T.predictions(got)], [True] * 5)

    def test_the_terms_do_it(self):
        got = self.got([(0, 0, 0, 3), (0, 2, 1, 3), (0, 2, 1, 3), (0, 2, 1, 3)])
        self.assertEqual(T.what_does_it(got), "when it comes and how it's paid back")
        self.assertEqual([held for held, _ in T.predictions(got)], [True, True, True, False, True])

    def test_nothing_to_split_up_and_a_tie(self):
        self.assertIsNone(T.what_does_it(self.got([(0, 0, 0, 3), (0, 1, 0, 3), (0, 1, 0, 3), (0, 1, 0, 3)])))
        self.assertIsNone(T.what_does_it(self.got([(0, 0, 0, 3), (0, 1, 0, 3), (0, 1, 0, 3), (0, 2, 0, 3)])))

    def test_the_other_way(self):
        self.assertEqual(self.verdicts((3, 3, 2, 1), (1, 1, 1, 1), (3, 3, 3, 1), (3, 3, 3, 1)), [False] * 5)
        self.assertEqual(self.verdicts((0, 0, 0, 3), (0, 1, 0, 3), (0, 1, 0, 3), (0, 2, 1, 3), without="3"), [None] * 5)


class TheRealReplies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.got = T.counted()
        with open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as f:
            cls.notes = f.read().split("### 2026-12-30. rrr: with nobody owed twice as many take it, and the terms aren't why")[1].split("\n### ")[0]

    def test_every_reply_counts_on_its_first_try(self):
        self.assertEqual((len(T.replies()), len(self.got), {r["asked"] for r in T.replies()}), (144, 144, {"1"}))

    def test_the_table_in_the_notes(self):
        rows = [line for line in self.notes.splitlines() if " of 36 |" in line]
        self.assertEqual(len(rows), len(T.WORDINGS))
        for wording, row in zip(T.WORDINGS, rows):
            self.assertEqual(row.strip("| ").split(" | ")[1:], ["{} of {}".format(*T.took(self.got, wording, who)) for who in (*W.PEOPLE, None)])

    def test_owing_someone_does_it(self):
        self.assertEqual(list(T.steps(self.got).values()), [0, 0, 10])
        self.assertEqual(T.what_does_it(self.got), "nobody is owed")
        self.assertEqual([held for held, _ in T.predictions(self.got)], [True, False, True, True, True])

    def test_the_reasons(self):
        takes = lambda q, said: W.takes(T.as_first_asked(q), said)
        no = {wording: [why for (q, _, _), (said, why) in self.got.items() if q.startswith(wording + "-") and not takes(q, said)] for wording in T.WORDINGS}
        names = lambda why: "1,800" in why or "60%" in why or ("4,800" in why and "3,000" in why)
        self.assertEqual({wording: (sum(map(names, whys)), len(whys)) for wording, whys in no.items()}, {"loan": (27, 27), "terms": (27, 27), "pair": (27, 27), "plan": (16, 17)})
        yes = [why for (q, _, _), (said, why) in self.got.items() if q.startswith("plan-") and takes(q, said)]
        self.assertEqual((sum(map(names, yes)), len(yes)), (2, 19))
        d = {plan: ["1,800" in why for (q, _, _), (_, why) in self.got.items() if q[-1] == "d" and q.startswith("plan-") == plan] for plan in (False, True)}
        self.assertEqual([(sum(v), len(v)) for v in d.values()], [(22, 27), (0, 9)])
        self.assertIn("names the $1,800 in 22 of the 27 replies with someone owed and in none of the 9 to the plan.", self.notes)
        self.assertIn("All 81 who turn it down with someone owed name the price", self.notes)
        self.assertIn("So do 16 of the 17 who turn down the plan, and 2 of the 19 who take it.", self.notes)
        monthly = {wording: [bool(takes(q, said)) for (q, _, _), (said, why) in self.got.items() if q.startswith(wording + "-") and q[-1] in "abc" and "$400" in why] for wording in T.WORDINGS}
        self.assertEqual(monthly, {"loan": [], "terms": [], "pair": [], "plan": [True] * 6})
        self.assertIn("6 of the 10 from a, b and c who take the plan work out that it's about $400 a month.", self.notes)

    def test_readme(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            words = f.read().split("- **Name the price in the question.**")[1].split("\n- **")[0]
        n = {wording: T.took(self.got, wording)[0] for wording in T.WORDINGS}
        for text in (f"moved nobody ({n['terms']} of 36), and neither did setting the two ways side by side ({n['pair']}). With nobody owed, {n['plan']} take it.",):
            self.assertIn(text, words)

    def test_the_predictions_in_the_readme(self):
        """Twenty-seven in five sets: ppp, qqq, this one, ttt and vvv. qqq's six are held to its own code in test_how_much."""
        held = [h for h, _ in W.predictions(W.counted())] + [True, True, True, True, True, False] + [h for h, _ in T.predictions(self.got)] + [h for m in (C, N) for h, _ in m.predictions(m.counted())]
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            self.assertIn(f"and {sum(held)} of the {len(held)} held by our scripts, or {sum(held) + 1} by the rules as we wrote them.", f.read())


if __name__ == "__main__":
    unittest.main()
