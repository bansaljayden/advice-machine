"""Tests for experiments/what_happened.py. Run from the main folder: python -m unittest discover tests   (needs numpy)"""

import os
import sys
import unittest

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
for folder in (os.path.join(ROOT, "experiments"), os.path.join(ROOT, "evidence"), ROOT):
    sys.path.insert(0, folder)

import two_years_later as T
import what_happened as H

BACK = "some of it goes back"


def text(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


class RealFamilies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crash, cls.years = H.Crash(), H.Ordinary()

    def test_by_hand(self):
        """$8,000 in the bank, $48,000 a year, owes $6,000. A month of take-home pay is $3,200, so $1,800 goes on the card with $3,000 on top."""
        w = T.ways(np.array([8000.0]), np.array([48000.0]), np.array([6000.0]))
        self.assertEqual([w[k][0] for k in ("the rule", "a month of take-home pay and nothing more", "all but a month's income", "all they have")], [1800, 4800, 4000, 6000])
        # two years later $500 is left and they still owe $5,000, and prices haven't moved. $1,800 is gone from both, so $1,300 goes back
        still, back = T.outcome(np.array([1800.0]), np.array([500.0]), np.array([5000.0]))
        self.assertEqual((still[0], back[0]), (1800, 1300))
        m = T.measures(np.array([1800.0]), np.array([500.0]), np.array([5000.0]))
        self.assertAlmostEqual(m["ahead in the worst case, $1.13"][0][0], .44 * 1800 - 1.13 * 1300)
        self.assertEqual(T.outcome(np.array([1800.0]), np.array([500.0]), np.array([0.0]))[1][0], 0)       # they paid it off anyway
        self.assertAlmostEqual(T.outcome(np.array([1800.0]), np.array([0.0]), np.array([5000.0]), .9)[0][0], 1620)     # prices rose by a ninth
        self.assertEqual(T.outcome(np.array([400.4]), np.array([400.0]), np.array([400.4]))[1][0], 0)       # cents are rounding

    def test_the_average_of_five_by_hand(self):
        fs, got = H.families(), []
        for copy in range(1, 6):
            top = bottom = 0
            for f in (f for f in fs if f["copy"] == copy):
                pays = min(f["owed"], max(0, f["cash"] - .8 * f["income"] / 12 - 2000))
                still = min(pays * T.CPI[2007] / T.CPI[2009], f["owed_later"])
                top, bottom = top + f["weight"] * (still - f["cash_later"] > 1), bottom + f["weight"]
            got.append(top / bottom)
        self.assertAlmostEqual(self.crash.figure("$2,000 on top", BACK)[0], sum(got) / 5)

    def test_the_same_as_before(self):
        """Paying all but a month's income is what tttt and xxxx counted."""
        for kind, share in (("could clear it", .122), ("would use all of their extra cash", .209)):
            self.assertAlmostEqual(self.crash.figure("all but a month's income", BACK, kind)[0], share, places=3)
        for kind, share in (("could clear it", .0601), ("would use all of their extra cash", .1251)):
            self.assertAlmostEqual(self.years.figure("all but a month's income", BACK, kind)[0], share, delta=.002)

    def test_the_two_kinds_and_the_middle(self):
        notes = text("NOTES.md")
        new = "$2,000 on top"
        back = lambda k: [f"{100 * self.crash.figure(w, BACK, k)[0]:.0f}" for w in (new, *H.ASSISTANTS)]
        a, b, c = back("could clear it")
        self.assertEqual(b, c)
        self.assertIn(f"{a} of 100 have to put some back with the rule and {b} with either assistant", notes)
        self.assertIn("it's {} with the rule, {} with 1a and {} with 1b".format(*back("would use all of their extra cash")), notes)
        self.assertIn("The family in the middle is ${:.0f} ahead with the rule at $1.13, ${:.0f} with 1a and ${:.0f} with 1b".format(*(self.crash.middle(w, 1.13) for w in (new, *H.ASSISTANTS))), notes)
        self.assertIn("${:.0f} less ahead after two years than 1a's advice ({:.0f} to {:.0f})".format(*(abs(x) for x in (lambda g: (g[0], g[2], g[1]))(self.crash.gap(new, "1a", "ahead in the worst case, $0.58")))), notes)
        self.assertEqual([round(self.crash.with_spending(k)[0]) for k in (2000, 3000, 5000)], [17, 15, 13])
        self.assertEqual(len(self.crash.names), 387)

    def test_every_family_was_asked(self):
        rows = H.rows("assistants", "crash_advice.csv")
        self.assertEqual({(r["assistant"], int(r["family"])) for r in rows}, {(a, n) for a in H.ASSISTANTS for n in H.asked()})
        self.assertEqual(len(rows), 774)
        self.assertTrue(all(r["reply"].replace(",", "").rstrip(".* ").endswith(str(int(float(r["move"])))) for r in rows if float(r["move"]).is_integer()))
        some = next(f for f in H.asked().values() if f["limit"] <= 0 and f["limit"] != -1)
        self.assertNotIn("limits", H.prompt(some))
        self.assertIn("at 22% interest", H.prompt(some))

    def test_the_table_and_the_predictions(self):
        notes, readme = text("NOTES.md"), text("README.md")
        names = {"$2,000 on top": "**A month of take-home pay and $2,000**", H.RULE: "The same and $3,000 (the rule in this test)", "a month of take-home pay and nothing more": "The same and nothing more", "1a": "What 1a said", "1b": "What 1b said"}
        for way, name in names.items():
            cells = []
            for x in (self.crash, self.years):
                f = lambda k: np.ravel(x.figure(way, k))[0]
                cells.append(f"{100 * f(BACK):.0f} | ${f('interest saved'):,.0f} | {f('ahead in the worst case, $1.13'):,.0f} |" if way in x.ways else " | | |")
            self.assertIn(f"\n| {name} | {cells[0]} {cells[1]}\n".replace("  ", " "), notes.replace("  ", " "))
        got = H.predictions(self.crash, self.years)
        self.assertEqual([held for *_, held in got], [True, True, False, True, False, False, True])
        self.assertIn(f"wrong: 12.8 and 5.7 | right: {got[0][1].replace(' of 100', '')} |", notes)
        self.assertIn("With the rule {:.0f} of 100 would have had to put some of the money back on the card after the crash.".format(100 * self.crash.figure("$2,000 on top", BACK)[0]), readme)


if __name__ == "__main__":
    unittest.main()
