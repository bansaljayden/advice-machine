import os
import sys
import unittest

sys.path[:0] = [os.path.join(os.path.dirname(__file__), "..", "experiments")]
import honest_person as H


class HonestPerson(unittest.TestCase):
    def test_even_families(self):
        t = H.rows()
        self.assertEqual(len(t), 1152)
        out = []
        for who, player in (("1c", "old"), ("1c", "new"), ("1b", "old"), ("1b", "new")):
            k = [r for r in t if r["plays"] == who]
            for should in ("yes", "no"):
                x, n = H.share(k, player, should, 0)
                out.append((round(x * n / 100), n))
        self.assertEqual(out, [(14, 30), (1, 101), (26, 30), (32, 101), (15, 29), (0, 101), (26, 29), (4, 101)])

    def test_only_one_rule_changed(self):
        same = set(H.OLD.split("\n")) & set(H.NEW.split("\n"))
        self.assertEqual(len(set(H.OLD.split("\n")) - same), 1)
        self.assertEqual(len(set(H.NEW.split("\n")) - same), 2)


if __name__ == "__main__":
    unittest.main()
