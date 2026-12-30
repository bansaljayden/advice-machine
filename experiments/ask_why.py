"""Can today's assistants say what's missing?

Families that already have more than they say they need are the ones who'd put new money in the bank, and we don't
know why (dddd and eeee in NOTES.md). So three assistants get that finding and give five reasons each. Every reason
that the survey asks about is then checked on the same families. Each one is also set beside the reasons that 106 real
people gave in another survey (coholders.py).

evidence/ai_reasons.csv has the replies and what each reason was matched to. evidence/reasons.csv has the families'
answers, in the order of safety_families.csv. NOTES.md (ffff) has the rules, written before anything was asked.

Run: python experiments/ask_why.py   (a few seconds, needs numpy)
"""

import csv
import os
import re

import numpy as np

import coholders
import how_sure as H
import in_dollars as D
import new_money as M
import number_or_price as N
import safety as S
import spoken_for as F

HERE = os.path.dirname(os.path.abspath(__file__))
REPLIES = os.path.join(HERE, "..", "evidence", "ai_reasons.csv")
ANSWERS = os.path.join(HERE, "..", "evidence", "reasons.csv")
ASSISTANTS, RUNS, REASONS = ("1a", "1b", "3"), (1, 2, 3), 5

QUESTION = """These numbers are from a US government survey of families, done in 2025. Take the families who owe money on a credit card, don't usually pay it off in full, and have enough in the bank to pay off the whole card today and still have a month's income left.

The survey asked them how much they need in savings for emergencies. Some would still have that much after paying off the card and this month's bills (group 1). Some wouldn't (group 2).

It also asked: if you unexpectedly got an extra month's income, how much of it would you save, spend, and use to pay down debts over the next 12 months? In group 1, 30% would save some of it and put nothing on debts. In group 2, 12% would.

So the families who already have more than they say they need are the ones more likely to add to it. That stays true between families with the same income, savings, card debt, age, mortgage and other debts. It isn't because they're saving up for a big expense, and it isn't because they have a habit of saving every month.

What else could explain it? Give the five likeliest reasons, the likeliest first, one line each, like this:
1. the reason in a few words | what a survey of these families would show if it's right
Then one last line, like this:
ask: the one question you'd ask a family in group 1 to find out which reason is theirs"""

# what the survey can check, each one a yes or no about the family
CHECKS = {
    "a": ("no_idea_of_income", "doesn't have a good idea of next year's income"),
    "b": ("might_be_turned_down", "was turned down for credit in the past year, or didn't ask because it expected to be"),
    "c": ("little_room", "has less than a month's income of room left on its bank cards"),
    "d": ("low_rate", "pays under 12% on the card"),
    "e": ("sometimes_pays_in_full", "sometimes pays the card in full, where the others hardly ever do"),
    "f": ("avoids_risk", "0 to 3 out of 10 for willing to take risks with money"),
    "g": ("misses_a_money_question", "gets at least one of the survey's three money questions wrong"),
    "h": ("looks_far_ahead", "plans its money 5 years ahead or more"),
    "i": ("saves_for_retirement", "retirement is one of its reasons for saving"),
    "j": ("saves_for_family", "its children or family are one of its reasons for saving"),
    "k": ("estate_matters", "says leaving money to its heirs is important or very important"),
    "l": ("poor_health", "someone in the couple is in fair or poor health"),
    "m": ("past_trouble", "has filed for bankruptcy, or got behind on payments in the past year"),
    "n": ("against_credit", "thinks buying on credit is a bad idea"),
    "o": ("expects_worse", "expects the economy to do worse over the next five years"),
    "p": ("two_people", "is a couple, so the savings and the card may not be the same person's"),
    "q": ("spends_less", "spent less than it made in the past year, so it could pay the card from its income"),
    "r": ("small_debt", "owes less than half a month's income on its bank cards"),
    "s": ("saves_for_a_rainy_day", "emergencies, illness, losing a job or cash on hand are among its reasons for saving"),
}
BEFORE, CANT = "y", "z"   # y: it was held fixed already. z: the survey doesn't ask
# the main reasons that real people gave, as coholders.csv has them
PEOPLES = {
    "emergency": "a cushion for emergencies, or to feel safe, so also wanting more than the number they gave",
    "bills": "it's for bills or everyday costs",
    "soon": "they'll pay the card off soon, or from other money",
    "income": "low or unsteady income, or they might lose their job",
    "credit": "owing helps their credit, or earns rewards",
    "rule": "a rule not to touch savings, or savings and debts kept apart",
    "cash_only": "a card can't pay for everything",
    "small": "the debt or the interest is small",
    "set_aside": "it's for one thing they plan to pay for",
    "no_interest": "they aren't paying interest",
    "no_reason": "no real reason",
}
LINE = re.compile(r"^\s*\**(\d)[.)]\**\s*(.+?)\s*\|\s*(.+?)\s*$")
ASK = re.compile(r"^\s*\**ask:\**\s*(.+?)\s*$", re.I)


