"""experiments/crash_years.py: the made-up years beside what the crash of 2008 did."""

import os
import sys
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "experiments"))

import crash_years as C  # noqa: E402
import safety as S  # noqa: E402


class Toy:
    """One family with $5,000, a month's income of $2,000 and $1,000 on the card, in four years."""
    years, cash, extra, owed = 4, np.array([5000.0]), np.array([3000.0]), np.array([1000.0])
    cash_costs, card_costs = np.array([[0.0, 2500, 0, 1000]]), np.array([[500.0, 0, 0, 1000]])

    def most(self):
        return np.minimum(self.owed, self.extra)

    def share(self, x, among):
        return float(x[among].mean()) if among.any() else 0.0


class CrashYears(unittest.TestCase):
    def test_by_hand(self):
        """The costs are $500, $2,500, $0 and $2,000. Two in a row, the first with the third and the second with the fourth, are $500 and $4,500."""
        one, two = C.made_up(Toy(), 1), C.made_up(Toy())
        self.assertEqual([one[k, "first kind"] for k in C.ASKED], [0, 0, 0.25])
        self.assertEqual([two[k, "first kind"] for k in C.ASKED], [0.5, 0.5, 0.5])

    def test_the_notes(self):
        real, two = C.real(), C.made_up(S.Years())
        show = lambda f: [round(100 * f[k, who]) for who in ("first kind", "second kind") for k in C.ASKED]
        self.assertEqual(show(real), [12, 31, 44, 21, 52, 65])
        self.assertEqual(show(two), [21, 29, 41, 45, 70, 94])
        with open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as f:
            notes = " ".join(f.read().split())
        self.assertIn("leave 29% with less than a month's income if they keep it all and 41% if they pay. The crash left 31% and would have left 44%.", notes)
        self.assertIn("our years are harder than the crash was: 70% and 94%, against 52% and 65%", notes)
        for t in ("On borrowing some back ours are harder for both: 21% and 45%, against 12% and 21%.", "Two in a row have 21% of the first kind and 45% of the second borrowing some back, against 12% and 21% in the crash."):
            self.assertIn(t, notes)
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            self.assertIn("They also have more families borrowing some back (21 in 100 of the first kind and 45 of the others)", f.read())


if __name__ == "__main__":
    unittest.main()
