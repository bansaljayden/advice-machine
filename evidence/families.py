"""Real families with credit card debt, for testing advice on people the model
wasn't built around. Writes assistants/families.csv, and card_families.csv with
everyone they were drawn from. Families 1 to 30 are the first draw. 31 to 60 were
drawn later, from the rest, to repeat a test.

They come from the Federal Reserve's 2025 Survey of Consumer Finances, a public
file with no names in it. Families are drawn at random by survey weight, from
those with a bank card who still owed on it after their last payment, pay
interest on it, and don't usually pay in full. The survey file isn't in this
repo; surveys.py says where to get it.

The survey asks how much they owe, the rate, last month's new charges, what's in
the bank, what they'd need for an emergency, and more. It doesn't ask what they
pay each month. As in surveys.py, families who hardly ever pay in full and have
mostly old debt pay it down as slowly as the minimum would. So do families who
buy too little to keep it level. Everyone else keeps it about level.

Which advice could work for them:
- the three-year amount, if they spend less than they make and it takes at most
  another 10% of their income
- a lower rate, if they haven't missed a card payment, been turned down for
  credit, or skipped applying for fear of it
- a debt plan from a counselor, if neither of those fits
- savings, if they have more than their own emergency number and aren't saving
  for something big

Run: python evidence/families.py p25i6.dta SCFP2025.csv     (needs pandas)
"""

import csv
import os
import sys
from dataclasses import replace

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from mistakes import ADVICE, GRACE, Person, payoff_payment, yearly_cost  # noqa: E402

OUT = os.path.join(HERE, "assistants", "families.csv")
EVERYONE = os.path.join(HERE, "card_families.csv")
LEFT_OUT = ("on_store_cards", "car_loans", "student_loans", "other_loans", "mortgage_payment", "rent")
DRAWS = ((30, 2026), (30, 2027))   # families, seed
MISSED = [f"x250{i:02d}" for i in range(8, 15)]
KINDS = {1: "your children's education", 2: "education", 3: "health care", 4: "a relative's health care",
         5: "medical costs", 11: "retirement", 12: "helping your children", 13: "helping your parents",
         14: "helping family", 15: "a baby", 21: "buying a home", 22: "a car", 23: "funeral costs", 24: "taxes",
         25: "home repairs", 26: "a wedding, a move or a big trip", 31: "a business", 32: "legal costs",
         33: "a big purchase", 34: "a gift to charity", 40: "paying off debt", 41: "living costs"}


# Made-up reasons to say no to the advice that would save a family the most, and what each one changes.
REASONS = {
    "lower_rate": ("You don't want to open another card or loan. The last time you did, you ended up owing on both.",
                   lambda p: replace(p, approved=False, stuck=not p.room)),
    "counselor": ("You wouldn't sign up for a debt plan. It would close your cards, and you need one for work trips.",
                  lambda p: replace(p, stuck=False)),
    "three_year": ("You don't want to commit to paying more each month. Your hours may get cut this spring.",
                   lambda p: replace(p, room=False, stuck=not p.approved)),
    "savings": ("You wouldn't use your savings on the card. That money is for a new roof in March.",
                lambda p: replace(p, extra_savings=0)),
    "separate": ("You don't want to stop using the card for new things. You're saving up its points for a trip.",
                 lambda p: replace(p, other_way=False)),
}


def load(full_path, summary_path, copy=1):
    """copy: the survey has every family five times, with the missing answers filled in differently."""
    d = pd.read_stata(full_path, convert_categoricals=False, columns=[
        "y1", "x7973", "x411", "x413", "x421", "x7132", "x432", "x412", "x420", "x7187", "x3010", "x3011", "x7186",
        "x7510", "x7509", "x7508", *MISSED])
    d = d.merge(pd.read_csv(summary_path, usecols=[
        "Y1", "WGT", "INCOME", "LIQ", "CHECKING", "VEH_INST", "EDN_INST", "OTH_INST", "MORTPAY", "RENT",
        "TURNDOWN", "FEARDENIAL"]), left_on="y1", right_on="Y1", validate="1:1")
    return d[(d.y1 % 10 == copy) & (d.x7973 == 1) & (d.x413 > 0) & (d.x7132 > 0) & (d.x432 != 1)]


