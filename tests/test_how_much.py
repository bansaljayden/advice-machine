"""python -m unittest tests.test_how_much"""

import csv
import hashlib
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


if __name__ == "__main__":
    unittest.main()
