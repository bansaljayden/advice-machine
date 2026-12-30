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


if __name__ == "__main__":
    unittest.main()
