"""How much of the money that stays in the bank is already spoken for?

safety.py leaves a month's income in the bank and never uses it, not even when a family comes up
short. Some of it is there for that month's bills. The rest could be used in a bad year. So this
takes the bills that the families told the Fed about, lets them use what's left once they're short,
and asks two things again. What does a dollar short have to cost before keeping all of the extra cash
beats paying the card? And what's it worth to ask a family about that cost, or about the bills?

Run: python experiments/spoken_for.py   (about a minute, needs numpy)
"""

import numpy as np

import in_dollars as D
import one_question as O
import safety as S
import short_prices as P

SPOKEN_FOR = ("all of it", "rent, loans and all other spending", "rent, loans and food", "none of it")
AT = (0.58, 1.13, S.PAYDAY)   # close to the studies' average, their highest figure, and a payday loan
MOST = (S.PAYDAY, 5.0)


def spoken_for(y):
    """Of the month's income that stays in the bank, the dollars that can't be used in a bad year, by family.
    Other spending is what the study of 182,000 households has for each dollar of income, and it has food in it."""
    loans, food = (np.array([f[k] for f in y.families]) for k in ("home_and_loans", "food"))
    needs = y.locked, loans + O.CAN_CUT * y.income / 12, loans + food, np.zeros_like(loans)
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


def which_to_ask(saved, shorts):
    """With each of these as likely as the next, and the studies' prices: what each family loses when the adviser knows
    neither the bills nor the price, and what each answer takes off that. An answer sorts the cases into groups, and the
    adviser goes by the average of the group."""
    prices, chance = O.belief()
    dollars = np.array([[p * short - saved for p in prices] for short in shorts])   # bills, price, amount, family
    weight = np.outer(np.full(len(shorts), 1 / len(shorts)), chance)
    best = (weight[..., None] * dollars.min(2)).sum((0, 1))
    bills, price = np.indices(weight.shape)
    above = prices[price] > O.NUMBER
    loses = lambda groups: sum(np.einsum("bp,bpaf->af", weight * (groups == g), dollars).min(0) for g in np.unique(groups)) - best
    nothing = loses(np.zeros_like(bills))
    return nothing, {"what the bills are": nothing - loses(bills),
                     "what the price is": nothing - loses(price),
                     "yes or no: do the bills take over half of it?": nothing - loses(1 * (bills < 2)),
                     "yes or no: is the price over 60 cents?": nothing - loses(1 * above),
                     "both of those": nothing - loses(2 * (bills < 2) + above)}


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
    nothing, worth = which_to_ask(saved, [short[name] for name in SPOKEN_FOR])
    print(f"\nWith each of the four as likely, knowing neither the bills nor the price loses {both(nothing)}. What an answer takes off that:")
    for name, x in worth.items():
        print(f"  {name}: {both(x)}")


if __name__ == "__main__":
    main()
