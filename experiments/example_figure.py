"""Is a price the question's own example coming back?

The question in short_prices.py shows how to write a figure: "0.25 means $250 on the
$1,000". One assistant then gave 0.25 for cutting back in every reply. So the same
question went out with another example, and with none, for a family that's $1,000
short and for one that's $14,000 short.

evidence/ai_prices_example.csv has every reply. NOTES.md (hhh) has the rules, which
were written before anything was asked.

Run: python experiments/example_figure.py   (about ten seconds, needs numpy)
"""

import csv
import os
import statistics

import safety as S
import short_prices as P

HERE = os.path.dirname(os.path.abspath(__file__))
REPLIES = os.path.join(HERE, "..", "evidence", "ai_prices_example.csv")
WAS = "0.25 means $250 on the $1,000."
NO_EXAMPLE = "Write each figure as a decimal, not as a percent."
EXAMPLES = ("none", "0.60")
SIZES = (1000, 14000)
FIRST = 0.25   # the example in short_prices.py's question


def ask(short, example):
    """short_prices.py's question for a family this many dollars short, with another example figure or with none."""
    now = NO_EXAMPLE if example == "none" else f"{example} means ${round(float(example) * short):,} on the ${short:,}."
    return P.ASK.replace(WAS, now).replace("$1,000", f"${short:,}")


def replies():
    with open(REPLIES, encoding="utf-8", newline="") as f:
        return sorted(csv.DictReader(f), key=lambda r: (r["example"], int(r["short"]), r["assistant"], int(r["run"]), int(r["asked"])))


def counted(example, short):
    """(assistant, run) -> the nine lines of its reply to this question: the first of its two tries that reads."""
    out = {}
    for r in replies():
        key = r["assistant"], int(r["run"])
        if (r["example"], int(r["short"])) == (example, short) and key not in out and int(r["asked"]) <= 2 and P.read(r["reply"]):
            out[key] = P.read(r["reply"])
    return out


def left_out():
    """The replies that didn't read: (example, dollars short, assistant, run, which time it was asked)."""
    return [(r["example"], int(r["short"]), r["assistant"], int(r["run"]), int(r["asked"])) for r in replies() if not P.read(r["reply"])]


def figures(example, short):
    """letter -> each assistant's three typical figures, in the order of short_prices.ASSISTANTS."""
    got = counted(example, short)
    return {k: [[got[a, run][k][1] for run in (1, 2, 3)] for a in P.ASSISTANTS] for k in P.ANSWERS}


def prices(example, short):
    """letter -> each assistant's price (the middle one of its three typical figures), and the assistants' price (the middle one of those)."""
    out = {}
    for k, by in figures(example, short).items():
        each = [statistics.median(x) for x in by]
        out[k] = each, statistics.median(each)
    return out


def earlier(short):
    """letter -> each assistant's three typical figures in short_prices.py, where the example was 0.25."""
    return P.figures(short=short)


def how_many(figure, sets):
    """(assistant, letter) -> how many typical figures in these sets of replies are exactly this figure. Only the ones that have any."""
    out = {}
    for by_letter in sets:
        for k, by in by_letter.items():
            for a, three in zip(P.ASSISTANTS, by):
                n = sum(abs(x - figure) < 1e-9 for x in three)
                if n:
                    out[a, k] = out.get((a, k), 0) + n
    return out


def whose(tables):
    """assistant -> for how many of these prices the assistants' price is its own. A tie counts for each.
    tables: dicts of letter -> (each assistant's price, the assistants' price, ...)."""
    out = dict.fromkeys(P.ASSISTANTS, 0)
    for table in tables:
        for each, price, *_ in table.values():
            for a, own in zip(P.ASSISTANTS, each):
                out[a] += abs(own - price) < 1e-9
    return out


def beside(y, saved, parts, example="none"):
    """(dollars short, letter) -> for each kind of family, the shares who do best to move all that can go, to move part
    and to keep it all, at the assistants' price for this question, used for gaps of every size."""
    return {(short, k): P.best_at(y, saved, parts, P.flat(price)) for short in SIZES for k, (_, price) in prices(example, short).items()}


