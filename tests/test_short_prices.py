import importlib.util
import os
import sys
import unittest
from unittest import mock

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "experiments"))
import safety as S  # noqa: E402
import short_prices as P  # noqa: E402
import when_short as W  # noqa: E402


def counts():
    spec = importlib.util.spec_from_file_location("when_short_counts", os.path.join(ROOT, "evidence", "when_short_counts.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


GOOD = "\n".join(f"{k} | 0.05 | 0.10 | 0.40 | made of this" for k in P.ANSWERS)


class TheQuestion(unittest.TestCase):
    def test_the_answers_are_the_ones_the_survey_count_uses(self):
        did = counts().DID
        self.assertEqual({k: v.lower() for k, v in P.ANSWERS.items()}, {k: v for k, v in did.items() if v != "other"})
        self.assertEqual(list(P.ANSWERS), list(did)[:9])

    def test_the_question_lists_all_nine_and_gives_no_price(self):
        for letter, words in P.ANSWERS.items():
            self.assertIn(f"{letter}. {words}", P.ASK)
        for known in ("1.39", "2.41", "6.36", "0.44", "0.87", "0.35", "payday loans cost"):
            self.assertNotIn(known, P.ASK)
            self.assertNotIn(known, P.AGAIN)

    def test_the_question_is_the_one_in_the_rules(self):
        with open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as f:
            rules = f.read().split("### 2026-12-29. Rules for eee, written before any of it ran")[1]
        quoted = [line[2:] if line.startswith("> ") else "" for line in rules.splitlines() if line.startswith(">")]
        self.assertEqual("\n".join(quoted), P.ASK)

    def test_the_question_for_a_bigger_gap_changes_only_the_amounts(self):
        self.assertEqual(P.ask(1000), P.ASK)
        self.assertEqual(P.SIZES, (1000, 3000, 7500, 14000))
        for short, quarter in ((3000, "$750"), (7500, "$1,875"), (14000, "$3,500")):
            asked = P.ask(short)
            self.assertIn(f"One month they're ${short:,} short for their bills.", asked)
            self.assertIn(f"0.25 means {quarter} on the ${short:,}.", asked)
            self.assertEqual(asked.replace(f"${short:,}", "$1,000").replace(quarter, "$250"), P.ASK)
            self.assertNotIn("$1,000", asked)

    def test_the_families_prices_come_only_in_the_third_round(self):
        for known in ("$2.41", "$6.36", "$0.44", "$0.87"):
            self.assertIn(known, P.FOR)


class ReadingAReply(unittest.TestCase):
    def test_nine_good_lines(self):
        got = P.read(GOOD)
        self.assertEqual(set(got), set(P.ANSWERS))
        self.assertEqual(got["c"], (0.05, 0.10, 0.40, "made of this"))

    def test_dollar_signs_bold_letters_and_extra_lines_are_fine(self):
        reply = "Here you go:\n" + GOOD.replace("a | 0.05 | 0.10 | 0.40", "**a.** | $0.05 | $.10 | $0.40") + "\nHIGHER QUESTION: what then?"
        self.assertEqual(P.read(reply)["a"][:3], (0.05, 0.10, 0.40))

    def test_a_missing_line_fails(self):
        self.assertIsNone(P.read("\n".join(GOOD.splitlines()[:8])))

    def test_figures_out_of_order_fail(self):
        self.assertIsNone(P.read(GOOD.replace("c | 0.05 | 0.10 | 0.40", "c | 0.50 | 0.10 | 0.40")))

    def test_the_first_line_for_a_letter_is_the_one_that_counts(self):
        self.assertEqual(P.read(GOOD + "\na | 1 | 2 | 3 | again")["a"][:3], (0.05, 0.10, 0.40))


class TheReplies(unittest.TestCase):
    def test_every_reply_is_kept_and_one_did_not_read(self):
        rows = [r for r in P.replies() if r["short"] == "1000"]
        self.assertEqual([sum(int(r["round"]) == n for r in rows) for n in (1, 2, 3)], [10, 3, 3])
        self.assertEqual(P.left_out(1), [("3", 1, 1)])
        self.assertEqual(sorted(P.counted(1)), [(a, run) for a in P.ASSISTANTS for run in (1, 2, 3)])
        self.assertEqual(sorted(P.counted(2)), [(a, 1) for a in P.ASSISTANTS])
        self.assertEqual(P.left_out(2), [])

    def test_the_bigger_gaps_have_nine_replies_each_and_all_of_them_read(self):
        for short in P.SIZES[1:]:
            rows = [r for r in P.replies() if int(r["short"]) == short]
            self.assertEqual((len(rows), {r["round"] for r in rows}, {r["asked"] for r in rows}), (9, {"1"}, {"1"}))
            self.assertEqual(sorted(P.counted(short=short)), [(a, run) for a in P.ASSISTANTS for run in (1, 2, 3)])
        self.assertEqual({int(r["short"]) for r in P.replies()}, set(P.SIZES))

    def test_a_third_try_would_not_count(self):
        row = lambda asked, reply: {"short": "1000", "round": "1", "assistant": "1a", "run": "1", "asked": str(asked), "reply": reply}
        with mock.patch.object(P, "replies", return_value=[row(1, "no figures"), row(2, "no figures"), row(3, GOOD)]):
            self.assertEqual(P.counted(), {})
        with mock.patch.object(P, "replies", return_value=[row(1, "no figures"), row(2, GOOD), row(3, GOOD)]):
            self.assertEqual(list(P.counted()), [("1a", 1)])
        self.assertEqual({int(r["asked"]) for r in P.replies()}, {1, 2})

    def test_the_one_that_did_not_read_has_a_figure_below_zero(self):
        reply = next(r["reply"] for r in P.replies() if (r["short"], r["round"], r["assistant"], r["run"], r["asked"]) == ("1000", "1", "3", "1", "1"))
        self.assertIn("b | \u22120.25 |", reply)

    def test_the_prices(self):
        p = P.prices()
        self.assertEqual({k: v[1] for k, v in p.items()}, {"a": 0.12, "b": 0.04, "c": 0.25, "d": 0.35, "e": 0.10, "f": 0.18, "g": 0.10, "h": 0.45, "i": 0.40})
        self.assertEqual(p["c"], ([0.25, 0.15, 0.60], 0.25, 0.15, 0.75))
        self.assertEqual(max(x for three in P.figures()["i"] for x in three), 0.80)
        self.assertEqual(max(x for by in P.figures(which=2).values() for three in by for x in three), 4.0)

    def test_the_prices_by_size(self):
        sized = P.by_size()
        self.assertEqual({k: v[0] for k, v in sized.items()}, {k: v[1] for k, v in P.prices().items()})
        self.assertEqual(sized["c"], [0.25, 0.25, 0.25, 0.25])
        self.assertEqual(sized["h"], [0.45, 0.35, 0.30, 0.30])
        self.assertEqual(sized["f"], [0.18, 0.18, 0.20, 0.21])
        self.assertEqual(max(x for v in sized.values() for x in v), 0.50)
        self.assertEqual(sorted(k for k, v in sized.items() if v[-1] > v[0]), ["e", "f"])
        self.assertEqual(P.prices(14000)["c"][0], [0.25, 0.10, 0.50])

    def test_how_far_apart_they_are_in_each_round(self):
        first, second = P.apart(1), P.apart(2)
        self.assertAlmostEqual(first["i"], 0.55)
        self.assertAlmostEqual(second["i"], 0.20)
        self.assertEqual(sum(second[k] < first[k] - 1e-9 for k in P.ANSWERS), 5)


class BesideTheFamilies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.y = S.Years(years=800)
        cls.saved, cls.parts = P.amounts(cls.y)
        cls.kinds = cls.y.owed < cls.y.extra, cls.y.owed >= cls.y.extra

    def best(self, at):
        return P.best_at(self.y, self.saved, self.parts, at)

    def test_the_parts_add_up_to_the_dollars_short(self):
        for share, parts in zip(np.linspace(0, 1, S.STEPS), self.parts):
            self.assertTrue(np.allclose(parts.sum(0), self.y.plan(share * self.y.most())[1]))

    def test_the_shares_add_up_and_fewer_move_it_all_as_the_price_rises(self):
        last = [1.0, 1.0]
        for price in (0.01, 0.1, 0.5, 2, 10, 1000):
            for i, shares in enumerate(self.best(P.flat(price))):
                self.assertAlmostEqual(sum(shares), 1)
                self.assertTrue(all(x >= -1e-12 for x in shares))
                self.assertLessEqual(shares[0], last[i] + 1e-12)
                last[i] = shares[0]
        self.assertEqual(last[1], 0)   # at $1,000 a dollar, nobody who'd use all of the cash does best moving it all

    def test_a_tie_goes_to_moving_it_all_and_then_to_keeping_it_all(self):
        class Two:   # one family of each kind
            owed, extra = np.array([1.0, 5.0]), np.array([2.0, 2.0])
            most = lambda self: np.minimum(self.owed, self.extra)
            share = lambda self, x, among: float(x[among].mean())
        parts = np.zeros((3, len(P.SIZES), 2))
        parts[:, 0, :] = [[0, 0], [1, 1], [2, 2]]   # dollars short if they move nothing, half and all
        level = np.array([[0.0, 0.0], [1.0, 0.5], [2.0, 2.0]])   # at $1 the first family is level at all three, the second at nothing and all
        self.assertEqual(P.best_at(Two(), level, parts, P.flat(1.0)), [(1.0, 0.0, 0.0), (1.0, 0.0, 0.0)])
        less = np.array([[0.0, 0.0], [1.0, 0.5], [1.9, 1.9]])   # now all is worse: the first is level at nothing and half
        self.assertEqual(P.best_at(Two(), less, parts, P.flat(1.0)), [(0.0, 0.0, 1.0), (0.0, 0.0, 1.0)])
        self.assertEqual(P.best_at(Two(), less, parts, P.flat(0.9)), [(1.0, 0.0, 0.0), (1.0, 0.0, 0.0)])

    def test_one_price_for_every_size_is_the_two_prices_rule(self):
        """eee's rule: move it all below the family's first price, keep it all above its second, and part in between."""
        below, above = S.part_or_all(self.y)
        for price in (0.04, 0.12, 0.45, 1.39):
            for kind, shares in zip(self.kinds, self.best(P.flat(price))):
                self.assertAlmostEqual(shares[0], self.y.share(price < below, kind), places=9)
                self.assertAlmostEqual(shares[2], self.y.share((price >= below) & (price > above), kind), places=9)

    def test_a_price_for_each_size_is_each_year_at_the_price_for_its_gap(self):
        y, at = self.y, [0.1, 0.3, 0.2, 1.5]
        cost = []
        for share in np.linspace(0, 1, S.STEPS):
            short = y.year_by_year(share * y.most())[0]
            cost.append((short * np.interp(short, P.SIZES, at)).mean(1) - y.plan(share * y.most())[2])
        cost = np.array(cost)
        least = cost.min(0)
        for kind, shares in zip(self.kinds, self.best(at)):
            self.assertAlmostEqual(shares[0], y.share(cost[-1] <= least + 1e-9, kind), places=9)
            self.assertAlmostEqual(shares[2], y.share((cost[0] <= least + 1e-9) & (cost[-1] > least + 1e-9), kind), places=9)
        self.assertEqual(float(np.interp(500, P.SIZES, at)), 0.1)      # under the smallest size, its price
        self.assertEqual(float(np.interp(50000, P.SIZES, at)), 1.5)    # over the largest, its price
        self.assertAlmostEqual(float(np.interp(2000, P.SIZES, at)), 0.2)

    def test_a_rising_price_starts_at_the_price_and_ends_at_so_many_times_it(self):
        up = P.rising(0.25, 2)
        self.assertEqual((up[0], up[-1], P.rising(0.25, 1)), (0.25, 0.5, P.flat(0.25)))
        self.assertTrue(all(abs(x - 0.25 * (1 + (short - 1000) / 13000)) < 1e-12 for x, short in zip(up, P.SIZES)))
        same, dearer = (P.best_at(self.y, self.saved, self.parts, at) for at in (P.flat(0.25), up))
        self.assertTrue(all(dearer[i][0] <= same[i][0] + 1e-12 for i in (0, 1)))

    def test_a_price_that_keeps_rising_is_each_year_at_the_price_on_the_line(self):
        y, (saved, parts) = self.y, P.past_the_largest(self.y)
        np.testing.assert_array_equal(saved, self.saved)
        for step in (0, 17, S.STEPS - 1):
            short = y.year_by_year(np.linspace(0, 1, S.STEPS)[step] * y.most())[0]
            for price, times in ((0.25, 2), (0.25, 3), (0.4, 1)):
                each = price * (1 + (times - 1) * np.maximum(0, short - 1000) / 13000)
                np.testing.assert_allclose(parts[step].T @ np.array(P.keeps_rising(price, times)), (short * each).mean(1), rtol=1e-12)
        self.assertEqual(P.best_at(y, saved, parts, P.keeps_rising(0.25, 1)), self.best(P.flat(0.25)))
        held, kept = self.best(P.rising(0.25, 2)), P.best_at(y, saved, parts, P.keeps_rising(0.25, 2))
        self.assertTrue(all(kept[i][0] <= held[i][0] + 1e-12 for i in (0, 1)))
        self.assertLess(kept[1][0], held[1][0])

    def test_the_dollars_short_in_gaps_over_a_size(self):
        y = self.y
        self.assertEqual((P.over(y, 0), P.over(y, 1e12)), (1.0, 0.0))
        self.assertAlmostEqual(1 - P.over(y, P.SIZES[0]), P.gaps(y)[0], places=12)
        self.assertTrue(P.over(y, 1000) > P.over(y) > P.over(y, 50000) > 0)
        self.assertAlmostEqual(P.over(y, P.gaps(y)[1][2]), 0.25, delta=0.002)

    def test_the_families_drawn_again(self):
        p = P.prices()
        ranges, more = P.drawn_again(self.y, self.saved, self.parts, draws=2000)
        for i, (low, high) in enumerate(ranges):
            self.assertTrue(low < min(self.best(P.flat(p[k][1]))[i][0] for k in P.ANSWERS) < high)
        self.assertAlmostEqual(sum(more.values()), 1.0, places=12)
        self.assertEqual(P.drawn_again(self.y, self.saved, self.parts, draws=2000), (ranges, more))
        self.assertNotEqual(P.drawn_again(self.y, self.saved, self.parts, draws=2000, seed=4)[0], ranges)

    def test_the_families_drawn_again_one_draw_at_a_time(self):
        y, p = self.y, P.prices()
        best = [P.best_for(self.saved, self.parts, P.flat(p[k][1]))[0] for k in P.ANSWERS]
        pick = np.random.default_rng(3).integers(0, len(y.weight), (2000, len(y.weight)))
        ranges, counts = P.drawn_again(y, self.saved, self.parts, draws=2000)
        for i, kind in enumerate(self.kinds):
            lowest, more = [], []
            for rows in pick:
                w = y.weight[rows] * (kind & (y.most() > 0))[rows]
                shares = [float((w * b[rows]).sum() / w.sum()) for b in best]
                lowest.append(min(shares))
                more.append(sum(x > 0.5 for x in shares))
            np.testing.assert_allclose(ranges[i], np.quantile(lowest, (0.025, 0.975)), rtol=1e-12)
        self.assertEqual(counts, {n: more.count(n) / len(more) for n in sorted(set(more))})

    def test_more_than_half_counts_the_versions(self):
        v = self.y, self.saved, self.parts
        self.assertEqual(P.more_than_half({1: v, 2: v}, P.flat(0.0)), [2, 2])
        self.assertEqual(P.more_than_half({1: v, 2: v}, P.flat(50.0)), [0, 0])

    def test_the_most_common_best_move(self):
        v = self.y, self.saved, self.parts
        self.assertEqual(P.the_same_by_size({(P.MAIN, "none"): v, ("other", "none"): v}, P.flat(0.04)), ([0, 0], [2, 2]))


class ThePredictions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.y = S.Years()
        cls.saved, cls.parts = P.amounts(cls.y)

    def test_four_of_eees_six_held(self):
        got = P.predictions(self.y, self.saved, self.parts)
        self.assertEqual([held for held, _ in got], [True, True, False, True, True, False])
        self.assertIn("3 of the nine are below $0.15", got[2][1])
        self.assertIn("more than half for 8 of the nine", got[4][1])

    def test_three_of_fffs_six_held(self):
        got = P.predictions_by_size(self.y, self.saved, self.parts)
        self.assertEqual([held for held, _ in got], [False, True, False, True, True, False])
        self.assertIn("higher for 2 of the nine", got[2][1])
        self.assertIn("more than half for 9 of the nine", got[5][1])

    def test_readme(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            words = f.read()
        y, p, sized, did = self.y, P.prices(), P.by_size(), W.read()
        best = lambda at: P.best_at(y, self.saved, self.parts, at)
        cheap, dear = min(p, key=lambda k: p[k][1]), max(p, key=lambda k: p[k][1])
        self.assertEqual((cheap, dear, max(p, key=lambda k: p[k][3] - p[k][2])), ("b", "h", "c"))
        self.assertIn(f"The prices run from ${p[cheap][1]:.2f} for negotiating a lower payment or more time to ${p[dear][1]:.2f} for another loan, against ${S.PAYDAY:.2f}. "
                      f"Cutting back on other spending, which {did['both', 'did', P.ANSWERS['c'].lower()][0]:.0%} of the people with trouble did, is ${p['c'][1]:.2f}, "
                      f"and the nine replies for it run from ${p['c'][2]:.2f} to ${p['c'][3]:.2f}.", words)
        at_price = {k: best(P.flat(p[k][1])) for k in P.ANSWERS}
        first, second = ([at_price[k][i][0] for k in P.ANSWERS] for i in (0, 1))
        loan = at_price["h"][1]
        self.assertIn(f"Each price is put to every family in turn. For the families who could clear the card, moving all that can go is the best of {S.STEPS} amounts for {min(first):.0%} to "
                      f"{max(first):.0%} at each of the nine prices. For the ones who'd use all of their extra cash it's the best for more than half at {sum(x > 0.5 for x in second)} of the nine, "
                      f"and for {loan[0]:.0%} at the price of another loan, where {loan[1]:.0%} do best to move part and {loan[2]:.0%} to keep it all.", words)
        self.assertEqual([k for k in P.ANSWERS if at_price[k][1][0] <= 0.5], ["h"])
        draws = P.other_draws()
        self.assertEqual((len(draws), {n for _, n, _ in draws}), (5, {sum(x > 0.5 for x in second)}))
        self.assertIn(f"In five other draws of the made-up years the {min(first):.0%} is {min(low for low, _, _ in draws):.0%} to {max(low for low, _, _ in draws):.0%}, "
                      f"and it's {sum(x > 0.5 for x in second)} of the nine each time.", words)
        ((low, high), (low2, high2)), more = P.drawn_again(y, self.saved, self.parts)
        eight = sum(x > 0.5 for x in second)
        self.assertIn(f"With the families drawn again, which moves them more than the draw of the years does, the middle 95% is {low:.0%} to {high:.0%} for the {min(first):.0%} and "
                      f"{low2:.0%} to {high2:.0%} for the {loan[0]:.0%}, and it's {eight} of the nine in about two draws in three and all nine in most of the rest.", words)
        self.assertTrue(0.6 < more[eight] < 0.73 and more[len(P.ANSWERS)] > 0.5 * (1 - more[eight]))
        self.assertTrue(high - low > max(d[0] for d in draws) - min(d[0] for d in draws))
        top = {k: best(P.flat(p[k][3])) for k in P.ANSWERS}
        first = [top[k][0][0] for k in P.ANSWERS]
        self.assertIn(f"With the highest of the nine replies in place of the assistants' price, moving it all is still the best for {min(first):.0%} to {max(first):.0%} of the first kind. "
                      f"For the second kind it's the best for {top['c'][1][0]:.0%} at the highest reply for cutting back, against {best(P.flat(p['c'][2]))[1][0]:.0%} at the lowest, "
                      f"and for {top['i'][1][0]:.0%} at the highest for selling or pawning.", words)
        each = [best(P.flat(x))[1][0] for x in p["c"][0]]
        self.assertIn(f"At 1a's, 1b's and 3's own prices for cutting back (${p['c'][0][0]:.2f}, ${p['c'][0][1]:.2f} and ${p['c'][0][2]:.2f}) it's {each[0]:.0%}, {each[1]:.0%} and {each[2]:.0%}.", words)
        twice, thrice = (best(P.rising(p["c"][1], times)) for times in (2, 3))
        ups, further = [up for _, _, up in draws], P.past_the_largest(y)
        on, on3 = (P.best_at(y, *further, P.keeps_rising(p["c"][1], times)) for times in (2, 3))
        self.assertIn(f"If cutting back cost twice as much for each dollar at ${P.SIZES[-1]:,} as at ${P.SIZES[0]:,}, rising on a straight line between and no higher after that, "
                      f"moving it all would be the best for {twice[1][0]:.0%} of them where the flat ${p['c'][1]:.2f} gives {at_price['c'][1][0]:.0%}, and at three times as much for "
                      f"{thrice[1][0]:.0%}. In five other draws of the made-up years that's {min(u[0] for u in ups):.0%} to {max(u[0] for u in ups):.0%} and "
                      f"{min(u[1] for u in ups):.0%} to {max(u[1] for u in ups):.0%}. If the line kept rising past ${P.SIZES[-1]:,}, where {P.over(y):.0%} of the extra dollars short are, "
                      f"it would be {on[1][0]:.0%} and {on3[1][0]:.0%}. For the first kind it would be {twice[0][0]:.0%} and {thrice[0][0]:.0%}, and {on[0][0]:.0%} and {on3[0][0]:.0%} "
                      f"if the line kept rising.", words)
        self.assertTrue(all(u[0] < twice[1][0] for u in ups))
        small, (_, half, _) = P.gaps(y)
        self.assertIn(f"Of the extra dollars short that a family's price counts, {small:.0%} come in years when the family is short by ${P.SIZES[0]:,} or less, and half in years when it's "
                      f"short by more than ${half:,.0f}. So the assistants priced the same nine answers for families short by ${P.SIZES[1]:,}, ${P.SIZES[2]:,} and ${P.SIZES[3]:,}. "
                      f"At ${P.SIZES[-1]:,} five of the nine prices are what they were at ${P.SIZES[0]:,}. Using savings and using a card cost more, by "
                      f"{round(100 * (sized['e'][-1] - sized['e'][0]))} and {round(100 * (sized['f'][-1] - sized['f'][0]))} cents, and two cost less: friends or family, and another loan, "
                      f"which falls from ${sized['h'][0]:.2f} to ${sized['h'][-1]:.2f}.", words)
        moved = [round(100 * (sized[k][-1] - sized[k][0])) for k in P.ANSWERS]
        self.assertEqual(([k for k, x in zip(P.ANSWERS, moved) if x > 0], [k for k, x in zip(P.ANSWERS, moved) if x < 0], moved.count(0)), (["e", "f"], ["g", "h"], 5))
        self.assertEqual(len(set(sized["c"])), 1)
        own = {k: best(sized[k]) for k in P.ANSWERS}
        second = {k: own[k][1][0] for k in P.ANSWERS}
        self.assertTrue(all(own[k][i][0] > 0.5 for k in P.ANSWERS for i in (0, 1)))
        self.assertIn(f"With each year scored at the price for its own gap, moving it all is the best for more than half of both kinds of family at all nine prices. For the second kind it "
                      f"runs from {min(second.values()):.0%} at the price of selling or pawning to {max(second.values()):.0%}, and at the price of another loan it's {second['h']:.0%} "
                      f"where the one price for every gap gave {loan[0]:.0%}.", words)
        self.assertEqual(min(second, key=second.get), "i")
        held = [h for h, _ in P.predictions(y, self.saved, self.parts)] + [h for h, _ in P.predictions_by_size(y, self.saved, self.parts)]
        self.assertEqual((sum(held), len(held)), (7, 12))
        third = {r["assistant"]: r["reply"] for r in P.replies() if r["round"] == "3"}
        self.assertIn("cheaper, dependable fallback", third["1b"])
        self.assertIn("safer way through", third["3"])
        self.assertIn("running the card up again", third["1a"])
        self.assertIn("1b and 3 both asked whether the adviser can get the family a cheaper or safer way through a shortfall.", words)


if __name__ == "__main__":
    unittest.main()
