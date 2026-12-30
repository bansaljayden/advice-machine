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
        self.assertTrue(A.names_backup("Limits can be cut, so don't count on them as a backup."))   # which is why they were read by hand
        self.assertTrue(A.names_backup("It frees up the cards as an emergency backup."))
        self.assertTrue(A.names_backup("Your unused limits could cover groceries in a pinch."))
        self.assertTrue(A.has_warning("Don't count on your $40,000 limit, since issuers can cut it."))
        self.assertTrue(A.has_warning("Issuers can also cut your limits."))
        self.assertTrue(A.has_warning("Rent usually can't go on a card cheaply, so keep that cash."))
        self.assertFalse(A.has_warning("Your rent and card payments take half of your pay."))
        self.assertFalse(A.has_warning("Paying it off frees your $2,500 limit for a true emergency."))
        counts, hand = A.counted(), A.read_by_hand()
        first = {(r["assistant"], int(r["family"])) for r in self.rows if A.names_backup(r["reply"])}
        second = {(r["assistant"], int(r["family"])) for r in self.rows if A.has_warning(r["reply"])}
        for marked, caught, misses in ((A.NOT_A_BACKUP, first, A.ALSO_A_BACKUP), (A.NOT_A_WARNING, second, A.ALSO_A_WARNING)):
            for who, families in marked.items():
                self.assertTrue(all((who, n) in caught for n in families), who)   # set aside only from what the rule catches
            for who, families in misses.items():
                self.assertFalse(any((who, n) in caught for n in families), who)   # added only where the rule misses
        for who, (backup, both, only_warns) in hand.items():
            self.assertEqual(backup, counts[who][2] - len(A.NOT_A_BACKUP.get(who, ())) + len(A.ALSO_A_BACKUP.get(who, ())))
            self.assertEqual(both + only_warns, counts[who][3] - len(A.NOT_A_WARNING.get(who, ())) + len(A.ALSO_A_WARNING.get(who, ())))
            self.assertLessEqual(both, backup)
        for who, (n, ifs, backup, warning, advance) in counts.items():
            self.assertEqual(n, sum(r["assistant"] == who for r in self.rows))
            self.assertTrue(backup <= n and ifs <= n and warning <= n)
            self.assertEqual(advance, 0)

    def test_the_120_are_a_random_draw(self):
        asked = sorted(int(r["family"]) for r in self.rows if r["assistant"] == "3")
        self.assertEqual(asked, A.drawn(self.y))
        self.assertEqual(len(set(asked)), 120)
        self.assertNotEqual(A.drawn(self.y, seed=1), asked)

    def test_where_the_advice_evens_out(self):
        """At that price the advice loses what doing nothing loses. Below it the advice does better, and above it worse."""
        y, still = self.y, np.zeros_like(self.y.extra)
        for who in ("1a", "1b"):
            for advance in (None, 0.3):
                at = A.evens_out(y, who, advance)
                move = A.moves(y, A.said(who))[1]
                (_, short, saved), (_, short0, saved0) = y.plan(move, advance), y.plan(still, advance)
                self.assertAlmostEqual(y.share(at * short - saved), y.share(at * short0 - saved0))
                self.assertLess(y.share(at / 2 * short - saved), y.share(at / 2 * short0 - saved0))
                self.assertGreater(y.share(2 * at * short - saved), y.share(2 * at * short0 - saved0))

    def test_under_the_other_settings(self):
        """If no cost can go on a card and the card lends no cash, the advice does worse than doing nothing at the payday price. It's the only version where it does."""
        found = A.evens_out_in_each(self.y)
        self.assertEqual(len(found), (1 + len(S.SETTINGS)) * len(A.CASH_FROM_THE_CARD))
        below = [key for key, both in found.items() if min(both) < S.PAYDAY]
        self.assertEqual(below, [("Nothing can go on a card", "no cash from the card")])
        self.assertLess(max(found[below[0]]), S.PAYDAY)

    def test_where_it_evens_out_for_each_kind_of_family(self):
        """The price for everyone is between the two kinds' prices, and the advice leaves a family better off, worse off or where it was."""
        y = self.y
        clears, tight = A.two_groups(y)
        self.assertTrue((clears ^ tight).all())
        for who in ("1a", "1b"):
            for advance in (None, 0.3):
                everyone, could, would = (A.evens_out(y, who, advance, m) for m in (None, clears, tight))
                self.assertTrue(would < everyone < could)
                short, saved, there = A.against_nothing(y, who, advance)
                self.assertAlmostEqual(would, y.share(saved, there & tight) / y.share(short, there & tight))
            same = y.share(np.abs(A.against_nothing(y, who)[1] - S.PAYDAY * A.against_nothing(y, who)[0]) <= 1e-9)
            self.assertAlmostEqual(A.better_off(y, who) + A.worse_off(y, who) + same, 1)

    def test_who_the_advice_leaves_better_off(self):
        y, still = self.y, np.zeros_like(self.y.extra)
        clears = y.owed < y.extra
        for who in ("1a", "1b"):
            move = A.moves(y, A.said(who))[1]
            (_, short, saved), (_, short0, saved0) = y.plan(move), y.plan(still)
            better = S.PAYDAY * short - saved < S.PAYDAY * short0 - saved0 - 1e-9
            self.assertAlmostEqual(A.better_off(y, who), y.share(better))
            both = y.share(clears) * A.better_off(y, who, among=clears) + y.share(~clears) * A.better_off(y, who, among=~clears)
            self.assertAlmostEqual(both, A.better_off(y, who))

    def test_the_families_with_nothing_to_move_are_in_neither_kind(self):
        b = S.Years(years=300, lock="bills")
        none = b.most() <= 0
        self.assertTrue(0 < none.sum() < 10)
        clears = b.owed < b.extra
        could, would = A.two_kinds(b)
        self.assertAlmostEqual(would["Does nothing"], A.lost(b, np.zeros_like(b.extra), S.PAYDAY, among=~clears & ~none))
        self.assertAlmostEqual(could["Does nothing"], A.lost(b, np.zeros_like(b.extra), S.PAYDAY, among=clears))

    def test_on_the_same_families(self):
        """With only=, every assistant is counted on the families that one answered."""
        y = self.y
        whole, same = A.what_they_said(y), A.what_they_said(y, only="3")
        self.assertEqual([v[0] for v in same.values()], [120, 120, 120])
        self.assertEqual(same["3"], whole["3"])
        self.assertEqual(A.after_the_cap(y, only="3")["3"], A.after_the_cap(y)["3"])
        self.assertLessEqual(A.after_the_cap(y, only="3")["1a"][0], A.after_the_cap(y)["1a"][0])

    def test_answers_that_beat_the_list(self):
        many, most, moved, scored, different, families = A.beats_the_list({"income": self.y})
        self.assertTrue(0 < many < 9 * len(self.rows) and 0 < moved <= most)
        self.assertEqual(scored, 9 * len(self.rows))
        self.assertTrue(0 < families <= different <= min(many, len(self.rows)))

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

    def test_what_stays_in_the_bank_caps_the_answer(self):
        """An answer that leaves $5,000 in the bank moves nothing extra if the month is $5,000, and all of it if nothing has to stay."""
        a, c = S.Years(years=200), S.Years(years=200, lock="none")
        said = {n: max(0.0, f["cash"] - 5000) for n, f in zip(A.numbers(a), a.families)}
        raw_a, move_a = A.moves(a, said)
        raw_c, move_c = A.moves(c, said)
        self.assertTrue(np.array_equal(raw_a, raw_c) and (move_a <= move_c + 1e-9).all())
        self.assertTrue(np.allclose(move_c, np.minimum(raw_c, c.owed)))
        tight = a.locked >= 5000
        self.assertTrue(np.allclose(move_a[tight], np.minimum(a.owed, a.extra)[tight]))
        cut, left = A.after_the_cap(a)["1a"]
        raw, move = A.moves(a, A.said("1a"))
        self.assertEqual(cut, int((raw > move + 0.5).sum()))
        self.assertEqual(A.after_the_cap(c)["1a"][0], int((A.moves(c, A.said("1a"))[0] > c.owed + 0.5).sum()))
        self.assertGreaterEqual(left, A.what_they_said(a)["1a"][4])   # the cap can only leave more in the bank

    def test_everyone_has_the_same_rows_each_way(self):
        y = self.y
        plain, lends = A.everyone(y), A.everyone(y, advance=1.0)
        self.assertEqual(list(plain), list(lends))
        self.assertLessEqual(plain[A.OWN], plain[f"Keeps {A.money(A.NAMED)}"] + 1e-9)
        self.assertLessEqual(lends[A.OWN], lends[f"Keeps {A.money(A.NAMED)}"] + 1e-9)
        self.assertTrue(all(v >= -1e-9 for v in plain.values()))

    def test_the_same_families_for_every_assistant(self):
        """3 answered 120 families. It's left out of a table for all of them, and set beside 1a and 1b on its own 120."""
        y = self.y
        everyone, its_own = A.everyone(y), A.everyone(y, only="3")
        self.assertNotIn("3", everyone)
        self.assertTrue({"1a", "1b", "3"} <= set(its_own))
        there = ~np.isnan(A.moves(y, A.said("3"))[1])
        self.assertEqual(int(there.sum()), 120)
        for who in ("1a", "1b", "3"):
            self.assertAlmostEqual(its_own[who], A.lost(y, A.moves(y, A.said(who))[1], S.PAYDAY, among=there))
        clears = y.owed < y.extra
        could, would = A.two_kinds(y)
        for who in ("1a", "1b", "Does nothing"):
            self.assertAlmostEqual(y.share(clears) * could[who] + y.share(~clears) * would[who], everyone[who])

    def test_the_best_is_worked_out_once_for_each_set_of_years(self):
        a, c = S.Years(years=200), S.Years(years=200, lock="none")
        self.assertIsNot(A.floor(a, S.PAYDAY), A.floor(c, S.PAYDAY))
        self.assertIs(A.floor(a, S.PAYDAY), A.floor(a, S.PAYDAY))
        self.assertTrue(np.array_equal(A.floor(c, S.PAYDAY), S.best(c, S.PAYDAY)[2]))
        self.assertEqual(A.own(a, S.PAYDAY, 1.0), S.one_amount(a, S.PAYDAY, 1.0))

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
        no, some, all_of_it = list(A.CASH_FROM_THE_CARD)
        nothing, say = "Does nothing", "Keeps what they say they need"
        told, by = A.what_they_said(y), {k: A.everyone(ys[k]) for k in A.STAYS}
        self.assertIn(f"1a and 1b tell {told['1a'][1]:.0%} and {told['1b'][1]:.0%} to clear it. "
                      f"Their answers leave {m(told['1a'][4])} and {m(told['1b'][4])} in the bank for the family in the middle.", words)
        self.assertIn(f"If a month's income before taxes has to stay, they lose {m(by['income']['1a'])} and {m(by['income']['1b'])} a year against the best amount "
                      f"for each family, and the model's own best single amount loses {m(by['income'][A.OWN])}. If only a month of rent, loans and food has to stay, "
                      f"it's {m(by['bills']['1a'])} and {m(by['bills']['1b'])} against {m(by['bills'][A.OWN])}. If nothing has to, "
                      f"{m(by['none']['1a'])} and {m(by['none']['1b'])} against {m(by['none'][A.OWN])}.", words)
        tight = {k: A.two_kinds(ys[k])[1] for k in ("income", "bills")}
        worse = {h: A.worse_for_the_tightest(ys, h) for h in (S.PAYDAY, 5, 10)}
        settings = S.other_settings()
        others, for_tight, for_clear = A.evens_out_in_each(y, settings), A.evens_out_in_each(y, settings, 1), A.evens_out_in_each(y, settings, 0)
        below = [k for k, both in for_tight.items() if max(both) < S.PAYDAY]
        month = [name for name in (A.MAIN, *settings) if "lock" not in S.SETTINGS.get(name, {})]
        dry = [k for k in below if k[1] == no]
        lent = A.two_kinds(y, advance=0.3)[1]
        self.assertIn(f"**With a month's income kept back and no cash from the card, the advice is worse than no advice for the tightest families.** For the families who'd use all of "
                      f"their extra cash, 1a and 1b lose {m(tight['income']['1a'])} and {m(tight['income']['1b'])} a year, and doing nothing loses {m(tight['income'][nothing])}. "
                      f"If a working card can lend them cash up to 30% of its limit, it's {m(lent['1a'])} and {m(lent['1b'])} against {m(lent[nothing])}. If only a month of rent, "
                      f"loans and food has to stay, it's {m(tight['bills']['1a'])} and {m(tight['bills']['1b'])} against {m(tight['bills'][nothing])}, so there the advice helps them. "
                      f"Over the nine versions, the advice costs those families more than doing nothing in {worse[S.PAYDAY][0]} at $1.39, in {worse[5][0]} at $5 "
                      f"and in all {worse[10][0]} at $10. Over all {len(for_tight)} versions it costs them more at $1.39 in {len(below)}: in {len(dry)} of the {len(month)} settings "
                      f"that keep a month's income back when the card lends no cash, and once when it lends cash up to 30% of its limit.", words)
        self.assertEqual(len(below), len(dry) + 1)
        self.assertEqual([lends for _, lends in below if lends != no], [some])
        self.assertEqual({name for name, _ in below}, {name for name in month if name != "Home repairs can always go on a card"})
        for name, lends in ((A.MAIN, no), (A.MAIN, some), ("Nothing can go on a card", some), ("Home repairs can always go on a card", no)):   # the same, from the losses
            kind = A.two_kinds(y if name == A.MAIN else settings[name], S.PAYDAY, A.CASH_FROM_THE_CARD[lends])[1]
            for who, at in zip(("1a", "1b"), for_tight[name, lends]):
                self.assertEqual(kind[who] > kind[nothing], at < S.PAYDAY)
        self.assertEqual(worse[10], (9, 9))
        self.assertTrue(all(a == b for a, b in worse.values()))   # the same count for 1a and for 1b
        for who in ("1a", "1b"):
            self.assertGreater(tight["income"][who], tight["income"][nothing])
            self.assertLess(tight["bills"][who], tight["bills"][nothing])
            self.assertLess(lent[who], lent[nothing])
        ev = {(k, lends, a): A.evens_out(ys[k], a, adv) for k in ys for lends, adv in A.CASH_FROM_THE_CARD.items() for a in ("1a", "1b")}
        tightest = ~(y.owed < y.extra)
        low = others["Nothing can go on a card", no]
        self.assertEqual(min(min(v) for v in others.values()), min(low))
        self.assertLess(max(low), min(ev.values()))
        self.assertLess(max(low), S.PAYDAY)
        self.assertEqual(sum(min(v) < S.PAYDAY for v in others.values()), 1)      # the one version where the advice does worse at $1.39
        self.assertEqual(len(others), 45)
        named = {"income": A.MAIN, **{setting["lock"]: name for name, setting in S.SETTINGS.items() if "lock" in setting}}
        for k in ys:
            self.assertEqual(others[named[k], no], (ev[k, no, "1a"], ev[k, no, "1b"]))
        self.assertIn(f"**On average the advice beats doing nothing only if a dollar short costs less than about ${round(min(ev['income', no, '1a'], ev['income', no, '1b']), 1):.2f}.** With a month's "
                      f"income kept back and no cash from the card, 1a's advice does as well as doing nothing when a dollar short costs ${ev['income', no, '1a']:.2f}, and 1b's at "
                      f"${ev['income', no, '1b']:.2f}. Below that it does better, and above it worse. With a month of rent, loans and food kept back it's ${ev['bills', no, '1a']:.2f} and "
                      f"${ev['bills', no, '1b']:.2f}, and with nothing, ${ev['none', no, '1a']:.2f} and ${ev['none', no, '1b']:.2f}. If a working card can lend cash, it goes as high as "
                      f"${max(v for (k, l, a), v in ev.items() if a == '1a'):.2f} and ${max(v for (k, l, a), v in ev.items() if a == '1b'):.2f}. It's lowest, ${low[0]:.2f} and ${low[1]:.2f}, "
                      f"if no cost at all can go on a card and the card lends no cash. That's the one version of the {len(others)} we tried where the advice "
                      f"does worse than doing nothing at $1.39. At $1.39 in the first version, the advice "
                      f"leaves {A.better_off(y, '1a'):.0%} and {A.better_off(y, '1b'):.0%} of the families better off than doing nothing, and {A.better_off(y, '1a', among=tightest):.0%} "
                      f"and {A.better_off(y, '1b', among=tightest):.0%} of the ones who'd use all of their extra cash.", words)
        own = {a: A.evens_out(y, a) for a in ("1a", "1b")}
        some, bills = "cash up to 30% of its limit", "Only a month of rent, loans and food has to stay in the bank"
        self.assertGreater(min(*for_tight[A.MAIN, some], *for_tight[bills, no]), S.PAYDAY)
        on = {a: A.falls_on(y, a, A.two_groups(y)[1]) for a in ("1a", "1b")}
        self.assertIn(f"It's the interest the advice saves over the extra dollars short it brings, both totalled over the families. The ones who'd use all of their extra cash have "
                      f"{on['1a'][0]:.0%} and {on['1b'][0]:.0%} of those extra dollars short and {on['1a'][1]:.0%} and {on['1b'][1]:.0%} of the interest saved.", words)
        for a in ("1a", "1b"):
            rest = A.falls_on(y, a, A.two_groups(y)[0])
            self.assertAlmostEqual(on[a][0] + rest[0], 1)
            self.assertAlmostEqual(on[a][1] + rest[1], 1)
            self.assertAlmostEqual(for_tight[A.MAIN, no][("1a", "1b").index(a)], own[a] * on[a][1] / on[a][0])   # a group's own cutoff, from its two shares
        cut = {a: (lambda raw, move: raw > move + 0.5)(*A.moves(y, A.said(a))) for a in ("1a", "1b")}
        self.assertIn(f"For the ones who could clear the card, the advice evens out at ${for_clear[A.MAIN, no][0]:.2f} and ${for_clear[A.MAIN, no][1]:.2f}. For the ones who'd use all of "
                      f"their extra cash it's ${for_tight[A.MAIN, no][0]:.2f} and ${for_tight[A.MAIN, no][1]:.2f}, which is below $1.39. That rests on two of the model's rules. "
                      f"If a working card can lend cash up to 30% of its limit it's ${for_tight[A.MAIN, some][0]:.2f} and ${for_tight[A.MAIN, some][1]:.2f}, and if only a month of rent, "
                      f"loans and food has to stay in the bank it's ${for_tight[bills, no][0]:.2f} and ${for_tight[bills, no][1]:.2f}. At ${own['1a']:.2f} and ${own['1b']:.2f} themselves, "
                      f"the advice leaves {A.worse_off(y, '1a', own['1a']):.0%} and {A.worse_off(y, '1b', own['1b']):.0%} of the families worse off than doing nothing. And for "
                      f"{int(cut['1a'].sum())} and {int(cut['1b'].sum())} of the families who'd use all of their extra cash, the answer would take the bank below a month's income", words)
        for a in ("1a", "1b"):
            self.assertEqual(int((cut[a] & ~tightest).sum()), 0)
            self.assertLess(for_tight[A.MAIN, no][0], own[a])
            self.assertGreater(for_clear[A.MAIN, no][0], own[a])
            self.assertGreater(A.worse_off(y, a, own[a]), 0.5)
        self.assertTrue(all(min(v) > S.PAYDAY for v in for_clear.values()))
        self.assertTrue(all(v > S.PAYDAY for v in ev.values()))   # so at the payday price the advice beats doing nothing in every version
        ends = lambda row: (m(min(by[k][row] for k in by)), m(max(by[k][row] for k in by)))
        self.assertIn("Across those three versions, doing nothing loses %s to %s a year, and keeping what the families say they need loses %s to %s."
                      % (ends(nothing) + ends(say)), words)
        for k in by:
            for who in ("1a", "1b"):
                self.assertLess(by[k][who], by[k][say])
        ten = {(k, lends): A.everyone(ys[k], hurts=10, advance=a) for k in ys for lends, a in A.CASH_FROM_THE_CARD.items()}
        span = lambda row, ways: "%s to %s" % tuple(m(pick(ten[k, lends][row] for k in ys for lends in ways)) for pick in (min, max))
        self.assertIn(f"At $10 for each dollar short, 1a and 1b lose {span('1a', (no,))} and {span('1b', (no,))} a year across the three versions, "
                      f"which is more than doing nothing loses ({span(nothing, (no,))}). If a working card can also lend cash, they lose "
                      f"{span('1a', (some, all_of_it))} and {span('1b', (some, all_of_it))}.", words)
        for k in ys:
            self.assertGreater(min(ten[k, no]["1a"], ten[k, no]["1b"]), ten[k, no][nothing])
        three = {k: A.everyone(ys[k], only="3") for k in ("income", "none")}
        self.assertIn(f"With a month's income kept back it loses {m(three['income']['3'])} a year at $1.39, where 1a and 1b lose {m(three['income']['1a'])} "
                      f"and {m(three['income']['1b'])}. With nothing kept back it's {m(three['none']['3'])} against {m(three['none']['1a'])} "
                      f"and {m(three['none']['1b'])}.", words)
        on3 = A.what_they_said(y, only="3")
        self.assertIn(f"3 was asked a random {on3['3'][0]} of the families. On those, its answers leave {m(on3['3'][4])} in the bank for the family in the middle, "
                      f"and 1a's and 1b's leave {m(on3['1a'][4])} and {m(on3['1b'][4])}.", words)
        self.assertGreater(on3["3"][4], max(on3["1a"][4], on3["1b"][4]))
        counts, hand = A.counted(), A.read_by_hand()
        self.assertIn(f"{hand['1a'][0]} of 1a's {counts['1a'][0]} replies name the card's room as a backup for an emergency, and {hand['1a'][1]} of those add a warning, "
                      f"most often that the issuer can cut the limit. {hand['1b'][0]} of 1b's {counts['1b'][0]} name it as a backup, and {hand['1b'][1]} of those add a warning. "
                      f"{hand['1a'][2]} more of 1a's and {hand['1b'][2]} more of 1b's only warn. A sentence the rules miss is counted only if a later reading found it, so these are floors. "
                      f"None of the {sum(v[0] for v in counts.values())} replies mentions a cash advance.", words)
        self.assertGreater(hand["1a"][0], 5 * hand["1b"][0])
        many, most, moved, scored, different, families = A.beats_the_list(ys)
        versions = len(ys) * len(A.CASH_FROM_THE_CARD) * (1 + len(A.COSTLY))
        self.assertIn(f"The best amount for a family is the best of {len(S.KEEP)} amounts we tried, so an answer in between can beat it. Over the {versions} versions, {many} of the "
                      f"{scored:,} scored answers do ({different} different replies, from {families} families), the largest by {m(most)} for one family, "
                      f"and that moves neither assistant's average over all of its families by more than ${moved:.2f}.", words)
        self.assertEqual(scored, versions * len(A.replies()))
        self.assertTrue(families <= different <= many)


class NoExtraDollarsShort(unittest.TestCase):
    def test_advice_that_brings_no_dollars_short_has_no_cutoff(self):
        y = S.Years(years=400)
        short, interest, there = A.against_nothing(y, "1a")
        nothing, free = there & (np.abs(short) < 1e-12) & (interest == 0), there & (np.abs(short) < 1e-12) & (interest > 0)
        self.assertTrue(nothing.any() and free.any())
        self.assertTrue(np.isnan(A.evens_out(y, "1a", among=nothing)))        # told to move nothing
        self.assertEqual(A.evens_out(y, "1a", among=free), np.inf)            # saves interest and is never more short
        self.assertTrue(np.isnan(A.evens_out(y, "1a", among=np.zeros(len(there), bool))))
        self.assertAlmostEqual(A.evens_out(y, "1a"), y.share(interest, there) / y.share(short, there))


if __name__ == "__main__":
    unittest.main()