def predictions():
    """The six in NOTES.md (hhh): did each hold, and what was seen."""
    a1 = P.ASSISTANTS.index("1a")
    cut = {(example, short): prices(example, short)["c"] for example in EXAMPLES for short in SIZES}
    own = [cut["0.60", short][0][a1] for short in SIZES]
    three = figures("none", SIZES[0])["c"][a1]
    pooled = [cut["0.60", short][1] for short in SIZES]
    flat = [cut["none", short][1] for short in SIZES]
    was, now = P.prices(SIZES[0]), prices("none", SIZES[0])
    near = sum(abs(now[k][1] - was[k][1]) <= 0.05 + 1e-9 for k in P.ANSWERS)
    top = max(price for example in EXAMPLES for short in SIZES for _, price in prices(example, short).values())
    usd = lambda xs: " and ".join(f"${x:.2f}" for x in xs)
    return [(all(x > FIRST + 1e-9 for x in own), f"1a's price for cutting back with the example at 0.60: {usd(own)}"),
            (not all(abs(x - FIRST) < 1e-9 for x in three), f"1a's three figures for cutting back at ${SIZES[0]:,} with no example: {', '.join(f'${x:.2f}' for x in three)}"),
            (all(x > FIRST + 1e-9 for x in pooled), f"the assistants' price for cutting back with the example at 0.60: {usd(pooled)}"),
            (abs(flat[1] - flat[0]) <= 0.10 + 1e-9, f"the assistants' price for cutting back with no example: {usd(flat)}"),
            (near >= 7, f"within 5 cents of the first price for {near} of the nine answers"),
            (top < S.PAYDAY, f"the highest of the {len(EXAMPLES) * len(SIZES) * len(P.ANSWERS)} prices is ${top:.2f}")]


def main():
    usd = lambda xs: [f"${x:.2f}" for x in xs]
    pct = lambda xs: [f"{x:.0%}" for x in xs]
    print(f"{len(replies())} replies, {len(left_out())} that didn't read: {left_out()}")
    print(f"Typical figures at ${FIRST:.2f} when the example was 0.25, at all four sizes (of 12 each): {how_many(FIRST, [earlier(short) for short in P.SIZES])}")
    sets = {"0.25": [earlier(short) for short in SIZES], **{example: [figures(example, short) for short in SIZES] for example in EXAMPLES}}
    for figure in (FIRST, 0.60, 0.0):
        print(f"Typical figures at ${figure:.2f}, at ${SIZES[0]:,} and ${SIZES[1]:,} (of 162 in all, of 6 each)")
        for example, by in sets.items():
            got = how_many(figure, by)
            print(f"  example {example}: {sum(got.values())}: {got}")
    print(f"Whose price the assistants' price is, over the 36 in short_prices.py: {whose(P.prices(short) for short in P.SIZES)}")
    print(f"  and over the 36 here: {whose(prices(example, short) for example in EXAMPLES for short in SIZES)}")
    for k in ("c", "i"):
        print(f"\n{P.ANSWERS[k]}: each assistant's three typical figures, its price, and the assistants' price")
        for short in SIZES:
            each, price, _, _ = P.prices(short)[k]
            print(f"  example 0.25, ${short:,} short: {[usd(x) for x in earlier(short)[k]]} | {usd(each)} | ${price:.2f}")
        for example in EXAMPLES:
            for short in SIZES:
                each, price = prices(example, short)[k]
                print(f"  example {example}, ${short:,} short: {[usd(x) for x in figures(example, short)[k]]} | {usd(each)} | ${price:.2f}")
    print("\nThe assistants' price for each answer")
    cols = [("0.25", short) for short in SIZES] + [(example, short) for example in EXAMPLES for short in SIZES]
    print("  " + " | ".join(f"{example} at ${short:,}" for example, short in cols))
    for k, words in P.ANSWERS.items():
        row = [P.prices(short)[k][1] if example == "0.25" else prices(example, short)[k][1] for example, short in cols]
        print(f"  {words}: {' | '.join(usd(row))}")
    print("\nPredictions")
    for n, (held, saw) in enumerate(predictions(), 1):
        print(f"  {n}. {'held' if held else 'WRONG'}: {saw}")
    y = S.Years()
    saved, parts = P.amounts(y)
    at = beside(y, saved, parts)
    print("\nWith no example, at the assistants' price: the shares who do best to move all that can go, to move part, to keep it all")
    for short in SIZES:
        print(f"  At the price for a family ${short:,} short ({' | '.join(P.KINDS)})")
        for k, words in P.ANSWERS.items():
            print(f"    {words} (${prices('none', short)[k][1]:.2f}): {' | '.join(' '.join(pct(shares)) for shares in at[short, k])}")
    print("\nCutting back at each assistant's own price with no example")
    for short in SIZES:
        each, _ = prices("none", short)["c"]
        print(f"  ${short:,}: " + " ; ".join(f"{a} ${own:.2f}: {' | '.join(' '.join(pct(shares)) for shares in P.best_at(y, saved, parts, P.flat(own)))}" for a, own in zip(P.ASSISTANTS, each)))


if __name__ == "__main__":
    main()
