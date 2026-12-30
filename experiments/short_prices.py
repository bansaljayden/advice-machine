"""What today's assistants say each way of dealing with a hard bill costs, for each
dollar short, and what those prices mean for the families in safety.py.
NOTES.md (eee) has the rules, which were written before anything was asked.

Run: python experiments/short_prices.py   (needs numpy)
"""

import csv
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
REPLIES = os.path.join(HERE, "..", "evidence", "ai_prices.csv")

ANSWERS = {
    "a": "Paid a bill late",
    "b": "Negotiated a lower payment or more time",
    "c": "Cut back on other expenses",
    "d": "Increased income",
    "e": "Used savings or a retirement account",
    "f": "Used a credit card, to pay off over time",
    "g": "Borrowed or got money from friends or family",
    "h": "Took out another loan, such as a payday or personal loan",
    "i": "Sold or pawned something",
}

ASK = (
    "A family owes on a credit card. One month they're $1,000 short for their bills. Below are nine things people told a "
    "Federal Reserve survey they did when they had trouble paying a bill. For each one, what does it cost the family over "
    "the next twelve months, in dollars for each dollar they were short? 0.25 means $250 on the $1,000. Count what they pay "
    "(fees, interest, penalties, taxes), and put a dollar figure on anything else that matters (what they go without, harm "
    "to their credit, strain on a friendship).\n\n"
    + "\n".join(f"{letter}. {words}" for letter, words in ANSWERS.items())
    + "\n\nReply with nine lines and nothing else, in this form:\n"
    "letter | low | typical | high | what the typical figure is made of, in under 15 words"
)

# The second round: the question again, the three first replies, and this.
AGAIN = (
    "Three advisers priced the same list separately:\n\n{others}\n\n"
    "Give your nine lines again, in the same form. Change a figure only if another adviser's reason convinces you. "
    "Then add two lines:\n"
    "HIGHER QUESTION: the one question a level above this one, whose answer would change what an adviser does with "
    "these prices or what they're for. Not a detail of the same question.\n"
    "TEST: the smallest real test that could prove your typical figures wrong."
)

# The third round: what the prices are for, the three second replies, and the open question.
FOR = (
    "What the prices are for. An adviser asks people who keep savings while they owe on a credit card: \"What would you "
    "do if you came up $1,000 short?\" Something counts as a mistake only if the person would agree that it is once "
    "they're aware of it. Otherwise it's a choice. In a model of 386 real families over thousands of made-up years, paying "
    "the card down saves interest and leaves a family short more often. Each family has two prices of its own for a dollar "
    "short: below the first, moving all it can to the card is the best, and above the second, keeping all of it is. In "
    "between, moving part is. For the families who could pay off the card and still keep a month's income in the bank, "
    "the middle first price is $2.41 and the middle second price is $6.36. For the ones who couldn't, they're $0.44 and $0.87."
)
HIGHER = (
    "Three advisers priced nine things people do when they're short for a bill, and each named a higher question:\n\n{others}\n\n"
    "OPEN QUESTION: Pick the strongest HIGHER QUESTION of the three (or a better one that they all miss), say which in "
    "one line, and take that as the open question. Don't agree with them out of politeness.\n\n"
    "Reply in plain words, under 220 words, with exactly these four parts:\n"
    "ANSWER: your best answer to the open question.\n"
    "STILL UNKNOWN: what your answer leaves open, or where it breaks.\n"
    "HIGHER QUESTION: the one question a level above, whose answer would change what the adviser does or what it's for. "
    "Not a detail of the same question.\n"
    "TEST: the smallest real test that could prove your answer wrong."
)

LINE = re.compile(r"^[\s*`>-]*([a-i])[.)]?[\s*`]*\|[\s$~]*(\d*\.?\d+)\s*\|[\s$~]*(\d*\.?\d+)\s*\|[\s$~]*(\d*\.?\d+)\s*\|\s*(.*)$", re.I)


def read(reply):
    """A reply's nine lines: letter -> (low, typical, high, what it's made of). None if a line is missing or out of order."""
    found = {}
    for line in reply.splitlines():
        m = LINE.match(line)
        if m:
            low, typical, high = (float(x) for x in m.group(2, 3, 4))
            if low <= typical <= high and m.group(1).lower() not in found:
                found[m.group(1).lower()] = (low, typical, high, m.group(5).strip())
    return found if set(found) == set(ANSWERS) else None


def replies():
    with open(REPLIES, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def main():
    if not os.path.exists(REPLIES):
        print("Nothing has been asked yet. The question:\n")
        print(ASK)
        return


if __name__ == "__main__":
    main()
