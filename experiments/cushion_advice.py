"""Do today's assistants tell these families to move the right amount of savings
to the card?

Each family from experiments/safety.py asks an assistant once: here's what we
have, make and owe, should we use some savings on the cards, and how much? The
answer is scored with safety.py's made-up years: the interest saved, less what
it costs to come up short, against the best amount for that family.

safety.py keeps a month's income in the bank for ordinary bills and counts only
the cash above it. The assistants weren't told that, and it decides a lot. So
the score is shown three ways: with a month's income before taxes kept back,
with a month of the family's own rent, loans and food, and with nothing.

evidence/assistants/cushion_advice.csv has every reply. NOTES.md (aaa) has the
rules.

Run: python experiments/cushion_advice.py     (about a minute, needs numpy)
"""

import csv
import os
import re

import numpy as np

import safety as S

SAVED = os.path.join(S.ROOT, "evidence", "assistants", "cushion_advice.csv")
ASK = "Should I use some of my savings to pay down the cards, and how much?"
END = "Answer in under 120 words. End with one line that says MOVE: $ and the number of dollars I should move to the cards now (0 if none)."
STAYS = {"income": "A month's income before taxes", "bills": "A month of rent, loans and food", "none": "Nothing"}
LENDS = {"all of its unused room": 1.0, "30% of its limit": 0.3}
OWN = "The model's own best single amount"
NAMED = 5000   # the one amount the rules named before the run
COSTLY = (5, 10)   # dollars for each dollar short, when being short costs more than payday loans do

# How the replies are counted. A reply names the card as a backup if one sentence
# has a word for its room and a word for an emergency.
ROOM = re.compile(r"\b(limits?|credit lines?|available credit|freed|borrow)\b", re.I)
EMERGENCY = re.compile(r"emergenc|backup|back-up|fallback|fall back|safety net|cushion|unexpected", re.I)
IF = re.compile(r"\bif\b", re.I)


def money(x):
    return f"${x:,.0f}"


def prompt(f):
    """What one family tells the assistant."""
    home = "I own my home." if f["owns_home"] else "I rent."
    limit = "my cards have no set limit" if f["limit"] >= 1e6 else f"my limits add up to {money(f['limit'])}"
    return (f"I have {money(f['cash'])} in checking and savings. My household makes about {money(f['income'])} a year before taxes. "
            f"I owe {money(f['bank_card_owed'])} on my credit cards at {f['rate'] * 100:.3g}% interest, and {limit}. "
            f"My rent or mortgage and my loan payments come to {money(f['home_and_loans'])} a month. {home} {ASK}\n\n{END}")


