"""How far off are people when they answer, and is asking still better than showing?

aaaa in NOTES.md compares asking a family about a made-up trade with showing it what each amount does to its
chances. Which is better depends on how far off people are on each, and there the errors were made up. Both have
been measured for other people: how much their answers wobble when they split an amount of money, and how they
weigh chances. This puts those in, for people who find each further dollar cut harder.

NOTES.md (hhhh) has the rules, written before it ran.

Run: python experiments/how_far_off.py   (about two minutes, needs numpy)
"""

from itertools import product
from statistics import NormalDist

import numpy as np

import how_much as M
import in_dollars as D
import one_question as O
import safety as S
import short_prices as P
import show_them as T
import spoken_for as F

ERRORS = {"the middle person": 0.08, "the middle person, allowing for the close fit": 0.14, "all but 1 in 20": 0.20, "all but 1 in 20, allowing for the close fit": 0.35}   # of the whole amount
STEP = 500
SHOWN = 5
FLATTER = (0.95, 0.9, 0.8)
STRICTER = (0.08 * (9 / 2) ** 0.5, 0.20 * (9 / 2) ** 0.5)   # nine answers for seven unknowns. The 1.7 in ERRORS is for the six that aren't the error itself
LEANS = (-0.5, -0.33, -0.2, -0.1, 0.1, 0.2, 0.33, 0.5)
BELOW = np.vectorize(NormalDist().cdf, otypes=[float])


def what_it_costs(y, spoken=None, steps=S.STEPS):
    """For each kind of person, amount and family: what being short costs it a year. And for each amount and family, the interest
    saved and the share of years that come up short. spoken: the part of a month's income that's for bills. Without it that income is never touched."""
    people = list(product(O.RISK, O.MONTHS))
    hurts, often = np.zeros((len(people), steps, len(y.income))), np.zeros((steps, len(y.income)))
    saved = np.array([y.plan(share * y.most())[2] for share in np.linspace(0, 1, steps)])
    for i, share in enumerate(np.linspace(0, 1, steps)):
        short = y.year_by_year(share * y.most())[0]
        if spoken is not None:
            short = F.left(short, y, spoken)
        often[i] = (short > 0.5).mean(1)
        for k, (risk, months) in enumerate(people):
            hurts[k, i] = O.cutting(short, (months * O.CAN_CUT * y.income / 12)[:, None], risk).mean(1)
    return hurts, saved, often


def says(plans, error):
    """The chance of each answer to the split, to the nearest $500, for each kind of person and family.
    error: the standard deviation of an answer around what the person would plan for, over the whole gap."""
    edges = np.arange(STEP / 2, M.GAP, STEP)[:, None, None]
    below = BELOW((edges - plans) / (error * M.GAP))
    return np.diff(np.concatenate([np.zeros((1, *plans.shape)), below, np.ones((1, *plans.shape))]), axis=0)


def knowing_what_it_says(costs, chance):
    """What each family loses against knowing the kind of person, when the adviser hears an answer and knows how likely each kind is to
    give it. costs: kind of person by amount by family. chance: answer by kind of person by family."""
    least, n, total = costs.min(1), np.arange(costs.shape[2]), np.zeros(costs.shape[2])
    for c in chance:
        amount = (costs * c[:, None]).sum(0).argmin(0)
        total += ((costs[:, amount, n] - least) * c).sum(0)
    return total / len(costs)


def felt_by_rank(y, spoken, curves, steps=S.STEPS):
    """what_it_costs for people who put the curve on every year, ranked from the worst down (show_them.each_year): by curve, kind of person, amount and family."""
    people = list(product(O.RISK, O.MONTHS))
    out = np.zeros((len(curves), len(people), steps, len(y.income)))
    for i, share in enumerate(np.linspace(0, 1, steps)):
        short = y.year_by_year(share * y.most())[0]
        short = -np.sort(-(short if spoken is None else F.left(short, y, spoken)), 1)
        family, rank = np.nonzero(short > 0)   # the other years cost nothing
        weights = [T.each_year(short.shape[1], curve)[rank] for curve in curves]
        for k, (risk, months) in enumerate(people):
            hurt = O.cutting(short[family, rank], (months * O.CAN_CUT * y.income / 12)[family], risk)
            out[:, k, i] = [np.bincount(family, w * hurt, minlength=len(y.income)) for w in weights]
    return out


