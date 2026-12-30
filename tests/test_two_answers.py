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


if __name__ == "__main__":
    unittest.main()
