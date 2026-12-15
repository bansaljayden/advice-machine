"""The adviser from adviser.py, with settings that can be changed.

adviser.py fixes its settings when it loads. This version takes them as
arguments, so experiments can ask what happens when they change:

- short, long: how many questions the two kinds of people answer
- p_long: the chance a person answers `long` questions
- accuracy: how often spending answers are right
- carrier_says_full, payer_claims_debt, right, too_low, too_high,
  broad_right: how answers about debt go wrong (see adviser.py)
- patience_accuracy: how often the patience question gets the true answer
- shares: how common each customer type is

At the default settings it gives exactly the numbers adviser.py gives.
tests/test_model.py checks that.
"""

import itertools
import os
import sys
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import adviser as A  # noqa: E402  (question wordings and answers)
from matrix import CUSTOMERS, loss_matrix  # noqa: E402

TYPES = list(CUSTOMERS)
TOL = A.TOL
PATIENCE_Q = A.PATIENCE_Q
FEW, QUICK = A.PATIENCE_ANSWERS
ANSWERS = {q: A.QUESTIONS[q][1] for q in A.QUESTIONS}
ANSWERS[PATIENCE_Q] = A.PATIENCE_ANSWERS
ORDER = {q: i for i, q in enumerate(ANSWERS)}
USEFUL = list(A.USEFUL)

DEFAULTS = dict(short=5, long=8, p_long=0.5, accuracy=0.85, carrier_says_full=0.25,
                payer_claims_debt=0.05, right=0.59, too_low=0.26, too_high=0.15,
                broad_right=0.80, patience_accuracy=0.8, shares=None)

first_best = A.first_best


def likelihoods(accuracy, carrier_says_full, payer_claims_debt, right, too_low,
                too_high, broad_right):
    """question -> customer type -> {answer: probability}."""
    def noisy(true, answers):
        wrong = (1 - accuracy) / (len(answers) - 1)
        return {a: accuracy if a == true else wrong for a in answers}

    def leans_low(true, answers):
        i = answers.index(true)
        p = dict.fromkeys(answers, 0.0)
        if i == 0:
            p[answers[0]], p[answers[1]] = 1 - payer_claims_debt, payer_claims_debt
            return p
        p[true] += right
        p[answers[i - 1]] += too_low
        p[answers[min(i + 1, len(answers) - 1)]] += too_high
        return p

    def full(c):
        yes = carrier_says_full if c.months != "none" else 1 - payer_claims_debt
        return {"yes": yes, "no": 1 - yes}

    def broad(c):
        everyday, food_travel, carry = A.BROAD_ANSWERS
        if c.months != "none":
            return {everyday: 0.8 * carrier_says_full, food_travel: 0.2 * carrier_says_full,
                    carry: 1 - carrier_says_full}
        wrong = 1 - broad_right - payer_claims_debt
        if c.mix["food"] >= 0.5 or c.mix["travel"] >= 0.2:
            return {everyday: wrong, food_travel: broad_right, carry: payer_claims_debt}
        return {everyday: broad_right, food_travel: wrong, carry: payer_claims_debt}

    lik = {q: dict(A.LIK[q]) for q in A.QUESTIONS}  # hints and useless questions as they are
    for t in TYPES:
        c, attrs = CUSTOMERS[t], A._attributes(CUSTOMERS[t])
        lik["full"][t] = full(c)
        lik["months"][t] = leans_low(c.months, A.MONTHS)
        lik["size"][t] = leans_low(attrs["size"], A.SIZES)
        lik["broad"][t] = broad(c)
        for q in ("spend", "food", "travel"):
            lik[q][t] = noisy(attrs[q], ANSWERS[q])
    return lik


