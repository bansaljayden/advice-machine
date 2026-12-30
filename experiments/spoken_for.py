"""How much of the money that stays in the bank is already spoken for?

safety.py leaves a month's income in the bank and never uses it, not even when a family comes up
short. Some of it is there for that month's bills. The rest could be used in a bad year, and using
savings is the most common thing these families told the Fed they'd do. So this takes the bills they
told it about, lets them use what's left once they're short, and asks two things again. What does a
dollar short have to cost before keeping all of the extra cash beats paying the card? And what's it
worth to ask a family about that cost, or about the bills?

The survey also asks what each family needs in savings for emergencies. That gives a check with no price
for a dollar short in it: who could pay the card and still have what they say they need?

Run: python experiments/spoken_for.py   (about a minute, needs numpy)
"""

import numpy as np

import in_dollars as D
import one_question as O
import safety as S
import short_prices as P

SPOKEN_FOR = ("all of it", "rent, loans and all their other spending", "rent, loans and food", "none of it")
AT = (0.58, 1.13, S.PAYDAY)   # close to the studies' average, their highest figure, and a payday loan
MOST = (S.PAYDAY, 5.0)
CASES = 20
WOULD = {2: "use savings or investments", 5: "work more", 1: "borrow", 3: "put off paying bills", 4: "cut back"}   # the survey's codes
DID = {2: "used savings or investments", 1: "borrowed, and that includes using a card"}


def spoken_for(y):
    """Of the month's income that stays in the bank, the dollars that can't be used in a bad year, by family.
    Other spending is a twelfth of what they spent in a year on everything but rent and loans, so food and big purchases are in it."""
    loans, other, food = (np.array([f[k] for f in y.families]) for k in ("home_and_loans", "other_spending", "food"))
    needs = y.locked, loans + other, loans + food, np.zeros_like(loans)
    return {name: np.minimum(y.locked, need) for name, need in zip(SPOKEN_FOR, needs)}


def left(gap, y, spoken):
    """The dollars short that are left in each year when a family uses the rest of that month's income first."""
    return np.maximum(0, gap - (y.locked - spoken)[:, None])


def amounts(y, spoken):
    """The dollars short a year, for each amount from nothing to all that can go on the card, and each family."""
    return np.array([left(y.year_by_year(share * y.most())[0], y, spoken).mean(1) for share in np.linspace(0, 1, S.STEPS)])


def yes_or_no(y, saved, short):
    """What not knowing the price loses each family, and what the yes or no about 60 cents is worth to it."""
    prices, chance = O.belief()
    without = O.on_average(saved, short, O.go_by(saved, short, (prices * chance).sum()), prices, chance)
    return without, without - O.asked_people(saved, short, prices, chance, O.NUMBER)


def goes_by(saved, short, believed):
    """What each family loses when the adviser goes by the dollars short in `believed`, and the ones in `short` are right."""
    prices, chance = O.belief()
    return O.on_average(saved, short, O.go_by(saved, believed, (prices * chance).sum()), prices, chance)


def like_the_others(y, cases=CASES):
    """If a family's bills could take the same part of that month's income as anybody else's: the part in each of these cases,
    each as likely, and the dollars short a year in each, by amount and family."""
    has = y.locked > 0
    part, weight = spoken_for(y)[SPOKEN_FOR[1]][has] / y.locked[has], y.weight[has]
    order = np.argsort(part)
    at = np.cumsum(weight[order]) / weight.sum()
    parts = part[order][np.searchsorted(at, (np.arange(cases) + 0.5) / cases)]
    gaps = (y.year_by_year(share * y.most())[0] for share in np.linspace(0, 1, S.STEPS))
    short = np.array([[left(gap, y, p * y.locked).mean(1) for p in parts] for gap in gaps]).swapaxes(0, 1)
    return np.repeat(parts[:, None], len(y.locked), 1), short


