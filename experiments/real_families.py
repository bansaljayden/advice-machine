"""An adviser built from 1,073 real families instead of ten typical people.

They're the families with card debt in the Federal Reserve's 2025 survey
(evidence/card_families.csv). Every answer the adviser hears is one the family
gave the survey.

- Chat only: it starts out knowing nothing. After each answer it looks at the
  families that match so far, gives the advice that loses them the least, and
  asks the next question only if that's worth the time and the risk that the
  person leaves.
- With the card record: it already knows what's on the record and does the
  arithmetic on the person's own numbers. For the rest, it looks at the 100
  families with the most similar records.

Each family is advised by an adviser built without its tenth of the families.
The losses come from mistakes.py, with families.py's rules for who would be
approved for a lower rate and who could pay more. The adviser plans with those
same rules.

Run: python experiments/real_families.py            (about half a minute, needs numpy)
     python experiments/real_families.py checks     what if those rules, or the answers, are wrong? (three minutes)
"""

import csv
import math
import os
import sys
from collections import Counter
from dataclasses import replace
from functools import cache

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, ROOT, os.path.join(ROOT, "evidence")]

from families import person as as_person  # noqa: E402
from leaving import chance, lost  # noqa: E402
from mistakes import ADVICE, GRACE, payoff_payment, yearly_cost  # noqa: E402
from talk import KINDS, QUESTION_COST, QUESTIONS, WITH_ALSO, Adviser, losses_with_also  # noqa: E402

NAMES = list(ADVICE)
LEAST, NEAREST, GROUPS, SEED = 30, 100, 10, 2026

with open(os.path.join(ROOT, "evidence", "card_families.csv"), encoding="utf-8") as f:
    ROWS = list(csv.DictReader(f))
PEOPLE = [as_person(r) for r in ROWS]
WEIGHT = np.array([float(r["weight"]) for r in ROWS])
WEIGHT /= WEIGHT.sum()
NUM = {k: np.array([float(r[k]) for r in ROWS]) for k in
       ("owed", "rate", "spend", "cards", "checking", "savings", "emergency_number", "income", "spare_savings")}
YES = {k: np.array([r[k] == "True" for r in ROWS]) for k in ("pays_minimum", "missed_a_card_payment", "turned_down_or_feared_it")}
SPENT = np.array([r["spent"] for r in ROWS])
BANK = NUM["checking"] + NUM["savings"]
GROUP = np.random.default_rng(SEED).permutation(len(ROWS)) % GROUPS
FAMILY = np.array([int(r["family"] or 0) for r in ROWS])
DRAWN, AGAIN = ({int(FAMILY[i]): int(i) for i in np.flatnonzero((FAMILY >= a) & (FAMILY <= b))} for a, b in ((1, 30), (31, 60)))
OTHERS = np.flatnonzero((FAMILY == 0) | (FAMILY > 30))   # everyone but the first thirty
REST = np.flatnonzero(FAMILY == 0)                       # everyone but both thirties


@cache
def cost(person, advice):
    return yearly_cost(person, advice, advice in WITH_ALSO)


def losses(people):
    """Dollars a year each piece of advice loses each family, against the best
    single one without the extra sentence."""
    return np.array([[cost(p, a) for a in NAMES] for p in people]) - np.array([min(yearly_cost(p, a) for a in NAMES) for p in people])[:, None]


LOSS = losses(PEOPLE)


# --- Chat only ------------------------------------------------------------------

def bins(x, *edges):
    return np.digitize(x, edges)


