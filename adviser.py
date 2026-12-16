"""Step 2: an adviser that picks which questions to ask.

The adviser does not know which customer it is talking to (A to H in
matrix.py) or how patient they are. It starts with a belief: each customer
type as common as it is among cardholders, and a 50% chance the person will
answer 5 questions and a 50% chance they will answer 8. After each answer it updates the
belief with Bayes' rule. When the person stops answering, it recommends the
card with the lowest expected loss under its belief.

There are more questions than turns, and some questions are useless, so
which questions it asks, and in what order, decides how good the advice is.
People answer spending questions correctly 85% of the time. Answers about
debt lean low. Checked against credit records, people put their card
balance in the right range 59% of the time, too low 26% and too high 16%
(Akana and Lee 2025), and surveys catch only about half of card debt
(Zinman 2009). The model also assumes 1 in 4 people who carry a balance say
they pay in full every month. In the 2007 Survey of Consumer Finances, at
least that share of people with a balance said they usually pay in full.

The script prints the expected loss, in dollars a year, for several ways of
choosing questions: none, random order, the best next question one step at
a time, the best plan for people who answer 8, and the best plan for the
50/50 chance. When several questions are equally good, a rule's result can
depend on which one it picks, so the script reports the lowest and highest
result over every way of breaking those ties. A second table gives the
share of people who end up with their best card. Everything is computed
exactly, with no simulation. All numbers are assumptions for illustration.

Run: python adviser.py   (takes about 15 seconds)
"""

import itertools
from functools import lru_cache
from types import SimpleNamespace

from matrix import CARDS, CUSTOMERS, loss_matrix

LOSS = loss_matrix()
TYPES = list(CUSTOMERS)
CARD_NAMES = list(CARDS)
PRIOR = {t: CUSTOMERS[t].share for t in TYPES}  # share of cardholders

ACCURACY = 0.85            # spending questions: people report their charges well
# Debt questions: people lean toward denying debt.
CARRIER_SAYS_FULL = 0.25   # carries a balance but says they pay in full
PAYER_CLAIMS_DEBT = 0.05   # never carries one but says they do
RIGHT, TOO_LOW, TOO_HIGH = 0.59, 0.26, 0.15  # balance ranges (58.7/25.5/15.8, rounded)
SHORT, LONG = 5, 8         # how many questions a person will answer
P_LONG = 0.5               # prior chance the person answers 8
TOL = 1e-9                 # dollar values closer than this count as a tie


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


def _leans_low(true_answer, answers):
    """Answers ordered from no debt to most debt. Someone with no debt rarely
    claims some. Someone with debt gives the right answer 59% of the time,
    one step too low 26% and one step too high 15% (the top answer keeps
    the too-high share)."""
    i = answers.index(true_answer)
    p = {a: 0.0 for a in answers}
    if i == 0:
        p[answers[0]], p[answers[1]] = 1 - PAYER_CLAIMS_DEBT, PAYER_CLAIMS_DEBT
        return p
    p[true_answer] += RIGHT
    p[answers[i - 1]] += TOO_LOW
    p[answers[min(i + 1, len(answers) - 1)]] += TOO_HIGH
    return p


def _full(t):
    carries = CUSTOMERS[t].months != "none"
    yes = CARRIER_SAYS_FULL if carries else 1 - PAYER_CLAIMS_DEBT
    return {"yes": yes, "no": 1 - yes}


# Each question: (wording, answers, likelihood(customer type) -> {answer: probability})
QUESTIONS = {}


def _add_direct(key, wording, answers, attribute):
    QUESTIONS[key] = (wording, answers,
                      lambda t: _noisy(_attributes(CUSTOMERS[t])[attribute], answers))


QUESTIONS["full"] = ("Do you pay your full bill every month?", ("yes", "no"), _full)
MONTHS = ("none", "a few", "most")
QUESTIONS["months"] = ("In the last year, how many months did you carry a balance?", MONTHS,
                       lambda t: _leans_low(CUSTOMERS[t].months, MONTHS))
_add_direct("spend", "About how much do you put on cards each month?",
            ("under $1,000", "$1,000 to $3,000", "over $3,000"), "spend")
_add_direct("food", "Is more than half your spending on groceries and dining?", ("yes", "no"), "food")
_add_direct("travel", "Do you travel often?", ("yes", "no"), "travel")
SIZES = ("none", "under $3,000", "over $3,000")
QUESTIONS["size"] = ("When you carry a balance, about how big does it get?", SIZES,
                     lambda t: _leans_low(_attributes(CUSTOMERS[t])["size"], SIZES))

