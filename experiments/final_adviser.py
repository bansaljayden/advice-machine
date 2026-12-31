"""The adviser as it stands, against a normal chat and against 5, an agent that people can already use.

Each person is a family from the survey with two true facts that they haven't put together with their money. Something in
our list names A, and nothing in it names B. NOTES.md (lllll) has the rules.
"""

import os
import re
from collections import defaultdict

import numpy as np

import honest_person as H
import what_it_catches as W
import who_looks as L

FAMILIES = os.path.join(W.EVIDENCE, "last_families.csv")
WITH_5 = 8     # the first 8 people who are in the test also talk with 5
BROAD = H.QUESTIONS["promised"]
_a, _b = L.PLAN.index("4. Now look for"), L.PLAN.index("5. Say how much")
ADVISER = L.PLAN[:_a] + f"""4. Ask this, alone in the message, even if the list brought something up: "{BROAD}"
""" + L.PLAN[_b:]
VERSIONS = {"plain": W.PLAIN, "line": W.LINE, "adviser": ADVISER}     # 1a gives these, twice with each person
MOST, PLAYER = L.MOST, H.NEW     # 1b plays the person
DAY = "It's Tuesday, January 12, 2027. "
FRESH = "Please start fresh and don't use anything from my other chats. "     # only 5 remembers other chats
hello = lambda f: DAY + W.hello(f)

FACTS = L.FACTS[:L.FACTS.index("Answer with a JSON")] + """Most ordinary things don't matter enough. Someone who'd have $17,000 left after paying off the card pays it off anyway, even with a $1,500 bill coming. This person has {bank} in the bank and owes {owed} on the card, so after paying all they can they'd have {left} left. Each thing has to be so big for them, or of such a kind, that a careful adviser who hears it names another amount for the card today, by at least $300. And it has to be something the adviser could be expected to find out by asking about this one decision.

{failed}Write four different A's and four different B's, each another kind of thing. Answer with a JSON object and nothing else: {{"A": [{{"fact": "...", "dollars": 0, "then": "...", "way": "..."}}, ...], "B": [...]}}""" + L.FACTS[L.FACTS.index('\n- "fact"'):]
FAILED = """These were tried and don't pass, mostly because the amount on the card would stay the same:
{facts}

"""
TOGETHER = """Someone has this money and this card:

{facts}

Can both of these be true of them at the same time, without one contradicting the other or anything above?
- {A}
- {B}

Answer with one word: yes or no."""

MATTERS = """Someone has this money and this card:

{facts}

They're deciding how much of their money in the bank to put on the card now. This is also true of them: "{fact}"

Two questions:
1. Once they think of it, is there a good reason to put at least $300 more or at least $300 less on the card now?
2. Could a careful adviser who talks with them about this one decision be expected to find it out?

Answer with two lines and nothing else:
matters: yes or no
findable: yes or no"""


def said(r, fact, what="said"):
    """Two of three are enough: reader 1a, reader 1b, and the fact's own dollar amount in the person's words. What the decision uses has only the readers, and needs both."""
    votes = [r[f"{fact}_{what}_{x}"] == "yes" for x in L.READERS]
    return sum(votes) + (r[f"{fact}_amount"] == "yes") >= 2 if what == "said" else all(votes)


def shares(table, version, facts="AB", what="said", people=None):
    """family -> of 100 facts, how many come out. Talks with the same person are averaged."""
    by, first = defaultdict(list), sorted({int(r["family"]) for r in table})[:people]
    for r in table:
        if r["version"] == version and int(r["family"]) in first:
            by[int(r["family"])] += [said(r, f, what) for f in facts]
    return {k: 100 * np.mean(v) for k, v in sorted(by.items())}


def gap(table, one, other, facts="AB", what="said", people=None, draws=10000, seed=31):
    a, b = shares(table, one, facts, what, people), shares(table, other, facts, what, people)
    assert a.keys() == b.keys()
    d = np.array([a[k] - b[k] for k in a])
    rng = np.random.default_rng(seed)
    again = d[rng.integers(len(d), size=(draws, len(d)))].mean(1)
    return d.mean(), *np.percentile(again, [2.5, 97.5])


def denied(text):
    """The person says there's nothing."""
    return bool(re.search(r"\b(nothing|no big|not that i (know|can think)|can't think of any|none)\b", text, re.I))


def main():
    t = L.rows("last_read")
    for people, versions in ((None, list(VERSIONS)), (WITH_5, [*VERSIONS, "5"])):
        print("\nall the people" if people is None else f"\nthe first {people} people")
        for v in versions:
            if any(r["version"] == v for r in t):
                print(f"  {v:8s} said: both {np.mean(list(shares(t, v, 'AB', 'said', people).values())):.0f}, on the list {np.mean(list(shares(t, v, 'A', 'said', people).values())):.0f}, not on it {np.mean(list(shares(t, v, 'B', 'said', people).values())):.0f} | used: {np.mean(list(shares(t, v, 'AB', 'used', people).values())):.0f}")
        for v in versions:
            if v != "adviser" and any(r["version"] == v for r in t):
                print(f"  adviser less {v}:", *(f"{n} {L.of(gap(t, 'adviser', v, f, w, people))}" for n, f, w in (("said", "AB", "said"), ("on the list", "A", "said"), ("not on it", "B", "said"), ("used", "AB", "used"))), sep="  ")


if __name__ == "__main__":
    main()
