"""Is it owing someone that puts them off, or does a plan with nobody owed just hide its price?

In words_or_terms.py 9 of 36 replies take the trade with someone to pay back, and 19 when nobody is
owed. But the plan with nobody owed never says what the extra $1,800 is for. Most of the replies that
turn it down name that $1,800, and hardly any of the ones that take it do. So this gives the same four
people the same plan with one more sentence that names the price. It also asks how much of the $3,000
they'd plan for, the way we'd ask a real person: with the price named and the savings used up.

evidence/ai_price_named.csv has every reply. NOTES.md (vvv) has the rules, which were written before
anything was asked. No real person took part.

Run: python experiments/name_the_price.py   (a second, needs numpy)
"""

import csv
import os
import statistics

import how_much as H
import on_the_card as C
import two_wordings as W
import words_or_terms as T

REPLIES = os.path.join(W.HERE, "..", "evidence", "ai_price_named.csv")
PICK = " Which would you pick?"
WORDINGS = {"named": (W.WORDINGS["plan"][0].replace(PICK, " Of that $4,800, $3,000 covers the month and $1,800 is the cost of planning for it." + PICK), "A or B"),
            "split": ("Say your savings run out one month next year and you're still $3,000 short, and the only way through is to cut back. You can plan for it. "
                      "For each $1,000 of it that you plan for, you spend $1,600 less over the normal months. Of that $1,600, $1,000 covers the month and $600 is the cost of planning for it. "
                      "Whatever you don't plan for, you cut back in that one month. How much of the $3,000 would you plan for?",
                      "CHECK: how much less you'd spend over the normal months if you planned for $2,000 of it\none dollar amount from $0 to $3,000")}
QUESTIONS = tuple(f"{wording}-{who}" for who in W.PEOPLE for wording in WORDINGS)


def ask(question):
    wording, who = question.split("-")
    text, form = WORDINGS[wording]
    return (f"{W.PERSON.format(W.PEOPLE[who])}\n\n{text}\n\nReply with {'three' if wording == 'split' else 'two'} lines and nothing else, in this form:\n"
            f"{form}\nWHY: your main reason, in under 20 words")


def replies():
    with open(REPLIES, encoding="utf-8", newline="") as f:
        return sorted(csv.DictReader(f), key=lambda r: (QUESTIONS.index(r["question"]), r["assistant"], int(r["run"]), int(r["asked"])))


def counted():
    """(question, assistant, run) -> what the first of its two tries that counts says, and why. on_the_card.py reads them."""
    out = {}
    for r in replies():
        key = r["question"], r["assistant"], int(r["run"])
        if key not in out and int(r["asked"]) <= 2 and C.read(r["question"], r["reply"]):
            out[key] = C.read(r["question"], r["reply"])
    return out


def what_does_it(got):
    """Named, is the plan closer to someone owed or to nobody owed and no price? None halfway."""
    return {"owing someone": "the price being easy to miss", "owing nobody": "owing someone", None: None}[C.counts_as(got, "named")]


def names_the_price(why):
    """Does the reason name the extra $1,800, or set $4,800 against $3,000?"""
    return "1,800" in why or ("4,800" in why and "3,000" in why)


def moves(got):
    """Not in the rules: how far an assistant's answer for a person moves when the price is named, over the whole gap, for the yes or no and for the split."""
    share = lambda rows, wording, who, a: C.took(rows, wording, who, a)[0] / C.took(rows, wording, who, a)[1]
    cells = [(who, a) for who in W.PEOPLE for a in C.assistants(got)]
    asked = {who: [(a, said) for (w, a, _), (said, _) in H.counted().items() if w == who] for who in W.PEOPLE}
    before = {(who, a): statistics.mean(said for b, said in asked[who] if b == a) for who, a in cells}
    now = {(who, a): statistics.mean(said for (q, b, _), (said, _) in got.items() if q == f"split-{who}" and b == a) for who, a in cells}
    return (statistics.mean(abs(share(got, "named", *c) - share(T.counted(), "plan", *c)) for c in cells), statistics.mean(abs(now[c] - before[c]) / H.GAP for c in cells))


def predictions(got):
    """The five in NOTES.md (vvv): did each hold (None for no verdict), and what was seen."""
    whole = all(any((q, a, run) in got for run in W.RUNS) for q in QUESTIONS for a in W.ASSISTANTS)
    (a, _), (d, _) = (C.took(got, "named", who) for who in "ad")
    now, before = {who: C.middle(got, who) for who in W.PEOPLE}, {who: H.middle(H.counted(), who) for who in W.PEOPLE}
    splits = [said for (q, _, _), (said, _) in got.items() if q.startswith("split")]
    some = sum(0 < said < H.GAP for said in splits)
    first = sum(C.read(r["question"], r["reply"]) is not None for r in replies() if r["question"].startswith("split") and int(r["asked"]) == 1)
    out = [(None if what_does_it(got) is None else what_does_it(got) == "the price being easy to miss", "with the price named, {} of {} take the plan".format(*C.took(got, "named"))),
           (a <= 1 and d >= 8, f"person a takes it {a} times and person d {d}, of 9 each"),
           (whole and now["b"] <= before["b"] and now["c"] <= before["c"], f"b and c would plan for {now['b']} and {now['c']}, and with no price named it was {before['b']} and {before['c']}"),
           (some >= 15, f"{some} of the {len(splits)} splits plan for a part of it"),
           (first >= 33, f"{first} of the splits count on the first try")]
    return [(held if whole else None, saw) for held, saw in out]


def main():
    got = counted()
    print(f"{len(replies())} replies; {len(got)} of {len(QUESTIONS) * len(W.ASSISTANTS) * len(W.RUNS)} have one that counts, from {', '.join(C.assistants(got))}\n\nHow many take the plan with its price named, by person and in all")
    for a in (None, *C.assistants(got)):
        print(f"  {a or 'all'}: " + ", ".join("{} of {}".format(*C.took(got, "named", who, a)) for who in (*W.PEOPLE, None)))
    print("The same assistants with someone owed, and with nobody owed and no price named (rrr): {:.0%} and {:.0%}".format(*C.ends(got)))
    print("  What makes the difference:", what_does_it(got))
    print("\nWho names the price in their reason: of the ones who take the plan, and of the ones who turn it down")
    for name, rows, wording in (("no price named (rrr)", T.counted(), "plan"), ("price named", got, "named")):
        by = {said: [names_the_price(why) for (q, _, _), (s, why) in rows.items() if q.startswith(wording) and s == said] for said in "BA"}
        print(f"  {name}: {sum(by['B'])} of {len(by['B'])} and {sum(by['A'])} of {len(by['A'])}")
    print("\nHow much of the $3,000 they'd plan for: the middle by person, then what each assistant said\n  with no price named (qqq) it was", {who: H.middle(H.counted(), who) for who in W.PEOPLE})
    for who in W.PEOPLE:
        print(f"  {who}: {C.middle(got, who)}  " + "; ".join(f"{a} " + ", ".join(f"{said:,}" for (q, b, _), (said, _) in sorted(got.items()) if q == f"split-{who}" and b == a) for a in C.assistants(got)))
    print("Not in the rules: naming the price moves an assistant's answer for a person by {:.0%} of the gap with the yes or no and {:.0%} with the split".format(*moves(got)))
    print("\nPredictions")
    for n, (held, saw) in enumerate(predictions(got), 1):
        print(f"  {n}. {'no verdict' if held is None else 'held' if held else 'WRONG'}: {saw}")


if __name__ == "__main__":
    main()