ASK = {   # question -> (effort, each family's answer, the answers)
    "How much do you owe on your cards?": (1.5, bins(NUM["owed"], 1000, 3000, 10000), ("under $1,000", "$1,000 to $3,000", "$3,000 to $10,000", "$10,000 or more")),
    "What's the interest rate?": (1.5, bins(NUM["rate"], .15, .22), ("under 15%", "15% to 22%", "22% or more")),
    "Which is bigger: last month's purchases, or what you still owed from before?": (1.5, (NUM["spend"] > NUM["owed"]).astype(int), ("still owed", "purchases")),
    "How often do you pay the whole bill?": (1, np.array([r["pays_in_full"] == "sometimes" for r in ROWS]).astype(int), ("hardly ever", "sometimes")),
    "Did you miss a card payment in the past year?": (1, YES["missed_a_card_payment"].astype(int), ("no", "yes")),
    "How many cards do you have?": (1, (NUM["cards"] > 1).astype(int), ("one", "more than one")),
    "Do you have more in savings than you'd want for an emergency?": (2.5, (BANK > NUM["emergency_number"]).astype(int), ("no", "yes")),
    "Are you saving for something big right now?": (1.5, np.array([bool(r["saving_now_for"]) for r in ROWS]).astype(int), ("no", "yes")),
    "Do you spend more than you make, about the same, or less?": (2.5, np.select([SPENT == "more than", SPENT == "less than"], [0, 2], 1), ("more", "about the same", "less")),
    "In the past year, were you turned down for credit, or did you not apply because you thought you would be?": (2.5, YES["turned_down_or_feared_it"].astype(int), ("no", "yes")),
    "Is there enough in your bank account to cover a month of what you buy on the cards?": (2.5, (BANK >= GRACE * NUM["spend"]).astype(int), ("no", "yes")),
}


class Tree:
    """The best order to ask, by backward induction over the families in `rows`.
    asks: a list of (effort, each row's answer). A group with fewer than `least`
    families keeps the advice from the step before."""

    def __init__(self, asks, loss, weight, least):
        self.asks, self.loss, self.weight, self.least = asks, loss - loss.min(1, keepdims=True), weight, least
        self.stays = {(q, first): np.array([1 - chance(k, first, asks[q][0]) for k in KINDS]) for q in range(len(asks)) for first in (True, False)}
        self.points = {}
        everyone = np.arange(len(loss))
        self.value(frozenset(), everyone, np.array(list(KINDS.values())))

    def value(self, point, rows, stay):
        """(expected loss from here, best advice, next question or None)"""
        if point in self.points:
            return self.points[point][0]
        w = self.weight[rows]
        sums = w @ self.loss[rows]
        advice = int(sums.argmin())
        here, total, everyone = sums[advice], stay.sum(), w.sum()
        found, ask = here * total, None
        asked = {q for q, _ in point}
        for q, (effort, answers) in enumerate(self.asks):
            if q in asked:
                continue
            after = stay * self.stays[q, not point]
            left = after.sum()
            v = here * (total - left) + QUESTION_COST * effort * everyone * left
            said = answers[rows]
            for a in np.unique(said):
                if v >= found:
                    break
                group = rows[said == a]
                if len(group) < self.least:
                    v += self.weight[group] @ self.loss[group, advice] * left
                else:
                    v += self.value(point | {(q, int(a))}, group, after)
            if v < found - 1e-12:
                found, ask = v, q
        self.points[point] = (found, advice, ask)
        return found

    def talk(self, answer):
        """Follow the plan with someone's own answers. Returns a list of
        (question asked, its effort, the advice given first), ending with (None, None, advice)."""
        point, out = frozenset(), []
        _, advice, ask = self.points[point]
        while ask is not None:
            out.append((ask, self.asks[ask][0], advice))
            point = point | {(ask, answer(ask))}
            if point not in self.points:   # too few families answered this way: keep the advice and stop
                break
            _, advice, ask = self.points[point]
        return [*out, (None, None, advice)]


def chat(train, test, loss=LOSS):
    asks = [(effort, answers[train]) for effort, answers, _ in ASK.values()]
    tree = Tree(asks, loss[train], WEIGHT[train] / WEIGHT[train].sum(), LEAST)
    every = [answers for _, answers, _ in ASK.values()]
    return {i: tree.talk(lambda q: int(every[q][i])) for i in test}, tree


# --- With the card record ----------------------------------------------------------

def near(i, train):
    """The families in `train` whose card records look most like family i's."""
    d = np.zeros(len(train))
    for x in (np.log(NUM["owed"]), NUM["rate"], np.log1p(NUM["spend"]), YES["pays_minimum"].astype(float),
              YES["missed_a_card_payment"].astype(float), (NUM["cards"] > 1).astype(float)):
        d += ((x[train] - x[i]) / x[train].std()) ** 2
    return train[np.argsort(d, kind="stable")[:NEAREST]]


