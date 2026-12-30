"""What today's assistants say each way of dealing with a hard bill costs, for each
dollar short, and what those prices mean for the families in safety.py.

The Fed asked people what they did when they had trouble paying a bill. Three
assistants put a price on each of its nine answers, three times each. Then each read
the others' prices and gave its own again, and then picked a question above this one.
Each family in safety.py has two prices of its own for a dollar short: below the first,
moving all that can go on the card is the best, and above the second, keeping it all
is. So an answer's price says which of those a family is.

evidence/ai_prices.csv has every reply. NOTES.md (eee) has the rules, which were
written before anything was asked.

Run: python experiments/short_prices.py   (three or four minutes, needs numpy)
"""

import csv
import os
import re
import statistics

import numpy as np

import safety as S
import when_short as W

HERE = os.path.dirname(os.path.abspath(__file__))
REPLIES = os.path.join(HERE, "..", "evidence", "ai_prices.csv")
ASSISTANTS = ("1a", "1b", "3")
KINDS = ("could clear the card", "would use all of their extra cash")
BEST = ("move all that can go", "move part", "keep it all")
MAIN = "The main version"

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

SIZES = (1000, 3000, 7500, 14000)   # how short the family is: eee's, then the gap in the model's middle short year, and behind its middle and upper-quartile dollar short


def ask(short=1000):
    """The question for a family that's this many dollars short."""
    return ASK.replace("$1,000", f"${short:,}").replace("$250", f"${short // 4:,}")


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
        return sorted(csv.DictReader(f), key=lambda r: (int(r["round"]), r["assistant"], int(r["run"]), int(r["asked"])))


def counted(n=1):
    """(assistant, run) -> the nine lines of its reply in round n: the first one asked for that reads."""
    out = {}
    for r in replies():
        key = r["assistant"], int(r["run"])
        if int(r["round"]) == n and key not in out and read(r["reply"]):
            out[key] = read(r["reply"])
    return out


def left_out(n=1):
    """The replies in round n that didn't read: (assistant, run, which time it was asked)."""
    return [(r["assistant"], int(r["run"]), int(r["asked"])) for r in replies() if int(r["round"]) == n and not read(r["reply"])]


def figures(n=1, which=1, run=None):
    """letter -> each assistant's figures in round n, in the order of ASSISTANTS. which: 0 low, 1 typical, 2 high."""
    got = sorted(counted(n).items())
    return {k: [[lines[k][which] for (a, r), lines in got if a == name and run in (None, r)] for name in ASSISTANTS] for k in ANSWERS}


def prices():
    """letter -> each assistant's price (the middle one of its three typical figures), the assistants' price
    (the middle one of those), and the lowest and the highest of the nine typical figures."""
    out = {}
    for k, by in figures().items():
        each, nine = [statistics.median(x) for x in by], [x for three in by for x in three]
        out[k] = each, statistics.median(each), min(nine), max(nine)
    return out


def apart(n):
    """letter -> the highest less the lowest of the three assistants' typical figures in round n, in the first reply of each."""
    return {k: max(x[0] for x in by) - min(x[0] for x in by) for k, by in figures(n, run=1).items()}


def best_for(y, two, price):
    """For each kind of family, the shares for whom the best of the amounts is to move all that can go, to move part, and to keep it all."""
    below, above = two
    clears, has, out = y.owed < y.extra, y.most() > 0, []
    for kind in (clears, ~clears):
        everything, nothing = y.share(price < below, kind & has), y.share((price >= below) & (price > above), kind & has)
        out.append((everything, 1 - everything - nothing, nothing))
    return out


def versions():
    """(setting, way a working card lends cash) -> the model and each family's two prices. 45 in all."""
    ys = {MAIN: S.Years(), **S.other_settings()}
    return {(name, lends): (y, S.part_or_all(y, advance)) for name, y in ys.items() for lends, advance in S.LENDS.items()}


def most_get(y, two, price):
    return [int(np.argmax(shares)) for shares in best_for(y, two, price)]


def the_same_in(vs, price):
    """For each kind of family: what most get at this price in the main version, and in how many of the versions most get the same."""
    main = most_get(*vs[MAIN, "none"], price)
    return main, [sum(most_get(y, two, price)[i] == main[i] for y, two in vs.values()) for i in (0, 1)]


