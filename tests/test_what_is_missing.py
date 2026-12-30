import hashlib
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
        """Either sorting is enough, a reply counts once, and the first question goes by the first sorting."""
        row = lambda who, run, place, form, again, about="other", about_again="other": {"assistant": who, "run": run, "place": place, "form": form, "form_again": again, "about": about, "about_again": about_again}
        rows = [row("1a", "1", "1", "why", "change", "back"), row("1a", "1", "2", "change", "change"), row("3", "2", "1", "fact", "why", "number", "back")]
        self.assertEqual((W.having(rows, "form", "change"), W.having(rows, "form", "why"), W.having(rows, "about", "back"), W.having(rows, "about", "credit")), (1, 2, 2, 0))
        self.assertEqual((W.first(rows, "why"), W.first(rows, "fact"), W.first(rows, "change")), (1, 1, 0))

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
        self.assertIn(f"about ${2000 * .22:.0f} a year", W.QUESTION)


if __name__ == "__main__":
    unittest.main()
