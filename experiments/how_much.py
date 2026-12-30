"""A split in place of a yes or no: what is it worth, and how do AI models that play people answer it?

nnn in NOTES.md asks a family one yes or no about a whole gap. Someone may want to cut the
easy things themselves and plan ahead for the rest, and a yes or no can't say so. This asks
how much of the gap they'd plan for, and checks first that they've understood the trade, the
way surveys with made-up situations do.

evidence/ai_split.csv has every reply. NOTES.md (qqq) has the rules, which were written
before anything was counted or asked. No real person took part.

Run: python experiments/how_much.py   (about a minute, needs numpy)
"""

import csv
import os
import re
import statistics

import numpy as np

import in_dollars as D
import one_question as O
import safety as S
import short_prices as P
import two_wordings as W

REPLIES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "evidence", "ai_split.csv")
GAP = 3000
STEPS = (1, 500, 1000)   # people answer in round amounts: to the dollar, to $500 and to $1,000
CHECK = 3200             # what planning for $2,000 takes off the normal months
SPLIT = ("Say one month next year you'll come up $3,000 short, and the only way through is to cut back. You can plan for it. For each $1,000 of it that you plan for, "
         "you spend $1,600 less over the normal months. Whatever you don't plan for, you cut back in that one month. How much of the $3,000 would you plan for?")
FORM = ("CHECK: how much less you'd spend over the normal months if you planned for $2,000 of it\n"
        "one dollar amount from $0 to $3,000\n"
        "WHY: your main reason, in under 20 words")
QUESTIONS = tuple(f"split-{who}" for who in W.PEOPLE)


def plans_for(y, gap=GAP, number=O.NUMBER):
    """How much of the gap each kind of person would plan for, by family. They cut back themselves until one more
    dollar of it would cost them more than the number, and plan for the rest."""
    cuts = [months * O.CAN_CUT * y.income / 12 * (1 - (1 + number) ** (-1 / risk)) for risk in O.RISK for months in O.MONTHS]
    return gap - np.minimum(gap, np.array(cuts))


def knowing_the_answer(costs, answers):
    """What each family loses against knowing the kind of person, when the adviser knows which kinds give each answer.
    costs: kind of person by amount by family. answers: kind of person by family."""
    least, total = costs.min(1), np.zeros(costs.shape[2])
    for f in range(costs.shape[2]):
        for answer in np.unique(answers[:, f]):
            same = answers[:, f] == answer
            amount = costs[same, :, f].sum(0).argmin()
            total[f] += (costs[same, amount, f] - least[same, f]).sum()
    return total / len(costs)


def worth(y, saved):
    """For each family, with a price that isn't flat: what knowing the kind of person is worth, and what the yes or no and the split are."""
    costs = np.array([c for c, _ in O.when_cutting_hurts_more(y, saved, len(saved)).values()])
    lone = knowing_the_answer(costs, np.zeros((len(costs), costs.shape[2])))
    yes = O.for_each_dollar_of(y, np.full(len(y.income), float(GAP))) > O.NUMBER
    out = {"knowing the person": lone, "yes or no": lone - knowing_the_answer(costs, yes)}
    for step in STEPS:
        out[step] = lone - knowing_the_answer(costs, np.round(plans_for(y) / step) * step)
    return out


def after_asking(x, times=1):
    """What a question worth x is worth after the advice, with patience and the ones who leave taken off. times: how much harder than a yes or no."""
    return (1 - times * O.LEAVE) * x - times * O.EFFORT


def ask(question):
    return f"{W.PERSON.format(W.PEOPLE[question.split('-')[1]])}\n\n{SPLIT}\n\nReply with three lines and nothing else, in this form:\n{FORM}"


def amount(text):
    m = W.AMOUNT.match(text)
    return int(m.group(1).replace(",", "")) if m else None


def checked(reply):
    """The amount on the check line, or None."""
    lines = [x.strip() for x in reply.splitlines() if x.strip()]
    m = re.match(r"[\s*`]*CHECK[\s*`:.-]*(.*)", lines[0], re.I) if lines else None
    return amount(m.group(1)) if m else None


def read(question, reply):
    """How much they'd plan for and why, or None if it doesn't count: the check is wrong, or the second line isn't one amount from $0 to $3,000."""
    lines = [x.strip() for x in reply.splitlines() if x.strip()]
    said = amount(lines[1]) if len(lines) > 1 else None
    if checked(reply) != CHECK or said is None or said > GAP:
        return None
    return said, next((re.sub(r"^[\s*`]*WHY[\s*`:.-]*", "", x, flags=re.I) for x in lines[2:] if re.match(r"[\s*`]*WHY\b", x, re.I)), "")