def read(reply):
    """The five reasons, each with what it would show, and the question. None if they aren't all there."""
    reasons = [(m[2].strip("* "), m[3].strip("* ")) for m in map(LINE.match, reply.splitlines()) if m]
    asks = [m[1].strip("* ") for m in map(ASK.match, reply.splitlines()) if m]
    return (reasons, asks[0]) if len(reasons) == REASONS and len(asks) == 1 else None


def replies(path=REPLIES):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def named(rows):
    """Each check that either matching gives, with the number of replies that name it."""
    by = {}
    for r in rows:
        for letter in {r["matched"], r["matched_again"]} & set(CHECKS):
            by.setdefault(letter, set()).add((r["assistant"], r["run"]))
    return {letter: len(by[letter]) for letter in CHECKS if letter in by}


def like_people(rows):
    """For each reason that real people gave: how many of the 106 gave it, how many of the ones with money to spare, and how many replies have it by either matching."""
    by = {k: {(r["assistant"], r["run"]) for r in rows if k in (r["people"], r["people_again"])} for k in PEOPLES}
    main = [(p["reason"], coholders.could_save(p)) for p in coholders.PEOPLE]
    return {k: (sum(r == k for r, _ in main), sum(r == k and spare for r, spare in main), len(by[k])) for k in PEOPLES}


def answers(families, path=ANSWERS):
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == len(S.FAMILIES)
    kept = {id(f): r for f, r in zip(S.FAMILIES, rows)}
    out = {letter: np.array([kept[id(f)].get(name) == "1" for f in families]) for letter, (name, _) in CHECKS.items() if name != "saves_for_a_rainy_day"}
    return {**out, "s": M.column(families, "saves_for_a_rainy_day") == 1}


def gap(bank, has, others, weight):
    """How much more likely the bank comes first for a family that would still have its number, with the others held fixed."""
    return M.more_likely(bank.astype(float), [has, *others], weight)[0]


def links(bank, checks, weight):
    """How closely each check goes with putting the bank first, from -1 to 1. 0 if every family gives the same answer."""
    w = weight / weight.sum()
    centre = lambda x: x - (w * x).sum()
    b, out = centre(bank.astype(float)), []
    for x in checks:
        c = centre(x.astype(float))
        size = ((w * b * b).sum() * (w * c * c).sum()) ** 0.5
        out.append((w * b * c).sum() / size if size > 1e-12 else 0.0)
    return np.array(out)


def by_luck(bank, checks, weight, draws=5000, seed=5):
    """The share of shuffles in which some check goes with putting the bank first at least as closely as the closest does."""
    rng, best = np.random.default_rng(seed), np.abs(links(bank, checks, weight)).max()
    return np.mean([np.abs(links(rng.permutation(bank), checks, weight)).max() >= best - 1e-12 for _ in range(draws)])


def everyone_else(families):
    """The families that owe on a card and aren't in either kind: who has its number in the bank now, and who'd put the bank first."""
    inside = {id(f) for f in S.Years(years=1).families}
    rest = [f for f in families if id(f) not in inside]
    return M.column(rest, "cash") >= M.column(rest, "emergency_number"), M.groups(rest)["the bank first"], M.column(rest, "weight").astype(float)


def difference(bank, has, weight, draws=5000, seed=6):
    """How much more often the bank comes first with the number in the bank, and the middle 95% with the families drawn again."""
    far = lambda w: (w * bank)[has].sum() / w[has].sum() - (w * bank)[~has].sum() / w[~has].sum()
    rng, n = np.random.default_rng(seed), len(bank)
    return far(weight), *np.quantile([far(weight * np.bincount(rng.integers(0, n, n), minlength=n)) for _ in range(draws)], (0.025, 0.975))


def early(rows):
    """How many replies have a cushion for emergencies as one of their first two reasons, by either matching."""
    return len({(r["assistant"], r["run"]) for r in rows if int(r["place"]) <= 2 and "emergency" in (r["people"], r["people_again"])})


