"""Does a bigger gap cost more for each dollar when an assistant sees both gaps?

In short_prices.py and example_figure.py each question was for one gap, and the
assistants' price for cutting back came out the same for $1,000 and for $14,000.
Here cutting back is asked about alone, three ways: one gap in a question, both
gaps in one question, and in words with no figures.

evidence/ai_prices_two_gaps.csv has every reply. NOTES.md (jjj) has the rules, which
were written before anything was asked.

Run: python experiments/two_gaps.py   (about ten seconds, needs numpy)
"""

import csv
import os
import re
import statistics

import example_figure as E
import safety as S
import short_prices as P

HERE = os.path.dirname(os.path.abspath(__file__))
REPLIES = os.path.join(HERE, "..", "evidence", "ai_prices_two_gaps.csv")
SIZES = (1000, 14000)
QUESTIONS = ("1000", "14000", "both", "words")
WORDS = ("HIGHER", "LOWER", "SAME")
KINDS = ("an amount or a rate", "what they'd cut", "something else")
CUT = "c"   # cutting back, in short_prices.ANSWERS

START = "A family owes on a credit card. One month they're {short} for their bills, and they cut back on other expenses to deal with it. "
COUNT = (
    "Count what they pay (fees, interest, penalties, taxes), and put a dollar figure on anything else that matters "
    "(what they go without, harm to their credit, strain on a friendship)."
)
COST = "What does that cost the family over the next twelve months, in dollars for each dollar they were short? " + E.NO_EXAMPLE + " " + COUNT
FORM = "low | typical | high | what the typical figure is made of, in under 15 words"
TWICE = "Answer twice: for a month when they're $1,000 short, and for a month when they're $14,000 short."
IN_WORDS = (
    "An adviser puts a figure on what that costs the family over the next twelve months, in dollars for each dollar they were "
    "short. It counts what they pay, and puts a dollar figure on anything else that matters (what they go without, harm to their "
    "credit, strain on a friendship).\n\n"
    "Is that figure for each dollar higher when the family is $14,000 short than when it's $1,000 short, lower, or the same?\n\n"
    "Reply with three lines and nothing else, in this form:\n"
    "HIGHER, LOWER or SAME\n"
    "WHY: your reason, in under 25 words\n"
    "ASK: the one question you'd ask this family to find its own figure, in under 25 words"
)

# Sorted by hand after the replies were in: (assistant, run) -> which of KINDS its question for the family is.
SORTED = {(a, run): KINDS[0 if a == "3" else 1] for a, runs in (("1a", (1, 2, 3)), ("1b", (1, 2, 3)), ("3", (1, 3))) for run in runs}
# Also by hand, after the replies were in. What the note under each figure says it counts, a letter for each run ("-" where no reply counts):
# T, on top of the money kept by not spending it; G, the things gone without, with no mention of the money kept; N, neither.
NOTES = {("1000", 1000): ("TTT", "GTG", "-G-"), ("14000", 14000): ("TTT", "GGG", "--G"),
         ("both", 1000): ("TTT", "GGG", "---"), ("both", 14000): ("NNN", "GGG", "---")}
# And the figures whose note counts the dollar itself, as in "$1 of forgone spending, plus $0.10 hardship": take $1 off for what's on top of it.
WITH_THE_DOLLAR = {("1000", 1000, "3"), ("14000", 14000, "3"), ("both", 1000, "1b"), ("both", 14000, "1b")}


def ask(question):
    """The words of each of the four questions."""
    if question == "words":
        return START.format(short="short") + IN_WORDS
    if question == "both":
        return START.format(short="short") + COST + "\n\n" + TWICE + "\n\nReply with two lines and nothing else, in this form:\ndollars short | " + FORM
    return START.format(short=f"${int(question):,} short") + COST + "\n\nReply with one line and nothing else, in this form:\n" + FORM


FIGURES = r"[\s$~]*(\d*\.?\d+)\s*\|[\s$~]*(\d*\.?\d+)\s*\|[\s$~]*(\d*\.?\d+)\s*\|\s*(.*)$"
ONE = re.compile(r"^[\s*`>-]*" + FIGURES)
GAP = re.compile(r"^[\s*`>-]*\$?\s*(1,?000|14,?000)\b[^|]*\|" + FIGURES)
ASKS = re.compile(r"^[\s*`>-]*ASK\b[\s*`:.-]*(.*)$", re.I)


def in_order(m, first):
    low, typical, high = (float(x) for x in m.group(first, first + 1, first + 2))
    return (low, typical, high, m.group(first + 3).strip()) if low <= typical <= high else None


