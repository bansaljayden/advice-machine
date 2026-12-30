"""python -m unittest tests.test_fills_up_again"""

import contextlib
import csv
import io
import os
import re
import sys
import unittest

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "experiments"))

import fills_up_again as M  # noqa: E402
import how_sure as H  # noqa: E402
import in_dollars as D  # noqa: E402
import number_or_price as N  # noqa: E402
import safety as S  # noqa: E402


class TheModel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.y = S.Years(years=300)
        cls.aside, cls.some = M.bills(cls.y), np.flatnonzero(cls.y.most() > 0)[::40]

    def test_if_the_card_stays_paid_every_year_is_the_old_one(self):
        keep, pay, saves = H.what_paying_does(self.y, self.aside)
        kept, plan = M.keep(self.y, self.aside), M.pay(self.y, self.aside, 1.0, True)
        for year in range(M.YEARS):
            np.testing.assert_allclose(kept[0, year], keep)
            np.testing.assert_allclose(plan[0, year], pay)
            np.testing.assert_allclose(plan[2, year] - kept[2, year], saves, atol=1e-6)
        np.testing.assert_allclose(plan, M.pay(self.y, self.aside, 1.0, False))

    def one_year(self, i, gone, off, room=None):
        """The dollars short and the interest saved, one made-up year at a time."""
        y, short, card = self.y, 0.0, 0.0
        limit = y.limit[i] if room is None else min(y.limit[i], y.owed[i] - y.most()[i] + room)
        for k in range(y.years):
            cash, need, bill = max(0, y.cash[i] - self.aside[i] - gone), y.cash_costs[i, k], y.card_costs[i, k]
            free = max(0, limit - y.owed[i] + off) * y.has_card[i, k]
            put = min(max(0, bill - max(0, cash - need)), free)
            short += max(0, need - cash) + max(0, bill - max(0, cash - need) - free)
            card += put
        return short / y.years, y.rate[i] * (off - card / y.years / 2) - y.savings * gone

    def test_one_family_at_a_time(self):
        for left, built, room in ((0.65, True, None), (0.65, False, None), (M.RIGHT_BACK, False, 1000), (M.HALF, True, 0)):
            plan = M.pay(self.y, self.aside, left, built, room, years=2)
            for i in self.some:
                paid = self.y.most()[i]
                for year in range(2):
                    each = []
                    for quarter in range(4):
                        back = paid * (1 - left ** (year + quarter / 4 + 0.125))
                        back = back if room is None else min(back, room)
                        each.append(self.one_year(i, paid - back if built else paid, paid - back, room))
                    np.testing.assert_allclose(plan[1:, year, i], np.mean(each, axis=0), atol=1e-6)

    def test_what_has_to_be_left(self):
        least, kept = M.has_to_be_left(self.y, self.aside), M.cost(M.keep(self.y, self.aside))
        wins = lambda left: M.cost(M.pay(self.y, self.aside, left, False)) < kept
        never = least == 2
        self.assertFalse(wins(np.ones_like(least))[never].any())
        self.assertTrue(wins(np.minimum(1, least))[~never].all())
        self.assertFalse(wins(np.clip(least - 2 ** -8, 0, 1))[~never].any())

    def test_a_smaller_share_left_is_never_better(self):
        costs = [M.cost(M.pay(self.y, self.aside, left, False)) for left in (0.2, 0.5, 0.8, 1.0)]
        for worse, better in zip(costs, costs[1:]):
            self.assertTrue((better <= worse + 1e-6).all())


class TheQuestion(unittest.TestCase):
    table = np.random.default_rng(1).normal(size=(3, 2, 4, 6)) * 100

    def test_asking_by_hand(self):
        how = [[0.71 * 0.36, 0.71 * 0.64], [0.09 * 0.36, 0.09 * 0.64], [0.2 * 0.36, 0.2 * 0.64]]
        unknown, worth = M.asking(self.table, 0.2)
        for f in range(6):
            each = [[sum(how[k][b] * self.table[k, b, a, f] for b in range(2)) for a in range(4)] for k in range(3)]
            one = min(sum(each[k][a] for k in range(3)) for a in range(4))
            told = sum(min(sum((0.8 if k == said else 0.1) * each[k][a] for k in range(3)) for a in range(4)) for said in range(3))
            self.assertAlmostEqual(unknown[f], (one - sum(min(e) for e in each)) / 3)
            self.assertAlmostEqual(worth[f], (one - told) / 3)
        np.testing.assert_allclose(*M.asking(self.table))
        self.assertTrue((M.asking(self.table, both=True)[0] >= unknown - 1e-9).all())

    def test_an_answer_that_tells_nothing_is_worth_nothing(self):
        np.testing.assert_allclose(M.if_it_tells(self.table, ((3, 0.2), (5, 0.2))), 0, atol=1e-9)
        all_of_it = M.if_it_tells(self.table, ((80, 0.0), (20, 1.0)))
        self.assertTrue((all_of_it <= M.asking(self.table)[0] + 1e-9).all())
        self.assertTrue((M.if_it_tells(self.table, ((60, 0.1), (40, 0.35))) <= all_of_it + 1e-9).all())

    def test_the_shares_are_the_surveys(self):
        with open(os.path.join(ROOT, "evidence", "comeback.csv"), encoding="utf-8", newline="") as f:
            rows = {(r["who"], r["what"]): r for r in csv.DictReader(f) if r["how"] == "weighted" and r["survey"] == "home"}
        for end, (families, back) in ((", it had filled up before", M.BEFORE), (", it had been there", M.THERE)):
            row = rows["could clear it and paid it down" + end, "three quarters is back"]
            self.assertEqual((int(row["families"]), round(float(row["value"]), 3)), (families, back))
        self.assertAlmostEqual(sum(share for share, _ in M.KINDS.values()), 1)