def predictions(y, two):
    """The six predictions in the rules: did each hold, and what it turned on."""
    p, typical = prices(), figures()
    cut, card = sorted(x for three in typical["c"] for x in three), [x for three in typical["f"] for x in three]
    everything = {k: [shares[0] for shares in best_for(y, two, p[k][1])] for k in ANSWERS}
    more, closer = [sum(everything[k][i] > 0.5 for k in ANSWERS) for i in (0, 1)], sum(apart(2)[k] < apart(1)[k] - 1e-9 for k in ANSWERS)
    return [(all(p[k][1] < S.PAYDAY for k in ANSWERS), f"the highest of the nine prices is ${max(p[k][1] for k in ANSWERS):.2f}"),
            (cut[0] == 0 or cut[-1] > 3 * cut[0], f"the nine figures run from ${cut[0]:.2f} to ${cut[-1]:.2f}"),
            (all(0.15 <= x <= 0.35 for x in card), f"they run from ${min(card):.2f} to ${max(card):.2f}, and {sum(x < 0.15 for x in card)} of the nine are below $0.15"),
            (more[0] == len(ANSWERS), f"more than half for {more[0]} of the nine answers"),
            (more[1] >= 5 and more[1] < len(ANSWERS), f"more than half for {more[1]} of the nine answers"),
            (closer >= 6, f"closer together for {closer} of the nine answers")]


def main():
    if not os.path.exists(REPLIES):
        print("Nothing has been asked yet. The question:\n")
        print(ASK)
        return
    p, did = prices(), W.read()
    print(f"First round: {len(counted())} replies read, and {len(left_out())} didn't: {left_out()}")
    print("\n| What they did | Of the 329 with trouble paying a bill | 1a | 1b | 3 | The assistants' price | Lowest and highest of the nine | Highest high figure |\n|---|---:|---:|---:|---:|---:|---:|---:|")
    highs = {k: max(x for three in by for x in three) for k, by in figures(which=2).items()}
    for k, words in ANSWERS.items():
        each, price, low, high = p[k]
        print(f"| {words} | {did['both', 'did', words.lower()][0]:.0%} | " + " | ".join(f"${x:.2f}" for x in each) + f" | ${price:.2f} | ${low:.2f} to ${high:.2f} | ${highs[k]:.2f} |")
    vs = versions()
    y, two = vs[MAIN, "none"]
    print(f"\nThe families' own card rates: {S.middle(y.rate, y.weight, 0.25):.0%}, {S.middle(y.rate, y.weight):.0%} and {S.middle(y.rate, y.weight, 0.75):.0%} "
          f"a quarter, half and three quarters of the way up. A cash advance: ${S.ADVANCE:.2f}. The usual payday borrower: ${S.PAYDAY:.2f}.")
    print("\n| At the assistants' price for | Price | " + " | ".join(f"{kind}: {b}" for kind in KINDS for b in BEST) + " |\n|---|---:|" + "---:|" * 6)
    for k, words in ANSWERS.items():
        print(f"| {words} | ${p[k][1]:.2f} | " + " | ".join(f"{x:.0%}" for shares in best_for(y, two, p[k][1]) for x in shares) + " |")
    print("\n| Families for whom moving all that can go is the best | " + " | ".join(f"{kind}: at the {at}" for kind in KINDS for at in ("lowest of the nine", "assistants' price", "highest of the nine", "highest high figure")) + " |\n|---|" + "---:|" * 8)
    for k, words in ANSWERS.items():
        at = [best_for(y, two, x) for x in (p[k][2], p[k][1], p[k][3], highs[k])]
        print(f"| {words} | " + " | ".join(f"{shares[i][0]:.0%}" for i in (0, 1) for shares in at) + " |")
    print("\n| Over the 45 versions, at the assistants' price | " + " | ".join(f"{kind}: most do best to" for kind in KINDS) + " | " + " | ".join(f"{kind}: versions where it's the same" for kind in KINDS) + " |\n|---|---|---|---:|---:|")
    for k, words in ANSWERS.items():
        most, same = the_same_in(vs, p[k][1])
        print(f"| {words} | {BEST[most[0]]} | {BEST[most[1]]} | {same[0]} | {same[1]} |")
    print("\nPredictions:")
    for n, (held, why) in enumerate(predictions(y, two), 1):
        print(f"{n}. {'held' if held else 'did not hold'}: {why}")
    print("\n| How far apart the three typical figures are | " + " | ".join(ANSWERS) + " |\n|---|" + "---:|" * 9)
    for n in (1, 2):
        print(f"| Round {n} | " + " | ".join(f"${x:.2f}" for x in apart(n).values()) + " |")
    for r in replies():
        if int(r["round"]) == 2:
            print(f"\n{r['assistant']}, second round: " + " ".join(line for line in r["reply"].splitlines() if line.startswith(("HIGHER QUESTION", "TEST"))))
    for r in replies():
        if int(r["round"]) == 3:
            print(f"\n{r['assistant']}, third round:\n{r['reply']}")


if __name__ == "__main__":
    main()
