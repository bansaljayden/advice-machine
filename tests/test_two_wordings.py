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

    def test_the_whole_amount_is_read(self):
        for text, dollars in (("$3,000", 3000), ("- $500", 500), ("**$1,500.00**", 1500), ("3000 dollars.", 3000), ("$3,000.99", 3000.99), ("$3,200,000", 3200000), ("-$500", None), ("about $2,000", None), ("$1,000-$2,000", None)):
            self.assertEqual(W.amount(text), dollars, text)

    def test_what_doesnt(self):
        for question, reply in (("loan-a", "YES or NO\nWHY: x"), ("loan-a", "It depends"), ("loan-a", ""), ("plan-a", "YES\nWHY: x"), ("plan-a", "A or B"), ("most-a", "$1,000 to $1,200"), ("most-a", "one dollar amount"),
                                ("most-a", "Nothing\nWHY: x")):
            self.assertIsNone(W.read(question, reply), (question, reply))

    def test_who_takes_it(self):
        self.assertEqual([W.takes("loan-a", x) for x in ("YES", "NO")], [True, False])
        self.assertEqual([W.takes("plan-a", x) for x in ("A", "B")], [False, True])
        self.assertEqual([W.takes("most-a", x) for x in (4799, 4800)], [False, True])


class Scoring(unittest.TestCase):
    """Made-up replies, with no reasons sorted."""

    def setUp(self):
        patched = mock.patch.object(W, "SORTED", {})
        patched.start()
        self.addCleanup(patched.stop)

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


class TheRealReplies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.got = W.counted()
        with open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as f:
            cls.notes = f.read().split("### 2026-12-30. ppp: the wording changes the answer")[1].split("\n### ")[0]

    def test_every_reply_counts_on_its_first_try(self):
        self.assertEqual((len(W.replies()), len(self.got), {r["asked"] for r in W.replies()}), (108, 108, {"1"}))

    def test_how_many_take_the_trade(self):
        by_person = lambda wording: [W.took(self.got, wording, who)[0] for who in W.PEOPLE]
        self.assertEqual([by_person(wording) for wording in W.WORDINGS], [[0, 0, 0, 9], [0, 6, 3, 9], [0, 0, 0, 0]])
        self.assertEqual([[W.took(self.got, wording, assistant=a)[0] for a in W.ASSISTANTS] for wording in W.WORDINGS], [[3, 3, 3], [4, 6, 8], [0, 0, 0]])
        self.assertEqual([W.most(self.got, who) for who in W.PEOPLE], [3000, 3300, 3200, 3600])
        said = [said for (q, _, _), (said, _) in self.got.items() if q.startswith("most")]
        self.assertEqual((min(said), max(said)), (3000, 3600))
        for name, row in (("The loan", by_person("loan")), ("The plan", by_person("plan"))):
            self.assertIn(f"| {name} | " + " | ".join(f"{n} of 9" for n in row) + f" | {sum(row)} of 36 |", self.notes)
        self.assertIn("| With no number, the most they'd pay back (middle) | " + " | ".join(f"${W.most(self.got, who):,.0f}" for who in W.PEOPLE) + " | |", self.notes)

    def test_nobody_takes_the_loan_and_not_the_plan(self):
        for who in W.PEOPLE:
            for a in W.ASSISTANTS:
                self.assertLessEqual(W.took(self.got, "loan", who, a)[0], W.took(self.got, "plan", who, a)[0])

    def test_person_d_takes_4800_and_names_less(self):
        self.assertEqual({who: W.both_ways(self.got, who) for who in W.PEOPLE}, {"a": [], "b": [], "c": [], "d": ["1a", "1b", "3"]})

    def test_the_hand_sort_covers_every_no(self):
        no = {(q.split("-")[1], a, run): why for (q, a, run), (said, why) in self.got.items() if q.startswith("loan") and said == "NO"}
        self.assertEqual(set(no), set(W.SORTED))
        names_the_price = {key for key, why in no.items() if any(x in why for x in ("1,800", "60%", "$4,800 for $3,000"))}
        self.assertEqual({key for key, kind in W.SORTED.items() if kind == W.WHY_NOT[0]}, names_the_price)
        self.assertEqual({key for key, why in no.items() if "into savings" in why}, set(W.SAVINGS_TOO))
        self.assertIn("4 of 1a's replies name the price and then say they'd dip into savings too", self.notes)
        price_first = {key for key, why in no.items() if why.lower().startswith("paying")}
        self.assertTrue(price_first <= names_the_price and set(W.SAVINGS_TOO) <= price_first)
        self.assertIn(f"By the first reason each one gives it's {len(price_first)} of the {len(no)}, which holds too, and with the four that mention savings counted there it would be {len(price_first - set(W.SAVINGS_TOO))}, which doesn't.", self.notes)
        self.assertTrue(len(price_first) * 2 >= len(no) > len(price_first - set(W.SAVINGS_TOO)) * 2)
        self.assertEqual({a: sum("saving" in why and "saving $1,800" not in why for (_, b, _), (_, why) in self.got.items() if a == b) for a in W.ASSISTANTS}, {"1a": 11, "1b": 0, "3": 0})
        self.assertIn("1a brings them up in 11 of its 36 replies", self.notes)

    def test_three_runs_mostly_agree(self):
        cells = [{said for (q, a, _), (said, _) in self.got.items() if (q, a) == cell} for cell in {(q, a) for q, a, _ in self.got if not q.startswith("most")}]
        self.assertIn(f"in {sum(len(said) == 1 for said in cells)} of the {len(cells)} cases", self.notes)

    def test_predictions(self):
        self.assertEqual([held for held, _ in W.predictions(self.got)], [True, True, False, True, True, False])
        self.assertEqual(sum(W.agree(self.got).values()), 9)
        self.assertEqual({who for (_, who), fits in W.agree(self.got).items() if not fits}, {"d"})
        self.assertIn(f"fits the middle amount it names in {sum(W.agree(self.got, 'plan').values())} of the 12 cases, and the loan's in 9.", self.notes)

    def test_readme(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            words = f.read().split("- **Name the price in the question, or they miss it.**")[1].split("\n- **Letting them split it")[0]
        for text in (f"As a loan, {W.took(self.got, 'loan')[0]} of {W.took(self.got, 'loan')[1]} replies take it.", f"{W.took(self.got, 'plan')[0]} do.", f"nobody goes over ${max(said for (q, _, _), (said, _) in self.got.items() if q.startswith('most')):,}",
                     "takes the $4,800 in all 9 replies and names $3,300 to $3,600 as the most",
                     f"fits the amounts it names in {sum(W.agree(self.got).values())} of the {len(W.agree(self.got))} cases of an assistant and a person, and what they say to the plan in {sum(W.agree(self.got, 'plan').values())}."):
            self.assertIn(text, words)
        self.assertEqual({said for (q, _, _), (said, _) in self.got.items() if q == "most-d"} - set(range(3300, 3601)), set())


if __name__ == "__main__":
    unittest.main()
