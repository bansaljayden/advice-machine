"""What today's assistants say each way of dealing with a hard bill costs, for each
dollar short, and what those prices mean for the families in safety.py.

The Fed asked people what they did when they had trouble paying a bill. Three
assistants put a price on each of its nine answers, three times each. Then each read
the others' prices and gave its own again, and then picked a question above this one.
Each family in safety.py has two prices of its own for a dollar short: below the first,
moving all that can go on the card is the best, and above the second, keeping it all
is. So an answer's price says which of those a family is.

The first question was for a family that's $1,000 short. Most of the model's dollars
short come in bigger gaps, so the same question was asked for three bigger ones, and
each made-up year is scored at the price for a gap of its own size.

evidence/ai_prices.csv has every reply. NOTES.md (eee, fff) has the rules, which were
written before anything was asked.

Run: python experiments/short_prices.py   (about seven minutes, needs numpy)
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
        return sorted(csv.DictReader(f), key=lambda r: (int(r["short"]), int(r["round"]), r["assistant"], int(r["run"]), int(r["asked"])))


def counted(n=1, short=1000):
    """(assistant, run) -> the nine lines of its reply in round n, for a family this many dollars short: the first of its two tries that reads."""
    out = {}
    for r in replies():
        key = r["assistant"], int(r["run"])
        if (int(r["round"]), int(r["short"])) == (n, short) and key not in out and int(r["asked"]) <= 2 and read(r["reply"]):
            out[key] = read(r["reply"])
    return out


def left_out(n=1, short=1000):
    """The replies in round n that didn't read: (assistant, run, which time it was asked)."""
    return [(r["assistant"], int(r["run"]), int(r["asked"])) for r in replies() if (int(r["round"]), int(r["short"])) == (n, short) and not read(r["reply"])]


def figures(n=1, which=1, run=None, short=1000):
    """letter -> each assistant's figures in round n, in the order of ASSISTANTS. which: 0 low, 1 typical, 2 high."""
    got = sorted(counted(n, short).items())
    return {k: [[lines[k][which] for (a, r), lines in got if a == name and run in (None, r)] for name in ASSISTANTS] for k in ANSWERS}


def prices(short=1000):
    """letter -> each assistant's price (the middle one of its three typical figures), the assistants' price
    (the middle one of those), and the lowest and the highest of the nine typical figures."""
    out = {}
    for k, by in figures(short=short).items():
        each, nine = [statistics.median(x) for x in by], [x for three in by for x in three]
        out[k] = each, statistics.median(each), min(nine), max(nine)
    return out


def apart(n):
    """letter -> the highest less the lowest of the three assistants' typical figures in round n, in the first reply of each."""
    return {k: max(x[0] for x in by) - min(x[0] for x in by) for k, by in figures(n, run=1).items()}


def by_size():
    """letter -> the assistants' price for a family that's short by each of SIZES."""
    at = [prices(short) for short in SIZES]
    return {k: [p[k][1] for p in at] for k in ANSWERS}


def extra_short(y):
    """For each family and year: how short the family is once all that can go is on the card, and the extra dollars short
    that moving it makes, times the family's weight."""
    before, after = y.year_by_year(np.zeros_like(y.extra))[0], y.year_by_year(y.most())[0]
    return after, y.weight[:, None] * (after - before)


def gaps(y):
    """How big the gaps are that a family's price counts. Of the extra dollars short from moving all that can go on the card:
    the share in years when the family is short by no more than the smallest of SIZES, and how short the family is
    in the year a quarter, half and three quarters of the way up those dollars."""
    after, extra = extra_short(y)
    order = np.argsort(after, axis=None)
    size, up = after.ravel()[order], np.cumsum(extra.ravel()[order]) / extra.sum()
    return float(extra[after <= SIZES[0]].sum() / extra.sum()), [float(size[np.searchsorted(up, q)]) for q in (0.25, 0.5, 0.75)]


def over(y, short=SIZES[-1]):
    """Of those extra dollars short, the share in years when the family is short by more than this."""
    after, extra = extra_short(y)
    return float(extra[after > short].sum() / extra.sum())


