"""Checks for talk.py and experiments/what_if.py.

- Beliefs against multiplying out every answer by hand.
- The planner's expected loss against sending everyone through the plan.
- The best plan against every possible plan, for three questions.
- The planner against a second one written with numpy, at the base setting and
  at random ones.
- 60,000 simulated people against the exact numbers.
- Saying the best guess early never hurts, and planning never loses to a random order.
- README.md's results against the code, and paths/talks.csv against a replay.

Run from the repo folder: python -m unittest discover tests
"""

import contextlib
import csv
import io
import itertools
import os
import random
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "experiments"))

import talk as T  # noqa: E402

FEW = {k: T.QUESTIONS[k] for k in ("last", "savings", "why", "bills")}
OTHER = dict(questions=FEW, leave={"hurried": 0.2, "patient": 0.06},
             opening={"hurried": 0.05, "patient": 0.0}, kinds={"hurried": 0.3, "patient": 0.7})


class TalkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = T.Adviser()
        cls.value, cls.choices = cls.base.plan(as_you_go=True)

    def test_beliefs(self):
        ad, rng = self.base, random.Random(3)
        for _ in range(40):
            asked = rng.sample(ad.keys, rng.randint(1, 5))
            point = ()
            for q in asked:
                point = ad.after(point, q, rng.randrange(len(ad.questions[q].answers)))
            by_hand = {}
            for p in ad.people:
                x = ad.shares[p]
                for q, a in point:
                    x *= ad.questions[q].chances[p][a]
                by_hand[p] = x
            total = sum(by_hand.values())
            for p, x in ad.belief(point).items():
                self.assertAlmostEqual(x, by_hand[p] / total, places=12)

    def test_planner_against_sending_everyone_through(self):
        for ad in (T.Adviser(**OTHER), T.Adviser(questions=FEW)):
            for how, early in itertools.product(("best", "random", "random, all", "form"), (True, False)):
                value, choices = ad.plan(how, early, form=("bills", "why", "savings", "last"))
                self.assertAlmostEqual(value, ad.score(choices, early)[0], places=9, msg=how)
        self.assertAlmostEqual(self.value, self.base.score(self.choices, True)[0], places=9)

    def test_best_of_every_possible_plan(self):
        """List every plan that can be made from three yes-or-no questions."""
        three = {k: T.QUESTIONS[k] for k in ("full", "savings", "late")}
        ad = T.Adviser(questions=three)

        def plans(point):
            asked = {q for q, _ in point}
            yield {point: None}
            for q in three:
                if q not in asked:
                    for yes in plans(ad.after(point, q, 0)):
                        for no in plans(ad.after(point, q, 1)):
                            yield {point: q, **yes, **no}

        everything = list(plans(()))
        self.assertEqual(len(everything), 244)
        for early in (True, False):
            best = min(ad.score(plan, early)[0] for plan in everything)
            self.assertAlmostEqual(ad.plan(as_you_go=early)[0], best, places=9)

    def test_numpy_version(self):
        try:
            import numpy as np
            import what_if as W
        except ImportError:
            self.skipTest("needs numpy")
        points = W.Points()
        for how, early in (("best", True), ("best", False), ("random", True), ("random, all", False)):
            value, choices = (self.value, self.choices) if how == "best" and early else self.base.plan(how, early)
            other, pick, asked = W.solve(points, W.base_setting(), how, early)
            self.assertAlmostEqual(value, other, places=9, msg=how)
            if how == "best":
                self.assertEqual(choices[()], W.KEYS[pick[0]])
                self.assertAlmostEqual(self.base.score(choices, early)[3], asked, places=9)
        base = W.base_setting()["losses"]
        self.assertTrue(np.allclose(W.resize(base, np.ones(len(W.WHO))), base, atol=1e-9))
        rng = np.random.default_rng(5)
        s = W.random_setting(rng)
        ad = T.Adviser(
            questions={q: T.Question(T.QUESTIONS[q].wording, 1, T.QUESTIONS[q].answers,
                                     {p: tuple(s["chances"][i][:, j]) for j, p in enumerate(W.WHO)})
                       for i, q in enumerate(W.KEYS)},
            shares=dict(zip(W.WHO, s["shares"])),
            losses={p: dict(zip(W.SAY, row)) for p, row in zip(W.WHO, s["losses"])},
            opening=dict(zip(T.KINDS, s["opening"])), kinds=dict(zip(T.KINDS, s["kinds"])))
        ad.leaves = lambda kind, q, first=False: 1 - (1 - s["leave"][list(T.KINDS).index(kind), W.KEYS.index(q)]) * (
            1 - ad.opening[kind] * first)
        ad.cost = lambda q: s["cost"][W.KEYS.index(q)]
        self.assertAlmostEqual(ad.plan(as_you_go=True)[0], W.solve(points, s, as_you_go=True)[0], places=9)

    def test_simulated_people(self):
        ad = self.base
        loss, _, left, asked, _ = ad.score(self.choices, True)
        rows, last, count = T.simulate(ad, self.choices, 60_000, seed=11), {}, {}
        for number, person, kind, step, q, answer, guess, cost in rows:
            last[number] = (cost, answer is None)
            count[number] = count.get(number, 0) + (answer is not None)
        spent = {}
        for number, _, _, _, q, answer, _, _ in rows:
            spent[number] = spent.get(number, 0) + (ad.cost(q) if answer is not None else 0)

        def close(xs, exact):
            m = sum(xs) / len(xs)
            se = (sum((x - m) ** 2 for x in xs) / (len(xs) - 1) / len(xs)) ** 0.5
            self.assertLess(abs(m - exact), 4 * se)

        close([last[n][0] + spent[n] for n in last], loss)
        close([float(last[n][1]) for n in last], left)
        close([float(c) for c in count.values()], asked)

    def test_orderings(self):
        ad = T.Adviser(**OTHER)
        loss = {(how, early): ad.plan(how, early)[0] for how in ("best", "random", "random, all") for early in (True, False)}
        for how in ("best", "random", "random, all"):
            self.assertLessEqual(loss[how, True], loss[how, False] + 1e-9)
        for early in (True, False):
            self.assertLessEqual(loss["best", early], loss["random", early] + 1e-9)
            self.assertLessEqual(loss["random", early], loss["random, all", early] + 1e-9)

    def test_early_advice_wins_even_if_people_leave_four_times_as_fast(self):
        rushed = T.Adviser(leave={k: 4 * x for k, x in T.LEAVE.items()},
                           opening={k: 4 * x for k, x in T.OPENING.items()})
        early, late = rushed.plan(as_you_go=True)[0], self.base.plan()[0]
        self.assertEqual((f"{early:.0f}", f"{late:.0f}"), ("97", "107"))

    def test_nobody_leaving_makes_the_order_matter_less(self):
        """With free questions and nobody leaving, any order that asks everything ends the same."""
        ad = T.Adviser(questions=FEW, leave={"hurried": 0, "patient": 0}, opening={"hurried": 0, "patient": 0})
        ad.cost = lambda q: 0.0
        ends = [ad.plan("form", False, form=order)[0] for order in itertools.permutations(FEW)]
        self.assertLess(max(ends) - min(ends), 1e-9)
        self.assertAlmostEqual(ad.plan()[0], ends[0], places=9)

    def test_readme_results(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            T.results(self.base)
        rows = [line for line in out.getvalue().splitlines() if line.startswith("| ") and "$" in line]
        self.assertEqual(len(rows), 7)
        for row in rows:
            self.assertIn(row, readme)

    def test_random_settings_change_what_they_say(self):
        import numpy as np
        import what_if as W
        losses = W.base_setting()["losses"]
        one = np.ones(len(W.WHO))
        np.testing.assert_allclose(W.resize(losses, one), losses, atol=1e-9)
        twice = W.resize(losses, 2 * one, hour=2 * W.EFFORT)
        np.testing.assert_allclose(twice, 2 * losses, atol=1e-9)
        np.testing.assert_allclose(W.resize(losses, one, follow=0.0), 0 * losses, atol=1e-9)
        half = W.resize(losses, one, hour=0.0, follow=0.5)
        free = W.resize(losses, one, hour=0.0)
        np.testing.assert_allclose(half[:, 0], free[:, 0] / 2, atol=1e-9)
        rng = np.random.default_rng(1)
        some = [W.random_setting(rng) for _ in range(300)]
        easy = np.array([s["leave"][:, W.KEYS.index("last")] for s in some])
        self.assertTrue(((easy > [0.04, 0.01]) & (easy < [0.17, 0.04])).all())
        self.assertGreater(easy[:, 0].max(), 0.15)
        self.assertTrue(all(0.25 <= s["kinds"][0] <= 0.75 for s in some))
        size = np.array([s["losses"][3, 0] for s in some])
        self.assertGreater(size.max() / size.min(), 5)
        np.testing.assert_allclose(W.sooner(some[0], 3)["opening"], np.minimum(1, 3 * some[0]["opening"]))

    def test_pay_in_full_for_people_who_can(self):
        import what_if as W
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            W.pay_in_full()
        self.assertIn('One tip: $105 ("autopay the full bill")', out.getvalue())
        self.assertIn("Plans, best guess as it goes: $58", out.getvalue())

    def test_messier_people(self):
        import messier
        for crowd in (messier.two_mistakes(0), messier.shaded(0)):
            self.assertAlmostEqual(crowd.meet(self.base, self.choices)[0], self.value, places=6)
        for crowd, loss in ((messier.two_mistakes(0.5), "85"), (messier.two_mistakes(1), "104"),
                            (messier.shaded(0.26), "81"), (messier.shaded(1), "123")):
            self.assertAlmostEqual(sum(crowd.shares.values()), 1)
            self.assertEqual(f"{crowd.meet(self.base, self.choices)[0]:.0f}", loss)

    def test_who_ends_with_the_right_fix(self):
        by = self.base.follow(self.choices, True)
        right = {p: round(100 * sum(self.base.kinds[k] * by[p, k][1] for k in self.base.kinds)) for p in self.base.people}
        self.assertEqual(right, {"A": 69, "B": 55, "C": 45, "D": 89, "E": 69, "F": 0, "G": 53, "H": 63, "I": 25})

    def test_readme_talks(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        ad = self.base
        for person in ("D", "H"):
            steps, advice = T.typical_talk(ad, self.choices, person)
            for q, a, _ in steps:
                self.assertIn(ad.questions[q].wording, readme)
                self.assertIn(ad.questions[q].answers[a], readme)
            self.assertIn(T.SAY[advice], readme)

    def test_saved_talks(self):
        ad = self.base
        with open(os.path.join(ROOT, "paths", "talks.csv"), encoding="utf-8", newline="") as f:
            saved = list(csv.reader(f))[1:]
        fresh = [[str(n), p, kind, str(step), q, answer or "(left)", guess, str(int(guess == T.BEST[p])), f"{loss:.2f}"]
                 for n, p, kind, step, q, answer, guess, loss in T.simulate(ad, self.choices)]
        self.assertEqual(saved, fresh)
        points, gone = {}, set()
        for n, _, _, step, q, answer, guess, _, _ in saved:
            point = points.get(n, ())
            self.assertNotIn(n, gone)
            self.assertEqual(self.choices[point], q)
            self.assertEqual(int(step), len(point) + 1)
            if answer == "(left)":
                gone.add(n)
            else:
                point = points[n] = ad.after(point, q, ad.questions[q].answers.index(answer))
            self.assertEqual(ad.recommend(point), guess)
        for n, point in points.items():
            if n not in gone:
                self.assertIsNone(self.choices[point])


if __name__ == "__main__":
    unittest.main()
