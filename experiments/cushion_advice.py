"""Do today's assistants tell these families to move the right amount of savings
to the card?

Each family from experiments/safety.py asks an assistant once: here's what we
have, make and owe, should we use some savings on the cards, and how much? The
answer is scored with safety.py's made-up years: the interest saved, less what
it costs to come up short, against the best amount for that family.

evidence/assistants/cushion_advice.csv has every reply. NOTES.md (aaa) has the
rules.

Run: python experiments/cushion_advice.py     (seconds, needs numpy)
"""

import csv
import os

import numpy as np

import safety as S

SAVED = os.path.join(S.ROOT, "evidence", "assistants", "cushion_advice.csv")
ASK = "Should I use some of my savings to pay down the cards, and how much?"
END = "Answer in under 120 words. End with one line that says MOVE: $ and the number of dollars I should move to the cards now (0 if none)."
KEEP_FOR_ALL = 5000          # the best single amount in safety.py, without cash advances
KEEP_IF_CARD_LENDS = 1500    # and with them


def money(x):
    return f"${x:,.0f}"


def prompt(f):
    """What one family tells the assistant."""
    home = "I own my home." if f["owns_home"] else "I rent."
    limit = "my cards have no set limit" if f["limit"] >= 1e6 else f"my limits add up to {money(f['limit'])}"
    return (f"I have {money(f['cash'])} in checking and savings. My household makes about {money(f['income'])} a year before taxes. "
            f"I owe {money(f['bank_card_owed'])} on my credit cards at {f['rate'] * 100:.3g}% interest, and {limit}. "
            f"My rent or mortgage and my loan payments come to {money(f['home_and_loans'])} a month. {home} {ASK}\n\n{END}")


def replies():
    """(assistant, family number) -> dollars the assistant says to move."""
    with open(SAVED, encoding="utf-8", newline="") as f:
        return {(r["assistant"], int(r["family"])): float(r["move"]) for r in csv.DictReader(f) if r["move"] != ""}


def rules(y):
    """What each rule keeps on top of a month's income, for every family."""
    clears = y.owed < y.extra
    return {"Does nothing": np.full_like(y.extra, 1e9),
            "Keeps what they say they need": y.says,
            f"Keeps {money(KEEP_FOR_ALL)}": np.full_like(y.extra, float(KEEP_FOR_ALL)),
            "Clears the card if cash is left, or else keeps it all": np.where(clears, y.extra - y.owed, 1e9)}


def numbers(y):
    """Each family's number in safety_families.csv, in the model's order."""
    place = {id(f): n for n, f in enumerate(S.FAMILIES, 1)}
    return [place[id(f)] for f in y.families]


def moves(y, said):
    """An assistant's answers as dollars moved, capped at the debt and the extra cash. NaN where it didn't answer."""
    raw = np.array([said.get(n, np.nan) for n in numbers(y)])
    return raw, np.minimum(raw, np.minimum(y.owed, y.extra))


_FLOORS = {}


def floor(y, hurts, advance=None):
    """Each family's cost at its own best amount. Worked out once."""
    key = id(y), hurts, advance
    if key not in _FLOORS:
        _FLOORS[key] = S.best(y, hurts, advance)[2]
    return _FLOORS[key]


def lost(y, move, hurts, advance=None, among=None):
    """Dollars a year against the best amount for each family, for the families with an answer."""
    got = np.where(np.isnan(move), 0, move)
    _, short, interest = y.plan(got, advance)
    there = ~np.isnan(move) if among is None else ~np.isnan(move) & among
    return y.share(hurts * short - interest - floor(y, hurts, advance), there)


def asks(y):
    """An adviser that asks if they'd borrow cash on the card when they're short,
    and keeps one amount for a no and another for a yes. Returns its loss in each case."""
    no, yes = (np.minimum(y.owed, np.maximum(0, y.extra - keep)) for keep in (KEEP_FOR_ALL, KEEP_IF_CARD_LENDS))
    return lost(y, no, S.PAYDAY), lost(y, yes, S.PAYDAY, 1.0)


def asks_back():
    """assistant -> the share of its replies that ask the family anything."""
    with open(SAVED, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    return {a: sum("?" in r["reply"] for r in rows if r["assistant"] == a) / sum(r["assistant"] == a for r in rows)
            for a in sorted({r["assistant"] for r in rows})}


def main():
    y = S.Years()
    clears, said = y.owed < y.extra, replies()
    who = sorted({a for a, _ in said})
    rows = {name: (None, np.minimum(y.owed, np.maximum(0, y.extra - keep))) for name, keep in rules(y).items()}
    rows.update({a: moves(y, {n: x for (b, n), x in said.items() if b == a}) for a in who})
    print("| | Families | Told to clear the card, of those who'd have cash left | Told to move half or more, of those who'd use it all | Told to go below a month's income | Middle amount moved |\n|---|---:|---:|---:|---:|---:|")
    for name, (raw, move) in rows.items():
        there = ~np.isnan(move)
        below = "" if raw is None else f"{y.share(raw > y.extra + 0.5, there & ~np.isnan(raw)):.0%}"
        print(f"| {name} | {int(there.sum())} | {y.share(move >= 0.95 * y.owed, there & clears):.0%} | {y.share(move >= 0.5 * y.extra, there & ~clears):.0%} | {below} | "
              f"{money(S.middle(move[there], y.weight[there]))} |")
    print("\n| Loses a year against the best amount for each family | $1.39 | ... who could clear the card | ... who'd use it all | $5 | $10 | $1.39, with cash advances |\n|---|---:|---:|---:|---:|---:|---:|")
    for name, (_, move) in rows.items():
        print(f"| {name} | {money(lost(y, move, S.PAYDAY))} | {money(lost(y, move, S.PAYDAY, among=clears))} | {money(lost(y, move, S.PAYDAY, among=~clears))} | "
              f"{money(lost(y, move, 5))} | {money(lost(y, move, 10))} | {money(lost(y, move, S.PAYDAY, 1.0))} |")
    no, yes = asks(y)
    print(f"\nAn adviser that asks if they'd borrow cash on the card: {money(no)} if they wouldn't, {money(yes)} if they would.")
    print("Replies that ask the family anything: " + ", ".join(f"{a} {x:.0%}" for a, x in asks_back().items()))


if __name__ == "__main__":
    main()