class Model:
    def __init__(self, **settings):
        unknown = set(settings) - set(DEFAULTS)
        if unknown:
            raise TypeError(f"unknown settings: {sorted(unknown)}")
        s = {**DEFAULTS, **settings}
        self.settings = s
        self.short, self.long, self.p_long0 = s["short"], s["long"], s["p_long"]
        self.prior = dict(s["shares"] or {t: CUSTOMERS[t].share for t in TYPES})
        if abs(sum(self.prior.values()) - 1) > 1e-9:
            raise ValueError("shares must add up to 1")
        self.lik = likelihoods(s["accuracy"], s["carrier_says_full"], s["payer_claims_debt"],
                               s["right"], s["too_low"], s["too_high"], s["broad_right"])
        self.loss = loss_matrix()
        self.cards = list(self.loss[TYPES[0]])
        pa = s["patience_accuracy"]
        self.patience_lik = {self.long: {FEW: pa, QUICK: 1 - pa},
                             self.short: {FEW: 1 - pa, QUICK: pa}}
        self._weights, self._rec, self._probs = {}, {}, {}

    # ---------- beliefs ----------

    def weights(self, h):
        """P(type and these answers) for each type, and their total."""
        w = self._weights.get(h)
        if w is None:
            x = dict(self.prior)
            for q, a in sorted(h, key=lambda qa: ORDER[qa[0]]):
                if q != PATIENCE_Q:
                    for t in TYPES:
                        x[t] *= self.lik[q][t][a]
            w = self._weights[h] = (x, sum(x.values()))
        return w

    def belief(self, h):
        x, total = self.weights(h)
        return {t: x[t] / total for t in TYPES}

    def p_long(self, h):
        for q, a in h:
            if q == PATIENCE_Q:
                yes = self.p_long0 * self.patience_lik[self.long][a]
                return yes / (yes + (1 - self.p_long0) * self.patience_lik[self.short][a])
        return self.p_long0

    def recommend(self, h):
        r = self._rec.get(h)
        if r is None:
            b = self.belief(h)
            r = self._rec[h] = first_best(
                self.cards, lambda c: sum(b[t] * self.loss[t][c] for t in TYPES))
        return r

    def answer_probs(self, h, q):
        key = (h, q)
        p = self._probs.get(key)
        if p is None:
            if q == PATIENCE_Q:
                pl = self.p_long(h)
                p = {a: pl * self.patience_lik[self.long][a]
                     + (1 - pl) * self.patience_lik[self.short][a] for a in ANSWERS[q]}
            else:
                b = self.belief(h)
                p = {a: sum(b[t] * self.lik[q][t][a] for t in TYPES) for a in ANSWERS[q]}
            self._probs[key] = p
        return p

    # ---------- planning ----------

    def planner(self, pool, horizon):
        """Best next question by backward induction, as in adviser.py.
        horizon is short or long when patience is known, None for the mix."""
        pool, short, long_ = tuple(pool), self.short, self.long
        values, choices = {}, {}

        def options(h, past_short):
            asked = {q for q, _ in h}
            out = [q for q in pool if q not in asked]
            if past_short or horizon is not None:
                out = [q for q in out if q != PATIENCE_Q]
            return out

        def value(h, past_short):
            key = (h, past_short)
            v = values.get(key)
            if v is None:
                n, stop = len(h), self.recommend(h)[1]
                if horizon is None and n == short and not past_short:
                    pl = self.p_long(h)
                    v = (1 - pl) * stop + pl * value(h, True)
                else:
                    limit = long_ if horizon is None else horizon
                    opts = options(h, past_short)
                    v = stop if n >= limit or not opts else min(
                        q_value(h, q, past_short) for q in opts)
                values[key] = v
            return v

        def q_value(h, q, past_short):
            return sum(p * value(h | {(q, a)}, past_short)
                       for a, p in self.answer_probs(h, q).items() if p > 0)

        def choose(h, past_short):
            key = (h, past_short)
            if key not in choices:
                limit = long_ if horizon is None else horizon
                opts = options(h, past_short)
                choices[key] = (None if len(h) >= limit or not opts else
                                first_best(opts, lambda q: q_value(h, q, past_short))[0])
            return choices[key]

        return SimpleNamespace(choose=choose, value=value, q_value=q_value, options=options)

    # ---------- scoring ----------

    def expected_loss(self, choose_for, t, patience):
        """Exact expected loss for one customer type and patience, found by
        following the policy's choices through every answer the type can give."""
        choose = choose_for(patience)

        def rec(h, prob):
            n = len(h)
            q = None if n == patience else choose(h, n >= self.short)
            if q is None:
                return prob * self.loss[t][self.recommend(h)[0]]
            probs = self.patience_lik[patience] if q == PATIENCE_Q else self.lik[q][t]
            return sum(rec(h | {(q, a)}, prob * p) for a, p in probs.items() if p > 0)

        return rec(frozenset(), 1.0)

    def score(self, choose_for):
        """(loss for people who answer short, for people who answer long, average)."""
        s = sum(self.prior[t] * self.expected_loss(choose_for, t, self.short) for t in TYPES)
        lo = sum(self.prior[t] * self.expected_loss(choose_for, t, self.long) for t in TYPES)
        return s, lo, (1 - self.p_long0) * s + self.p_long0 * lo

    def patience_check(self, pool):
        """At every possible point before question `short`, compare asking
        about patience with the best card question. Returns (worse, tied,
        better) counts and the points where it is better, with the gain."""
        plan = self.planner(list(pool) + [PATIENCE_Q], None)
        counts, better = [0, 0, 0], []
        for k in range(self.short):
            for qs in itertools.combinations(pool, k):
                for answers in itertools.product(*(ANSWERS[q] for q in qs)):
                    h = frozenset(zip(qs, answers))
                    if self.weights(h)[1] <= 0:
                        continue  # nobody gives these answers
                    ask = plan.q_value(h, PATIENCE_Q, False)
                    best = min(plan.q_value(h, q, False) for q in pool if q not in qs)
                    i = 0 if ask > best + TOL else 2 if ask < best - TOL else 1
                    counts[i] += 1
                    if i == 2:
                        better.append((h, best - ask))
        return tuple(counts), better

    # ---------- the comparison used by the experiments ----------

    def patience_summary(self, pool=USEFUL, check=True):
        """Losses with and without the patience question, each computed two
        ways (the planner's value and following its choices type by type)."""
        mixed = self.planner(pool, None)
        option = self.planner(list(pool) + [PATIENCE_Q], None)
        knows_short = self.planner(pool, self.short)
        knows_long = self.planner(pool, self.long)
        root = frozenset()
        values = {
            "knows": (1 - self.p_long0) * knows_short.value(root, False)
                     + self.p_long0 * knows_long.value(root, False),
            "mixed": mixed.value(root, False),
            "option": option.value(root, False),
        }
        scored = {
            "knows": self.score(lambda p: (knows_short if p == self.short else knows_long).choose)[2],
            "mixed": self.score(lambda p: mixed.choose)[2],
            "option": self.score(lambda p: option.choose)[2],
        }
        # The plans never ask about patience, so the checks above never touch
        # it. Check its value too: open with it, then follow the best plan.
        values["ask_first"] = option.q_value(root, PATIENCE_Q, False)

        def ask_first(patience):
            return lambda h, past_short: PATIENCE_Q if not h else option.choose(h, past_short)

        scored["ask_first"] = self.score(ask_first)[2]
        for k in values:
            if abs(values[k] - scored[k]) > 1e-7:
                raise AssertionError(f"{k}: planner {values[k]!r} but scoring {scored[k]!r}")
        out = SimpleNamespace(**values, mixed_plan=mixed, option_plan=option,
                              opens_with=option.choose(root, False))
        if check:
            out.counts, out.better = self.patience_check(pool)
        return out