class TheWords(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            M.main()
        cls.out = out.getvalue()
        cls.files = {}
        for name in ("NOTES.md", "README.md"):
            with open(os.path.join(ROOT, name), encoding="utf-8") as f:
                cls.files[name] = f.read()

    def rows(self, start):
        """The figures for the three groups on the lines that start like this."""
        return [re.split(r" \| ", line.split(": ", 1)[1]) for line in self.out.splitlines() if line.strip().startswith(start)]

    def test_what_is_written_down(self):
        better = [[float(x.strip("%")) for x in row] for row in self.rows("do better paying at $1.13")]
        self.assertEqual(better, [[89.1, 54.6, 99.1], [90.8, 60.4, 99.1], [91.0, 61.3, 99.1], [70.3, 13.8, 92.8], [52.7, 4.8, 80.9]])
        notes = self.files["NOTES.md"].split("### 2026-12-30. nnnn: what does paying save")[1]
        for words in ("| The card stays paid | $1,111, $1,111, $1,111 | 89% | 55% | 99% |", "| 65% is left, built back | $905, $590, $384 | 91% | 60% | 99% |", "| 40% is left, built back | $729, $293, $117 | 91% | 61% | 99% |",
                      "| 65% is left, not built back | $894, $565, $352 | 70% | 14% | 93% |", "| 40% is left, not built back | $710, $258, $77 | 53% | 5% | 81% |"):
            self.assertIn(words, notes)
        for words in ("saves $905 |", "saves $590 |", "saves $384 |", "saves $729 |", "saves $293 |", "saves $117 |", "saves $894 |", "saves $565 |", "saves $352 |", "saves $710 |", "saves $258 |", "saves $77 |", "in the middle: 39% | 94% | 3%",
                      "right back, not built back: 52% 0% 47% || 95% 0% 5% || 31% 1% 68%", "right back, built back: 8% 44% 47% || 38% 57% 5% || 1% 31% 68%", "pay $-201 | $-662 | $-33 ; with the best lower limit $406 | $-905 | $643",
                      "is worth $67.34 | $67.25 | $29.43 a year; the answer with 20% wrong $32.76 | $32.16 | $13.60", "two Decembers do: $0.55 | $0.13 | $0.47", "$0.58, 65% is left after a year, not built back: 85% | 44% | 97%", "$0.58, 40% is left, not built back: 70% | 12% | 92%",
                      "right back, built back: $253 | $181 | $199"):
            self.assertIn(words, self.out)
        readme = self.files["README.md"]
        self.assertIn(M.what_they_hear(S.Years(), N.middle_family(S.Years())), readme)
        for words in ("about $900 in the first year, $590 in the second and $380 in the third. It's still better than keeping it all for 91% of them if they build their savings back. If they don't it's 70%, or 53% if",
                      "it's 60% if they build the savings back, and 14% or 5% if they don't.", "Keeping the cash is best for 52%, and paying with a lower limit, so that it can't fill up again, for 47%.", "would be worth $67 a year, but the year before doesn't tell.",
                      "for 17% of the families whose card had filled up the year before, and for 24% of the ones where the debt had been there.", "For what that does to the saving three of seven held."):
            self.assertIn(words, readme)
        for words in ("Three of the seven held: 2, 4 and 7 (81%", "39% of what was paid has to be left", "For the middle one of the others it's 94%.", "| It comes right back, and they aren't | 52% | 0% | 47% |", "| It comes right back, and the savings are built back | 8% | 44% | 47% |",
                      "just paying costs the average one $201 a year more than keeping it all. Paying with the best lower limit saves $406.", "it's $33 and $32.", "it's worth $0.55 a year", "$253 in the first year"):
            self.assertIn(words, notes)


if __name__ == "__main__":
    unittest.main()
