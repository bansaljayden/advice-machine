"""Two ways to tell a mistake: a family's own number, and the price of a dollar short. How often do they agree?

By its own number, paying is right if the family would still have what it says it needs for emergencies, with
this month's bills set aside. By the price, paying is right if it beats keeping the cash even when a dollar short
costs $1.13 on top of the dollar, the studies' highest main figure. Where the two disagree, this looks at whether
the family is saving for a big expense, which neither of them counts.

NOTES.md (cccc) has the rules, written before it ran.

Run: python experiments/number_or_price.py   (about 20 seconds, needs numpy)
"""

import csv
import os

import numpy as np

import how_sure as H
import in_dollars as D
import one_question as O
import safety as S
import short_prices as P
import spoken_for as F

PRICE = 1.13
BEFORE = 2.13   # that figure before it's adjusted for how people misjudge their own risk
GROUPS = ("both say pay", "only the price does", "only the number does", "neither does")


def saving_for(y):
    """What each family says it's saving for now, of the major expenses it expects in the next five to ten years. Empty if nothing."""
    with open(os.path.join(S.ROOT, "evidence", "card_families.csv"), encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))   # the same families as safety_families.csv, in the same order
    at = {id(f): i for i, f in enumerate(S.FAMILIES)}
    return np.array([rows[at[id(f)]]["saving_now_for"] for f in y.families])


def already_saved(y):
    """Answered "already saved for it", the third answer to the same question. saving_for only has the ones who said yes."""
    return np.array([f["saving_for_a_big_expense"] for f in y.families]) == 6


def spare(y):
    """What could go on the card with this month's bills and the family's own number still in the bank."""
    return np.minimum(y.most(), np.maximum(0, y.cash - F.spoken_for(y)[F.SPOKEN_FOR[1]] - y.says))


def number_says_pay(y):
    return y.cash - y.most() - F.spoken_for(y)[F.SPOKEN_FOR[1]] >= y.says


def price_says_pay(y, price=PRICE):
    """Moving all that can go beats keeping it all, when they use what this month's bills don't need."""
    return O.moving_wins(*(np.array([f(y, move) for move in (np.zeros_like(y.extra), y.most())]) for f in (interest, short)), price)


def interest(y, move):
    return y.plan(move)[2]


def short(y, move):
    return F.left(y.year_by_year(move)[0], y, F.spoken_for(y)[F.SPOKEN_FOR[1]]).mean(1)


def groups(y):
    number, price = number_says_pay(y), price_says_pay(y)
    return dict(zip(GROUPS, (number & price, ~number & price, number & ~price, ~number & ~price)))


def always_moves(y, saved, shorts, move):
    """What each family loses at the studies' prices when it moves this much whatever a dollar short costs it, against its best amount."""
    ours = interest(y, move), short(y, move)
    prices, chance = O.belief()
    return sum(c * (O.cost(ours[0], ours[1], p) - O.cost(saved, shorts, p).min(0)) for p, c in zip(prices, chance))


def goes_by_the_number(y, saved, shorts):
    """The same when it moves only what its number leaves."""
    return always_moves(y, saved, shorts, spare(y))


def in_its_own_words(y, i, saving=""):
    """What the adviser can say to a family that could clear the card, set this month's bills aside and still have its number.
    saving: another way to say what paying saves."""
    bills = F.spoken_for(y)[F.SPOKEN_FOR[1]]
    keep, pay, saves = H.what_paying_does(y, bills)
    before, after = (f"{100 * x[i]:.0f}" for x in (keep, pay))
    years = f"about {after} {'year' if after == '1' else 'years'} out of 100 either way" if before == after else f"{after} years out of 100 and not {before}"
    saving = saving or f"Paying saves you about ${saves[i]:,.0f} a year if you'd owe it all year."
    return (f"You have ${y.cash[i]:,.0f} in the bank and owe ${y.owed[i]:,.0f} at {y.rate[i]:.0%}. If you pay it off and set aside ${bills[i]:,.0f} for this month's bills, you still have "
            f"${y.cash[i] - y.owed[i] - bills[i]:,.0f}. You said you need ${y.says[i]:,.0f} for emergencies. "
            f"{saving} By our count, you'd come up short in {years}. Would you keep the cash or pay?")


