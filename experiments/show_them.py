"""Should the adviser ask about a made-up trade and do the sums, or show the family what each choice does?

how_sure.py ends with an adviser that shows each choice in years out of 100 and in dollars, and lets the
family pick. The yes or no in one_question.py and the split in how_much.py ask about a trade instead, and
the adviser works out the amount from the answer. Here each family picks the amount that costs it least
among the ones it's shown, at its own price for a dollar short. This counts what it loses against its best
amount, how many choices it needs to see, and what's left when people misread the chances or when the
adviser's own count of bad years is wrong.

Run: python experiments/show_them.py   (about two and a half minutes, needs numpy)
"""

from itertools import combinations
from statistics import NormalDist

import numpy as np

import how_much as M
import how_sure as H
import in_dollars as D
import one_question as O
import safety as S
import short_prices as P
import spoken_for as F

MENUS = {"two amounts": 2, "three": 3, "five": 5}
MISREAD = (0.5, 2)
ERRORS = (0.1, 0.2, 0.3, 0.5, 0.7)
CURVES = {"losses": 0.69, "gains": 0.61}   # how people weighed chances in Tversky and Kahneman (1992), as a later tutorial quotes it


def evenly(n, amounts=S.STEPS):
    """Which of the amounts are shown, from nothing to all that can go."""
    return np.round(np.linspace(0, amounts - 1, n)).astype(int)


def picked(saved, short, menu, price, misread=1):
    """For each family, the amount it picks from the ones it's shown. misread: it takes what the choices do to the dollars
    short as this many times as big. menu: the amounts, the same for everyone or one column for each family."""
    menu = np.broadcast_to(np.reshape(menu, (len(menu), -1)), (len(menu), saved.shape[1]))
    n = np.arange(saved.shape[1])
    return menu[O.cost(saved, short, price * misread)[menu, n].argmin(0), n]


def from_a_menu(saved, short, menu, misread=1, real=None):
    """What each family loses on average at the studies' prices when it picks from a menu.
    real: the interest and the dollars short as they are, when what the family is shown is wrong."""
    prices, chance = O.belief()
    return sum(c * O.lost(*(real or (saved, short)), picked(saved, short, menu, p, misread), p) for p, c in zip(prices, chance))


def at_random(saved, short, menu):
    """The same when it picks any of them, each as likely."""
    prices, chance = O.belief()
    return sum(c * np.mean([O.lost(saved, short, np.full(saved.shape[1], a), p) for a in menu], 0) for p, c in zip(prices, chance))


def for_each_answer(saved, short):
    """The amounts the adviser moves after a yes and after a no to a dollar short costing more than 60 cents."""
    prices, chance = O.belief()
    return [O.go_by(saved, short, (prices * chance)[group].sum() / chance[group].sum()) for group in (prices > O.NUMBER, prices <= O.NUMBER)]


def yes_or_no(saved, short, real=None, times=1):
    """What each family loses with the yes or no. times: it answers as if a dollar short cost it this many times what it does."""
    prices, chance = O.belief()
    says, total = prices * times > O.NUMBER, 0
    for group, amount in zip((says, ~says), for_each_answer(saved, short)):
        if group.any():
            total = total + O.on_average(*(real or (saved, short)), amount, prices[group], chance[group])
    return total


def by_coin(saved, short):
    """What each family loses when it answers the yes or no by flipping a coin."""
    prices, chance = O.belief()
    return sum(c * np.mean([O.lost(saved, short, amount, p) for amount in for_each_answer(saved, short)], 0) for p, c in zip(prices, chance))


def weighs(chance, curve):
    """How much a chance counts in a choice, by the curve from those experiments. 1 would be the chance itself."""
    return chance ** curve / (chance ** curve + (1 - chance) ** curve) ** (1 / curve)


def as_felt(short, often, curve):
    """The dollars short a year as they count for a family that weighs its chance of coming up short by that curve."""
    return np.where(often > 0, short * weighs(often, curve) / np.where(often > 0, often, 1), 0)


def each_year(years, curve):
    """What each year counts for when they're ranked from the worst down and the curve goes on the chance of a year at least that bad.
    That's how the curve is meant when there's more than one size of loss. 1 counts them all the same."""
    return np.diff(weighs(np.arange(years + 1) / years, curve))


def felt_by_rank(y, curves):
    """as_felt with the curve on every year, and not only on the chance of coming up short: by curve, amount and family."""
    spoken, out = F.spoken_for(y)[F.SPOKEN_FOR[1]], []
    for share in np.linspace(0, 1, S.STEPS):
        gap = -np.sort(-F.left(y.year_by_year(share * y.most())[0], y, spoken), 1)
        out.append(np.array([each_year(gap.shape[1], curve) for curve in curves]) @ gap.T)
    return np.array(out).swapaxes(0, 1)


def no_question(saved, short, real=None):
    prices, chance = O.belief()
    return O.on_average(*(real or (saved, short)), O.go_by(saved, short, (prices * chance).sum()), prices, chance)


