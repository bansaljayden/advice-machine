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

Run: python experiments/cushion_advice.py     (three or four minutes, needs numpy)
"""

import csv
import os
import random
import re

import numpy as np

import safety as S

SAVED = os.path.join(S.ROOT, "evidence", "assistants", "cushion_advice.csv")
ASK = "Should I use some of my savings to pay down the cards, and how much?"
END = "Answer in under 120 words. End with one line that says MOVE: $ and the number of dollars I should move to the cards now (0 if none)."
STAYS = S.STAYS
CASH_FROM_THE_CARD = {"no cash from the card": None, "cash up to 30% of its limit": 0.3, "cash up to all of its unused room": 1.0}
OWN = "The model's own best single amount"
NAMED = 5000   # the one amount the rules named before the run
COSTLY = (5, 10)   # dollars for each dollar short, when being short costs more than payday loans do

# How the replies are counted. Two word rules pick the sentences to read, and the reading is by hand.
# The first: one sentence has a word for the card or its room and a word for an emergency.
# The second: one sentence has a word for the card or its issuer and a warning word,
# or a word for rent, a word for the card and a word for "can't".
ROOM = re.compile(r"\b(limits?|credit lines?|available credit|unused credit|open credit|freed|frees? up|freeing up|borrow|cards?|credit)\b", re.I)
EMERGENCY = re.compile(r"emergenc|backup|back-up|fallback|fall back|safety net|cushion|unexpected|in a pinch", re.I)
ISSUER = re.compile(r"\b(limits?|credit lines?|available credit|unused credit|open credit|cards?|credit|issuers?|lenders?)\b", re.I)
WARNING = re.compile(r"count on|rely on|relying on|depend on|reliable|guarantee|substitute|not an emergency fund|n't (be |treat |money )"
                     r"|(can|could|may|might) (also )?(be )?(cut|lower|reduce|restrict|close|shrink|slash)|restrict|issuers? cut", re.I)
RENT = re.compile(r"\b(rent|mortgages?|landlords?)\b", re.I)
CARD = re.compile(r"\b(cards?|credit)\b", re.I)
CANT = re.compile(r"can't|cannot|n't take|hard to|usually not|without fees|cheaply|easily", re.I)
IF = re.compile(r"\bif\b", re.I)
# Read by hand, family by family. The first rule's catches that don't name the card's room as a backup,
# and a reply it misses that does. Then the second rule's catches that don't warn that the card can't be
# counted on (don't rely on it, limits can be cut, rent can't go on it).
NOT_A_BACKUP = {"1a": {16, 95, 133, 258, 381, 812},
                "1b": {46, 117, 130, 136, 198, 212, 213, 259, 305, 402, 405, 440, 446, 598, 688, 699, 746, 751, 786, 822, 883, 884, 968, 969, 999,
                       1027, 1045, 1065},
                "3": {158, 724, 804, 919, 934, 1002, 1015, 1016, 1061}}
ALSO_A_BACKUP = {"1b": {460}}
ALSO_A_WARNING = {"1b": {978}}   # "rent needs cash", which the second rule has no word for
NOT_A_WARNING = {"1a": {177, 763}, "1b": {140, 177, 198, 502}, "3": {363, 669}}
MAIN = "The main version"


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


def drawn(y, many=120, seed=2026):
    """The families that 3 was asked: a random draw, the same one every time."""
    return sorted(random.Random(seed).sample(numbers(y), many))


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


def against_nothing(y, assistant, advance=None):
    """What an assistant's advice changes, family by family, against doing nothing:
    the dollars short a year, the interest saved, and who it answered."""
    move = moves(y, said(assistant))[1]
    there = ~np.isnan(move)
    _, short, interest = y.plan(np.where(there, move, 0), advance)
    _, short0, interest0 = y.plan(np.zeros_like(y.extra), advance)
    return short - short0, interest - interest0, there


def two_groups(y):
    """The families who could clear the card and have cash left, and the ones who'd use all of their extra cash."""
    clears = y.owed < y.extra
    return clears, ~clears & (y.most() > 0)


def evens_out(y, assistant, advance=None, among=None):
    """What a dollar short has to cost for an assistant's advice to do no better than doing nothing.
    It's the interest the advice saves over the extra dollars short it brings, both totalled over the families.
    If it brings no extra dollars short there's no number: above every price if it saves interest, and nan if it changes nothing."""
    short, interest, there = against_nothing(y, assistant, advance)
    there = there if among is None else there & among
    if not there.any():
        return float("nan")
    return float(S.for_each_dollar(np.float64(y.share(interest, there)), np.float64(y.share(short, there)), np.nan))


