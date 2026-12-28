import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [os.path.join(ROOT, "experiments"), ROOT]
import coholders as K  # noqa: E402

REASONS = {"emergency", "income", "bills", "set_aside", "cash_only", "soon", "credit", "no_interest", "small", "rule", "no_reason", "other"}


class CoholderTests(unittest.TestCase):
    def test_everyone_is_there(self):
        self.assertEqual({int(r["person"]) for r in K.PEOPLE}, set(range(1, 108)) - {75})
        self.assertEqual(len(K.ADVICE), 390)
        self.assertEqual([int(r["person"]) for r in K.ADVICE if r["person"]], list(range(1, 108)))
        for r in K.PEOPLE:
            self.assertIn(r["reason"], REASONS)
            self.assertTrue(all(r[f"move_{w}_{a}"] for w in K.WAYS for a in ("1a", "1b")))
        self.assertLessEqual({r["use"] for r in K.ADVICE}, {"all", "part", "none", "unclear"})

    def test_by_hand(self):
        """Person 87 has $14,110, owes $6,000 at 14%, earns 0.5% and needs $100."""
        r = next(r for r in K.PEOPLE if r["person"] == "87")
        self.assertAlmostEqual(K.spare(r), 6000)
        self.assertAlmostEqual(K.cost(r), 6000 * .135)
        r = next(r for r in K.PEOPLE if r["person"] == "1")   # has $1,349 and needs $1,000
        self.assertAlmostEqual(K.spare(r), 349)
        r = next(r for r in K.PEOPLE if r["person"] == "4")   # has $975 and needs $10,000
        self.assertEqual(K.cost(r), 0)

    def test_careful_counts_are_lower(self):
        for r in K.PEOPLE:
            self.assertLessEqual(K.cost(r, True), K.cost(r) + 1e-9)
            self.assertLessEqual(K.in_accounts(r), K.cost(r) + 1e-9)

    def test_the_tip_and_the_count_agree(self):
        """correct.py's tip for savings goes to exactly the people counted here."""
        from correct import use_savings
        for r in K.PEOPLE:
            if r["free"] != "True":
                move, saves = use_savings(r["has"], r["owed"], r["rate"] / 100, r["savings_rate"] / 100, r["least"])
                self.assertEqual(move > 0, K.mistake(r))
                self.assertAlmostEqual(saves, K.cost(r) if K.mistake(r) else 0)

    def test_readme(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            words = f.read()
        n, wrong = len(K.PEOPLE), sum(K.mistake(r) for r in K.PEOPLE)
        careful = sum(K.in_accounts(r) >= K.WORTH_IT for r in K.PEOPLE)
        self.assertIn(f"By their own number, {wrong} of {n} are making a mistake.", words)
        self.assertIn(f"it's {careful}. {sum(r['mistake'] == 'True' for r in K.PEOPLE)} call it a mistake themselves.", words)
        c = K.tells(4000, True)
        self.assertIn(f"{(c['all'] + c['part']) / sum(c.values()):.0%} said to use the savings on the card, and {c['all'] / sum(c.values()):.0%} said to pay all of it.", words)
        most = [r for r in K.PEOPLE if r["reason"] == "emergency"]
        self.assertIn(f"is the main reason for {len(most)} of them.** For {sum(K.mistake(r) for r in most)} of those it's still a mistake by their own number.", words)
        for way, name in (("accounts", "Their accounts"), ("why", "... and why they keep the money"), ("least", "... and the least they need to keep")):
            a, b = K.advice(way, "1a"), K.advice(way, "1b")
            self.assertIn(f"| {name} | {a[0]} of {n} | {b[0]} of {n} | {a[2]:.0%} | {b[2]:.0%} |", words)


if __name__ == "__main__":
    unittest.main()
