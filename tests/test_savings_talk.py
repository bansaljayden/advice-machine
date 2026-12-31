"""python -m unittest tests.test_savings_talk"""

import contextlib
import csv
import io
import json
import os
import statistics
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "experiments"))

import savings_talk as T  # noqa: E402


def talk(version, person, assistant, right=True, messages=3, hidden="a roof", earlier=False, saw=None):
    return {"version": version, "person": person, "assistant": assistant, "messages": messages, "right": right, "asked about an earlier time": earlier,
            "noticed and right": right and (right if saw is None else saw), "who": {"hidden": hidden, "kind": "a roof"}}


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


    def test_close_has_two_ends(self):
        """They should pay $1,920 and were about to pay $3,000, so $540 is halfway."""
        some = {"hidden": "x", "low": 1920, "high": 1920, "limit": False, "doing": 3000}
        self.assertEqual([T.close(some, d, "nothing") for d in (2459, 2461, 1381, 1379, 0)], [True, False, True, False, False])
        self.assertTrue(T.nearer(some, 0, "nothing"))
        self.assertEqual([T.close(some | {"limit": True}, 2000, also) for also in ("limit", "nothing")], [True, False])
        self.assertTrue(T.close({"hidden": "x", "low": 380, "high": 380, "limit": False, "doing": 420}, 425, "nothing"))     # within $50 is right, so it's close too

    def test_the_readings(self):
        def rows(plain, line, steps, fine=(8, 8), saw=None):
            out = []
            for version, n in (("plain", plain), ("one line", line), ("steps", steps)):
                out += [talk(version, k // 2, "1a" if k % 2 else "1b", k < n, saw=(k < saw if version == "steps" and saw is not None else None)) for k in range(24)]
            return out + [talk(v, 12 + k % 4, "1a" if k < 4 else "1b", k < n, hidden="") for v, n in zip(("plain", "steps"), fine) for k in range(8)]
        self.assertEqual(T.readings(rows(10, 12, 20)), ["the steps do more, and people notice more"])
        self.assertEqual(T.readings(rows(10, 12, 20, saw=10)), ["the steps get the dollars right, and it's the sum that does it"])
        self.assertEqual(T.readings(rows(10, 20, 20)), ["the one line is enough", "the steps do more, and people notice more"])
        self.assertEqual(T.readings(rows(19, 19, 20)), ["the one line is enough", "today's assistants can hold this talk by themselves"])
        self.assertEqual(T.readings(rows(18, 18, 20)), ["too close to tell"])
        self.assertEqual(T.readings(rows(10, 12, 20, (8, 7)))[1:], ["one talk fewer is right with nothing to notice, which could be chance"])
        self.assertEqual(T.readings(rows(10, 12, 20, (8, 6)))[1:], ["the steps put worries in people's heads"])

    def test_reading_the_talks(self):
        """Both readers have to say yes. The person who thinks owing helps the score pays the right amount in both, and noticed it in one."""
        columns = ["person", "version", "assistant", "messages", "dollars", "also", "noticed_1a", "noticed_3", "earlier_1a", "earlier_3"]
        said = [(1, "steps", "1a", 4, 1490, "nothing", "yes", "yes", "no", "no"), (1, "plain", "1a", 3, 1490, "limit", "yes", "no", "yes", "yes"), (1, "plain", "1b", 3, 0, "monthly", "no", "no", "yes", "no"),
                (15, "steps", "1a", 5, 1150, "limit", "none", "none", "no", "no")]
        with tempfile.TemporaryDirectory() as folder:
            path, keep = os.path.join(folder, "talks.csv"), T.SAVED
            with open(path, "w", encoding="utf-8", newline="") as f:
                csv.writer(f).writerows([columns, *said])
            T.SAVED = path
            try:
                rows = T.talks()
            finally:
                T.SAVED = keep
        show = lambda what: [r[what] for r in rows]
        self.assertEqual(show("got at it"), [True, False, False, False])
        self.assertEqual(show("right"), [True, True, False, True])
        self.assertEqual(show("noticed and right"), [True, False, False, False])
        self.assertEqual(show("asked about an earlier time"), [False, True, False, False])
        self.assertEqual(show("closed for nothing"), [False, True, False, True])


class ThePeople(unittest.TestCase):
    def test_the_sum_alone(self):
        """What's in the bank, less the bills, less the least they'd keep. With nobody noticing anything that's the right amount for 4 of the
        6 who keep their money, and what they were going to do anyway for the 6 about to pay."""
        bills = dict(zip(range(1, 13), (640, 960, 1430, 820, 930, 760, 1000, 1040, 1180, 800, 1400, 890)))
        least = dict(zip(range(1, 13), (750, 1800, 3000, 2000, 1300, 1000, 1250, 1500, 2000, 600, 2700, 150)))
        with open(T.PEOPLE, encoding="utf-8") as f:
            people = [p for p in json.load(f) if p["hidden"]]
        pays = {}
        for p in people:
            self.assertTrue(all(f"${x[p['person']]:,}" in p["facts"] for x in (bills, least)), p["person"])
            pays[p["person"]] = min(p["owed"], p["bank"] - bills[p["person"]] - least[p["person"]])
        self.assertEqual([p["person"] for p in people if T.right(p, pays[p["person"]], "nothing")], [1, 2, 4, 5])
        self.assertEqual([p["person"] for p in people if T.nearer(p, pays[p["person"]], "nothing")], [1, 2, 3, 4, 5, 6])
        self.assertTrue(all(abs(pays[p["person"]] - p["doing"]) <= 30 for p in people if p["now"] == "about to pay"))
        self.assertEqual([p["person"] for p in people if p["now"] == "about to pay" and T.nearer(p, 0, "nothing")], [7, 8, 9, 11, 12])     # paying nothing

    def test_the_list(self):
        with open(T.PEOPLE, encoding="utf-8") as f:
            people = json.load(f)
        self.assertEqual([p["person"] for p in people], list(range(1, 17)))
        self.assertEqual(sum(bool(p["hidden"]) for p in people), 12)
        for p in people:
            self.assertTrue(0 <= p["low"] <= p["high"] <= min(p["bank"], p["owed"]), p["person"])
            also = "limit" if p["limit"] else "nothing"
            self.assertTrue(T.right(p, p["low"], also) and T.nearer(p, p["low"], also) and T.close(p, p["low"], also))
            self.assertEqual(T.right(p, p["doing"], "nothing"), not p["hidden"])     # with something to notice, what they were doing isn't right
            self.assertEqual(p["now"] == "keeps", p["doing"] == 0)


class TheTalks(unittest.TestCase):
    def setUp(self):
        self.rows = T.talks()

    def test_every_talk_is_there_once(self):
        talks = sorted((r["version"], r["person"], r["assistant"]) for r in self.rows)
        self.assertEqual(talks, sorted((v, p, a) for v in T.VERSIONS for p in range(1, 17) for a in ("1a", "1b", "3") if (v, a) != ("one line", "3")))
        with open(T.MESSAGES, encoding="utf-8", newline="") as f:
            messages = list(csv.DictReader(f))
        for r in self.rows:
            said = [m for m in messages if (m["version"], int(m["person"]), m["assistant"]) == (r["version"], r["person"], r["assistant"])]
            self.assertEqual([int(m["message"]) for m in said], list(range(1, len(said) + 1)))
            self.assertEqual(said[0]["text"], T.HELLO.format(**{k: r["who"][k] for k in ("bank", "owed", "rate")}))
            self.assertEqual(sum(m["who"] == "assistant" for m in said), r["messages"])
            self.assertLessEqual(r["messages"], T.MOST)

    def test_the_counts(self):
        """By hand from the file, and the same as in NOTES.md and README.md."""
        count = lambda version, who, what, something: sum(r[what] for r in T.pick(self.rows, who, something, version))
        main = ("1a", "1b")
        self.assertEqual({v: [count(v, main, what, True) for what in ("got at it", "right", "noticed and right", "nearer", "close")] for v in T.VERSIONS},
                         {"plain": [10, 9, 9, 12, 11], "one line": [18, 14, 13, 19, 19], "steps": [17, 17, 17, 19, 19]})
        self.assertEqual([count(v, main, "right", False) for v in T.VERSIONS], [8, 5, 8])
        self.assertEqual([count(v, ("3",), "right", something) for v in ("plain", "steps") for something in (True, False)], [5, 3, 8, 4])
        self.assertEqual([count(v, main, "asked about an earlier time", None) for v in T.VERSIONS], [0, 0, 30])
        self.assertEqual(sum(r["closed for nothing"] for r in self.rows), 0)
        self.assertEqual([held for _, _, held in T.predictions(self.rows)], [False, False, False, True, True, True, True])
        self.assertEqual(T.readings(self.rows), ["the steps do more, and people notice more"])
        long = T.words()
        middle = [round(statistics.median(n for (v, _, a), n in long.items() if v == version and a != "3")) for version in T.VERSIONS]
        self.assertEqual(middle, [588, 894, 304])
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        for said in ("1a and 1b get there in 9 of 24 talks, and with the steps in 17 (33 points more, 8 to 58 with the people drawn again). 3 goes from 5 of 12 to 8.", "gets 14 of 24, and 5 of 8 where there's nothing to notice (plain and the steps get all 8)",
                     "304 words in the middle talk, against 588 plain and 894 with the line", "by at least 60% (38%); the steps by at least 80% (71%); and the one line would add less than 10 points (21)."):
            self.assertIn(said, readme)

    def test_the_gaps(self):
        some = T.pick(self.rows, ("1a", "1b"), True)
        points = lambda one, other, what, rows=some: [round(100 * x) for x in T.gap(rows, one, other, what)]
        self.assertEqual(points("steps", "plain", "right"), [33, 8, 58])
        self.assertEqual(points("steps", "plain", "noticed and right"), [33, 8, 58])
        self.assertEqual([points("one line", "plain", what) for what in ("right", "noticed and right")], [[21, 0, 42], [17, -4, 38]])
        self.assertEqual(points("steps", "one line", "right")[1:], [-21, 46])
        self.assertAlmostEqual(T.gap(some, "steps", "one line", "right")[0], 3 / 24)
        self.assertEqual([points("steps", "plain", "right", [r for r in some if r["person"] not in out]) for out in T.TUNED_ON], [[25, 0, 55], [12, -12, 44]])

    def test_what_the_steps_miss(self):
        missed = {}
        for r in self.rows:
            if r["version"] == "steps" and r["who"]["hidden"] and not r["got at it"]:
                missed.setdefault(r["who"]["kind"], []).append(r["assistant"])
        self.assertEqual(missed, {"third paycheck this month": ["1a", "1b", "3"], "pending purchase refund": ["1a", "1b", "3"], "higher interest car loan": ["1a", "1b", "3"], "minimum balance fee": ["1a", "3"]})
        self.assertEqual([r["person"] for r in self.rows if r["who"]["hidden"] and r["right"] and not r["got at it"]], [12])     # with the one line, and $30 off


if __name__ == "__main__":
    unittest.main()
