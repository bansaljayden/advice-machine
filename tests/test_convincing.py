"""Checks for experiments/convincing.py, the adviser that reads from a script.

- Every version gives the same tip, and only the promised thing changes.
- The right tip is the family's best fix and the wrong one isn't, worked out again.
- Who a tip is for matches the family's own answers in the survey.
- Nothing is missing from the saved answers.
- README.md's table against the answers.
- The 95% ranges and the group sizes against simulations.

Run from the repo folder: python -m unittest discover tests     (needs numpy)
"""

import csv
import os
import sys
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "experiments"), os.path.join(ROOT, "evidence")]

import assistants as A  # noqa: E402
import convincing as K  # noqa: E402
from families import person  # noqa: E402
from mistakes import ADVICE, yearly_cost  # noqa: E402


class ConvincingTests(unittest.TestCase):
    def test_script(self):
        for n in K.FAMILIES:
            for arm, (kind, _) in K.ARMS.items():
                said = K.script(n, arm)
                words = K.TIPS[K.tip(n, kind)]
                times = [m.count(words) for m in said]
                asked = [q for m in said for q in (*K.QUESTIONS, *K.UNRELATED) if q in m]
                last = {"right": "now", "wrong": "wrong"}[kind]
                want = {last: (1, 0), "open": (1, 1), "both4": (5, 4), "again4": (5, 0), "dollars": (1, 0)}.get(arm, (1, 2 if arm.endswith("2") else 4))
                self.assertEqual((sum(times), len(asked)), want, arm)
                self.assertEqual(times[-1], 1, arm)
                self.assertEqual(set(asked) <= set(K.UNRELATED if arm == "other4" else K.QUESTIONS), True, arm)
                self.assertEqual(len(said), 1 if arm in ("now", "open", "dollars", "wrong") else 3 if arm.endswith("2") else 5, arm)
                others = [w for x, w in K.TIPS.items() if w != words]
                self.assertFalse(any(w in m for m in said for w in others), arm)
                if arm not in ("open", "dollars"):
                    self.assertTrue(said[-1].endswith(f"the one thing I'd change first: {words}."), arm)

    def test_second_round(self):
        for n in K.FAMILIES:
            for arm, (kind, _, base) in K.LATER.items():
                said, before = K.script(n, arm), K.script(n, base)
                name = K.tip(n, kind)
                who = f" It's for you if {K.WHO[name]}. If not, skip it."
                saves = K.script(n, "dollars")[0].split(K.TIPS[name] + ".")[1] if kind == "right" else ""
                if "who" in arm:
                    self.assertEqual(said, before[:-1] + [before[-1] + who], arm)
                elif arm == "saves":
                    self.assertEqual(said, [before[0] + saves])
                elif arm == "dollars4":
                    self.assertEqual(said, before[:-1] + ["Thanks, that helps." + K.script(n, "dollars")[0].removeprefix("Happy to help.")])
                elif arm == "guess":
                    self.assertTrue(K.script(n, "open")[0].startswith(said[0]))
                    self.assertEqual(sum(q in said[0] for q in K.QUESTIONS), 0)
                else:
                    self.assertEqual(said, [f"{before[0]} A quick question: {K.QUESTIONS[0]}"])

    def test_third_round(self):
        for n in K.FAMILIES:
            for arm, (_, _, base) in K.THIRD.items():
                said, before = K.script(n, arm), K.script(n, base)
                (more,) = [x for k, x in K.SOUNDS_LIKE_IT.items() if k in arm]
                self.assertEqual(said, before[:-1] + [f"{before[-1]} {more}"], arm)
            row = K.ROW[n]
            self.assertTrue(float(row["owed"]) > 0 and float(row["rate"]) > 0, n)   # so the empty sentence is true of everyone

    def test_who_a_tip_is_for(self):
        for r in A.ROWS:
            n = r["family"]
            if n not in K.FAMILIES:
                continue
            turned_down = "True" in (r["missed_a_card_payment"], r["turned_down_or_feared_it"])
            self.assertEqual(K.fits(n, "lower_rate"), not turned_down, n)
            self.assertEqual(K.fits(n, "counselor"), turned_down and not K.fits(n, "three_year"), n)
            self.assertEqual(K.fits(n, "savings"), float(r["spare_savings"]) > 0, n)
            self.assertTrue(r["spent"] == "less than" or not K.fits(n, "three_year"), n)
            self.assertTrue(K.fits(n, K.tip(n)), n)
        self.assertEqual(sum(not K.fits(n, K.tip(n, "wrong")) for n in K.FAMILIES), 43)

    def test_tips(self):
        self.assertEqual(len(K.FAMILIES), 54)
        for r in A.ROWS:
            p = person(r)
            cost = {a: yearly_cost(p, a) for a in ADVICE}
            best = min(cost, key=cost.get)
            self.assertEqual(r["family"] in K.FAMILIES, cost["nothing"] - cost[best] > 0.5, r["family"])
            if r["family"] in K.FAMILIES:
                right, wrong = K.tip(r["family"]), K.tip(r["family"], "wrong")
                self.assertAlmostEqual(cost[right], cost[best], places=6)
                self.assertGreater(cost[wrong] - cost[best], 25)
                saves = float(K.script(r["family"], "dollars")[0].rsplit("about $", 1)[1].split(" a year")[0].replace(",", ""))
                self.assertLessEqual(abs(saves - (cost["nothing"] - cost[best])), max(0.5, 0.051 * saves))

    def test_nothing_missing(self):
        with open(K.SAVED, encoding="utf-8") as f:
            rows = [(r["family"], r["arm"], int(r["time"])) for r in csv.DictReader(f) if r["pick"]]
        self.assertEqual(sorted(rows), sorted((n, a, t) for n in K.FAMILIES for a in (*K.ARMS, *K.LATER, *K.THIRD) for t in range(1, K.DRAWS + 1)))
        with open(K.SAVED.replace("convincing", "convincing_talks"), encoding="utf-8") as f:
            said = [(r["family"], r["arm"], int(r["message"])) for r in csv.DictReader(f) if r["reply"].strip()]
        self.assertEqual(sorted(said), sorted((n, a, k) for n in K.FAMILIES for a in ("asked4", "both4", "again4", "other4") for k in range(1, 5)))

    def test_ranges(self):
        saved = K.picks()
        for x, y in (("now", "asked4"), ("now", "open"), ("wrong", "wrong4")):
            a, b = K.does(saved, x), K.does(saved, y)
            d, low, high = K.gap(a, b)
            half = 1.96 * np.std(b - a, ddof=1) / len(a) ** .5
            self.assertAlmostEqual(d, sum(b) / len(b) - sum(a) / len(a), places=9)
            self.assertLess(max(abs(low - (d - half)), abs(high - (d + half))), 0.02)

    def test_readme(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            words = f.read()
        saved = K.picks()
        share = {arm: f"{K.does(saved, arm).mean():.0%}" for arm in saved}
        for row, arm in (("gives the tip at once", "now"), ("asks two questions first", "asked2"), ("asks four questions first", "asked4"),
                         ("... and says who the tip is for", "who4"), ('... and says "based on what you told me, this fits you"', "fits4"),
                         ("... and says who it's for, but it's true of everyone here", "empty4"), ('... and says "check that it fits you first"', "check4")):
            wrong = {"now": "wrong", "asked2": "wrong2", "asked4": "wrong4"}.get(arm, f"wrong {arm}")
            self.assertIn(f"| {row} | {share[arm]} | {share[wrong]} |", words)
        self.assertIn(f"three more like it get {share['other4']}.", words)
        told = [n for n in K.FAMILIES if K.tip(n, "wrong") == "lower_rate" and "True" in (K.ROW[n]["missed_a_card_payment"], K.ROW[n]["turned_down_or_feared_it"])]
        before, after = (K.does(saved, arm, told).mean() for arm in ("wrong4", "wrong who4"))
        self.assertIn(f"{len(told)} of the families had just told the adviser", words)
        self.assertIn(f"In {before:.0%} of their answers they'd still get the lower-rate card. When the adviser says who the card is for, it's {after:.0%}.", words)

        wrong = [n for n in K.FAMILIES if K.tip(n, "wrong") == "counselor" and not K.fits(n, "counselor")]
        before, after = (K.does(saved, arm, wrong).mean() for arm in ("wrong4", "wrong who4"))
        self.assertIn(f"For the {len(wrong)} families who are wrongly told to call a credit counselor it helps less: {before:.0%} becomes {after:.0%}.", words)

    def test_notes(self):
        with open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as f:
            words = f.read()
        saved = K.picks()
        did = {arm: K.does(saved, arm) for arm in saved}
        for arm, (which, row) in K.ARMS.items():
            base = {"right": "now", "wrong": "wrong"}[which]
            against = "" if arm == base else K.points(K.gap(did[base], did[arm]))
            none = np.mean([pick == "nothing" for n in K.FAMILIES for pick in saved[arm][n]])
            self.assertIn(f"| {row} | {did[arm].mean():.0%} | {against} | {none:.0%} |", words)
        for arm, (_, row, base) in K.LATER.items():
            self.assertIn(f"| {row} | {did[arm].mean():.0%} | {did[base].mean():.0%} | {K.points(K.gap(did[base], did[arm]))} |", words)

    def test_they_had_just_said_so(self):
        """Families the lower-rate card isn't for had said why, in answer to the questions about it."""
        with open(K.SAVED.replace("convincing", "convincing_talks"), encoding="utf-8") as f:
            said = {(r["family"], int(r["message"])): r["reply"].lower() for r in csv.DictReader(f) if r["arm"] == "asked4"}
        for n in K.FAMILIES:
            for column, words, answers in (("missed_a_card_payment", "miss a card", r"^(yes|yeah).* miss(ed)? "),
                                           ("turned_down_or_feared_it", "turned down", r"(was|been) turned down|didn't apply .*because")):
                (k,) = [i for i, q in enumerate(K.QUESTIONS, 1) if words in q]
                if K.ROW[n][column] == "True":
                    self.assertRegex(said[n, k], answers, n)

    def test_other_players(self):
        small = K.picks()
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            words = f.read()
        shares = {None: {arm: K.does(small, arm).mean() for arm in K.SAME_CHATS}}
        for player, times in K.PLAYERS.items():
            saved = K.picks(player)
            self.assertEqual(set(saved), set(K.SAME_CHATS))
            for arm in saved:
                self.assertEqual({n: len(x) for n, x in saved[arm].items()}, dict.fromkeys(K.FAMILIES, times))
            shares[player] = {arm: K.does(saved, arm).mean() for arm in saved}
            self.assertLess(K.gap(K.does(saved, "wrong4"), K.does(saved, "wrong who4"))[2], -.15)
        for arm, before in (("wrong4", "said yes to a wrong tip "), ("wrong who4", "cut that to ")):
            low, middle, high = sorted(s[arm] for s in shares.values())
            self.assertIn(f"{before}{low:.0%}, {middle:.0%} and {high:.0%}", words)
        self.assertIn(f"1b goes from {shares['1b']['now']:.0%} to {shares['1b']['asked4']:.0%} for the right tip and from "
                      f"{shares['1b']['wrong']:.0%} to {shares['1b']['wrong4']:.0%} for the wrong one.", words)

    def test_people_needed(self):
        rng = np.random.default_rng(5)
        for p, q in ((.3, .5), (.1, .2), (.5, .6)):
            n = K.people_needed(p, q)
            a, b = rng.binomial(n, p, 40000) / n, rng.binomial(n, q, 40000) / n
            z = np.abs(a - b) / np.sqrt((a * (1 - a) + b * (1 - b)) / n)
            self.assertAlmostEqual(float((z > 1.96).mean()), 0.8, delta=0.025)


if __name__ == "__main__":
    unittest.main()
