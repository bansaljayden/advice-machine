"""What moving it all, and keeping it all, costs a family in dollars a year, against its own best amount.

short_prices.py puts a price for each dollar short to every family and counts the families
for whom moving all that can go on the card is the best of the 40 amounts. A family outside
that count can still be a few dollars from it. This gives the dollars.

Run: python experiments/in_dollars.py   (about ten seconds, needs numpy)
"""

import numpy as np

import safety as S
import short_prices as P

PRICES = (0.15, 0.25, 0.35, 0.45, 0.60, 0.75, 1.00, S.PAYDAY)
ALL, NONE = -1, 0   # the last of the amounts moves all that can go, the first moves nothing


def cost(saved, parts, at):
    """For each amount and family: what the year's dollars short cost at these prices, less the interest saved."""
    return np.tensordot(parts, np.asarray(at, float), axes=([1], [0])) - saved


def lost(saved, parts, at, amount):
    """For each family: the dollars a year it loses with this amount, against the best of the amounts for it."""
    c = cost(saved, parts, at)
    return c[amount] - c.min(0)


def goes_by(saved, parts, price, real):
    """For each family: the dollars a year it loses by moving the best amount for one price when a dollar short costs another."""
    c = cost(saved, parts, real)
    return c[cost(saved, parts, price).argmin(0), np.arange(c.shape[1])] - c.min(0)


def kinds(y):
    """The two kinds of family, among the ones with something to move: could clear the card, and would use all of their extra cash."""
    clears, has = y.owed < y.extra, y.most() > 0
    return clears & has, ~clears & has


def middle(y, x, among):
    """The weighted middle of a figure over these families. Two middles can be two different families."""
    return S.middle(x[among], y.weight[among])


def at_a_price(y, saved, parts, at):
    """For each kind of family, the average and the middle of what's lost a year by moving all that can go, by keeping it all, and by
    whichever of the two is worse for the family, and then the share who lose less by keeping it all than by moving it all."""
    move, keep = lost(saved, parts, at, ALL), lost(saved, parts, at, NONE)
    return [(*((y.share(x, kind), middle(y, x, kind)) for x in (move, keep, np.maximum(move, keep))), y.share(keep < move - 1e-9, kind)) for kind in kinds(y)]


def the_same(y, saved, parts):
    """For each kind: the one price for each dollar short at which moving all that can go and keeping it all
    cost the average family the same."""
    short = parts.sum(1)
    return [y.share(saved[ALL] - saved[NONE], kind) / y.share(short[ALL] - short[NONE], kind) for kind in kinds(y)]


def most_to_lose(y, saved, parts, at, kind, n):
    """The n families of a kind who lose the most by keeping it all: their share of the weight, their share of all that's lost that
    way, and the middle amount that can go for them and for the rest."""
    keep, among = lost(saved, parts, at, NONE) * y.weight, np.flatnonzero(kind)
    top = np.zeros(len(kind), bool)
    top[among[np.argsort(-lost(saved, parts, at, NONE)[among], kind="stable")[:n]]] = True
    return y.weight[top].sum() / y.weight[kind].sum(), keep[top].sum() / keep[kind].sum(), middle(y, y.most(), top), middle(y, y.most(), kind & ~top)


def main():
    y = S.Years()
    saved, parts = P.amounts(y)
    usd = lambda x: f"${x:,.0f}"
    print("Dollars a year lost against the family's own best amount. The average family, and the middle of each figure")
    for i, kind in enumerate(P.KINDS):
        rows = []
        for price in PRICES:
            move, keep, worse, keeps = at_a_price(y, saved, parts, P.flat(price))[i]
            rows.append((f"${price:.2f}", [usd(x) for pair in (move, keep, worse) for x in pair] + [f"{keeps:.0%}"]))
        P.table(f"A dollar short costs ({kind})", ["Moves it all: average", "middle", "Keeps it all: average", "middle", "The worse of the two: average", "middle", "Lose less by keeping it all"], rows)
    same = the_same(y, saved, parts)
    print(f"\nMoving it all and keeping it all cost the average family the same at ${same[0]:.2f} a dollar ({P.KINDS[0]}) and ${same[1]:.2f} ({P.KINDS[1]})")
    print(f"\nWhat the average family loses a year by moving it all, and by keeping it all: {P.KINDS[0]} | {P.KINDS[1]}")
    both = lambda at: " | ".join(f"{usd(move)} and {usd(keep)}" for (move, _), (keep, _), _, _ in at_a_price(y, saved, parts, at))
    for k, (_, price, *_) in P.prices().items():
        print(f"  the assistants' price for {P.ANSWERS[k]}, ${price:.2f}: {both(P.flat(price))}")
    for times in (2, 3):
        print(f"  cutting back, from $0.25 at $1,000 to {times} times as much at $14,000 and flat after: {both(P.rising(0.25, times))}")
    print(f"\nMoving the best amount for one price when a dollar short costs another, the average family: {P.KINDS[0]} | {P.KINDS[1]}")
    for price in (0.25, 0.75):
        print(f"  goes by ${price:.2f}: " + ", ".join(f"at ${real:.2f} " + " | ".join(usd(y.share(goes_by(saved, parts, P.flat(price), P.flat(real)), kind)) for kind in kinds(y)) for real in PRICES))
    weight, loss, most, rest = most_to_lose(y, saved, parts, P.flat(0.75), kinds(y)[1], 13)
    print(f"\nAt $0.75, the 13 of the {kinds(y)[1].sum()} who'd use all of their extra cash and lose the most by keeping it: {weight:.1%} of the weight and {loss:.0%} of what's lost that way. {usd(most)} can go in the middle of them, and {usd(rest)} in the middle of the rest")


if __name__ == "__main__":
    main()
