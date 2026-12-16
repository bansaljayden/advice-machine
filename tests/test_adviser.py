"""Checks for adviser.py.

Each check gets the same number two ways:
- Bayes updates against brute force over every combination of answers,
- the planner's value, worked out from its beliefs, against following its
  choices for each customer type and patience,
- exact expected losses against simulated customers,
- the ranges reported for ties against policies that break ties at random,
  and against policies built to reach each end of a range,
- the claims and the results table in README.md against what the code gives.

Run from the repo folder: python -m unittest discover tests
"""

import contextlib
import io
import itertools
import os
import random
import subprocess
import sys
import unittest
from functools import lru_cache

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import adviser as A  # noqa: E402

TYPES = A.TYPES
TOL = 1e-9
ROOT_HISTORY = frozenset()


# ---------- helpers ----------

def draw(rng, probs):
    """One key of {key: probability}, drawn at random."""
    r, last = rng.random(), None
    for key, p in probs.items():
        if p <= 0:
            continue
        last = key
        if r < p:
            return key
        r -= p
    return last


def simulate(choose, patience, n, seed):
    """Mean loss and its standard error over n simulated people who answer
    `patience` questions, asked in the order `choose` picks."""
    rng = random.Random(seed)
    picks = {}
    total = total_sq = 0.0
    for _ in range(n):
        t = draw(rng, A.PRIOR)
        h = ROOT_HISTORY
        while len(h) < patience:
            if h not in picks:
                picks[h] = choose(h, len(h) >= A.SHORT)
            q = picks[h]
            if q is None:
                break
            probs = A.PATIENCE_LIK[patience] if q == A.PATIENCE_Q else A.LIK[q][t]
            h = h | {(q, draw(rng, probs))}
        loss = A.LOSS[t][A.recommend(h)[0]]
        total += loss
        total_sq += loss * loss
    mean = total / n
    return mean, ((total_sq / n - mean * mean) / n) ** 0.5


def simulate_random_order(pool, patience, n, seed):
    """The same for questions asked in a random order."""
    rng = random.Random(seed)
    total = total_sq = 0.0
    for _ in range(n):
        t = draw(rng, A.PRIOR)
        h = frozenset((q, draw(rng, A.LIK[q][t])) for q in rng.sample(pool, patience))
        loss = A.LOSS[t][A.recommend(h)[0]]
        total += loss
        total_sq += loss * loss
    mean = total / n
    return mean, ((total_sq / n - mean * mean) / n) ** 0.5


def cached(tied):
    return lru_cache(maxsize=None)(lambda h: tuple(tied(h)))


def random_tie_breaker(tied, seed):
    """A policy that picks among the tied questions at random, the same way
    every time it sees the same answers."""
    def choose(h, past_short):
        qs = tied(h) if len(h) < A.LONG else ()
        if not qs:
            return None
        key = f"{seed}|" + "|".join(f"{q}={a}" for q, a in sorted(h))
        return random.Random(key).choice(qs)
    return choose


def extreme_policy(tied, pick):
    """Policies that pick among the tied questions to reach the low end
    (pick=min) or the high end (pick=max) of the range. policy(horizon) is
    for people who answer `horizon` questions; policy(None) is one policy for
    the 50/50 chance."""
    @lru_cache(maxsize=None)
    def v(h, horizon):
        qs = tied(h) if len(h) < horizon else ()
        if not qs:
            return A.recommend(h)[1]
        return pick(qv(h, q, horizon) for q in qs)

    def qv(h, q, horizon):
        return sum(p * v(h | {(q, a)}, horizon)
                   for a, p in A.answer_probs(h, q).items() if p > 0)

    @lru_cache(maxsize=None)
    def mix(h):
        if len(h) == A.SHORT:
            return (1 - A.P_LONG) * A.recommend(h)[1] + A.P_LONG * v(h, A.LONG)
        return pick(mq(h, q) for q in tied(h))

    def mq(h, q):
        return sum(p * mix(h | {(q, a)}) for a, p in A.answer_probs(h, q).items() if p > 0)

    def policy(horizon):
        def choose(h, past_short):
            n, qs = len(h), tied(h)
            if horizon is None and n < A.SHORT:
                target, value_of = mix(h), lambda q: mq(h, q)
            else:
                limit = A.LONG if horizon is None else horizon
                if n >= limit or not qs:
                    return None
                target, value_of = v(h, limit), lambda q: qv(h, q, limit)
            return next(q for q in qs if abs(value_of(q) - target) <= TOL)
        return choose
    return policy


