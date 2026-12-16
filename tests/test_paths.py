"""Checks for the share of people who get their best card, and for paths.py.

Each number is found two ways:
- the exact share for a fixed list of questions, worked out answer by answer
  and by following the list as a policy,
- the same against brute force over every combination of answers to the
  9 useful questions,
- exact shares and losses against 100,000 made-up people asked both ways,
- the saved files against the code that writes them, and every saved path
  replayed through the adviser one answer at a time.

Run from the repo folder: python -m unittest discover tests
"""

import csv
import itertools
import os
import random
import sys
import unittest
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import adviser as A  # noqa: E402
import paths as P  # noqa: E402

TOL = 1e-9


def read(name):
    with open(os.path.join(P.FOLDER, name), newline="", encoding="utf-8") as f:
        return [list(r) for r in csv.reader(f)]


class RightShareTwoWays(unittest.TestCase):
    def test_each_type_has_one_best_card(self):
        for t in A.TYPES:
            zero = [c for c in A.CARD_NAMES if A.LOSS[t][c] < TOL]
            self.assertEqual(zero, [A.BEST[t]], t)

    def test_asking_nothing(self):
        card = A.recommend(frozenset())[0]
        want = sum(A.PRIOR[t] for t in A.TYPES if A.BEST[t] == card)
        self.assertAlmostEqual(A.right_share_set(()), want, delta=TOL)
        self.assertEqual((card, f"{want:.1%}"), ("Flat 2% back", "63.0%"))

    def test_fixed_lists_as_policies(self):
        lists = (A.USEFUL[:5], A.USEFUL[-5:], tuple(A.QUESTIONS)[3:8], tuple(A.QUESTIONS)[7:12])
        for qs in lists:
            def choose(h, past_short, qs=qs):
                return qs[len(h)] if len(h) < len(qs) else None
            self.assertAlmostEqual(A.right_share(lambda p: choose)[0], A.right_share_set(qs),
                                   delta=TOL, msg=qs)

    def test_against_brute_force(self):
        qs = A.USEFUL
        joint = []
        for t in A.TYPES:
            for answers in itertools.product(*(A.QUESTIONS[q][1] for q in qs)):
                p = A.PRIOR[t]
                for q, a in zip(qs, answers):
                    p *= A.QUESTIONS[q][2](t)[a]
                if p > 0:
                    joint.append((t, answers, p))
        self.assertAlmostEqual(sum(p for _, _, p in joint), 1.0, places=12)
        rng = random.Random(15)
        subsets = [()] + [tuple(rng.sample(qs, k)) for k in range(1, len(qs) + 1) for _ in range(3)]
        for subset in subsets:
            idx = [qs.index(q) for q in subset]
            mass = sum(p for t, answers, p in joint
                       if A.recommend(frozenset((qs[i], answers[i]) for i in idx))[0] == A.BEST[t])
            self.assertAlmostEqual(A.right_share_set(subset), mass, delta=TOL, msg=subset)


class ExactAgainstSimulation(unittest.TestCase):
    """100,000 made-up people asked both ways. A gap of more than 4
    standard errors fails."""

    N = 100_000

    @classmethod
    def setUpClass(cls):
        cls.people = P.make_people(cls.N, seed=99)
        cls.results = P.run(cls.people)
        plan = A.make_planner(A.USEFUL, None)
        cls.loss = {"random_order": A.random_order(A.USEFUL),
                    "adviser_plan": A.score(lambda p: plan.choose)}
        cls.right = {"random_order": A.random_order_right(A.USEFUL),
                     "adviser_plan": A.right_share(lambda p: plan.choose)}

    def near(self, name, xs, exact):
        mean, se = P.mean_se(xs)
        # max() lets an answer that can never be given (share 0, se 0) pass
        self.assertLessEqual(abs(mean - exact), max(4 * se, TOL),
                             f"{name}: exact {exact:.4f}, simulated {mean:.4f} (se {se:.4f})")

    def test_the_people_follow_the_model(self):
        counts = Counter(p.type for p in self.people)
        for t in A.TYPES:
            self.near(f"share of {t}", [1.0 if p.type == t else 0.0 for p in self.people], A.PRIOR[t])
        self.assertEqual(sum(counts.values()), self.N)
        self.near("answers 8", [1.0 if p.patience == A.LONG else 0.0 for p in self.people], A.P_LONG)
        for q in ("months", "broad"):
            for t in ("E", "H"):
                mine = [p for p in self.people if p.type == t]
                for a, prob in A.LIK[q][t].items():
                    self.near(f"{q}={a} for {t}", [1.0 if p.answers[q] == a else 0.0 for p in mine], prob)

    def test_shares_and_losses(self):
        for policy in P.POLICIES:
            for col, patience in enumerate((A.SHORT, A.LONG)):
                out = [P.loss_and_right(person, card) for person, _, card in self.results[policy]
                       if person.patience == patience]
                self.near(f"{policy} loss at {patience}", [x[0] for x in out], self.loss[policy][col])
                self.near(f"{policy} best card at {patience}", [x[1] for x in out],
                          self.right[policy][col])

    def test_same_people_compared(self):
        gaps = [A.LOSS[p.type][c1] - A.LOSS[q.type][c2]
                for (p, _, c1), (q, _, c2) in zip(self.results["random_order"],
                                                   self.results["adviser_plan"])]
        exact = self.loss["random_order"][2] - self.loss["adviser_plan"][2]
        self.near("random order minus the plan", gaps, exact)


class SavedFiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.people = {str(p.id): p for p in P.make_people()}
        cls.saved_people = read("people.csv")
        cls.saved_questions = read("questions.csv")

    def test_files_match_the_code(self):
        people_rows, question_rows = P.rows(P.run(P.make_people()))
        self.assertEqual(self.saved_people, [list(P.PEOPLE_COLUMNS)] + [list(r) for r in people_rows])
        self.assertEqual(self.saved_questions,
                         [list(P.QUESTION_COLUMNS)] + [list(r) for r in question_rows])

    def test_every_path_replays(self):
        plan = A.make_planner(A.USEFUL, None)
        steps = defaultdict(list)
        for row in self.saved_questions[1:]:
            steps[row[0], row[1]].append(row[2:])
        seen = defaultdict(set)
        for policy, pid, t, patience, answered, card, best, right, loss in self.saved_people[1:]:
            person = self.people[pid]
            seen[pid].add((t, patience))
            self.assertEqual((t, int(patience)), (person.type, person.patience))
            path = steps[policy, pid]
            self.assertEqual(int(answered), len(path))
            self.assertEqual(len(path), person.patience)
            h = frozenset()
            for k, (step, q, a, p8, stop_card, stop_loss) in enumerate(path, 1):
                self.assertEqual(int(step), k)
                if policy == "adviser_plan":
                    self.assertEqual(q, plan.choose(h, len(h) >= A.SHORT))
                else:
                    self.assertEqual(q, person.order[k - 1])
                self.assertEqual(a, person.answers[q])
                self.assertEqual(float(p8), 0.5 if k <= A.SHORT else 1.0)
                h = h | {(q, a)}
                self.assertEqual(stop_card, A.recommend(h)[0])
                self.assertAlmostEqual(float(stop_loss), A.recommend(h)[1], delta=0.005)
            self.assertEqual(card, A.recommend(h)[0])
            self.assertEqual(best, A.BEST[t])
            self.assertEqual(right, "1" if card == best else "0")
            self.assertAlmostEqual(float(loss), A.LOSS[t][card], delta=0.005)
        self.assertEqual(len(seen), P.N)
        self.assertTrue(all(len(v) == 1 for v in seen.values()))  # same person both ways

    def test_readme_numbers(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        results = P.run(P.make_people())
        out = {policy: [P.loss_and_right(person, card)[0] for person, _, card in runs]
               for policy, runs in results.items()}
        plan, plan_se = P.mean_se(out["adviser_plan"])
        rand, rand_se = P.mean_se(out["random_order"])
        gap, gap_se = P.mean_se([a - b for a, b in zip(out["random_order"], out["adviser_plan"])])
        exact_plan = A.score(lambda p: A.make_planner(A.USEFUL, None).choose)[2]
        exact_gap = A.random_order(A.USEFUL)[2] - exact_plan
        for text in (f"${plan:.2f} ± ${plan_se:.2f}", f"${rand:.2f} ± ${rand_se:.2f}",
                     f"${gap:.2f} ± ${gap_se:.2f}", f"exact ${exact_gap:.2f}",
                     f"{abs(gap - exact_gap) / gap_se:.1f} standard errors low"):
            self.assertIn(text, readme)
        self.assertEqual({steps[0][0] for _, steps, _ in results["adviser_plan"]}, {"spend"})
        second = Counter(steps[1][0] for _, steps, _ in results["adviser_plan"])
        self.assertEqual(set(second), {"months", "broad"})
        self.assertIn(f"months with a balance ({second['months']} of the 1,000) "
                      f"or the broad question ({second['broad']})", readme)


if __name__ == "__main__":
    unittest.main()
