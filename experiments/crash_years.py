"""Are the cash model's made-up years too mild? This asks them what the crash of 2008 answers for real families.

evidence/asked_twice.csv counts what happened between 2007 and 2009 to families who kept their savings next to
card debt. Here the families of 2025 get two made-up years in a row, with nothing saved in between, and the same
questions. The real count also has two years of pay, saving and spending in it, so the two can only be roughly alike.

This was thought of after the crash was counted (NOTES.md, tttt).

Run: python experiments/crash_years.py   (a few seconds, needs numpy)
"""

import csv
import os

import numpy as np

import safety as S

REAL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "evidence", "asked_twice.csv")
ASKED = ("has to borrow some back", "below a month, as it went", "below a month, if they'd paid")


def real():
    with open(REAL, encoding="utf-8", newline="") as f:
        return {(r["what"], r["who"]): float(r["figure"]) for r in csv.DictReader(f)}


def made_up(y, in_a_row=2):
    """The same three shares from the made-up years. A family is below a month once its costs are more than its extra cash."""
    costs, n = y.cash_costs + y.card_costs, y.years // in_a_row
    costs = sum(costs[:, k * n:(k + 1) * n] for k in range(in_a_row))
    paid, first = y.most(), y.extra >= y.owed
    has = {ASKED[0]: y.cash - paid, ASKED[1]: y.extra, ASKED[2]: y.extra - paid}
    return {(what, who): y.share((costs > left[:, None]).mean(1), kind) for what, left in has.items() for who, kind in (("first kind", first), ("second kind", ~first))}


def main():
    crash, one, two = real(), made_up(S.Years(), 1), made_up(S.Years())
    for who in ("first kind", "second kind"):
        print(f"\n{who}: the crash | one made-up year | two in a row")
        for what in ASKED:
            print(f"  {what}: {crash[what, who]:.0%} | {one[what, who]:.0%} | {two[what, who]:.0%}")


if __name__ == "__main__":
    main()
