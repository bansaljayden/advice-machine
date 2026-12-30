"""python -m unittest tests.test_if_they_asked"""

import csv
import os
import sys
import unittest

try:
    import numpy as np
    import pandas as pd
except ImportError:
    raise unittest.SkipTest("needs numpy and pandas")

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
for folder in ("evidence", "experiments"):
    sys.path.insert(0, os.path.join(ROOT, folder))

import if_they_asked as A  # noqa: E402
import no_card as C  # noqa: E402
import safety as S  # noqa: E402


def interview(family, when, card=2000, weight=1.0, score=2, guess=None, asked=0, answer=None, find=50, need=10):
    return {"family": family, "when": when, "card": card, "weight": weight, "score": score, "N21_1": guess, "N4_1": asked, "N9_1": answer, "find": find, "need": need}


def table(*rows):
    return pd.DataFrame(rows).astype({"N21_1": float, "N9_1": float})


def figures():
    with open(A.OUT, encoding="utf-8", newline="") as f:
        return {(r["part"], r["who"], r["what"]): (int(r["people"]), *(float(r[k]) for k in ("value", "low", "high"))) for r in csv.DictReader(f)}


class ByHand(unittest.TestCase):
    def test_the_last_guess_before_they_asked(self):
        d = table(interview(1, 0, guess=20), interview(1, 4, guess=60), interview(1, 8, guess=90, asked=1, answer=3), interview(1, 12, asked=1, answer=1),
                  interview(2, 0, guess=70, asked=1, answer=1), interview(2, 4, guess=80, asked=1, answer=1),       # had already asked when they guessed
                  interview(3, 0, guess=40), interview(3, 16, asked=1, answer=1),                                    # more than a year later
                  interview(4, 0, guess=30), interview(4, 4, asked=1), interview(4, 8, asked=1, answer=2))           # the first answer isn't there, so it's the second
        r = A.asked_later(d, 1).set_index("family")
        self.assertEqual({k: (v["when"], v["guess"], v["then"], v["answer"]) for k, v in r.iterrows()}, {1: (4, 60, 8, 3), 4: (0, 30, 8, 2)})

    def test_people_with_the_same_score(self):
        """Two who gave a guess have score 1 and one has score 3. With score 1 half of the ones who asked got it, and with score 3 all did."""
        d = table(interview(1, 0, score=1, guess=10), interview(2, 0, score=1, guess=20), interview(3, 0, score=3, guess=90), interview(99, 0, card=500, score=1, guess=0),
                  interview(4, 0, score=1, asked=1, answer=1), interview(5, 0, score=1, asked=1, answer=3), interview(6, 0, score=3, asked=1, answer=2),
                  *(interview(6 + s, 0, score=s, asked=1, answer=3) for s in (2, 4, 5, 6)))
        d = pd.concat([d.assign(family=d["family"] + 100 * k) for k in range(40)])     # so that everybody has somebody in every draw
        n, others, (guess, got, gap) = A.asked_or_not(d, 1)
        self.assertEqual((n, others), (120, 280))
        self.assertAlmostEqual(guess[0], 0.4)
        self.assertAlmostEqual(got[0], (0.5 + 0.5 + 1) / 3)
        self.assertAlmostEqual(gap[0], guess[0] - got[0])
        low = A.asked_or_not(d, 1, (0, 50))
        self.assertEqual(low[0], 80)
        self.assertAlmostEqual(low[2][0][0], 0.15)
        self.assertAlmostEqual(low[2][1][0], 0.5)

    def test_the_others_are_made_alike(self):
        """The ones who paid all owed $2,000 and said 50. The others who look like that went up 2, and the ones who don't went up 40."""
        rows = []
        for k in range(20):
            rows += [interview(k, 0, 2000, find=50), interview(k, 4, 1000, find=55)]
            rows += [interview(100 + k, 0, 2000, find=50), interview(100 + k, 4, 2000, find=52)]
            rows += [interview(200 + k, 0, 20000, find=10), interview(200 + k, 4, 20000, find=50)]
        d = A.in_a_row(table(*rows))
        n, others, (paid, like, gap) = A.like(d, d["find4"] - d["find"], d["find"])
        self.assertEqual((n, others), (20, 40))
        self.assertEqual([round(x, 9) for x in (paid[0], like[0], gap[0])], [5, 2, 3])

    def test_ten_points(self):
        """With score 1 half are turned down whatever they say, and with score 5 nobody is. The low guesses all have score 1."""
        r = pd.DataFrame([{"family": 4 * k + j, "weight": 1.0, "score": s, "thing": 1, "guess": g, "answer": a}
                          for k in range(40) for j, (s, g, a) in enumerate(((1, 0, 3), (1, 0, 1), (1, 20, 3), (1, 20, 1), (5, 100, 1), (5, 80, 1)))])
        self.assertAlmostEqual(A.ten_points(r, True)[1][0], 0)
        self.assertTrue(A.ten_points(r, False)[1][0] > 0.04)


