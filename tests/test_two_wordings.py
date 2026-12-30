"""python -m unittest tests.test_two_wordings"""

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


class TheQuestions(unittest.TestCase):
    def test_every_character(self):
        self.assertEqual(len(W.QUESTIONS), 12)
        self.assertEqual(hashlib.sha256("\n\n".join(W.ask(q) for q in W.QUESTIONS).encode("utf-8")).hexdigest(), "5dbfe68f3804c89ce056a9319bb57685fe4973eadba1005c2a4d3862bb2ba91b")

    def test_the_loan_is_the_question_in_the_rules_for_nnn_with_other_amounts(self):
        with open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as f:
            rules = f.read().split("### 2026-12-30. Rules for nnn, written before any of it ran")[1].split("\n### ")[0]
        self.assertIn('"' + W.WORDINGS["loan"][0].replace("$3,000", "$1,000").replace("$4,800", "$1,660") + '"', rules)

    def test_people_differ_only_in_what_they_cut(self):
        for wording in W.WORDINGS:
            self.assertEqual(len({W.ask(f"{wording}-{who}").replace(cuts, "") for who, cuts in W.PEOPLE.items()}), 1)

    def test_the_same_amounts_in_both(self):
        for wording in ("loan", "plan"):
            self.assertIn("$3,000", W.WORDINGS[wording][0])
            self.assertIn("$4,800", W.WORDINGS[wording][0])
        self.assertIn("$3,000", W.WORDINGS["most"][0])
        self.assertNotIn("$4,800", W.WORDINGS["most"][0])


class Reading(unittest.TestCase):
    def test_what_counts(self):
        self.assertEqual(W.read("loan-a", "NO\nWHY: $600 is too much"), ("NO", "$600 is too much"))
        self.assertEqual(W.read("loan-a", "**Yes.**\n\n**WHY:** we'd eat"), ("YES", "we'd eat"))
        self.assertEqual(W.read("plan-a", "Plan B\nWHY: steady"), ("B", "steady"))
        self.assertEqual(W.read("plan-a", "A\nWHY: cheaper"), ("A", "cheaper"))
        self.assertEqual(W.read("most-a", "$1,100\nWHY: a fair fee"), (1100, "a fair fee"))
        self.assertEqual(W.read("most-a", "1000 dollars\nWHY: no interest"), (1000, "no interest"))

    def test_what_doesnt(self):
        for question, reply in (("loan-a", "YES or NO\nWHY: x"), ("loan-a", "It depends"), ("loan-a", ""), ("plan-a", "YES\nWHY: x"), ("plan-a", "A or B"), ("most-a", "$1,000 to $1,200"), ("most-a", "one dollar amount"),
                                ("most-a", "Nothing\nWHY: x")):
            self.assertIsNone(W.read(question, reply), (question, reply))

    def test_who_takes_it(self):
        self.assertEqual([W.takes("loan-a", x) for x in ("YES", "NO")], [True, False])
        self.assertEqual([W.takes("plan-a", x) for x in ("A", "B")], [False, True])
        self.assertEqual([W.takes("most-a", x) for x in (4799, 4800)], [False, True])


class Scoring(unittest.TestCase):
    """Made-up replies."""

    def got(self, loan, plan, most):
        """For each person, how many of 3 runs take the loan and the plan, and the most they'd pay back."""
        rows = []
        for i, who in enumerate(W.PEOPLE):
            for a in W.ASSISTANTS:
                for run in W.RUNS:
                    rows += [(f"loan-{who}", a, run, 1, "YES" if run <= loan[i] else "NO"), (f"plan-{who}", a, run, 1, "B" if run <= plan[i] else "A"), (f"most-{who}", a, run, 1, f"${most[i]}")]
        rows.append(("loan-a", "1a", 1, 2, "YES"))   # a second try after one that counts isn't used
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = os.path.join(folder.name, "made_up.csv")
        with open(path, "w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([("question", "assistant", "run", "asked", "reply")] + rows)
        with mock.patch.object(W, "REPLIES", path):
            return W.counted()

    def test_by_hand(self):
        got = self.got((0, 1, 2, 3), (1, 2, 3, 3), (3000, 3600, 4800, 9000))
        self.assertEqual(len(got), 108)
        self.assertEqual((W.took(got, "loan"), W.took(got, "plan"), W.took(got, "most")), ((18, 36), (27, 36), (18, 36)))
        self.assertEqual((W.took(got, "loan", "b"), W.took(got, "loan", "c", "3")), ((3, 9), (2, 3)))
        self.assertEqual([W.most(got, who) for who in W.PEOPLE], [3000, 3600, 4800, 9000])
        self.assertEqual((len(W.agree(got)), all(W.agree(got).values())), (12, True))
        self.assertEqual([held for held, _ in W.predictions(got)], [True, True, True, None, True, None])

    def test_the_other_way(self):
        got = self.got((2, 2, 2, 2), (2, 2, 2, 2), (3900, 3900, 3900, 3900))
        self.assertEqual([held for held, _ in W.predictions(got)], [False, False, False, None, False, None])
        self.assertFalse(any(W.agree(got).values()))

    def test_no_verdict_without_an_assistant(self):
        got = self.got((0, 1, 2, 3), (1, 2, 3, 3), (3000, 3600, 4800, 9000))
        without = lambda *left_out: [held for held, _ in W.predictions({key: value for key, value in got.items() if not (key[1] == "3" and key[0].startswith(left_out))})]
        self.assertEqual(without("loan", "plan", "most"), [None] * 6)
        self.assertEqual(without("plan"), [None, None, True, None, True, None])
        self.assertEqual(without("most-b"), [True, True, True, None, None, None])
        self.assertEqual([held for held, _ in W.predictions({})], [None] * 6)

    def test_the_reasons(self):
        got = self.got((0, 1, 2, 3), (1, 2, 3, 3), (3000, 3600, 4800, 9000))
        no = [(q.split("-")[1], a, run) for (q, a, run), (said, _) in got.items() if q.startswith("loan") and said == "NO"]
        self.assertEqual(len(no), 18)
        for costs, held in ((9, True), (8, False)):
            kinds = [W.WHY_NOT[0]] * costs + [W.WHY_NOT[1]] * 3 + [W.WHY_NOT[3]] * 18
            with mock.patch.object(W, "SORTED", dict(zip(no, kinds))):
                self.assertEqual([W.predictions(got)[i][0] for i in (3, 5)], [held, True])


if __name__ == "__main__":
    unittest.main()
