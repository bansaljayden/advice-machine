"""Checks for experiments/chain.py, a statement check that is exact but worth
nothing unless the person finishes it.

- Without the check, its planner is exactly the planner in model.py.
- Backward (from beliefs) and forward (type by type) losses agree for
  several check lengths and settings.
- Listing every combination of answers gives the exact loss too.
- Simulated people agree with the exact losses, and people drawn up front
  give the exact difference between two plans.
- A check too long for people who answer 5 is started for both kinds alike
  and finished only by people who answer 8.
- With a 6-turn check and a patience answer that is always right, the plan
  asks about patience once a balance shows up, and gains $0.26 a year.
  With the usual 80% answer it gains nothing.
- With 4 or 8 questions and a 7-turn check, it opens with the patience
  question.

Run from the repo folder: python -m unittest discover tests
"""

import os
import random
import sys
import unittest

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DIR)
sys.path.insert(0, os.path.join(ROOT_DIR, "experiments"))

import chain as C  # noqa: E402
import model as M  # noqa: E402

SMALL = ["full", "months", "spend", "travel", "size"]
OTHER = dict(short=3, long=6, p_long=0.3, patience_accuracy=0.9)
ROOT = frozenset()


def plans_for(k, **settings):
    m = C.ChainModel(k=k, **settings)
    pool = M.USEFUL + [C.CHECK]
    return m.chain_planner(pool, None), m.chain_planner(pool + [M.PATIENCE_Q], None)


class TestChain(unittest.TestCase):
    def test_without_the_check_it_is_the_old_planner(self):
        for settings in ({}, OTHER):
            old, new = M.Model(**settings), C.ChainModel(k=3, **settings)
            for pool, horizon in ((SMALL, None), (SMALL + [M.PATIENCE_Q], None),
                                  (SMALL, old.short), (SMALL, old.long)):
                a, b = old.planner(pool, horizon), new.chain_planner(pool, horizon)
                self.assertAlmostEqual(a.value(ROOT, False), b.value(ROOT, False), delta=1e-12)
                self.assertEqual(a.choose(ROOT, False), b.choose(ROOT, False))

    def test_two_ways_agree(self):
        # summary() raises if the planner and the type-by-type scoring differ
        for k in (1, 2, 3, 4, 6):
            for settings in ({}, OTHER, dict(p_long=0.7, patience_accuracy=1.0)):
                with self.subTest(k=k, **settings):
                    C.summary(k, pool=SMALL, **settings)

    def test_every_answer_listed_gives_the_exact_loss(self):
        questions = SMALL + [M.PATIENCE_Q]
        for k, settings in ((3, OTHER), (6, dict(patience_accuracy=1.0))):
            s = C.summary(k, pool=SMALL, **settings)
            m, plans = s.m, s.plans

            def first(L):
                return lambda h, past_short: M.PATIENCE_Q if not h else plans["option"].choose(h, past_short)

            for key, choose_for in (("mixed", lambda L: plans["mixed"].choose),
                                    ("may", lambda L: plans["option"].choose),
                                    ("first", first),
                                    ("knows", lambda L: plans["knows"][L].choose)):
                with self.subTest(k=k, plan=key):
                    self.assertAlmostEqual(m.listed_loss(choose_for, questions), s.loss[key][2],
                                           delta=1e-9)

    def test_simulated_people_agree(self):
        s = C.summary(3, pool=SMALL, **OTHER)
        m, plans, rng = s.m, s.plans, random.Random(11)
        for i, L in enumerate((m.short, m.long)):
            mean, se = m.simulate(lambda L: plans["option"].choose, L, 20_000, rng)
            self.assertLess(abs(mean - s.loss["may"][i]), 4 * se)

        def first(L):
            return lambda h, past_short: M.PATIENCE_Q if not h else plans["option"].choose(h, past_short)

        mean, se = m.simulate_gain(first, lambda L: plans["mixed"].choose, 20_000, rng)
        self.assertLess(abs(mean - (s.loss["first"][2] - s.loss["mixed"][2])), 4 * se)

    def test_a_check_people_who_answer_5_cannot_finish(self):
        s = C.summary(6, pool=SMALL)
        m = s.m
        self.assertEqual(m.share_asked(lambda L: s.plans["knows"][m.short].choose), (0.0, 0.0))
        started, finished = s.check_use
        self.assertGreater(started, 0)
        # Before the check starts, the plan can't tell the two kinds apart,
        # so it starts it for both alike; only people who answer 8 finish.
        self.assertAlmostEqual(finished, m.p_long0 * started, delta=1e-12)

    def test_a_reliable_patience_answer_pays(self):
        mixed, option = plans_for(6, patience_accuracy=1.0)
        self.assertAlmostEqual(mixed.value(ROOT, False) - option.value(ROOT, False), 0.2619, delta=5e-5)
        self.assertEqual(option.choose(ROOT, False), "months")
        for carries in ("a few", "most"):
            h = frozenset({("months", carries)})
            self.assertEqual(option.choose(h, False), M.PATIENCE_Q)
            self.assertEqual(option.choose(h | {(M.PATIENCE_Q, M.FEW)}, False), C.CHECK)
            self.assertNotEqual(option.choose(h | {(M.PATIENCE_Q, M.QUICK)}, False), C.CHECK)

    def test_the_usual_patience_answer_does_not_pay(self):
        mixed, option = plans_for(6)
        self.assertAlmostEqual(mixed.value(ROOT, False), option.value(ROOT, False), delta=M.TOL)

    def test_opens_with_patience_when_it_and_the_check_fill_every_turn(self):
        mixed, option = plans_for(7, short=4, long=8, patience_accuracy=1.0)
        self.assertEqual(option.choose(ROOT, False), M.PATIENCE_Q)
        self.assertEqual(option.choose(frozenset({(M.PATIENCE_Q, M.FEW)}), False), C.CHECK)
        self.assertAlmostEqual(mixed.value(ROOT, False) - option.value(ROOT, False), 0.0614, delta=5e-5)


if __name__ == "__main__":
    unittest.main()
