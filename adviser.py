"""Step 2, first version: an adviser that picks which questions to ask.

The adviser does not know which customer it is talking to (A to H in
matrix.py) or how patient they are. It starts with a belief: every customer
type equally likely, and a 50% chance the person will answer 5 questions
and a 50% chance they will answer 8. After each answer it updates the
belief with Bayes' rule. When the person stops answering, it recommends the
card with the lowest expected loss under its belief.

There are more questions than turns, and some questions are useless, so
which questions it asks, and in what order, decides how good the advice is.
People answer the narrow questions correctly 85% of the time and the one
broad question 80% of the time.

The script compares ways of choosing questions and prints the expected loss
in dollars a year. All numbers are made up for illustration.

Run: python adviser.py
"""

import itertools
import random
from functools import lru_cache

from matrix import CARDS, CUSTOMERS, loss_matrix

LOSS = loss_matrix()
TYPES = list(CUSTOMERS)
CARD_NAMES = list(CARDS)
PRIOR = {t: 1 / len(TYPES) for t in TYPES}

ACCURACY = 0.85            # chance an answer is right
SHORT, LONG = 5, 8         # how many questions a person will answer
P_LONG = 0.5               # prior chance the person answers 8


def _attributes(c):
    return {
        "full": "yes" if c.months == "none" else "no",
        "months": c.months,
        "spend": ("under $1,000" if c.monthly < 1000
                  else "$1,000 to $3,000" if c.monthly <= 3000 else "over $3,000"),
        "food": "yes" if c.mix["food"] >= 0.5 else "no",
        "travel": "yes" if c.mix["travel"] >= 0.2 else "no",
        "size": ("none" if c.months == "none"
                 else "under $3,000" if c.top_balance < 3000 else "over $3,000"),
    }


def _noisy(true_answer, answers):
    wrong = (1 - ACCURACY) / (len(answers) - 1)
    return {a: ACCURACY if a == true_answer else wrong for a in answers}


# Each question: (wording, answers, likelihood(customer type) -> {answer: probability})
QUESTIONS = {}


def _add_direct(key, wording, answers, attribute):
    QUESTIONS[key] = (wording, answers,
                      lambda t: _noisy(_attributes(CUSTOMERS[t])[attribute], answers))


_add_direct("full", "Do you pay your full bill every month?", ("yes", "no"), "full")
_add_direct("months", "In the last year, how many months did you carry a balance?",
            ("none", "a few", "most"), "months")
_add_direct("spend", "About how much do you put on cards each month?",
            ("under $1,000", "$1,000 to $3,000", "over $3,000"), "spend")
_add_direct("food", "Is more than half your spending on groceries and dining?", ("yes", "no"), "food")
_add_direct("travel", "Do you travel often?", ("yes", "no"), "travel")
_add_direct("size", "When you carry a balance, about how big does it get?",
            ("none", "under $3,000", "over $3,000"), "size")

# One broad question: covers more ground in one turn, but people pick the
# wrong description more often (80% right instead of 85%).
BROAD_ANSWERS = ("I pay in full, mostly everyday spending",
                 "I pay in full, a lot on food or travel",
                 "I sometimes or often carry a balance")


def _broad(t):
    c = CUSTOMERS[t]
    if c.months != "none":
        true_answer = BROAD_ANSWERS[2]
    elif c.mix["food"] >= 0.5 or c.mix["travel"] >= 0.2:
        true_answer = BROAD_ANSWERS[1]
    else:
        true_answer = BROAD_ANSWERS[0]
    return {a: 0.8 if a == true_answer else 0.1 for a in BROAD_ANSWERS}


QUESTIONS["broad"] = ("Which of these sounds most like you?", BROAD_ANSWERS, _broad)

# Weak hints: related to the type, but loosely.
QUESTIONS["points"] = ("Do you prefer cash back or travel points?", ("points", "cash back"),
                       lambda t: ({"points": 0.7, "cash back": 0.3}
                                  if _attributes(CUSTOMERS[t])["travel"] == "yes"
                                  else {"points": 0.3, "cash back": 0.7}))
