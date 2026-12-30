"""A reason and a number from the same person, side by side.

73 people in the survey in coholders.py could save $50 a year or more and still have the least money they say they
need. They also said why they keep it. KINDS sorts the reasons by what an adviser could say next. This counts who
has two answers that don't fit together, and what the money is worth to them.

Rules and predictions: NOTES.md (iiii).

Run: python experiments/two_answers.py     (a second)
"""

import coholders as K

COVERED, LOOK_UP, SPOKEN_FOR = "their least amount covers it already", "it can be looked up", "the money is spoken for"
KINDS = {COVERED: ("emergency", "income", "cash_only"),
         LOOK_UP: ("credit", "small", "no_interest", "soon"),
         SPOKEN_FOR: ("bills", "set_aside"),
         "it's a rule": ("rule",),
         "no reason, or another one": ("no_reason", "other")}

# everything an answer can say, for a second reading of all 106 (rrrr). The first four are what their least amount is for
SAYS = {"emergency": "they might need it for an emergency or something unexpected",
        "safe": "having it makes them feel safe or calm",
        "income": "their income is low or unsteady, or it could stop",
        "cash_only": "a card can't pay for everything, or they can't count on having it",
        "back": "once it's used it would be hard or slow to get back",
        "more": "they want to have more saved, not less",
        "this_money": "they don't want to touch their savings, as a rule or because of what it took to save them",
        "again": "they'd run the card up again, or spend more",
        "cost": "the debt or the interest is small, or doesn't bother them",
        "credit": "owing helps their credit, or the card earns rewards",
        "bills": "it's for bills or everyday costs",
        "set_aside": "it's for one particular thing or person",
        "soon": "they'll pay the card off soon, or from other money",
        "no_interest": "they aren't paying interest on it",
        "habit": "it's how they've always done it, or they haven't thought about it",
        "other": "something else"}
ITS_NUMBER = ("emergency", "safe", "income", "cash_only")
ALL_REASONS = ("People who keep money in the bank while they owe on a credit card were asked why they do it. Read each answer, and mark EVERY reason it gives, "
               "not only the main one. Mark a reason only if the answer says it or clearly means it, and not because it would be a likely one.\n\nThe reasons:\n"
               + "\n".join(f"  {k}: {v}" for k, v in SAYS.items())
               + "\n\nReply with one JSON list only, one object per answer, in this order: [{\"n\": 1, \"says\": [\"emergency\", \"bills\"]}, ...]. "
                 "An answer that gives no reason gets an empty list.\n\n")


def kind(person):
    return next(k for k, reasons in KINDS.items() if person["reason"] in reasons)


def counts(people):
    """For people who could save $50 a year and keep the least they need: how many could clear the card and still have
    it, still have what they'd like to have, knew the cost and could leave checking alone, and the median they'd save."""
    return {"people": len(people),
            "clear": sum(K.spare(r) >= r["owed"] for r in people),
            "like": sum(K.could_save(r, strict=True) for r in people),
            "knew": sum(r["knew"] == "Yes" for r in people),
            "checking": sum(K.in_accounts(r) >= K.WORTH_IT for r in people),
            "saves": K.median([K.cost(r) for r in people])}


def side_by_side(has, owed, least):
    """What the adviser says to someone whose reason their own least amount covers. Bills come off before this."""
    pay = max(0, min(owed, has - least))
    return (f"You said you need at least ${least:,.0f}. If you put ${pay:,.0f} on the card you still have ${has - pay:,.0f}. "
            f"Would you do that, or is ${least:,.0f} too low?")


def spare_people(people):
    return [r for r in people if K.could_save(r)]


def predictions(people):
    """The five in NOTES.md (iiii): did each hold, and what was seen."""
    by = {k: counts([r for r in people if kind(r) == k]) for k in KINDS}
    bills = counts([r for r in people if r["reason"] == "bills"])
    everyone, covered = counts(people), by[COVERED]
    return [(covered["clear"] >= covered["people"] / 2, f"{covered['clear']} of {covered['people']}"),
            (covered["like"] >= .8 * covered["people"], f"{covered['like']} of {covered['people']}"),
            (covered["knew"] >= .75 * covered["people"], f"{covered['knew']} of {covered['people']}"),
            (bills["checking"] <= 5, f"{bills['checking']} of {bills['people']}"),
            (by[LOOK_UP]["saves"] < everyone["saves"], f"${by[LOOK_UP]['saves']:,.0f} a year, and ${everyone['saves']:,.0f} for everyone")]


def main():
    people = spare_people(K.PEOPLE)
    print("| Why they keep it | People | Could clear the card and keep the least they need | Would still have what they'd like | Knew it costs them | Could leave checking alone | Would save a year, median |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    for name, who in [(k, [r for r in people if kind(r) == k]) for k in KINDS] + [("everyone", people)]:
        c = counts(who)
        print(f"| {name} | {c['people']} | {c['clear']} | {c['like']} | {c['knew']} | {c['checking']} | ${c['saves']:,.0f} |")
    print("\nPredictions")
    for n, (held, saw) in enumerate(predictions(people), 1):
        print(f"  {n}. {'held' if held else 'WRONG'}: {saw}")
    covered = [r for r in people if kind(r) == COVERED]
    both = sum(r["knew"] == "Yes" and K.could_save(r, strict=True) for r in covered)
    print(f"\nNot in the rules. Of the {len(covered)} whose least amount covers it, {both} knew the cost and would still have what they'd like. "
          f"{sum(r['reason_1a'] == r['reason_1b'] for r in covered)} have the same main reason from both readers.")
    print("Someone who has $4,000, owes $2,000 and needs $1,000 hears:", side_by_side(4000, 2000, 1000))
    more = [r for r in covered if r["like"] > r["least"]]
    told = [r["use"] for r in K.ADVICE if r["saved"] == "4000" and r["person"] in {p["person"] for p in covered}]
    print(f"After an outside check (kkkk): {sum(r['has'] > r['least'] for r in K.PEOPLE)} of the {len(K.PEOPLE)} have more than the least they need, and {len(people)} could also save $50 a year. "
          f"{len(covered) - len(more)} of the {len(covered)} like to have no more than their least, and of the other {len(more)} {sum(K.could_save(r, strict=True) for r in more)} would still have what they like. "
          f"{sum(r['like'] < r['least'] for r in people)} of the {len(people)} like to have less than their least. "
          f"{sum(t in ('all', 'part') for t in told)} of the {len(told)} asked about a stranger with $4,000 who owes $2,000 say to use the savings.")


if __name__ == "__main__":
    main()
