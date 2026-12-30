"""A card that was paid from savings can fill up again. What does paying still save then, and when is it the wrong advice?

evidence/comeback.py found that about a third of what people pay off is back a year later, that for 1 in 5
nearly all of it is, and that their savings mostly don't come back with it. This puts that in safety.py's
made-up years. It compares keeping the cash, paying the card, and paying it with a lower limit, so that it
can't fill up again. Then it works out what it's worth to ask what happened the last time.

NOTES.md (nnnn) has the rules, written before it ran. What was looked at after the results is in
after_the_results().

Run: python experiments/fills_up_again.py   (about 40 seconds, needs numpy)
"""

import copy

import numpy as np

import in_dollars as D
import number_or_price as N
import safety as S
import short_prices as P
import spoken_for as F

LEFT = {"the card stays paid": 1.0, "65% is left after a year": 0.65, "40% is left": 0.40}
WAYS = {"built back": True, "not built back": False}
YEARS, QUARTERS = 3, 4
PRICE, HIGHER, USUAL = 1.13, 2.13, 0.58     # the studies' highest main figure for a dollar short, that before it's adjusted, and about their average
ROOM = (0, 500, 1000, 2000, 5000)     # what can go on the card after paying, with a lower limit
STAYS, HALF, RIGHT_BACK = 1.0, 0.5, 0.25 ** 3     # the last one: three quarters is back after four months
KINDS = {"stays down": (0.71, STAYS), "half back": (0.09, HALF), "right back": (0.20, RIGHT_BACK)}
BUILDS = 0.36                         # of the last two, the share who build the savings back
WRONG = 0.2
BEFORE, THERE = (99, 0.166), (75, 0.240)     # evidence/comeback.csv, the rules for oooo: families, and how many have three quarters back


def bills(y):
    return F.spoken_for(y)[F.SPOKEN_FOR[1]]


def times(years=YEARS):
    """The middles of the quarters, by year."""
    return (np.arange(years * QUARTERS) + 0.5).reshape(years, QUARTERS) / QUARTERS


def state(y, aside, gone, off):
    """The chance of a short year, the dollars short, and the interest saved, with this much less in the bank and this much less owed."""
    short, on_card, _ = y.year_by_year(off, cash=np.maximum(0, y.cash - aside - gone))
    return np.array([(short > 0.5).mean(1), short.mean(1), y.rate * (off - on_card.mean(1) / 2) - y.savings * gone])


def keep(y, aside, years=YEARS):
    none = np.zeros_like(y.owed)
    return np.repeat(state(y, aside, none, none)[:, None], years, 1)


def pay(y, aside, left, built, room=None, years=YEARS):
    """The same for each year after paying all that can go: measure, year, family. left: the share still off the card after one year.
    built: a dollar back on the card is a dollar back in the bank. room: the most that can go on the card after that."""
    paid = y.most()
    if room is not None:
        y = copy.copy(y)
        y.limit = np.minimum(y.limit, y.owed - paid + room)
    out = []
    for year in times(years):
        each = []
        for t in year:
            back = paid * (1 - left ** t)
            if room is not None:
                back = np.minimum(back, room)
            each.append(state(y, aside, paid - back if built else paid, paid - back))
            if np.all(left == 1):
                break
        out.append(np.mean(each, axis=0))
    return np.array(out).swapaxes(0, 1)


def cost(plan, price=PRICE):
    """Dollars over all the years: what being short costs, less the interest saved."""
    return (price * plan[1] - plan[2]).sum(0)


def better(y, aside, left, built, price=PRICE, years=YEARS):
    """The families who do better paying than keeping it all."""
    return cost(pay(y, aside, left, built, years=years), price) < cost(keep(y, aside, years), price)


def has_to_be_left(y, aside, price=PRICE, steps=8):
    """For each family, the least that has to be left after a year before paying beats keeping, with no savings built back.
    2 if it never does, and 0 if it does even when all of it comes straight back. It halves the range each time."""
    kept = cost(keep(y, aside), price)
    wins = lambda left: cost(pay(y, aside, left, False), price) < kept
    low, high = np.zeros(len(kept)), np.ones(len(kept))
    never, always = ~wins(high), wins(low)
    for _ in range(steps):
        middle = (low + high) / 2
        right = wins(middle)
        low, high = np.where(right, low, middle), np.where(right, middle, high)
    return np.where(never, 2, np.where(always, 0, high))


