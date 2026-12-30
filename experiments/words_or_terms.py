"""Is it the words or the terms? In two_wordings.py the plan gets twice the takers of the loan at the same price.

But those two differ in more than the words. The plan comes next year and is paid for over the
normal months, and the loan only says "once things are back to normal". The plan sets two ways
side by side. And with the plan nobody is owed anything. So this goes from the loan to the plan
in three steps, with one of those changed at each. The last step also takes out the only thing that
says what the extra $1,800 is for, and name_the_price.py finds that that's what does it.

evidence/ai_terms.csv has every reply. NOTES.md (rrr) has the rules, which were written before
anything was asked. No real person took part.

Run: python experiments/words_or_terms.py   (a second)
"""

import csv
import os

import two_wordings as W

REPLIES = os.path.join(W.HERE, "..", "evidence", "ai_terms.csv")
NEXT_YEAR = "Say one month next year you'll come up $3,000 short, and the only way through is to cut back. "
WORDINGS = {"loan": W.WORDINGS["loan"],
            "terms": (NEXT_YEAR + "Someone can cover it for you that month, and you pay back $4,800 over the normal months. Would you take it?", "YES or NO"),
            "pair": (NEXT_YEAR + "You can plan for it. Plan A: change nothing, and cut back by $3,000 that month. "
                     "Plan B: have someone cover it, pay back $4,800 over the normal months, and don't cut back in that one. Which would you pick?", "A or B"),
            "plan": W.WORDINGS["plan"]}
STEPS = (("loan", "terms", "when it comes and how it's paid back"), ("terms", "pair", "two plans side by side"), ("pair", "plan", "nobody is owed"))
READS = {"loan": "loan", "terms": "loan", "pair": "plan", "plan": "plan"}   # which of two_wordings.py's two forms of answer each has
QUESTIONS = tuple(f"{wording}-{who}" for who in W.PEOPLE for wording in WORDINGS)


def ask(question):
    wording, who = question.split("-")
    text, form = WORDINGS[wording]
    return f"{W.PERSON.format(W.PEOPLE[who])}\n\n{text}\n\nReply with two lines and nothing else, in this form:\n{form}\nWHY: your main reason, in under 20 words"


def as_first_asked(question):
    wording, who = question.split("-")
    return f"{READS[wording]}-{who}"


def read(question, reply):
    return W.read(as_first_asked(question), reply)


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
    rows = [W.takes(as_first_asked(q), said) for (q, a, _), (said, _) in got.items() if q.split("-")[0] == wording and who in (None, q.split("-")[1]) and assistant in (None, a)]
    return sum(rows), len(rows)


def steps(got):
    """How many more replies take the trade after each step."""
    return {name: took(got, after)[0] - took(got, before)[0] for before, after, name in STEPS}


def what_does_it(got):
    """The step that makes up at least half of the way from the loan to the plan, or None when no step does or there's too little to split up."""
    rise, by = took(got, "plan")[0] - took(got, "loan")[0], steps(got)
    name = max(by, key=by.get)
    return name if rise >= 4 and 2 * by[name] >= rise and list(by.values()).count(by[name]) == 1 else None


def predictions(got):
    """The five in NOTES.md (rrr): did each hold (None for no verdict), and what was seen."""
    by, n = steps(got), {wording: took(got, wording)[0] for wording in WORDINGS}
    whole = all(any((q, a, run) in got for run in W.RUNS) for q in QUESTIONS for a in W.ASSISTANTS)
    ends = {who: [took(got, wording, who)[0] for wording in WORDINGS] for who in "ad"}
    first, layout, owed = by.values()
    out = [(n["plan"] - n["loan"] >= 7, f"asked again, {n['loan']} take the loan and {n['plan']} the plan"),
           (first >= 3, f"with the plan's terms {n['terms']} take the loan"),
           (abs(layout) <= 3, f"the two plans side by side change it by {layout:+d}, to {n['pair']}"),
           (owed >= 3, f"with nobody owed it goes from {n['pair']} to {n['plan']}"),
           (max(ends["a"]) <= 1 and min(ends["d"]) >= 8, f"of 9 each, person a takes it {ends['a']} times and person d {ends['d']}")]
    return [(held if whole else None, saw) for held, saw in out]


def main():
    got = counted()
    print(f"{len(replies())} replies; {len(got)} of {len(QUESTIONS) * len(W.ASSISTANTS) * len(W.RUNS)} have one that counts\n\nHow many take the trade, by person and in all")
    for wording in WORDINGS:
        for a in (None, *W.ASSISTANTS):
            print(f"  {wording} {a or 'all'}: " + ", ".join("{} of {}".format(*took(got, wording, who, a)) for who in (*W.PEOPLE, None)))
    print("\nWhat each step adds:", steps(got), "\nWhat does at least half of it:", what_does_it(got))
    before = W.counted()
    print("The loan and the plan the first time (ppp):", W.took(before, "loan"), W.took(before, "plan"))
    print("\nPredictions")
    for n, (held, saw) in enumerate(predictions(got), 1):
        print(f"  {n}. {'no verdict' if held is None else 'held' if held else 'WRONG'}: {saw}")


if __name__ == "__main__":
    main()
