"""Checks for experiments/follow_through.py and would_you.py.

- Both loss tables against mistakes.py, family by family.
- A backup that always, or never, gets done.
- The path at the published rates against made-up people, one at a time.
- README.md's table against the script.
- If nobody would use their emergency money, the plan is the one from real_families.py.
- Saying what to do either way against doing what fits each kind of family.

Run from the repo folder: python -m unittest discover tests     (needs numpy)
"""

import os
import sys
import unittest
from functools import cache

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "experiments")]

import follow_through as F  # noqa: E402
import real_families as R  # noqa: E402
import would_you as Y  # noqa: E402
from leaving import chance  # noqa: E402
from mistakes import ADVICE, EFFORT, yearly_cost  # noqa: E402
from talk import KINDS, QUESTION_COST, WITH_ALSO  # noqa: E402

SOME = range(0, len(R.ROWS), 25)
README = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()


@cache
def as_it_is():
    """The path as it is, scored at the published rates."""
    return F.advised(F.followed(F.PUBLISHED), R.LOSS)


def cost(person, advice):
    return yearly_cost(person, advice, advice in WITH_ALSO)


class FollowThroughTests(unittest.TestCase):
    def test_table(self):
        self.assertTrue((F.followed({}) == R.LOSS).all())
        table = F.followed(F.PUBLISHED)
        for i in SOME:
            p = R.PEOPLE[i]
            least = min(yearly_cost(p, a) for a in ADVICE)
            for a in ADVICE:
                done = F.PUBLISHED.get(a, 1)
                self.assertAlmostEqual(table[i][F.COLUMN[a]], done * cost(p, a) + (1 - done) * cost(p, "separate") - least, places=6)

    def test_backup(self):
        never, names = F.with_backup(F.PUBLISHED, 0)
        always, _ = F.with_backup(dict.fromkeys(F.PUBLISHED, 0), 1)
        self.assertEqual(never.shape, (len(R.ROWS), len(names)))
        for k, name in enumerate(names):
            if ", then " in name:
                a, b = name.split(", then ")
                extra = never[:, k] - never[:, F.COLUMN[a]]
                self.assertTrue(np.allclose(extra, (1 - F.PUBLISHED[a]) * EFFORT), name)
                if b not in F.PUBLISHED:
                    self.assertTrue(np.allclose(always[:, k], R.LOSS[:, F.COLUMN[b]] + EFFORT), name)

    def test_against_made_up_people(self):
        exact, talks = as_it_is()
        rng, n = np.random.default_rng(8), 60_000
        kinds, total = list(KINDS), 0.0
        for i, hurried, luck in zip(rng.choice(len(R.ROWS), n, p=R.WEIGHT), rng.random(n), rng.random(n)):
            kind, asked = kinds[0] if hurried < KINDS[kinds[0]] else kinds[1], 0
            for step, (question, effort, advice) in enumerate(talks[i]):
                if question is None or rng.random() < chance(kind, step == 0, effort):
                    break
                asked += effort
            name = R.NAMES[advice]
            total += asked * QUESTION_COST + R.LOSS[i][F.COLUMN[name if luck < F.PUBLISHED.get(name, 1) else "separate"]]
        self.assertAlmostEqual(total / n, exact, delta=exact * .04)

    def test_readme_table(self):
        rows, talks = {}, as_it_is()[1]
        for loss in (R.LOSS, F.followed(F.PUBLISHED)):
            tip = {}
            for g in range(R.GROUPS):
                tip.update(R.one_tip(np.flatnonzero(R.GROUP != g), np.flatnonzero(R.GROUP == g), loss))
            none, floor = R.ends(loss)
            for name, x in (("No adviser", none), ("The best single tip for everyone", R.average(tip, loss)),
                            ("The question path", R.average(talks, loss)), ("An adviser that knows everything", floor)):
                rows.setdefault(name, []).append(f"${x:,.0f}".replace("$-", "-$"))
        for name, cells in rows.items():
            self.assertTrue(f"| {name} | {' | '.join(cells)} |" in README, (name, cells))

    def test_help_with_the_form(self):
        path = F.advised(R.LOSS)[1]
        lost = [R.average(path, F.followed({**F.PUBLISHED, "lower_rate": .87 * share})) for share in (.3, .6)]
        self.assertIn(f"if only 30% of people apply for the cheaper card, the path loses ${lost[0]:,.0f}. If help with the form gets that to 60%, it's ${lost[1]:,.0f}.", README)


class WouldYouTests(unittest.TestCase):
    def test_table(self):
        n = len(R.ROWS)
        for i in SOME:
            for row, p in ((i, R.PEOPLE[i]), (i + n, Y.WOULD[i])):
                least = min(yearly_cost(p, a) for a in ADVICE)
                for k, a in enumerate(R.NAMES):
                    self.assertAlmostEqual(Y.LOSS[row][k], cost(p, a) - least, places=6)
                    use = row >= n and p.extra_savings > 0
                    self.assertAlmostEqual(Y.EITHER[row][k], cost(p, "savings" if use else a) - least, places=6)

    def test_nobody_would(self):
        train = np.flatnonzero(R.GROUP != 0)
        tree = Y.plan("can't ask", 0, train)[0]
        same = R.chat(train, R.OTHERS[:200])[0]
        for i, talk in same.items():
            self.assertEqual([q for q, *_ in tree.talk(lambda q: int(Y.ASKS[q][1][i]))], [q for q, *_ in talk])


if __name__ == "__main__":
    unittest.main()