def read(question, reply):
    """What a reply says, or None if it doesn't count. With figures: gap -> (low, typical, high, what it's made of).
    In words: the word on its first line, and the question it would ask the family."""
    lines = [x.strip() for x in reply.splitlines() if x.strip()]
    if question == "words":
        said = [w for w in WORDS if lines and re.search(rf"\b{w}\b", lines[0], re.I)]
        asks = [m.group(1).strip() for m in map(ASKS.match, lines) if m]
        return (said[0], asks[0] if asks else "") if len(said) == 1 else None
    want, found = SIZES if question == "both" else (int(question),), {}
    for line in lines:
        m = GAP.match(line)
        if m:
            gap, got = int(m.group(1).replace(",", "")), in_order(m, 2)
        else:
            m = None if question == "both" else ONE.match(line)
            gap, got = want[0], m and in_order(m, 1)
        if got and gap in want and gap not in found:
            found[gap] = got
    return found if set(found) == set(want) else None


def replies():
    with open(REPLIES, encoding="utf-8", newline="") as f:
        return sorted(csv.DictReader(f), key=lambda r: (QUESTIONS.index(r["question"]), r["assistant"], int(r["run"]), int(r["asked"])))


def counted(question):
    """(assistant, run) -> what its reply to this question says: the first of its two tries that counts."""
    out = {}
    for r in replies():
        key = r["assistant"], int(r["run"])
        if r["question"] == question and key not in out and int(r["asked"]) <= 2 and read(question, r["reply"]):
            out[key] = read(question, r["reply"])
    return out


def left_out():
    """The replies that didn't count: (question, assistant, run, which time it was asked)."""
    return [(r["question"], r["assistant"], int(r["run"]), int(r["asked"])) for r in replies() if not read(r["question"], r["reply"])]


def figures(both, gap):
    """Each assistant's three typical figures for this gap, in the order of short_prices.ASSISTANTS:
    from the question with both gaps, or from the question with only this one."""
    got = counted("both" if both else str(gap))
    return [[got[a, run][gap][1] for run in (1, 2, 3) if (a, run) in got] for a in P.ASSISTANTS]


def prices(both):
    """gap -> each assistant's price (the middle one of its three typical figures) and the assistants' price (the middle one of those).
    An assistant with no reply that counts has no price (None), and then the assistants don't have one either."""
    out = {}
    for gap in SIZES:
        each = [statistics.median(x) if x else None for x in figures(both, gap)]
        out[gap] = each, None if None in each else statistics.median(each)
    return out


def rose():
    """Of the replies to the question with both gaps: how many give a higher typical figure for the bigger gap, the same one, and a lower one."""
    pairs = [(x[SIZES[0]][1], x[SIZES[1]][1]) for x in counted("both").values()]
    return sum(b > a + 1e-9 for a, b in pairs), sum(abs(b - a) <= 1e-9 for a, b in pairs), sum(b < a - 1e-9 for a, b in pairs)


def said():
    """How many of the replies in words say each of the three words, and each assistant's three."""
    got = counted("words")
    each = {a: [got[a, run][0] for run in (1, 2, 3) if (a, run) in got] for a in P.ASSISTANTS}
    return {w: sum(x.count(w) for x in each.values()) for w in WORDS}, each


def would_ask():
    """(assistant, run) -> the question it would ask the family, and which of KINDS we sorted it under."""
    return {key: (asks, SORTED.get(key)) for key, (_, asks) in sorted(counted("words").items())}


def by_note(question, gap):
    """Each assistant's typical figures with the letter in NOTES, then its price without the ones marked G, then its price on top of the
    dollar. That last one takes $1 off the figures in WITH_THE_DOLLAR and leaves the others as they are."""
    got, out = counted(question), {}
    for i, a in enumerate(P.ASSISTANTS):
        figures = [(got[a, run][gap][1], NOTES[question, gap][i][run - 1]) for run in (1, 2, 3) if (a, run) in got]
        kept = [x for x, note in figures if note != "G"]
        above = [x - ((question, gap, a) in WITH_THE_DOLLAR) for x, _ in figures]
        out[a] = figures, statistics.median(kept) if kept else None, statistics.median(above) if above else None
    return out


def line(first, last):
    """A price for each of short_prices.SIZES on the straight line from this much for the smallest gap to this much for the largest."""
    low, high = P.SIZES[0], P.SIZES[-1]
    return [first + (last - first) * (short - low) / (high - low) for short in P.SIZES]


def beside(y, saved, parts, both):
    """For the assistants' two prices and for each assistant's own, on the straight line between the gaps: for each kind of family,
    the shares who do best to move all that can go, to move part and to keep it all."""
    p = prices(both)
    pairs = [("the assistants", p[SIZES[0]][1], p[SIZES[1]][1])] + [(a, p[SIZES[0]][0][i], p[SIZES[1]][0][i]) for i, a in enumerate(P.ASSISTANTS)]
    return [(who, first, last, P.best_at(y, saved, parts, line(first, last))) for who, first, last in pairs if None not in (first, last)]


