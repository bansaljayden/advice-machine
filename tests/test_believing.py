"""Checks for experiments/believing.py, where people act on advice slowly.

- The planner against trying every plan on small made-up problems.
- If everyone always acts, every number is the one from Part 2 or Part 3.
- Both advisers against 60,000 people walking through the talk one at a time.
- The counts from the chats, worked out again from the saved files.

Run from the repo folder: python -m unittest discover tests     (needs numpy)
"""

import csv
import os
import sys
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "experiments")]

import assistants as A  # noqa: E402
import believing as V  # noqa: E402
import both_ways as B  # noqa: E402
import real_families as R  # noqa: E402
from leaving import OURS, chance  # noqa: E402
from talk import KINDS, QUESTION_COST, losses_with_also  # noqa: E402

SLOW = ([.1, .4, .6, .8], None), ([.1, .4, .6, .8], .95)


def try_everything(act, asks, loss, weight, rows, stay, asked):
    each, end = act
    k = len(asked)
    now, last = each[min(k, 3)], end if end and k else each[min(k, 3)]
    sums, total = weight[rows] @ loss[rows], sum(stay.values())
    advice, nothing = sums.min(), sums[V.NOTHING]
    best = (last * advice + (1 - last) * nothing) * total
    for q, (effort, answers) in enumerate(asks):
        if q in asked:
            continue
        after = {kind: s * (1 - chance(kind, not asked, effort)) for kind, s in stay.items()}
        left = sum(after.values())
        v = (now * advice + (1 - now) * nothing) * (total - left) + QUESTION_COST * effort * weight[rows].sum() * left
        v += sum(try_everything(act, asks, loss, weight, rows[answers[rows] == a], after, asked | {q}) for a in set(answers[rows]))
        best = min(best, v)
    return best