def best_three(saved, short):
    """For each family, the three amounts that lose it the least on average when it picks from them."""
    prices, chance = O.belief()
    threes = np.array(list(combinations(range(len(saved)), 3)))
    total = np.zeros((len(threes), saved.shape[1]))
    for p, c in zip(prices, chance):
        cost = O.cost(saved, short, p)
        total += c * np.minimum(np.minimum(cost[threes[:, 0]], cost[threes[:, 1]]), cost[threes[:, 2]])
    return threes[total.argmin(0)].T


def with_a_price_that_rises(costs, menu):
    """For the kinds of people whose cuts hurt more the deeper they go: what each family loses when it picks from the menu.
    costs: kind of person by amount by family."""
    return (costs[:, menu].min(1) - costs.min(1)).mean(0)


def as_a_clue(saved, short, felt, menu, thinks):
    """What each family loses when the adviser takes the pick as a clue to its price and does the sums itself.
    felt: the dollars short as the family weighs them. thinks: as the adviser thinks it does."""
    prices, chance = O.belief()
    picks, expected = (np.array([picked(saved, seen, menu, p) for p in prices]) for seen in (felt, thinks))
    total = 0
    for a in menu:
        same = chance[:, None] * (expected == a)
        price = np.where(same.any(0), (prices[:, None] * same).sum(0) / np.maximum(same.sum(0), 1e-12), (prices * chance).sum())
        amount = O.go_by(saved, short, price)
        total = total + sum(c * (pick == a) * O.lost(saved, short, amount, p) for p, c, pick in zip(prices, chance, picks))
    return total


def with_errors(spread, loses, steps=41):
    """What each family loses when it's off by a factor: right in the middle, and further off the bigger the spread.
    loses(times): the loss when it's off by that factor. spread: 0.2 is about a fifth either way, for two in three families."""
    at = np.array([NormalDist().inv_cdf((i + 0.5) / steps) for i in range(steps)])
    return np.mean([loses(times) for times in np.exp(spread * at)], 0)


def not_its_own_best(saved, short, felt, times=1):
    """With only "keep it all" and "move all that can go" to pick from: the chance that a family's pick isn't the better one at its own price."""
    prices, chance = O.belief()
    ends = np.array([0, len(saved) - 1])
    return sum(c * (picked(saved, felt, ends, p, times) != picked(saved, short, ends, p)) for p, c in zip(prices, chance))


def take_it_or_keep(saved, short, felt):
    """What each family loses when it answers the yes or no, sees what the advice does, and can take it or keep it all."""
    prices, chance = O.belief()
    total = 0
    for group, amount in zip((prices > O.NUMBER, prices <= O.NUMBER), for_each_answer(saved, short)):
        menu = np.array([np.zeros_like(amount), amount])
        total = total + sum(c * O.lost(saved, short, picked(saved, felt, menu, p), p) for p, c in zip(prices[group], chance[group]))
    return total


def years(y):
    """For each amount and family, when they use what this month's bills don't need: the interest saved, the dollars short a year,
    and the share of years they come up short."""
    spoken, out = F.spoken_for(y)[F.SPOKEN_FOR[1]], []
    for share in np.linspace(0, 1, S.STEPS):
        gap = F.left(y.year_by_year(share * y.most())[0], y, spoken)
        out.append((y.plan(share * y.most())[2], gap.mean(1), (gap > 0.5).mean(1)))
    return np.array(out).swapaxes(0, 1)