def which_to_ask(saved, shorts, parts):
    """With each of these cases as likely as the next, and the studies' prices: what each family loses when the adviser knows
    neither the bills nor the price, and what each answer takes off that. parts: for each case and family, the part of that
    month's income that's for bills. An answer sorts the cases into groups, and the adviser goes by the average of the group."""
    prices, chance = O.belief()
    dollars = np.array([[p * short - saved for p in prices] for short in shorts])   # bills, price, amount, family
    weight = np.outer(np.full(len(shorts), 1 / len(shorts)), chance)[..., None] * np.ones(dollars.shape[-1])
    best = (weight * dollars.min(2)).sum((0, 1))
    bills, price, _ = np.indices(weight.shape)
    half, above = (np.asarray(parts) > 0.5)[:, None], prices[price] > O.NUMBER
    loses = lambda groups: sum(np.einsum("bpf,bpaf->af", weight * (groups == g), dollars).min(0) for g in np.unique(groups)) - best
    nothing = loses(np.zeros_like(bills))
    return nothing, {"what the bills are": nothing - loses(bills),
                     "what the price is": nothing - loses(price),
                     "yes or no: do the bills take over half of it?": nothing - loses(half * np.ones_like(bills)),
                     "yes or no: is the price over 60 cents?": nothing - loses(1 * above),
                     "both of those": nothing - loses(2 * half + above)}


def when_cutting_hurts_more(y, spoken, most):
    """With a price that rises to at most this much, for each of the 15 kinds of people: the share of each kind of family
    who do better moving all that can go than keeping it all."""
    ends = [(left(y.year_by_year(move)[0], y, spoken), y.plan(move)[2]) for move in (np.zeros_like(y.extra), y.most())]
    out = []
    for risk in O.RISK:
        for months in O.MONTHS:
            keep, move = (O.cutting(gap, (months * O.CAN_CUT * y.income / 12)[:, None], risk, most).mean(1) - saved for gap, saved in ends)
            out.append([y.share((move < keep).astype(float), kind) for kind in D.kinds(y)])
    return np.array(out)


def by_their_own_number(y):
    """Who could pay the card and still have what they told the survey they need for emergencies."""
    return {"pay all of it": y.cash - y.owed >= y.says,
            "pay all of it with a month's income on top": y.extra - y.owed >= y.says,
            "pay some of it": y.cash > y.says}


def with_the_bills_aside(y):
    """Who could pay the whole card and still have what they say they need, with the money for this month's bills on top."""
    return y.cash - y.owed - spoken_for(y)[SPOKEN_FOR[1]] >= y.says


def dealt_out(y, draws=2000, seed=4):
    """The same share for each kind of family when the numbers they gave are dealt out among them at random, so that nobody
    has their own. What's left of a difference between the kinds comes from how they're sorted."""
    rng, (first, second), says = np.random.default_rng(seed), D.kinds(y), y.says.copy()
    who, out = np.flatnonzero(first | second), []
    for _ in range(draws):
        says[who] = y.says[rng.permutation(who)]
        out.append([y.share((y.cash - y.owed >= says).astype(float), kind) for kind in (first, second)])
    return np.array(out)


def answers(y, column):
    """Each family's code in this column."""
    return np.array([f[column] for f in y.families]).astype(int)