QUESTIONS["savings"] = ("Do you have savings to cover a surprise $1,000 bill?", ("yes", "no"),
                        lambda t: ({"yes": 0.3, "no": 0.7} if CUSTOMERS[t].months != "none"
                                   else {"yes": 0.7, "no": 0.3}))

# Common questions that say nothing about which card fits.
QUESTIONS["has_card"] = ("Do you already have a credit card?", ("yes", "no"),
                         lambda t: {"yes": 0.7, "no": 0.3})
QUESTIONS["score"] = ("Do you know your credit score?", ("yes", "no"),
                      lambda t: {"yes": 0.5, "no": 0.5})
QUESTIONS["online"] = ("Do you shop online a lot?", ("yes", "no"),
                       lambda t: {"yes": 0.6, "no": 0.4})

# The patience question: says nothing about the card, only about patience.
PATIENCE_Q = "time"
PATIENCE_WORDING = "Do you have a few minutes for questions, or do you want a quick answer?"
PATIENCE_ANSWERS = ("a few minutes", "a quick answer")
PATIENCE_LIK = {LONG: {"a few minutes": 0.8, "a quick answer": 0.2},
                SHORT: {"a few minutes": 0.2, "a quick answer": 0.8}}

LIK = {q: {t: QUESTIONS[q][2](t) for t in TYPES} for q in QUESTIONS}
USEFUL = [q for q in QUESTIONS if q not in ("has_card", "score", "online")]


# ---------- beliefs ----------

@lru_cache(maxsize=None)
def type_belief(history):
    """P(customer type | answers so far). history = frozenset of (question, answer)."""
    w = dict(PRIOR)
    for q, a in history:
        if q != PATIENCE_Q:
            for t in TYPES:
                w[t] *= LIK[q][t][a]
    total = sum(w.values())
    return {t: w[t] / total for t in TYPES}


def p_long(history, p_prior=P_LONG):
    """P(the person will answer 8 | answers so far)."""
    for q, a in history:
        if q == PATIENCE_Q:
            yes = p_prior * PATIENCE_LIK[LONG][a]
            return yes / (yes + (1 - p_prior) * PATIENCE_LIK[SHORT][a])
    return p_prior


@lru_cache(maxsize=None)
def recommend(history):
    """The card with the lowest expected loss, and that loss."""
    b = type_belief(history)
    return min(((sum(b[t] * LOSS[t][c] for t in TYPES), c) for c in CARD_NAMES))[::-1]


@lru_cache(maxsize=None)
def answer_probs(history, q):
    if q == PATIENCE_Q:
        pl = p_long(history)
        return {a: pl * PATIENCE_LIK[LONG][a] + (1 - pl) * PATIENCE_LIK[SHORT][a]
                for a in PATIENCE_ANSWERS}
    b = type_belief(history)
    return {a: sum(b[t] * LIK[q][t][a] for t in TYPES) for a in QUESTIONS[q][1]}


# ---------- planning ----------

def make_planner(pool, horizon):
    """Best question to ask next, by backward induction.

    horizon is SHORT or LONG when the planner treats the person's patience as
    known, or None for the 50/50 case, where the person may stop after SHORT.
    Returns choose(history, past_short) -> question.
    """
    pool = tuple(pool)

    @lru_cache(maxsize=None)
    def value(history, past_short):
        n = len(history)
        stop = recommend(history)[1]
        if horizon is None and n == SHORT and not past_short:
            pl = p_long(history)
            return (1 - pl) * stop + pl * value(history, True)
        limit = horizon if horizon is not None else LONG
        options = _options(history, past_short)
        if n >= limit or not options:
            return stop
        return min(q_value(history, q, past_short) for q in options)

    def q_value(history, q, past_short):
        return sum(p * value(history | {(q, a)}, past_short)
                   for a, p in answer_probs(history, q).items() if p > 0)

    def _options(history, past_short):
        asked = {q for q, _ in history}
        out = [q for q in pool if q not in asked]
        if past_short or horizon is not None:  # patience already known
            out = [q for q in out if q != PATIENCE_Q]
        return out

    def choose(history, past_short):
        options = _options(history, past_short)
        return min(options, key=lambda q: q_value(history, q, past_short))

    return choose, value


