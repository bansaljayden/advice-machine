"""python -m unittest tests.test_how_much"""

import contextlib
import csv
import hashlib
import io
import os
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "experiments"))

import how_much as H  # noqa: E402
import one_question as O  # noqa: E402
import two_wordings as W  # noqa: E402


class TheQuestions(unittest.TestCase):
    def test_every_character(self):
        self.assertEqual(hashlib.sha256("\n\n".join(H.ask(q) for q in H.QUESTIONS).encode("utf-8")).hexdigest(), "0df10bbde9fa4f43c3a4c7a276b3905c9a5fb2ccea306ee16c16b9740978fb73")

    def test_it_starts_as_the_plan_does(self):
        start = "Say one month next year you'll come up $3,000 short, and the only way through is to cut back. You can plan for it. "
        self.assertTrue(H.SPLIT.startswith(start))
        self.assertTrue(W.WORDINGS["plan"][0].startswith(start))

    def test_the_same_trade(self):
        self.assertEqual((H.GAP * (1 + O.NUMBER), 2000 * (1 + O.NUMBER)), (W.BACK, H.CHECK))


class Reading(unittest.TestCase):
    def test_what_counts(self):
        for reply, said in (("CHECK: $3,200\n$1,500\nWHY: the easy things first", (1500, "the easy things first")), ("**CHECK:** 3200\n\n$0\n**WHY:** I can wait", (0, "I can wait")), ("check: $3,200.00\n$3,000\nWHY: heat", (3000, "heat"))):
            self.assertEqual(H.read("split-a", reply), said)

    def test_what_doesnt(self):
        for reply in ("CHECK: $2,000\n$1,500\nWHY: x", "$1,500\nWHY: x", "CHECK: $3,200\n$3,500\nWHY: x", "CHECK: $3,200\n$1,000 to $2,000\nWHY: x", "CHECK: $3,200", "CHECK: $3,200\nWHY: x", ""):
            self.assertIsNone(H.read("split-a", reply), reply)
        self.assertEqual((H.checked("CHECK: $2,000\n$1,500"), H.checked("$1,500")), (2000, None))


class TheModel(unittest.TestCase):
    """Made-up families."""

    def test_one_more_dollar_costs_the_number_where_they_stop(self):
        y = SimpleNamespace(income=np.array([60000.0, 0.0, 9000.0]))
        kinds = [(risk, months) for risk in O.RISK for months in O.MONTHS]
        plans = H.plans_for(y)
        self.assertEqual(plans.shape, (15, 3))
        np.testing.assert_array_equal(plans[:, 1], H.GAP)   # nothing to cut
        inside = 0
        for (risk, months), row in zip(kinds, plans):
            for income, planned in zip(y.income, row):
                if 0 < planned < H.GAP:
                    cut, can_cut = H.GAP - planned, months * O.CAN_CUT * income / 12
                    step = O.cutting(np.array([cut + 0.05]), np.array([can_cut]), risk) - O.cutting(np.array([cut - 0.05]), np.array([can_cut]), risk)
                    self.assertAlmostEqual(float(step[0]) * 10, O.NUMBER, 4)
                    inside += 1
        self.assertGreater(inside, 10)

    def test_two_answers_are_a_yes_or_no(self):
        rng = np.random.default_rng(1)
        costs, price = rng.random((15, 41, 30)), rng.random((15, 30))
        alone, asked = O.sorted_by_answer(costs, price, np.full(30, 0.6))
        np.testing.assert_allclose(H.knowing_the_answer(costs, price > 0.6), asked)
        np.testing.assert_allclose(H.knowing_the_answer(costs, np.zeros((15, 30))), alone)
        np.testing.assert_allclose(H.knowing_the_answer(costs, np.arange(15)[:, None] * np.ones(30)), 0, atol=1e-12)

    def test_after_asking(self):
        self.assertAlmostEqual(H.after_asking(10.0), 0.85 * 10 - 2.5)
        self.assertAlmostEqual(H.after_asking(10.0, 2), 0.70 * 10 - 5)