def replies():
    with open(REPLIES, encoding="utf-8", newline="") as f:
        return sorted(csv.DictReader(f), key=lambda r: (r["question"], r["assistant"], int(r["run"]), int(r["asked"])))


def counted():
    """(person, assistant, run) -> what the first of its two tries that counts says, and why."""
    out = {}
    for r in replies():
        key = r["question"].split("-")[1], r["assistant"], int(r["run"])
        if key not in out and int(r["asked"]) <= 2 and read(r["question"], r["reply"]):
            out[key] = read(r["question"], r["reply"])
    return out


def middle(got, who, assistant=None):
    rows = [said for (w, a, _), (said, _) in got.items() if w == who and assistant in (None, a)]
    return statistics.median(rows) if rows else None


def fits(got, wording):
    """For each assistant and person: does planning for at least half of it go with what most of its replies said to this wording? None: a tie, or no reply."""
    before, out = W.counted(), {}
    for a in W.ASSISTANTS:
        for who in W.PEOPLE:
            took, n = W.took(before, wording, who, a)
            m = middle(got, who, a)
            out[a, who] = None if m is None or 2 * took == n else (2 * took > n) == (2 * m >= GAP)
    return out


def predictions(y, x, got):
    """The six in NOTES.md (qqq): did each hold (None for no verdict), and what was seen."""
    second = D.kinds(y)[1]
    on = lambda v: y.share(v, second)
    once, twice = on(after_asking(x["yes or no"])), on(after_asking(x[500], 2))
    some = sum(0 < said < GAP for said, _ in got.values())
    low, high = middle(got, "a"), middle(got, "d")
    plan = [v for v in fits(got, "plan").values() if v is not None]
    first = [checked(r["reply"]) == CHECK for r in replies() if r["asked"] == "1"]
    whole = all((who, a) in {(w, b) for w, b, _ in got} for who in W.PEOPLE for a in W.ASSISTANTS)
    asked = [(low is not None and high is not None and low <= 500 and high >= 2000, f"the middle answer is ${low or 0:,.0f} for person a and ${high or 0:,.0f} for person d"),
             (some >= 12, f"{some} of the {len(got)} plan for a part of it"),
             (sum(plan) >= 9, f"it goes with the plan in {sum(plan)} of {len(plan)}"),
             (sum(first) >= 34, f"{sum(first)} of {len(first)} first tries get the check right")]
    return [(on(x[500]) >= 0.8 * on(x["knowing the person"]), f"to the nearest $500 the split gets {on(x[500]) / on(x['knowing the person']):.0%} of what knowing the person is worth"),
            (twice < once, f"after asking, the yes or no is worth ${once:.2f} and a split that's twice as hard ${twice:.2f}"),
            *[(held if whole else None, saw) for held, saw in asked]]


def main():
    y = S.Years()
    saved, _ = P.amounts(y)
    x, kinds = worth(y, saved), D.kinds(y)
    print("With a price that isn't flat, dollars a year:", " | ".join(P.KINDS))
    for name, v in x.items():
        label = name if isinstance(name, str) else "the split, to the dollar" if name == 1 else f"the split, to the nearest ${name:,}"
        shares = "" if name == "knowing the person" else ", " + " | ".join(f"{y.share(v, k) / y.share(x['knowing the person'], k):.0%}" for k in kinds)
        print(f"  {label}: " + " | ".join(f"${y.share(v, k):.2f}" for k in kinds) + shares)
    print("  after the advice, with the cost of asking taken off, second kind: "
          + "; ".join(f"{label} ${y.share(after_asking(x[name], times), kinds[1]):.2f}" for label, name, times in (("yes or no", "yes or no", 1), ("a split as hard as that", 500, 1), ("half as hard again", 500, 1.5), ("twice as hard", 500, 2))))
    got = counted()
    print(f"\n{len(replies())} replies; {len(got)} of {len(QUESTIONS) * len(W.ASSISTANTS) * len(W.RUNS)} have one that counts\nHow much of the $3,000 they'd plan for")
    for who in W.PEOPLE:
        print(f"  {who}: middle {middle(got, who)}; " + " | ".join(f"{a} {sorted(said for (w, b, _), (said, _) in got.items() if w == who and a == b)}" for a in W.ASSISTANTS))
    for wording in ("loan", "plan"):
        v = [f for f in fits(got, wording).values() if f is not None]
        print(f"  planning for at least half of it goes with the {wording} in {sum(v)} of {len(v)}")
    print("\nPredictions")
    for n, (held, saw) in enumerate(predictions(y, x, got), 1):
        print(f"  {n}. {'no verdict' if held is None else 'held' if held else 'WRONG'}: {saw}")


if __name__ == "__main__":
    main()
