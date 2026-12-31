"""The adviser shows somebody something and their answer changes. What is that worth?

Nobody told the people in evidence/on_its_own.csv anything, and many of them changed sides too. Two ways to explain that:

  slips     everyone has a real view, and an answer sometimes shows the other side
  no side   some people have no steady side and say either one each time, and the rest always say the same

Say a talk really turns some of the people who put savings first. This works out how many of the ones who then say debts
first were really turned, and how many people a test needs. The rules are in NOTES.md (yyyy). The second way, and asking
twice before the talk, came after the results.

Run: python experiments/changed_answer.py     (needs numpy, a second)
"""

import csv
import math
import os
from statistics import NormalDist

import safety as S

OWES = "owes $1,000 or more"
TURNS = (0.05, 0.10, 0.20, 0.30)
ASKED = ((1, 1), (1, 2), (2, 1), (2, 2))        # how many times before the talk and after it, each time after it on another day
ALL_FAMILIES = 135.0e6                          # in the same survey as our families, by its weights


def seen(who=OWES):
    with open(os.path.join(S.ROOT, "evidence", "on_its_own.csv"), encoding="utf-8", newline="") as f:
        return {r["what"]: float(r["value"]) for r in csv.DictReader(f) if r["who"] == who}


def slips(f):
    """The kinds of people: how many there are, and how often they say debts first. The ones who really put savings first come first."""
    debts, wrong = f["model: debts first for real"], f["model: an answer shows the wrong side"]
    return [(1 - debts, wrong), (debts, 1 - wrong)]


def no_side(f):
    of = lambda what: f["after the results, another model: " + what]
    return [(of("always savings first"), 0), (of("no steady side"), of("how often they say debts first")), (of("always debts first"), 1)]


def answers(kinds, turns, before, after):
    """Of the people who say savings first every time before the talk: the share it turned who then say debts first every time, and the share it didn't turn who say that too."""
    said = [share * (1 - debts) ** before for share, debts in kinds]
    then = [debts ** after for _, debts in kinds]
    turned = said[0] * turns * then[-1]             # someone who's turned answers like the people who put debts first for real
    others = said[0] * (1 - turns) * then[0] + sum(s * t for s, t in zip(said[1:], then[1:]))
    return turned / sum(said), others / sum(said)


def really_turned(kinds, turns, before, after):
    turned, others = answers(kinds, turns, before, after)
    return turned / (turned + others)


def in_each_group(alone, shown):
    """How many people in each of two groups to tell these two shares apart in 8 of 10 tests, with the usual 5% line."""
    z = NormalDist().inv_cdf(0.975) + NormalDist().inv_cdf(0.8)
    return math.ceil(z ** 2 * (alone * (1 - alone) + shown * (1 - shown)) / (shown - alone) ** 2)


def test_size(kinds, turns, before, after):
    """Who says debts first every time after: the group that's only asked again, the group that's shown something, and how many people each needs."""
    alone, shown = sum(answers(kinds, 0, before, after)), sum(answers(kinds, turns, before, after))
    return alone, shown, in_each_group(alone, shown)


def like_ours():
    """How many of 100 families have more than a month's income in the bank and owe on a card, and how many of those could clear it."""
    y = S.Years(years=2)
    all_of_them = 5 * y.weight.sum() / ALL_FAMILIES       # the weights are for one of the survey's five copies
    return all_of_them, all_of_them * y.share(y.extra >= y.owed)


def main():
    f = seen()
    for name, kinds in (("slips", slips(f)), ("no side", no_side(f))):
        print(f"{name}: of the ones who say debts first after the talk, how many it really turned")
        print("  asked before, after | " + " | ".join(f"it turns {t:.0%}" for t in TURNS))
        for before, after in ASKED:
            print(f"  {before}, {after} | " + " | ".join(f"{really_turned(kinds, t, before, after):.0%}" for t in TURNS))
        for before, after in ASKED:
            print("  it turns 10%, asked {} and {}: {:.1%} say it anyway, {:.1%} after the talk, {} people in each group".format(before, after, *test_size(kinds, 0.1, before, after)))
    alone = f["from savings to debts in four months"]
    ours, clear = like_ours()
    for gap in (0.10, 0.20):
        n = in_each_group(alone, alone + gap)
        print(f"{gap:.0%} more than the {alone:.1%} who turn anyway: {n} people in each group, so {2 * n / ours:,.0f} have to be asked first ({ours:.1%} of families are like ours, and {clear:.1%} could clear the card)")
    for who in ("everybody", "owes, and at least 90% sure of finding $2,000"):
        print(who + ", it turns 10%: " + ", ".join(f"{b} and {a}: {really_turned(slips(seen(who)), 0.1, b, a):.0%} or {really_turned(no_side(seen(who)), 0.1, b, a):.0%}" for b, a in ASKED))


if __name__ == "__main__":
    main()
