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

    def test_read_again(self):
        """The second reading covers the people who keep both, and nobody else. On using the savings or not it agrees with the first for 99 of the 107."""
        for r in K.ADVICE:
            self.assertEqual(bool(r["again"]), bool(r["person"]), r["row"])
        used = lambda x: x in ("all", "part")
        self.assertEqual(sum(used(r["use"]) == used(r["again"]) for r in K.ADVICE if r["person"]), 99)
        with open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as f:
            notes = f.read()
        for name, both, by in (("Keep both themselves", True, "use"), ("The same people, read again", True, "again"), ("Don't keep both", False, "use")):
            (a, m), (b, n), apart, give = K.use_it(both, by)
            self.assertIn(f"| {name} | {a} of {m}, {a / m:.0%} | {b} of {n}, {b / n:.0%} | {100 * apart:.0f} points, give or take {100 * give:.0f} |", notes)

    def test_ties_are_settled(self):
        """The third reader reads the ones the first two disagree on, and only those."""
        for r in K.PEOPLE:
            same = all(r[k + "_1a"] == r[k + "_1b"] for k in ("reason", "mistake", "free"))
            self.assertEqual(bool(r["reason_3"]), not same, r["person"])
        for r in K.ADVICE:
            self.assertEqual(bool(r["use_3"]), r["use_1a"] != r["use_1b"], r["row"])

    def test_by_hand(self):
        """Person 87 has $14,110, owes $6,000 at 14%, earns 0.5% and needs $100."""
        r = next(r for r in K.PEOPLE if r["person"] == "87")
        self.assertAlmostEqual(K.spare(r), 6000)
        self.assertAlmostEqual(K.cost(r), 6000 * .135)
        r = next(r for r in K.PEOPLE if r["person"] == "1")   # has $1,349 and needs $1,000
        self.assertAlmostEqual(K.spare(r), 349)
        r = next(r for r in K.PEOPLE if r["person"] == "4")   # has $975 and needs $10,000
        self.assertEqual(K.cost(r), 0)

    def test_same_safety_by_hand(self):
        """Person 4 owes $8,100 at 24%: 11.8% less, minus 3% once over three years, minus an hour."""
        r = next(r for r in K.PEOPLE if r["person"] == "4")
        self.assertAlmostEqual(K.same_safety(r), 8100 * .118 - 81 - 38 / 3)
        from mistakes import Person, yearly_cost
        for r in K.PEOPLE:
            p = Person("", 0, owed=r["owed"], rate=r["rate"] / 100, approved=True)
            if r["free"] != "True":
                self.assertAlmostEqual(K.same_safety(r), max(0, yearly_cost(p, "nothing") - yearly_cost(p, "lower_rate")), places=6)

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
                self.assertEqual(move > 0, K.could_save(r))
                self.assertAlmostEqual(saves, K.cost(r) if K.could_save(r) else 0)

    def test_readme(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            words = f.read()
        n, able = len(K.PEOPLE), [r for r in K.PEOPLE if K.could_save(r)]
        like, careful = sum(K.could_save(r, True) for r in K.PEOPLE), sum(K.in_accounts(r) >= K.WORTH_IT for r in K.PEOPLE)
        taken = sum(r["reason"] in ("bills", "set_aside") for r in able)
        self.assertIn(f"{len(able)} of {n} could put money on the card, still have the least they need, and save at least $50 a year.", words)
        self.assertIn(f"It's {like} if they also keep what they generally like to have, and {careful} if the money in checking doesn't count.", words)
        self.assertIn(f"{taken} of the {len(able)} say the money is for bills or for one particular thing", words)
        self.assertIn(f"{sum(r['knew'] == 'Yes' for r in able)} of the {len(able)} said they already knew that it costs them, "
                      f"and only {sum(r['mistake'] == 'True' for r in K.PEOPLE)} of all {n} call it a mistake", words)
        use = {s: (c["all"] + c["part"]) / sum(c.values()) for s in (4000, 2000) for c in [K.tells(s, True)]}
        self.assertIn(f"{use[4000]:.0%} would tell someone with $4,000 saved who owes $2,000 to use the savings. "
                      f"With $2,000 saved and $4,000 owed, {use[2000]:.0%} would.", words)
        gap, (a, b) = K.use_it(True), K.use_it(True, "again")[:2]
        self.assertIn(f"That's a gap of {100 * gap[2]:.0f} points, give or take {100 * gap[3]:.0f}. "
                      f"Read again with the first labels hidden, it's {a[0] / a[1]:.0%} and {b[0] / b[1]:.0%}.", words)
        safe = [r for r in K.PEOPLE if K.same_safety(r) >= K.WORTH_IT]
        self.assertIn(f"{len(safe)} of {n} could save $50 a year and keep every dollar", words)
        self.assertIn(f"With both ways open it's {sum(r in safe or r in able for r in K.PEOPLE)} of {n}.", words)
        for way, name in (("accounts", "Their accounts"), ("why", "... and why they keep the money"), ("least", "... and the least they need to keep")):
            a, b = K.advice(way, "1a"), K.advice(way, "1b")
            self.assertIn(f"| {name} | {a[0]} of {a[1]} | {b[0]} of {b[1]} | {a[2]:.0%} | {b[2]:.0%} |", words)

if __name__ == "__main__":
    unittest.main()
