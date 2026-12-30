"""python -m unittest tests.test_five_copies"""

import csv
import importlib.util
import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "evidence"))


def rows(name):
    with open(os.path.join(ROOT, "evidence", name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class TheCopies(unittest.TestCase):
    def setUp(self):
        self.copies = [{k: float(v) for k, v in r.items()} for r in rows("five_copies.csv")]

    @unittest.skipUnless(importlib.util.find_spec("pandas"), "needs pandas")
    def test_the_first_copy_is_the_one_we_use(self):
        import five_copies
        got = five_copies.numbers([r["saving_now_for"] for r in rows("card_families.csv")])
        self.assertEqual({"copy": 1, **got}, self.copies[0])
        self.assertEqual(got["all_say_pay"], 0.091)   # the same as new_money.py: 24 families

    def test_the_texts(self):
        others, every = self.copies[1:], self.copies
        ends = lambda key, some=every: (min(r[key] for r in some), max(r[key] for r in some))
        dollars, percent = lambda x: "${:.2f} to ${:.2f}".format(*x), lambda x: "{:.0%} to {:.0%}".format(*x)
        gap = [r["bank_first_if_so"] - r["bank_first_if_not"] for r in every]
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f, open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as g:
            readme, notes = f.read(), g.read()
        for text in (f"is {dollars(ends('first_middle_price', others))} and not $5.07", f"{percent(ends('has_its_number'))} could pay and still have their number", f"against {percent(ends('bank_first_if_not'))} of the rest", f"everything says pay for {percent(ends('all_say_pay'))}"):
            self.assertTrue(text in readme, text)
        mean = lambda values: sum(values) / len(values)
        self.assertIn(f"(Ours is the lowest of the five. The average is ${mean([r['first_middle_price'] for r in every]):.2f}.)", readme)
        self.assertIn(f"that gap is {100 * mean(gap):.1f} points on average where ours is 18", readme)
        self.assertEqual(min(r["first_middle_price"] for r in every), 5.07)
        self.assertEqual([[f"{x:.0%}" for x in ends(key)] for key in ("first_better_paying", "second_better_paying", "bank_first_if_so")], [["89%", "90%"], ["52%", "53%"], ["29%", "30%"]])
        self.assertTrue("The gap in dddd is 12 to 17 points with the other four. We have 18, so ours is the biggest of the five." in notes)
        self.assertEqual((round(min(gap[1:]) * 100), round(max(gap[1:]) * 100), round(gap[0] * 100), max(gap)), (12, 17, 18, gap[0]))


if __name__ == "__main__":
    unittest.main()
