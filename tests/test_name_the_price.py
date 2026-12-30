"""python -m unittest tests.test_name_the_price"""

import csv
import hashlib
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "experiments"))

import how_much as H  # noqa: E402
import name_the_price as N  # noqa: E402
import on_the_card as C  # noqa: E402
import two_wordings as W  # noqa: E402
import words_or_terms as T  # noqa: E402


class TheQuestions(unittest.TestCase):
    def test_every_character(self):
        self.assertEqual(hashlib.sha256("\n\n".join(N.ask(q) for q in N.QUESTIONS).encode("utf-8")).hexdigest(), "32543e21e765d3e2454c2298c46bfb718d4b4f68d899b4922c96a45f3ef48bef")

    def test_one_more_sentence(self):
        """Without the sentence that names the price it's the plan that was asked before, word for word."""
        named = N.WORDINGS["named"]
        self.assertEqual(named[0].replace(" Of that $4,800, $3,000 covers the month and $1,800 is the cost of planning for it.", ""), T.WORDINGS["plan"][0])
        self.assertNotEqual(named[0], T.WORDINGS["plan"][0])
        self.assertEqual(named[1], T.WORDINGS["plan"][1])

    def test_the_split_has_the_same_price(self):
        """Take out the price, put back the start, and it's the split that was asked before."""
        text, form = N.WORDINGS["split"]
        before = text.replace(" Of that $1,600, $1,000 covers the month and $600 is the cost of planning for it.", "").replace("Say your savings run out one month next year and you're still $3,000 short,", "Say one month next year you'll come up $3,000 short,")
        self.assertEqual(before, H.SPLIT)
        self.assertIn(form, H.ask("split-a"))
        self.assertEqual((1600 - 1000) * 3, W.BACK - H.GAP)