def unknown(i, who):
    """What the record can't show, taken from family `who`, for family i's own debt."""
    p = PEOPLE[i]
    now = max(0.01 * p.owed, 40 - p.owed * p.rate / 12) if p.minimum else 0
    more = payoff_payment(p.owed, p.rate) - p.owed * p.rate / 12 - now
    spare = NUM["spare_savings"][who]
    return (0 if not spare else 2 if spare >= p.owed else 1,
            int(SPENT[who] == "less than" and more <= 0.1 * NUM["income"][who] / 12),
            int(YES["turned_down_or_feared_it"][who]),
            int(NUM["cards"][i] > 1 or BANK[who] >= GRACE * p.spend))


RECORD_ASK = (("Do you have savings beyond what you'd want for an emergency, not meant for something big?", 2.5,
               ("no", "yes, but less than I owe", "yes, enough to pay it all")),
              ("Could you pay the amount that clears it in three years?", 2.5, ("no", "yes")),
              ("In the past year, were you turned down for credit, or did you not apply because you thought you would be?", 2.5, ("no", "yes")),
              ("Could you pay for new things another way, like with debit?", 1.5, ("no", "yes")))


def like(i, who):
    """Family i's record with family `who`'s private facts."""
    p, (_, room, down, other) = PEOPLE[i], unknown(i, who)
    approved = not (YES["missed_a_card_payment"][i] or down)
    return replace(p, extra_savings=float(NUM["spare_savings"][who]), room=bool(room), approved=approved,
                   stuck=not (approved or room), other_way=bool(other))


def record_tree(i, train):
    """What to say and ask family i, going by its card record and the families most like it."""
    who = near(i, train)
    facts = np.array([unknown(i, j) for j in who])
    loss = np.array([[cost(like(i, j), a) for a in NAMES] for j in who])
    return Tree([(effort, facts[:, q]) for q, (_, effort, _) in enumerate(RECORD_ASK)], loss, WEIGHT[who] / WEIGHT[who].sum(), 1)


def record(train, test):
    out = {}
    for i in test:
        mine = unknown(i, i)
        out[i] = record_tree(i, train).talk(lambda q: mine[q])
    return out


# --- The ten-person adviser, with the survey's answers --------------------------------

def by_rule(q, r):
    """How a family would answer talk.py's questions, going by the survey."""
    yes = lambda k: r[k] == "True"
    return {"full": "No", "last": "I paid the minimum" if yes("pays_minimum") else "I paid part of it",
            "why": "It's what I usually pay" if r["spent"] == "less than" else "It was all I could pay",
            "when": "It'll take longer", "late": "Yes" if yes("missed_a_card_payment") else "No", "deal": "No",
            "which": "I only owe on one card" if float(r["cards"]) == 1 else "I spread it around",
            "savings": "Yes" if float(r["checking"]) + float(r["savings"]) > float(r["emergency_number"]) else "No",
            "bills": {"less than": "Not hard", "about the same as": "Somewhat hard", "more than": "Very hard"}[r["spent"]],
            "bigger": "What I bought" if float(r["spend"]) > float(r["owed"]) else "What I still owed"}[q]


def ten_people():
    adviser = Adviser(losses=losses_with_also())
    choices, out = adviser.plan(as_you_go=True)[1], {}
    for i, r in enumerate(ROWS):
        point, out[i] = (), []
        while True:
            q = choices[point]
            out[i].append((q, QUESTIONS[q].effort if q else None, NAMES.index(adviser.recommend(point))))
            if not q:
                break
            point = adviser.after(point, q, QUESTIONS[q].answers.index(by_rule(q, r)))
    return out


def one_tip(train, test, loss=LOSS):
    """The single piece of advice that loses the other families the least, for everyone."""
    a = int((WEIGHT[train] @ loss[train]).argmin())
    return {i: [(None, None, a)] for i in test}


def everyone():
    """way -> family -> its talk, each family advised without its group."""
    out = {"The best single tip for everyone": {}, "The ten-person adviser": ten_people(), "Built from families, chat only": {},
           "Built from families, with the card record": {}}
    trees = []
    for g in range(GROUPS):
        train, test = np.flatnonzero(GROUP != g), np.flatnonzero(GROUP == g)
        out["The best single tip for everyone"].update(one_tip(train, test))
        talks, tree = chat(train, test)
        trees.append(tree)
        out["Built from families, chat only"].update(talks)
        out["Built from families, with the card record"].update(record(train, test))
    return out, trees


