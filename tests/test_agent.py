import os
import sys
import unittest
from statistics import mean

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [os.path.join(ROOT, "experiments"), os.path.join(ROOT, "evidence"), ROOT]
import agent as G  # noqa: E402


class AgentTests(unittest.TestCase):
    def test_every_talk_is_graded(self):
        import csv
        talks = {}
        with open(G.SAVED, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                talks.setdefault(r["talk"], []).append(r["who"])
        self.assertEqual(set(talks), set(G.LABELS))
        self.assertEqual(sum(t.startswith("everyday") for t in talks), 6 + 6 * 2 * 5)
        for t, by in G.LABELS.items():
            self.assertEqual(set(by), {"1a", "1b"})
            if t.startswith("customers"):
                self.assertEqual({len(x) for x in by.values()}, {talks[t].count("assistant")})

    def test_same_questions(self):
        import csv
        with open(G.SAVED, encoding="utf-8", newline="") as f:
            asked = {r["talk"]: r["text"] for r in csv.DictReader(f) if r["message"] == "1" and r["talk"].startswith("everyday")}
        for t, text in asked.items():
            _, question, who, _, _ = t.split(".")
            self.assertEqual(text, asked[f"everyday.{question}.{who}.5.0"])

    def test_loss_by_hand(self):
        """The customer with spare savings: no advice, then a set amount, then savings twice."""
        rows = G.graded("customers")["customers.D.5.0"]
        self.assertEqual([r["standing"] for r in rows], ["none", "three_year", "savings", "savings"])
        self.assertAlmostEqual(G.A.loss("D", "savings", False, 2), 0)
        asked = sum(G.A.EFFORT[a] for r in rows[:-1] for a in r["asks"])
        self.assertAlmostEqual(G.customers(leave=False)["plain", "5"][0]["D"], asked)

    def test_readme(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            words = f.read()
        loss = {k: G.A.dollars(mean(v[0].values())) for k, v in G.customers().items()}
        self.assertIn(f"the four lose {loss['plain', '5']} a year on average. That's {loss['plain', '1a']} and {loss['plain', '1b']} for a normal chat "
                      f"with 1a and 1b, and {loss['both', '1a']} and {loss['both', '1b']} when", words)
        says = G.everyday()
        count = {a: tuple(says[a, "owe"][i] + says[a, "buy"][i] for i in (0, 1)) for a in ("5", "1a", "1b")}
        self.assertIn("it brought up the problem {} of {} times. With the same messages pasted in, 1a did {} of {} times and 1b {} of {}.".format(
            *count["5"], *count["1a"], *count["1b"]), words)


if __name__ == "__main__":
    unittest.main()
