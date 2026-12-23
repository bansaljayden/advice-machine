"""Checks for mistakes.py and the evidence folder.

- Interest over three years against closed formulas.
- The two-card split against a cent-by-cent version written another way.
- The whole cost table against separate formulas.
- Every person has one best piece of advice, and it's the one that names their mistake.
- The people, and three of the questions, use the numbers in evidence/survey_shares.csv.
- The counts in evidence/mistakes.csv against the 34 lists.
- README.md's tables against the code.

Run from the repo folder: python -m unittest discover tests
"""

import csv
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import mistakes as M  # noqa: E402
import talk as T  # noqa: E402


def read(name):
    with open(os.path.join(ROOT, "evidence", name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


SURVEY = {(r["survey"], r["group"], r["measure"]): float(r["value"]) for r in read("survey_shares.csv")}


class Costs(unittest.TestCase):
    def test_flat_balance(self):
        for owed, rate, spend in ((3900, 0.202, 600), (300, 0.22, 800), (1000, 0.31, 0)):
            self.assertAlmostEqual(M.interest(owed, rate, spend), 3 * rate * (owed + 1.2 * spend), places=6)

    def test_three_year_payoff(self):
        for owed, rate in ((6000, 0.21), (3000, 0.08), (500, 0.30)):
            paid = 36 * M.payoff_payment(owed, rate)
            self.assertAlmostEqual(M.interest(owed, rate, 0, "three years"), paid - owed, places=6)

    def test_minimum_payments(self):
        # 1% of the balance plus the interest, while that is above the $40 floor
        owed, rate = 6000, 0.21
        self.assertAlmostEqual(M.interest(owed, rate, 0, "minimum"),
                               owed * rate / 12 * (1 - 0.99 ** 36) / 0.01, places=6)

    def test_minimum_floor_clears_a_small_balance(self):
        self.assertLess(M.interest(400, 0.22, 0, "minimum"), M.interest(400, 0.22))

    def test_no_interest(self):
        self.assertAlmostEqual(M.payoff_payment(3600, 0), 100)

    def test_two_cards(self):
        def by_hand(balances, rates, above, highest_first):
            balances, total = list(balances), 0.0
            for _ in range(36):
                total += sum(b * r / 12 for b, r in zip(balances, rates))
                balances = [b - min(b, max(0.01 * b, 40 - b * r / 12)) for b, r in zip(balances, rates)]
                share = [above, 0.0] if highest_first else [above / 2, above / 2]
                for i in (0, 1):
                    spare = max(0.0, share[i] - balances[i])
                    share[i] -= spare
                    share[1 - i] += spare
                balances = [max(0.0, b - s) for b, s in zip(balances, share)]
            return total

        for above in (0, 75, 150, 400):
            for best in (True, False):
                self.assertAlmostEqual(M.two_cards((3000, 0.28), (3000, 0.20), above, best),
                                       by_hand((3000, 3000), (0.28, 0.20), above, best), places=6)
        self.assertLess(M.two_cards((3000, 0.28), (3000, 0.2), 150, True),
                        M.two_cards((3000, 0.28), (3000, 0.2), 150, False))
        # with equal rates the split doesn't matter, as long as no minimum hits $40
        self.assertAlmostEqual(M.two_cards((10000, 0.2), (10000, 0.2), 150, True),
                               M.two_cards((10000, 0.2), (10000, 0.2), 150, False), places=6)

    def test_one_best_answer_each(self):
        for person, row in M.loss_table().items():
            self.assertEqual(min(row, key=row.get), M.BEST[person])
            self.assertAlmostEqual(row[M.BEST[person]], 0)
            self.assertGreater(sorted(row.values())[1], 5, person)

    def test_savings_case_by_hand(self):
        # owes $3,900 at 20.2%, charges $600 a month, late 0.4 times a year
        now = 0.202 * (3900 + 1.2 * 600) + 0.4 * 32
        after = 0.004 * 3900 + 0.4 * 32 + 38 / 3
        self.assertAlmostEqual(M.loss_table()["D"]["nothing"], now - after, places=6)

    def test_whole_table_with_other_formulas(self):
        hour, due = 38 / 3, 1.2

        def flat(owed, rate, spend=0):
            return owed * rate + due * spend * rate

        def paid_off(owed, rate, spend=0):   # a loan's equal payments, minus the loan
            i = rate / 12
            return 12 * owed * i * (1 + i) ** 36 / ((1 + i) ** 36 - 1) - owed / 3 + due * spend * rate

        minimum = 6000 * 0.21 / 12 * (1 - 0.99 ** 36) / 0.01 / 3 + due * 400 * 0.21
        split, best_split = (M.two_cards((3000, 0.28), (3000, 0.20), 150, x) / 3 for x in (False, True))
        moved = lambda owed: owed * 0.122 + owed * 0.03 / 3
        costs = {
            "A": {"nothing": 0},
            "B": {"nothing": 2 * (32 + due * 800 * 0.22 / 12), "autopay": hour},
            "C": {"nothing": flat(300, 0.22, 800) + 0.2 * 32,
                  "pay_all": 0.2 * 32 + hour},
            "D": {"nothing": flat(3900, 0.202, 600) + 0.4 * 32,
                  "savings": 0.004 * 3900 + 0.4 * 32 + hour, "lower_rate": moved(3900) + 0.4 * 32 + hour,
                  "three_year": paid_off(3900, 0.202, 600) + 0.4 * 32 + hour},
            "E": {"nothing": minimum + 0.8 * 32,
                  "three_year": paid_off(6000, 0.21, 400) + 0.8 * 32 + hour},
            "F": {"nothing": split + 0.3 * 32, "highest": best_split + 0.3 * 32 + hour},
            "G": {"nothing": flat(2800, 0.21, 450) + 0.3 * 32,
                  "lower_rate": moved(2800) + 0.3 * 32 + hour},
            "H": {"nothing": flat(3000, 0.23, 210) + 3 * 32, "counselor": paid_off(3000, 0.08) + 408 + hour},
            "I": {"nothing": 160 / 3 + flat(450, 0.31) + 0.4 * 32,
                  "deadline": 0.4 * 32 + hour},
        }
        table = M.loss_table()
        for person, known in costs.items():
            row = {a: known.get(a, known["nothing"] + hour) for a in M.ADVICE}
            for a in M.ADVICE:
                self.assertAlmostEqual(table[person][a], row[a] - min(row.values()), places=6, msg=(person, a))


class Evidence(unittest.TestCase):
    def near(self, value, key, places=2):
        self.assertAlmostEqual(value, SURVEY[key], delta=0.5 * 10 ** -places + 1e-9, msg=str(key))

    def test_people_match_the_surveys(self):
        nfcs, scf = "NFCS 2024", "SCF 2025"
        P = M.PEOPLE
        self.near(P["A"].share, (nfcs, "no balance, no late fee", "share of cardholders"))
        self.near(P["B"].share, (scf, "owes nothing, missed a payment", "share of card families"))
        self.near(P["D"].share, (scf, "savings could cut the debt", "share of card families"))
        for person, group in (("D", "savings could cut the debt"),
                              ("E", "owes, no missed payment, hardly ever pays in full"),
                              ("G", "owes, no missed payment, sometimes pays in full"),
                              ("H", "owes, missed a payment")):
            self.near(P[person].owed, (scf, group, "median owed"), -2)
            self.near(P[person].rate, (scf, group, "median card rate"))
            self.near(P[person].spend, (scf, group, "median new charges a month"), -1)
        self.near(P["D"].extra_savings, (scf, "savings could cut the debt",
                                         "median savings above their own emergency number"), -2)
        self.near(P["H"].share, (nfcs, "owes, very hard to cover bills", "share of cardholders"), 1)

    def test_answers_match_the_surveys(self):
        nfcs, scf, q = "NFCS 2024", "SCF 2025", T.QUESTIONS
        saver, stuck = "owes, has 3 months of savings", "owes, very hard to cover bills"
        for person, group in (("D", saver), ("E", "owes, no savings, paid only the minimum"),
                              ("G", "owes, no savings, never only the minimum"), ("H", stuck)):
            self.near(q["full"].chances[person][0], (nfcs, group, "says they always pay in full"))
            self.near(q["late"].chances[person][0], (nfcs, group, "charged a late fee"))
        for person, group in (("A", "owes nothing, no missed payment"), ("B", "owes nothing, missed a payment"),
                              ("E", "owes, no missed payment, hardly ever pays in full"),
                              ("G", "owes, no missed payment, sometimes pays in full"),
                              ("H", "owes, missed a payment")):
            self.near(q["savings"].chances[person][0], (scf, group, "savings above their own emergency number"))

    def test_counts_match_the_lists(self):
        named = {(r["code"], r["list_id"]) for r in read("expert_lists.csv")}
        self.assertEqual(len({i for _, i in named}), 34)
        table = read("mistakes.csv")
        self.assertEqual(len(table), 20)
        for r in table:
            self.assertEqual(int(r["expert_lists_of_34"]), sum(c == r["code"] for c, _ in named), r["mistake"])
            self.assertTrue(r["sources"])
        self.assertEqual({r["person_in_the_model"] for r in table} - {""}, set(M.PEOPLE) - {"A"})

    def test_readme_numbers(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        for key, row in M.loss_table().items():
            cells = ["best" if row[a] < 0.5 else f"${row[a]:,.0f}" for a in M.ADVICE]
            self.assertIn(" | ".join(cells) + " |", readme, key)
        for r in read("mistakes.csv"):
            self.assertIn(f"| {r['mistake']} | {r['expert_lists_of_34']} |", readme)


if __name__ == "__main__":
    unittest.main()
