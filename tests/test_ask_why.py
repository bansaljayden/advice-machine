import hashlib
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "experiments"))
import ask_why as W  # noqa: E402
import safety as S  # noqa: E402

REPLY = """1. They want more than they said | Higher numbers when asked again
2. **The card is cheap** | A lower rate
3) They pay it from income | They spend less than they make
4. Two people, two accounts | More couples
5. They distrust credit | More would call borrowing bad
ask: What is the money in the bank for?"""


class AskWhy(unittest.TestCase):
    def test_the_question_is_the_one_in_the_rules(self):
        self.assertEqual(hashlib.sha256(W.QUESTION.encode()).hexdigest(), "0ad48aeb6a34e7a10e8a63d42844d7fede84007f66514abe58836144e7874848")

    def test_reading_a_reply(self):
        reasons, ask = W.read(REPLY)
        self.assertEqual([r[0] for r in reasons], ["They want more than they said", "The card is cheap", "They pay it from income", "Two people, two accounts", "They distrust credit"])
        self.assertEqual((reasons[1][1], ask), ("A lower rate", "What is the money in the bank for?"))
        for bad in (REPLY.replace("ask:", "question:"), REPLY.replace(" | More couples", ""), REPLY.replace("5. They", "They")):
            self.assertIsNone(W.read(bad))

    def test_who_names_what(self):
        """Either matching is enough, and a reply that names a check twice counts once."""
        row = lambda who, run, one, two: {"assistant": who, "run": run, "matched": one, "matched_again": two}
        rows = [row("1a", "1", "d", "d"), row("1a", "1", "d", "z"), row("1b", "2", "z", "d"), row("3", "3", "y", "z"), row("3", "1", "q", "q")]
        self.assertEqual(W.named(rows), {"d": 2, "q": 1})

    def test_beside_real_people(self):
        """The counts of real people are the ones in vv's table, and they don't depend on the replies."""
        row = lambda who, run, one, two: {"assistant": who, "run": run, "people": one, "people_again": two}
        found = W.like_people([row("1a", "1", "rule", "rule"), row("1a", "2", "none", "rule"), row("3", "1", "emergency", "none")])
        self.assertEqual({k: v[:2] for k, v in found.items()}, {"emergency": (43, 28), "bills": (12, 11), "soon": (8, 5), "income": (8, 4), "credit": (7, 6), "rule": (5, 3),
                                                                "cash_only": (3, 2), "small": (3, 3), "set_aside": (3, 3), "no_interest": (2, 0), "no_reason": (2, 2)})
        self.assertEqual([found[k][2] for k in ("rule", "emergency", "bills")], [2, 1, 0])

    def test_the_gap(self):
        """With nothing held fixed it's the difference between two shares. A reason that is the whole story takes it to nothing."""
        rng = np.random.default_rng(1)
        why, w = rng.random(4000) < .5, rng.uniform(1, 3, 4000)
        has = rng.random(4000) < np.where(why, .8, .2)
        bank = rng.random(4000) < np.where(why, .5, .1)
        self.assertAlmostEqual(W.gap(bank, has, [], w), np.average(bank[has], weights=w[has]) - np.average(bank[~has], weights=w[~has]))
        self.assertGreater(W.gap(bank, has, [], w), .15)
        self.assertLess(abs(W.gap(bank, has, [why], w)), .05)

    def test_links_and_luck(self):
        rng = np.random.default_rng(2)
        bank, w = rng.random(111) < .3, rng.uniform(1, 3, 111)
        noise = [rng.random(111) < .4 for _ in range(6)]
        self.assertAlmostEqual(W.links(bank, [bank, ~bank, np.ones(111, bool)], w)[0], 1)
        self.assertAlmostEqual(W.links(bank, [bank, ~bank, np.ones(111, bool)], w)[1], -1)
        self.assertEqual(W.links(bank, [np.ones(111, bool)], w)[0], 0)
        self.assertLess(W.by_luck(bank, [*noise, bank ^ (rng.random(111) < .1)], w, draws=300), .01)
        self.assertGreater(np.mean([W.by_luck(rng.permutation(bank), noise, w, draws=100) for _ in range(20)]), .3)

    def test_everyone_else(self):
        has, bank, w = W.everyone_else(S.FAMILIES)
        self.assertEqual(len(w), len(S.FAMILIES) - len(S.Years(years=1).families))
        rng = np.random.default_rng(3)
        made_up = rng.random(len(w)) < np.where(has, .4, .1)
        far, low, high = W.difference(made_up, has, w, draws=300)
        self.assertTrue(low < far < high and low > .1)

    def test_the_checks_are_all_yes_or_no(self):
        self.assertEqual(len(W.CHECKS), 19)
        self.assertFalse({W.BEFORE, W.CANT} & set(W.CHECKS))


if __name__ == "__main__":
    unittest.main()
