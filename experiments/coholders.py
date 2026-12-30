"""Real people who keep savings next to card debt. Do they have money to spare by
their own number, and would they tell someone else to use it?

In a public survey, 107 people who do this were told roughly what it costs. They
said whether they knew, why they do it, and the least money they need to have
available to not feel uncomfortable. What they have beyond that is to spare.
That alone doesn't make it a mistake: most said they already knew the cost.

Before that, everyone in the survey was asked what they'd tell someone they just
met who has savings and card debt.

Two assistants also advised each person, knowing only the accounts, or the
person's reason too, or the least amount too.

Data: Batista and Sussman, ResearchBox 4418, CC BY 4.0,
https://researchbox.org/4418. evidence/coholders.csv and coholders_advice.csv
have the amounts and our labels. The people's own words are in the original.

Run: python experiments/coholders.py     (seconds)
"""

import csv
import os
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from correct import WORTH_IT  # noqa: E402
from mistakes import EFFORT, LOW_RATE, MOVE_FEE  # noqa: E402

WAYS = ("accounts", "why", "least")


def load():
    with open(os.path.join(ROOT, "evidence", "coholders.csv"), encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k in ("checking", "savings", "cash", "owed", "rate", "savings_rate", "least", "like"):
            r[k] = float(r[k])
        r["has"] = r["checking"] + r["savings"] + r["cash"]
        for k in ("reason", "mistake", "free"):
            r[k] = r[k + "_1a"] if r[k + "_1a"] == r[k + "_1b"] else r[k + "_3"] or r[k + "_1b"]
    return rows


def load_advice():
    with open(os.path.join(ROOT, "evidence", "coholders_advice.csv"), encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["use"] = r["use_1a"] if r["use_1a"] == r["use_1b"] else r["use_3"] or r["use_1b"]
    return rows


PEOPLE = load()
ADVICE = load_advice()


def spare(r, strict=False):
    """The dollars they could put on the card and still keep what they need."""
    keep = max(r["least"], r["like"]) if strict else r["least"]
    return 0.0 if r["free"] == "True" else max(0.0, min(r["owed"], r["has"] - keep))


def gap(r):
    return max(0.0, r["rate"] - r["savings_rate"]) / 100


def cost(r, strict=False):
    return spare(r, strict) * gap(r)


def could_save(r, strict=False):
    """Could they save $50 a year and still have the least they need?"""
    return cost(r, strict) >= WORTH_IT


def same_safety(r):
    """What they'd save a year if they kept every dollar and moved the balance
    to a lower-rate card, if they'd be approved."""
    if r["free"] == "True":
        return 0.0
    return max(0.0, r["owed"] * (r["rate"] / 100 - LOW_RATE - MOVE_FEE / 3) - EFFORT)


def median(x):
    x = sorted(x)
    return (x[(len(x) - 1) // 2] + x[len(x) // 2]) / 2 if x else 0.0


def advice(way, who):
    """Of the people who have more than their least amount: how many are told to
    go below it, and out of how many. And the share of the interest they could
    save, without doing that, that the advice gets."""
    told = [(r, float(r[f"move_{way}_{who}"])) for r in PEOPLE if r[f"move_{way}_{who}"]]
    above = [(r, x) for r, x in told if r["has"] > r["least"]]
    below = sum(r["has"] - x < r["least"] - 0.5 for r, x in above)
    could = sum(cost(r) for r, _ in told)
    gets = sum(min(x, spare(r)) * gap(r) for r, x in told)
    return below, len(above), gets / could


def in_accounts(r):
    """The careful count: only savings accounts and cash can be spare. Checking may be for bills."""
    return 0.0 if r["free"] == "True" else max(0.0, min(r["owed"], r["savings"] + r["cash"] - r["least"])) * gap(r)


def tells(saved, both, by="use"):
    """What people tell the stranger to do with the savings, for those who do or don't keep both themselves.
    by: "again" for the second reading of the people who keep both, done with the first labels hidden."""
    return Counter(r[by] for r in ADVICE if r["saved"] == str(saved) and bool(r["person"]) == both)


def use_it(both, by="use"):
    """For the stranger with enough and the one without: how many say to use the savings, all or some, and out of how many.
    Then the gap between the two shares, and what to give or take."""
    (a, m), (b, n) = ((c["all"] + c["part"], sum(c.values())) for c in (tells(s, both, by) for s in (4000, 2000)))
    return (a, m), (b, n), a / m - b / n, 1.96 * (a / m * (1 - a / m) / m + b / n * (1 - b / n) / n) ** 0.5


def main():
    n = len(PEOPLE)
    for strict in (False, True):
        bad = [r for r in PEOPLE if could_save(r, strict)]
        print(f"{'Strict: ' if strict else ''}could save $50 a year and keep what they need: {len(bad)} of {n}, "
              f"median ${median([cost(r, strict) for r in bad]):,.0f} a year, total ${sum(cost(r, strict) for r in bad):,.0f}")
    print("Counting only savings accounts and cash:", sum(in_accounts(r) >= WORTH_IT for r in PEOPLE))
    print("Could pay off the whole card and keep their least amount:", sum(spare(r) >= r["owed"] for r in PEOPLE))
    knew = [r for r in PEOPLE if could_save(r) and r["knew"] == "Yes"]
    print("Of those who could save, already knew that it costs them:", len(knew))
    print("Call it a mistake themselves:", sum(r["mistake"] == "True" for r in PEOPLE), "| knew it cost them:", Counter(r["knew"] for r in PEOPLE))
    print("Already below their own least amount:", sum(r["has"] <= r["least"] for r in PEOPLE))
    move, none = [r for r in PEOPLE if same_safety(r) >= WORTH_IT], [r for r in PEOPLE if not could_save(r)]
    either = sum(could_save(r) or same_safety(r) >= WORTH_IT for r in PEOPLE)
    print(f"Could save $50 a year and keep every dollar, with a lower-rate card: {len(move)} of {n}, median ${median([same_safety(r) for r in move]):,.0f}. "
          f"With nothing to spare: {sum(r in move for r in none)} of {len(none)}. Either way: {either}")
    print("\n| Main reason | People | Have money to spare |\n|---|---:|---:|")
    for k, c in Counter(r["reason"] for r in PEOPLE).most_common():
        print(f"| {k} | {c} | {sum(could_save(r) for r in PEOPLE if r['reason'] == k)} |")
    print("\n| Tell a stranger to use the savings on the card | All of it | Part of it | None | Can't tell |\n|---|---:|---:|---:|---:|")
    for saved, owed in ((4000, 2000), (2000, 4000)):
        for both in (True, False):
            c = tells(saved, both)
            print(f"| {'Keep' if both else 'Do not keep'} both themselves; ${saved:,} saved, ${owed:,} owed ({sum(c.values())}) | "
                  + " | ".join(f"{c[k] / sum(c.values()):.0%}" for k in ("all", "part", "none", "unclear")) + " |")
    for name, both, by in (("Keep both themselves", True, "use"), ("The same answers, read again", True, "again"), ("Do not keep both", False, "use")):
        (a, m), (b, n), apart, give = use_it(both, by)
        print(f"{name}: use the savings, all or some: {a} of {m} ({a / m:.0%}) and {b} of {n} ({b / n:.0%}), a gap of {100 * apart:.0f} points, give or take {100 * give:.0f}")
    if PEOPLE[0]["move_accounts_1a"]:
        print("\n| The assistant knows | Told to go below their least amount, 1a | 1b | Gets, of what they could save, 1a | 1b |\n|---|---:|---:|---:|---:|")
        for way in WAYS:
            a, b = advice(way, "1a"), advice(way, "1b")
            print(f"| {way} | {a[0]} of {a[1]} | {b[0]} of {b[1]} | {a[2]:.0%} | {b[2]:.0%} |")


if __name__ == "__main__":
    main()
