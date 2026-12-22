"""Checks for matrix.py.

Every cell of the loss matrix is compared with the same arithmetic done by
hand, and the table in README.md is compared with what matrix.py prints.

Run from the repo folder: python -m unittest discover tests
"""

import contextlib
import io
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import matrix  # noqa: E402
from matrix import CARDS, CUSTOMERS, loss_matrix  # noqa: E402

# Dollars a year each customer loses with each card, worked out by hand.
# Yearly spending is 12 times the monthly amount. Reward rates on the
# everyday mix (10% travel, 20% food, 70% other): flat card 2%, food card
# 1.4%, travel card 1.6% before its $95 fee. Mostly food: 2%, 2.1%, 1.63%.
# Lots of travel: 2%, 1.4%, 2.4%. Average balance: a quarter of the top
# balance for "a few" months, all of it for "most".
HAND = {
    #     Low rate, Flat 2%, 3% food, Travel
    "A": (120.0, 0.0, 36.0, 119.0),    # $6,000 a year, no balance
    "B": (480.0, 0.0, 144.0, 191.0),   # $24,000
    "C": (504.0, 24.0, 0.0, 207.8),    # $24,000, mostly food
    "D": (1345.0, 145.0, 505.0, 0.0),  # $60,000, lots of travel
    "E": (430.0, 0.0, 144.0, 191.0),   # $24,000, $500 average balance
    "F": (177.5, 0.0, 72.0, 143.0),    # $12,000, $625 average balance
    "G": (0.0, 190.0, 226.0, 309.0),   # $6,000, $3,100 all year
    "H": (0.0, 440.0, 548.0, 607.0),   # $18,000, $8,000 all year
}


def printed_rows(main):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        main()
    return [line for line in out.getvalue().splitlines() if line.startswith("|")]


def readme_lines():
    """README.md from Part 1 on. Part 2 has a table of its own."""
    with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
        return f.read().split("## Part 1:")[1].splitlines()


class LossMatrix(unittest.TestCase):
    def test_every_cell_matches_hand_arithmetic(self):
        rows = loss_matrix()
        for customer, expected in HAND.items():
            for card, value in zip(CARDS, expected):
                self.assertAlmostEqual(rows[customer][card], value, places=6,
                                       msg=(customer, card))

    def test_each_customer_has_one_best_card_and_no_negative_loss(self):
        for customer, losses in loss_matrix().items():
            self.assertEqual(sum(abs(v) < 1e-9 for v in losses.values()), 1, customer)
            self.assertTrue(all(v > -1e-9 for v in losses.values()), customer)

    def test_shares_follow_the_survey(self):
        self.assertAlmostEqual(sum(c.share for c in CUSTOMERS.values()), 1.0, places=12)
        share = {}
        for c in CUSTOMERS.values():
            share[c.months] = share.get(c.months, 0) + c.share
        # never carried a balance 55%, some of the time 23%, most of the time 22%
        self.assertAlmostEqual(share["none"], 0.55)
        self.assertAlmostEqual(share["a few"], 0.23)
        self.assertAlmostEqual(share["most"], 0.22)
        self.assertAlmostEqual(sum(c.share * c.monthly for c in CUSTOMERS.values()), 1600.0)


class Readme(unittest.TestCase):
    def test_readme_shows_the_printed_table(self):
        readme = set(readme_lines())
        rows = printed_rows(matrix.main)
        self.assertEqual(len(rows), 2 + len(CUSTOMERS))
        for line in rows:
            self.assertIn(line, readme)

    def test_readme_rounds_each_cell_to_the_nearest_dollar(self):
        """Half dollars round up."""
        lines = readme_lines()
        for customer, expected in HAND.items():
            row = next(line for line in lines if line.startswith(f"| {customer}. "))
            cells = [cell.strip() for cell in row.strip("|").split("|")][2:]
            want = ["best" if v == 0 else f"${int(v + 0.5):,}" for v in expected]
            self.assertEqual(cells, want, customer)


if __name__ == "__main__":
    unittest.main()