class BelievingTests(unittest.TestCase):
    def test_planner_against_trying_everything(self):
        rng = np.random.default_rng(8)
        for act in SLOW:
            for _ in range(15):
                n = 12
                asks = [(e, rng.integers(0, k, n)) for e, k in ((1, 2), (1.5, 3), (2.5, 2), (1, 2))]
                loss, weight = rng.exponential(300, (n, len(R.NAMES))), rng.dirichlet(np.ones(n))
                tree = V.Slowly(act, asks, loss, weight, 1)
                self.assertAlmostEqual(tree.points[frozenset()][0] + weight @ loss.min(1),
                                       try_everything(act, asks, loss, weight, np.arange(n), dict(KINDS), frozenset()), places=6)

    def test_people_who_always_act(self):
        path = R.everyone()[0]["Built from families, chat only"]
        said = {i: [(effort, advice) for _, effort, advice in t] for i, t in path.items()}
        self.assertAlmostEqual(V.average(said), sum(R.WEIGHT[i] * R.lose(i, t)[0] for i, t in path.items()), places=6)
        for losses, as_you_go in ((None, True), (None, False), (losses_with_also(), True)):
            choices = OURS.plan("best", as_you_go)[1]
            self.assertAlmostEqual(V.ten_people(as_you_go=as_you_go, losses=losses), OURS.score(choices, as_you_go, losses)[0], places=6)

    def test_families_one_at_a_time(self):
        rng = np.random.default_rng(3)
        talks = {i: [(effort, advice) for effort, advice, _ in t] for i, t in B.everyone()[list(B.WAYS)[0]].items()}
        people, kinds = rng.choice(len(R.ROWS), size=60000, p=R.WEIGHT), rng.choice(list(KINDS), size=60000, p=list(KINDS.values()))
        for act in SLOW:
            x = []
            for i, kind in zip(people, kinds):
                paid = 0
                for k, (effort, advice) in enumerate(talks[i]):
                    if effort is None or rng.random() < chance(kind, not k, effort):
                        break
                    paid += QUESTION_COST * effort
                does = act[1] if effort is None and act[1] and k else act[0][min(k, 3)]
                x.append(paid + R.LOSS[i][advice if rng.random() < does else V.NOTHING])
            self.assertLess(abs(np.mean(x) - V.average(talks, act)), 4 * np.std(x) / len(x) ** .5)

    def test_ten_people_one_at_a_time(self):
        rng = np.random.default_rng(4)
        choices = OURS.plan("best", True)[1]
        who, kinds = rng.choice(OURS.people, size=60000, p=[OURS.shares[p] for p in OURS.people]), rng.choice(list(KINDS), size=60000, p=list(KINDS.values()))
        x = []
        for p, kind in zip(who, kinds):
            point, paid = (), 0
            while (q := choices[point]) is not None and rng.random() >= OURS.leaves(kind, q, not point):
                paid += OURS.cost(q)
                point = OURS.after(point, q, int(rng.choice(len(OURS.questions[q].answers), p=OURS.questions[q].chances[p])))
            does = SLOW[0][0][min(len(point), 3)]
            x.append(paid + OURS.losses[p][OURS.recommend(point) if rng.random() < does else "nothing"])
        self.assertLess(abs(np.mean(x) - V.ten_people(SLOW[0])), 4 * np.std(x) / len(x) ** .5)

    def test_planning_for_it_helps(self):
        talks = {i: [(effort, advice) for effort, advice, _ in t] for i, t in B.everyone()[list(B.WAYS)[0]].items()}
        act = V.chances("path")
        self.assertLess(V.average(V.planned(act), act), V.average(talks, act) - 40)

    def test_readme(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            words = f.read()
        talks = {i: [(effort, advice) for effort, advice, _ in t] for i, t in B.everyone()[list(B.WAYS)[0]].items()}
        slow, kinder = V.chances("path"), V.chances("path", True)
        path = [V.average(talks, act) for act in (kinder, slow, V.ALWAYS)]
        self.assertIn(f"the path loses ${path[0]:,.0f} to ${path[1]:,.0f} a year instead of ${path[2]:,.0f} (`experiments/believing.py`)", words)
        self.assertIn(f"nearly worthless: ${V.average(V.one_tip(), slow):,.0f}, when", words)
        ten = [[V.ten_people(act, as_you_go) for act in (kinder, slow)] for as_you_go in (True, False)]
        self.assertIn(f"the best adviser loses ${ten[0][0]:.0f} to ${ten[0][1]:.0f}, waiting loses ${ten[1][0]:.0f} to ${ten[1][1]:.0f}, "
                      f"and one tip for everyone loses ${V.ten_tip(slow):.0f}.", words)
        rows = V.first_messages("record", A.FIRST)
        does = [(n, pick) for n, tips, pick in rows if pick in tips]
        self.assertIn(f"in {len(does)} of {len(rows)} chats, and that's right for the family in {sum(V.right(*x) for x in does)}.", words)
        offered, picked, right = V.by_tip(rows)["autopay"]
        self.assertIn(f"in {picked} of the {offered} chats that offer them, and that's right in {right}.", words)

    def test_counts_from_the_chats(self):
        with open(os.path.join(ROOT, "evidence", "assistants", "family_stops.csv"), encoding="utf-8") as f:
            first = {r["talk"]: r["pick"] for r in csv.DictReader(f) if r["message"] == "1"}
        for version, only in (("path", True), ("sums", True), ("record", False)):
            count = {}
            for name, rows in A.grades("families")[0].items():
                if name.split(".")[1] == version and name in first:
                    said = {"clear": "savings", "hardship": "counselor"}
                    tips = {said.get(x, x) for x in rows[0]["said"]} - {"none", "nothing"}
                    for tip in tips if not only or len(tips) == 1 else ():
                        chats, does = count.get(tip, (0, 0))
                        count[tip] = chats + 1, does + (said.get(first[name], first[name]) == tip)
            self.assertEqual({tip: x[:2] for tip, x in V.by_tip(V.first_messages(version), only).items()}, count, version)

    def test_the_bigger_model(self):
        rows = A.grades("families")[0]
        read = A.stops("1b")
        want = {t: len(x) for t, x in rows.items() if t.split(".")[3] in ("1a", "1b") and t.split(".")[1] in ("path", "plain", "record")}
        self.assertEqual({t: sum(map(bool, x)) for t, x in read.items()}, want)
        act = A.acting("path", "1b")
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            self.assertIn(f"it's just as slow: {act[1][2] / act[1][0]:.0%} after the first message, {act[5][2] / act[5][0]:.0%} after the fifth", f.read())


if __name__ == "__main__":
    unittest.main()
