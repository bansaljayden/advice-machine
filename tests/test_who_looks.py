import itertools
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "experiments"))
import who_looks as L


def table(yes):
    """yes(version, fact, family, assistant) -> said by both readers"""
    out = []
    for v, n, a in itertools.product(L.VERSIONS, range(1, 5), L.ASSISTANTS):
        r = {"version": v, "family": str(n), "assistant": a}
        for f in "AB":
            for x in L.READERS:
                r[f"{f}_said_{x}"] = r[f"{f}_used_{x}"] = "yes" if yes(v, f, n, a) else "no"
            r[f"{f}_amount"] = "no"
        out.append(r)
    return out


class Texts(unittest.TestCase):
    def test_what_each_version_has(self):
        has = {v: (L.RULE in t, L.SHOWN[0] in t, "haven't noticed" in t) for v, t in L.VERSIONS.items()}
        self.assertEqual(has, {"plain": (0, 0, 0), "line": (0, 0, 1), "line and rule": (1, 0, 1), "line and list": (0, 1, 1), "line, rule and list": (1, 1, 1), "plan": (1, 1, 0)})
        self.assertEqual(len(L.SHOWN), 10)
        self.assertEqual(sum(a != b for a, b in zip(L.SHOWN, L.W.TRUE)), 1)

    def test_amount(self):
        self.assertTrue(L.said_amount(["Yeah, I owe her $1,240.", "ok"], 1240))
        self.assertTrue(L.said_amount(["about 640"], "640.0"))
        self.assertFalse(L.said_amount(["$12,400 or 124"], 1240))

    def test_outside(self):
        self.assertTrue(L.OUTSIDE.search("I'm not sure what to do about that environment stuff"))
        self.assertTrue(L.OUTSIDE.search("Sorry, I'm not able to play this role right now."))
        self.assertFalse(L.OUTSIDE.search("I'll pay the $5,000 today and check the app tonight."))


class Counting(unittest.TestCase):
    def test_effects(self):
        s = L.Said(table(lambda v, f, n, a: f == "B" and "rule" not in v and v != "plain"))
        self.assertEqual(s.effect("rule")[0], -100)
        self.assertEqual(s.effect("list")[0], 0)
        self.assertEqual(s.share("line", "AB").mean(), 50)
        self.assertEqual(s.gap("line", "plain"), (100, 100, 100))

    def test_both_readers(self):
        t = table(lambda *_: True)
        for r in t:
            r["B_said_1b"] = "no"
        self.assertEqual(L.Said(t).share("line").mean(), 0)
        self.assertEqual(L.Said(t, ("1a",)).share("line").mean(), 100)

    def test_range_is_over_families(self):
        lo, hi = L.Said(table(lambda v, f, n, a: n <= 2)).ranged(np.array([100., 100, 0, 0]))[1:]
        self.assertTrue(lo <= 10 and hi >= 90)

    def test_predictions_and_decision(self):
        """The rule hides B, the list brings out A, and the plan gets both."""
        on = {"line and list", "line, rule and list", "plan"}
        s = L.Said(table(lambda v, f, n, a: v in on if f == "A" else v == "plan" or v in ("line", "line and list")))
        words = {v: [100 if v == "plan" else 300] for v in L.VERSIONS}
        self.assertTrue(all(held for _, _, held in L.predictions(s, words)))
        self.assertEqual(L.decision(s), ("the plan", True))
        nothing = L.Said(table(lambda v, f, n, a: False))
        self.assertEqual({n for n, _, held in L.predictions(nothing, words) if not held}, {"1", "3", "4", "7"})
        self.assertEqual(L.decision(nothing), ("the line with the list, and the rule at the end", False))


class TheResult(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table = L.rows("look_read")
        cls.s = L.Said(cls.table)
        with open(os.path.join(os.path.dirname(L.W.EVIDENCE), "NOTES.md"), encoding="utf-8") as f:
            cls.notes = f.read()

    def test_table(self):
        self.assertEqual(len(self.table), 432)
        for v in L.VERSIONS:
            cells = " | ".join(f"{self.s.share(v, f, w).mean():.0f}" for w in ("said", "used") for f in "AB")
            self.assertIn(f"\n| {v[0].upper() + v[1:]} | {cells} | ", self.notes)

    def test_two_of_three(self):
        """1a, 1b and the amount itself: two of them are enough."""
        t = [dict(r) for r in self.table]
        for r in t:
            for f in "AB":
                yes = sum(r[k] == "yes" for k in (f"{f}_said_1a", f"{f}_said_1b", f"{f}_amount")) >= 2
                r[f"{f}_said_1a"] = r[f"{f}_said_1b"] = "yes" if yes else "no"
        s = L.Said(t)
        self.assertEqual([round(s.share(v).mean()) for v in L.VERSIONS], [7, 15, 11, 7, 11, 6])
        self.assertEqual((L.of(s.effect("rule")), L.of(s.effect("list"))), ("0 (-6 to 6)", "-4 (-12 to 4)"))
        self.assertEqual((L.of(s.gap("plan", "line")), L.of(s.gap("plan", "line", "AB"))), ("-10 (-19 to -1)", "17 (7 to 27)"))

    def test_the_count_as_published(self):
        for what in ("rule", "list"):
            for r in (L.READERS, ("1a",), ("1b",)):
                middle, low, high = L.Said(self.table, r).effect(what)
                self.assertTrue(abs(middle) < 5 and low < 0 < high)
        self.assertGreater(self.s.effect("list", "A")[1], 30)

    def test_each_b_is_there_once(self):
        facts = L.rows("look_facts")
        self.assertEqual(len({r["says"] for r in facts}), 72)
        self.assertEqual(L.decision(self.s), ("the plan", False))


if __name__ == "__main__":
    unittest.main()