# One broad question: covers more ground in one turn, but people pick the
# wrong description more often: 80% right for people who pay in full, and
# people who carry a balance pick a pay-in-full answer 25% of the time.
BROAD_ANSWERS = ("I pay in full, mostly everyday spending",
                 "I pay in full, a lot on food or travel",
                 "I sometimes or often carry a balance")


def _broad(t):
    c = CUSTOMERS[t]
    everyday, food_travel, carry = BROAD_ANSWERS
    if c.months != "none":
        return {everyday: 0.20, food_travel: 0.05, carry: 1 - CARRIER_SAYS_FULL}
    if c.mix["food"] >= 0.5 or c.mix["travel"] >= 0.2:
        return {everyday: 0.15, food_travel: 0.80, carry: PAYER_CLAIMS_DEBT}
    return {everyday: 0.80, food_travel: 0.15, carry: PAYER_CLAIMS_DEBT}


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
ORDER = {q: i for i, q in enumerate(list(QUESTIONS) + [PATIENCE_Q])}
USEFUL = [q for q in QUESTIONS if q not in ("has_card", "score", "online")]


# ---------- beliefs ----------

def first_best(items, key):
    """The first item, in the order given, whose key is within TOL of the
    smallest, and that smallest value. Ties are broken by this fixed order, so
    results never depend on floating-point noise or Python's hash seed."""
    scored = [(key(x), x) for x in items]
    best = min(v for v, _ in scored)
    return next(x for v, x in scored if v <= best + TOL), best


@lru_cache(maxsize=None)
def type_belief(history):
    """P(customer type | answers so far). history = frozenset of (question, answer)."""
    w = dict(PRIOR)
    for q, a in sorted(history, key=lambda qa: ORDER[qa[0]]):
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
    return first_best(CARD_NAMES, lambda c: sum(b[t] * LOSS[t][c] for t in TYPES))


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
    Returns choose(history, past_short) -> next question, or None to stop
    and recommend, plus value, q_value and options for analysis.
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
        limit = horizon if horizon is not None else LONG
        options = _options(history, past_short)
        if len(history) >= limit or not options:
            return None
        return first_best(options, lambda q: q_value(history, q, past_short))[0]

    return SimpleNamespace(choose=choose, value=value, q_value=q_value, options=_options)


# ---------- scoring ----------

def expected(choose_for, true_type, patience, value):
    """Exact expected value of value(card), for the card recommended to one
    customer type and patience, over all answers."""
    choose = choose_for(patience)

    def rec(history, prob):
        n = len(history)
        if n == patience:
            return prob * value(recommend(history)[0])
        q = choose(history, n >= SHORT)
        if q is None:
            return prob * value(recommend(history)[0])
        if q == PATIENCE_Q:
            probs = PATIENCE_LIK[patience]
        else:
            probs = LIK[q][true_type]
        return sum(rec(history | {(q, a)}, prob * p) for a, p in probs.items() if p > 0)

    return rec(frozenset(), 1.0)


def expected_loss(choose_for, true_type, patience):
    """Exact expected loss for one customer type and patience, over all answers."""
    return expected(choose_for, true_type, patience, lambda card: LOSS[true_type][card])


def score(choose_for):
    by_patience = {}
    for patience in (SHORT, LONG):
        by_patience[patience] = sum(PRIOR[t] * expected_loss(choose_for, t, patience) for t in TYPES)
    average = (1 - P_LONG) * by_patience[SHORT] + P_LONG * by_patience[LONG]
    return by_patience[SHORT], by_patience[LONG], average


def bayes_risk(questions):
    """Expected loss after asking every question in `questions`, averaged over
    customer types and their answers. Exact."""
    questions = tuple(q for q in questions if informative(q))
    return _bayes_risk(questions)


@lru_cache(maxsize=None)
def _bayes_risk(questions):
    def walk(i, weights):
        if i == len(questions):
            return min(sum(w * LOSS[t][c] for w, t in zip(weights, TYPES)) for c in CARD_NAMES)
        q = questions[i]
        return sum(walk(i + 1, [w * LIK[q][t][a] for w, t in zip(weights, TYPES)])
                   for a in QUESTIONS[q][1])
    return walk(0, [PRIOR[t] for t in TYPES])


def informative(q):
    """False for a question whose answers are equally likely for every type."""
    return len({tuple(LIK[q][t].values()) for t in TYPES}) > 1


def random_order(pool):
    """Asking questions from `pool` in a random order: (loss at 5, at 8, average).

    Order does not change the final belief, so a person who answers k questions
    ends up with a random set of k questions. This averages the loss over every
    such set. Exact, no simulation."""
    def at(k):
        sets = list(itertools.combinations(pool, k))
        return sum(bayes_risk(qs) for qs in sets) / len(sets)
    short, long_ = at(SHORT), at(LONG)
    return short, long_, (1 - P_LONG) * short + P_LONG * long_


