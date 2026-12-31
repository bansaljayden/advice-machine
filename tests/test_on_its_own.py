"""python -m unittest tests.test_on_its_own"""

import csv
import os
import sys
import tempfile
import unittest

try:
    import numpy as np
    import openpyxl
    import pandas as pd
except ImportError:
    raise unittest.SkipTest("needs numpy, pandas and openpyxl")

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "evidence"))

import on_its_own as O  # noqa: E402

OWES = "owes $1,000 or more"


def text(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


def figures():
    with open(O.OUT, encoding="utf-8", newline="") as f:
        return {(r["who"], r["what"]): (int(r["people"]), *(float(r[k]) for k in ("value", "low", "high"))) for r in csv.DictReader(f)}


def people(*answers, gap=4):
    """One row for each answer, this many months apart."""
    return pd.DataFrame([{"family": k, "when": gap * i, "x": float(x), "weight": 1.0, "card": 2000.0, "find": 95.0} for k, said in enumerate(answers) for i, x in enumerate(said)])


class ByHand(unittest.TestCase):
    def test_reading_the_file(self):
        """All of it in one box, a split, a split that doesn't add up, the same to both, and nothing."""
        names = ["userid", "date", "qsp12n", "qsp13new"] + [f"{q}a_{k}" for q in ("qsp12", "qsp13") for k in (1, 2, 3)]
        rows = [[1, 201512, 1, None], [2, 201512, 3, None], [3, 201512, 2, None], [4, 201512, 4, 4, 20, 10, 70, 60, 30, 10], [5, 201512, 4, None, 20, 10, 60], [6, 201512, 4, None, 30, 40, 30], [7, 201512]]
        with tempfile.TemporaryDirectory() as folder:
            path, book = os.path.join(folder, "s.xlsx"), openpyxl.Workbook()
            book.active.title = "Data"
            for row in (["a line above the names"], names, *rows):
                book["Data"].append(row)
            book.save(path)
            d = O.read(path)
        self.assertEqual(d["when"].unique().tolist(), [2015 * 12 + 12])
        self.assertEqual(O.lean(d, O.MORE).fillna(-999).tolist(), [-100, 100, 0, 50, -999, 0, -999])
        self.assertEqual(O.lean(d, O.LESS).fillna(-999).tolist(), [-999, -999, -999, -20, -999, -999, -999])     # savings are the second percent here

    def test_what_they_owe(self):
        """The credit interview two months before the first answer, or else two months after it, or they're left out."""
        said = pd.DataFrame([{"family": f, "when": w, "qsp12": 1} for f, w in ((1, 10), (1, 14), (2, 10), (3, 10))]).assign(**{f"qsp12a_{k}": np.nan for k in (1, 2, 3)})
        owing = pd.DataFrame([{"family": f, "when": w, "weight": 1.0, "card": c, "find": 0} for f, w, c in ((1, 8, 500), (1, 12, 900), (2, 12, 700), (3, 11, 50))])
        a = O.answers(said, owing, O.MORE)
        self.assertEqual(a[["family", "when", "card"]].values.tolist(), [[1, 10, 500], [1, 14, 500], [2, 10, 700]])

    def test_changing_sides(self):
        a = people([-100, 100, -20], [50, 0, 10], [60, 60, 60], [-10, 5])
        both, other = O.changed(O.in_a_row(a, 4), "x", "x4")
        self.assertEqual(sorted(zip(both["family"], both["when"], other)), [(0, 0, True), (0, 4, True), (2, 0, False), (2, 4, False), (3, 0, True)])
        self.assertEqual(O.in_a_row(a, 4, 8)["family"].tolist(), [0, 1, 2])

    def test_half_of_it_is_steady(self):
        rng = np.random.default_rng(3)
        view = rng.normal(0, 30, 3000)
        a = people(*(view[:, None] + rng.normal(0, 30, (3000, 3))))
        share, low, high = O.steady(O.in_a_row(a, 4, 8))[0]
        self.assertAlmostEqual(share, 0.5, delta=0.05)
        self.assertTrue(low < 0.5 < high)

    def test_the_four_numbers_come_back(self):
        def seen(p, to_debts, to_savings, wrong):
            out = np.zeros(8)
            for real in O.PATTERNS:
                odds = p if real[0] else 1 - p
                for i in (0, 1):
                    move = to_savings if real[i] else to_debts
                    odds *= move if real[i + 1] != real[i] else 1 - move
                slips = (O.PATTERNS != real).sum(1)
                out += odds * wrong ** slips * (1 - wrong) ** (3 - slips)
            return out
        for true in ((0.56, 0.03, 0.05, 0.1), (0.4, 0.1, 0.02, 0.2)):
            got = O.fit(np.array([seen(*true)]), 20000)[:, 0]
            for a, b in zip(got, true):
                self.assertAlmostEqual(a, b, delta=0.004)

    def test_no_side_comes_back(self):
        share, debts, never, always = 0.4, 0.55, 0.25, 0.35
        k = O.PATTERNS.sum(1)
        seen = share * debts ** k * (1 - debts) ** (3 - k) + never * (k == 0) + always * (k == 3)
        self.assertEqual([round(x, 9) for x in O.no_side(seen)[:, 0]], [share, debts, never, always])


class TheFigures(unittest.TestCase):
    def setUp(self):
        self.f = figures()

    def test_the_predictions_about_the_answers(self):
        """The first five. The last two are in test_changed_answer.py."""
        at = lambda what: self.f[OWES, what][1]
        held = [at("changed sides in four months") >= 0.2, at("three answers: eight months less four") <= 0.05, at("the steady share") <= 0.7,
                at("went from savings to debts: back at savings the next time") >= 1 / 3, at("a firm answer changed sides in four months") <= 0.5 * at("an answer that isn't firm changed sides in four months")]
        self.assertEqual(held, [True, True, True, True, False])
        self.assertLess(at("went from savings to debts: still debts the next time"), 2 / 3)

    def test_the_text_has_them(self):
        notes = text("NOTES.md").split("### 2026-12-30. yyyy: ")[1].split("\n### ")[0]
        def cell(what, who=OWES):
            n, *v = self.f[who, what]
            return "{:.1f}% ({:.1f} to {:.1f})".format(*(100 * x for x in v))
        for name, what in (("Changed sides in four months (4,420 people)", "changed sides in four months"), ("From savings to debts", "from savings to debts in four months"), ("From debts to savings", "from debts to savings in four months"),
                           ("A firm answer changed sides", "a firm answer changed sides in four months"), ("An answer that isn't firm changed sides", "an answer that isn't firm changed sides in four months")):
            self.assertIn(f"| {name} | {cell(what)} | {cell(what, 'everybody')} |", notes)
        self.assertEqual(self.f[OWES, "changed sides in four months"][0], 4420)
        again = "after the results: savings twice in a row"
        self.assertEqual([round(100 * self.f[OWES, again + how + ": debts the next time"][1]) for how in ("", ", by 50 points or more both times", ", all of it both times")], [14, 12, 13])
        self.assertEqual(round(sum(self.f[OWES, "three answers: " + p][1] for p in ("savings, savings, savings", "savings, savings, debts", "savings, debts, savings", "savings, debts, debts", "debts, savings, savings", "debts, savings, debts", "debts, debts, savings", "debts, debts, debts")), 3), 1)
        readme = text("README.md")
        self.assertIn(f"{100 * self.f[OWES, 'changed sides in four months'][1]:.0f}% of them were on the other side four months later", readme)
        box, split = (100 * self.f[OWES, f"after an outside check: {x} changed sides in four months"][1] for x in ("all of it in one box", "a split by 50 to 99 points"))
        self.assertIn(f"{box:.0f}% of those changed sides, against {split:.0f}% for the people who split the money", readme)


if __name__ == "__main__":
    unittest.main()