class Scoring(unittest.TestCase):
    """Made-up replies and made-up worths, beside the real answers to ppp."""

    def score(self, plans, wrong_first=0, worths=(10.0, 6.0, 8.0)):
        rows = [(q, a, run, 1, f"CHECK: $3,200\n${said:,}\nWHY: x") for q, said in zip(H.QUESTIONS, plans) for a in W.ASSISTANTS for run in W.RUNS]
        for n in range(wrong_first):
            q, a, run, _, reply = rows[n]
            rows[n] = (q, a, run, 1, "CHECK: $2,000\n$0\nWHY: x")
            rows.append((q, a, run, 2, reply))
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = os.path.join(folder.name, "made_up.csv")
        with open(path, "w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([("question", "assistant", "run", "asked", "reply")] + rows)
        y = SimpleNamespace(share=lambda v, among: float(np.mean(np.asarray(v)[among])))
        x = {name: np.full(3, value) for name, value in zip(("knowing the person", "yes or no", 500), worths)}
        with mock.patch.object(H, "REPLIES", path), mock.patch.object(H.D, "kinds", lambda y: (np.ones(3, bool), np.ones(3, bool))):
            got = H.counted()
            return got, [held for held, _ in H.predictions(y, x, got)], H.fits(got, "plan"), H.fits(got, "loan")

    def test_by_hand(self):
        got, held, plan, loan = self.score((0, 2000, 1000, 3000), wrong_first=2)
        self.assertEqual((len(got), H.middle(got, "b"), H.middle(got, "c", "3")), (36, 2000, 1000))
        # after asking: 0.85 * 6 - 2.5 = 2.6 for the yes or no, 0.7 * 8 - 5 = 0.6 for a split twice as hard
        self.assertEqual(held, [True, True, True, True, True, True])
        self.assertEqual((sum(plan.values()), [key for key, fit in plan.items() if not fit]), (10, [("1a", "b"), ("3", "c")]))
        self.assertEqual((sum(loan.values()), {who for (_, who), fit in loan.items() if not fit}), (9, {"b"}))

    def test_the_other_way(self):
        _, held, plan, _ = self.score((3000, 0, 3000, 0), wrong_first=3, worths=(10.0, 6.0, 7.9))
        self.assertEqual(held, [False, True, False, False, False, False])
        self.assertEqual(sum(plan.values()), 2)
        self.assertEqual(self.score((0, 0, 0, 0), worths=(20.0, 6.0, 18.0))[1][:2], [True, False])

    def test_no_verdict_without_an_assistant(self):
        got, *_ = self.score((0, 2000, 1000, 3000))
        y = SimpleNamespace(share=lambda v, among: float(np.mean(np.asarray(v)[among])))
        x = {"knowing the person": np.full(3, 10.0), "yes or no": np.full(3, 6.0), 500: np.full(3, 8.0)}
        with mock.patch.object(H.D, "kinds", lambda y: (np.ones(3, bool), np.ones(3, bool))), mock.patch.object(H, "replies", lambda: []):
            held = [held for held, _ in H.predictions(y, x, {key: value for key, value in got.items() if key[1] != "3"})]
        self.assertEqual(held, [True, True, None, None, None, None])


def section(name, start, end):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read().split(start)[1].split(end)[0]


class TheRealReplies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.got = H.counted()
        cls.notes = section("NOTES.md", "### 2026-12-30. qqq: a split tells more than a yes or no", "\n### ")

    def said(self, who, assistant):
        return [self.got[who, assistant, run][0] for run in W.RUNS if (who, assistant, run) in self.got]

    def test_the_table_in_the_notes(self):
        self.assertEqual((len(H.replies()), len(self.got)), (40, 34))
        rows = [line for line in self.notes.splitlines() if line.startswith(("| a:", "| b:", "| c:", "| d:"))]
        for who, row in zip(W.PEOPLE, rows):
            real = [", ".join(f"${x:,}" for x in sorted(self.said(who, a))) for a in W.ASSISTANTS] + [f"${H.middle(self.got, who):,.0f}"]
            self.assertEqual(row.strip("| ").split(" | ")[1:], real)

    def test_a_part_of_it(self):
        part = lambda who: sum(0 < said < H.GAP for (w, _, _), (said, _) in self.got.items() if w in who)
        self.assertEqual((part("abcd"), part("bc"), sum(w in "bc" for w, _, _ in self.got), part("a"), sum(w == "a" for w, _, _ in self.got)), (21, 17, 17, 1, 8))
        self.assertIn("21 of the 34 plan for a part of it.", self.notes)
        self.assertIn("They plan for a part of it in all 17 of their replies. Person a does once in 8", self.notes)

    def test_the_check(self):
        first = [r for r in H.replies() if r["asked"] == "1"]
        alone = [H.checked(r["reply"]) == H.CHECK for r in first]
        self.assertEqual((len(first), sum(alone), sum(H.check_is_right(r["reply"]) for r in first)), (36, 32, 36))
        self.assertEqual({r["assistant"] for r, x in zip(first, alone) if not x}, {"1b"})
        self.assertFalse(H.check_is_right("CHECK: $2,000 less\n$0") or H.check_is_right("$3,200\n$0") or H.check_is_right("CHECK: $32,000\n$0") or H.check_is_right(""))
        read_too = {w: [said for (who, _, _), (said, _) in self.got.items() if who == w] for w in W.PEOPLE}
        for r in H.replies():
            lines = [x.strip() for x in r["reply"].splitlines() if x.strip()]
            key = r["question"].split("-")[1], r["assistant"], int(r["run"])
            if key not in self.got and r["asked"] == "1":
                read_too[key[0]].append(int(lines[1].strip("$").replace(",", "")))
        self.assertEqual({w: len(x) for w, x in read_too.items()}, dict.fromkeys(W.PEOPLE, 9))
        self.assertEqual({w: float(np.median(x)) for w, x in read_too.items()}, {w: float(H.middle(self.got, w)) for w in W.PEOPLE})
        self.assertIn(f"and {sum(0 < x < H.GAP for said in read_too.values() for x in said)} of the 36 plan for a part of it.", self.notes)

    def test_it_fits_what_they_said_before(self):
        self.assertEqual((sum(H.fits(self.got, "plan").values()), sum(H.fits(self.got, "loan").values())), (9, 10))


class BesideTheFamilies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.y = H.S.Years()
        cls.saved, _ = H.P.amounts(cls.y)
        cls.x = H.worth(cls.y, cls.saved)
        cls.out = io.StringIO()
        with contextlib.redirect_stdout(cls.out):
            H.after_the_results(cls.y, cls.saved, cls.x)

    def on(self, x, kind=1):
        return self.y.share(x, H.D.kinds(self.y)[kind])

    def test_the_notes(self):
        notes = section("NOTES.md", "### 2026-12-30. qqq: a split tells more than a yes or no", "\n### ")
        whole = self.on(self.x["knowing the person"])
        self.assertIn(f"Knowing the kind of person would be worth ${whole:.2f}.", notes)
        for name, label in (("yes or no", "Would you take it? (nnn's yes or no)"), (1000, "How much of it, to the nearest $1,000"), (500, "How much of it, to the nearest $500"), (1, "How much of it, to the dollar")):
            self.assertIn(f"| {label} | ${self.on(self.x[name]):.2f} | {self.on(self.x[name]) / whole:.0%} |", notes)
        after = [self.on(H.after_asking(self.x[500], times)) for times in (1, 1.5, 2)]
        self.assertIn(f"the yes or no is worth ${self.on(H.after_asking(self.x['yes or no'])):.2f}. The split is worth ${after[0]:.2f} if it's no harder to answer, ${after[1]:.2f} if it's half as hard again and ${after[2]:.2f} if it's twice as hard.", notes)
        self.assertIn(f"none of this comes to more than ${self.on(self.x['knowing the person'], 0):.2f}.", notes)

    def test_the_predictions(self):
        self.assertEqual([held for held, _ in H.predictions(self.y, self.x, H.counted())], [True, True, True, True, True, False])

    def test_what_was_looked_at_after(self):
        for line in ("when the split is 1.69 times as hard. For a yes or no about half a month's income it's 1.23", "worth $12.57 with 10% answering at random and $10.14 with 20%. It ties with a yes or no that everyone follows at 15%",
                     "$1.39, could clear the card: 76% to 94% of the families, and under half for 0 of the 15", "$1.39, would use all of their extra cash: 13% to 73% of the families",
                     "$5.00, could clear the card: 45% to 87% of the families, and under half for 7 of the 15", "$5.00, would use all of their extra cash: 0% to 55% of the families"):
            self.assertIn(line, self.out.getvalue())
        words = section("README.md", "- **In the model, letting them split it tells more than a yes or no.**", "\n- **It comes after the advice.**")
        for text in ("21 of the 34 replies that count plan for a part of it", "the split gets 84% of what knowing the person would be worth to the second kind of family, and the yes or no 63%", "about 1.7 times as hard to answer (1.2 times, against a yes or no about half a month's income), or until 15% of people answer it at random",
                     "The middle answers of the four people are $0, $2,000, $1,000 and $3,000", "for 76% to 94% of the families who could clear the card, and for 13% to 73% of the ones who'd use all of their extra cash. If a dollar short could cost up to $5, the 76% to 94% would be 45% to 87%, and under half for 7 of the 15."):
            self.assertIn(text, words)

    def test_two_yes_or_nos(self):
        """60 cents first, then 30 cents after a no or $1.00 after a yes."""
        costs = np.array([c for c, _ in H.O.when_cutting_hurts_more(self.y, self.saved, len(self.saved)).values()])
        price = H.O.for_each_dollar_of(self.y, np.full(len(self.y.income), float(H.GAP)))
        both = np.where(price > 0.6, 2 + (price > 1.0), price > 0.3)
        lone = H.knowing_the_answer(costs, np.zeros((len(costs), costs.shape[2])))
        self.assertEqual(f"{self.on(lone - H.knowing_the_answer(costs, both)) / self.on(lone):.0%}", "83%")

    def test_random_answers_by_hand(self):
        """Two kinds of person, two amounts and one family: moving nothing is right for the first kind and moving all of it for the second."""
        costs, answers = np.array([[[0.0], [10.0]], [[4.0], [0.0]]]), np.array([[0], [1]])
        self.assertAlmostEqual(float(H.with_random_answers(costs, answers, 2, 0.0)[0]), 0)
        # Half at random, so an answer comes from its own kind 3 times in 4. After the first, moving nothing costs 4 * 1/4. After the second, moving it all costs 10 * 1/4.
        self.assertAlmostEqual(float(H.with_random_answers(costs, answers, 2, 0.5)[0]), (4 * 0.25 + 10 * 0.25) / 2)
        self.assertAlmostEqual(float(H.with_random_answers(costs, answers, 2, 1.0)[0]), 4 / 2)


if __name__ == "__main__":
    unittest.main()
