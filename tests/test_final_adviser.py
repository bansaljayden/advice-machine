import os
import sys
import unittest

import numpy as np

sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "experiments")]
import final_adviser as A
import what_it_catches as W
import who_looks as L


def talk(family, version, a, b):
    """One read talk. a and b are (reader 1a, reader 1b, amount) for each thing."""
    r = {"family": str(family), "version": version}
    for f, v in (("A", a), ("B", b)):
        r |= {f"{f}_{what}_{x}": "yes" if y else "no" for what in ("said", "used") for x, y in zip(L.READERS, v)}
        r[f"{f}_amount"] = "yes" if v[2] else "no"
    return r


class FinalAdviser(unittest.TestCase):
    def test_two_of_three_say_it_and_both_readers_for_used(self):
        r = talk(1, "plain", (1, 0, 1), (1, 0, 0))
        self.assertTrue(A.said(r, "A"))
        self.assertFalse(A.said(r, "B"))
        self.assertFalse(A.said(r, "A", "used"))
        self.assertTrue(A.said(talk(1, "plain", (1, 1, 0), (0, 0, 0)), "A", "used"))

    def test_a_person_counts_once_and_the_gap_is_between_the_same_people(self):
        yes, no = (1, 1, 1), (0, 0, 0)
        t = [talk(1, "adviser", yes, yes), talk(1, "adviser", yes, no), talk(2, "adviser", yes, no), talk(1, "plain", no, no), talk(2, "plain", yes, no)]
        self.assertEqual(A.shares(t, "adviser"), {1: 75, 2: 50})
        self.assertEqual(A.gap(t, "adviser", "plain")[0], 37.5)
        self.assertEqual(A.gap(t, "adviser", "plain", people=1)[0], 75)

    def test_the_adviser_asks_the_broad_question_once_and_keeps_the_rest(self):
        self.assertEqual(A.ADVISER.count(A.BROAD), 1)
        self.assertNotIn("4. Now look for", A.ADVISER)
        for step in "123456":
            self.assertEqual(A.ADVISER.count(f"\n{step}. "), 1)

    def test_nobody_was_in_an_earlier_talk(self):
        who = lambda f: {(r["checking"], r["savings"], r["owed"], r["income"]) for r in W.read(f)}
        new = who(A.FAMILIES)
        self.assertEqual(len(new), 24)
        self.assertFalse(new & (who(L.FAMILIES) | who(W.FAMILIES)))

    def test_the_numbers_in_the_notes(self):
        t = L.rows("last_read")
        self.assertEqual(len(t), 21 * 6 + 8)
        share = lambda v, f="AB", what="said", people=None: round(np.mean(list(A.shares(t, v, f, what, people).values())))
        self.assertEqual([share(v) for v in A.VERSIONS], [32, 57, 74])
        self.assertEqual([share("adviser", f) for f in "AB"], [100, 48])
        self.assertEqual([share(v, people=8) for v in (*A.VERSIONS, "5")], [34, 62, 75, 31])
        self.assertEqual([share(v, "B", people=8) for v in ("line", "adviser", "5")], [50, 50, 12])
        self.assertEqual([round(x) for x in A.gap(t, "adviser", "plain")], [42, 25, 57])
        self.assertEqual([round(x) for x in A.gap(t, "adviser", "5", people=8)], [44, 25, 62])


if __name__ == "__main__":
    unittest.main()