def main():
    y = S.Years()
    saved, _ = P.amounts(y)
    spoken = spoken_for(y)
    short, kinds = {name: amounts(y, s) for name, s in spoken.items()}, D.kinds(y)
    both = lambda x, form="${:.2f}": " | ".join(form.format(y.share(x, kind)) for kind in kinds)
    print("How much of the month's income that stays is for bills, and can't be used in a bad year:", " | ".join(P.KINDS))
    for name in SPOKEN_FOR:
        at = O.break_even(saved, short[name])
        without, worth = yes_or_no(y, saved, short[name])
        part = " | ".join(f"{y.share(spoken[name] / np.maximum(y.locked, 1), kind & (y.locked > 0)):.0%}" for kind in kinds)
        print(f"\n{name}: {part} of it on average")
        print("  a dollar short has to cost, in the middle:", " | ".join(f"${D.middle(y, at, kind):.2f}" for kind in kinds))
        print("  do better moving all that can go:", "; ".join(f"at ${price:.2f} {both(O.moving_wins(saved, short[name], price).astype(float), '{:.0%}')}" for price in AT))
        for most in MOST:
            wins = when_cutting_hurts_more(y, spoken[name], most)
            print(f"  the same with a price that rises to at most ${most:.2f}: " + " | ".join(f"{w.min():.0%} to {w.max():.0%}, under half for {(w < 0.5).sum()} of {len(w)}" for w in wins.T))
        print(f"  not knowing the price loses {both(without)}, and the yes or no is worth {both(worth)}. After patience and leaving {both((1 - O.LEAVE) * worth - O.EFFORT)}")
        print("  an adviser who goes by this loses, when it's really", "; ".join(f"{true}: {both(goes_by(saved, short[true], short[name]))}" for true in SPOKEN_FOR))
    four = [short[name] for name in SPOKEN_FOR], [spoken[name] / np.maximum(y.locked, 1) for name in SPOKEN_FOR]
    parts, shorts = like_the_others(y)
    for case, (s, p) in {"With each of the four as likely": four, "With bills like any of the other families'": (shorts, parts)}.items():
        nothing, worth = which_to_ask(saved, s, p)
        print(f"\n{case}, knowing neither the bills nor the price loses {both(nothing)}. What an answer takes off that:")
        for name, x in worth.items():
            print(f"  {name}: {both(x)}")
    print("\nWho could do this and still have what they say they need for emergencies:")
    for name, can in by_their_own_number(y).items():
        print(f"  {name}: " + " | ".join(f"{y.share(can.astype(float), kind):.0%} ({can[kind].sum()} of {kind.sum()})" for kind in kinds))
    can = with_the_bills_aside(y)
    print("  pay all of it with this month's bills set aside: " + " | ".join(f"{y.share(can.astype(float), kind):.0%} ({can[kind].sum()} of {kind.sum()})" for kind in kinds))
    dealt = dealt_out(y)
    low, high = np.percentile(dealt[:, 0] - dealt[:, 1], [2.5, 97.5])
    print(f"  pay all of it, with the numbers dealt out among them at random: {dealt[:, 0].mean():.0%} | {dealt[:, 1].mean():.0%}, a gap of {(dealt[:, 0] - dealt[:, 1]).mean():.0%} ({low:.0%} to {high:.0%})")
    can = by_their_own_number(y)["pay all of it"]
    for name in SPOKEN_FOR[:2]:
        wins = O.moving_wins(saved, short[name], AT[1]).astype(float)
        print(f"  better off moving all that can go at ${AT[1]:.2f}, when bills take {name}: " + " | ".join(f"{y.share(wins, kind & can):.0%} of the ones who could pay all of it and {y.share(wins, kind & ~can):.0%} of the rest" for kind in kinds))
    print("\nEmergencies, illness, losing a job or having cash on hand is among their reasons for saving:", both(answers(y, "saves_for_a_rainy_day"), "{:.0%}"))
    overspent = answers(y, "in_an_emergency") == 0
    for title, column, asked, names in (("What they'd do in an emergency that left them unable to pay all their bills", "in_an_emergency", ~overspent, WOULD),
                                        ("What they did when they spent more than they made", "when_they_overspent", overspent, DID)):
        said = answers(y, column)
        print(f"{title}, of the {' | '.join(str((kind & asked).sum()) for kind in kinds)} who were asked:")
        for code, name in names.items():
            print(f"  {name}: " + " | ".join(f"{y.share((said == code).astype(float), kind & asked):.0%}" for kind in kinds))


if __name__ == "__main__":
    main()
