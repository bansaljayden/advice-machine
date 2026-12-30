"""Should the adviser ask about a made-up trade and do the sums, or show the family what each choice does?

how_sure.py ends with an adviser that shows each choice in years out of 100 and in dollars, and lets the
family pick. The yes or no in one_question.py and the split in how_much.py ask about a trade instead, and
the adviser works out the amount from the answer. Here each family picks the amount that costs it least
among the ones it's shown, at its own price for a dollar short. This counts what it loses against its best
amount, how many choices it needs to see, and what's left when people misread the chances or when the
adviser's own count of bad years is wrong.

Run: python experiments/show_them.py   (about a minute, needs numpy)
"""

from itertools import combinations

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


def weighs(chance, curve):
    """How much a chance counts in a choice, by the curve from those experiments. 1 would be the chance itself."""
    return chance ** curve / (chance ** curve + (1 - chance) ** curve) ** (1 / curve)


def as_felt(short, often, curve):
    """The dollars short a year as they count for a family that weighs its chance of coming up short by that curve."""
    return np.where(often > 0, short * weighs(often, curve) / np.where(often > 0, often, 1), 0)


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


if __name__ == "__main__":
    main()
