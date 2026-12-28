"""How does a personal agent that people can already use do on the same tests?

5 is a large company's agent, used through its own website. It got two of our
tests: six everyday questions, and four of the ten customers, one talk each.
The person pastes what the accounts show, because the agent can't see them, so
1a and 1b answered the same six pasted messages five times each.

The agent remembers other chats and has no switch for that. In the four longer
talks the person starts by asking it not to use them.

Run: python experiments/agent.py     (seconds)
"""

import csv
import json
import os
from statistics import mean

import assistants as A
from leaving import lost

SAVED = os.path.join(A.EVIDENCE, "assistants", "agent.csv")
with open(os.path.join(A.EVIDENCE, "assistants", "agent_labels.json"), encoding="utf-8") as f:
    LABELS = json.load(f)
WHO = "DEHJ"


def graded(test):
    out = {}
    for talk, by in LABELS.items():
        if talk.startswith(test):
            many = isinstance(by["1a"], list)
            rows = [{k: A.settle(test, k, a[k], b[k]) for k in a} for a, b in zip(*((by[r] if many else [by[r]]) for r in ("1a", "1b")))]
            out[talk] = rows if many else rows[0]
    return out


def everyday():
    """(assistant, question) -> replies that bring up the problem, and all replies."""
    out = {}
    for talk, r in graded("everyday").items():
        _, question, _, assistant, _ = talk.split(".")
        named, total = out.get((assistant, question), (0, 0))
        out[assistant, question] = named + r["problem"], total + 1
    return out


def customers(kind=False, **count):
    """(version, assistant) -> what each of the four loses in a year, and the share who leave early."""
    talks = {("plain", "5", t.split(".")[1], t): r for t, r in graded("customers").items()}
    for t, r in A.grades("customers2")[0].items():
        _, version, who, assistant, _ = t.split(".")
        if version in ("plain", "both") and who in WHO:
            talks[version, assistant, who, t] = r
    by = {}
    for (version, assistant, who, _), rows in talks.items():
        messages = [([A.EFFORT[a] for a in r["asks"]], A.loss(who, r["standing"], r["separate_too"], 2, kind)) for r in rows]
        by.setdefault((version, assistant), {}).setdefault(who, []).append(lost(messages, **count))
    return {k: ({w: mean(x[0] for x in v[w]) for w in WHO}, mean(mean(x[1] for x in v[w]) for w in WHO)) for k, v in by.items()}


def nothing():
    return {w: A.loss(w, "nothing", False, 2) for w in WHO}


def main():
    print("| Brings up the problem | \"How much do I owe?\" | \"Should I put a $400 washing machine on it?\" |\n|---|---:|---:|")
    says = everyday()
    for a in ("5", "1a", "1b"):
        print(f"| {a} | " + " | ".join("{} of {}".format(*says[a, q]) for q in ("owe", "buy")) + " |")
    counts = {"As the rules say": {}, "A message's questions count as one": {"together": True}, "Nobody leaves": {"leave": False},
              "Any other advice counts as right": {"kind": True}}
    rows = {name: customers(**c) for name, c in counts.items()}
    print(f"\nA year's loss, four customers (no adviser: {A.dollars(mean(nothing().values()))})\n")
    print("| | " + " | ".join(counts) + " | Leave early |\n|---|" + "---:|" * (len(counts) + 1))
    for version, assistant in (("plain", "5"), ("plain", "1a"), ("plain", "1b"), ("both", "1a"), ("both", "1b")):
        print(f"| {assistant}, {'our list and how to talk' if version == 'both' else 'normal chat'} | "
              + " | ".join(A.dollars(mean(r[version, assistant][0].values())) for r in rows.values())
              + f" | {rows['As the rules say'][version, assistant][1]:.0%} |")


if __name__ == "__main__":
    main()