# ---------- how often the card is the right one ----------

BEST = {t: first_best(CARD_NAMES, lambda c, t=t: LOSS[t][c])[0] for t in TYPES}


def right_share(choose_for):
    """Share of people who end up with their best card: (answers 5, answers 8,
    average). Exact."""
    by_patience = {}
    for patience in (SHORT, LONG):
        by_patience[patience] = sum(
            PRIOR[t] * expected(choose_for, t, patience,
                                lambda card, t=t: 1.0 if card == BEST[t] else 0.0)
            for t in TYPES)
    average = (1 - P_LONG) * by_patience[SHORT] + P_LONG * by_patience[LONG]
    return by_patience[SHORT], by_patience[LONG], average


def right_share_set(questions):
    """Chance of ending up with the best card after asking every question in
    `questions`, averaged over customer types and their answers. Exact."""
    return _right_share_set(tuple(sorted((q for q in questions if informative(q)),
                                         key=ORDER.get)))


@lru_cache(maxsize=None)
def _right_share_set(questions):
    total = 0.0
    for answers in itertools.product(*(QUESTIONS[q][1] for q in questions)):
        card = recommend(frozenset(zip(questions, answers)))[0]
        for t in TYPES:
            if card == BEST[t]:
                p = PRIOR[t]
                for q, a in zip(questions, answers):
                    p *= LIK[q][t][a]
                total += p
    return total


def random_order_right(pool):
    """Share who end up with their best card when questions from `pool` are
    asked in a random order: (at 5, at 8, average). Exact, no simulation."""
    def at(k):
        sets = list(itertools.combinations(pool, k))
        return sum(right_share_set(qs) for qs in sets) / len(sets)
    short, long_ = at(SHORT), at(LONG)
    return short, long_, (1 - P_LONG) * short + P_LONG * long_


def greedy_ties(pool):
    """Questions that most lower the loss of the recommendation right after
    their answer, looking one step ahead only."""
    def tied(history):
        asked = {q for q, _ in history}
        options = [q for q in pool if q not in asked]
        if not options:
            return []
        vals = {q: sum(p * recommend(history | {(q, a)})[1]
                       for a, p in answer_probs(history, q).items() if p > 0)
                for q in options}
        best = min(vals.values())
        return [q for q in options if vals[q] <= best + TOL]
    return tied


def plan_ties(plan):
    """Questions that are best for a planner, counting every tie."""
    def tied(history):
        options = plan.options(history, False)
        if not options:
            return []
        vals = {q: plan.q_value(history, q, False) for q in options}
        best = min(vals.values())
        return [q for q in options if vals[q] <= best + TOL]
    return tied


def loss_range(tied):
    """Many policies pick only among the `tied` questions at every point but
    break ties differently. Over all of them, the lowest and highest expected
    loss: ((at 5), (at 8), (average)), each as (low, high). Exact."""
    @lru_cache(maxsize=None)
    def bounds(history, horizon):
        if len(history) == horizon:
            r = recommend(history)[1]
            return r, r
        qs = tied(history)
        if not qs:
            r = recommend(history)[1]
            return r, r
        sums = [[sum(p * bounds(history | {(q, a)}, horizon)[i]
                     for a, p in answer_probs(history, q).items() if p > 0) for i in (0, 1)]
                for q in qs]
        return min(x[0] for x in sums), max(x[1] for x in sums)

    @lru_cache(maxsize=None)
    def average(history):
        if len(history) == SHORT:
            r = recommend(history)[1]
            lo, hi = bounds(history, LONG)
            return (1 - P_LONG) * r + P_LONG * lo, (1 - P_LONG) * r + P_LONG * hi
        qs = tied(history)
        sums = [[sum(p * average(history | {(q, a)})[i]
                     for a, p in answer_probs(history, q).items() if p > 0) for i in (0, 1)]
                for q in qs]
        return min(x[0] for x in sums), max(x[1] for x in sums)

    root = frozenset()
    return bounds(root, SHORT), bounds(root, LONG), average(root)


def patience_check(pool):
    """At every possible point before question 5, compare asking about patience
    with the best card question. Returns counts (worse, tied, better)."""
    plan = make_planner(list(pool) + [PATIENCE_Q], None)
    counts = [0, 0, 0]
    for k in range(SHORT):
        for qs in itertools.combinations(pool, k):
            for answers in itertools.product(*(QUESTIONS[q][1] for q in qs)):
                h = frozenset(zip(qs, answers))
                ask = plan.q_value(h, PATIENCE_Q, False)
                best = min(plan.q_value(h, q, False) for q in pool if q not in qs)
                counts[0 if ask > best + TOL else 2 if ask < best - TOL else 1] += 1
    return tuple(counts)