def advice(y, aside, price=PRICE):
    """What each piece of advice costs each kind of person over the three years: kind, builds the savings back or not, advice, family.
    The advice is keeping it all, paying, and paying with each lower limit."""
    kept = cost(keep(y, aside), price)
    return np.array([[[kept, *(cost(pay(y, aside, left, built, room), price) for room in (None, *ROOM))] for built in WAYS.values()]
                     for _, left in KINDS.values()])


def shares():
    """How common each kind of person is, by whether they build the savings back."""
    return np.array([[share * BUILDS, share * (1 - BUILDS)] for share, _ in KINDS.values()])


def asking(table, wrong=0.0, both=False):
    """What not knowing the kind loses each family a year, and what an answer takes off that. wrong: the chance that the answer is one
    of the other kinds. The adviser knows how often that is. both: the answer also says if they built the savings back."""
    how_common = shares()
    if both:
        table, how_common = table.reshape(-1, 1, *table.shape[2:]), how_common.reshape(-1, 1)
    kinds = len(table)
    each, chance = np.einsum("kb,kbaf->kaf", how_common, table), how_common.sum(1)
    one = each.sum(0).min(0)
    known = np.einsum("kb,kbf->f", how_common, np.repeat(np.min(np.einsum("kb,kbaf->kaf", how_common / chance[:, None], table), 1)[:, None], table.shape[1], 1))
    says = np.full((kinds, kinds), wrong / (kinds - 1)) + np.eye(kinds) * (1 - wrong - wrong / (kinds - 1))
    told = np.einsum("sk,kaf->saf", says, each).min(1).sum(0)
    return (one - known) / YEARS, (one - told) / YEARS


def if_it_tells(table, answers):
    """What an answer is worth a year when it only moves the chance that the card comes right back. answers: how many give each one, and
    that chance for them. The other two kinds keep their shares of the rest."""
    how_common = shares()
    each = np.einsum("kb,kbaf->kaf", how_common, table) / how_common.sum(1)[:, None, None]
    says = np.array([n for n, _ in answers], float) / sum(n for n, _ in answers)
    rest = how_common.sum(1)[:2] / how_common.sum(1)[:2].sum()
    costs = [np.einsum("k,kaf->af", [*(1 - back) * rest, back], each) for _, back in answers]
    return (sum(p * c for p, c in zip(says, costs)).min(0) - sum(p * c.min(0) for p, c in zip(says, costs))) / YEARS


def what_they_hear(y, i):
    """in_its_own_words with what paying saves in the first year, if the card stays paid and if it comes right back."""
    aside = bills(y)
    stays, back = ((pay(y, aside, left, True, years=1)[2, 0] - keep(y, aside, 1)[2, 0])[i] for left in (STAYS, RIGHT_BACK))
    return N.in_its_own_words(y, i, f"Paying saves you about ${round(stays, -1):,.0f} over the next year if the card stays paid, and about ${round(back, -1):,.0f} if it fills right back up.")


def best_of(table):
    """The cheapest of keep, pay, and pay with a lower limit, for each family: 0, 1 or 2."""
    return np.array([table[0], table[1], table[2:].min(0)]).argmin(0)


def after_the_results(y, groups, row, kept, table):
    aside = bills(y)
    print("\nAfter the results")
    for way, built in WAYS.items():
        for name, left in LEFT.items():
            if left < 1 or built:
                plan = pay(y, aside, left, built)
                print(f"  do better paying at ${USUAL}, {name}" + ("" if left == 1 else f", {way}") + ":", row(cost(plan, USUAL) < cost(kept, USUAL), "{:.0%}"))
    for name, left in (("half back", HALF), ("right back", RIGHT_BACK)):
        print(f"  the first year's interest saved, {name}, built back:", row(pay(y, aside, left, True)[2, 0] - kept[2, 0], "${:,.0f}"))
    print("  asking about last time, if the answer tells no more than two Decembers do:", row(if_it_tells(table, (BEFORE, THERE)), "${:.2f}"))
    print("  if it tells exactly who comes right back:", row(if_it_tells(table, ((80, 0.0), (20, 1.0))), "${:.2f}"))
    print("  what one family hears:", what_they_hear(y, N.middle_family(y)))


