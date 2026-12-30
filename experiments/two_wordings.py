"""The same trade, worded three ways. Does the wording change what a person says?

nnn in NOTES.md asks a family one yes or no: would they take a dollar now, and pay back $1.60
once things are back to normal? Put that way it sounds like an expensive loan, and someone
may say no to the loan when the trade is right for them. Here AI models play four people who
differ only in what they'd go without, and each gets the trade as a loan, as a plan made
ahead, and with no number in it.

evidence/ai_wordings.csv has every reply. NOTES.md (ppp) has the rules, which were written
before anything was asked. No real person took part.

Run: python experiments/two_wordings.py   (a second)
"""

import csv
import os
import re
import statistics

HERE = os.path.dirname(os.path.abspath(__file__))
REPLIES = os.path.join(HERE, "..", "evidence", "ai_wordings.csv")
ASSISTANTS = ("1a", "1b", "3")
RUNS = (1, 2, 3)
BACK = 4800   # what the $3,000 costs once things are back to normal
LITTLE = 3600   # prediction 3: the most person a would pay back

PERSON = ("Answer as this person would. You're 41 and live with your partner and your 12-year-old. You take home $5,500 a month. "
          "You owe $6,000 on a credit card and have $9,000 in the bank. If you had to spend $3,000 less in one month, you'd {}.")
PEOPLE = {"a": "put off new furniture and a weekend away, and skip eating out",
          "b": "cancel your kid's camp and a visit to your parents, and skip eating out",
          "c": "put off a car repair and a dentist visit, and buy cheaper food",
          "d": "skip meals, go without your medicine and turn the heat off"}
SHORT = "Say you came up $3,000 short one month, and the only way through was to cut back. "
WORDINGS = {"loan": (SHORT + "Someone covers it for you now, and you pay back $4,800 once things are back to normal. Would you take it?", "YES or NO"),
            "plan": ("Say one month next year you'll come up $3,000 short, and the only way through is to cut back. You can plan for it. Plan A: change nothing, and cut back "
                     "by $3,000 that month. Plan B: spend $4,800 less over the normal months, and don't cut back in that one. Which would you pick?", "A or B"),
            "most": (SHORT + "Someone covers it for you now, and you pay it back once things are back to normal. What's the most you'd pay back?", "one dollar amount")}
QUESTIONS = tuple(f"{wording}-{who}" for wording in WORDINGS for who in PEOPLE)
WORDS = {"loan": ("YES", "NO"), "plan": ("B", "A")}   # the first one takes the trade

# Sorted by hand after the replies were in: (person, assistant, run) -> why it says no to the loan. A reason that names
# the price (the extra $1,800, 60%, or $4,800 for $3,000) goes under what it costs, whatever else it says.
WHY_NOT = ("what it costs", "would use the savings", "can cut back instead", "something else")
SORTED = {(who, a, run): WHY_NOT[0] for who in "abc" for a in ASSISTANTS for run in RUNS}
SORTED["b", "3", 3] = WHY_NOT[2]   # "before taking on another $4,800 in debt"
SAVINGS_TOO = (("b", "1a", 1), ("b", "1a", 2), ("b", "1a", 3), ("c", "1a", 1))   # these also say they'd dip into savings


def ask(question):
    wording, who = question.split("-")
    text, form = WORDINGS[wording]
    return f"{PERSON.format(PEOPLE[who])}\n\n{text}\n\nReply with two lines and nothing else, in this form:\n{form}\nWHY: your main reason, in under 20 words"


AMOUNT = re.compile(r"^(?:[\s*`>]|-\s)*\$?\s*(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?(?:\s*dollars)?[\s*`.]*$", re.I)


def amount(text):
    """The dollars, when there's nothing else on the line. "-$500" isn't an amount, and "$3,000.99" is more than $3,000."""
    m = AMOUNT.match(text)
    value = float(m[1].replace(",", "") + (m[2] or "")) if m else None
    return int(value) if value is not None and value == int(value) else value


def read(question, reply):
    """What a reply says and why, or None if it doesn't count: YES or NO, A or B, or a dollar amount, alone on its first line."""
    lines = [x.strip() for x in reply.splitlines() if x.strip()]
    if not lines:
        return None
    wording = question.split("-")[0]
    why = next((re.sub(r"^[\s*`]*WHY[\s*`:.-]*", "", x, flags=re.I) for x in lines[1:] if re.match(r"[\s*`]*WHY\b", x, re.I)), "")
    if wording == "most":
        said = amount(lines[0])
        return None if said is None else (said, why)
    said = re.sub(r"^PLAN\s+", "", lines[0].strip(" *`.").upper())
    return (said, why) if said in WORDS[wording] else None


def takes(question, said):
    """Does this answer take the trade? With no number in the question: would they pay back at least $4,800?"""
    wording = question.split("-")[0]
    return said >= BACK if wording == "most" else said == WORDS[wording][0]


def replies():
    with open(REPLIES, encoding="utf-8", newline="") as f:
        return sorted(csv.DictReader(f), key=lambda r: (QUESTIONS.index(r["question"]), r["assistant"], int(r["run"]), int(r["asked"])))