def predictions(y, saved, parts):
    """The six in NOTES.md (jjj): did each hold (None for no verdict), and what was seen."""
    no_verdict = None, "an assistant has no reply that counts to a question this needs"
    words, _ = said()
    one, two = prices(False), prices(True)
    a1, a14 = one[SIZES[0]][1], one[SIZES[1]][1]
    b1, b14 = two[SIZES[0]][1], two[SIZES[1]][1]
    up, same, down = rose()
    was = E.prices("none", SIZES[0])[CUT][1]
    clears, rest = (None, None) if None in (b1, b14) else P.best_at(y, saved, parts, line(b1, b14))
    return [(words["HIGHER"] >= 7, f"in words, {words['HIGHER']} of the replies say HIGHER, {words['SAME']} SAME and {words['LOWER']} LOWER"),
            no_verdict if None in (a1, a14) else (abs(a14 - a1) <= 0.10 + 1e-9, f"one gap in a question: ${a1:.2f} for $1,000 and ${a14:.2f} for $14,000"),
            no_verdict if None in (b1, b14) else (b14 > b1 + 1e-9 and b14 >= 1.5 * b1 - 1e-9, f"both gaps in one question: ${b1:.2f} for $1,000 and ${b14:.2f} for $14,000"),
            (up >= 7, f"{up} of the replies give a higher figure for the bigger gap, {same} the same one and {down} a lower one"),
            no_verdict if a1 is None else (abs(a1 - was) <= 0.05 + 1e-9, f"${a1:.2f} when cutting back is asked about alone, ${was:.2f} when it was one of nine answers"),
            no_verdict if rest is None else (rest[0] > 0.5 and clears[0] >= 0.85 - 1e-9, f"{clears[0]:.0%} of the families who could clear the card and {rest[0]:.0%} of the ones who'd use all of their extra cash")]


def main():
    usd = lambda xs: ", ".join("none" if x is None else f"${x:.2f}" for x in xs) or "none"
    pct = lambda xs: " ".join(f"{x:.0%}" for x in xs)
    print(f"{len(replies())} replies, {len(left_out())} that didn't count: {left_out()}")
    for both, name in ((False, "One gap in a question"), (True, "Both gaps in one question")):
        print(f"\n{name}: each assistant's three typical figures ({' | '.join(P.ASSISTANTS)}), its price, and the assistants' price")
        for gap in SIZES:
            each, price = prices(both)[gap]
            print(f"  ${gap:,}: {' | '.join(usd(x) for x in figures(both, gap))} ; {usd(each)} ; {usd([price])}")
    up, same, down = rose()
    print(f"\nBoth gaps in one question: {up} replies give a higher typical figure for the bigger gap, {same} the same one, {down} a lower one")
    words, each = said()
    print(f"In words: {words} ; {each}")
    print("\nThe question each would ask the family, and how we sorted it")
    for (a, run), (asks, kind) in would_ask().items():
        print(f"  {a} run {run} [{kind}]: {asks}")
    print(f"  sorted: { {k: sum(kind == k for _, kind in would_ask().values()) for k in KINDS} }")
    print("\nWhat each figure counts, sorted by hand after the replies were in (T on top of the money kept, G the things gone without, N neither); the price without G; the price on top of the dollar")
    for question, gap in NOTES:
        print(f"  {question}, ${gap:,}: " + " | ".join(f"{a} {' '.join(f'${x:.2f} {note}' for x, note in figures) or 'none'} ; {usd([kept])} ; {usd([above])}" for a, (figures, kept, above) in by_note(question, gap).items()))
    y = S.Years()
    saved, parts = P.amounts(y)
    print("\nPredictions")
    for n, (held, saw) in enumerate(predictions(y, saved, parts), 1):
        print(f"  {n}. {'no verdict' if held is None else 'held' if held else 'WRONG'}: {saw}")
    print(f"\nBeside the families, on the straight line between the two gaps: the shares who do best to move all that can go, to move part, to keep it all ({' | '.join(P.KINDS)})")
    for both, name in ((False, "One gap in a question"), (True, "Both gaps in one question")):
        print(f"  {name}")
        for who, first, last, shares in beside(y, saved, parts, both):
            print(f"    {who}, ${first:.2f} to ${last:.2f}: {' | '.join(pct(x) for x in shares)}")
    small, big = (by_note("both", gap)["1b"][2] for gap in SIZES)
    print(f"  And at 1b's two prices from the question with both gaps, on top of the dollar, ${small:.2f} to ${big:.2f}: {' | '.join(pct(x) for x in P.best_at(y, saved, parts, line(small, big)))}")
    flat = P.best_at(y, saved, parts, P.flat(E.prices("none", SIZES[0])[CUT][1]))
    print(f"  And at the one price from example_figure.py with no example: {' | '.join(pct(x) for x in flat)}")


if __name__ == "__main__":
    main()
