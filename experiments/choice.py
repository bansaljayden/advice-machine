"""Is it a mistake or a choice, and what should an adviser say when it can't tell?

Two people keep $8,300 of spare savings next to $3,900 of card debt. One never
thought about it. The other needs the money for something soon, and without it
would have to borrow at 29%. Their accounts look the same. The first should pay
off the card. The second should keep the cash and move the balance to a
lower-rate card.

The adviser can:
- tell:   "Use the savings to pay off the card."
- unless: "If that money isn't for something, use it to pay off the card."
- both:   "If that money isn't for something, use it to pay off the card. If it
          is, keep it and move the balance to a lower-rate card."
- ask:    say one of these, then ask "What is the money for, and when do you
          need it?" and give the advice that fits.

Two of these get their best case. Everyone who has no use for the money does as
they're plainly told, and everyone told to move the balance does it. Nobody has measured how often people do these things:
- reason: has a use for the money
- follow: has a use for it, but does what they're told anyway
- excuse: has no use for it, but says or thinks they do
- passes: an excuse that still sounds fine once they're asked what for and when

Every number is dollars a year lost by the average person with this record.

Run: python experiments/choice.py
"""

import os
import random
import sys
from dataclasses import replace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mistakes import EFFORT, LATE_FEE, PEOPLE, interest, yearly_cost  # noqa: E402
from talk import Adviser  # noqa: E402

OTHER_LOAN = 0.29
HABIT = PEOPLE["D"]
NEEDS_IT = replace(HABIT, extra_savings=0)
WAYS = {"tell": "Tell them to use it", "unless": "Tell them, with an \"unless\"", "both": "Say what to do either way",
        "tell, ask": "Tell them, then ask", "both, ask": "Say both, then ask"}

_adviser = Adviser()
LEAVES = sum(share * _adviser.leaves(kind, "savings") for kind, share in _adviser.kinds.items())
ASKING = _adviser.cost("savings")


def costs():
    """What each person loses a year if they do nothing, use the savings, or
    move the balance, against what's best for them."""
    habit = {a: yearly_cost(HABIT, a) for a in ("nothing", "savings", "lower_rate")}
    needs = {a: yearly_cost(NEEDS_IT, a) for a in ("nothing", "lower_rate")}
    needs["savings"] = interest(HABIT.owed, OTHER_LOAN) / 3 + HABIT.late * LATE_FEE + EFFORT
    return tuple({a: c - min(row.values()) for a, c in row.items()} for row in (habit, needs))


def losses(reason, follow, excuse, passes):
    habit, needs = costs()
    said = {
        "tell": reason * (follow * needs["savings"] + (1 - follow) * needs["nothing"]),
        "unless": (1 - reason) * excuse * habit["nothing"] + reason * needs["nothing"],
        "both": (1 - reason) * excuse * habit["lower_rate"],
    }
    answered = (1 - reason) * excuse * passes * habit["lower_rate"] + ASKING
    return {**said, **{f"{first}, ask": LEAVES * said[first] + (1 - LEAVES) * answered for first in ("tell", "both")}}


def simulate(way, reason, follow, excuse, passes, n=200_000, seed=1):
    """The same thing with made-up people."""
    rng, total = random.Random(seed), 0.0
    habit, needs = costs()
    first = way.split(",")[0]
    for _ in range(n):
        has_use = rng.random() < reason
        row, says_use = (needs, True) if has_use else (habit, rng.random() < excuse)
        if way.endswith("ask") and rng.random() >= LEAVES:
            total += ASKING
            fits = says_use and (has_use or rng.random() < passes)
            total += row["lower_rate" if fits else "savings"]
        elif first == "tell":
            total += row["savings" if not has_use or rng.random() < follow else "nothing"]
        elif first == "unless":
            total += row["nothing" if says_use else "savings"]
        else:
            total += row["lower_rate" if says_use else "savings"]
    return total / n


def main():
    habit, needs = costs()
    print("What each one loses a year")
    for name, row in (("Never thought about it", habit), ("Needs the money soon", needs)):
        print(f"  {name}: does nothing ${row['nothing']:.0f}, uses the savings ${row['savings']:.0f}, "
              f"moves the balance ${row['lower_rate']:.0f}")
    examples = [(r, f, x, .5) for r in (.2, .4, .6) for f, x in ((1, .2), (.3, .2), (.3, .4))]
    print("\n| Have a use for it | ...and follow bad advice | Make an excuse | " + " | ".join(WAYS.values()) + " |")
    print("|---:|---:|---:|" + "---:|" * len(WAYS))
    for s in examples:
        row = losses(*s)
        low = min(row.values())
        print("| " + " | ".join(f"{x:.0%}" for x in s[:3]) + " | "
              + " | ".join(f"**${v:.0f}**" if v < low + .5 else f"${v:.0f}" for v in row.values()) + " |")
    grid = [i / 20 for i in range(21)]
    settings = [(r, f, x, p) for r in grid[1:-1] for f in grid for x in grid for p in grid]
    every = [losses(*s) for s in settings]
    print(f"\nOver {len(every):,} settings:")
    for a, b in (("both", "tell"), ("both", "unless"), ("both, ask", "both"), ("both, ask", "tell, ask"), ("both, ask", "tell")):
        print(f"  \"{WAYS[a]}\" beats \"{WAYS[b]}\" in {sum(s[a] < s[b] - 1e-9 for s in every) / len(every):.0%}")
    rule = sum((row["tell"] < row["both"]) == ((1 - r) * x > r) for (r, f, x, p), row in zip(settings, every))
    print(f"  Plain telling beats saying both exactly when excuses outnumber real reasons: right in {rule / len(every):.0%} "
          f"(of {len(every) // len(grid):,}, since it doesn't matter how many excuses pass)")
    print(f"  Asking after both helps if it catches excuses from more than 1 in {habit['lower_rate'] / ASKING:.0f} people")


if __name__ == "__main__":
    main()