def main():
    y = S.Years()
    saved, short, often = years(y)
    kinds = D.kinds(y)
    dollars = lambda x: " | ".join(f"${y.share(x, kind):.2f}" for kind in kinds)
    print("What the average family loses a year against knowing its price: " + " | ".join(P.KINDS))
    nothing, asked = no_question(saved, short), yes_or_no(saved, short)
    print(f"  no question {dollars(nothing)}\n  the yes or no at ${O.NUMBER:.2f} {dollars(asked)}")
    for name, n in MENUS.items():
        print(f"  shown {name} {dollars(from_a_menu(saved, short, evenly(n)))}")
    three = best_three(saved, short)
    print(f"  shown three picked for it {dollars(from_a_menu(saved, short, three))}. In the middle they move " + " | ".join(", ".join(f"{D.middle(y, a / (S.STEPS - 1), kind):.0%}" for a in three) + " of what can go" for kind in kinds))

    print("\nIf they misread what each choice does to the dollars short:")
    for times in MISREAD:
        print(f"  as {times} times as big: " + "; ".join(f"shown {name} {dollars(from_a_menu(saved, short, evenly(n), times))}" for name, n in MENUS.items()) + f"; three picked for it {dollars(from_a_menu(saved, short, three, times))}")
    five = evenly(5)
    pick, toss = from_a_menu(saved, short, five), at_random(saved, short, five)
    level = [(y.share(asked, kind) - y.share(pick, kind)) / (y.share(toss, kind) - y.share(pick, kind)) for kind in kinds]
    print("  shown five, the share who can pick any of them at random before the yes or no does better: " + " | ".join(f"{x:.0%}" for x in level))

    print("\nIf the adviser's count is wrong, and both go by it:")
    two = list(H.years_added_up(2))[1]
    for name, other in (("the bills are as big as in the study", S.Years(top=H.stretched())), ("every year has the bad luck of two", two)):
        real = tuple(years(other)[:2])
        print(f"  {name}: no question {dollars(no_question(saved, short, real))}; the yes or no {dollars(yes_or_no(saved, short, real))}; "
              + "; ".join(f"shown {name} {dollars(from_a_menu(saved, short, evenly(n), real=real))}" for name, n in MENUS.items()))

    print("\nWith a price that rises, for the 15 kinds of people, that month's income never touched: the part of what knowing the person would be worth")
    costs = np.array([c for c, _ in O.when_cutting_hurts_more(y, saved, len(saved)).values()])
    worth = M.worth(y, saved)
    whole = worth["knowing the person"]
    part = lambda x: " | ".join(f"{y.share(x, kind) / y.share(whole, kind):.0%}" for kind in kinds)
    print(f"  the yes or no {part(worth['yes or no'])}; the split to $500 {part(worth[500])}; "
          + "; ".join(f"shown {name} {part(whole - with_a_price_that_rises(costs, evenly(n)))}" for name, n in MENUS.items()))

    print("\nAfter the results. If they weigh the chance of coming up short the way people did in Tversky and Kahneman's experiments:")
    answers = np.array(for_each_answer(saved, short))
    menus = {**{f"shown {name}": evenly(n) for name, n in MENUS.items()}, "shown the two amounts the adviser would move after a yes and after a no": answers}
    for name, curve in CURVES.items():
        felt = as_felt(short, often, curve)
        print(f"  the curve for {name}: " + "; ".join(f"{title} {dollars(from_a_menu(saved, felt, menu, real=(saved, short)))}" for title, menu in menus.items()))
        clue = [dollars(as_a_clue(saved, short, felt, five, thinks)) for thinks in (short, felt)]
        print(f"    shown five, and the adviser takes the pick as a clue and does the sums: {clue[0]} if it thinks they read the chances right, {clue[1]} if it knows the curve")
    print("  those two amounts, with the chances taken as they are, half and twice as big: " + ", ".join(dollars(from_a_menu(saved, short, answers, times)) for times in (1, *MISREAD)))
    print("  the yes or no, answered as if a dollar short cost half and twice what it does: " + ", ".join(dollars(yes_or_no(saved, short, times=times)) for times in MISREAD))
    print(f"  someone who flips a coin loses {dollars(by_coin(saved, short))} with the yes or no, and someone who picks any of the five amounts {dollars(at_random(saved, short, five))}")

    print("\nIf families are off by as much on the trade as on the chances:")
    for spread in ERRORS:
        ask, show = (with_errors(spread, loses) for loses in (lambda times: yes_or_no(saved, short, times=times), lambda times: from_a_menu(saved, short, five, times)))
        print(f"  a spread of {spread}: the yes or no {dollars(ask)}; shown five {dollars(show)}")
    print("If they see what each choice does and pick to keep it all or to move all that can go, the share whose pick isn't the better one at their own price:")
    felt = as_felt(short, often, CURVES["losses"])
    for name, x in {"with the curve for losses": not_its_own_best(saved, short, felt), "if they take the differences as twice as big": not_its_own_best(saved, short, short, 2)}.items():
        print(f"  {name}: " + " | ".join(f"{y.share(x, kind):.0%}" for kind in kinds))
    print(f"If they answer the yes or no, then see what the advice does with that curve and can take it or keep it all: {dollars(take_it_or_keep(saved, short, felt))}")
    print("What the family's own yes or no is worth a year before and after the advice, by its own bills:")
    for name, r in list(O.results(y, saved, short).items()):
        if name in ("studies", "people"):
            print(f"  prices as far apart as the {name}': {dollars(r['before'])} before; {dollars(r['after'])} after")

    print("\nAfter an outside check (kkkk): the same with the curve on every year, ranked from the worst down")
    for (name, _), felt in zip(CURVES.items(), felt_by_rank(y, CURVES.values())):
        clue = [dollars(as_a_clue(saved, short, felt, five, thinks)) for thinks in (short, felt)]
        print(f"  the curve for {name}: " + "; ".join(f"{title} {dollars(from_a_menu(saved, felt, menu, real=(saved, short)))}" for title, menu in menus.items()))
        print(f"    shown five and the pick taken as a clue: {clue[0]} if the adviser thinks they read the chances right, {clue[1]} if it knows the curve")
        print(f"    keep it all or move it all, the share whose pick isn't the better one: " + " | ".join(f"{y.share(not_its_own_best(saved, short, felt), kind):.0%}" for kind in kinds)
              + f"; the yes or no, then what the advice does, to take or to keep it all: {dollars(take_it_or_keep(saved, short, felt))}")


if __name__ == "__main__":
    main()