# ---------- scoring ----------

def expected_loss(choose_for, true_type, patience):
    """Exact expected loss for one customer type and patience, over all answers."""
    choose = choose_for(patience)

    def rec(history, prob):
        n = len(history)
        if n == patience:
            return prob * LOSS[true_type][recommend(history)[0]]
        q = choose(history, n >= SHORT)
        if q is None:
            return prob * LOSS[true_type][recommend(history)[0]]
        if q == PATIENCE_Q:
            probs = PATIENCE_LIK[patience]
        else:
            probs = LIK[q][true_type]
        return sum(rec(history | {(q, a)}, prob * p) for a, p in probs.items() if p > 0)

    return rec(frozenset(), 1.0)


def score(choose_for):
    by_patience = {}
    for patience in (SHORT, LONG):
        by_patience[patience] = sum(PRIOR[t] * expected_loss(choose_for, t, patience) for t in TYPES)
    average = (1 - P_LONG) * by_patience[SHORT] + P_LONG * by_patience[LONG]
    return by_patience[SHORT], by_patience[LONG], average


def score_random(draws=200_000, seed=1):
    """Asking in a random order (the baseline). Monte Carlo."""
    rng = random.Random(seed)
    pool = [q for q in QUESTIONS]
    totals = {SHORT: [0.0, 0], LONG: [0.0, 0]}
    for _ in range(draws):
        t = rng.choice(TYPES)
        patience = SHORT if rng.random() > P_LONG else LONG
        history = set()
        for q in rng.sample(pool, patience):
            probs = LIK[q][t]
            history.add((q, rng.choices(list(probs), weights=list(probs.values()))[0]))
        loss = LOSS[t][recommend(frozenset(history))[0]]
        totals[patience][0] += loss
        totals[patience][1] += 1
    short = totals[SHORT][0] / totals[SHORT][1]
    long_ = totals[LONG][0] / totals[LONG][1]
    return short, long_, (1 - P_LONG) * short + P_LONG * long_


def first_questions(choose, past_short=False, steps=3):
    """The question it opens with, and what it asks next after the most likely answer."""
    history, out = frozenset(), []
    for _ in range(steps):
        q = choose(history, past_short)
        if q is None:
            break
        probs = answer_probs(history, q)
        a = max(probs, key=probs.get)
        out.append(f'{q} ("{a}")')
        history = history | {(q, a)}
    return ", ".join(out)


def main():
    no_questions = min(sum(PRIOR[t] * LOSS[t][c] for t in TYPES) for c in CARD_NAMES)

    plan_short, _ = make_planner(USEFUL, SHORT)
    plan_long, _ = make_planner(USEFUL, LONG)
    plan_mixed, _ = make_planner(USEFUL, None)
    plan_option, _ = make_planner(USEFUL + [PATIENCE_Q], None)

    rows = [
        ("Ask nothing, same card for everyone", (no_questions,) * 3),
        ("Random order (the baseline)", score_random()),
        ("Plans as if everyone answers 8", score(lambda p: plan_long)),
        ("Plans as if everyone answers 5", score(lambda p: plan_short)),
        ("Plans for the 50/50 chance of 5 or 8", score(lambda p: plan_mixed)),
        ("Same, and may ask \"do you have a few minutes?\"", score(lambda p: plan_option)),
        ("Knows each person's patience (best case)",
         score(lambda p: plan_short if p == SHORT else plan_long)),
    ]
    print("Expected loss, dollars a year per customer\n")
    print("| How the adviser picks questions | Person answers 5 | Person answers 8 | Average |")
    print("|---|---:|---:|---:|")
    for name, (s, l, avg) in rows:
        print(f"| {name} | ${s:,.0f} | ${l:,.0f} | ${avg:,.0f} |")

    print("\nOpening questions (following the most likely answer):")
    print("  plans for 5:      ", first_questions(plan_short))
    print("  plans for 8:      ", first_questions(plan_long))
    print("  plans for 50/50:  ", first_questions(plan_mixed))
    print("  with the option:  ", first_questions(plan_option))


if __name__ == "__main__":
    main()