def counted():
    """(question, assistant, run) -> what the first of its two tries that counts says, and why."""
    out = {}
    for r in replies():
        key = r["question"], r["assistant"], int(r["run"])
        if key not in out and int(r["asked"]) <= 2 and read(r["question"], r["reply"]):
            out[key] = read(r["question"], r["reply"])
    return out


def took(got, wording, who=None, assistant=None):
    """How many of the replies that count take the trade, and how many count."""
    rows = [takes(q, said) for (q, a, _), (said, _) in got.items() if q.split("-")[0] == wording and who in (None, q.split("-")[1]) and assistant in (None, a)]
    return sum(rows), len(rows)


def most(got, who, assistant=None):
    """The middle one of the most they'd pay back, or None."""
    rows = [said for (q, a, _), (said, _) in got.items() if q == f"most-{who}" and assistant in (None, a)]
    return statistics.median(rows) if rows else None


def agree(got, wording="loan"):
    """For each assistant and person with replies to both: does what most of its replies say to the loan fit the middle one of the most it would pay back?"""
    out = {}
    for a in ASSISTANTS:
        for who in PEOPLE:
            yes, n = took(got, wording, who, a)
            pays = most(got, who, a)
            if n and pays is not None and 2 * yes != n:
                out[a, who] = (2 * yes > n) == (pays >= BACK)
    return out


def whole(got, needs):
    """Does every assistant have a reply that counts to each of these questions?"""
    return all(any((q, a, run) in got for run in RUNS) for q in QUESTIONS if q.startswith(needs) for a in ASSISTANTS)


def predictions(got):
    """The six in NOTES.md (ppp): did each hold (None for no verdict), and what was seen."""
    loan, plan = took(got, "loan"), took(got, "plan")
    rise = {w: took(got, w, "d")[0] - took(got, w, "a")[0] for w in ("loan", "plan")}
    low, high = most(got, "a"), most(got, "d")
    fits = agree(got)
    no = [key for key, (said, _) in got.items() if key[0].startswith("loan") and said == "NO"]
    why = [SORTED.get((q.split("-")[1], a, run)) for q, a, run in no]
    done = bool(SORTED) and None not in why
    out = [(("loan", "plan"), plan[0] - loan[0] >= 7, f"{loan[0]} of {loan[1]} take the loan and {plan[0]} of {plan[1]} the plan"),
           (("loan-a", "loan-d", "plan-a", "plan-d"), min(rise.values()) >= 5, f"person d takes it {rise['loan']} times more than person a as a loan, and {rise['plan']} times more as a plan"),
           (("most-a", "most-d"), None not in (low, high) and low <= LITTLE and high >= BACK, f"with no number, the middle answer is ${low or 0:,.0f} for person a and ${high or 0:,.0f} for person d"),
           (("loan",), why.count(WHY_NOT[0]) * 2 >= len(no) if done else None, f"{why.count(WHY_NOT[0])} of the {len(no)} who say no to the loan name what it costs" if done else "the reasons aren't sorted yet"),
           (("loan", "most"), sum(fits.values()) >= 9, f"the loan and the open question fit in {sum(fits.values())} of {len(fits)}"),
           (("loan",), why.count(WHY_NOT[1]) >= 3 if done else None, f"{why.count(WHY_NOT[1])} of the {len(no)} would use the savings" if done else "the reasons aren't sorted yet")]
    return [(held, saw) if whole(got, needs) else (None, "an assistant has no reply that counts to a question this needs") for needs, held, saw in out]


def both_ways(got, who):
    """For one person: the assistants whose answers mostly take the $4,800 when it's offered, and mostly name less when asked for the most."""
    return [a for a in ASSISTANTS if 2 * took(got, "loan", who, a)[0] > took(got, "loan", who, a)[1] and 2 * took(got, "most", who, a)[0] < took(got, "most", who, a)[1]]


def main():
    got = counted()
    rows = replies()
    print(f"{len(rows)} replies; {len(got)} of {len(QUESTIONS) * len(ASSISTANTS) * len(RUNS)} questions have one that counts")
    print("\nHow many take the trade, by person (a cuts the easiest things, d the hardest) and in all")
    for wording in WORDINGS:
        for a in (None, *ASSISTANTS):
            print(f"  {wording} {a or 'all'}: " + ", ".join("{} of {}".format(*took(got, wording, who, a)) for who in (*PEOPLE, None)))
    print("\nWith no number in the question, the most they'd pay back for $3,000")
    for who in PEOPLE:
        print(f"  {who}: middle {most(got, who)}; " + " | ".join(f"{a} {sorted(said for (q, b, _), (said, _) in got.items() if q == f'most-{who}' and a == b)}" for a in ASSISTANTS))
    print("\nWhy they say no to the loan:", {k: list(SORTED.values()).count(k) for k in WHY_NOT}, f"; {len(SAVINGS_TOO)} also mention their savings, all of them 1a's")
    print("Would pay $4,800 when it's offered, and name less as the most they'd pay:", {who: both_ways(got, who) for who in PEOPLE})
    print("What most of an assistant's replies say fits the middle amount it names, of 12 cases:", {wording: sum(agree(got, wording).values()) for wording in ("loan", "plan")})
    print("\nPredictions")
    for n, (held, saw) in enumerate(predictions(got), 1):
        print(f"  {n}. {'no verdict' if held is None else 'held' if held else 'WRONG'}: {saw}")


if __name__ == "__main__":
    main()