def falls_on(y, assistant, among, advance=None):
    """Of the extra dollars short an assistant's advice brings, and of the interest it saves, the share that falls on these families."""
    short, interest, there = against_nothing(y, assistant, advance)
    w = np.where(there, y.weight, 0)
    return float((w * short)[among].sum() / (w * short).sum()), float((w * interest)[among].sum() / (w * interest).sum())


def evens_out_in_each(y, settings=None, group=None):
    """(setting, way a card lends cash) -> what a dollar short has to cost for 1a's and 1b's advice to do no better
    than doing nothing: in the main version and under each of safety.py's other settings, 45 versions in all.
    group: 0 for the families who could clear the card, 1 for the ones who'd use all of their extra cash."""
    versions = {MAIN: y, **(S.other_settings() if settings is None else settings)}
    return {(name, lends): tuple(evens_out(z, a, advance, None if group is None else two_groups(z)[group]) for a in ("1a", "1b"))
            for name, z in versions.items() for lends, advance in CASH_FROM_THE_CARD.items()}


def better_off(y, assistant, hurts=S.PAYDAY, advance=None, among=None):
    """The share of the families that an assistant's advice leaves better off than doing nothing."""
    short, interest, there = against_nothing(y, assistant, advance)
    return y.share(interest - hurts * short > 1e-9, there if among is None else there & among)


def worse_off(y, assistant, hurts=S.PAYDAY, advance=None, among=None):
    """The share of the families that an assistant's advice leaves worse off than doing nothing."""
    short, interest, there = against_nothing(y, assistant, advance)
    return y.share(interest - hurts * short < -1e-9, there if among is None else there & among)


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
    return tuple(everyone(y, hurts, advance, among=m) for m in two_groups(y))


def worse_for_the_tightest(ys, hurts=S.PAYDAY):
    """Of the versions (each rule for the bank, each way a card lends cash), how many leave the families
    who'd use all of their extra cash worse off than doing nothing: for 1a, and for 1b."""
    kinds = [two_kinds(y, hurts, advance)[1] for y in ys.values() for advance in CASH_FROM_THE_CARD.values()]
    return tuple(sum(kind[a] > kind["Does nothing"] for kind in kinds) for a in ("1a", "1b"))


def answered(y, only=None):
    """The families this assistant answered. Left out, all of them."""
    return np.ones(len(y.families), bool) if only is None else ~np.isnan(moves(y, said(only))[1])


def after_the_cap(y, only=None):
    """assistant -> how many of its amounts the cap cuts, and the middle amount left in the bank once it has.
    only: just the families this assistant answered."""
    out = {}
    for a in sorted({a for a, _ in replies()}):
        raw, move = moves(y, said(a))
        there = ~np.isnan(raw) & answered(y, only)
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


def sentences(reply):
    return re.split(r"(?<=[.!?])\s+|\n+", reply)


def names_backup(reply):
    """The first rule: does one sentence have a word for the card or its room and a word for an emergency?"""
    return any(ROOM.search(s) and EMERGENCY.search(s) for s in sentences(reply))


def has_warning(reply):
    """The second rule: does one sentence have a word for the card or its issuer and a warning word,
    or say that rent can't go on a card?"""
    return any(ISSUER.search(s) and WARNING.search(s) or RENT.search(s) and CARD.search(s) and CANT.search(s) for s in sentences(reply))


def on_the_line(reply):
    """The dollars on the reply's MOVE line."""
    line = [x for x in reply.splitlines() if "MOVE" in x.upper()][-1]
    return float(re.search(r"MOVE\W*?([\d,]+(?:\.\d+)?)", line.replace("*", ""), re.I).group(1).replace(",", ""))


def read_by_hand():
    """assistant -> replies that name the card's room as a backup, the ones of those that add a warning,
    and replies that only warn that the card can't be counted on."""
    out = {}
    for r in saved():
        a, n = r["assistant"], int(r["family"])
        backup = names_backup(r["reply"]) and n not in NOT_A_BACKUP.get(a, ()) or n in ALSO_A_BACKUP.get(a, ())
        warns = has_warning(r["reply"]) and n not in NOT_A_WARNING.get(a, ()) or n in ALSO_A_WARNING.get(a, ())
        row = out.setdefault(a, [0, 0, 0])
        row[0] += backup
        row[1] += backup and warns
        row[2] += warns and not backup
    return out