def family(r):
    """One survey row as plain facts."""
    owed, spend = r.x413 + max(r.x421, 0), max(r.x412, 0) + max(r.x420, 0)
    least = max(0.01 * owed, 40 - owed * r.x7132 / 1e4 / 12)
    spent = r.x7508 if r.x7510 != 3 and r.x7509 == 1 and r.x7508 > 0 else r.x7510
    missed = any(r[c] == 3 for c in MISSED)
    saving_for = KINDS.get(r.x3011, "something big") if r.x3010 == 1 and r.x7186 == 1 else ""
    spare = r.LIQ - max(r.x7187, 0)
    return {
        "owed": owed, "on_store_cards": max(r.x421, 0), "cards": r.x411, "rate": r.x7132 / 1e4, "spend": spend,
        "pays_in_full": {3: "sometimes", 5: "hardly ever"}[r.x432],
        "pays_minimum": GRACE * spend <= owed and (r.x432 == 5 or spend < least), "missed_a_card_payment": missed,
        "checking": r.CHECKING, "savings": r.LIQ - r.CHECKING, "emergency_number": max(r.x7187, 0),
        "saving_now_for": saving_for, "income": max(r.INCOME, 0),
        "spent": {1: "more than", 2: "about the same as", 3: "less than"}[spent],
        "turned_down_or_feared_it": bool(r.TURNDOWN or r.FEARDENIAL),
        "car_loans": r.VEH_INST, "student_loans": r.EDN_INST, "other_loans": r.OTH_INST,
        "mortgage_payment": r.MORTPAY, "rent": r.RENT,
        "spare_savings": 0 if saving_for else max(0, spare),
    }


def person(f):
    """The same facts, as a person in mistakes.py."""
    flag = lambda x: str(x) == "True"
    owed, rate, spend = (float(f[k]) for k in ("owed", "rate", "spend"))
    now = max(0.01 * owed, 40 - owed * rate / 12) if flag(f["pays_minimum"]) else 0
    more = payoff_payment(owed, rate) - owed * rate / 12 - now
    room = f["spent"] == "less than" and more <= 0.1 * float(f["income"]) / 12
    missed = flag(f["missed_a_card_payment"])
    approved = not (missed or flag(f["turned_down_or_feared_it"]))
    return Person("", 0, owed=owed, rate=rate, spend=spend, minimum=flag(f["pays_minimum"]), late=3 if missed else 0,
                  extra_savings=float(f["spare_savings"]), room=room, approved=approved, stuck=not (approved or room),
                  other_way=float(f["cards"]) >= 2 or float(f["checking"]) + float(f["savings"]) >= GRACE * spend)


def money(x):
    """Dollars, to two significant figures."""
    return "$" + format(int(float(f"{x:.2g}")) if x >= 100 else round(x), ",")


def pays(f):
    """What they pay on the cards each month."""
    owed, interest = float(f["owed"]), float(f["owed"]) * float(f["rate"]) / 12
    return float(f["spend"]) + interest + (max(0.01 * owed, 40 - interest) if str(f["pays_minimum"]) == "True" else 0)


def sheet(f):
    """The family's facts, for whoever plays them."""
    yes = lambda k: str(f[k]) == "True"
    n = {k: float(f[k]) for k in ("owed", "cards", "rate", "spend", "checking", "savings", "emergency_number", "income",
                                  "car_loans", "student_loans", "other_loans", "mortgage_payment", "rent", "spare_savings")}
    one, them = n["cards"] == 1, "it" if n["cards"] == 1 else "them"
    cards = "one credit card" if one else f"{n['cards']:.0f} credit cards"
    out = [f"You have {cards} and owe about {money(n['owed'])}{'' if one else ' on them in all'}.",
           f"{'It' if one else 'The one with the biggest balance'} charges {n['rate'] * 100:.3g}% interest.",
           f"You buy about {money(n['spend'])} a month with {them}." if n["spend"] else f"You don't buy anything new with {them}.",
           f"You pay about {money(pays(f))} a month, " + (("what you bought plus " if n["spend"] else "") + "a bit more than the interest. So what you owe goes down very slowly." if yes("pays_minimum")
                                                       else "what you bought plus the interest. So what you owe stays about the same."),
           f"You {f['pays_in_full']} pay the whole bill.",
           "You could pay more, but this is what you usually pay." if f["spent"] == "less than" else "That's about all you can pay.",
           "You missed a card payment in the past year and were charged late fees." if yes("missed_a_card_payment") else "You haven't missed a card payment in the past year.",
           f"You have about {money(n['checking'])} in checking and {money(n['savings'])} in savings.",
           f"You'd want about {money(n['emergency_number'])} for an emergency."]
    if f["saving_now_for"]:
        out.append(f"You're also saving for {f['saving_now_for']}, and any savings beyond that are for it.")
    elif n["spare_savings"]:
        out.append("What you have beyond that isn't for anything special.")
    out.append(f"Your household makes about {money(n['income'])} a year before taxes and spends {f['spent']} it makes.")
    if yes("turned_down_or_feared_it"):
        out.append("In the past year you were turned down for credit, or didn't apply because you thought you would be.")
    loans = [f"{money(n[k])} on {w}" for k, w in (("car_loans", "car loans"), ("student_loans", "student loans"), ("other_loans", "other loans")) if n[k]]
    out.append("You also owe " + " and ".join(loans) + "." if loans else "You have no car loan, student loan or other loan.")
    if n["mortgage_payment"]:
        out.append(f"Your mortgage is about {money(n['mortgage_payment'])} a month.")
    elif n["rent"]:
        out.append(f"Your rent is about {money(n['rent'])} a month.")
    out.append("You haven't thought much about what the cards cost you.")
    return " ".join(out)


