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


if __name__ == "__main__":
    unittest.main()
