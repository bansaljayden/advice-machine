"""python -m unittest tests.test_how_sure"""

import contextlib
import csv
import io
import math
import os
import sys
import unittest
from types import SimpleNamespace

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "experiments"))
sys.path.insert(0, os.path.join(ROOT, "evidence"))

import how_sure as H  # noqa: E402
import in_dollars as D  # noqa: E402
import next_month as N  # noqa: E402
import safety as S  # noqa: E402


class MadeUp(unittest.TestCase):
    def test_the_average_of_a_range(self):
        x = np.exp(np.random.default_rng(1).uniform(math.log(5000), math.log(20000), 400000))
        self.assertAlmostEqual(H.average(5000, 20000) / x.mean(), 1, 2)

    def test_what_a_family_can_choose(self):
        y = SimpleNamespace(cash=np.array([9000.0, 9000.0, 9000.0]), says=np.array([6000.0, 8000.0, 20000.0]), owed=np.full(3, 2000.0), extra=np.full(3, 4000.0))
        y.most = lambda: np.minimum(y.owed, y.extra)
        self.assertEqual([list(group) for group in H.by_what_they_have(y).values()], [[True, False, False], [False, True, False], [False, False, True]])

    def test_the_three_figures_come_back(self):
        rng = np.random.default_rng(2)
        families = [dict(income=i, owns_home=o, weeks_out_of_work=u, weight=w, emergency_number=math.exp(1 + 0.6 * math.log(i) + 0.3 * o + 0.1 * (u > 0)))
                    for i, o, u, w in zip(rng.uniform(1e4, 2e5, 200), rng.integers(0, 2, 200), rng.integers(0, 4, 200), rng.uniform(1, 5, 200))]
        np.testing.assert_allclose(H.goes_with(families), [0.6, 0.3, 0.1])

    def test_a_year_and_its_months(self):
        self.assertAlmostEqual(1 - (1 - H.in_a_month(0.336)) ** 12, 0.336)

    def test_the_most_common_numbers(self):
        families = [dict(emergency_number=n, weight=w) for n, w in ((500, 2), (1000, 1), (500, 1), (3000, 4))]
        self.assertEqual(H.most_common(families, 2), [(0.5, 3000), (0.375, 500)])

    def test_the_middle_answer_counts_by_weight(self):
        got = N.counts([(1, 0, None, False), (1, 50, None, False), (3, 10, None, True)])
        self.assertEqual((got["answers"], got["middle"], got["average"], got["says_0"], got["says_50"]), (3, 10, 16.0, 0.2, 0.2))


