"""A family says what it needs in savings for emergencies. How sure does that make it, and what is the number made of?

spoken_for.py found families who could clear the card but would then have less than they say they need, and
for most of them the model still says to pay. They may think bad years are more common than they are. That's
a belief, and it can be wrong. Or they may want to be that sure, and that's theirs to choose. This works out
how often each family would need more than its number, what being that sure costs it in interest, how much
more often bad years would have to come before keeping the cash is right, and what the numbers go with.

A second survey asks for the cost of surprise bills in dollars, where ours has ranges, and its bills cost
more on average (evidence/surprise_bills.csv). So the main results are worked out again with the top range
of each kind of bill stretched until the averages match.

Run: python experiments/how_sure.py   (about two minutes, needs numpy)
"""

import csv
import math
import os

import numpy as np

import in_dollars as D
import one_question as O
import safety as S
import short_prices as P
import spoken_for as F

BIG = 5                # the survey's open range, "$5,000 or higher"
TIMES = 8              # up to this many years' worth of bad luck in every year
AT = (0.58, 1.13)      # close to the studies' average for a dollar short, and their highest figure
COMMON = 5


def read(name):
    with open(os.path.join(S.ROOT, "evidence", name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


STUDY = {r["kind"]: {k: float(v) for k, v in r.items() if k != "kind" and v} for r in read("surprise_bills.csv")}


def average(low, high):
    """The average cost in a range, with every size as likely on a log scale."""
    return (high - low) / np.log(high / low)


def by_size(kind):
    """Of all the adults who had this kind of bill, the share in each of the survey's ranges."""
    w, size = (np.array([r[k] for r in S.SHOCKS]) for k in ("weight", kind))
    return {code: w[size == code].sum() / w[size > 0].sum() for code in S.SIZES}


def stretched():
    """For each kind of bill, how high the top range has to go before our average for all adults is the study's."""
    tops = {}
    for kind in S.KINDS:
        share = by_size(kind)
        rest = sum(part * average(*S.SIZES[code]) for code, part in share.items() if code != BIG)
        need = (STUDY[kind]["average"] - rest) / share[BIG]
        low, high = S.SIZES[BIG][0] * 1.001, 1e7
        for _ in range(60):
            mid = (low * high) ** 0.5
            low, high = (mid, high) if average(S.SIZES[BIG][0], mid) < need else (low, mid)
        tops[kind] = round(high)
    return tops


def with_their_number(y):
    """Each family has its own number in the bank for emergencies, and the rest of its cash has gone to the card.
    The share of years it needs more, and the interest it saves in a year."""
    chance, _, interest = y.plan(np.minimum(y.owed, np.maximum(0, y.cash - y.says)), cash=y.says)
    return chance, interest


def dealt_out(y, draws=150, seed=4):
    """The middle chance of needing more, for each kind of family, when the numbers they gave are dealt out among them at random.
    If that's about the same, the middle chance can't show that a family's number fits its own risk."""
    kinds, says, rng, out = D.kinds(y), y.says, np.random.default_rng(seed), []
    who = np.flatnonzero(kinds[0] | kinds[1])
    for _ in range(draws):
        y.says = says.copy()
        y.says[who] = says[rng.permutation(who)]
        chance, _ = with_their_number(y)
        out.append([D.middle(y, chance, kind) for kind in kinds])
    y.says = says
    return np.array(out)


def as_often(extra=0.0, parts=30000, seed=8):
    """Our survey's adults, with each kind of bill as common as in the study. An adult who didn't have one gets it with the
    chance that brings everybody up to the study's rate, of a size drawn from people like them who did. extra: the chance
    of one more cost of the "other" kind. parts: about how many pieces of equal weight the adults are cut into first."""
    rng, sizes, rows = np.random.default_rng(seed), {}, []
    weight = np.array([r["weight"] for r in S.SHOCKS])
    had = {k: weight[np.array([r[k] for r in S.SHOCKS]) > 0].sum() / weight.sum() for k in S.KINDS}
    gets = {k: max(0, (STUDY[k]["had_one"] - had[k]) / (1 - had[k])) for k in S.KINDS}
    gets["other"] = 1 - (1 - gets["other"]) * (1 - extra)
    for r in S.SHOCKS:
        for k in S.KINDS:
            if r[k]:
                sizes.setdefault((r["income"], r["owns_home"], k), []).append((r[k], r["weight"]))
    for r in S.SHOCKS:
        copies = math.ceil(parts * r["weight"] / weight.sum())
        for _ in range(copies):
            new = dict(r, weight=r["weight"] / copies)
            for k in S.KINDS:
                if not new[k] and rng.random() < gets[k]:
                    codes, w = zip(*sizes[r["income"], r["owns_home"], k])
                    new[k] = int(rng.choice(codes, p=np.array(w) / sum(w)))
            rows.append(new)
    return rows


def with_these_bills(rows, **settings):
    """The made-up years when the bills are drawn from these adults."""
    ours, S.SHOCKS = S.SHOCKS, rows
    try:
        return S.Years(**settings)
    finally:
        S.SHOCKS = ours


def with_the_card_paid(y):
    """The same with the whole card paid, and what's left in the bank for emergencies. Only for families who can pay it."""
    chance, _, interest = y.plan(y.owed, cash=np.maximum(0, y.cash - y.owed))
    return chance, interest


def would_go_under(y):
    """The families who could clear the card but would then have less than they say they need."""
    return D.kinds(y)[0] & ~F.by_their_own_number(y)["pay all of it"]


def by_what_they_have(y):
    """The families who could clear the card, in three groups: would still have what they say they need, have it now but
    wouldn't after paying, and don't have it now."""
    under = would_go_under(y)
    return {"would still have their number": D.kinds(y)[0] & ~under, "have it now but wouldn't after": under & (y.cash >= y.says), "don't have it now": under & (y.cash < y.says)}


def what_paying_does(y, bills=0):
    """The share of years a family comes up short if it keeps it all and if it moves all that can go, and the interest that
    moving it saves in a year. bills: what's set aside for this month's bills. The rest of the bank can go to emergencies."""
    moves = np.zeros_like(y.owed), np.minimum(y.owed, y.extra)
    keep, pay = (y.plan(move, cash=np.maximum(0, y.cash - bills - move)) for move in moves)
    return keep[0], pay[0], pay[2] - keep[2]


def years_added_up(times, **settings):
    """The made-up years with the bills, the time out of work and the lost cards of 1, 2, ... years in each."""
    y = S.Years(**settings)
    yield y
    for k in range(1, times):
        more = S.Years(seed=2026 + k, **settings)
        y.cash_costs, y.card_costs, y.has_card = y.cash_costs + more.cash_costs, y.card_costs + more.card_costs, y.has_card * more.has_card
        yield y


def ends(y, spoken):
    """The interest saved and the dollars short a year, for each family, when it moves nothing and when it moves all that can go."""
    moves = np.zeros_like(y.extra), y.most()
    return np.array([y.plan(m)[2] for m in moves]), np.array([F.left(y.year_by_year(m)[0], y, spoken).mean(1) for m in moves])


def goes_with(families):
    """The logarithm of the number on the logarithm of the income, owning a home and time out of work in the past year.
    Returns the three figures, with every family counted by its weight."""
    col = lambda k: np.array([f[k] for f in families], float)
    x = np.column_stack([np.log(col("income")), col("owns_home"), col("weeks_out_of_work") > 0, np.ones(len(families))])
    root = np.sqrt(col("weight"))
    return np.linalg.lstsq(x * root[:, None], np.log(col("emergency_number")) * root, rcond=None)[0][:3]


def drawn_again(families, draws=2000, seed=3):
    """The middle 95% of goes_with, with the families drawn again with replacement."""
    rng = np.random.default_rng(seed)
    found = [goes_with([families[i] for i in rng.integers(0, len(families), len(families))]) for _ in range(draws)]
    return np.percentile(found, [2.5, 97.5], axis=0)


def bills_that_need_cash(income, owns_home, tops=None):
    """What surprise bills that can't go on a card cost in an average year, for people like this who carry a balance."""
    rows = [r for r in S.SHOCKS if (r["income"], r["owns_home"], r["carries_a_balance"]) == (income, owns_home, 1)]
    size = lambda kind, code: average(*((S.SIZES[BIG][0], tops[kind]) if tops and code == BIG else S.SIZES[code])) if code else 0
    cost = [sum(size(k, r[k]) * (1 - S.CAN[k]) for k in S.KINDS) for r in rows]
    return np.average(cost, weights=[r["weight"] for r in rows])


def owners_against_renters(families, tops=None):
    """How many times as much those bills cost if all of these families owned their homes as if they all rented."""
    total = lambda owns: sum(f["weight"] * bills[S.group(f["income"]), owns] for f in families)
    bills = {(i, owns): bills_that_need_cash(i, owns, tops) for i in range(len(S.INCOMES) + 1) for owns in (0, 1)}
    return total(1) / total(0)


def most_common(families, n=COMMON):
    """The amounts that the most families gave, by weight, with the share who gave each."""
    share = {}
    for f in families:
        share[f["emergency_number"]] = share.get(f["emergency_number"], 0) + f["weight"]
    total = sum(share.values())
    return sorted(((w / total, amount) for amount, w in share.items()), reverse=True)[:n]


def in_a_month(year):
    """The chance in a month, when every month is as likely as the next to have it."""
    return 1 - (1 - year) ** (1 / 12)


def one_in(chance):
    return f"1 year in {1 / chance:,.0f}" if chance > 0 else "none of the years"


def main():
    tops = stretched()
    print("To match the study's averages the top range goes from $5,000 to: " + ", ".join(f"{kind} ${top:,}" for kind, top in tops.items()))
    for name, settings in (("Our bill sizes", {}), ("Bills as big as in the study", dict(top=tops))):
        y = S.Years(**settings)
        first, second = D.kinds(y)
        under = would_go_under(y)
        number, paid = with_their_number(y), with_the_card_paid(y)
        print(f"\n{name}")
        for who, among in ((f"the {first.sum()} who could clear the card", first), (f"the {under.sum()} of them who'd go under their number", under), (f"the {second.sum()} who'd use all of it", second)):
            print(f"  with their own number in the bank, the middle one of {who} needs more in {D.middle(y, number[0], among):.1%} of years ({one_in(D.middle(y, number[0], among))}), "
                  f"and on average {y.share(number[0], among):.1%}. More than 1 year in 20: {y.share((number[0] > 0.05).astype(float), among):.0%}")
        dealt = dealt_out(y)
        low, high = np.quantile(dealt, [0.05, 0.95], axis=0)
        print("  with the numbers dealt out among them at random it's " + " | ".join(f"{dealt[:, i].mean():.1%} ({low[i]:.1%} to {high[i]:.1%})" for i in (0, 1))
              + f". Of the ones who could clear the card, {y.share((number[0] < 0.01).astype(float), first):.0%} need more than their own number in under 1% of years and {y.share((number[0] > 0.1).astype(float), first):.0%} in over 10%")
        costs = paid[1] - number[1]
        print(f"  the {under.sum()} with the card paid: {D.middle(y, paid[0], under):.1%} ({one_in(D.middle(y, paid[0], under))}), on average {y.share(paid[0], under):.1%}. "
              f"The number costs the middle one ${D.middle(y, costs, under):,.0f} a year in interest, on average ${y.share(costs, under):,.0f}")
        keep, pay, saves = what_paying_does(y)
        for who, among in {**by_what_they_have(y), "all who could clear the card": first}.items():
            print(f"  {who} ({among.sum()}): the middle one needs more than it has in {D.middle(y, keep, among):.1%} of years if it keeps it all and {D.middle(y, pay, among):.1%} if it pays off the card, "
                  f"and paying saves it ${D.middle(y, saves, among):,.0f} a year")
        spoken = F.spoken_for(y)
        keep, pay, saves = what_paying_does(y, spoken[F.SPOKEN_FOR[1]])
        for who, among in ((f"the {first.sum()} who could clear the card", first), (f"the {second.sum()} who'd use all of it", second)):
            print(f"  with this month's bills set aside, the middle one of {who} comes up short in {D.middle(y, keep, among):.1%} of years if it keeps it all and {D.middle(y, pay, among):.1%} "
                  f"if it moves all that can go, and that saves it ${D.middle(y, saves, among):,.0f} a year")
            print(f"    on average {y.share(keep, among):.1%} and {y.share(pay, among):.1%}, and it saves ${y.share(saves, among):,.0f}. The middle change is {D.middle(y, pay - keep, among) * 100:.1f} points")
        for which in F.SPOKEN_FOR[:2]:
            saved, short = ends(y, spoken[which])
            at = O.break_even(saved, short)
            print(f"  bills take {which}: the middle prices ${D.middle(y, at, first):.2f} | ${D.middle(y, at, second):.2f}; do better moving all that can go "
                  + "; ".join(f"at ${price:.2f} {y.share(O.moving_wins(saved, short, price).astype(float), first):.0%} | {y.share(O.moving_wins(saved, short, price).astype(float), second):.0%}" for price in AT))

    print("\nBy their own bills, the middle prices and the share who do better moving all that can go at $1.13:")
    gifts = 1 - (1 - STUDY["gift or loan"]["had_one"]) * (1 - STUDY["moving"]["had_one"])
    for name, rows in (("bills as big and as common as in the study", as_often()), ("with its gifts, loans to family and moving costs too", as_often(gifts))):
        found = []
        for seed in range(5):
            y = with_these_bills(rows, top=tops, seed=seed)
            saved, short = ends(y, F.spoken_for(y)[F.SPOKEN_FOR[1]])
            found.append([[D.middle(y, O.break_even(saved, short), kind), y.share(O.moving_wins(saved, short, AT[1]).astype(float), kind)] for kind in D.kinds(y)])
        middle, low, high = np.mean(found, 0), np.min(found, 0), np.max(found, 0)
        print(f"  {name}: " + " | ".join(f"${middle[i, 0]:.2f}, {middle[i, 1]:.0%} ({low[i, 1]:.0%} to {high[i, 1]:.0%})" for i in (0, 1)) + ", on average over five sets of made-up years")

    print("\nIf every year had the bad luck of this many years: the share who do better moving all that can go, could clear | would use all of it")
    for k, y in enumerate(years_added_up(TIMES), 1):
        spoken, kinds = F.spoken_for(y), D.kinds(y)
        cells = []
        for which in F.SPOKEN_FOR[:2]:
            saved, short = ends(y, spoken[which])
            cells.append("; ".join(f"at ${price:.2f} " + " | ".join(f"{y.share(O.moving_wins(saved, short, price).astype(float), kind):.0%}" for kind in kinds) for price in AT))
        print(f"  {k}: never touching that month's income: {cells[0]}. By their own spending: {cells[1]}")

    families = [f for f in S.FAMILIES if f["income"] > 0 and f["emergency_number"] > 0]
    income, owns, out = goes_with(families)
    low, high = drawn_again(families)
    print(f"\nWhat the numbers of {len(families):,} families who owe on a card go with:")
    print(f"  1% more income: {income:.2f}% more ({low[0]:.2f} to {high[0]:.2f})")
    for name, x, a, b in (("owning a home", owns, low[1], high[1]), ("someone out of work in the past year", out, low[2], high[2])):
        print(f"  {name}, with the same income: {np.exp(x) - 1:+.0%} ({np.exp(a) - 1:+.0%} to {np.exp(b) - 1:+.0%})")
    print(f"  by our count the surprise bills that need cash cost owners {owners_against_renters(families) - 1:+.0%} against renters, and {owners_against_renters(families, tops) - 1:+.0%} with the bigger bills")
    common = most_common(families)
    print(f"  the {COMMON} most common numbers are {sum(share for share, _ in common):.0%} of them: " + ", ".join(f"${amount:,.0f} ({share:.0%})" for share, amount in common))

    w, sizes, carries = np.array([r["weight"] for r in S.SHOCKS]), np.array([[r[k] for k in S.KINDS] for r in S.SHOCKS]), np.array([r["carries_a_balance"] == 1 for r in S.SHOCKS])
    big = ((sizes == 4) | (sizes == BIG)).any(1)
    print("\nNeeding $2,000 for an unexpected expense in the next month, in percent:")
    for r in read("next_month.csv"):
        print(f"  {r['who']} ({int(r['answers']):,} answers): the middle {float(r['middle']):.0f}, a quarter at {float(r['quarter']):.0f} or less and a quarter at {float(r['three_quarters']):.0f} or more, the average {float(r['average']):.1f}. Says 50: {float(r['says_50']):.0%}")
    for who, among in (("everybody", np.ones_like(carries)), ("people who carry a balance", carries)):
        year = w[big & among].sum() / w[among].sum()
        print(f"  by our count, {who}: {year:.1%} had an unexpected cost of $2,000 or more in a year, which is {in_a_month(year):.1%} a month")


if __name__ == "__main__":
    main()