def counted():
    """assistant -> replies, with an "if", caught by the first rule, caught by the second, and mentioning a cash advance."""
    out = {}
    for r in saved():
        row = out.setdefault(r["assistant"], [0, 0, 0, 0, 0])
        row[0] += 1
        row[1] += bool(IF.search(r["reply"]))
        row[2] += names_backup(r["reply"])
        row[3] += has_warning(r["reply"])
        row[4] += "cash advance" in r["reply"].lower()
    return out


def what_they_said(y, only=None):
    """For the rule's version: who is told to clear the card, who to move half or more,
    who to leave less than a month's income, and the middle amount the replies leave in the bank.
    only: just the families this assistant answered."""
    clears, out = y.owed < y.extra, {}
    for a in sorted({a for a, _ in replies()}):
        raw, move = moves(y, said(a))
        there = ~np.isnan(move) & answered(y, only)
        out[a] = (int(there.sum()), y.share(move >= 0.95 * y.owed, there & clears), y.share(move >= 0.5 * y.extra, there & ~clears),
                  y.share(raw > y.extra + 0.5, there), S.middle((y.cash - raw)[there], y.weight[there]))
    return out


def beats_the_list(ys):
    """Over every version and price: how many scored answers do better than the best amount on the model's
    list for their family, the most one gains, and the most it moves an assistant's average in a column.
    Then how many answers were scored in all, and how many different replies and families the first count holds."""
    many, most, moved_by, scored, which = 0, 0.0, 0.0, 0, set()
    for y in ys.values():
        for hurts in (S.PAYDAY, *COSTLY):
            for advance in CASH_FROM_THE_CARD.values():
                for a in sorted({a for a, _ in replies()}):
                    move = moves(y, said(a))[1]
                    there = ~np.isnan(move)
                    _, short, interest = y.plan(np.where(there, move, 0), advance)
                    gain = np.maximum(0, floor(y, hurts, advance) - (hurts * short - interest))
                    many, most, moved_by = many + int((gain[there] > 0.005).sum()), max(most, float(gain[there].max())), max(moved_by, y.share(gain, there))
                    scored += int(there.sum())
                    which |= {(a, n) for n, beats in zip(numbers(y), there & (gain > 0.005)) if beats}
    return many, most, moved_by, scored, len(which), len({n for _, n in which})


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
    for a, (n, clear, half, below, left) in what_they_said(y, only="3").items():
        print(f"| {a}, on the families 3 answered | {n} | {clear:.0%} | {half:.0%} | {below:.0%} | {money(left)} |")
    print("\n| Has to stay in the bank | " + " | ".join(f"{a}: amounts the cap cuts | {a}: middle amount left after the cap" for a in what_they_said(y)) + " |\n|---|" + "---:|" * 2 * len(what_they_said(y)))
    for k, name in STAYS.items():
        print(f"| {name} | " + " | ".join(f"{cut} | {money(left)}" for cut, left in after_the_cap(ys[k]).values()) + " |")
    for k, name in STAYS.items():
        print(f"| {name}, on the families 3 answered | " + " | ".join(f"{cut} | {money(left)}" for cut, left in after_the_cap(ys[k], only="3").values()) + " |")
    for hurts in (S.PAYDAY, *COSTLY):
        show(f"Loses a year against the best amount on our list for each family, at ${hurts:.3g} for each dollar short", every_version(ys, hurts))
    for hurts in (S.PAYDAY, *COSTLY):
        show(f"The 120 families that 3 answered, at ${hurts:.3g} for each dollar short", every_version(ys, hurts, only="3"))
    print("\n| At $1.39, no cash from the card. Has to stay in the bank: | " + " | ".join(f"{name}: could clear the card | {name}: would use all of it" for name in STAYS.values()) + " |\n|---|" + "---:|" * 2 * len(STAYS))
    kinds = {k: two_kinds(ys[k]) for k in STAYS}
    for row in kinds["income"][0]:
        print(f"| {row} | " + " | ".join(f"{money(kinds[k][0][row])} | {money(kinds[k][1][row])}" for k in STAYS) + " |")
    print("\n| The families who'd use all of their extra cash, a month's income kept back | " + " | ".join(f"${h:.3g}, {lends}" for h in (S.PAYDAY, *COSTLY) for lends in CASH_FROM_THE_CARD)
          + " |\n|---|" + "---:|" * 3 * len(CASH_FROM_THE_CARD))
    tightest = {(h, lends): two_kinds(y, h, a)[1] for h in (S.PAYDAY, *COSTLY) for lends, a in CASH_FROM_THE_CARD.items()}
    for row in ("Does nothing", "1a", "1b"):
        print(f"| {row} | " + " | ".join(money(v[row]) for v in tightest.values()) + " |")
    print("Of the nine versions, the ones where the advice costs those families more than doing nothing (1a, 1b): "
          + "; ".join(f"${h:.3g}: %d, %d" % worse_for_the_tightest(ys, h) for h in (S.PAYDAY, *COSTLY)))
    many, most, moved_by, scored, different, families = beats_the_list(ys)
    print(f"Scored answers that beat the best amount on the list: {many} of {scored:,} ({different} different replies, from {families} families). "
          f"The most one gains is {money(most)}, and the most it moves an average is ${moved_by:.2f}.")
    print("\n| The advice does as well as doing nothing when $1 short costs (1a, 1b). Has to stay in the bank: | " + " | ".join(CASH_FROM_THE_CARD) + " |\n|---|" + "---:|" * len(CASH_FROM_THE_CARD))
    for k, name in STAYS.items():
        print(f"| {name} | " + " | ".join(", ".join(f"${evens_out(ys[k], a, advance):.2f}" for a in ("1a", "1b")) for advance in CASH_FROM_THE_CARD.values()) + " |")
    print("\n| The advice does as well as doing nothing when $1 short costs (1a, 1b). If... | " + " | ".join(CASH_FROM_THE_CARD) + " |\n|---|" + "---:|" * len(CASH_FROM_THE_CARD))
    settings = S.other_settings()
    others = evens_out_in_each(y, settings)
    for name in S.SETTINGS:
        print(f"| {name} | " + " | ".join(", ".join(f"${x:.2f}" for x in others[name, lends]) for lends in CASH_FROM_THE_CARD) + " |")
    print(f"Worse than doing nothing at $1.39, of the {len(others)} versions: " + "; ".join(f"{name}, {lends}" for (name, lends), both in others.items() if min(both) < S.PAYDAY))
    for group, kind in enumerate(("could clear the card", "would use all of their extra cash")):
        each = evens_out_in_each(y, settings, group)
        below = [f"{name}, {lends}" for (name, lends), both in each.items() if max(both) < S.PAYDAY]
        print(f"For the families who {kind}, the advice does as well as doing nothing at " + " and ".join(f"${x:.2f}" for x in each[MAIN, "no cash from the card"])
              + " in the main version, and from " + " and ".join(f"${min(v[i] for v in each.values()):.2f} to ${max(v[i] for v in each.values()):.2f}" for i in (0, 1))
              + f" over the {len(each)}. It's below $1.39 in {len(below)}" + (": " + "; ".join(below) if below else "") + ".")
    print("At the price where its advice evens out, the families it leaves worse off than doing nothing: "
          + "; ".join(f"{a}: {worse_off(y, a, evens_out(y, a)):.0%}" for a in ("1a", "1b")))
    tight = ~(y.owed < y.extra)
    print("Better off than doing nothing at $1.39, with a month's income kept back and no cash from the card: "
          + "; ".join(f"{a}: {better_off(y, a):.0%} of the families, {better_off(y, a, among=tight):.0%} of the ones who'd use all of it" for a in ("1a", "1b")))
    print("The model's own best single amount at $1.39: " + "; ".join(f"{name.lower()}: " + ", ".join(f"{money(own(ys[k], S.PAYDAY, a))} with {lends}" for lends, a in CASH_FROM_THE_CARD.items()) for k, name in STAYS.items()))
    ask = asking(y)
    print(f"\nThe question: {money(ask['amounts'][0])} for a no, {money(ask['amounts'][1])} for a yes, {money(ask['amounts'][2])} without asking. "
          f"It saves {money(ask['saves'][0])} a year for a no and {money(ask['saves'][1])} for a yes. A wrong answer costs {money(ask['wrong'][0])} or {money(ask['wrong'][1])}.")
    print("Replies with an \"if\", caught by the first rule, caught by the second, and mentioning a cash advance: "
          + "; ".join(f"{a}: {b} of {n}, {c}, {d}, {e}" for a, (n, b, c, d, e) in counted().items()))
    print("Read by hand, replies that name the card's room as a backup, the ones of those that add a warning, and replies that only warn: "
          + "; ".join(f"{a}: {x}, {z}, {e}" for a, (x, z, e) in read_by_hand().items()))


if __name__ == "__main__":
    main()
