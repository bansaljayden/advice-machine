"""They keep the savings because a card might not be there when they need money. What does the adviser ask them, what does
it tell them, and what if they're right?

There are two worries in that. A lender might say no to a new card: evidence/if_they_asked.csv has what people guessed
and what they got when they asked. Or the bank takes the card away because they paid it: evidence/cut_off.csv has how
often that happened to people who paid one down, and to people who didn't. Then the made-up years run again with no card
at all, and with a card that's gone from the day they pay. evidence/reasons.csv says who was turned down for credit in
the past year, got less than they asked for, or didn't ask because they expected a no. NOTES.md (wwww and zzzz) has the
rules and what came after them.

The adviser asks ASK, says tell_them(), and asks once more. If it's still under 50, it does the sums with no card.

Run: python experiments/no_card.py     (needs numpy, a few seconds)
"""

import csv
import os

import numpy as np

import number_or_price as N
import safety as S
import spoken_for as F

EVIDENCE = os.path.join(S.ROOT, "evidence")
ASK = "If you asked for a new credit card this year, what's the chance they'd say yes, from 0 to 100?"
WHAT_STOPS = "What would stop you from using the card for it?"
HOW_LIKELY = "If you paid it, how likely do you think it is that they'd take the card away, from 0 to 100?"
HOW_SURE = {"said under 50%": (0, "gave it less than 50"), "said 50% to 79%": (50, "gave it 50 to 79"), "said 80% or more": (80, "gave it 80 or more")}
NO_CARD = dict(lose=1.0)     # the card is gone from the first day, so everything has to come out of the bank
AFTER_PAYING = "the four months after they paid"


def they_got(name):
    """The average guess of people who owe on a card, and how many of 100 got one when they asked."""
    with open(os.path.join(EVIDENCE, "if_they_asked.csv"), encoding="utf-8", newline="") as f:
        rows = {r["what"]: float(r["value"]) for r in csv.DictReader(f)
                if r["part"] == "after the results: asked for a new card" and r["who"] == "owes $1,000 or more, " + name}
    return round(100 * rows["the average guess"]), round(100 * rows["got all or part of it"])


def tell_them(guess):
    name = max((k for k in HOW_SURE if guess >= HOW_SURE[k][0]), key=lambda k: HOW_SURE[k][0])
    guessed, got = they_got(name)
    return (f"In a survey, people who owed on their cards were asked that too. The ones who {HOW_SURE[name][1]} said {guessed} on average. "
            f"When they asked for a card, {got} out of 100 got one. What would you say now?")


def after_paying(who="paid it down"):
    """Of 100 people, how many said within four months that a lender had closed an account or cut a limit: the ones who paid a card down ("owes nothing any more": all of it, "paid part of it"), and others who owed as much and didn't."""
    with open(os.path.join(EVIDENCE, "cut_off.csv"), encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["when"] == AFTER_PAYING and r["what"] == "something new: a closed account or a lower limit"]
    paid = next(r for r in rows if r["who"] == who)
    others = next(r for r in rows if r["who"] == "the others" and r["people"] == paid["people"])
    return round(100 * float(paid["value"])), round(100 * float(others["value"]))


def if_they_take_it(all_of_it):
    """What it says to someone who's afraid that the bank takes the card because they pay it. After that it asks HOW_LIKELY, and compares the answer with their own_line()."""
    paid, others = after_paying("owes nothing any more" if all_of_it else "paid part of it")
    return (f"In a survey, {paid} of 100 people who'd paid {'all' if all_of_it else 'part'} of their card said within four months that a lender had closed one of their accounts, of any kind, or cut a limit. "
            f"It was {others} of 100 for people who'd owed as much and didn't pay. It doesn't say what happens to a card that nobody uses for years.")


def might_be_turned_down(y):
    """Who was turned down in the past year, got less than they asked for, or didn't ask because they expected a no."""
    with open(os.path.join(EVIDENCE, "reasons.csv"), encoding="utf-8", newline="") as f:
        said = [r["might_be_turned_down"] == "1" for r in csv.DictReader(f)]     # the same families as safety_families.csv, in the same order
    at = {id(f): i for i, f in enumerate(S.FAMILIES)}
    return np.array([said[at[id(f)]] for f in y.families])


def what_paying_does(y, among):
    """The share of years they come up short if they keep it all and if they pay, and how many do better paying at each price of a dollar short."""
    cash, move = np.maximum(0, y.cash - F.spoken_for(y)[F.SPOKEN_FOR[1]]), y.most()
    years = [y.share(y.plan(m, cash=np.maximum(0, cash - m))[0], among) for m in (np.zeros_like(move), move)]
    return *years, *(y.share(N.price_says_pay(y, price), among) for price in (N.PRICE, N.BEFORE))


