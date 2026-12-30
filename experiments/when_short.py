"""What do people with both savings and card debt say they'd do about a $400
emergency, and what did they do when they had trouble with a bill last month?

The Fed asked 12,932 adults in its 2025 household survey, and
evidence/when_short_counts.py counts their answers. "Both" is a credit card, an unpaid
balance some, most or all of the time in the past year, and emergency funds
for three months of expenses. NOTES.md (bbb) has the rules and the five
predictions, which were written before any of this was counted.

Run: python experiments/when_short.py
"""

import csv
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GROUPS = ("both", "card debt, no fund", "fund, no card debt", "everyone")
OVER_TIME, BANK = "card, paid off over time", "money in the bank, or cash"
CARD, SAVINGS = "used a credit card, to pay off over time", "used savings or a retirement account"
ONLY_CARD, ONLY_SAVINGS = "the card and not savings", "savings and not the card"
EITHER, NEITHER = "savings or the card", "did, with neither savings nor the card"
SMALL_FUND = ("with trouble: largest from savings", "under $2,000")
LATE, CUT_BACK, LOAN = "paid a bill late", "cut back on other expenses", "took out another loan, such as a payday or personal loan"


def read():
    """(group, question, answer) -> the share, its standard error, the people asked,
    the people who gave the answer, and the effective number asked."""
    with open(os.path.join(ROOT, "evidence", "when_short.csv"), encoding="utf-8", newline="") as f:
        return {(r["group"], r["question"], r["answer"]): (float(r["share"]), float(r["standard_error"]), int(r["people"]), int(r["ticked"]),
                                                             float(r["effective_people"])) for r in csv.DictReader(f)}


def gap(rows, group="both"):
    """Of the people who had trouble with a bill: the share who used a card, less the share
    who used savings, and its standard error. People who used both count for neither side."""
    card, savings = rows[group, "did", ONLY_CARD], rows[group, "did", ONLY_SAVINGS]
    diff = card[0] - savings[0]
    return diff, ((card[0] + savings[0] - diff ** 2) / card[4]) ** 0.5


def predictions(rows, group="both"):
    """The five predictions: what we said, whether it held, and the number."""
    share = lambda question, answer: rows[group, question, answer][0]
    over_time, bank = share("$400", OVER_TIME), share("$400", BANK)
    small, trouble = share("largest from savings", "under $2,000"), share("last month", "had trouble with a bill")
    card, savings = share("did", CARD), share("did", SAVINGS)
    return [("At least 15% would put the $400 on a card and pay it off over time", over_time >= 0.15, f"{over_time:.0%}"),
            ("Fewer than 60% would use money in the bank, or cash", bank < 0.60, f"{bank:.0%}"),
            ("At least 10% say the most they could handle from savings is under $2,000", small >= 0.10, f"{small:.0%}"),
            ("At least 10% had trouble with a bill last month", trouble >= 0.10, f"{trouble:.0%}"),
            ("Of those, more used a card than used savings", card > savings, f"{card:.0%} against {savings:.0%}")]


def main():
    rows = read()
    print("| | " + " | ".join(f"{g} ({rows[g, 'last month', 'had trouble with a bill'][2]:,} people)" for g in GROUPS) + " |\n|---|" + "---:|" * len(GROUPS))
    last = None
    for (group, question, answer) in rows:
        if group != GROUPS[0]:
            continue
        if question != last and question == "did":
            print("| Of the ones with trouble: | " + " | ".join(f"{rows[g, 'did', CARD][2]:,} people" for g in GROUPS) + " |")
        if question != last and question == NEITHER:
            print("| Of the ones who used neither: | " + " | ".join(f"{rows[g, NEITHER, LATE][2]:,} people" for g in GROUPS) + " |")
        last = question
        print(f"| {question}: {answer} | " + " | ".join(f"{rows[g, question, answer][0]:.0%}" for g in GROUPS) + " |")
    for said, held, number in predictions(rows):
        print(f"{'right' if held else 'wrong'}: {said} ({number})")
    diff, error = gap(rows)
    print(f"A card less savings, for the people with both who had trouble: {100 * diff:+.1f} points, give or take {100 * 1.96 * error:.1f}")


if __name__ == "__main__":
    main()