class TheFamilies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tops = H.stretched()
        cls.years = {"ours": S.Years(), "bigger": S.Years(top=cls.tops)}
        with contextlib.redirect_stdout(io.StringIO()) as out:
            H.main()
        cls.out = out.getvalue()
        texts = {}
        for name in ("README.md", "NOTES.md"):
            with open(os.path.join(ROOT, name), encoding="utf-8") as f:
                texts[name] = f.read()
        cls.readme, cls.notes = texts["README.md"], texts["NOTES.md"]

    def test_one_top_for_every_kind_is_what_it_was(self):
        a, b = S.Years(years=300, top=50000), S.Years(years=300, top={kind: 50000 for kind in S.KINDS})
        for x in ("cash_costs", "card_costs", "has_card"):
            np.testing.assert_array_equal(getattr(a, x), getattr(b, x))

    def test_the_bills_average_what_the_study_has(self):
        """By hand for one kind, and by drawing for all of them."""
        rng = np.random.default_rng(3)
        for kind in S.KINDS:
            rows = [(r["weight"], r[kind]) for r in S.SHOCKS if r[kind]]
            total = sum(w * H.average(*((5000, self.tops[kind]) if code == 5 else S.SIZES[code])) for w, code in rows)
            self.assertAlmostEqual(total / sum(w for w, _ in rows) / H.STUDY[kind]["average"], 1, 3, kind)
        self.assertGreater(min(self.tops.values()), 30000)

    def test_the_years_one_at_a_time(self):
        """The share of years a family needs more than it has, in plain loops, for a few of them."""
        for y in self.years.values():
            number, (keep, pay, saves) = H.with_their_number(y)[0], H.what_paying_does(y)
            for f in np.flatnonzero(H.would_go_under(y))[::12]:
                def short(bank, moved):
                    bad = 0
                    for t in range(y.cash_costs.shape[1]):
                        room = max(0, y.limit[f] - y.owed[f] + moved) if y.has_card[f, t] else 0
                        bad += y.cash_costs[f, t] + max(0, y.card_costs[f, t] - room) > bank + 0.5 and y.cash_costs[f, t] + y.card_costs[f, t] - min(y.card_costs[f, t], room) > bank + 0.5
                    return bad / y.cash_costs.shape[1]
                self.assertAlmostEqual(short(y.says[f], min(y.owed[f], max(0, y.cash[f] - y.says[f]))), number[f], 3)
                self.assertAlmostEqual(short(y.cash[f], 0), keep[f], 3)
                self.assertAlmostEqual(short(y.cash[f] - y.owed[f], y.owed[f]), pay[f], 3)

    def test_numbers_dealt_out_at_random(self):
        """If every family gave the same number, dealing them out changes nothing. And the families get their own back."""
        y = S.Years(years=200)
        own, y.says = y.says, np.full(len(y.says), 10_000.0)
        chance = H.with_their_number(y)[0]
        np.testing.assert_allclose(H.dealt_out(y, draws=3), [[D.middle(y, chance, kind) for kind in D.kinds(y)]] * 3)
        y.says = own
        H.dealt_out(y, draws=2)
        self.assertIs(y.says, own)

    def test_bills_as_often_as_in_the_study(self):
        count = lambda rows, kind: sum(r["weight"] for r in rows if r[kind]) / sum(r["weight"] for r in rows)
        rows, more = H.as_often(), H.as_often(0.2)
        for kind in S.KINDS:
            self.assertAlmostEqual(count(rows, kind), H.STUDY[kind]["had_one"], delta=0.004, msg=kind)
        self.assertAlmostEqual(count(more, "other"), 1 - (1 - H.STUDY["other"]["had_one"]) * 0.8, delta=0.004)
        self.assertAlmostEqual(sum(r["weight"] for r in rows), sum(r["weight"] for r in S.SHOCKS), 3)
        mine = S.SHOCKS
        same, none = H.with_these_bills(mine, years=100), H.with_these_bills([{**r, **{k: 0 for k in S.KINDS}} for r in mine], years=100)
        self.assertIs(S.SHOCKS, mine)
        np.testing.assert_array_equal(same.cash_costs, S.Years(years=100).cash_costs)
        self.assertLess(none.cash_costs.mean(), same.cash_costs.mean())

    def test_the_first_score(self):
        """zzz's seven predictions, as they came out the first time."""
        y, big = self.years["ours"], self.years["bigger"]
        first, under = D.kinds(y)[0], H.would_go_under(y)
        middle = lambda y, among: D.middle(y, H.with_their_number(y)[0], among)
        families = [f for f in S.FAMILIES if f["income"] > 0 and f["emergency_number"] > 0]
        _, owns, out = H.goes_with(families)
        next_month = {r["who"]: float(r["middle"]) for r in H.read("next_month.csv")}
        spoken = H.F.spoken_for(big)["all of it"]
        wins = big.share(H.O.moving_wins(*H.ends(big, spoken), 1.13).astype(float), D.kinds(big)[0])
        held = [middle(y, first) < 1 / 20 and middle(y, under) < 1 / 33, middle(big, under) < 1 / 20, wins >= 2 / 3,
                math.exp(owns) < 1.25 and H.owners_against_renters(families) >= 1.5, math.exp(out) < 1.1, sum(s for s, _ in H.most_common(families)) >= 0.5,
                next_month["card debt"] >= 10 and next_month["card debt and sure of the $2,000"] >= 5]
        self.assertEqual(held, [False, False, True, False, False, True, True])

    def test_twice_the_bad_luck_is_a_second_year_added_on(self):
        settings = dict(years=200)
        one, two = S.Years(**settings), list(H.years_added_up(2, **settings))[1]
        more = S.Years(seed=2027, **settings)
        np.testing.assert_array_equal(two.cash_costs, one.cash_costs + more.cash_costs)
        np.testing.assert_array_equal(two.has_card, one.has_card * more.has_card)

    def test_the_texts(self):
        for where, texts in ((self.notes, self.in_notes), (self.readme, self.in_readme), (self.out, self.printed)):
            for text in texts:
                self.assertTrue(text in where, text)

    printed = ("needs more in 5.4% of years (1 year in 18)", "needs more in 1.1% of years (1 year in 95)", "needs more in 9.5% of years (1 year in 11)", "needs more in 5.3% of years (1 year in 19)",
               "all who could clear the card (251): the middle one needs more than it has in 5.9% of years if it keeps it all and 8.0% if it pays off the card, and paying saves it $492 a year",
               "all who could clear the card (251): the middle one needs more than it has in 1.1% of years if it keeps it all and 3.0% if it pays off the card, and paying saves it $500 a year",
               "comes up short in 2.9% of years if it keeps it all and 6.3% if it moves all that can go, and that saves it $487 a year", "comes up short in 7.6% of years if it keeps it all and 10.3% if it moves all that can go, and that saves it $482 a year",
               "comes up short in 15.3% of years if it keeps it all and 24.3% if it moves all that can go, and that saves it $401 a year", "comes up short in 20.4% of years if it keeps it all and 27.2% if it moves all that can go, and that saves it $400 a year",
               "with the numbers dealt out among them at random it's 4.6% (3.2% to 5.9%) | 5.6% (3.0% to 7.5%). Of the ones who could clear the card, 27% need more than their own number in under 1% of years and 27% in over 10%",
               "on average 7.1% and 10.2%, and it saves $1,111. The middle change is 0.9 points", "on average 20.4% and 28.9%, and it saves $785. The middle change is 5.9 points",
               "on average 10.0% and 12.8%, and it saves $1,097.", "on average 23.4% and 31.2%, and it saves $778.",
               "bills as big and as common as in the study: $3.28, 85% (85% to 86%) | $1.13, 50% (48% to 52%)", "with its gifts, loans to family and moving costs too: $3.00, 83% (82% to 84%) | $1.06, 43% (42% to 45%)",
               "owning a home, with the same income: +26% (+4% to +51%)", "someone out of work in the past year, with the same income: +30% (+2% to +71%)",
               "the middle prices $2.99 | $0.66; do better moving all that can go at $0.58 91% | 60%; at $1.13 78% | 17%",
               "the middle prices $3.60 | $1.26; do better moving all that can go at $0.58 95% | 77%; at $1.13 87% | 53%")
    in_notes = ("Three of the seven held (3, 6 and 7), and 1, 2, 4 and 5 were wrong.", "| The 251 who could clear the card | 5.4% | 9.5% |", "| The 93 of them who'd have less than their number after paying | 1.1% | 5.3% |",
                "| The 135 who'd use all of their extra cash | 6.7% | 11.3% |", "| The 158 who'd still have their number | 1, 5 | 1, 6 | $475 |", "| The 25 who have it now and wouldn't after | 1, 5 | 6, 9 | $1,517, $1,482 |",
                "| The 68 who don't have it now | 6, 10 | 8, 11 | $341 |", "| All 251 | 1, 6 | 3, 8 | $500, $492 |",
                "give 4.6% for the 251 (3.2% to 5.9%) and 5.6% for the 135 (3.0% to 7.5%)", "7.1% of years if they keep it all and 10.2% if they pay, or 20.4% and 28.9%, and paying saves them $1,111 or $785 a year",
                "paying is better at $1.13 for 85% and 50%, and with its gifts, loans to family and moving costs too for 83% and 43%")
    in_readme = ("would still need more in 5 years out of 100", "With those it's 9 or 10 years out of 100.", "27% of them would need more in under 1 year of 100, and 27% in over 10", "come up short in 7 years out of 100 if they keep it all and in 10 if they pay, and paying saves them $1,111 a year", "The others go from 20 to 29, and save $785. (With the bigger bills it's 10 to 13, and 23 to 31.)",
                 "from 3 years to 6 and about $490 a year for the ones who could clear the card, and from 15 to 24 and $400 for the others", "If bills also come as often as in that survey it's 85% and 50%, and with its gifts, loans to family and moving costs too it's 83% and 43%.",
                 "for 87% and 53% of the two kinds of family, by their own spending, where it was 89% and 53%. The middle price for the first kind falls from $5.07 to $3.60.",
                 "and 68 of them have less already", "The middle answer is 30% for people who have a credit card among their debts, whether or not the ones who owe $0 on it count, and by our count it's about 3%.")


if __name__ == "__main__":
    unittest.main()