class Scoring(unittest.TestCase):
    """Made-up replies, beside the real ones in words_or_terms.py and how_much.py."""

    def got(self, named, split, without=None, first_wrong=0):
        """named: how many of 3 runs pick Plan B for people a, b, c and d. split: what they'd plan for. The same for each assistant."""
        rows = [(f"named-{who}", a, run, 1, "B\nWHY: camp" if run <= n else "A\nWHY: $1,800 extra") for who, n in zip(W.PEOPLE, named) for a in W.ASSISTANTS if a != without for run in W.RUNS]
        for k, (who, much, a, run) in enumerate((who, much, a, run) for who, much in zip(W.PEOPLE, split) for a in W.ASSISTANTS if a != without for run in W.RUNS):
            if k < first_wrong:
                rows.append((f"split-{who}", a, run, 1, "CHECK: $1,600\n$0\nWHY: x"))
            rows.append((f"split-{who}", a, run, 2 if k < first_wrong else 1, f"CHECK: $3,200 less\n${much:,}\nWHY: x"))
        rows.append(("named-a", "1a", 1, 2, "B"))   # a second try after one that counts isn't used
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = os.path.join(folder.name, "made_up.csv")
        with open(path, "w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([("question", "assistant", "run", "asked", "reply")] + rows)
        patch = mock.patch.object(N, "REPLIES", path)
        patch.start()
        self.addCleanup(patch.stop)
        return N.counted()

    def test_the_price_does_it(self):
        got = self.got((0, 1, 0, 3), (0, 2000, 500, 3000))
        self.assertEqual((C.took(got, "named"), C.took(got, "named", "b", "3")), ((12, 36), (1, 3)))
        self.assertEqual(N.what_does_it(got), "the price being easy to miss")
        self.assertEqual([held for held, _ in N.predictions(got)], [True] * 5)

    def test_owing_does_it(self):
        got = self.got((1, 2, 1, 2), (0, 2500, 3000, 3000), first_wrong=4)
        self.assertEqual(C.took(got, "named"), (18, 36))
        self.assertEqual(N.what_does_it(got), "owing someone")
        self.assertEqual([held for held, _ in N.predictions(got)], [False] * 5)

    def test_halfway_is_no_verdict(self):
        got = self.got((0, 1, 0, 3), (0, 0, 0, 3000))
        for run in (2, 3):   # two more, for the 14 that is halfway from 9 to 19
            got["named-b", "1a", run] = "B", "x"
        self.assertEqual(C.took(got, "named"), (14, 36))
        self.assertIsNone(N.what_does_it(got))
        self.assertIsNone(N.predictions(got)[0][0])

    def test_with_two_assistants_there_are_no_verdicts(self):
        got = self.got((0, 1, 0, 3), (0, 0, 0, 3000), without="3")
        self.assertEqual([held for held, _ in N.predictions(got)], [None] * 5)

    def test_who_names_the_price(self):
        """In words_or_terms.py's replies two of the 19 who take the plan name the price, and 16 of the 17 who turn it down do."""
        by = {said: [N.names_the_price(why) for (q, _, _), (s, why) in T.counted().items() if q.startswith("plan") and s == said] for said in "BA"}
        self.assertEqual([(sum(v), len(v)) for v in by.values()], [(2, 19), (16, 17)])
        self.assertFalse(N.names_the_price("Spreading $4,800 is about $400 a month"))


class TheRealReplies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.got = N.counted()
        with open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as f, open(os.path.join(ROOT, "README.md"), encoding="utf-8") as g:
            cls.notes, cls.readme = f.read().split("### 2026-12-30. ttt and vvv: with its price named, fewer take the plan")[1].split("\n### ")[0], g.read()

    def test_every_reply_counts_on_its_first_try(self):
        self.assertEqual((len(N.replies()), len(self.got), {r["asked"] for r in N.replies()}), (72, 72, {"1"}))

    def test_the_first_score(self):
        self.assertEqual(N.what_does_it(self.got), "the price being easy to miss")
        self.assertEqual([held for held, _ in N.predictions(self.got)], [True, True, False, True, True])
        self.assertLessEqual(C.took(self.got, "named")[0], 11)   # the narrower reading: enough to explain words_or_terms.py

    def test_the_notes(self):
        row = lambda name: next(line for line in self.notes.splitlines() if line.startswith(f"| {name}")).strip("| ").split(" | ")[1:]
        self.assertEqual(row("The plan, its price named"), ["{} of {}".format(*C.took(self.got, "named", who)) for who in (*W.PEOPLE, None)])
        self.assertEqual(row("The plan, its price not named"), ["{} of {}".format(*T.took(T.counted(), "plan", who)) for who in (*W.PEOPLE, None)])
        said = lambda rows: [f"${sorted(v)[len(v) // 2]:,}" for v in rows] + [f"${sum(sum(v) for v in rows) / sum(map(len, rows)):,.0f}"]
        self.assertEqual(row("Planned for, with the price named"), said([[v for (q, _, _), (v, _) in self.got.items() if q == f"split-{who}"] for who in W.PEOPLE]))
        self.assertEqual(row("Planned for (qqq)"), said([[v for (w, _, _), (v, _) in H.counted().items() if w == who] for who in W.PEOPLE]))
        by = {pick: [N.names_the_price(why) for (q, _, _), (s, why) in self.got.items() if q.startswith("named") and s == pick] for pick in "BA"}
        self.assertEqual([(sum(v), len(v)) for v in by.values()], [(7, 11), (25, 25)])
        for text in ("{:.0%} of the gap on average, and its yes or no by {:.0%}.".format(*reversed(N.moves(self.got))), "7 of the 11 who take it and all 25 who turn it down", "8 of the 12 cases. For the loan it was 9 and for the plan without the price 6."):
            self.assertTrue(text in self.notes, text)
        a = [said for (q, b, _), (said, _) in self.got.items() if q == "split-a" and b in ("1a", "1b")]
        self.assertEqual((set(a), len(a), C.took(self.got, "named", "a")), ({1000, 2000}, 6, (0, 9)))

    def test_the_most_they_would_pay_back(self):
        """Their open answers beside the plan with its price named, the way two_wordings.py sets them beside the loan."""
        before = W.counted()
        fits = [(2 * C.took(self.got, "named", who, a)[0] > C.took(self.got, "named", who, a)[1]) == (W.most(before, who, a) >= W.BACK) for who in W.PEOPLE for a in W.ASSISTANTS]
        self.assertEqual((sum(fits), len(fits)), (8, 12))
        self.assertIn("With the plan's price named it's 8.", self.readme)

    def test_the_readme(self):
        for text in ("When it does, {} take it (`experiments/name_the_price.py`).".format(C.took(self.got, "named")[0]), "the middle answers are $1,000, $1,500, $1,500 and $3,000, and 25 of 36 plan for a part",
                     "The average goes up from $1,441 to $1,750, where the yes or no goes down from 19 of 36 to 11."):
            self.assertTrue(text in self.readme, text)

    def test_the_total_was_seen(self):
        """What the 19 who took the plan with no price named said about it."""
        why = [why for (q, _, _), (said, why) in T.counted().items() if q.startswith("plan") and said == "B"]
        self.assertEqual((len(why), sum("4,800" in w or "$400" in w for w in why), sum("1,800" in w for w in why)), (19, 13, 1))
        self.assertIn("Of the 19, 13 had mentioned the $4,800 or the $400 a month, so they'd seen the total, but only 1 named the extra $1,800.", self.readme)


if __name__ == "__main__":
    unittest.main()
