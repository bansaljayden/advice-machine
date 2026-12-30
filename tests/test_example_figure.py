import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "experiments"))

import example_figure as E
import short_prices as P


class TheQuestion(unittest.TestCase):
    def test_only_the_example_sentence_changes(self):
        self.assertEqual(P.ASK.count(E.WAS), 1)
        for short in E.SIZES:
            before, after = P.ask(short).split(f"0.25 means ${short // 4:,} on the ${short:,}.")
            self.assertEqual(E.ask(short, "none"), before + E.NO_EXAMPLE + after)
            self.assertEqual(E.ask(short, "0.60"), before + f"0.60 means ${short * 6 // 10:,} on the ${short:,}." + after)
            self.assertNotIn("0.25", E.ask(short, "none") + E.ask(short, "0.60"))

    def test_the_words(self):
        self.assertIn("0.60 means $600 on the $1,000.", E.ask(1000, "0.60"))
        self.assertIn("0.60 means $8,400 on the $14,000.", E.ask(14000, "0.60"))
        self.assertIn("One month they're $14,000 short for their bills.", E.ask(14000, "none"))


if __name__ == "__main__":
    unittest.main()
