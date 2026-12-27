"""What if people don't do the hard fixes?

A new card, a debt plan and the three-year amount take an application or years of
effort. This plans the adviser from real_families.py again (chat only) with how
often each of those gets done in published studies (NOTES.md has the sources),
lets it name a backup for when the first fix falls through, and shows what it's
worth if more people finish.

Someone who doesn't do a hard fix still does the easy extra sentence about new
purchases, if the advice came with one.

Run: python experiments/follow_through.py     (about three minutes, needs numpy)
"""

import numpy as np

import real_families as R
from mistakes import EFFORT
from talk import WITH_ALSO

PUBLISHED = {"lower_rate": .87, "counselor": .14, "three_year": .14}
WORST = dict.fromkeys(PUBLISHED, .14)
COLUMN = {a: k for k, a in enumerate(R.NAMES)}


def dropped(*fixes):
    """What a family loses if it starts on these and finishes none of them."""
    still = R.LOSS[:, COLUMN["separate"]] if set(fixes) & set(WITH_ALSO) else R.LOSS[:, COLUMN["nothing"]] + EFFORT
    return still + EFFORT * (len(fixes) - 1)


def followed(rates):
    """The loss table when each hard fix gets done only this often."""
    out = R.LOSS.copy()
    for a, rate in rates.items():
        out[:, COLUMN[a]] = rate * R.LOSS[:, COLUMN[a]] + (1 - rate) * dropped(a)
    return out


def with_backup(rates, again):
    """The same table plus a column for every hard fix with a backup. `again`:
    how often the backup gets done, compared with the same fix tried first."""
    table, names = followed(rates), list(R.NAMES)
    extra = []
    for a, rate in rates.items():
        for b in R.NAMES:
            if b not in (a, "nothing"):
                second = again * rates.get(b, 1)
                then = second * (R.LOSS[:, COLUMN[b]] + EFFORT) + (1 - second) * dropped(a, b)
                extra.append(rate * R.LOSS[:, COLUMN[a]] + (1 - rate) * then)
                names.append(f"{a}, then {b}")
    return np.column_stack([table, *extra]), names


def advised(loss, plan=None):
    """Every family's talk, by an adviser built without its tenth that plans with
    the table `plan`. Returns the average loss, and the talks."""
    talks = {}
    for g in range(R.GROUPS):
        talks.update(R.chat(np.flatnonzero(R.GROUP != g), np.flatnonzero(R.GROUP == g), loss if plan is None else plan)[0])
    return R.average(talks, loss), talks


def ends(talks, names):
    share = {}
    for i, talk in talks.items():
        share[names[talk[-1][2]]] = share.get(names[talk[-1][2]], 0) + R.WEIGHT[i]
    return ", ".join(f"{k} {v:.0%}" for k, v in sorted(share.items(), key=lambda x: -x[1])[:8])


def main():
    ten = R.ten_people()
    print("| How often hard fixes get done | No adviser | Ten-person adviser | The path as it is | Planned for these rates | Knows everything |\n|---|" + "---:|" * 5)
    for name, rates in (("Always", {}), ("Published", PUBLISHED), ("14% for all three", WORST)):
        loss = followed(rates)
        none, floor = R.ends(loss)
        print(f"| {name} | " + " | ".join(f"${x:,.0f}" for x in (none, R.average(ten, loss), advised(loss, R.LOSS)[0], advised(loss)[0], floor)) + " |")

    base, _ = advised(followed(PUBLISHED))
    print(f"\nWith a backup, at the published rates (without one: ${base:,.0f})")
    for again in (1, .5, .25):
        loss, names = with_backup(PUBLISHED, again)
        value, talks = advised(loss)
        print(f"  gets done {again:.0%} as often as usual: ${value:,.0f} ({1 - value / base:.0%} less). Knows everything: ${R.ends(loss)[1]:,.0f}. Ends: {ends(talks, names)}")

    print("\n10 more people in 100 finish:")
    for a in PUBLISHED:
        value, _ = advised(followed({**PUBLISHED, a: PUBLISHED[a] + .1}))
        print(f"  {a}: ${value:,.0f} (${base - value:,.0f} less)")


if __name__ == "__main__":
    main()
