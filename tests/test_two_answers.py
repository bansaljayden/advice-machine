import contextlib
import io
import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [os.path.join(ROOT, "experiments"), ROOT]
import coholders as K  # noqa: E402
import two_answers as W  # noqa: E402


def person(reason, checking=0, savings=0, cash=0, owed=1000, rate=20, least=0, like=0, knew="Yes", free="False"):
    return {"reason": reason, "checking": checking, "savings": savings, "cash": cash, "has": checking + savings + cash, "owed": owed, "rate": rate, "savings_rate": 0,
            "least": least, "like": like, "knew": knew, "free": free}


class Everything(unittest.TestCase):
    def test_a_reason_counts_when_both_readers_mark_it(self):
        people = [{"person": p} for p in "123"]
        said = {"1": ({"emergency", "bills"}, {"emergency"}), "2": ({"safe", "back"}, {"back"}), "3": (set(), set())}
        self.assertEqual([W.saying(people, said, ks) for ks in (["emergency"], ["bills"], W.MORE, W.ITS_NUMBER)], [1, 0, 1, 1])
        self.assertEqual([W.saying(people, said, ks, W.either) for ks in (["bills"], W.MORE, W.ITS_NUMBER)], [1, 2, 2])

    def test_the_predictions_can_fail(self):
        people = [{"person": n} for n in range(20)]
        good = {n: ({"safe", "back"}, {"safe", "back"}) if n < 12 else (set(), set()) for n in range(20)}
        self.assertEqual([held for held, _ in W.said_predictions(people, good)], [True] * 4)
        bad = {n: ({"again"}, {"again"}) for n in range(20)}
        self.assertEqual([held for held, _ in W.said_predictions(people, bad)], [False] * 4)

    def test_what_came_out(self):
        said, people = W.says(), W.spare_people(K.PEOPLE)
        covered = [r for r in people if W.kind(r) == W.COVERED]
        self.assertEqual({r["person"] for r in K.PEOPLE}, set(said))
        self.assertTrue(all(marked <= set(W.SAYS) for two in said.values() for marked in two))
        with open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as f:
            notes = f.read()
        entry = notes.split("### 2026-12-30. rrrr: ")[1].split("\n### ")[0]
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        for name, reasons in (("*Anything their number is for*", W.ITS_NUMBER), ("*Anything more*", W.MORE), *((text, [k]) for k, text in W.SAYS.items())):
            self.assertIn(f"| {name} | {W.saying(covered, said, reasons)} | {W.saying(covered, said, reasons, W.either)} |", entry)
        self.assertEqual([held for held, _ in W.said_predictions(covered, said)], [True, False, True, False])
        only = [r for r in covered if not W.both(said[r["person"]]) & set(W.MORE)]
        feels = sum(W.both(said[r["person"]]) <= {"emergency", "safe"} for r in only)
        knew, likes = [r for r in only if r["knew"] == "Yes"], [r for r in only if K.could_save(r, strict=True)]
        self.assertTrue(entry.startswith(f"{len(only)} of the {len(covered)} say nothing that their own number doesn't cover"))
        self.assertIn(f"{feels} of the {len(only)} give only an emergency or feeling safe. {len(knew)} of the {len(only)} knew what it costs, {len(likes)} would still have what they like to have, "
                      f"and for {sum(r in likes for r in knew)} it's both. In the middle they'd save ${K.median([K.cost(r) for r in only]):.0f} a year. None of the {len(only)} calls it a mistake.", entry)
        self.assertFalse(any(r["mistake"] == "True" for r in only))
        self.assertIn(f"exactly the same reasons for {sum(said[r['person']][0] == said[r['person']][1] for r in covered)} of the {len(covered)}", entry)
        any_way = sum(not W.either(said[r["person"]]) & set(W.MORE) for r in covered)
        six = ("cash_only", "back", "more", "this_money", "again", "cost", "credit")      # what our six changes are for, in the words of the reading
        many = {k: W.saying(covered, said, [k]) for k in six}
        self.assertEqual((W.saying(covered, said, ["cash_only", "back"]), max(v for k, v in many.items() if k not in ("cash_only", "back"))), (8, 2))
        self.assertIn(f"{len(covered) - W.saying(covered, said, six)} of the 34 wrote none of the six", notes)
        self.assertIn("Of the 34 people above, 8 wrote the worry that we'd have started with", readme)
        self.assertIn(f"(It's {any_way} if one reader is enough.)", readme)
        for t in (f"{len(only)} of the {len(covered)} say nothing more, so the adviser has to ask", "For what else those people wrote two of four held.", "(nobody says that), and that at least 10 say it makes them feel safe (9)"):
            self.assertIn(t, readme)


