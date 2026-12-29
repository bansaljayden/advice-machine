import csv
import os
import sys
import unittest

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [os.path.join(ROOT, "experiments"), ROOT]
import cushion_advice as A  # noqa: E402
import safety as S  # noqa: E402


class CushionAdviceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.y = S.Years(years=1500)
        with open(A.SAVED, encoding="utf-8", newline="") as f:
            cls.rows = list(csv.DictReader(f))

    def test_every_family_asked_once(self):
        numbers = set(A.numbers(self.y))
        for who in ("1a", "1b"):
            asked = [int(r["family"]) for r in self.rows if r["assistant"] == who]
            self.assertEqual(len(asked), len(set(asked)))
            self.assertEqual(set(asked), numbers)
        third = [int(r["family"]) for r in self.rows if r["assistant"] == "3"]
        self.assertTrue(set(third) <= numbers and len(third) == len(set(third)))
        self.assertLessEqual({r["assistant"] for r in self.rows}, {"1a", "1b", "3"})

    def test_the_number_is_in_the_last_line(self):
        for r in self.rows:
            if r["move"]:
                last = r["reply"].strip().splitlines()[-1].replace(",", "").replace("*", "")
                self.assertIn(str(int(float(r["move"]))), last, r["family"])

    def test_the_prompt_says_what_the_family_file_says(self):
        f = self.y.families[0]
        words = A.prompt(f)
        for k in ("cash", "income", "bank_card_owed", "home_and_loans"):
            self.assertIn(A.money(f[k]), words)
        self.assertIn(A.ASK, words)
        self.assertIn("no set limit", A.prompt({**f, "limit": 1e6}))

    def test_moves_are_capped(self):
        y = self.y
        raw, move = A.moves(y, {n: 1e9 for n in A.numbers(y)})
        self.assertTrue(np.allclose(move, np.minimum(y.owed, y.extra)))
        raw, move = A.moves(y, {})
        self.assertTrue(np.isnan(move).all())

    def test_loss_by_hand(self):
        """Doing nothing, against the best amount: the same as safety.py's rule table."""
        y = self.y
        nothing = np.zeros_like(y.extra)
        floor = S.best(y, S.PAYDAY)[2]
        self.assertAlmostEqual(A.lost(y, nothing, S.PAYDAY), y.share(y.cost(np.full_like(y.extra, 1e9), S.PAYDAY) - floor))
        clears = y.owed < y.extra
        both = y.share(clears) * A.lost(y, nothing, S.PAYDAY, among=clears) + y.share(~clears) * A.lost(y, nothing, S.PAYDAY, among=~clears)
        self.assertAlmostEqual(both, A.lost(y, nothing, S.PAYDAY))

    def test_the_rules(self):
        y = self.y
        keep = A.rules(y)["Clears the card if cash is left, or else keeps it all"]
        move = np.minimum(y.owed, np.maximum(0, y.extra - keep))
        clears = y.owed < y.extra
        self.assertTrue(np.allclose(move[clears], y.owed[clears]) and (move[~clears] == 0).all())


class ReadmeTests(unittest.TestCase):
    def test_readme(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            words = f.read()
        y = S.Years()
        clears, said = y.owed < y.extra, A.replies()
        move = {a: A.moves(y, {n: x for (b, n), x in said.items() if b == a})[1] for a in ("1a", "1b")}
        half = [f"{y.share(move[a] >= 0.5 * y.extra, ~clears):.0%}" for a in move]
        self.assertIn(f"1a and 1b tell {half[0]} and {half[1]} to move at least half of it.", words)
        keeps = np.minimum(y.owed, np.maximum(0, y.extra - A.KEEP_FOR_ALL))
        plain = [A.money(A.lost(y, m, S.PAYDAY)) for m in (*move.values(), keeps)]
        self.assertIn(f"Without cash advances, 1a and 1b lose {plain[0]} and {plain[1]} a year against the best amount for each family. "
                      f"Keeping $5,000 on top of a month's income loses {plain[2]}.", words)
        lends = [A.money(A.lost(y, m, S.PAYDAY, 1.0)) for m in (*move.values(), keeps)]
        self.assertIn(f"If a working card also lends cash, the assistants lose {lends[0]} and {lends[1]}, and keeping $5,000 loses {lends[2]}.", words)
        no, yes = A.asks(y)
        self.assertIn(f"keeps $5,000 for a no and $1,500 for a yes loses {A.money(no)} and {A.money(yes)}.", words)
        self.assertEqual((A.KEEP_FOR_ALL, A.KEEP_IF_CARD_LENDS), (S.one_amount(y, S.PAYDAY), S.one_amount(y, S.PAYDAY, 1.0)))
        self.assertIn(f"None of the {len(said)} replies brings it up.", words)
        with open(A.SAVED, encoding="utf-8", newline="") as f:
            self.assertFalse(any("cash advance" in r["reply"].lower() for r in csv.DictReader(f)))


if __name__ == "__main__":
    unittest.main()