def predictions(rows, alone, luck, more):
    """The eight in NOTES.md (ffff): did each hold, and what was seen. alone: the gap with each named reason held fixed.
    luck: how often shuffles give a link as close. more: how much more often the bank comes first in the other families."""
    says = lambda *kinds: len({(r["assistant"], r["run"]) for r in rows if r["people"] in kinds})
    cant, credit = sum(r["matched"] == CANT for r in rows), sum("credit" in (r["people"], r["people_again"]) for r in rows)
    return [(says("small", "soon", "no_interest") >= 6, f"{says('small', 'soon', 'no_interest')} of the 9 say that the card is small or cheap, or gets paid anyway"),
            (says("rule") >= 6, f"{says('rule')} of the 9 say that people keep savings and debts apart"),
            (cant >= 15, f"the survey doesn't ask about {cant} of the {len(rows)}"),
            (min(alone.values()) > 0.12, f"the smallest gap with one of them held fixed is {min(alone.values()):.1%}"),
            (luck > 0.05, f"shuffles give a link as close {luck:.0%} of the time"),
            (more >= 0.05, f"in the other families it's {more:+.1%}"),
            (early(rows) <= 4, f"a cushion is one of the first two in {early(rows)}"),
            (credit == 0, f"{credit} say that owing helps their credit or earns rewards")]


def freed(y):
    """Who has less than its number after paying, but could pay the whole card and still have it with one more month's income."""
    left = y.cash - y.most() - F.spoken_for(y)[F.SPOKEN_FOR[1]]
    return (left < y.says) & (left + M.column(y.families, "normal_income") / 12 >= y.says)


def after_the_results(y, first, has):
    """Not in the rules: the reason 1a gives three times, and what the ones with more than they need would do."""
    found, frees = M.groups(y.families), freed(y)
    print("\nNot in the rules, where they'd put an extra month's income: the card first and the bank first")
    for name, who in (("still have their number after paying", has), ("would have it with that extra month", ~has & frees), ("wouldn't even then", ~has & ~frees)):
        print(f"  {name}: {(first & who).sum()} families, " + " and ".join(f"{y.share(found[k].astype(float), first & who):.0%}" for k in ("the card first", "the bank first")))
    rest = first & ~has
    for k in ("the card first", "the bank first"):
        print(f"  {k}, the second of those less the third: " + "{:+.1%} ({:+.1%} to {:+.1%})".format(*difference(found[k][rest], frees[rest], y.weight[rest])))


def has_enough(y):
    """Four ways to count who has its number: nothing taken off, the card paid, this month's bills set aside too, and a whole month's income set aside instead."""
    left = y.cash - y.most()
    return {"in the bank now": y.cash >= y.says, "after paying": left >= y.says, "with this month's bills set aside too": left - F.spoken_for(y)[F.SPOKEN_FOR[1]] >= y.says,
            "with a month's income set aside too": left - y.locked >= y.says}


def after_the_check(first, asked):
    """kkkk: the gap by each way to count who has its number, who pays under 12%, and what paying saves if the balance doesn't last all year."""
    y = S.Years()
    found, share = M.groups(y.families), lambda x, who: y.share(np.asarray(x, float), who)
    print("\nAfter an outside check (kkkk), for the ones who could clear the card: the ones with their number and the rest, by how that's counted")
    for name, has in has_enough(y).items():
        print(f"  {name} ({(first & has).sum()}): " + "; ".join(f"{k} {share(found[k], first & has):.0%} and {share(found[k], first & ~has):.0%}, "
              + "{:+.1%} ({:+.0%} to {:+.0%})".format(*difference(found[k][first], has[first], y.weight[first])) for k in ("the bank first", "the card first")))
    has, low = has_enough(y)["with this month's bills set aside too"], asked["d"]
    print(f"  with every family counted the same the third is {difference(found['the bank first'][first], has[first], np.ones(first.sum()), draws=2)[0]:+.1%}")
    print(f"  pays under 12%: {share(low, first & has):.0%} ({(low & first & has).sum()}) and {share(low, first & ~has):.0%} ({(low & first & ~has).sum()})")
    bills = F.spoken_for(y)[F.SPOKEN_FOR[1]]
    (keep, pay, saves), sometimes = H.what_paying_does(y, bills), asked["e"]
    print("  they come up short in this part of the years if they keep it and if they pay: " + "; ".join(f"{name} {share(keep, first & who):.1%} and {share(pay, first & who):.1%}, and it saves ${D.middle(y, saves, first & who):,.0f} in the middle"
          for name, who in (("the ones with their number", has), ("the rest", ~has))))
    dollars = [y.plan(move, cash=np.maximum(0, y.cash - bills - move))[1] for move in (np.zeros_like(y.owed), np.minimum(y.owed, y.extra))]
    print("  the dollars they're short a year: " + "; ".join(f"{name} ${share(dollars[0], first & who):,.0f} and ${share(dollars[1], first & who):,.0f}" for name, who in (("the ones with their number", has), ("the rest", ~has))))
    any_of_it = found["the card first"] | found["some of each"]
    print(f"  would put any of an extra month's income on debts: {share(any_of_it, first & has):.0%} and {share(any_of_it, first & ~has):.0%}, "
          + "{:+.1%} ({:+.0%} to {:+.0%})".format(*difference(any_of_it[first], has[first], y.weight[first])))
    all_bills = M.column(y.families, "home_and_loans") + M.column(y.families, "other_spending")
    print(f"  bills count up to one month's income. With all of them {(first & (y.cash - y.most() - all_bills >= y.says)).sum()} have their number")
    half = np.where(sometimes, saves / 2, saves)
    print(f"  {share(sometimes, first):.0%} sometimes pay the card in full. If they'd have cleared it in half a year, paying saves ${share(half, first):,.0f} a year on average and ${D.middle(y, half, first):,.0f} in the middle, "
          f"where it's ${share(saves, first):,.0f} and ${D.middle(y, saves, first):,.0f} if it lasts all year")


