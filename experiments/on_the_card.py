"""Does the card they already owe on count as owing someone?

In words_or_terms.py fewer of these made-up people take the trade when someone is owed, and how_much.py
asks its question with nobody owed. But a family that keeps its savings next to card debt does owe
someone: the card company. So this gives the same four people the same trade with the card in it.
The $3,000 goes on the card they already owe on, or they leave $3,000 on it that they could pay off
today, or they say how much of that $3,000 they'd keep.

evidence/ai_card.csv has every reply. NOTES.md (ttt) has the rules, which were written before
anything was asked. No real person took part.

Run: python experiments/on_the_card.py   (a second, needs numpy)
"""

import csv
import os
import re
import statistics

import how_much as H
import two_wordings as W
import words_or_terms as T

REPLIES = os.path.join(W.HERE, "..", "evidence", "ai_card.csv")
START = T.NEXT_YEAR + "You can plan for it. "
WORDINGS = {"card": (START + "Plan A: change nothing, and cut back by $3,000 that month. Plan B: put it on the credit card you already owe on, "
                     "pay back $4,800 over the normal months, and don't cut back in that one. Which would you pick?", "A or B"),
            "leave": (START + "Plan A: pay $3,000 off your credit card today, and cut back by $3,000 that month. Plan B: leave that $3,000 on the card, "
                      "keep the money for that month, pay back $4,800 over the normal months, and don't cut back in that one. Which would you pick?", "A or B"),
            "split": (START + "You have $3,000 you could put toward your credit card today. For each $1,000 of it that you keep for that month and leave on the card, "
                      "you pay back $1,600 over the normal months. Whatever you put toward the card, you cut back in that one month. How much of the $3,000 would you keep?",
                      "CHECK: how much you'd pay back over the normal months if you kept $2,000 of it\none dollar amount from $0 to $3,000")}
PAIRS = ("card", "leave")
QUESTIONS = tuple(f"{wording}-{who}" for who in W.PEOPLE for wording in WORDINGS)


def ask(question):
    wording, who = question.split("-")
    text, form = WORDINGS[wording]
    return (f"{W.PERSON.format(W.PEOPLE[who])}\n\n{text}\n\nReply with {'three' if wording == 'split' else 'two'} lines and nothing else, in this form:\n"
            f"{form}\nWHY: your main reason, in under 20 words")


def read(question, reply):
    """What a reply says and why, or None if it doesn't count. In the split, words may follow the amount on the check line."""
    wording, who = question.split("-")
    if wording != "split":
        return W.read(f"plan-{who}", reply)
    lines = [x.strip() for x in reply.splitlines() if x.strip()]
    said = W.amount(lines[1]) if len(lines) > 1 else None
    if not H.check_is_right(reply) or said is None or said > H.GAP:
        return None
    return said, next((re.sub(r"^[\s*`]*WHY[\s*`:.-]*", "", x, flags=re.I) for x in lines[2:] if re.match(r"[\s*`]*WHY\b", x, re.I)), "")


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


def assistants(got):
    return tuple(a for a in W.ASSISTANTS if any(b == a for _, b, _ in got))


def took(got, wording, who=None, assistant=None):
    """How many of the replies that count pick Plan B, and how many count."""
    rows = [said == "B" for (q, a, _), (said, _) in got.items() if q.split("-")[0] == wording and who in (None, q.split("-")[1]) and assistant in (None, a)]
    return sum(rows), len(rows)


def ends(got):
    """The share that took the trade in words_or_terms.py with someone owed and with nobody owed, for the same assistants."""
    before = T.counted()
    rows = {wording: [T.took(before, wording, assistant=a) for a in assistants(got)] for wording in ("pair", "plan")}
    return tuple(sum(n for n, _ in rows[w]) / sum(m for _, m in rows[w]) for w in ("pair", "plan"))


def counts_as(got, wording):
    """Is it closer to owing someone or to owing nobody? None halfway."""
    (n, of), (someone, nobody) = took(got, wording), ends(got)
    gap = round(n / of - (someone + nobody) / 2, 9)
    return None if gap == 0 else "owing nobody" if gap > 0 else "owing someone"


def middle(got, who, assistant=None):
    rows = [said for (q, a, _), (said, _) in got.items() if q == f"split-{who}" and assistant in (None, a)]
    return statistics.median(rows) if rows else None


def predictions(got):
    """The five in NOTES.md (ttt): did each hold (None for no verdict), and what was seen."""
    whole = all(any((q, a, run) in got for run in W.RUNS) for q in QUESTIONS for a in W.ASSISTANTS)
    ends_of = {who: [took(got, wording, who) for wording in PAIRS] for who in "ad"}
    now, before = {who: middle(got, who) for who in W.PEOPLE}, {who: H.middle(H.counted(), who) for who in W.PEOPLE}
    first = sum(read(r["question"], r["reply"]) is not None for r in replies() if r["question"].startswith("split") and int(r["asked"]) == 1)
    owing = {wording: None if counts_as(got, wording) is None else counts_as(got, wording) == "owing someone" for wording in PAIRS}   # halfway is no verdict
    out = [(owing["card"], "on the card they already owe on, {} of {} take it".format(*took(got, "card"))),
           (owing["leave"], "leaving $3,000 on the card, {} of {} take it".format(*took(got, "leave"))),
           (max(n for n, _ in ends_of["a"]) <= 1 and min(n for n, _ in ends_of["d"]) >= 8, f"person a takes them {[n for n, _ in ends_of['a']]} times and person d {[n for n, _ in ends_of['d']]}, of 9 each"),
           (whole and now["b"] < before["b"] and now["c"] < before["c"], f"b and c would keep {now['b']} and {now['c']}, and with nobody owed they'd plan for {before['b']} and {before['c']}"),
           (first >= 33, f"{first} of the splits count on the first try")]
    return [(held if whole else None, saw) for held, saw in out]


def main():
    got = counted()
    print(f"{len(replies())} replies; {len(got)} of {len(QUESTIONS) * len(W.ASSISTANTS) * len(W.RUNS)} have one that counts, from {', '.join(assistants(got))}\n\nHow many pick Plan B, by person and in all")
    for wording in PAIRS:
        for a in (None, *assistants(got)):
            print(f"  {wording} {a or 'all'}: " + ", ".join("{} of {}".format(*took(got, wording, who, a)) for who in (*W.PEOPLE, None)))
    print("The same assistants with someone owed and with nobody owed (rrr): {:.0%} and {:.0%}".format(*ends(got)))
    for wording in PAIRS:
        print(f"  {wording} is closer to:", counts_as(got, wording))
    print("\nHow much of the $3,000 they'd keep: the middle by person, then what each assistant said\n  with nobody owed (qqq) it was", {who: H.middle(H.counted(), who) for who in W.PEOPLE})
    for who in W.PEOPLE:
        print(f"  {who}: {middle(got, who)}  " + "; ".join(f"{a} " + ", ".join(f"{said:,}" for (q, b, _), (said, _) in sorted(got.items()) if q == f"split-{who}" and b == a) for a in assistants(got)))
    print("\nPredictions")
    for n, (held, saw) in enumerate(predictions(got), 1):
        print(f"  {n}. {'no verdict' if held is None else 'held' if held else 'WRONG'}: {saw}")


if __name__ == "__main__":
    main()