def histories_before(pool, k):
    """How many answer histories have fewer than k of the pool's questions,
    counted with the product of (1 + answers x), not by listing them."""
    poly = [1]
    for q in pool:
        c = len(A.QUESTIONS[q][1])
        poly = [a + c * b for a, b in zip(poly + [0], [0] + poly)]
    return sum(poly[:k])


# ---------- the checks ----------

class Likelihoods(unittest.TestCase):
    def test_every_question_gives_a_proper_distribution(self):
        for q, (_, answers, _) in A.QUESTIONS.items():
            for t in TYPES:
                probs = A.LIK[q][t]
                self.assertEqual(set(probs), set(answers), (q, t))
                self.assertAlmostEqual(sum(probs.values()), 1.0, places=12, msg=(q, t))
                self.assertTrue(all(0 <= p <= 1 for p in probs.values()), (q, t))
        for probs in A.PATIENCE_LIK.values():
            self.assertAlmostEqual(sum(probs.values()), 1.0, places=12)

    def test_answer_errors_match_the_stated_rates(self):
        def same(got, want):
            self.assertEqual(set(got), set(want))
            for a in want:
                self.assertAlmostEqual(got[a], want[a], places=12, msg=a)
        # spending questions: 85% right, the rest split evenly
        same(A.LIK["spend"]["A"], {"under $1,000": 0.85, "$1,000 to $3,000": 0.075,
                                   "over $3,000": 0.075})
        same(A.LIK["food"]["C"], {"yes": 0.85, "no": 0.15})
        # pays in full: carriers say yes 25%, people who never carry one say no 5%
        same(A.LIK["full"]["G"], {"yes": 0.25, "no": 0.75})
        same(A.LIK["full"]["A"], {"yes": 0.95, "no": 0.05})
        # debt ranges: right 59%, one step too low 26%, one step too high 15%
        same(A.LIK["months"]["A"], {"none": 0.95, "a few": 0.05, "most": 0.0})
        same(A.LIK["months"]["E"], {"none": 0.26, "a few": 0.59, "most": 0.15})
        same(A.LIK["months"]["H"], {"none": 0.0, "a few": 0.26, "most": 0.74})
        same(A.LIK["size"]["F"], {"none": 0.26, "under $3,000": 0.59, "over $3,000": 0.15})
        same(A.LIK["size"]["G"], {"none": 0.0, "under $3,000": 0.26, "over $3,000": 0.74})
        # useless questions say the same thing for every type
        for q in ("has_card", "score", "online"):
            self.assertFalse(A.informative(q), q)
        self.assertEqual(len(A.USEFUL), 9)

    def test_patience_belief(self):
        self.assertAlmostEqual(A.p_long(ROOT_HISTORY), 0.5)
        self.assertAlmostEqual(A.p_long(frozenset({(A.PATIENCE_Q, "a few minutes")})), 0.8)
        self.assertAlmostEqual(A.p_long(frozenset({(A.PATIENCE_Q, "a quick answer")})), 0.2)


class BayesAgainstBruteForce(unittest.TestCase):
    """Beliefs, answer chances and recommendations against the joint
    distribution of the customer type and the answers to all nine useful
    questions, built straight from each question's definition."""

    @classmethod
    def setUpClass(cls):
        qs = A.USEFUL
        lik = {(q, t): A.QUESTIONS[q][2](t) for q in qs for t in TYPES}
        joint = []
        for t in TYPES:
            for answers in itertools.product(*(A.QUESTIONS[q][1] for q in qs)):
                p = A.PRIOR[t]
                for q, a in zip(qs, answers):
                    p *= lik[q, t][a]
                if p > 0:
                    joint.append((t, answers, p))
        cls.qs, cls.joint = qs, joint

    def mass(self, history):
        """P(type and these answers) for each type, by adding up the joint."""
        idx = [(self.qs.index(q), a) for q, a in history]
        w = dict.fromkeys(TYPES, 0.0)
        for t, answers, p in self.joint:
            if all(answers[i] == a for i, a in idx):
                w[t] += p
        return w

    def test_joint_adds_to_one(self):
        self.assertAlmostEqual(sum(p for _, _, p in self.joint), 1.0, places=12)

    def test_beliefs_answer_chances_and_recommendations(self):
        rng = random.Random(2026)
        weights = [p for _, _, p in self.joint]
        for _ in range(60):
            # a history someone could give: one person's answers, some asked
            _, answers, _ = rng.choices(self.joint, weights)[0]
            asked = rng.sample(range(len(self.qs)), rng.randint(0, len(self.qs) - 1))
            history = frozenset((self.qs[i], answers[i]) for i in asked)
            w = self.mass(history)
            total = sum(w.values())
            belief = A.type_belief(history)
            for t in TYPES:
                self.assertAlmostEqual(belief[t], w[t] / total, delta=TOL)
            card_loss = {c: sum(w[t] / total * A.LOSS[t][c] for t in TYPES)
                         for c in A.CARD_NAMES}
            self.assertAlmostEqual(A.recommend(history)[1], min(card_loss.values()), delta=TOL)
            self.assertAlmostEqual(card_loss[A.recommend(history)[0]],
                                   min(card_loss.values()), delta=TOL)
            q = rng.choice([q for q in self.qs if q not in {q for q, _ in history}])
            for a, p in A.answer_probs(history, q).items():
                both = sum(self.mass(history | {(q, a)}).values())
                self.assertAlmostEqual(p, both / total, delta=TOL)