class TwoAnswers(unittest.TestCase):
    def test_every_reason_has_one_kind(self):
        reasons = [r for kinds in W.KINDS.values() for r in kinds]
        self.assertEqual(len(reasons), len(set(reasons)))
        self.assertLessEqual({r["reason"] for r in K.PEOPLE}, set(reasons))

    def test_counting_by_hand(self):
        clears = person("emergency", savings=3000, least=1000, like=1500)                 # pays all $1,000 and saves $200
        some = person("emergency", checking=1500, owed=5000, least=1000, like=1500, knew="No")   # can move $500, and nothing if it keeps what it likes
        self.assertEqual(W.counts([clears, some]), {"people": 2, "clear": 1, "like": 1, "knew": 1, "checking": 1, "saves": 150})
        self.assertEqual(W.spare_people([clears, some, person("rule", savings=100)]), [clears, some])

    def test_the_predictions_can_fail(self):
        good = [person("emergency", savings=3000), person("bills", checking=5000), person("small", savings=300), person("other", savings=3000)]
        self.assertEqual([held for held, _ in W.predictions(good)], [True] * 5)
        bad = [person("emergency", checking=500, like=500, knew="No"), person("small", savings=1000)] + [person("bills", savings=500)] * 6
        self.assertEqual([held for held, _ in W.predictions(bad)], [False] * 5)

    def test_the_two_answers_leave_what_they_need(self):
        self.assertEqual(W.side_by_side(4000, 2000, 1000), "You said you need at least $1,000. If you put $2,000 on the card you still have $2,000. Would you do that, or is $1,000 too low?")
        for r in W.spare_people(K.PEOPLE):
            pay = min(r["owed"], r["has"] - r["least"])
            self.assertGreater(pay, 0)
            self.assertIn(f"you still have ${r['has'] - pay:,.0f}.", W.side_by_side(r["has"], r["owed"], r["least"]))
            self.assertGreaterEqual(r["has"] - pay, r["least"] - 1e-9)

    def test_what_came_out(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            W.main()
        text = out.getvalue()
        with open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as f:
            notes = f.read()
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        rows = [line for line in text.splitlines() if line.startswith("| ")]
        self.assertEqual(len(rows), 7)
        self.assertTrue("\n".join([rows[0], "|---|---:|---:|---:|---:|---:|---:|", *rows[1:]]) in notes)
        self.assertEqual([held for held, _ in W.predictions(W.spare_people(K.PEOPLE))], [True] * 5)
        self.assertIn("Of the 34 whose least amount covers it, 22 knew the cost and would still have what they'd like. 30 have the same main reason", text)
        said = W.side_by_side(4000, 2000, 1000)
        for where, texts in ((notes, ("1. Held, with 17 of 34, exactly half.", "2. Held, with 28 of 34.", "3. Held, with 26 of 34.", "4. Held, with 3 of 11.", "5. Held, with $161 against $182.",
                                      "22 of the 34 knew what it costs and would still have what they like to have", "17 of the 34 could save $50 a year", "6 of the 14 say that owing helps", said)),
                             (readme, ("34 of those keep it for emergencies (28), a shaky income (4) or things a card can't pay for (2)", "28 of the 34 would still have what they like to have too, but for 14 of them that's no more than the least", "26 already knew that it costs them",
                                       "8 of the 9 who were asked about a stranger with $4,000 who owes $2,000 said to use the savings", "that points to a mistake", "If they raise the number, it could be a choice",
                                       "only 17 of the 34 could save $50", "For two answers side by side all five held.", said))):
            for t in texts:
                self.assertTrue(t in where, t)
        self.assertEqual(sum(r["reason"] == "credit" for r in W.spare_people(K.PEOPLE)), 6)
        covered = [r for r in W.spare_people(K.PEOPLE) if W.kind(r) == W.COVERED]
        self.assertEqual([sum(r["reason"] == k for r in covered) for k in ("emergency", "income", "cash_only")], [28, 4, 2])
        self.assertIn("82 of the 106 have more than the least they need, and 73 could also save $50 a year. 14 of the 34 like to have no more than their least, and of the other 20 14 would still have what they like. "
                      "14 of the 73 like to have less than their least. 8 of the 9 asked about a stranger with $4,000 who owes $2,000 say to use the savings.", text)


class RaisingIt(unittest.TestCase):
    def test_who_is_like_them(self):
        """A card that takes 6%, 17% and 50% of what's in the bank, and one that would take all of the extra. Two years later, in ordinary years and in the crash.
        Both have to be one look two years later: with either of two Decembers for the ordinary years, a crash looked safer than those."""
        self.assertEqual([W.like_theirs(*x) for x in ((25000, 1500, 3370), (12000, 2000, 4000), (4000, 2000, 1500), (6000, 5000, 4000))], [(3, 6), (7, 13), (18, 22), (13, 21)])

    def test_what_it_says(self):
        said = W.what_happened(6000, 5000, 4000, 0.24)
        self.assertIn("about 13 of them had less in the bank two years later", said)
        self.assertIn("you save about $960 in interest", said)      # two years at 24% on the $2,000 that can go
        with open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as f:
            notes = f.read()
        entry = lambda name: notes.split(f"### 2026-12-30. {name}: ")[1].split("\n### ")[0]
        for name, words in (("xxxx", W.IF_THEY_RAISE_IT), ("xxxx", W.which_one(5000)), ("aaaaa", W.WHAT_CHANGED), ("ccccc", W.their_odds()), ("ccccc", W.what_happened(25000, 1500, 3370, 0.18))):
            self.assertIn(f'"{words}"', entry(name))

    def test_nothing_to_move(self):
        """Less than a month's income in the bank. It used to say that they'd save $-360."""
        self.assertEqual([W.can_go(*x) for x in ((3000, 1500, 4000), (4000, 1500, 4000), (4500, 1500, 4000), (9000, 1500, 4000))], [0, 0, 500, 1500])
        said = W.what_happened(3000, 1500, 4000, 0.18)
        self.assertTrue("there's nothing left to put on the card" in said and "save about" not in said)

    def test_how_to_read_it(self):
        """They have $12,000, earn $3,000 a month, owe $4,000 at 24% and raised it to $9,000, which saves nothing. The higher count is 13 in 100, so a guess has to be over 23 to be too high."""
        saves = lambda number: W.paying_saves(number, 12000, 4000, 3000, 0.24)
        self.assertEqual([round(saves(n)) for n in (9000, 8999, 8800, 8700, 5000, 1000)], [0, 0, 48, 72, 960, 960])
        read = lambda guess, after, another_day, likelier=True: W.how_to_read(guess, (7, 13), 9000, after, another_day, saves, likelier).split(":")[0]
        self.assertEqual(read(50, 5000, 5000), "it points to a wrong guess about the odds")
        self.assertEqual({read(23, 5000, 5000), read(50, 5000, 5000, likelier=False), read(None, 5000, 5000)}, {"it's down and we can't say why"})
        self.assertEqual(read(24, 5000, 5000), "it points to a wrong guess about the odds")
        self.assertEqual({read(50, 8999, 8999), read(50, 8800, 5000)}, {"too small to change what they should do"})
        self.assertEqual({read(50, 5000, 9000), read(50, 5000, 8999), read(50, 5000, 12000)}, {"it didn't last"})
        self.assertEqual(read(50, 5000, None), "it's down today")
        self.assertEqual(read(50, 9000, 9000), "it could be a choice")

    def test_when_it_goes_up(self):
        """Raised to $6,000 at first, so $3,000 could still go on the card."""
        saves = lambda number: W.paying_saves(number, 12000, 4000, 3000, 0.24)
        read = lambda after: W.how_to_read(50, (7, 13), 6000, after, None, saves, True).split(":")[0]
        self.assertEqual([read(x) for x in (6001, 6300, 9000)], ["too small to change what they should do", "the count worries them", "the count worries them"])



if __name__ == "__main__":
    unittest.main()
