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
CASH_FROM_THE_CARD = {"no cash from the card": None, "cash up to 30% of its limit": 0.3, "cash up to all of its unused room": 1.0}
OWN = "The model's own best single amount"
NAMED = 5000   # the one amount the rules named before the run
COSTLY = (5, 10)   # dollars for each dollar short, when being short costs more than payday loans do

# How the replies are counted. A reply puts the card and an emergency together if one
# sentence has a word for its room and a word for an emergency. That also catches
# sentences that say not to count on the card.
ROOM = re.compile(r"\b(limits?|credit lines?|available credit|freed|borrow)\b", re.I)
EMERGENCY = re.compile(r"emergenc|backup|back-up|fallback|fall back|safety net|cushion|unexpected", re.I)
IF = re.compile(r"\bif\b", re.I)
# Read by hand, among the replies that rule catches: the families whose reply says
# not to count on the card, and the ones where the sentence is about something else.
NOT_TO_COUNT_ON = {"1a": {812}, "1b": {46, 117, 259, 746, 822, 969, 1027, 1045}}
SOMETHING_ELSE = {"1b": {136, 598}}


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


def floor(y, hurts, advance=None):
    """Each family's cost at its own best amount on the model's list of amounts. Worked out once."""
    done = y.__dict__.setdefault("_floors", {})
    if (hurts, advance) not in done:
        done[hurts, advance] = S.best(y, hurts, advance)[2]
    return done[hurts, advance]


def own(y, hurts, advance=None):
    """The model's best single amount for all of the families. Worked out once."""
    done = y.__dict__.setdefault("_own", {})
    if (hurts, advance) not in done:
        done[hurts, advance] = S.one_amount(y, hurts, advance)
    return done[hurts, advance]


def lost(y, move, hurts, advance=None, among=None):
    """Dollars a year against the best amount for each family, for the families with an answer."""
    got = np.where(np.isnan(move), 0, move)
    _, short, interest = y.plan(got, advance)
    there = ~np.isnan(move) if among is None else ~np.isnan(move) & among
    return y.share(hurts * short - interest - floor(y, hurts, advance), there)


def everyone(y, hurts=S.PAYDAY, advance=None, only=None, among=None):
    """Every row's loss under one version of the model: the rules, the model's own
    best amount, and each assistant that answered all of these families.
    only: just the families this assistant answered. among: just these families."""
    there = np.ones(len(y.families), bool) if among is None else among
    if only is not None:
        there = there & ~np.isnan(moves(y, said(only))[1])
    out = {name: lost(y, moved(y, keep), hurts, advance, there) for name, keep in rules(y).items()}
    out[f"Keeps {money(NAMED)}"] = lost(y, moved(y, NAMED), hurts, advance, there)
    out[OWN] = lost(y, moved(y, own(y, hurts, advance)), hurts, advance, there)
    for a in sorted({a for a, _ in replies()}):
        move = moves(y, said(a))[1]
        if not np.isnan(move[there]).any():
            out[a] = lost(y, move, hurts, advance, there)
    return out


def every_version(ys, hurts, only=None):
    """everyone() for each amount that has to stay in the bank and each way a card can lend cash."""
    return {(STAYS[k], lends): everyone(ys[k], hurts, advance, only) for k in STAYS for lends, advance in CASH_FROM_THE_CARD.items()}


def two_kinds(y, hurts=S.PAYDAY, advance=None):
    """everyone(), for the families who could clear the card and have cash left, and for the ones who'd use all of it."""
    clears = y.owed < y.extra
    return everyone(y, hurts, advance, among=clears), everyone(y, hurts, advance, among=~clears)


def after_the_cap(y):
    """assistant -> how many of its amounts the cap cuts, and the middle amount left in the bank once it has."""
    out = {}
    for a in sorted({a for a, _ in replies()}):
        raw, move = moves(y, said(a))
        there = ~np.isnan(raw)
        out[a] = int((raw > move + 0.5)[there].sum()), S.middle((y.cash - move)[there], y.weight[there])
    return out


def asking(y):
    """What "If you came up short, would you borrow the cash on your card?" is worth.
    Without the question, one amount has to do for both answers. With it, each answer
    gets the model's best amount. Returns the amounts, what the question saves a year
    for a no and for a yes, and what a wrong answer costs."""
    no, yes = (lambda k: lost(y, moved(y, k), S.PAYDAY)), (lambda k: lost(y, moved(y, k), S.PAYDAY, 1.0))
    for_no, for_yes = own(y, S.PAYDAY), own(y, S.PAYDAY, 1.0)
    one = min(S.KEEP, key=lambda k: no(k) + yes(k))
    return {"amounts": (for_no, for_yes, one), "saves": (no(one) - no(for_no), yes(one) - yes(for_yes)),
            "wrong": (no(for_yes) - no(for_no), yes(for_no) - yes(for_yes))}


