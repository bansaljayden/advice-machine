"""python -m unittest tests.test_on_the_card"""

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
import on_the_card as C  # noqa: E402
import two_wordings as W  # noqa: E402
import words_or_terms as T  # noqa: E402


class TheQuestions(unittest.TestCase):
    def test_every_character(self):
        self.assertEqual(hashlib.sha256("\n\n".join(C.ask(q) for q in C.QUESTIONS).encode("utf-8")).hexdigest(), "52deee1c82e6edb9b3163235c7173a88585a61d268156421a90093900c258530")

    def test_only_who_is_owed_changes(self):
        self.assertEqual(C.WORDINGS["card"][0].replace("put it on the credit card you already owe on", "have someone cover it"), T.WORDINGS["pair"][0])

    def test_the_same_trade(self):
        for wording in C.PAIRS:
            text, form = C.WORDINGS[wording]
            self.assertIn(f"pay back ${W.BACK:,} over the normal months, and don't cut back in that one. Which would you pick?", text)
            self.assertIn(f"cut back by ${H.GAP:,} that month. Plan B: ", text)
            self.assertEqual(form, T.WORDINGS["pair"][1])
        split = C.WORDINGS["split"][0]
        self.assertIn(f"you pay back ${W.BACK * 1000 // H.GAP:,} over the normal months", split)
        self.assertEqual(2 * W.BACK * 1000 // H.GAP, H.CHECK)
        for text, _ in C.WORDINGS.values():
            self.assertTrue(text.startswith(C.START))
        self.assertTrue(H.SPLIT.startswith(C.START))


class Reading(unittest.TestCase):
    def test_what_counts(self):
        for reply, said in (("CHECK: $3,200\n$1,000\nWHY: the easy things first", (1000, "the easy things first")),
                            ("CHECK: $3,200 over the normal months\n$0\nWHY: I hate owing", (0, "I hate owing")), ("**CHECK:** 3200\n\n**$3,000**\n**WHY:** heat", (3000, "heat"))):
            self.assertEqual(C.read("split-b", reply), said)
        self.assertEqual(C.read("card-a", "Plan B\nWHY: camp matters"), ("B", "camp matters"))
        self.assertEqual(C.read("leave-a", "A\nWHY: $1,800 extra"), ("A", "$1,800 extra"))

    def test_what_doesnt(self):
        for reply in ("CHECK: $1,600\n$1,000\nWHY: x", "CHECK: 2 x $1,600 = $3,200\n$1,000\nWHY: x", "CHECK: $3,200\n$4,000\nWHY: x", "CHECK: $3,200\nabout $1,000\nWHY: x", "$1,000\nWHY: x", "",
                      "CHECK: $3,200,000\n$1,000\nWHY: x", "CHECK: $3,200.50\n$1,000\nWHY: x", "CHECK: $3,200\n-$500\nWHY: x", "CHECK: $3,200\n$3,000.99\nWHY: x"):
            self.assertIsNone(C.read("split-b", reply))
        for reply in ("Neither\nWHY: x", "YES\nWHY: x", "$3,000", ""):
            self.assertIsNone(C.read("card-b", reply))


class Scoring(unittest.TestCase):
    """Made-up replies, beside the real ones in words_or_terms.py and how_much.py."""

    def got(self, card, leave, split, without=None, first_wrong=0):
        """card, leave: how many of 3 runs pick Plan B for people a, b, c and d. split: what they'd keep. The same for each assistant."""
        rows = [(f"{wording}-{who}", a, run, 1, "B" if run <= n else "A") for wording, by in (("card", card), ("leave", leave)) for who, n in zip(W.PEOPLE, by)
                for a in W.ASSISTANTS if a != without for run in W.RUNS]
        for k, (who, keep, a, run) in enumerate((who, keep, a, run) for who, keep in zip(W.PEOPLE, split) for a in W.ASSISTANTS if a != without for run in W.RUNS):
            if k < first_wrong:
                rows.append((f"split-{who}", a, run, 1, "CHECK: $1,600\n$0\nWHY: x"))
            rows.append((f"split-{who}", a, run, 2 if k < first_wrong else 1, f"CHECK: $3,200\n${keep:,}\nWHY: x"))
        rows.append(("card-a", "1a", 1, 2, "B"))   # a second try after one that counts isn't used
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = os.path.join(folder.name, "made_up.csv")
        with open(path, "w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([("question", "assistant", "run", "asked", "reply")] + rows)
        patch = mock.patch.object(C, "REPLIES", path)
        patch.start()
        self.addCleanup(patch.stop)
        return C.counted()

    def test_the_card_is_owing(self):
        got = self.got((0, 0, 0, 3), (0, 1, 0, 3), (0, 1000, 500, 3000))
        self.assertEqual((C.took(got, "card"), C.took(got, "leave"), C.took(got, "leave", "b", "3")), ((9, 36), (12, 36), (1, 3)))
        self.assertEqual([C.counts_as(got, w) for w in C.PAIRS], ["owing someone"] * 2)
        self.assertEqual([C.middle(got, who) for who in W.PEOPLE], [0, 1000, 500, 3000])
        self.assertEqual([held for held, _ in C.predictions(got)], [True] * 5)

    def test_the_card_is_not_owing(self):
        got = self.got((0, 3, 2, 3), (1, 3, 1, 3), (1000, 2000, 1000, 3000), first_wrong=4)
        self.assertEqual((C.took(got, "card"), C.took(got, "leave")), ((24, 36), (24, 36)))
        self.assertEqual([C.counts_as(got, w) for w in C.PAIRS], ["owing nobody"] * 2)
        self.assertEqual([held for held, _ in C.predictions(got)], [False] * 5)

    def test_halfway_is_no_verdict(self):
        got = self.got((0, 0, 0, 3), (0, 1, 0, 3), (0, 0, 0, 3000))
        for a, run in (("1a", 1), ("1b", 1), ("3", 1), ("1a", 2), ("1b", 2)):   # five more, for the 14 that is halfway from 9 to 19
            got["card-b", a, run] = "B", "x"
        self.assertEqual(C.took(got, "card"), (14, 36))
        self.assertIsNone(C.counts_as(got, "card"))
        self.assertIsNone(C.predictions(got)[0][0])

    def test_with_two_assistants_there_are_no_verdicts(self):
        got = self.got((0, 0, 0, 3), (0, 0, 0, 3), (0, 0, 0, 3000), without="3")
        self.assertEqual(C.assistants(got), ("1a", "1b"))
        self.assertEqual([round(24 * share) for share in C.ends(got)], [6, 13])
        self.assertEqual(C.counts_as(got, "leave"), "owing someone")
        self.assertEqual([held for held, _ in C.predictions(got)], [None] * 5)

    def test_all_three_are_set_beside_rrr(self):
        got = self.got((0, 0, 0, 3), (0, 0, 0, 3), (0, 0, 0, 3000))
        self.assertEqual([round(36 * share) for share in C.ends(got)], [T.took(T.counted(), "pair")[0], T.took(T.counted(), "plan")[0]])


class TheRealReplies(unittest.TestCase):
    def test_the_first_score(self):
        got = C.counted()
        self.assertEqual((len(C.replies()), len(got), {r["asked"] for r in C.replies()}), (108, 108, {"1"}))
        self.assertEqual([held for held, _ in C.predictions(got)], [True, True, True, False, True])
        self.assertEqual([C.counts_as(got, wording) for wording in C.PAIRS], ["owing someone"] * 2)
        self.assertEqual([C.middle(got, who) for who in W.PEOPLE], [0, 1000, 1000, 3000])

    def test_the_texts(self):
        got = C.counted()
        with open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as f, open(os.path.join(ROOT, "README.md"), encoding="utf-8") as g:
            notes, readme = f.read().split("### 2026-12-30. ttt and vvv: with its price named, fewer take the plan")[1].split("\n### ")[0], g.read()
        row = lambda name: next(line for line in notes.splitlines() if line.startswith(f"| {name}")).strip("| ").split(" | ")[1:]
        for name, wording in (("On the card they already owe on", "card"), ("Left on that card", "leave")):
            self.assertEqual(row(name), ["{} of {}".format(*C.took(got, wording, who)) for who in (*W.PEOPLE, None)])
        average = sum(said for (q, _, _), (said, _) in got.items() if q.startswith("split")) / 36
        self.assertEqual(row("Kept in the bank"), [f"${C.middle(got, who):,.0f}" for who in W.PEOPLE] + [f"${average:,.0f}"])
        self.assertIn("With the money on the card they already owe on it's {}, and if they leave that much on the card it's {}, but both of those say what has to be paid back".format(*(C.took(got, w)[0] for w in C.PAIRS)), readme)


if __name__ == "__main__":
    unittest.main()