def how_much(y, among, price=N.PRICE):
    """Of 41 amounts from nothing to the most, how many do best with nothing, with some of it, and with the most."""
    costs = np.array([price * N.short(y, part * y.most()) - N.interest(y, part * y.most()) for part in np.linspace(0, 1, 41)])
    best = costs.argmin(0)
    return [y.share(which, among) for which in (best == 0, (best > 0) & (best < 40), best == 40)]


def if_paying_costs_it(y, gone, among, price=N.PRICE):
    """The card stays as it is if they keep the money. If they pay, there's a chance that it's gone from that day. How many still do better paying, for each chance from 0 to 100 in 100? gone: the same years with no card."""
    keep, move = np.zeros_like(y.extra), y.most()
    stays, goes = (N.interest(after, move) - N.interest(y, keep) - price * (N.short(after, move) - N.short(y, keep)) for after in (y, gone))
    return [y.share((1 - k / 100) * stays + k / 100 * goes > 1e-9, among) for k in range(101)]


def own_line(y, gone, price=N.PRICE):
    """For each family: how likely, of 100, it can be that paying costs them the card before keeping the money is as good. 0 if it's as good anyway, 100 if paying is better even then."""
    keep, move = np.zeros_like(y.extra), y.most()
    stays, goes = (N.interest(after, move) - N.interest(y, keep) - price * (N.short(after, move) - N.short(y, keep)) for after in (y, gone))
    return np.where(stays <= 1e-9, 0, np.where(goes > 0, 100, 100 * stays / np.maximum(stays - goes, 1e-9)))


def quarters(v, w):
    """The value that a quarter, half and three quarters of them are at or under."""
    order = np.argsort(v)
    return [float(v[order][np.searchsorted(np.cumsum(w[order]) / w.sum(), q)]) for q in (0.25, 0.5, 0.75)]


def up_to(better):
    """The highest chance at which at least half of them still do better paying."""
    return max((k for k, share in enumerate(better) if share >= 0.5), default=None)


def main():
    print(ASK)
    for guess in (10, 60, 90):
        print(f"  {guess}: {tell_them(guess)}")
    ways = {"with a card": S.Years(), "with no card at all": S.Years(**NO_CARD)}
    y = ways["with a card"]
    clears, says, no = y.extra >= y.owed, N.number_says_pay(y), might_be_turned_down(y)
    groups = {"could clear the card": clears, "would use all of their extra cash": ~clears, "could clear it, and their own number says pay": clears & says}
    print("\nTurned down in the past year, or didn't ask because they expected a no: " + ", ".join(f"{name} {y.share(no, g):.0%} of {g.sum()}" for name, g in groups.items()) + f", all of them {y.share(no):.0%} of {len(no)}")
    print("Everyone who carries a balance: {:.0%} of {}".format(*everyone()))
    print("\nShort years if they keep it and if they pay, and who does better paying at $1.13 and at $2.13 for a dollar short")
    for name, g in groups.items():
        for way, years in ways.items():
            print("  {}, {}: {:.1%} and {:.1%}, {:.0%} and {:.0%}".format(name, way, *what_paying_does(years, g)))
    print("\nWhat's best at $1.13 with no card at all: nothing, some of it, the most")
    for name, g in groups.items():
        print("  {}: {:.0%}, {:.0%}, {:.0%}".format(name, *how_much(ways["with no card at all"], g)))
    print("\nIf the bank takes the card because they paid. Of 100 people who paid one down it happened to {}, and to {} of the others. If they paid all of it: {} and {}".format(*after_paying(), *after_paying("owes nothing any more")))
    print(f"{WHAT_STOPS}\n  {if_they_take_it(True)}\n  {if_they_take_it(False)}\n  {HOW_LIKELY}")
    gone = ways["with no card at all"]
    for name, g in groups.items():
        better = if_paying_costs_it(y, gone, g)
        print("  {}: short in {:.1%} of years if they keep it and {:.1%} if they pay and it's gone. Better paying at $1.13 if it's certain {:.0%}, and at least half of them up to a chance of {} in 100".format(
            name, what_paying_does(y, g)[0], what_paying_does(gone, g)[1], better[-1], up_to(better)))
        print("    one family's own line, for a quarter, half and three quarters of them: {:.0f}, {:.0f}, {:.0f} in 100. Better paying at a chance of 1, 10, 25 and 50 in 100: {:.0%}, {:.0%}, {:.0%}, {:.0%}".format(
            *quarters(own_line(y, gone)[g], y.weight[g]), *(better[k] for k in (1, 10, 25, 50))))


def everyone():
    with open(os.path.join(EVIDENCE, "reasons.csv"), encoding="utf-8", newline="") as f:
        said = np.array([r["might_be_turned_down"] == "1" for r in csv.DictReader(f)])
    return np.average(said, weights=[f["weight"] for f in S.FAMILIES]), len(said)


if __name__ == "__main__":
    main()