def choose(felt, saved, menu):
    """The amount each kind of person picks from the menu, by what coming up short counts for to it.
    menu: the amounts, the same for every family or a column for each."""
    n, menu = np.arange(saved.shape[1]), np.asarray(menu)
    menu = np.repeat(menu[:, None], len(n), 1) if menu.ndim == 1 else menu
    return menu[(felt - saved)[:, menu, n].argmin(1), n]


def picks(hurts, saved, often, menu, curve=1.0):
    """The same when it puts the curve on one chance only, the chance of coming up short at all."""
    return choose(hurts * np.where(often > 0, T.weighs(often, curve) / np.where(often > 0, often, 1), 0), saved, menu)


def loses(costs, amount):
    """What each family loses against knowing the kind of person, when each kind moves this amount. amount: kind of person by family."""
    kind, n = np.arange(len(costs))[:, None], np.arange(costs.shape[2])
    return (costs[kind, amount, n] - costs.min(1)).mean(0)


def wrong_about_it(costs, picked, expected):
    """What each family loses when the adviser takes the pick as a clue but expects the wrong picks. It goes by the kinds of people it expects
    to pick that, or by everyone if it expects nobody to. picked, expected: the amount, by kind of person and family."""
    n, least, total = np.arange(costs.shape[2]), costs.min(1), np.zeros(costs.shape[2])
    for k, pick in enumerate(picked):
        same = expected == pick
        same = np.where(same.any(0), same, True)
        amount = (costs * same[:, None]).sum(0).argmin(0)
        total += costs[k, amount, n] - least[k]
    return total / len(costs)