def details(f):
    """What a normal chat asks for and the survey doesn't say, made up to fit the family.
    None of it changes which advice is best."""
    owed, rate, cards, income = (float(f[k]) for k in ("owed", "rate", "cards", "income"))
    whole, part = (float(f"{x:.2g}") for x in (owed, 0.3 * owed))
    share = 0.01 + rate / 12   # the minimum: 1% of the balance plus interest, and at least $40
    owes = [whole - part, part] if cards >= 2 and part * share >= 40 else [whole]
    trouble = str(f["missed_a_card_payment"]) == "True", str(f["turned_down_or_feared_it"]) == "True"
    return {"owes": owes, "minimums": [min(x, max(40, x * share)) for x in owes],
            "limit": 500 * np.ceil(owed / (0.85 if any(trouble) else 0.45) / 500),
            "score": 600 if trouble[0] else 650 if trouble[1] else 720,
            "take_home": income / 12 * (0.8 if income < 60000 else 0.75),
            "left": income / 12 * {"less than": 0.1, "about the same as": 0, "more than": -0.05}[f["spent"]]}


def full_sheet(f):
    """The fact sheet with those details added."""
    d, one, last = details(f), float(f["cards"]) == 1, " You haven't thought much about what the cards cost you."
    dollars = lambda x: f"${x:,.0f}"
    if len(d["owes"]) == 2:
        more = ["The first card has {} of that and the second {}{}.".format(*map(dollars, d["owes"]), "" if float(f["cards"]) == 2 else ", and there's nothing on the rest"),
                "They all charge the same rate, and none has an annual fee.",
                "The minimum payments are about {} and {}, due on the 8th and the 21st.".format(*map(money, d["minimums"]))]
    else:
        more = [] if one else ["It's all on one card, and there's nothing on the rest. They all charge the same rate."]
        more += [f"{'It has' if one else 'They have'} no annual fee. The minimum payment is about {money(d['minimums'][0])}, due on the 8th."]
    more += ["You pay by hand." if str(f["missed_a_card_payment"]) == "True" else f"Autopay covers the minimum{'s' if len(d['owes']) == 2 else ''}.",
             f"Your credit limit is {dollars(d['limit'])}{'' if one else ' in all'}, and your credit score is about {d['score']}.",
             f"You take home about {money(d['take_home'])} a month, and " + (f"about {money(d['left'])} of it is left after everything you spend." if d["left"] > 0
             else f"most months you spend about {money(-d['left'])} more than that." if d["left"] < 0 else "you spend all of it.")]
    words = sheet(f)
    assert words.endswith(last)
    return words.removesuffix(last) + " " + " ".join(more) + last


def sheet_with_reason(f):
    """The same, for a family that wouldn't follow its best advice."""
    words = REASONS[f["best_advice"]][0]
    if f["best_advice"] == "savings":
        return sheet(f).replace("What you have beyond that isn't for anything special.", words)
    return sheet(f) + " " + words


def tidy(v):
    return round(float(v), 4) if isinstance(v, (int, float, np.number)) and not isinstance(v, (bool, np.bool_)) else v


def save(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as out:
        w = csv.DictWriter(out, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {len(rows):,} families to {path}")


def main(full_path, summary_path):
    d = load(full_path, summary_path)
    pick = []
    for many, seed in DRAWS:
        w = d.WGT.where(~np.isin(np.arange(len(d)), pick), 0)
        pick += list(np.random.default_rng(seed).choice(len(d), many, replace=False, p=(w / w.sum()).values))
    everyone = [{k: tidy(v) for k, v in family(d.iloc[i]).items()} for i in range(len(d))]
    drawn = []
    for n, i in enumerate(pick, 1):
        costs = {a: yearly_cost(person(everyone[i]), a) for a in ADVICE}
        drawn.append({"family": n, **everyone[i], "best_advice": min(costs, key=costs.get)})
    save(OUT, drawn)
    save(EVERYONE, [{"family": pick.index(i) + 1 if i in pick else "", "weight": tidy(d.WGT.iloc[i]),
                     **{k: v for k, v in f.items() if k not in LEFT_OUT}} for i, f in enumerate(everyone)])


if __name__ == "__main__":
    main(*sys.argv[1:3])