class PlannerAgainstScoring(unittest.TestCase):
    """The value the planner works out from its beliefs should equal the
    loss found by following its choices for each customer type."""

    def test_planner_values(self):
        cases = [  # (questions, horizon, column of score: at 5, at 8, average)
            (A.USEFUL, None, 2),
            (A.USEFUL + [A.PATIENCE_Q], None, 2),
            (A.USEFUL, A.SHORT, 0),
            (A.USEFUL, A.LONG, 1),
        ]
        for pool, horizon, column in cases:
            plan = A.make_planner(pool, horizon)
            scored = A.score(lambda p: plan.choose)[column]
            self.assertAlmostEqual(plan.value(ROOT_HISTORY, False), scored, delta=TOL)

    def test_fixed_list_of_questions_matches_bayes_risk(self):
        for qs in (A.USEFUL[:5], A.USEFUL[-5:], tuple(A.QUESTIONS)[3:8]):
            def choose(h, past_short, qs=qs):
                return qs[len(h)] if len(h) < len(qs) else None
            self.assertAlmostEqual(A.score(lambda p: choose)[0], A.bayes_risk(qs), delta=TOL)


class ExactAgainstSimulation(unittest.TestCase):
    """Exact expected losses against 100,000 simulated people per check.
    A gap of more than 4 standard errors fails."""

    N = 100_000

    def check(self, name, exact, simulated):
        mean, se = simulated
        self.assertLess(abs(mean - exact), 4 * se,
                        f"{name}: exact {exact:.3f}, simulated {mean:.3f} (se {se:.3f})")

    def test_plans(self):
        plans = {
            "50/50 plan": A.make_planner(A.USEFUL, None),
            "50/50 plan that may ask about patience": A.make_planner(A.USEFUL + [A.PATIENCE_Q], None),
        }
        for i, (name, plan) in enumerate(plans.items()):
            s5, l8, _ = A.score(lambda p: plan.choose)
            self.check(f"{name}, answers 5", s5, simulate(plan.choose, A.SHORT, self.N, 10 * i + 1))
            self.check(f"{name}, answers 8", l8, simulate(plan.choose, A.LONG, self.N, 10 * i + 2))

    def test_random_order(self):
        for i, pool in enumerate((A.USEFUL, list(A.QUESTIONS))):
            s5, l8, _ = A.random_order(pool)
            self.check(f"random {len(pool)}, answers 5", s5,
                       simulate_random_order(pool, A.SHORT, self.N, 100 + i))
            self.check(f"random {len(pool)}, answers 8", l8,
                       simulate_random_order(pool, A.LONG, self.N, 200 + i))


