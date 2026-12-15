"""Checks for experiments/model.py, the version of the adviser whose
settings can change.

- At the default settings it must give exactly what adviser.py gives.
- At other settings, the planner's value must equal the loss found by
  following its choices type by type, and simulated people must agree.

Run from the repo folder: python -m unittest discover tests
"""

import os
import random
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "experiments"))

import adviser as A  # noqa: E402
import model as M  # noqa: E402

TOL = 1e-9


def simulate(model, choose, patience, n, seed):
    """Mean loss and standard error over n simulated people."""
    rng = random.Random(seed)
    types, weights = M.TYPES, [model.prior[t] for t in M.TYPES]
    total = total_sq = 0.0
    for _ in range(n):
        t = rng.choices(types, weights)[0]
        h = frozenset()
        while len(h) < patience:
            q = choose(h, len(h) >= model.short)
            if q is None:
                break
            probs = model.patience_lik[patience] if q == M.PATIENCE_Q else model.lik[q][t]
            answers = [a for a, p in probs.items() if p > 0]
            h = h | {(q, rng.choices(answers, [probs[a] for a in answers])[0])}
        loss = model.loss[t][model.recommend(h)[0]]
        total += loss
        total_sq += loss * loss
    mean = total / n
    return mean, ((total_sq / n - mean * mean) / n) ** 0.5


class SameAsAdviser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = M.Model()
        cls.summary = cls.m.patience_summary()

    def test_likelihoods_and_shares(self):
        for q in A.QUESTIONS:
            for t in M.TYPES:
                self.assertEqual(set(self.m.lik[q][t]), set(A.LIK[q][t]))
                for a, p in A.LIK[q][t].items():
                    self.assertAlmostEqual(self.m.lik[q][t][a], p, places=12, msg=(q, t, a))
        self.assertEqual(self.m.prior, A.PRIOR)
        for patience, probs in A.PATIENCE_LIK.items():
            for a, p in probs.items():
                self.assertAlmostEqual(self.m.patience_lik[patience][a], p, places=12)

    def test_same_losses(self):
        mixed = A.make_planner(A.USEFUL, None)
        option = A.make_planner(A.USEFUL + [A.PATIENCE_Q], None)
        short, long_ = A.make_planner(A.USEFUL, A.SHORT), A.make_planner(A.USEFUL, A.LONG)
        self.assertAlmostEqual(self.summary.mixed, A.score(lambda p: mixed.choose)[2], delta=TOL)
        self.assertAlmostEqual(self.summary.option, A.score(lambda p: option.choose)[2], delta=TOL)
        knows = A.score(lambda p: (short if p == A.SHORT else long_).choose)[2]
        self.assertAlmostEqual(self.summary.knows, knows, delta=TOL)
        m_scores = self.m.score(lambda p: self.summary.mixed_plan.choose)
        a_scores = A.score(lambda p: mixed.choose)
        for x, y in zip(m_scores, a_scores):
            self.assertAlmostEqual(x, y, delta=TOL)

    def test_same_choices(self):
        mixed = A.make_planner(A.USEFUL, None)
        self.assertEqual(A.first_questions(mixed, steps=5),
                         A.first_questions(self.summary.mixed_plan, steps=5))

    def test_same_patience_check(self):
        self.assertEqual(self.summary.counts, A.patience_check(A.USEFUL))
        self.assertEqual(self.summary.better, [])


class OtherSettings(unittest.TestCase):
    SETTINGS = dict(short=3, long=6, p_long=0.3, accuracy=0.7, patience_accuracy=0.9)

    def test_planner_and_scoring_agree(self):
        # patience_summary raises if the two ways differ
        s = M.Model(**self.SETTINGS).patience_summary(check=False)
        self.assertLessEqual(s.knows, s.option + TOL)
        self.assertLessEqual(s.option, s.mixed + TOL)

    def test_simulation_agrees(self):
        m = M.Model(**self.SETTINGS)
        s = m.patience_summary(check=False)
        short, long_, _ = m.score(lambda p: s.option_plan.choose)
        for exact, patience, seed in ((short, m.short, 1), (long_, m.long, 2)):
            mean, se = simulate(m, s.option_plan.choose, patience, 60_000, seed)
            self.assertLess(abs(mean - exact), 4 * se, (patience, exact, mean, se))

    def test_bad_settings_are_refused(self):
        with self.assertRaises(TypeError):
            M.Model(shorts=3)
        with self.assertRaises(ValueError):
            M.Model(shares={t: 0.2 for t in M.TYPES})


if __name__ == "__main__":
    unittest.main()