def middle_family(y):
    """The middle one, by how often it would come up short after paying, of the ones who could clear the card and whose number says pay."""
    those = np.flatnonzero(D.kinds(y)[0] & number_says_pay(y))
    those = those[np.argsort(H.what_paying_does(y, F.spoken_for(y)[F.SPOKEN_FOR[1]])[1][those])]
    return those[np.searchsorted(np.cumsum(y.weight[those]), y.weight[those].sum() / 2)]


def main():
    y = S.Years()
    kinds, purpose = D.kinds(y), saving_for(y) != ""
    saved, shorts = P.amounts(y)[0], F.amounts(y, F.spoken_for(y)[F.SPOKEN_FOR[1]])
    both = lambda x, form="{:.0%}": " | ".join(form.format(y.share(np.asarray(x, float), kind)) for kind in kinds)
    print("Of the families in each kind: " + " | ".join(P.KINDS))
    for title, z in (("", y), (", with the bigger bills", S.Years(top=H.stretched()))):
        for name, group in groups(z).items():
            print(f"  {name}{title}: {both(group)} ({' and '.join(str((group & kind).sum()) for kind in kinds)} families)")
        print(f"  the price says pay at ${BEFORE}{title}: {both(price_says_pay(z, BEFORE))}")
    found = groups(y)
    print("\nSaving now for a big expense:", both(purpose))
    for name, group in found.items():
        print(f"  {name}: " + " | ".join(f"{y.share(purpose.astype(float), group & kind):.0%} of {(group & kind).sum()}" if (group & kind).any() else "nobody" for kind in kinds))
    mistake = found["both say pay"] & ~purpose
    ends = [S.drawn_again(mistake[kind].astype(float), y.weight[kind]) for kind in kinds]
    print("Both say pay, and they aren't saving for a big expense:", both(mistake), "; the families drawn again:", " | ".join(f"{low:.0%} to {high:.0%}" for low, high in ends))
    also, kept = mistake & ~already_saved(y), kinds[0]
    low, high = S.drawn_again(also[kept].astype(float), y.weight[kept])
    not_saving = np.array([f["saving_for_a_big_expense"] for f in y.families]) == 5
    print(f"  and haven't already saved for it (kkkk): {both(also)} ({(also & kept).sum()} of the first kind, {low:.0%} to {high:.0%}); {(also & kept & not_saving).sum()} of those expect one and aren't saving for it")
    has_use = purpose | already_saved(y)
    print("  saving or already saved for one: " + ", ".join(f"{name} {y.share(has_use.astype(float), group & kept):.0%}" for name, group in found.items() if (group & kept).any()))
    print("  one of them hears:", in_its_own_words(y, middle_family(y)))
    none, everything, part = (interest(y, move) for move in (np.zeros_like(y.extra), y.most(), spare(y)))
    print("\nOf the interest that moving all that can go saves, the part they could save without going under their number:",
          " | ".join(f"{y.share(part - none, kind) / y.share(everything - none, kind):.0%} of ${y.share(everything - none, kind):.0f} a year" for kind in kinds))
    print("Going by the number alone loses at the studies' prices, a year:", both(goes_by_the_number(y, saved, shorts), "${:.2f}"))
    prices, chance = O.belief()
    print("  no question:", both(O.on_average(saved, shorts, O.go_by(saved, shorts, (prices * chance).sum()), prices, chance), "${:.2f}"))
    print("  telling all of them to move all that can go:", both(always_moves(y, saved, shorts, y.most()), "${:.2f}"))


if __name__ == "__main__":
    main()