def amounts(y, advance=None, steps=S.STEPS):
    """For each amount from nothing to all that can go on the card, and each family: the interest saved, and the dollars short a year
    split over SIZES. A year's gap between two sizes is split between them along the straight line. Under the smallest size all of it
    is the smallest's, and over the largest all of it is the largest's. So a price for each size, times its part, is what the gaps cost."""
    saved, parts = [], []
    for share in np.linspace(0, 1, steps):
        move = share * y.most()
        short = y.year_by_year(move, advance)[0]
        saved.append(y.plan(move, advance)[2])
        parts.append([(short * np.interp(short, SIZES, unit)).mean(1) for unit in np.eye(len(SIZES))])
    return np.array(saved), np.array(parts)


def past_the_largest(y, steps=S.STEPS):
    """As amounts(), for a price that keeps rising with the gap past the largest of SIZES. For each amount and family: the interest
    saved, the dollars short a year, and those dollars times how far the year's gap is above the smallest size, as a share of the
    way from the smallest size to the largest. So keeps_rising()'s two figures, times these two parts, are what the gaps cost.
    Under the smallest size the price is the smallest's, as in amounts()."""
    saved, parts = [], []
    for share in np.linspace(0, 1, steps):
        move = share * y.most()
        short = y.year_by_year(move)[0]
        saved.append(y.plan(move)[2])
        parts.append([short.mean(1), (short * np.maximum(0, short - SIZES[0])).mean(1) / (SIZES[-1] - SIZES[0])])
    return np.array(saved), np.array(parts)


def best_for(saved, parts, at):
    """For each family: is moving all that can go the best of the amounts at these prices, and if it isn't, is keeping it all?"""
    cost = np.tensordot(parts, np.asarray(at, float), axes=([1], [0])) - saved
    least = cost.min(0)
    everything = cost[-1] <= least + 1e-9
    return everything, ~everything & (cost[0] <= least + 1e-9)


def best_at(y, saved, parts, at):
    """For each kind of family, the shares who do best to move all that can go, to move part, and to keep it all,
    when a dollar short costs this much in a gap of each of SIZES (with past_the_largest()'s parts: keeps_rising()'s
    two figures). A tie for the least cost goes to moving it all, and then to keeping it all."""
    everything, nothing = best_for(saved, parts, at)
    clears, has = y.owed < y.extra, y.most() > 0
    return [(y.share(everything, kind & has), y.share(~everything & ~nothing, kind & has), y.share(nothing, kind & has)) for kind in (clears, ~clears)]


def versions_by_size():
    """(setting, way a working card lends cash) -> the model, and amounts() for it. 45 in all."""
    ys = {MAIN: S.Years(), **S.other_settings()}
    return {(name, lends): (y, *amounts(y, advance)) for name, y in ys.items() for lends, advance in S.LENDS.items()}


def the_same_by_size(vs, at):
    """For each kind of family: the most common best move in the main version, and in how many of the versions it's the same."""
    most = lambda v: [int(np.argmax(shares)) for shares in best_at(*v, at)]
    main = most(vs[MAIN, "none"])
    return main, [sum(most(v)[i] == main[i] for v in vs.values()) for i in (0, 1)]


def flat(price):
    """The same price for a gap of every size."""
    return [price] * len(SIZES)


def rising(price, times):
    """A price that rises with the gap along a straight line: this much for a gap of the smallest of SIZES,
    and this many times as much for one of the largest."""
    return [price * (1 + (times - 1) * (short - SIZES[0]) / (SIZES[-1] - SIZES[0])) for short in SIZES]


def keeps_rising(price, times):
    """rising()'s line going on past the largest of SIZES at the same slope, for past_the_largest()'s two parts:
    the price for a gap of the smallest size, and what it rises by on the way to the largest."""
    return [price, price * (times - 1)]


def more_than_half(vs, at):
    """For each kind of family: in how many of the versions moving all that can go is the best for more than half."""
    return [sum(best_at(*v, at)[i][0] > 0.5 for v in vs.values()) for i in (0, 1)]