def main():
    y = S.Years()
    aside, kinds = bills(y), D.kinds(y)
    enough = kinds[0] & N.number_says_pay(y)
    groups = {P.KINDS[0]: kinds[0], P.KINDS[1]: kinds[1], "could clear the card and still have their number": enough}
    row = lambda x, form: " | ".join(form.format(y.share(np.asarray(x, float), g)) for g in groups.values())
    kept = keep(y, aside)
    print("Each row: " + " | ".join(f"{name} ({g.sum()})" for name, g in groups.items()))
    print(f"\nKeeping it all, a year: short in {row(kept[0, 0], '{:.1%}')} of years, by {row(kept[1, 0], '${:,.0f}')}")
    for way, built in WAYS.items():
        for name, left in LEFT.items():
            if left == 1 and not built:
                continue
            plan = pay(y, aside, left, built)
            print(f"\n{name}" + ("" if left == 1 else f", {way}"))
            for year in range(YEARS):
                saves = plan[2, year] - kept[2, year]
                print(f"  year {year + 1}: saves {row(saves, '${:,.0f}')} (in the middle {' | '.join(f'${D.middle(y, saves, g):,.0f}' for g in groups.values())}); short in {row(plan[0, year], '{:.1%}')}, by {row(plan[1, year], '${:,.0f}')}")
            print(f"  over three years: saves {row((plan[2] - kept[2]).sum(0), '${:,.0f}')}")
            for price in (PRICE, HIGHER):
                print(f"  do better paying at ${price}: {row(cost(plan, price) < cost(kept, price), '{:.1%}')}")
    least = has_to_be_left(y, aside)
    print("\nNot built back: what has to be left after a year before paying is right, in the middle:", " | ".join(f"{D.middle(y, least, g):.0%}" for g in groups.values()))
    print("  never right:", row(least > 1, "{:.1%}"), "; right with only 2% left:", row(least <= 0.02, "{:.1%}"))
    table = advice(y, aside)
    print("\nBest at $1.13 over three years: keep it all, pay, pay with a lower limit")
    for k, name in enumerate(KINDS):
        for b, way in enumerate(WAYS):
            if name == "stays down" and b:
                continue
            best = best_of(table[k, b])
            print(f"  {name}" + ("" if name == "stays down" else f", {way}") + ": " + " || ".join(" ".join(f"{y.share((best == i).astype(float), g):.0%}" for i in range(3)) for g in groups.values()))
            print("    a year, against keeping it all: pay", row((table[k, b, 0] - table[k, b, 1]) / YEARS, "${:,.0f}"), "; with the best lower limit", row((table[k, b, 0] - table[k, b, 2:].min(0)) / YEARS, "${:,.0f}"))
    for name, both in (("which of the three they are", False), ("that, and if they built the savings back", True)):
        for wrong in (0.0, WRONG):
            unknown, worth = asking(table, wrong, both)
            print(f"\nKnowing {name} is worth {row(unknown, '${:,.2f}')} a year; the answer with {wrong:.0%} wrong {row(worth, '${:,.2f}')}")
    mix = np.einsum("kb,kbaf->af", shares(), table)
    print("\nOne piece of advice for the mix, best: " + " || ".join(" ".join(f"{y.share((best_of(mix) == i).astype(float), g):.0%}" for i in range(3)) for g in groups.values()))
    print("  a year, against keeping it all: pay", row((mix[0] - mix[1]) / YEARS, "${:,.0f}"), "; with the best lower limit", row((mix[0] - mix[2:].min(0)) / YEARS, "${:,.0f}"))
    print("  the room that's best, if they pay with a lower limit:", " || ".join(" ".join(f"${room:,}: {y.share((mix[2:].argmin(0) == i).astype(float), g):.0%}" for i, room in enumerate(ROOM)) for g in groups.values()))
    after_the_results(y, groups, row, kept, table)


if __name__ == "__main__":
    main()