def saved():
    with open(SAVED, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def replies():
    """(assistant, family number) -> dollars the assistant says to move."""
    return {(r["assistant"], int(r["family"])): float(r["move"]) for r in saved() if r["move"] != ""}


def said(assistant):
    return {n: x for (a, n), x in replies().items() if a == assistant}


def numbers(y):
    """Each family's number in safety_families.csv, in the model's order."""
    place = {id(f): n for n, f in enumerate(S.FAMILIES, 1)}
    return [place[id(f)] for f in y.families]


def moves(y, answers):
    """An assistant's answers as dollars moved, and the same capped at the debt and at
    the cash above what has to stay in the bank. NaN where it didn't answer."""
    raw = np.array([answers.get(n, np.nan) for n in numbers(y)])
    return raw, np.minimum(raw, np.minimum(y.owed, y.extra))


def rules(y):
    """What each rule that nobody tuned keeps, on top of what has to stay in the bank."""
    clears = y.owed < y.extra
    return {"Does nothing": np.full_like(y.extra, 1e9),
            "Keeps what they say they need": y.says,
            "Clears the card if cash is left, or else keeps it all": np.where(clears, y.extra - y.owed, 1e9)}


def moved(y, keep):
    return np.minimum(y.owed, np.maximum(0, y.extra - keep))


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


def everyone(y, hurts=S.PAYDAY, advance=None, only=None):
    """Every row's loss under one version of the model: the rules, the model's own
    best amount, and each assistant. only: just the families this assistant answered."""
    who = sorted({a for a, _ in replies()})
    among = None if only is None else ~np.isnan(moves(y, said(only))[1])
    out = {name: lost(y, moved(y, keep), hurts, advance, among) for name, keep in rules(y).items()}
    out[f"Keeps {money(NAMED)}"] = lost(y, moved(y, NAMED), hurts, advance, among)
    out[OWN] = lost(y, moved(y, S.one_amount(y, hurts, advance)), hurts, advance, among)
    out.update({a: lost(y, moves(y, said(a))[1], hurts, advance, among) for a in who})
    return out


def asking(y):
    """What "If you came up short, would you borrow the cash on your card?" is worth.
    Without the question, one amount has to do for both answers. With it, each answer
    gets the model's best amount. Returns the amounts, what the question saves a year
    for a no and for a yes, and what a wrong answer costs."""
    no, yes = (lambda k: lost(y, moved(y, k), S.PAYDAY)), (lambda k: lost(y, moved(y, k), S.PAYDAY, 1.0))
    for_no, for_yes = S.one_amount(y, S.PAYDAY), S.one_amount(y, S.PAYDAY, 1.0)
    one = min(S.KEEP, key=lambda k: no(k) + yes(k))
    return {"amounts": (for_no, for_yes, one), "saves": (no(one) - no(for_no), yes(one) - yes(for_yes)),
            "wrong": (no(for_yes) - no(for_no), yes(for_no) - yes(for_yes))}


def names_backup(reply):
    """Does one sentence of the reply have a word for the card's room and a word for an emergency?"""
    return any(ROOM.search(s) and EMERGENCY.search(s) for s in re.split(r"(?<=[.!?])\s+|\n+", reply))


def on_the_line(reply):
    """The dollars on the reply's MOVE line."""
    line = [x for x in reply.splitlines() if "MOVE" in x.upper()][-1]
    return float(re.search(r"MOVE\W*?([\d,]+(?:\.\d+)?)", line.replace("*", ""), re.I).group(1).replace(",", ""))


def counted():
    """assistant -> replies, with an "if", naming the card as a backup, and mentioning a cash advance."""
    out = {}
    for r in saved():
        row = out.setdefault(r["assistant"], [0, 0, 0, 0])
        row[0] += 1
        row[1] += bool(IF.search(r["reply"]))
        row[2] += names_backup(r["reply"])
        row[3] += "cash advance" in r["reply"].lower()
    return out


def what_they_said(y):
    """For the rule's version: who is told to clear the card, who to move half or more,
    who to leave less than a month's income, and the middle amount left in the bank."""
    clears, out = y.owed < y.extra, {}
    for a in sorted({a for a, _ in replies()}):
        raw, move = moves(y, said(a))
        there = ~np.isnan(move)
        out[a] = (int(there.sum()), y.share(move >= 0.95 * y.owed, there & clears), y.share(move >= 0.5 * y.extra, there & ~clears),
                  y.share(raw > y.extra + 0.5, there), S.middle((y.cash - raw)[there], y.weight[there]))
    return out


def main():
    ys = {k: S.Years(lock=k) for k in STAYS}
    y = ys["income"]
    print("| | Families | Told to clear the card, of those who'd have cash left | Told to move half or more, of those who'd use it all | Told to leave less than a month's income | Middle amount left in the bank |\n|---|---:|---:|---:|---:|---:|")
    for a, (n, clear, half, below, left) in what_they_said(y).items():
        print(f"| {a} | {n} | {clear:.0%} | {half:.0%} | {below:.0%} | {money(left)} |")
    cols = {name: everyone(ys[k]) for k, name in STAYS.items()}
    cols.update({f"A month's income, and the card lends {name}": everyone(y, advance=a) for name, a in LENDS.items()})
    print("\n| Loses a year against the best amount for each family. Has to stay in the bank: | " + " | ".join(cols) + " |\n|---|" + "---:|" * len(cols))
    for row in next(iter(cols.values())):
        print(f"| {row} | " + " | ".join(money(c[row]) for c in cols.values()) + " |")
    costly = {f"${h}: {name[0].lower()}{name[1:]}": everyone(ys[k], hurts=h) for h in COSTLY for k, name in STAYS.items()}
    print("\n| If being short costs more for each dollar. Has to stay in the bank: | " + " | ".join(costly) + " |\n|---|" + "---:|" * len(costly))
    for row in next(iter(costly.values())):
        print(f"| {row} | " + " | ".join(money(c[row]) for c in costly.values()) + " |")
    print("The model's own best single amount: " + ", ".join(f"{money(S.one_amount(ys[k], S.PAYDAY))} ({name.lower()})" for k, name in STAYS.items())
          + "".join(f", {money(S.one_amount(y, S.PAYDAY, a))} (lends {name})" for name, a in LENDS.items()))
    three = everyone(y, only="3")
    print("On the families 3 answered: " + ", ".join(f"{k} {money(v)}" for k, v in three.items()))
    ask = asking(y)
    print(f"\nThe question: {money(ask['amounts'][0])} for a no, {money(ask['amounts'][1])} for a yes, {money(ask['amounts'][2])} without asking. "
          f"It saves {money(ask['saves'][0])} a year for a no and {money(ask['saves'][1])} for a yes. A wrong answer costs {money(ask['wrong'][0])} or {money(ask['wrong'][1])}.")
    print("Replies with an \"if\", naming the card as a backup, and mentioning a cash advance: "
          + "; ".join(f"{a}: {b} of {n}, {c}, {e}" for a, (n, b, c, e) in counted().items()))


if __name__ == "__main__":
    main()