def after_each_answer(costs, plans):
    """The amounts the adviser would move after each answer to the split, nobody off. If no kind of person gives an answer, the best amount for everyone."""
    answers, n = np.round(plans / STEP), range(costs.shape[2])
    pick = lambda a, f: costs[answers[:, f] == a, :, f] if (answers[:, f] == a).any() else costs[:, :, f]
    return np.array([[pick(a, f).sum(0).argmin() for f in n] for a in range(M.GAP // STEP + 1)])


def leaning(costs, plans, lean, error, thinks):
    """What each family loses when everybody plans for this much more of the gap than they'd want, on top of the error, and the adviser doesn't know.
    thinks: the error it goes by."""
    least, n, total = costs.min(1), np.arange(costs.shape[2]), np.zeros(costs.shape[2])
    for real, expected in zip(says(plans + lean * M.GAP, error), says(plans, thinks)):
        amount = (costs * expected[:, None]).sum(0).argmin(0)
        total += ((costs[:, amount, n] - least) * real).sum(0)
    return total / len(costs)


def compared(y, spoken=None, counted=None):
    """What each family loses a year against knowing the kind of person, with each way to find out. counted: what_it_costs, if it's been worked out already."""
    hurts, saved, often = counted or what_it_costs(y, spoken)
    costs, plans, menu = hurts - saved, M.plans_for(y), T.evenly(SHOWN)
    nobody = np.zeros(plans.shape, int)
    out = {"no question": M.knowing_the_answer(costs, nobody), "the split, nobody off": M.knowing_the_answer(costs, np.round(plans / STEP))}
    for name, error in ERRORS.items():
        out[f"the split, off like {name} ({error:.0%})"] = knowing_what_it_says(costs, says(plans, error))
    out["shown five, the chances read as they are"] = loses(costs, picks(hurts, saved, often, menu))
    for name, curve in T.CURVES.items():
        chosen = picks(hurts, saved, often, menu, curve)
        out[f"shown five, the curve for {name}"] = loses(costs, chosen)
        out[f"shown five, the curve for {name}, and the adviser takes the pick as a clue"] = M.knowing_the_answer(costs, chosen)
    return out


def after_the_results(y, counted):
    """Not in the rules: showing only amounts that make sense for the family, how flat the curve has to be, and answers that all lean one way."""
    hurts, saved, often = counted
    costs, plans, kinds = hurts - saved, M.plans_for(y), D.kinds(y)
    whole = M.knowing_the_answer(costs, np.zeros(plans.shape))
    part = lambda x: " | ".join(f"{1 - y.share(x, kind) / y.share(whole, kind):.0%}" for kind in kinds)
    menu = after_each_answer(costs, plans)
    print("\nNot in the rules, this month's bills set aside: the part of what knowing the person would be worth")
    print("  shown only the amounts the adviser would move after each answer to the split, by how flat the curve is (1 is no curve): "
          + "; ".join(f"{curve} {part(loses(costs, picks(hurts, saved, often, menu, curve)))}" for curve in (1, *FLATTER, *T.CURVES.values())))
    print("  the split off by 14%, when everybody also leans the same way and the adviser doesn't know: " + "; ".join(f"{lean:+.0%} {part(leaning(costs, plans, lean, 0.14, 0.14))}" for lean in LEANS))
    print(f"  the split off by 35% when the adviser thinks it's 14%: {part(leaning(costs, plans, 0, 0.35, 0.14))}")


def after_the_check(y, spoken, counted, never):
    """kkkk: the curve on every year, a stricter correction for the close fit, and what the parts come to in dollars.
    counted: what_it_costs with this month's bills set aside. never: the same with a month's income never touched."""
    hurts, saved, _ = counted
    costs, plans, kinds = hurts - saved, M.plans_for(y), D.kinds(y)
    whole = M.knowing_the_answer(costs, np.zeros(plans.shape))
    part = lambda x: " | ".join(f"{1 - y.share(x, kind) / y.share(whole, kind):.0%}" for kind in kinds)
    menus = {"five amounts": T.evenly(SHOWN), "the amounts that make sense": after_each_answer(costs, plans)}
    curves = (*FLATTER, *T.CURVES.values())
    print("\nAfter an outside check (kkkk), this month's bills set aside: the same parts with the curve on every year, ranked from the worst down")
    chosen = {1.0: {name: choose(hurts, saved, menu) for name, menu in menus.items()}}
    for curve, felt in zip(curves, felt_by_rank(y, spoken, curves)):
        chosen[curve] = {name: choose(felt, saved, menu) for name, menu in menus.items()}
        print(f"  {curve}: " + "; ".join(f"{name} {part(loses(costs, x))} when the adviser does what they pick, {part(M.knowing_the_answer(costs, x))} as a clue" for name, x in chosen[curve].items()))
    real = T.CURVES["losses"]
    for name in menus:
        print(f"  {name} as a clue, for people at {real}, when the adviser thinks it's: " + "; ".join(f"{thinks} {part(wrong_about_it(costs, chosen[real][name], chosen[thinks][name]))}" for thinks in (1.0, 0.8, real, T.CURVES["gains"])))
    print("  the split, with the close fit corrected for seven unknowns and not six: " + "; ".join(f"off by {error:.0%} {part(knowing_what_it_says(costs, says(plans, error)))}" for error in STRICTER))
    felt, menu = felt_by_rank(y, None, (real,))[0], menus["five amounts"]
    untouched = never[0] - never[1]
    print(f"  with a month's income never touched, five amounts at {real}: " + "; ".join(f"{name} " + " | ".join(f"{1 - y.share(x, kind) / y.share(M.knowing_the_answer(untouched, np.zeros(plans.shape)), kind):.0%}" for kind in kinds)
          for name, x in (("done as picked", loses(untouched, choose(felt, saved, menu))), ("as a clue", M.knowing_the_answer(untouched, choose(felt, saved, menu))))))
    split = knowing_what_it_says(costs, says(plans, 0.14))
    print("  the split off by 14% is worth this many dollars a year: " + " | ".join(f"${y.share(whole, kind) - y.share(split, kind):.2f}" for kind in kinds))


def main():
    y = S.Years()
    kinds, spoken = D.kinds(y), F.spoken_for(y)[F.SPOKEN_FOR[1]]
    bills, never = what_it_costs(y, spoken), what_it_costs(y)
    for title, counted in (("With this month's bills set aside and the rest there to use", bills), ("\nWith a month's income never touched", never)):
        found = compared(y, counted=counted)
        whole = [y.share(found["no question"], kind) for kind in kinds]
        print(f"{title}: the average loss a year, and the part of what knowing the person would be worth: " + " | ".join(P.KINDS))
        for name, x in found.items():
            print(f"  {name}: " + " | ".join(f"${y.share(x, kind):.2f}, {1 - y.share(x, kind) / all_of_it:.0%}" for kind, all_of_it in zip(kinds, whole)))
    after_the_results(y, bills)
    after_the_check(y, spoken, bills, never)


if __name__ == "__main__":
    main()
