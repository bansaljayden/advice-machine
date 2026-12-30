import contextlib
import hashlib
import io
import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "experiments"))
import what_is_missing as W  # noqa: E402

REPLY = """1. What worries you about paying it? | A fear, or nothing
2. **If the card were closed, would you pay?** | Yes means they fear using it again
3) How much would you pay today? | Whether it's all or nothing
miss: Someone else's money"""


class WhatIsMissing(unittest.TestCase):
    def test_the_question_is_the_one_in_the_rules(self):
        self.assertEqual(hashlib.sha256(W.QUESTION.encode()).hexdigest(), "c5968f4e9f33716d5d0979383063f468fbad355fc65897c65bde9b24258e80c3")

    def test_reading_a_reply(self):
        questions, miss = W.read(REPLY)
        self.assertEqual([q for q, _ in questions], ["What worries you about paying it?", "If the card were closed, would you pay?", "How much would you pay today?"])
        self.assertEqual((questions[1][1], miss), ("Yes means they fear using it again", "Someone else's money"))
        for bad in (REPLY.replace("miss:", "left:"), REPLY.replace(" | A fear, or nothing", ""), REPLY + "\n4. More? | More"):
            self.assertIsNone(W.read(bad))

    def test_counting(self):
        """Either sorting is enough, for the first question too, and a reply counts once."""
        row = lambda who, run, place, form, again, about="other", about_again="other": {"assistant": who, "run": run, "place": place, "form": form, "form_again": again, "about": about, "about_again": about_again}
        rows = [row("1a", "1", "1", "why", "change", "back"), row("1a", "1", "2", "change", "change"), row("3", "2", "1", "fact", "why", "number", "back")]
        self.assertEqual((W.having(rows, "form", "change"), W.having(rows, "form", "why"), W.having(rows, "about", "back"), W.having(rows, "about", "credit")), (1, 2, 2, 0))
        self.assertEqual((W.first(rows, "why"), W.first(rows, "fact"), W.first(rows, "change"), W.first(rows, "amount")), (2, 1, 1, 0))

    def test_the_predictions_can_fail(self):
        rows = [{"assistant": who, "run": run, "place": place, "form": form, "form_again": form, "about": about, "about_again": about}
                for who in W.ASSISTANTS for run in "123" for place, form, about in (("1", "why", "other"), ("2", "change", "back"), ("3", "fact", "again"))]
        self.assertEqual([held for held, _ in W.predictions(rows)], [True] * 6)
        for r in rows:
            r.update(form="amount", form_again="amount", about="credit", about_again="credit")
        self.assertEqual([held for held, _ in W.predictions(rows)], [False] * 6)

    def test_our_list(self):
        """Each question changes one thing and ends by asking if they'd pay. The interest is a month of 22% on $2,000."""
        for _, asks in W.CHANGES.values():
            self.assertTrue(asks.startswith("Say ") and asks.count("Would you pay") == 1 and asks.endswith("?"), asks)
        self.assertIn(f"${2000 * .22 / 12:.0f} a month", W.CHANGES["cost"][1])
        self.assertTrue(list(W.CHANGES) == list(W.WORRIES) == list(W.AFTER_A_YES))
        self.assertIn(f"about ${2000 * .22:.0f} a year", W.QUESTION)


class TheRealReplies(unittest.TestCase):
    def test_what_came_out(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            W.main()
        text, rows = out.getvalue(), W.replies()
        self.assertEqual([(held, int(saw.split()[0])) for held, saw in W.predictions(rows)], [(True, 6), (True, 8), (False, 5), (False, 2), (True, 0), (True, 9)])
        self.assertIn("agree on the form of 18 and on what 11 are about", text)
        with open(os.path.join(ROOT, "NOTES.md"), encoding="utf-8") as f:
            notes = f.read()
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        many = {kind: len({(r["assistant"], r["run"]) for r in rows if r["asks"] == kind}) for kind in W.ASKS}
        self.assertEqual(many, {"picture": 9, "meant_for": 6, "how_much": 5, "last_time": 3, "what_would_change": 2, "if_different": 1})
        self.assertTrue(all((r["asks"] == "picture") == (r["place"] == "1") for r in rows))
        self.assertEqual(len({(r["assistant"], r["run"]) for r in rows if r["miss_kind"] == "wont_say"}), 5)
        for start, n in (("| Picture that it's paid", "9, always first"), ("| Is any of the money already meant for something, or for someone else?", "6"), ("| How much would you pay today, or want to keep, and why not more?", "5"),
                         ("| What happened last time?", "3"), ("| What would have to change for you to pay?", "2"), ("| Would you pay if this one thing were different?", "1")):
            line = next(x for x in notes.splitlines() if x.startswith(start))
            self.assertTrue(line.endswith(f"| {n} |"), line)
        for asks in (W.PICTURE, *W.THEN, W.LAST):
            self.assertTrue(f'"{asks}"' in notes, asks)
        capital = lambda x: x[0].upper() + x[1:]
        for worry, (_, asks) in W.CHANGES.items():
            self.assertTrue(f'| {capital(W.WORRIES[worry])} | "{asks}" | {capital(W.AFTER_A_YES[worry])}. |' in notes, worry)
        for asks in (W.PICTURE, W.CHANGES["back"][1], W.CHANGES["again"][1]):
            self.assertTrue(f'"{asks}"' in readme, asks)
        for t in ("Six ask if the money is already meant for something or someone else. Five ask how much they'd pay today or want to keep, and why not more. Three ask what happened last time.", "only one of the 27 questions does that", "Five of the nine say that all this would still miss",
                  "four of six held, one of them only by a loose way of sorting", "ask about getting the money back (5), and at least 5 about running the card up again (2)"):
            self.assertTrue(t in readme, t)

    def test_the_loose_ones(self):
        """Prediction 1 holds with 6 of 9, and three of the six have no question that changes anything."""
        rows = W.replies()
        only = {(r["assistant"], r["run"]) for r in rows if "change" in (r["form"], r["form_again"])}
        real = {(r["assistant"], r["run"]) for r in rows if r["asks"] in ("what_would_change", "if_different")}
        self.assertEqual((len(only), len(only & real), len(only - real)), (6, 3, 3))


if __name__ == "__main__":
    unittest.main()
