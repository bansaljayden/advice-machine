"""What if people don't do the hard fixes?

A new card, a debt plan and the three-year amount take an application or years of
effort. This scores the adviser from real_families.py (chat only) with how often
each of those gets done in published studies (NOTES.md has the sources), and
plans it again for those rates. Then it lets the adviser name a backup for when
the first fix falls through, and shows what it's worth if more people finish or
if someone helps them with the paperwork.

The written path (in_words.py) adds one easy sentence to every fix: pay for new
things another way. Someone who drops the hard fix still does that part.

Run: python experiments/follow_through.py     (about three minutes, needs numpy)
"""

import numpy as np

import real_families as R
from mistakes import EFFORT
from talk import WITH_ALSO

PUBLISHED = {"lower_rate": .87, "counselor": .14, "three_year": .14}
WORST = dict.fromkeys(PUBLISHED, .14)
COLUMN = {a: k for k, a in enumerate(R.NAMES)}
DROPPED = R.LOSS[:, COLUMN["separate"]]


def followed(rates, always=True):
    """The loss table when each hard fix gets done only this often. always=False:
    the easy sentence doesn't come with a debt plan (talk.py leaves it out)."""
    out = R.LOSS.copy()
    for a, rate in rates.items():
        still = DROPPED if always or a in WITH_ALSO else R.LOSS[:, COLUMN["nothing"]] + EFFORT
        out[:, COLUMN[a]] = rate * R.LOSS[:, COLUMN[a]] + (1 - rate) * still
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
                then = second * R.LOSS[:, COLUMN[b]] + (1 - second) * DROPPED + EFFORT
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
    print("| How often hard fixes get done | No adviser | Best single tip | Ten-person adviser | The path as it is | Planned for these rates | Knows everything |\n|---|" + "---:|" * 6)
    for name, rates in (("Always", {}), ("Published", PUBLISHED), ("14% for all three", WORST)):
        loss, tip = followed(rates), {}
        for g in range(R.GROUPS):
            tip.update(R.one_tip(np.flatnonzero(R.GROUP != g), np.flatnonzero(R.GROUP == g), loss))
        none, floor = R.ends(loss)
        print(f"| {name} | " + " | ".join(f"${x:,.0f}".replace("$-", "-$") for x in (none, R.average(tip, loss), R.average(ten, loss), advised(loss, R.LOSS)[0], advised(loss)[0], floor)) + " |")

    print(f"The path as it is at the published rates, if a debt plan came without the easy sentence: ${advised(followed(PUBLISHED, always=False), R.LOSS)[0]:,.0f}")

    base, planned = advised(followed(PUBLISHED))
    print(f"\nWith a backup, at the published rates (without one: ${base:,.0f})")
    for again in (1, .5, .25):
        loss, names = with_backup(PUBLISHED, again)
        value, talks = advised(loss)
        print(f"  gets done {again:.0%} as often as usual: ${value:,.0f} ({1 - value / base:.0%} less). Knows everything: ${R.ends(loss)[1]:,.0f}. Ends: {ends(talks, names)}")

    print("\nIf 10 more people in 100 finish, with the same adviser:")
    for a in PUBLISHED:
        value = R.average(planned, followed({**PUBLISHED, a: PUBLISHED[a] + .1}))
        print(f"  {a}: ${value:,.0f} (${base - value:,.0f} less)")
    print("Ends, planned for the published rates:", ends(planned, R.NAMES))
    print("\nNot everyone applies for the cheaper card (87% of those who do get it). The path as it is:")
    as_it_is = advised(R.LOSS)[1]
    for share, plan in ((1, .14), (.6, .14), (.3, .14), (.3, .28), (.6, .28)):
        value = R.average(as_it_is, followed({**PUBLISHED, "lower_rate": .87 * share, "counselor": plan}))
        print(f"  {share:.0%} apply, and {plan:.0%} finish a debt plan: ${value:,.0f}")
    tree = R.chat(R.OTHERS, [], followed(PUBLISHED))[1]
    print("First question, planned for them:", list(R.ASK)[tree.points[frozenset()][2]])


if __name__ == "__main__":
    main()