def names_backup(reply):
    """Does one sentence of the reply have a word for the card's room and a word for an emergency?
    True as well for a sentence that says not to count on the card."""
    return any(ROOM.search(s) and EMERGENCY.search(s) for s in re.split(r"(?<=[.!?])\s+|\n+", reply))


def on_the_line(reply):
    """The dollars on the reply's MOVE line."""
    line = [x for x in reply.splitlines() if "MOVE" in x.upper()][-1]
    return float(re.search(r"MOVE\W*?([\d,]+(?:\.\d+)?)", line.replace("*", ""), re.I).group(1).replace(",", ""))


def read_by_hand():
    """assistant -> of the replies the rule catches: how many name the card as a backup,
    say not to count on it, and are about something else."""
    out = {}
    for r in saved():
        if names_backup(r["reply"]):
            a, n = r["assistant"], int(r["family"])
            out.setdefault(a, [0, 0, 0])[1 if n in NOT_TO_COUNT_ON.get(a, ()) else 2 if n in SOMETHING_ELSE.get(a, ()) else 0] += 1
    return out


def counted():
    """assistant -> replies, with an "if", with the card and an emergency in one sentence, and mentioning a cash advance."""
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
    who to leave less than a month's income, and the middle amount the replies leave in the bank."""
    clears, out = y.owed < y.extra, {}
    for a in sorted({a for a, _ in replies()}):
        raw, move = moves(y, said(a))
        there = ~np.isnan(move)
        out[a] = (int(there.sum()), y.share(move >= 0.95 * y.owed, there & clears), y.share(move >= 0.5 * y.extra, there & ~clears),
                  y.share(raw > y.extra + 0.5, there), S.middle((y.cash - raw)[there], y.weight[there]))
    return out


def show(title, cols):
    print(f"\n| {title} | " + " | ".join(f"{stays}, {lends}" for stays, lends in cols) + " |\n|---|" + "---:|" * len(cols))
    for row in next(iter(cols.values())):
        print(f"| {row} | " + " | ".join(money(c[row]) for c in cols.values()) + " |")


def main():
    ys = {k: S.Years(lock=k) for k in STAYS}
    y = ys["income"]
    print("| | Families | Told to clear the card, of those who'd have cash left | Told to move half or more, of those who'd use it all | Told to leave less than a month's income | Middle amount the reply leaves in the bank |\n|---|---:|---:|---:|---:|---:|")
    for a, (n, clear, half, below, left) in what_they_said(y).items():
        print(f"| {a} | {n} | {clear:.0%} | {half:.0%} | {below:.0%} | {money(left)} |")
    print("\n| Has to stay in the bank | " + " | ".join(f"{a}: amounts the cap cuts | {a}: middle amount left after the cap" for a in what_they_said(y)) + " |\n|---|" + "---:|" * 2 * len(what_they_said(y)))
    for k, name in STAYS.items():
        print(f"| {name} | " + " | ".join(f"{cut} | {money(left)}" for cut, left in after_the_cap(ys[k]).values()) + " |")
    for hurts in (S.PAYDAY, *COSTLY):
        show(f"Loses a year against the best amount on our list for each family, at ${hurts:.3g} for each dollar short", every_version(ys, hurts))
    for hurts in (S.PAYDAY, *COSTLY):
        show(f"The 120 families that 3 answered, at ${hurts:.3g} for each dollar short", every_version(ys, hurts, only="3"))
    print("\n| At $1.39, no cash from the card. Has to stay in the bank: | " + " | ".join(f"{name}: could clear the card | {name}: would use all of it" for name in STAYS.values()) + " |\n|---|" + "---:|" * 2 * len(STAYS))
    kinds = {k: two_kinds(ys[k]) for k in STAYS}
    for row in kinds["income"][0]:
        print(f"| {row} | " + " | ".join(f"{money(kinds[k][0][row])} | {money(kinds[k][1][row])}" for k in STAYS) + " |")
    print("The model's own best single amount at $1.39: " + "; ".join(f"{name.lower()}: " + ", ".join(f"{money(own(ys[k], S.PAYDAY, a))} with {lends}" for lends, a in CASH_FROM_THE_CARD.items()) for k, name in STAYS.items()))
    ask = asking(y)
    print(f"\nThe question: {money(ask['amounts'][0])} for a no, {money(ask['amounts'][1])} for a yes, {money(ask['amounts'][2])} without asking. "
          f"It saves {money(ask['saves'][0])} a year for a no and {money(ask['saves'][1])} for a yes. A wrong answer costs {money(ask['wrong'][0])} or {money(ask['wrong'][1])}.")
    print("Replies with an \"if\", with the card and an emergency in one sentence, and mentioning a cash advance: "
          + "; ".join(f"{a}: {b} of {n}, {c}, {e}" for a, (n, b, c, e) in counted().items()))
    print("Read by hand, those sentences name the card as a backup, say not to count on it, or are about something else: "
          + "; ".join(f"{a}: {x}, {z}, {e}" for a, (x, z, e) in read_by_hand().items()))


if __name__ == "__main__":
    main()
