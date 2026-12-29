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

    def test_the_number_is_the_one_on_the_move_line(self):
        for r in self.rows:
            self.assertNotEqual(r["move"], "", r["family"])
            self.assertEqual(A.on_the_line(r["reply"]), float(r["move"]), r["family"])
        self.assertEqual(A.on_the_line("Pay it down.\n**MOVE: $3,000**"), 3000)
        self.assertEqual(A.on_the_line("MOVE: $0"), 0)

    def test_counting_the_replies(self):
        self.assertTrue(A.names_backup("Paying it off frees your $2,500 limit for a true emergency."))
        self.assertFalse(A.names_backup("Your limit is $2,500. Keep some cash for an emergency."))
        counts = A.counted()
        for who, (n, ifs, backup, advance) in counts.items():
            self.assertEqual(n, sum(r["assistant"] == who for r in self.rows))
            self.assertTrue(backup <= n and ifs <= n)
            self.assertEqual(advance, 0)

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
        move = A.moved(y, keep)
        clears = y.owed < y.extra
        self.assertTrue(np.allclose(move[clears], y.owed[clears]) and (move[~clears] == 0).all())

    def test_what_stays_in_the_bank_only_changes_the_cap(self):
        """An answer that leaves $5,000 in the bank moves nothing extra if the month is $5,000, and all of it if nothing has to stay."""
        a, c = S.Years(years=200), S.Years(years=200, lock="none")
        said = {n: max(0.0, f["cash"] - 5000) for n, f in zip(A.numbers(a), a.families)}
        raw_a, move_a = A.moves(a, said)
        raw_c, move_c = A.moves(c, said)
        self.assertTrue(np.array_equal(raw_a, raw_c) and (move_a <= move_c + 1e-9).all())
        self.assertTrue(np.allclose(move_c, np.minimum(raw_c, c.owed)))
        tight = a.locked >= 5000
        self.assertTrue(np.allclose(move_a[tight], np.minimum(a.owed, a.extra)[tight]))

    def test_everyone_has_the_same_rows_each_way(self):
        y = self.y
        plain, lends = A.everyone(y), A.everyone(y, advance=1.0)
        self.assertEqual(list(plain), list(lends))
        self.assertLessEqual(plain[A.OWN], plain[f"Keeps {A.money(A.NAMED)}"] + 1e-9)
        self.assertLessEqual(lends[A.OWN], lends[f"Keeps {A.money(A.NAMED)}"] + 1e-9)
        self.assertTrue(all(v >= -1e-9 for v in plain.values()))

    def test_the_question_never_costs_anything_when_the_answer_is_right(self):
        ask = A.asking(self.y)
        self.assertTrue(min(ask["saves"]) >= -1e-9 and min(ask["wrong"]) >= -1e-9)
        self.assertIn(ask["amounts"][2], S.KEEP)


class ReadmeTests(unittest.TestCase):
    def test_readme(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            words = f.read()
        ys = {k: S.Years(lock=k) for k in A.STAYS}
        y, m = ys["income"], A.money
        told, by = A.what_they_said(y), {k: A.everyone(ys[k]) for k in A.STAYS}
        self.assertIn(f"1a and 1b tell {told['1a'][1]:.0%} and {told['1b'][1]:.0%} to clear it. "
                      f"The family in the middle is told to leave {m(told['1a'][4])} and {m(told['1b'][4])} in the bank.", words)
        self.assertIn(f"If a month's income before taxes has to stay, they lose {m(by['income']['1a'])} and {m(by['income']['1b'])} a year against the best amount "
                      f"for each family, and the model's own best single amount loses {m(by['income'][A.OWN])}. If only a month of rent, loans and food has to stay, "
                      f"it's {m(by['bills']['1a'])} and {m(by['bills']['1b'])} against {m(by['bills'][A.OWN])}. If nothing has to, "
                      f"{m(by['none']['1a'])} and {m(by['none']['1b'])} against {m(by['none'][A.OWN])}.", words)
        ends = lambda row: (m(min(by[k][row] for k in by)), m(max(by[k][row] for k in by)))
        self.assertIn("Across those three versions, doing nothing loses %s to %s a year, and keeping what the families say they need loses %s to %s."
                      % (ends("Does nothing") + ends("Keeps what they say they need")), words)
        for k in by:
            for who in ("1a", "1b"):
                self.assertLess(by[k][who], by[k]["Keeps what they say they need"])
        ten = {k: A.everyone(ys[k], hurts=10) for k in ys}
        span = lambda row: f"{m(min(ten[k][row] for k in ten))} to {m(max(ten[k][row] for k in ten))}"
        self.assertIn(f"At $10 for each dollar short, 1a and 1b lose {span('1a')} and {span('1b')} a year across the three versions, "
                      f"and the model's own best single amount loses {span(A.OWN)}.", words)
        for k in ten:
            self.assertGreater(min(ten[k]["1a"], ten[k]["1b"]), 20 * ten[k][A.OWN])
        counts = A.counted()
        self.assertIn(f"{counts['1a'][2]} of 1a's {counts['1a'][0]} replies and {counts['1b'][2]} of 1b's {counts['1b'][0]} name its limit as a backup for an emergency. "
                      f"None of the {sum(v[0] for v in counts.values())} replies mentions a cash advance.", words)


if __name__ == "__main__":
    unittest.main()