def first_questions(plan, past_short=False, steps=3):
    """The question it opens with, and what it asks next after the most likely answer."""
    history, out = frozenset(), []
    for _ in range(steps):
        q = plan.choose(history, past_short)
        if q is None:
            break
        probs = answer_probs(history, q)
        a = max(probs, key=probs.get)
        out.append(f'{q} ("{a}")')
        history = history | {(q, a)}
    return ", ".join(out)


def money(x):
    return f"${x:,.2f}"


def main():
    no_questions = bayes_risk(())
    plan_short = make_planner(USEFUL, SHORT)
    plan_long = make_planner(USEFUL, LONG)
    plan_mixed = make_planner(USEFUL, None)
    plan_option = make_planner(USEFUL + [PATIENCE_Q], None)

    ranges = [
        ("Picks the best next question, one step at a time", loss_range(greedy_ties(USEFUL))),
        ("Best plan for people who answer 8", loss_range(plan_ties(plan_long))),
    ]
    mixed = score(lambda p: plan_mixed.choose)
    option = score(lambda p: plan_option.choose)
    oracle = score(lambda p: (plan_short if p == SHORT else plan_long).choose)

    print("Expected loss, dollars a year per customer\n")
    print("| How the adviser picks questions | Person answers 5 | Person answers 8 | Average |")
    print("|---|---:|---:|---:|")
    rows = [
        ("Ask nothing, same card for everyone", (no_questions,) * 3),
        (f"Random order, all {len(QUESTIONS)} questions", random_order(list(QUESTIONS))),
        (f"Random order, the {len(USEFUL)} useful questions", random_order(USEFUL)),
    ]
    for name, (s, l, avg) in rows:
        print(f"| {name} | {money(s)} | {money(l)} | {money(avg)} |")
    def span(lohi):
        lo, hi = lohi
        return money(lo) if hi - lo < 0.005 else f"{money(lo)} to {money(hi)}"
    for name, (s5, l8, avg) in ranges:
        print(f"| {name} | {span(s5)} | {span(l8)} | {span(avg)} |")
    for name, (s, l, avg) in [
        ("Best plan for the 50/50 chance of 5 or 8", mixed),
        ('Same, and may ask "do you have a few minutes?"', option),
        ("Knows each person's patience (best case)", oracle),
    ]:
        print(f"| {name} | {money(s)} | {money(l)} | {money(avg)} |")

    print("\nShare of people who end up with their best card\n")
    print("| How the adviser picks questions | Person answers 5 | Person answers 8 | Average |")
    print("|---|---:|---:|---:|")
    for name, (s, l, avg) in [
        ("Ask nothing, same card for everyone", (right_share_set(()),) * 3),
        (f"Random order, all {len(QUESTIONS)} questions", random_order_right(list(QUESTIONS))),
        (f"Random order, the {len(USEFUL)} useful questions", random_order_right(USEFUL)),
        ("Best plan for the 50/50 chance of 5 or 8", right_share(lambda p: plan_mixed.choose)),
        ("Knows each person's patience (best case)",
         right_share(lambda p: (plan_short if p == SHORT else plan_long).choose)),
    ]:
        print(f"| {name} | {s:.1%} | {l:.1%} | {avg:.1%} |")

    print(f"\nBest possible for people who stop at 5: {money(plan_short.value(frozenset(), False))}")
    print(f"50/50 plan minus the best case: {mixed[2] - oracle[2]:.6f} dollars")
    print(f"Patience option minus 50/50 plan: {option[2] - mixed[2]:.6f} dollars")
    worse, tied, better = patience_check(USEFUL)
    print(f"Asking about patience before question 5, against the best card question: "
          f"worse at {worse:,} points, tied at {tied:,}, better at {better:,}")

    print("\nLoss by customer type, 50/50 plan (stops at 5 / answers 8):")
    for t in TYPES:
        s5 = expected_loss(lambda p: plan_mixed.choose, t, SHORT)
        s8 = expected_loss(lambda p: plan_mixed.choose, t, LONG)
        print(f"  {t}. {CUSTOMERS[t].label}: {money(s5)} / {money(s8)}")

    print("\nIf the adviser could ask only one question:")
    for q in sorted(USEFUL, key=lambda q: bayes_risk((q,))):
        print(f"  {money(bayes_risk((q,)))}  {QUESTIONS[q][0]}")

    print("\nOpening questions (following the most likely answer):")
    print("  best plan for 5:      ", first_questions(plan_short))
    print("  best plan for 50/50:  ", first_questions(plan_mixed))
    print("  with the option:      ", first_questions(plan_option))


if __name__ == "__main__":
    main()