class TheFigures(unittest.TestCase):
    def setUp(self):
        self.f = figures()

    def test_the_seven_predictions(self):
        at = lambda part, what, who="owes $1,000 or more": self.f[part, who, what][1]
        gap = "the guess less the share who got all or part"
        change = "change in the chance of finding $2,000"
        held = [at("asked for a new card", gap) <= -0.05, at("asked for a higher limit", gap) <= -0.05, at("asked for either", "turned down, under 50% less 80% or more") >= 0.2,
                at("asked for either", "turned down", "owes $1,000 or more, said under 50%") <= 0.5, at("four months later", change, "the gap") >= 0,
                at("four months later", change, "the gap") < 5, at("four months later", "was at least 90% sure and still is", "the gap") >= -0.03]
        self.assertEqual(held, [True] * 7)
        low, high = self.f["asked for a new card", "owes $1,000 or more", gap][2:]
        self.assertTrue(low < high < 0 and at("asked for a new card", gap) <= -0.1)               # bigger than what happens
        self.assertTrue(-0.1 < at("asked for a higher limit", gap) <= -0.05)                       # can't tell
        self.assertTrue(self.f["four months later", "the gap", change][2] > -5)                    # they don't say it got harder

    def test_the_text_has_them(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        said = lambda part, who, what: round(100 * self.f[part, who, what][1])
        card, low, sure = "after the results: asked for a new card", "owes $1,000 or more, said under 50%", "owes $1,000 or more, said 80% or more"
        guess, got = "the average guess", "got all or part of it"
        self.assertIn(f"Before that they guessed {said('asked for a new card', 'owes $1,000 or more', guess)}% on average, and {said('asked for a new card', 'owes $1,000 or more', got)}% got one", readme)
        self.assertIn(f"They said {said(card, low, guess)}% on average, and {said(card, low, got)}% got one", readme)
        self.assertIn(f"({said(card, sure, guess)}% and {said(card, sure, got)}%)", readme)
        same = "after the results: asked or not, a new card"
        self.assertIn(f"they said {said(same, low, guess)}%, and {said(same, low, 'what people with the same score got')}% of the people", readme)


class NoCard(unittest.TestCase):
    def test_what_they_hear(self):
        self.assertEqual([C.they_got(k) for k in C.HOW_SURE], [(15, 64), (59, 77), (97, 96)])
        for guess, words in ((0, "less than 50 said 15"), (49, "less than 50 said 15"), (50, "50 to 79 said 59"), (79, "50 to 79 said 59"), (80, "80 or more said 97"), (100, "80 or more said 97")):
            self.assertIn(words, C.tell_them(guess))
        self.assertTrue(C.tell_them(10).endswith("64 out of 100 got one. What would you say now?"))

    def test_the_families(self):
        y = S.Years(years=2000)
        no, clears = C.might_be_turned_down(y), y.extra >= y.owed
        self.assertEqual((len(no), int(no.sum()), int((no & clears).sum())), (386, 71, 39))
        self.assertEqual([round(100 * y.share(no, g)) for g in (clears, ~clears, None)], [17, 24, 19])
        self.assertEqual((round(100 * C.everyone()[0]), C.everyone()[1]), (28, 1073))

    def test_the_table(self):
        """As in NOTES.md, and the ones that README.md gives."""
        y, none = S.Years(), S.Years(**C.NO_CARD)
        clears, says = y.extra >= y.owed, C.N.number_says_pay(y)
        got = [[f"{100 * x:.1f}" for x in row[:2]] + [round(100 * x) for x in row[2:]] for row in (C.what_paying_does(way, g) for g in (clears, ~clears, clears & says) for way in (y, none))]
        self.assertEqual(got, [["7.1", "10.2", 89, 73], ["11.6", "17.9", 68, 46], ["20.4", "28.9", 53, 22], ["33.1", "49.2", 11, 4], ["2.6", "3.2", 99, 94], ["4.3", "5.8", 91, 71]])
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        for said in ("$1.13 for 68% of the families who could clear the card (it's 89% with a card), and for 91% of the ones whose own number says pay", "it's 11% (53% with a card), so they should keep it. 19% of these families were turned down"):
            self.assertIn(said, readme)

    def test_with_no_card(self):
        """With no card every cost has to come out of the bank, so a year is short when what's needed is more than what's there."""
        y, none = S.Years(years=2000), S.Years(years=2000, **C.NO_CARD)
        clears = y.extra >= y.owed
        cash, move = np.maximum(0, none.cash - C.F.spoken_for(none)[C.F.SPOKEN_FOR[1]]), none.most()
        needs = none.cash_costs + none.card_costs
        self.assertEqual(float(none.has_card.sum()), 0)
        for g in (clears, ~clears):
            has, got = C.what_paying_does(y, g), C.what_paying_does(none, g)
            by_hand = [np.average(((needs - left[:, None]) > 0.5).mean(1)[g], weights=none.weight[g]) for left in (cash, np.maximum(0, cash - move))]
            self.assertEqual([round(x, 9) for x in got[:2]], [round(x, 9) for x in by_hand])
            self.assertTrue(has[0] < got[0] and has[1] < got[1] and got[2] < has[2] and got[3] < has[3])


if __name__ == "__main__":
    unittest.main()