def other_draws(seeds=(1, 2, 3, 4, 5)):
    """Other draws of the made-up years, at the assistants' nine prices. For each draw: the lowest of the nine shares of the families
    who could clear the card that do best to move all that can go, for how many of the nine it's more than half of the other kind,
    and that other kind's share when cutting back costs 2 and 3 times as much for each dollar at the largest of SIZES."""
    p, out = prices(), []
    for seed in seeds:
        y = S.Years(seed=seed)
        saved, parts = amounts(y)
        shares = [best_at(y, saved, parts, flat(p[k][1])) for k in ANSWERS]
        up = [best_at(y, saved, parts, rising(p["c"][1], times))[1][0] for times in (2, 3)]
        out.append((min(s[0][0] for s in shares), sum(s[1][0] > 0.5 for s in shares), up))
    return out


def drawn_again(y, saved, parts, draws=10000, seed=3):
    """The families drawn again, with replacement and with their weights, the made-up years held as they are, at the assistants'
    nine prices. For each kind of family: the middle 95% of the lowest of the nine shares that do best to move all that can go.
    And number of the nine -> the share of the draws where it's more than half of the second kind for that many.
    It isn't the survey's own margin of error."""
    p, rng = prices(), np.random.default_rng(seed)
    all_of_it = np.array([best_for(saved, parts, flat(p[k][1]))[0] for k in ANSWERS])
    clears, has = y.owed < y.extra, y.most() > 0
    found = [], []
    for start in range(0, draws, 2000):
        pick = rng.integers(0, len(y.weight), (min(2000, draws - start), len(y.weight)))
        for kind, out in zip((clears & has, ~clears & has), found):
            w = np.where(kind, y.weight, 0)[pick]
            out.append((w * all_of_it[:, pick]).sum(2) / w.sum(1))
    first, second = (np.concatenate(out, axis=1) for out in found)
    more = (second > 0.5).sum(0)
    return [tuple(float(x) for x in np.quantile(shares.min(0), (0.025, 0.975))) for shares in (first, second)], {int(n): float((more == n).mean()) for n in np.unique(more)}


def predictions(y, saved, parts):
    """The six predictions in eee's rules: did each hold, and what it turned on."""
    p, typical = prices(), figures()
    cut, card = sorted(x for three in typical["c"] for x in three), [x for three in typical["f"] for x in three]
    everything = {k: [shares[0] for shares in best_at(y, saved, parts, flat(p[k][1]))] for k in ANSWERS}
    more, closer = [sum(everything[k][i] > 0.5 for k in ANSWERS) for i in (0, 1)], sum(apart(2)[k] < apart(1)[k] - 1e-9 for k in ANSWERS)
    return [(all(p[k][1] < S.PAYDAY for k in ANSWERS), f"the highest of the nine prices is ${max(p[k][1] for k in ANSWERS):.2f}"),
            (cut[0] == 0 or cut[-1] > 3 * cut[0], f"the nine figures run from ${cut[0]:.2f} to ${cut[-1]:.2f}"),
            (all(0.15 <= x <= 0.35 for x in card), f"they run from ${min(card):.2f} to ${max(card):.2f}, and {sum(x < 0.15 for x in card)} of the nine are below $0.15"),
            (more[0] == len(ANSWERS), f"more than half for {more[0]} of the nine answers"),
            (more[1] >= 5 and more[1] < len(ANSWERS), f"more than half for {more[1]} of the nine answers"),
            (closer >= 6, f"closer together for {closer} of the nine answers")]


def predictions_by_size(y, saved, parts):
    """The six predictions in fff's rules: did each hold, and what it turned on."""
    p = by_size()
    first, last = {k: p[k][0] for k in ANSWERS}, {k: p[k][-1] for k in ANSWERS}
    everything = {k: [shares[0] for shares in best_at(y, saved, parts, p[k])] for k in ANSWERS}
    more, higher = [sum(everything[k][i] > 0.5 for k in ANSWERS) for i in (0, 1)], sum(last[k] > first[k] + 1e-9 for k in ANSWERS)
    return [(last["c"] >= 2 * first["c"] - 1e-9, f"${first['c']:.2f} at $1,000 and ${last['c']:.2f} at $14,000"),
            (abs(last["f"] - first["f"]) <= 0.10 + 1e-9, f"${first['f']:.2f} at $1,000 and ${last['f']:.2f} at $14,000"),
            (higher >= 6, f"higher for {higher} of the nine answers"),
            (last["h"] < first["h"] - 1e-9, f"${first['h']:.2f} at $1,000 and ${last['h']:.2f} at $14,000"),
            (more[0] == len(ANSWERS), f"more than half for {more[0]} of the nine answers"),
            (more[1] < 8, f"more than half for {more[1]} of the nine answers")]


