import os
import random
import sys
import unittest
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
import correct as C  # noqa: E402
from mistakes import ADVICE, BEST, PEOPLE, loss_table  # noqa: E402
from talk import QUESTIONS, Adviser  # noqa: E402

FEW = {q: QUESTIONS[q] for q in ("last", "why", "savings")}


def groups(check):
    a = C.Corrector(check=check)
    return C.with_and_without(a, a.plan(as_you_go=True)[1])


class CorrectTests(unittest.TestCase):
    def test_same_as_before_without_the_step(self):
        before = Adviser(FEW).plan(as_you_go=True)
        after = C.Corrector(0, check=False, questions=FEW).plan(as_you_go=True)
        self.assertAlmostEqual(before[0], after[0])
        self.assertEqual(before[1], after[1])

    def test_never_worse(self):
        for reason in (0, .25, .5):
            for yes in C.YES.values():
                never, asks = (C.Corrector(reason, yes, c, questions=FEW).plan(as_you_go=True)[0] for c in (False, True))
                self.assertLessEqual(asks, never + 1e-9)

    def test_a_reason_by_hand(self):
        """Savings are off the table, so the lower rate is the best that's left."""
        usual, keeps = loss_table()["D"], C.with_a_reason()["D"]
        self.assertAlmostEqual(keeps["lower_rate"], 0)
        self.assertAlmostEqual(keeps["nothing"], usual["nothing"] - usual["lower_rate"])
        self.assertAlmostEqual(keeps["savings"], keeps["nothing"])
        for p, row in C.with_a_reason().items():
            self.assertAlmostEqual(min(row.values()), 0, msg=p)

    def test_the_step_by_hand(self):
        """No questions at all: the exact value against a sum over everyone."""
        a = C.Corrector(questions={})
        w, stay = a.weights(()), list(a.kinds.values())
        here, fix = a._best_advice(w)
        got, checks = a.close(w, stay, here)
        after_no = {}
        for other in ADVICE:
            if other != fix:
                after_no[other] = sum(PEOPLE[p].share * share * (1 - a.says_yes(p, r, fix)) * table[p][other]
                                      for p in PEOPLE for r, share, table in ((False, 1 - a.reason[p], a.habit), (True, a.reason[p], a.keeps)))
        yes = sum(PEOPLE[p].share * share * a.says_yes(p, r, fix) * table[p][fix]
                  for p in PEOPLE for r, share, table in ((False, 1 - a.reason[p], a.habit), (True, a.reason[p], a.keeps)))
        leave = sum(a.kinds[k] * a.leave[k] for k in a.kinds)
        asked = leave * here + (1 - leave) * (C.EFFORT + yes + min(after_no.values()))
        self.assertAlmostEqual(got, min(here, asked))
        self.assertEqual(checks, asked < here)

    def test_against_made_up_people(self):
        a = C.Corrector(questions=FEW)
        exact, choices = a.plan(as_you_go=True)
        met = C.simulate(a, choices, 60_000, seed=5)
        mean = sum(m[2] for m in met) / len(met)
        error = (sum((m[2] - mean) ** 2 for m in met) / len(met) ** 2) ** .5
        self.assertLess(abs(mean - exact), 4 * error)

    def test_groups_add_up(self):
        """Each group's exact loss, weighted by its share, is the whole loss."""
        for check in (False, True):
            a = C.Corrector(check=check, questions=FEW)
            exact, choices = a.plan(as_you_go=True)
            total = sum(a.shares[p] * (a.reason[p] if r else 1 - a.reason[p]) * x for (p, r), x in C.by_group(a, choices).items())
            self.assertAlmostEqual(total, exact)

    def test_use_savings(self):
        self.assertEqual(C.use_savings(9000, 4000, .2, 0, 6000), (3000, 600))
        self.assertEqual(C.use_savings(9000, 2000, .2, 0, 6000), (2000, 400))
        self.assertEqual(C.use_savings(5000, 2000, .2, 0, 6000), (0, 0))
        self.assertEqual(C.use_savings(6200, 2000, .2, 0, 6000), (0, 0))
        rng = random.Random(3)
        for _ in range(500):
            has, owed, least = (rng.uniform(0, 20000) for _ in range(3))
            move, _ = C.use_savings(has, owed, .2, .01, least)
            self.assertTrue(move == 0 or has - move >= least - 1e-6 and move <= owed)

    def test_readme(self):
        settings = [(0, "small", False), (.25, "small", False), (.25, "small", True)]
        with ProcessPoolExecutor(3) as pool:
            start, never, asks = pool.map(C.lost, settings)
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            words = f.read()
        self.assertIn(f"loses ${C.nothing(0):.0f} a year, and with these steps ${start:.0f}.", words)
        self.assertIn(f"it takes the loss from ${never:.0f} to ${asks:.0f}.", words)
        with ProcessPoolExecutor(2) as pool:
            (reason0, mistake0), (reason1, mistake1) = pool.map(groups, (False, True))
        self.assertIn(f"The people with a reason lose ${reason1:.0f} and not ${reason0:.0f}.", words)
        self.assertIn(f"Someone making a mistake loses about ${mistake1 - mistake0:.0f} more", words)

    def test_everyone_with_a_mistake_can_have_a_reason(self):
        a = C.Corrector()
        self.assertEqual({p for p, r in a.reason.items() if r == 0}, {p for p in BEST if BEST[p] == "nothing"})


if __name__ == "__main__":
    unittest.main()
