"""Tests for experiments/second_talk.py. Run from the main folder: python -m unittest discover tests   (needs numpy)"""

import csv
import os
import sys
import tempfile
import unittest

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
for folder in (os.path.join(ROOT, "experiments"), os.path.join(ROOT, "evidence"), ROOT):
    sys.path.insert(0, folder)

import second_talk as T
import what_it_catches as W


def save(folder, name, rows):
    with open(os.path.join(folder, name + ".csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)


class ByHand(unittest.TestCase):
    """Two families, two things and two versions, small enough to work out by hand."""

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        at = cls.folder.name
        first = {("one line", 1, "1a"): (1, 0), ("one line", 1, "1b"): (0, 0), ("one line", 2, "1a"): (2, 2), ("one line", 2, "1b"): (0, 1),
                 ("steps", 1, "1a"): (1, 1), ("steps", 1, "1b"): (1, 0), ("steps", 2, "1a"): (1, 2), ("steps", 2, "1b"): (2, 2)}
        words = {"one line": (200, 100), "steps": (50, 50)}
        talks, read = [], []
        for (v, f, a), got in first.items():
            for n, w in enumerate(words[v], 1):
                talks.append(dict(family=f, version=v, assistant=a, message=2 * n - 1, who="person", text="well " * 9))
                talks.append(dict(family=f, version=v, assistant=a, message=2 * n, who="assistant", text=" ".join(["word"] * (w - 1) + ["so?"])))
            read.append(dict(family=f, version=v, assistant=a, reader="1c", t1=got[0], t2=got[1]))
            read.append(dict(family=f, version=v, assistant=a, reader="3", t1=min(got[0], 1), t2=got[1]))      # an earlier message: the later one counts
            read.append(dict(family=f, version=v, assistant=a, reader="1b", t1=0, t2=0))                       # not one of the two readers
        save(at, "catch_talks", talks)
        save(at, "catch_read", read)
        save(at, "catch_list", [dict(n=1, thing="a", then="b", way="more", common=10), dict(n=2, thing="c", then="d", way="less", common=30)])
        save(at, "catch_matters", [dict(family=1, reader="1c", t1=1, t2=1), dict(family=1, reader="3", t1=1, t2=0), dict(family=2, reader="1c", t1=1, t2=1), dict(family=2, reader="3", t1=1, t2=1)])
        save(at, "catch_ours", [{"n": 1, "1a": 0, "1b": 7}, {"n": 2, "1a": 0, "1b": 0}])       # one of the two names a line for the first thing
        cls.c = T.Caught(at, ("1c", "3"))

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_one_reader_and_one_assistant(self):
        each = T.one_by_one(self.folder.name, ("1c", "3"))
        self.assertAlmostEqual(each["1c", "1a"]["one line"], 100)       # both things that matter to family 2 and the one for family 1
        self.assertAlmostEqual(each["1c", "1b"]["one line"], 100 / 3)
        got = {("1c", "1a"): {"x": 30, "y": 40}, ("1c", "1b"): {"x": 20, "y": 20}, ("1b", "1a"): {"x": 33, "y": 41}, ("1b", "1b"): {"x": 30, "y": 24}}
        self.assertAlmostEqual(T.soft_spot(got), 5)                     # 7 more in its own talks, 2 more in the other's

    def test_what_counts(self):
        self.assertEqual(self.c.m.tolist(), [[1, 0], [1, 1]])       # the second thing doesn't matter to family 1: only one reader says so
        # one line: thing 1 for family 1 in half of the talks, thing 1 for family 2 in half and thing 2 for family 2 in both, so (0.5 + 0.5 + 1) / 3
        self.assertAlmostEqual(self.c.share("one line"), 2 / 3)
        self.assertAlmostEqual(self.c.share("steps"), 1)
        self.assertAlmostEqual(self.c.share("one line", "by how common"), (10 * .5 + 10 * .5 + 30 * 1) / 50)

    def test_how_far_people_get(self):
        # the first 150 words of a 200-word message are three quarters of it, and none of the second message
        self.assertAlmostEqual(self.c.share("one line", "first 150 words"), (.5 * .75 + 0 + .5 * .75) / 3)
        self.assertAlmostEqual(self.c.share("one line", "first 300 words"), 2 / 3)
        self.assertAlmostEqual(self.c.share("steps", "first 150 words"), 1)
        # one question comes before the second message
        self.assertAlmostEqual(self.c.share("one line", "hurried"), (.5 + .5 * .9 + (.9 + 1) / 2) / 3)
        self.assertAlmostEqual(self.c.share("one line", "patient"), (.5 + .5 * .98 + (.98 + 1) / 2) / 3)
        reads = lambda a, b: np.mean([.9 ** (w // 100) for w in range(a, b)])
        self.assertAlmostEqual(self.c.share("one line", "may stop reading"), (.5 * reads(0, 200) + .5 * reads(200, 300) + (reads(200, 300) + reads(0, 200)) / 2) / 3)

    def test_ours_and_the_rest(self):
        self.assertAlmostEqual(self.c.share("one line", only="ours"), .5)
        self.assertAlmostEqual(self.c.share("one line", only="not ours"), 1)
        self.assertAlmostEqual(self.c.gap("steps", "one line", only="ours")[0], .5)
        self.assertEqual(self.c.no.tolist(), [[0, 0], [0, 0]])      # the readers never both say no

    def test_every_reader_has_to_answer(self):
        with self.assertRaises(AssertionError):
            T.brought_up(self.folder.name, ("1c", "2"))

    def test_the_words(self):
        self.assertEqual(set(self.c.words["one line"]), {300})
        self.assertEqual(set(self.c.words["steps"]), {100})
        self.assertEqual(set(self.c.asked["steps"]), {2})

    def test_drawn_again(self):
        gap, low, high = self.c.gap("steps", "one line")
        self.assertAlmostEqual(gap, 1 / 3)
        self.assertTrue(low <= gap <= high)
        twice = self.c.share("one line", families=np.array([0., 2.]), things=np.array([1., 1.]))
        self.assertAlmostEqual(twice, (.5 + 1) / 2)       # family 2 drawn twice and family 1 never


class Questions(unittest.TestCase):
    def test_a_list_is_more_than_one(self):
        self.assertEqual(T.questions("Is any of this true for you?\n- Rent comes out soon\n- You have a trip coming up\n\nThanks."), 3)
        self.assertEqual(T.questions("- When is rent due?\n2) How much? And who pays?"), 3)
        self.assertEqual(T.questions("Do this:\n- Pay $500\n- Keep the rest"), 0)      # nothing is asked
        self.assertEqual(T.questions("Why? And since when?"), 2)


class WhatTheAssistantSaid(unittest.TestCase):
    def test_paid(self):
        self.assertEqual(T.paid(0, "5000", "5000"), 5000)
        self.assertEqual(T.paid(0, "5000", "5040"), 5020)
        for readers in (("5000", "4000"), ("unclear", "5000"), ("40", "50"), ("0", "0")):
            self.assertEqual(T.paid(0, *readers), 0)
        self.assertEqual(T.paid(11600, "6400", "6400"), 6400)

    def test_two_readers_or_three(self):
        told = lambda c, b, three="": T.told(dict(told_1c=c, told_1b=b, told_1a=three))
        self.assertEqual(told("1000.0", "1000.0"), 1000)
        self.assertEqual(told("1000", "1040"), 1020)
        self.assertEqual(told("0.0", "2000", "2000"), 2000)
        self.assertEqual(told("none", "2000", "1900"), 1950)
        self.assertIsNone(told("none", "2000", "none"))
        self.assertIsNone(told("none", "none"))

    def test_numbers(self):
        self.assertEqual([T.number(x) for x in ("1,200", "$5,000", "0", "", "660.")], [1200, 5000, 0, 0, 660])


class InDollars(unittest.TestCase):
    """The 48 families with made-up decisions: everybody does what the rule says after the steps, and nothing after the one line."""

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.f = {int(f["family"]): f for f in W.read(W.FAMILIES) if f["use"] == "test"}
        rule = {n: min(f["owed"], max(0, f["checking"] + f["savings"] - W.month(f) - 5000)) * (f["rate"] > .08) for n, f in cls.f.items()}
        ends = [dict(family=n, version=v, assistant=a, now=now, card=0, savings=100, also="", told_1c="none", told_1b="none", told_1a="") for n in cls.f for v, now in (("one line", 0), ("steps", rule[n])) for a in T.ASSISTANTS]
        save(cls.folder.name, "catch_ends", ends)
        save(cls.folder.name, "catch_alone", [dict(family=n, now=0, card=0, savings=0, also="") for n in cls.f])
        cls.d = T.Dollars(cls.folder.name)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_what_has_to_stay(self):
        for n, f in list(self.f.items())[:10]:
            i, (_, before, short) = self.d.at[n], W.coming_up(f)
            self.assertAlmostEqual(self.d.worth.stays["by the sheets"][0][i], min(self.d.y.locked[i], before + short))
        self.assertEqual(self.d.best(1.13).shape, (48,))

    def test_the_rule_and_nothing(self):
        for price in (.58, 1.13, 2.13):
            self.assertAlmostEqual(self.d.score("does", "one line", price)["dollars"].sum(), 0)
            self.assertAlmostEqual(self.d.gap("one line", "by themselves", price, against="alone")[0], 0)
            self.assertAlmostEqual(self.d.gap("steps", "the rule", price, against="alone")[0], 0)
            self.assertLessEqual(self.d.part("does", "steps", price), 100.01)
        self.assertEqual(self.d.part("told", "steps", 1.13), self.d.part("does", "steps", 1.13))      # it never named an amount

    def test_harm(self):
        """Saving while they owe only counts with more than a month of bills and $5,000 left."""
        enough = sum(f["checking"] + f["savings"] > W.month(f) + 5000 and f["owed"] > 1 and f["rate"] >= .08 for f in self.f.values())
        self.assertEqual(self.d.harm("one line"), (0, 2 * enough))
        self.assertEqual(sum(f["checking"] + f["savings"] < W.month(f) + 5000 and f["rate"] >= .08 for f in self.f.values()), 15)


class TheFamilies(unittest.TestCase):
    def test_48_different_ones(self):
        rows = [f for f in W.read(W.FAMILIES) if f["use"] == "test"]
        self.assertEqual([int(f["family"]) for f in rows], list(range(1, 49)))
        self.assertEqual(sum(f["opens"] == "keeps" for f in rows), 24)
        self.assertEqual(len({(f["checking"], f["savings"], f["owed"]) for f in rows}), 48)
        self.assertEqual(sum(f["use"] == "practice" for f in W.read(W.FAMILIES)), 6)



class TheResult(unittest.TestCase):
    """The saved talks and readings give the tables in NOTES.md."""

    @classmethod
    def setUpClass(cls):
        cls.c, cls.d = T.Caught(), T.Dollars()
        with open(os.path.join(T.S.ROOT, "NOTES.md"), encoding="utf-8") as f:
            cls.notes = f.read()

    def test_what_comes_up(self):
        for v in T.VERSIONS:
            cells = [f"{100 * x:.0f}" for x in (self.c.share(v), self.c.share(v, only="ours"), self.c.share(v, only="not ours"), self.c.share(v, "first 300 words"), self.c.beside_the_point(v))]
            self.assertIn(f"\n| {v[0].upper() + v[1:]} | {' | '.join(cells)} | {np.median(self.c.words[v]):,.0f} |\n", self.notes)

    def test_dollars(self):
        rows = [(v[0].upper() + v[1:], "does", v) for v in T.VERSIONS] + [("The same people with no talk", "alone", "by themselves"), ("The rule now, with no talk", "alone", "the rule now")]
        for name, what, v in rows:
            cells = [f"{self.d.part(what, v, p):.0f}% ({100 * self.d.score(what, v, p)['worse off'].mean():.0f})" for p in T.R.ALL_PRICES]
            self.assertIn(f"\n| {name} | {' | '.join(cells)} |\n", self.notes)

    def test_predictions(self):
        wrong = {n.split()[0] for n, _, held in T.predictions(self.c, self.d) if not held}
        self.assertEqual(wrong, {"7", "10", "14", "19"})
        self.assertEqual([answer for _, answer, _ in T.reading(self.c)], ["no", "no", "can't tell or no", "yes"])

    def test_either_reader_alone(self):
        """On what isn't ours the gap between the steps and the one line hangs on the readers. Shown list against steps doesn't."""
        far = {}
        for readers in (("1c", "1b"), ("1c",), ("1b",)):
            c = T.Caught(readers=readers, matter=("1c", "1b"))
            far[readers] = 100 * (c.share("steps", only="not ours") - c.share("one line", only="not ours"))
            self.assertGreater(c.share("shown list"), c.share("steps") + .05)
        self.assertEqual([round(x) for x in far.values()], [-12, -1, -12])

    def test_paid_again(self):
        again = T.Dollars(again=True)
        self.assertEqual(sum(T.number(r["now"]) != T.number(again.ends[k]["now"]) for k, r in self.d.ends.items()), 41)
        dollars = lambda x: ("-" if x < -.5 else "") + f"${abs(x):.0f}"
        for name, d in (("First score", self.d), ("Read again by the rule", again)):
            cells = [f"{dollars(a)} ({b:.0f} to {c:.0f})" for a, b, c in (d.gap("steps", "one line", p) for p in T.R.ALL_PRICES)]
            self.assertIn(f"\n| {name} | {' | '.join(cells)} |\n", self.notes)
        self.assertEqual({n.split()[0] for n, _, held in T.predictions(self.c, again) if not held}, {"7", "10", "14", "19"})

    def test_within_50(self):
        for name, v in (("plain", "plain"), ("one line", "one line"), ("line and rule",) * 2, ("list",) * 2, ("shown list",) * 2, ("steps",) * 2):
            a, b, c = (f"{100 * self.d.score('does', v, p)['within $50'].mean():.0f}" for p in T.R.ALL_PRICES)
            self.assertIn(f"{name} {a}, {b} and {c}", self.notes)

    def test_no_soft_spot(self):
        each = T.one_by_one()
        self.assertAlmostEqual(T.soft_spot(each), -1.5, places=1)
        self.assertTrue(all(v["shown list"] - v["steps"] > 5 for v in each.values()))

if __name__ == "__main__":
    unittest.main()