def table(title, columns, rows):
    print(f"\n| {title} | " + " | ".join(columns) + " |\n|---|" + "---:|" * len(columns))
    for name, cells in rows:
        print(f"| {name} | " + " | ".join(cells) + " |")


def main():
    if not os.path.exists(REPLIES):
        print("Nothing has been asked yet. The question:\n")
        print(ASK)
        return
    p, sized, did = prices(), by_size(), W.read()
    pct, usd = (lambda xs: [f"{x:.0%}" for x in xs]), (lambda xs: [f"${x:.2f}" for x in xs])
    print("Replies read, and replies that didn't: " + "; ".join(f"${short:,} short, {len(counted(short=short))} and {len(left_out(short=short))}" for short in SIZES))
    highs = {k: max(x for three in by for x in three) for k, by in figures(which=2).items()}
    table("What they did", ["Of the 329 with trouble paying a bill", *ASSISTANTS, "The assistants' price", "Lowest and highest of the nine", "Highest high figure"],
          [(words, [f"{did['both', 'did', words.lower()][0]:.0%}", *usd(p[k][0]), f"${p[k][1]:.2f}", f"${p[k][2]:.2f} to ${p[k][3]:.2f}", f"${highs[k]:.2f}"]) for k, words in ANSWERS.items()])
    vs = versions_by_size()
    y, saved, parts = vs[MAIN, "none"]
    print(f"\nThe families' own card rates: {S.middle(y.rate, y.weight, 0.25):.0%}, {S.middle(y.rate, y.weight):.0%} and {S.middle(y.rate, y.weight, 0.75):.0%} "
          f"a quarter, half and three quarters of the way up. A cash advance: ${S.ADVANCE:.2f}. The usual payday borrower: ${S.PAYDAY:.2f}.")
    kinds = [f"{kind}: {b}" for kind in KINDS for b in BEST]
    table("At the assistants' price for", ["Price", *kinds], [(words, [f"${p[k][1]:.2f}", *pct(x for shares in best_at(y, saved, parts, flat(p[k][1])) for x in shares)]) for k, words in ANSWERS.items()])
    ends = ("lowest of the nine", "assistants' price", "highest of the nine", "highest high figure")
    table("Families for whom moving all that can go is the best", [f"{kind}: at the {at}" for kind in KINDS for at in ends],
          [(words, pct(best_at(y, saved, parts, flat(x))[i][0] for i in (0, 1) for x in (p[k][2], p[k][1], p[k][3], highs[k]))) for k, words in ANSWERS.items()])
    for at, i in (("lowest", 2), ("highest", 3)):
        table(f"At the {at} of the nine figures for", ["Figure", *kinds],
              [(words, [f"${p[k][i]:.2f}", *pct(x for shares in best_at(y, saved, parts, flat(p[k][i])) for x in shares)]) for k, words in ANSWERS.items()])
    own = [best_at(y, saved, parts, flat(x)) for x in p["c"][0]]
    print("\nAt each assistant's own price for cutting back, moving all that can go is the best for: "
          + "; ".join(f"{a} (${x:.2f}) {s[0][0]:.0%} and {s[1][0]:.0%}" for a, x, s in zip(ASSISTANTS, p["c"][0], own)) + " of the two kinds of family.")
    for times in (2, 3):
        up = best_at(y, saved, parts, rising(p["c"][1], times))
        print(f"If cutting back cost {times} times as much for each dollar at ${SIZES[-1]:,} as at ${SIZES[0]:,}, on a straight line from ${p['c'][1]:.2f}: {up[0][0]:.0%} and {up[1][0]:.0%}.")
    further = past_the_largest(y)
    print(f"That line is held flat past ${SIZES[-1]:,}, where {over(y):.1%} of the extra dollars short are. If it kept rising: "
          + "; ".join("{} times, {:.0%} and {:.0%}".format(times, *(s[0] for s in best_at(y, *further, keeps_rising(p["c"][1], times)))) for times in (2, 3)) + ".")
    draws = other_draws()
    print("\nIn five other draws of the made-up years, the lowest of the nine shares for the families who could clear the card: " + ", ".join(f"{low:.1%}" for low, _, _ in draws)
          + ". More than half of the other kind for " + ", ".join(str(n) for _, n, _ in draws) + " of the nine.")
    (low, high), (low2, high2) = (again := drawn_again(y, saved, parts))[0]
    print(f"With the families drawn again, the middle 95% of the lowest of the nine shares: {low:.1%} to {high:.1%} for the families who could clear the card, and {low2:.1%} to "
          f"{high2:.1%} for the other kind. More than half of the other kind for " + ", ".join(f"{n} of the nine in {share:.0%} of the draws" for n, share in again[1].items()) + ".")
    print("In those draws, the other kind when cutting back costs 2 times as much at the largest gap: " + ", ".join(f"{up[0]:.1%}" for _, _, up in draws)
          + ". At 3 times: " + ", ".join(f"{up[1]:.1%}" for _, _, up in draws) + ".")
    rows = []
    for k, words in ANSWERS.items():
        most, same = the_same_by_size(vs, flat(p[k][1]))
        rows.append((words, [BEST[most[0]], BEST[most[1]], str(same[0]), str(same[1])]))
    table("Over the 45 versions, at the assistants' price", [f"{kind}: the most common best move" for kind in KINDS] + [f"{kind}: versions where it's the same" for kind in KINDS], rows)
    halves = [more_than_half(vs, flat(p[k][1])) for k in ANSWERS]
    print("\nVersions of the 45 where moving all that can go is the best for more than half, in the table's order. " + " ".join(f"{kind}: {', '.join(str(h[i]) for h in halves)}." for i, kind in enumerate(KINDS)))
    print("\nPredictions (eee):")
    for n, (held, why) in enumerate(predictions(y, saved, parts), 1):
        print(f"{n}. {'held' if held else 'did not hold'}: {why}")
    table("How far apart the three typical figures are", list(ANSWERS), [(f"Round {n}", usd(apart(n).values())) for n in (1, 2)])
    for r in replies():
        if int(r["round"]) == 2:
            print(f"\n{r['assistant']}, second round: " + " ".join(line for line in r["reply"].splitlines() if line.startswith(("HIGHER QUESTION", "TEST"))))
    for r in replies():
        if int(r["round"]) == 3:
            print(f"\n{r['assistant']}, third round:\n{r['reply']}")
    small, (quarter, half, most) = gaps(y)
    print(f"\nfff: the same nine answers for bigger gaps. Of the extra dollars short from moving all that can go, {small:.1%} are in years when the family is short by "
          f"${SIZES[0]:,} or less. A quarter, half and three quarters of the way up those dollars, the family is short by ${quarter:,.0f}, ${half:,.0f} and ${most:,.0f}.")
    table("The assistants' price when the family is short by", [f"${short:,}" for short in SIZES] + [f"{a} at ${SIZES[-1]:,}" for a in ASSISTANTS],
          [(words, usd(sized[k]) + usd(prices(SIZES[-1])[k][0])) for k, words in ANSWERS.items()])
    table("With each year scored at the price for its own gap", kinds, [(words, pct(x for shares in best_at(y, saved, parts, sized[k]) for x in shares)) for k, words in ANSWERS.items()])
    rows = []
    for k, words in ANSWERS.items():
        most, same = the_same_by_size(vs, sized[k])
        rows.append((words, [BEST[most[0]], BEST[most[1]], str(same[0]), str(same[1])]))
    table("Over the 45 versions, with the prices by size", [f"{kind}: the most common best move" for kind in KINDS] + [f"{kind}: versions where it's the same" for kind in KINDS], rows)
    halves = [more_than_half(vs, sized[k]) for k in ANSWERS]
    print("\nVersions of the 45 where moving all that can go is the best for more than half, in the table's order. " + " ".join(f"{kind}: {', '.join(str(h[i]) for h in halves)}." for i, kind in enumerate(KINDS)))
    print("\nPredictions (fff):")
    for n, (held, why) in enumerate(predictions_by_size(y, saved, parts), 1):
        print(f"{n}. {'held' if held else 'did not hold'}: {why}")


if __name__ == "__main__":
    main()
