"""Checks for mistakes.py and the evidence folder.

- Interest over three years against closed formulas.
- The two-card split against a cent-by-cent version written another way.
- The whole cost table against separate formulas.
- Every person has one best piece of advice, and it's the one that names their mistake.
- The people, and four of the questions, use the numbers in evidence/survey_shares.csv.
- The counts in evidence/mistakes.csv against the 34 lists.
- README.md's tables against the code, and its table of ratings against evidence/ai_judges.csv.

Run from the repo folder: python -m unittest discover tests
"""

import csv
import math
import os
import re
import sys
import unittest
from statistics import mean, median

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

    def test_buying_elsewhere(self):
        def by_hand(owed, rate, spend):
            """Bill by bill: pay what went to interest before, and never less than the card's minimum."""
            before, charged = (owed + 1.2 * spend) * rate / 12, 0.0
            for _ in range(36):
                bill = owed * (1 + rate / 12)
                charged += bill - owed
                owed = bill - min(bill, max(before, 40, bill - 0.99 * owed))
            return charged

        for owed, rate, spend in ((600, 0.19, 1000), (3900, 0.202, 600), (4000, 0.21, 400), (300, 0.22, 800),
                                  (600, 0.19, 9000)):
            self.assertAlmostEqual(M.bought_elsewhere(owed, rate, spend), by_hand(owed, rate, spend), places=6)
        # with nothing new to move, all that's left is the minimum payment
        self.assertAlmostEqual(M.bought_elsewhere(6000, 0.21, 0), M.interest(6000, 0.21, 0, "minimum"), places=6)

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

        def elsewhere(owed, rate, spend):
            """The card's minimum (1% plus interest) for n months, until the old interest bill is the bigger payment."""
            i = rate / 12
            pay = (owed + due * spend) * i
            n = math.ceil(math.log(pay / ((0.01 + i) * owed)) / math.log(0.99))
            left, rest = owed * 0.99 ** n, 36 - n
            end = left * (1 + i) ** rest - pay * ((1 + i) ** rest - 1) / i
            self.assertTrue(0 < n < 36 and end > 0)
            return (owed * i * (1 - 0.99 ** n) / 0.01 + rest * pay - (left - end)) / 3

        falling = 7000 * 0.22 / 12 * (1 - 0.99 ** 36) / 0.01 / 3
        whole = int(math.log(1 / (1 - 600 * 0.19 / 12 / 40)) / math.log(1 + 0.19 / 12))   # J pays the $40 minimum
        rest = 600 * (1 + 0.19 / 12) ** whole - 40 * ((1 + 0.19 / 12) ** whole - 1) / (0.19 / 12)
        cleared = (whole * 40 + rest * (1 + 0.19 / 12) - 600) / 3
        self.assertEqual(whole + 1, 18)
        split, best_split = (M.two_cards((3000, 0.28), (3000, 0.20), 150, x) / 3 for x in (False, True))
        moved = lambda owed: owed * 0.122 + owed * 0.03 / 3
        costs = {
            "A": {"nothing": 0},
            "B": {"nothing": 2 * (32 + due * 800 * 0.22 / 12), "autopay": hour},
            "C": {"nothing": flat(300, 0.22, 800) + 0.2 * 32,
                  "pay_all": 0.2 * 32 + hour},
            "D": {"nothing": flat(3900, 0.202, 600) + 0.4 * 32,
                  "savings": 0.004 * 3900 + 0.4 * 32 + hour, "lower_rate": moved(3900) + 0.4 * 32 + hour,
                  "three_year": paid_off(3900, 0.202, 600) + 0.4 * 32 + hour,
                  "separate": elsewhere(3900, 0.202, 600) + 0.4 * 32 + hour},
            "E": {"nothing": falling + due * 300 * 0.22 + 0.8 * 32,
                  "three_year": paid_off(7000, 0.22, 300) + 0.8 * 32 + hour,
                  "separate": falling + 0.8 * 32 + hour},
            "F": {"nothing": split + 0.3 * 32, "highest": best_split + 0.3 * 32 + hour},
            "G": {"nothing": flat(4000, 0.21, 400) + 0.3 * 32,
                  "lower_rate": moved(4000) + 0.3 * 32 + hour,
                  "separate": elsewhere(4000, 0.21, 400) + 0.3 * 32 + hour},
            "H": {"nothing": flat(3000, 0.23, 210) + 3 * 32, "counselor": paid_off(3000, 0.08) + 408 + hour},
            "I": {"nothing": 160 / 3 + flat(450, 0.31) + 0.4 * 32,
                  "deadline": 0.4 * 32 + hour},
            "J": {"nothing": flat(600, 0.19, 1000) + 0.3 * 32,
                  "lower_rate": moved(600) + 0.3 * 32 + hour,
                  "separate": cleared + 0.3 * 32 + hour},
        }
        table = M.loss_table()
        for person, known in costs.items():
            row = {a: known.get(a, known["nothing"] + hour) for a in M.ADVICE}
            for a in M.ADVICE:
                self.assertAlmostEqual(table[person][a], row[a] - min(row.values()), places=6, msg=(person, a))

        # with the extra tip: E also saves the interest on new purchases, and J's problem is solved
        both = T.losses_with_also()
        for person in M.PEOPLE:
            for a in M.ADVICE:
                if a not in T.WITH_ALSO or person not in "DEGJ":
                    self.assertAlmostEqual(both[person][a], table[person][a], places=6, msg=(person, a))
        self.assertAlmostEqual(both["E"]["three_year"], -due * 300 * 0.22, places=6)
        for person, a in (("D", "highest"), ("E", "savings"), ("G", "savings"), ("J", "savings"), ("J", "three_year")):
            self.assertAlmostEqual(both[person][a], table[person]["separate"], places=6, msg=(person, a))
        self.assertAlmostEqual(both["D"]["three_year"], table["D"]["three_year"] - due * 600 * 0.202, places=6)
        for person, a in (("D", "savings"), ("D", "lower_rate"), ("G", "lower_rate"), ("J", "lower_rate")):
            self.assertAlmostEqual(both[person][a], table[person][a], places=6, msg=(person, a))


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
                              ("E", "mostly old debt, hardly ever pays in full"),
                              ("G", "mostly old debt, sometimes pays in full"),
                              ("H", "owes, missed a payment"),
                              ("J", "mostly new purchases, doesn't usually pay in full")):
            self.near(P[person].owed, (scf, group, "median owed"), -2)
            self.near(P[person].rate, (scf, group, "median card rate"))
            self.near(P[person].spend, (scf, group, "median new charges a month"), -1)
        self.near(P["D"].extra_savings, (scf, "savings could cut the debt",
                                         "median savings above their own emergency number"), -2)
        self.near(P["H"].share, (nfcs, "owes, very hard to cover bills", "share of cardholders"), 1)
        for person, group in (("C", "mostly new purchases, almost always pays in full"),
                              ("E", "mostly old debt, hardly ever pays in full"),
                              ("G", "mostly old debt, sometimes pays in full"),
                              ("J", "mostly new purchases, doesn't usually pay in full")):
            self.near(P[person].share, (scf, group, "share of card families"))

    def test_answers_match_the_surveys(self):
        nfcs, scf, q = "NFCS 2024", "SCF 2025", T.QUESTIONS
        saver, stuck = "owes, has 3 months of savings", "owes, very hard to cover bills"
        for person, group in (("D", saver), ("E", "owes, no savings, paid only the minimum"),
                              ("G", "owes, no savings, never only the minimum"),
                              ("J", "owes, no savings, never only the minimum"), ("H", stuck)):
            self.near(q["full"].chances[person][0], (nfcs, group, "says they always pay in full"))
            self.near(q["late"].chances[person][0], (nfcs, group, "charged a late fee"))
        for person, group in (("A", "owes nothing, no missed payment"), ("B", "owes nothing, missed a payment"),
                              ("E", "mostly old debt, hardly ever pays in full"),
                              ("G", "mostly old debt, sometimes pays in full"),
                              ("J", "mostly new purchases, doesn't usually pay in full"),
                              ("H", "owes, missed a payment")):
            self.near(q["savings"].chances[person][0], (scf, group, "savings above their own emergency number"))
        for person, group in (("A", "owes nothing, no missed payment"), ("B", "owes nothing, missed a payment"),
                              ("C", "mostly new purchases, almost always pays in full"),
                              ("D", "savings could cut the debt"), ("H", "owes, missed a payment"),
                              ("J", "mostly new purchases, doesn't usually pay in full")):
            self.near(q["bigger"].chances[person][0], (scf, group, "new charges were more than what they still owed"))

    def test_counts_match_the_lists(self):
        named = {(r["code"], r["list_id"]) for r in read("expert_lists.csv")}
        self.assertEqual(len({i for _, i in named}), 34)
        table = read("mistakes.csv")
        self.assertEqual(len(table), 21)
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

    def test_readme_sentences(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            readme = f.read()

        def bills(owed, pay, rate=0.19):
            """Pay the same amount every month. Returns the number of bills and the interest a year over three years."""
            n = interest = 0
            while owed > 1e-9:
                charge = owed * rate / 12
                interest += charge * (n < 36)
                owed, n = max(0, owed + charge - pay), n + 1
            return n, interest / 3

        weeks = 1000 * 21 / 30
        (months, after), (slow, _) = bills(600, 40), bills(600 + weeks, 40)
        self.assertEqual((months, round(slow / 12)), (18, 4))
        table, scf = M.loss_table(), lambda group, what: SURVEY["SCF 2025", group, what]
        saves = {p: f"${table[p]['nothing'] + M.EFFORT:.0f}" for p in "DEGHJ"}
        real = {p: f"${scf(group, 'median saved by the right advice, a year'):.0f}" for p, group in (
            ("D", "savings could cut the debt"), ("E", "mostly old debt, hardly ever pays in full"),
            ("G", "mostly old debt, sometimes pays in full"), ("H", "owes, missed a payment"),
            ("J", "mostly new purchases, doesn't usually pay in full"))}
        total = lambda what: f"${scf('everyone with a card', what + ', all families, $ billions a year')} billion"
        fresh = "interest on new purchases, of those who owe"
        for sentence in (
                f"the interest falls from ${0.19 * (600 + 1.2 * 1000):.0f} to about ${after:.0f} a year, and the $600 is "
                "gone in a year and a half",
                f"about ${weeks:.0f}, are still on the card and have to be covered once. Without that money it takes "
                "about four years",
                f"about ${100 * 0.19 * 1.2 / 12:.0f} on every $100 of purchases",
                f"The right advice saves D {saves['D']} a year, against {real['D']} for the median family. For E it's "
                f"{saves['E']} against {real['E']}, for H {saves['H']} against {real['H']}, and for J {saves['J']} against "
                f"{real['J']}. G is close, {saves['G']} against {real['G']}.",
                f"The interest on those new purchases is about {total(fresh + ' and have a bank card')} a year",
                f"{total(fresh + ' and could pay for them from the bank')} of it is from families",
                f"they make up just {total(fresh + ' on their only card')} of the total",
                f"They'd add about {total(fresh + ' on store cards only, at a 30% rate')}",
                f"It costs families about {total('interest that savings could stop')} a year",
                f"${scf('owes, has a bank card', 'median interest on new purchases, a year'):.0f} for the typical family "
                "that owes",
                f"{scf('mostly new purchases, doesn' + chr(39) + 't usually pay in full', 'two or more bank cards, or a month of new charges in the bank'):.0%} "
                "of families like J have a second bank card or a month of purchases in the bank"):
            self.assertIn(sentence, readme)

    def test_readme_counts_of_answers(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        rows = read("ai_judges.csv")
        missing = {n: [r["problem_or_confidence"] for r in rows if r["part"] == "missing mistake" and r["round"] == n]
                   for n in "13"}
        still = sum("purchas" in x for x in missing["1"])
        over = sum(bool(re.search("more than (they|you) (earn|can)|beyond what they can repay", x)) for x in missing["3"])
        self.assertIn(f"{still} of {len(missing['1'])} readings named the same missing mistake", readme)
        self.assertIn(f"{over} of {len(missing['3'])} named spending more than you earn", readme)
        for_h = [r["instead"].lower() for r in rows if r["round"] == "3" and r["part"] == "talk" and r["item"] == "H"]
        self.assertEqual([sum(word in x for x in for_h) for word in ("hardship", "stop")], [5, 5])
        self.assertIn(f"{sum(map(bool, for_h))} of the {len(for_h)} second readings would add something. Five of those said "
                      "to ask the card company about a hardship plan, and five said to stop using the card.", readme)

    def test_readme_ratings(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            part = f.read().split("### What language models say about the talks")[1].split("\n### ")[0]
        table = {line[2]: [c.strip() for c in line.split("|")[3:-1]] for line in part.splitlines()
                 if line.startswith("| ") and line[3] in ". " and "%" in line}
        self.assertEqual("".join(table), "ABCDEFGHI")
        rows = read("ai_judges.csv")
        both = ("1a", "1b", "1c", "3")
        first, last = ([r for r in rows if r["part"] == "talk" and r["round"] == n and r["model"] in both] for n in "13")
        self.assertEqual({r["advice_right"] for r in first + last}, {"yes", "partly"})
        right = lambda some: sum(r["advice_right"] == "yes" for r in some)
        self.assertEqual((right(first), right(last)), (56, 56))
        for talk, (guess, often, old, new) in table.items():
            was, now = ([r for r in some if r["item"] == talk] for some in (first, last))
            self.assertEqual((len(was), len(now)), (12, 12))
            by = {m: median(float(r["percent"]) for r in now if r["model"] == m) for m in both}
            middle = (mean(by[m] for m in both[:3]) + by["3"]) / 2
            self.assertEqual(guess, f"{middle:.0f}% ({min(by.values()):g} to {max(by.values()):g})", talk)
            self.assertEqual((int(often), int(old), int(new)),
                             (sum(r["seen_by_counselor"] == "often" for r in now), right(was), right(now)), talk)


if __name__ == "__main__":
    unittest.main()
