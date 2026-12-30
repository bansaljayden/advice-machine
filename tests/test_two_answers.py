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
                             (readme, ("34 said that they keep it for emergencies, a shaky income or things a card can't pay for", "28 of the 34 would still have what they like to have", "26 of them already knew that it costs them",
                                       "only 17 of the 34 could save $50", "For two answers side by side all five held.", said))):
            for t in texts:
                self.assertTrue(t in where, t)
        self.assertEqual(sum(r["reason"] == "credit" for r in W.spare_people(K.PEOPLE)), 6)


if __name__ == "__main__":
    unittest.main()