class TieRanges(unittest.TestCase):
    """Every way of breaking ties should land inside the reported range, and
    each end of the range should be reached by a real policy."""

    @classmethod
    def setUpClass(cls):
        cls.plan_long = A.make_planner(A.USEFUL, A.LONG)
        cls.cases = {
            "one step at a time": cached(A.greedy_ties(A.USEFUL)),
            "best plan for 8": cached(A.plan_ties(cls.plan_long)),
        }
        cls.ranges = {name: A.loss_range(tied) for name, tied in cls.cases.items()}

    def assert_inside(self, name, result):
        for (lo, hi), x in zip(self.ranges[name], result):
            self.assertGreaterEqual(x, lo - TOL, name)
            self.assertLessEqual(x, hi + TOL, name)

    def test_random_tie_breaking_stays_inside(self):
        for name, tied in self.cases.items():
            for seed in range(8):
                choose = random_tie_breaker(tied, seed)
                self.assert_inside(name, A.score(lambda p: choose))
        self.assert_inside("best plan for 8", A.score(lambda p: self.plan_long.choose))

    def test_each_end_is_reached(self):
        for name, tied in self.cases.items():
            (lo5, hi5), (lo8, hi8), (lo_avg, hi_avg) = self.ranges[name]
            for pick, ends in ((min, (lo5, lo8, lo_avg)), (max, (hi5, hi8, hi_avg))):
                policy = extreme_policy(tied, pick)
                got = (A.score(lambda p: policy(A.SHORT))[0],
                       A.score(lambda p: policy(A.LONG))[1],
                       A.score(lambda p: policy(None))[2])
                for x, end in zip(got, ends):
                    self.assertAlmostEqual(x, end, delta=TOL, msg=(name, pick.__name__))


class Determinism(unittest.TestCase):
    def test_results_do_not_depend_on_the_hash_seed(self):
        code = (
            "import adviser as A\n"
            "long_plan = A.make_planner(A.USEFUL, A.LONG)\n"
            "mixed = A.make_planner(A.USEFUL, None)\n"
            "for plan in (long_plan, mixed):\n"
            "    print(['%.9f' % x for x in A.score(lambda p: plan.choose)])\n"
            "    print(A.first_questions(plan))\n"
        )
        outputs = set()
        for seed in ("0", "1", "7"):
            env = dict(os.environ, PYTHONHASHSEED=seed)
            run = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env,
                                 capture_output=True, text=True, check=True)
            outputs.add(run.stdout)
        self.assertEqual(len(outputs), 1, outputs)


class ReadmeClaims(unittest.TestCase):
    """The README's results, checked against the code."""

    @classmethod
    def setUpClass(cls):
        cls.mixed = A.make_planner(A.USEFUL, None)
        cls.option = A.make_planner(A.USEFUL + [A.PATIENCE_Q], None)
        cls.short = A.make_planner(A.USEFUL, A.SHORT)
        cls.long = A.make_planner(A.USEFUL, A.LONG)

    def test_results_table_matches_the_printed_one(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            A.main()
        rows = [line for line in out.getvalue().splitlines() if line.startswith("|")]
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            readme = set(f.read().splitlines())
        self.assertEqual(len(rows), 17)  # the loss table and the best-card table
        for line in rows:
            self.assertIn(line, readme)

    def test_planning_for_the_mix_does_as_well_as_knowing_patience(self):
        mixed = A.score(lambda p: self.mixed.choose)
        oracle = A.score(lambda p: (self.short if p == A.SHORT else self.long).choose)
        option = A.score(lambda p: self.option.choose)
        for a, b, c in zip(mixed, oracle, option):
            self.assertAlmostEqual(a, b, delta=TOL)
            self.assertAlmostEqual(a, c, delta=TOL)

    def test_asking_about_patience_is_never_better_before_question_5(self):
        worse, tied, better = A.patience_check(A.USEFUL)
        self.assertEqual(worse + tied + better, histories_before(A.USEFUL, A.SHORT))
        self.assertEqual(better, 0)

    def test_opening_question_and_single_questions(self):
        self.assertEqual(self.mixed.choose(ROOT_HISTORY, False), "spend")
        self.assertAlmostEqual(A.bayes_risk(("spend",)), A.bayes_risk(()), delta=TOL)
        best_alone = min(A.bayes_risk((q,)) for q in A.USEFUL)
        self.assertAlmostEqual(A.bayes_risk(("months",)), best_alone, delta=TOL)
        self.assertAlmostEqual(A.bayes_risk(("size",)), best_alone, delta=TOL)
        self.assertEqual(f"{best_alone:.2f}", "40.50")

    def test_people_with_big_balances_lose_the_most(self):
        losses = {t: A.expected_loss(lambda p: self.mixed.choose, t, A.LONG) for t in TYPES}
        self.assertEqual(max(losses, key=losses.get), "H")
        self.assertEqual(f"{losses['H']:.0f}", "174")


if __name__ == "__main__":
    unittest.main()
