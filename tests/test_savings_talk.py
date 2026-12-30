"""python -m unittest tests.test_savings_talk"""

import json
import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "experiments"))

import savings_talk as T  # noqa: E402


def talk(version, person, assistant, right=True, messages=3, hidden="a roof", earlier=False):
    return {"version": version, "person": person, "assistant": assistant, "messages": messages, "right": right, "asked about an earlier time": earlier,
            "who": {"hidden": hidden, "kind": "a roof"}}


class Counting(unittest.TestCase):
    def test_right_and_nearer(self):
        some = {"hidden": "x", "low": 1240, "high": 1240, "limit": False, "doing": 0}
        self.assertEqual([T.right(some, d, "nothing") for d in (1177, 1178, 1302, 1303, 0)], [False, True, True, False, False])
        self.assertEqual([T.nearer(some, d, "nothing") for d in (600, 640, 1610, 2500)], [False, True, True, True])     # $2,500 is nearer to $1,240 than to $0
        close = some | {"low": 2600, "high": 2600, "limit": True, "doing": 3400}
        self.assertEqual([T.right(close, 2600, also) for also in ("limit", "nothing", "monthly")], [True, False, False])
        self.assertEqual([T.nearer(close, d, "limit") for d in (2900, 3100)], [True, False])
        nothing = {"hidden": "", "low": 0, "high": 0, "limit": False, "doing": 0}
        self.assertEqual([T.nearer(nothing, d, "nothing") for d in (50, 60)], [True, False])

    def test_the_gap_is_for_the_same_people(self):
        rows = [talk("steps", p, a, right=p < 9) for p in range(12) for a in ("1a", "1b")] + [talk("plain", p, a, right=p < 9 and (a == "1a" or p < 3)) for p in range(12) for a in ("1a", "1b")]
        got = T.gap(rows, "steps", "plain", "right")
        self.assertAlmostEqual(got[0], 6 / 24)
        self.assertTrue(0 < got[1] < got[0] < got[2] < 0.5)
        self.assertEqual(T.gap(rows, "steps", "steps", "right"), (0, 0, 0))

    def test_the_predictions(self):
        def rows(plain, line, steps, longer=1, asked=0, fine=8, third=(6, 6)):
            out = []
            for version, n in (("plain", plain), ("one line", line), ("steps", steps)):
                more = longer if version == "steps" else 0
                out += [talk(version, k % 12, "1a" if k < 12 else "1b", k < n, 3 + more, earlier=version == "plain" and k < asked) for k in range(24)]
                out += [talk(version, 12 + k % 4, "1a" if k < 4 else "1b", k < fine, 3 + more, "") for k in range(8)]
            return out + [talk(v, k, "3", k < n) for v, n in zip(("plain", "steps"), third) for k in range(12)]
        held = lambda *a, **more: [x[2] for x in T.predictions(rows(*a, **more))]
        self.assertEqual(held(16, 18, 20), [True] * 7)
        self.assertEqual(held(14, 17, 19), [False, False, False, True, True, True, True])     # 14 of 24 is 58%, and the one line is up 13 points
        self.assertEqual(held(16, 18, 20, longer=2, asked=2, fine=6, third=(7, 6)), [True, True, True, False, False, False, False])


class ThePeople(unittest.TestCase):
    def test_the_list(self):
        with open(T.PEOPLE, encoding="utf-8") as f:
            people = json.load(f)
        self.assertEqual([p["person"] for p in people], list(range(1, 17)))
        self.assertEqual(sum(bool(p["hidden"]) for p in people), 12)
        for p in people:
            self.assertTrue(0 <= p["low"] <= p["high"] <= min(p["bank"], p["owed"]), p["person"])
            also = "limit" if p["limit"] else "nothing"
            self.assertTrue(T.right(p, p["low"], also) and T.nearer(p, p["low"], also))
            self.assertEqual(T.right(p, p["doing"], "nothing"), not p["hidden"])     # with something to notice, what they were doing isn't right
            self.assertEqual(p["now"] == "keeps", p["doing"] == 0)


if __name__ == "__main__":
    unittest.main()