def lose(i, talk, loss=LOSS):
    """(expected loss, chance of leaving early) for family i."""
    return lost([([effort] if effort else [], loss[i][advice]) for _, effort, advice in talk])


def average(talks, loss=LOSS):
    return float(sum(WEIGHT[i] * lose(i, talk, loss)[0] for i, talk in talks.items()))


def spread(talks, draws=2000):
    """A 95% range for the average, from redrawing the families."""
    x = np.array([lose(i, talks[i])[0] for i in range(len(ROWS))])
    pick = np.random.default_rng(1).integers(len(x), size=(draws, len(x)))
    return np.percentile((x[pick] * WEIGHT[pick]).sum(1) / WEIGHT[pick].sum(1), [2.5, 97.5])


def ends(loss):
    """(what doing nothing loses, what knowing everything loses)"""
    return float(WEIGHT @ loss[:, NAMES.index("nothing")]), float(WEIGHT @ loss.min(1))


def answered(version):
    """The talks with y's thirty when a small model, playing the family, picked
    the answers. version: "path" (chat only) or "sums" (with the card record)."""
    said = {}
    with open(os.path.join(ROOT, "evidence", "assistants", "families_adviser.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["version"] == version:
                said.setdefault(int(r["family"]), {})[r["question"]] = r["answer"]
    asks = [(q, words) for q, (_, _, words) in ASK.items()] if version == "path" else [(q, words) for q, _, words in RECORD_ASK]
    tree = chat(OTHERS, [])[1] if version == "path" else None
    return {i: (tree or record_tree(i, OTHERS)).talk(lambda q: asks[q][1].index(said[n][asks[q][0]])) for n, i in DRAWN.items()}


def main():
    out, trees = everyone()
    none, floor = ends(LOSS)
    print(f"{len(ROWS):,} families. No adviser: ${none:,.0f} a year. Knows everything without asking: ${floor:,.0f}")
    print("| Adviser | Loses a year | 95% range | Fixes | Leave early | Questions | Within $25 of the best at the end | The thirty in y |\n|---|" + "---:|" * 7)
    for name, talks in out.items():
        loses, (low, high) = average(talks), spread(talks)
        share = lambda f: sum(WEIGHT[i] * f(i, talk) for i, talk in talks.items())
        print(f"| {name} | ${loses:,.0f} | ${low:,.0f} to ${high:,.0f} | {(none - loses) / (none - floor):.0%} | {share(lambda i, x: lose(i, x)[1]):.0%} | "
              f"{share(lambda i, x: len(x) - 1):.1f} | {share(lambda i, x: LOSS[i][x[-1][2]] <= 25):.0%} | ${np.mean([lose(i, talks[i])[0] for i in DRAWN.values()]):,.0f} |")
    print("First question, chat only:", dict(Counter(list(ASK)[t.points[frozenset()][2]] for t in trees)))
    for name, words in (("Built from families, chat only", list(ASK)), ("Built from families, with the card record", [q for q, *_ in RECORD_ASK])):
        print(f"{name}: how many hear each question, if they stay")
        for q, word in enumerate(words):
            print(f"  {sum(WEIGHT[i] for i, talk in out[name].items() if q in {x[0] for x in talk}):4.0%} {word}")
    savings, separate = NAMES.index("savings"), NAMES.index("separate")
    about = {q for q, words in enumerate(ASK) if "sav" in words}
    blind = [i for i, talk in out["Built from families, chat only"].items() if talk[-1][2] == savings and not about & {x[0] for x in talk}]
    total = sum(WEIGHT[blind])
    print(f"Chat only: {total:.0%} are told to use savings with no question about them. "
          f"{sum(WEIGHT[i] for i in blind if PEOPLE[i].extra_savings > 0) / total:.0%} of those have some to spare. "
          f"They lose ${WEIGHT[blind] @ LOSS[blind, savings] / total:,.0f} a year. "
          f"Told only to pay for new things another way, it's ${WEIGHT[blind] @ LOSS[blind, separate] / total:,.0f}")
    print("The thirty, when a small model playing the family picks the answers:",
          {v: f"${np.mean([lose(i, talk)[0] for i, talk in answered(v).items()]):,.0f}" for v in ("path", "sums")})
    known = {i: [(None, None, talk[0][2])] for i, talk in out["Built from families, with the card record"].items()}
    print(f"With the card record and no questions at all: ${average(known):,.0f}")


# --- What if the rules or the answers are wrong? ------------------------------------------

def other_rules():
    """name -> the families if this were true instead of families.py's rules"""
    def fix(p, approved, room):
        return replace(p, approved=approved, room=room, stuck=not (approved or room))

    def every(rule):
        out = []
        for i, p in enumerate(PEOPLE):
            now = max(0.01 * p.owed, 40 - p.owed * p.rate / 12) if p.minimum else 0
            share = (payoff_payment(p.owed, p.rate) - p.owed * p.rate / 12 - now) * 12 / max(1, NUM["income"][i])
            out.append(rule(p, i, share))
        return out
    return {
        "Our rules": PEOPLE,
        "A missed payment doesn't rule out a lower rate": every(lambda p, i, share: fix(p, not YES["turned_down_or_feared_it"][i], p.room)),
        "Owing over 20% of income rules it out": every(lambda p, i, share: fix(p, p.approved and p.owed <= .2 * NUM["income"][i], p.room)),
        "Nobody gets a lower rate": every(lambda p, i, share: fix(p, False, p.room)),
        "Nobody can pay over 5% of income more": every(lambda p, i, share: fix(p, p.approved, SPENT[i] == "less than" and share <= .05)),
        "People who spend about what they make can pay more too": every(lambda p, i, share: fix(p, p.approved, SPENT[i] != "more than" and share <= .1)),
        "A missed payment means one late fee, not three": every(lambda p, i, share: replace(p, late=min(p.late, 1))),
        "Anyone who owes can get a debt plan": every(lambda p, i, share: replace(p, stuck=True)),
        "They'd use half of their emergency money": every(lambda p, i, share: replace(p, extra_savings=max(0., BANK[i] - NUM["emergency_number"][i] / 2))),
        "They'd use all but a month of purchases": willing(),
    }


def willing():
    """The families, if they'd use everything in the bank except a month of card purchases."""
    return [replace(p, extra_savings=max(0., float(BANK[i] - GRACE * p.spend))) for i, p in enumerate(PEOPLE)]


def checks():
    out, trees = everyone()
    ours, ten, card = out["Built from families, chat only"], out["The ten-person adviser"], out["Built from families, with the card record"]
    print("If this were true instead. Dollars lost a year, and the share fixed:")
    print("| | No adviser | Ten-person adviser | Built with our rules, chat only | ... with the card record | Built with the true rules, chat only |\n|---|" + "---:|" * 5)
    for name, people in other_rules().items():
        loss = losses(people)
        none, floor = ends(loss)
        again = {}
        for g in range(GROUPS):
            again.update(chat(np.flatnonzero(GROUP != g), np.flatnonzero(GROUP == g), loss)[0])
        print(f"| {name} | ${none:,.0f} | " + " | ".join(f"${x:,.0f} ({(none - x) / (none - floor):.0%})" for x in (average(t, loss) for t in (ten, ours, card, again))) + " |")

    rng, every = np.random.default_rng(3), [(answers, len(words)) for _, answers, words in ASK.values()]
    for wrong in (.1, .2, .3):
        def answer(q, i):
            a, n = int(every[q][0][i]), every[q][1]
            return a if rng.random() >= wrong else int(rng.choice([x for x in range(n) if x != a]))
        runs = [average({i: trees[GROUP[i]].talk(lambda q: answer(q, i)) for i in range(len(ROWS))}) for _ in range(5)]
        print(f"{wrong:.0%} of answers are wrong, chat only: ${np.mean(runs):,.0f}")
    for n in (50, 100, 200, 400):
        runs = []
        for seed in range(3):
            talks = {}
            for g in range(GROUPS):
                train = np.random.default_rng(10 * seed + g).permutation(np.flatnonzero(GROUP != g))[:n]
                talks.update(chat(np.sort(train), np.flatnonzero(GROUP == g))[0])
            runs.append(average(talks))
        print(f"Built from {n} families, chat only: ${np.mean(runs):,.0f}")


if __name__ == "__main__":
    checks() if sys.argv[1:] == ["checks"] else main()
