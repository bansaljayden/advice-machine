"""Checks for experiments/quitting.py, where people may leave before any question.

- Backward (from beliefs) and forward (type by type) losses agree in other
  settings, for every kind of plan, and for questions in a random order.
- Simulated people agree with the exact losses and numbers of answers.
- With nobody leaving, the order of questions can't matter.
- Asking never raises the expected loss.
- If both kinds leave equally often, knowing the kind is worth nothing.
- People drawn up front (for the paired simulation) give the exact loss too.
- Where hurried people never answer a hard question, rarely leave before an
  easy one and always answer the patience question truthfully, the best plan
  opens with the patience question.

Run from the repo folder: python -m unittest discover tests
"""

import os
import random
import sys
import unittest

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DIR)
sys.path.insert(0, os.path.join(ROOT_DIR, "experiments"))

import model as M  # noqa: E402
import quitting as Q  # noqa: E402
import quitting_flip as F  # noqa: E402

SMALL = ["full", "months", "spend", "travel", "size"]
OTHER = dict(hurried=0.25, patient=0.05, p_patient=0.3, patience_accuracy=0.9,
             difficulty={**Q.DIFFICULTY, "travel": 3.0, M.PATIENCE_Q: 2.0})


class QuittingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qm = Q.Quitting()
        cls.best = cls.qm.planner(M.USEFUL)

    def test_two_ways_in_other_settings(self):
        qm = Q.Quitting(card_model=M.Model(accuracy=0.75), **OTHER)
        best = qm.planner(SMALL)
        option = qm.planner(SMALL + [M.PATIENCE_Q])
        knows = {k: qm.planner(SMALL, kind=k) for k in Q.KINDS}

        def ask_first(h):
            return M.PATIENCE_Q if not h else option.choose(h)

        for choose, value in ((best.choose, best.value(Q.ROOT)),
                              (option.choose, option.value(Q.ROOT)),
                              (ask_first, option.q_value(Q.ROOT, M.PATIENCE_Q))):
            loss = Q.two_ways(qm, Q.same(choose))  # raises if the two ways differ
            self.assertAlmostEqual(loss[2], value, places=9)
        loss = Q.two_ways(qm, lambda k: knows[k].choose)
        for i, k in enumerate(Q.KINDS):
            self.assertAlmostEqual(loss[i], knows[k].value(Q.ROOT), places=9)

    def test_random_order_two_ways(self):
        qm = Q.Quitting(card_model=M.Model(accuracy=0.75), **OTHER)
        forward = qm.random_order(SMALL)
        for i, k in enumerate(Q.KINDS):
            backward = qm.planner(SMALL, random_order=True, kind=k).value(Q.ROOT)
            self.assertAlmostEqual(forward[i], backward, places=9)
        self.assertAlmostEqual(forward[2], qm.planner(SMALL, random_order=True).value(Q.ROOT), places=9)

    def test_simulated_people_agree(self):
        qm, choose = self.qm, self.best.choose
        loss = qm.score(Q.same(choose))
        self.assertAlmostEqual(loss[2], self.best.value(Q.ROOT), places=9)
        rng = random.Random(14)
        for i, k in enumerate(Q.KINDS):
            (m, se), (c, cse) = qm.simulate(choose, k, 20_000, rng)
            self.assertLess(abs(m - loss[i]), 4 * se, k)
            self.assertLess(abs(c - qm.expected_answers(choose, k)), 4 * cse, k)

    def test_opening_and_kind(self):
        qm, best = self.qm, self.best
        self.assertEqual(best.choose(Q.ROOT), "months")
        self.assertAlmostEqual(best.q_value(Q.ROOT, "size"), best.value(Q.ROOT), places=9)
        self.assertGreater(best.q_value(Q.ROOT, "spend") - best.value(Q.ROOT), 2.0)
        knows = [qm.planner(M.USEFUL, kind=k).value(Q.ROOT) for k in Q.KINDS]
        worth = best.value(Q.ROOT) - ((1 - qm.p0) * knows[0] + qm.p0 * knows[1])
        self.assertGreaterEqual(worth, -1e-9)
        self.assertLess(worth, 1e-4)

    def test_without_quitting_order_does_not_matter(self):
        qm = Q.Quitting(hurried=0.0, patient=0.0)
        all_answers = qm.planner(SMALL).value(Q.ROOT)
        self.assertAlmostEqual(qm.planner(SMALL, random_order=True).value(Q.ROOT), all_answers, places=9)
        for order in (SMALL, SMALL[::-1]):
            def in_order(h, order=order):
                return order[len(h)] if len(h) < len(order) else None
            self.assertAlmostEqual(Q.two_ways(qm, Q.same(in_order))[2], all_answers, places=9)

    def test_asking_never_hurts(self):
        qm = Q.Quitting(**OTHER)
        plan = qm.planner(SMALL + [M.PATIENCE_Q])
        plan.value(Q.ROOT)
        self.assertGreater(len(plan.values), 100)
        for h, v in plan.values.items():
            self.assertLessEqual(v, qm.m.recommend(h)[1] + 1e-12)

    def test_kind_is_worthless_when_both_leave_alike(self):
        qm = Q.Quitting(hurried=0.1, patient=0.1)
        option = qm.planner(SMALL + [M.PATIENCE_Q])
        for h in Q.reachable(option.choose, qm.answer_probs):
            if option.choose(h) == M.PATIENCE_Q:
                self.assertTrue(set(SMALL) <= {q for q, _ in h})
        knows = [qm.planner(SMALL, kind=k).value(Q.ROOT) for k in Q.KINDS]
        self.assertAlmostEqual(0.5 * knows[0] + 0.5 * knows[1], option.value(Q.ROOT), places=9)

    def test_each_kind_can_have_its_own_difficulty(self):
        qm = Q.Quitting(hurried=0.1, patient=0.03, difficulty=F.steep(10), patient_difficulty=F.FLAT)
        self.assertEqual(qm.leave("hurried", "months"), 1.0)
        self.assertAlmostEqual(qm.leave("hurried", "spend"), 0.55)
        self.assertAlmostEqual(qm.leave("hurried", "full"), 0.10)
        self.assertAlmostEqual(qm.leave("patient", "months"), 0.03)
        self.assertAlmostEqual(qm.leave("patient", M.PATIENCE_Q), 0.03)
        self.assertEqual(qm.p_patient(frozenset({("months", "none")})), 1.0)

    def test_people_drawn_up_front_give_the_exact_loss(self):
        qm, choose = self.qm, self.best.choose
        loss = qm.score(Q.same(choose))
        rng = random.Random(15)
        for i, k in enumerate(Q.KINDS):
            m, se = Q.mean_se([qm.follow(choose, qm.person(k, rng))[0] for _ in range(20_000)])
            self.assertLess(abs(m - loss[i]), 4 * se, k)

    def test_asking_about_patience_pays_in_the_corner(self):
        qm = Q.Quitting(**F.settings(hard=50, hurried=0.02, patience_accuracy=1.0))
        best, option = qm.planner(M.USEFUL), qm.planner(M.USEFUL + [M.PATIENCE_Q])
        self.assertEqual(option.choose(Q.ROOT), M.PATIENCE_Q)
        self.assertEqual(best.choose(Q.ROOT), "full")
        self.assertAlmostEqual(Q.two_ways(qm, Q.same(option.choose))[2], option.value(Q.ROOT), places=9)
        self.assertAlmostEqual(best.value(Q.ROOT) - option.value(Q.ROOT), 0.3023, delta=1e-4)


if __name__ == "__main__":
    unittest.main()