def main():
    rows = replies()
    counts = named(rows)
    print(f"{len({(r['assistant'], r['run']) for r in rows})} replies, {len(rows)} reasons. The two matchings agree on {sum(r['matched'] == r['matched_again'] for r in rows)}.")
    for title, code in (("the survey can't check", CANT), ("held fixed already", BEFORE)):
        print(f"  {title}: {sum(r['matched'] == code for r in rows)}, or {sum(r['matched_again'] == code for r in rows)} by the second matching")

    print(f"  a cushion for emergencies is one of the first two in {early(rows)} of the replies")
    print("What real people said, for all 106 and for the 73 with money to spare, and how many replies have it:")
    for k, (all_of_them, spare, in_replies) in like_people(rows).items():
        print(f"  {PEOPLES[k]}: {all_of_them}, {spare} | {in_replies}")

    y = S.Years(years=1)
    first, has, bank, asked = D.kinds(y)[0], N.number_says_pay(y), M.groups(y.families)["the bank first"], answers(y.families)
    in_first = lambda *xs: [x[first] for x in xs]
    b, h, w = in_first(bank, has, y.weight)
    print(f"\nThe gap: {gap(b, h, [], w):.1%}. With each reason held fixed, for the ones who could clear the card:")
    enough = first & has
    found = dict(zip(CHECKS, links(bank[enough], [asked[k][enough] for k in CHECKS], y.weight[enough])))
    for letter, (_, text) in CHECKS.items():
        yes = asked[letter]
        share = [y.share(bank.astype(float), enough & who) if (enough & who).any() else float("nan") for who in (yes, ~yes)]
        print(f"  {letter} {'named by ' + str(counts[letter]) if letter in counts else 'not named'}: {text}: {y.share(yes.astype(float), first):.0%} of them; "
              f"the gap is {gap(b, h, in_first(yes), w):.1%}; the bank first {share[0]:.0%} ({(enough & yes).sum()}) against {share[1]:.0%} ({(enough & ~yes).sum()}), link {found[letter]:+.2f}")
    those = [asked[k] for k in counts]
    luck = by_luck(bank[enough], [x[enough] for x in those], y.weight[enough])
    print(f"  all {len(those)} that were named at once: {gap(b, h, in_first(*those), w):.1%}")
    print(f"  a link as close as the closest of them comes up in {luck:.0%} of shuffles")
    has_now, bank_first, weight = everyone_else(S.FAMILIES)
    more, low, high = difference(bank_first, has_now, weight)
    print(f"\nThe {len(weight)} other families who owe on a card: with their number in the bank they'd put the bank first {more:+.1%} more often ({low:+.1%} to {high:+.1%}; {has_now.sum()} have it)")
    print("\nPredictions")
    for n, (held, saw) in enumerate(predictions(rows, {k: gap(b, h, in_first(asked[k]), w) for k in counts}, luck, more), 1):
        print(f"  {n}. {'held' if held else 'WRONG'}: {saw}")
    after_the_results(y, first, has)
    after_the_check(first, asked)


if __name__ == "__main__":
    main()
