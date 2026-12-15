"""A statement check: exact, but worth nothing if the person stops partway.

The ordinary debt questions are noisy, because people lean toward denying
debt. A statement check ("open your last statements and read me a few
numbers") gets the debt side exactly: how many months a balance was carried
and how big it gets. Spending and where it goes still take ordinary
questions. The check takes `k` turns, and it is worth nothing unless the
person finishes it.

This uses the 5-or-8 model from adviser.py: a person answers 5 questions or
8, and the adviser doesn't know which. A person who answers 5 stops partway
through any check that would run past question 5. The adviser may also ask
"do you have a few minutes?", which uses a turn.

When does asking about patience first pay?

Every loss is computed two ways: by the planner from its beliefs, and by
following its choices for every customer type and patience, through every
answer. The script stops if they differ. The check section also simulates
people one at a time, and the paired section finds each gain two more ways:
by listing every combination of answers a person could give, and by
simulating people who each meet both plans.

Run: python experiments/chain.py length      (about a minute)
     python experiments/chain.py accuracy    (about a minute)
     python experiments/chain.py split       (about a minute)
     python experiments/chain.py flip        (about a minute)
     python experiments/chain.py horizons    (about a minute)
     python experiments/chain.py check       (about a minute: simulated people)
     python experiments/chain.py paired      (about a minute: the gains, two more ways)
"""

import gc
import itertools
import math
import random
import statistics
import sys
from types import SimpleNamespace

from model import ORDER, PATIENCE_Q, TOL, TYPES, USEFUL, Model, first_best
import adviser as A  # noqa: E402  (model.py puts the repo folder on the path)
from matrix import CUSTOMERS  # noqa: E402

CHECK = "statement"
ROOT = frozenset()
SAME = 1e-7  # the two ways must agree this closely


def debt(t):
    """What a statement check finds: months with a balance, and its size."""
    a = A._attributes(CUSTOMERS[t])
    return f"{a['months']}, {a['size']}"


TRUTH = {t: debt(t) for t in TYPES}
CHECK_ANSWERS = tuple(dict.fromkeys(TRUTH[t] for t in TYPES))


class ChainModel(Model):
    def __init__(self, k=3, **settings):
        super().__init__(**settings)
        self.k = k
        self.lik[CHECK] = {t: {a: float(a == TRUTH[t]) for a in CHECK_ANSWERS} for t in TYPES}

    # ---------- beliefs, with the check ----------

    def weights(self, h):
        """As in model.py; the check goes after the other questions."""
        w = self._weights.get(h)
        if w is None:
            x = dict(self.prior)
            for q, a in sorted(h, key=lambda qa: ORDER.get(qa[0], len(ORDER))):
                if q != PATIENCE_Q:
                    for t in TYPES:
                        x[t] *= self.lik[q][t][a]
            w = self._weights[h] = (x, sum(x.values()))
        return w

    def answer_probs(self, h, q):
        if q != CHECK:
            return super().answer_probs(h, q)
        key = (h, q)
        p = self._probs.get(key)
        if p is None:
            b = self.belief(h)
            p = self._probs[key] = {a: sum(b[t] * self.lik[q][t][a] for t in TYPES)
                                    for a in CHECK_ANSWERS}
        return p

    def answer_dist(self, q, t, patience):
        """How a person of type t with this patience answers q."""
        return self.patience_lik[patience] if q == PATIENCE_Q else self.lik[q][t]

    def turns(self, h):
        """Turns used so far: the check counts k."""
        return len(h) + (self.k - 1) * any(q == CHECK for q, _ in h)

    # ---------- planning ----------

    def chain_planner(self, pool, horizon):
        """Best next step by backward induction, as in adviser.py, with the
        check as one more choice. horizon is short or long when patience is
        known, None for the mix."""
        pool, short, long_, k = tuple(pool), self.short, self.long, self.k
        values, choices = {}, {}

        def options(h, past_short):
            asked = {q for q, _ in h}
            out = [q for q in pool if q not in asked]
            if past_short or horizon is not None:
                out = [q for q in out if q != PATIENCE_Q]
            if self.turns(h) + k > (long_ if horizon is None else horizon):
                out = [q for q in out if q != CHECK]  # nobody could finish it
            return out

        def value(h, past_short):
            key = (h, past_short)
            v = values.get(key)
            if v is None:
                n, stop = self.turns(h), self.recommend(h)[1]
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
            if q != CHECK:
                return sum(p * value(h | {(q, a)}, past_short)
                           for a, p in self.answer_probs(h, q).items() if p > 0)
            stop, end = self.recommend(h)[1], self.turns(h) + k

            def finished(ps):
                return sum(p * value(h | {(CHECK, a)}, ps)
                           for a, p in self.answer_probs(h, CHECK).items() if p > 0)

            if horizon is not None:
                return finished(False) if end <= horizon else stop
            if past_short:
                return finished(True) if end <= long_ else stop
            if end <= short:
                return finished(False)
            if end <= long_:  # only people who answer long finish it
                pl = self.p_long(h)
                return (1 - pl) * stop + pl * finished(True)
            return stop

        def choose(h, past_short):
            key = (h, past_short)
            if key not in choices:
                limit = long_ if horizon is None else horizon
                opts = options(h, past_short)
                choices[key] = (None if self.turns(h) >= limit or not opts else
                                first_best(opts, lambda q: q_value(h, q, past_short))[0])
            return choices[key]

        return SimpleNamespace(choose=choose, value=value, q_value=q_value)

    # ---------- scoring, the second way ----------

    def chain_loss(self, choose_for, t, patience):
        """Follow the plan for one customer type and patience, through every
        answer. Someone who stops partway through the check learns nothing
        from it."""
        choose = choose_for(patience)

        def rec(h, prob):
            n = self.turns(h)
            q = None if n >= patience else choose(h, n >= self.short)
            if q is None or (q == CHECK and n + self.k > patience):
                return prob * self.loss[t][self.recommend(h)[0]]
            if q == CHECK:
                return rec(h | {(CHECK, TRUTH[t])}, prob)
            return sum(rec(h | {(q, a)}, prob * p)
                       for a, p in self.answer_dist(q, t, patience).items() if p > 0)

        return rec(ROOT, 1.0)

    def chain_score(self, choose_for):
        """(loss for people who answer short, for people who answer long, average)."""
        s = sum(self.prior[t] * self.chain_loss(choose_for, t, self.short) for t in TYPES)
        lo = sum(self.prior[t] * self.chain_loss(choose_for, t, self.long) for t in TYPES)
        return s, lo, (1 - self.p_long0) * s + self.p_long0 * lo

    def share_asked(self, choose_for, target=CHECK):
        """Share of people the plan asks `target`, and the share who answer
        it in full (for the check: who finish it)."""
        def use(t, patience):
            choose = choose_for(patience)

            def rec(h, prob):
                n = self.turns(h)
                q = None if n >= patience else choose(h, n >= self.short)
                fits = q != CHECK or n + self.k <= patience
                if q == target:
                    return prob, prob if fits else 0.0
                if q is None or not fits:
                    return 0.0, 0.0
                parts = [rec(h | {(q, a)}, prob * p)
                         for a, p in self.answer_dist(q, t, patience).items() if p > 0]
                return math.fsum(x for x, _ in parts), math.fsum(y for _, y in parts)

            return rec(ROOT, 1.0)

        asked = done = 0.0
        for L, w in ((self.short, 1 - self.p_long0), (self.long, self.p_long0)):
            for t in TYPES:
                a, d = use(t, L)
                asked, done = asked + w * self.prior[t] * a, done + w * self.prior[t] * d
        return asked, done

    # ---------- simulated people and listed answers ----------

    def person(self, t, patience, rng):
        """A simulated person of type t: their answer to every question,
        drawn up front so that two plans can meet the same person."""
        answers = {CHECK: TRUTH[t]}
        for q in USEFUL + [PATIENCE_Q]:
            probs = self.answer_dist(q, t, patience)
            keys = list(probs)
            answers[q] = rng.choices(keys, [probs[a] for a in keys])[0]
        return t, patience, answers

    def follow(self, choose_for, person):
        """The loss when the plan meets this person."""
        t, patience, answers = person
        choose, h = choose_for(patience), ROOT
        while True:
            used = self.turns(h)
            q = None if used >= patience else choose(h, used >= self.short)
            if q is None or (q == CHECK and used + self.k > patience):
                break
            h = h | {(q, answers[q])}
        return self.loss[t][self.recommend(h)[0]]

    def simulate(self, choose_for, patience, n, rng):
        """Mean loss and its standard error over n simulated people."""
        weights = [self.prior[t] for t in TYPES]
        return mean_se([self.follow(choose_for, self.person(rng.choices(TYPES, weights)[0], patience, rng))
                        for _ in range(n)])

    def simulate_gain(self, choose_for_a, choose_for_b, n, rng):
        """Mean and standard error of (loss under a) minus (loss under b)
        over about n simulated people who each meet both plans. Each
        patience and customer type gets its fixed share of the n people."""
        mean = var = 0.0
        for L, w in ((self.short, 1 - self.p_long0), (self.long, self.p_long0)):
            for t in TYPES:
                share, diffs = w * self.prior[t], []
                for _ in range(max(2, round(n * w * self.prior[t]))):
                    p = self.person(t, L, rng)
                    diffs.append(self.follow(choose_for_a, p) - self.follow(choose_for_b, p))
                mean += share * math.fsum(diffs) / len(diffs)
                var += share ** 2 * statistics.variance(diffs) / len(diffs)
        return mean, math.sqrt(var)

    def listed_loss(self, choose_for, questions):
        """The average loss found by listing every combination of answers a
        person could give to `questions`, with its chance, and letting the
        plan meet each one. No sampling, and none of the planner's code."""
        parts = []
        for L, w in ((self.short, 1 - self.p_long0), (self.long, self.p_long0)):
            for t in TYPES:
                branches = [[(a, p) for a, p in self.answer_dist(q, t, L).items() if p > 0]
                            for q in questions]
                for combo in itertools.product(*branches):
                    answers = {q: a for q, (a, _) in zip(questions, combo)}
                    answers[CHECK] = TRUTH[t]
                    chance = w * self.prior[t] * math.prod(p for _, p in combo)
                    parts.append(chance * self.follow(choose_for, (t, L, answers)))
        return math.fsum(parts)


def mean_se(xs):
    return math.fsum(xs) / len(xs), statistics.stdev(xs) / math.sqrt(len(xs))


def summary(k, pool=None, **settings):
    """Every plan for one check length and setting, each checked two ways."""
    m = ChainModel(k=k, **settings)
    base = list(pool or USEFUL)
    with_check = base + [CHECK]
    plain = m.chain_planner(base, None)  # no check: the plan from adviser.py
    mixed = m.chain_planner(with_check, None)
    option = m.chain_planner(with_check + [PATIENCE_Q], None)
    knows = {L: m.chain_planner(with_check, L) for L in (m.short, m.long)}

    def ask_first(L):
        return lambda h, past_short: PATIENCE_Q if not h else option.choose(h, past_short)

    knows_value = ((1 - m.p_long0) * knows[m.short].value(ROOT, False)
                   + m.p_long0 * knows[m.long].value(ROOT, False))
    loss = {}
    for name, choose_for, value in (
            ("plain", lambda L: plain.choose, plain.value(ROOT, False)),
            ("mixed", lambda L: mixed.choose, mixed.value(ROOT, False)),
            ("may", lambda L: option.choose, option.value(ROOT, False)),
            ("first", ask_first, option.q_value(ROOT, PATIENCE_Q, False)),
            ("knows", lambda L: knows[L].choose, knows_value)):
        scored = m.chain_score(choose_for)
        if abs(scored[2] - value) > SAME:
            raise AssertionError(f"{name}: planner {value!r} but scoring {scored!r}")
        loss[name] = scored

    # Points before question `short` that the plan without the patience
    # question reaches: is asking about patience there better than the best
    # other step?
    worse = tied = better = 0
    top, todo = 0.0, [ROOT]
    while todo:
        h = todo.pop()
        n = m.turns(h)
        q = None if n >= m.short else mixed.choose(h, False)
        if q is None:
            continue
        asked = {x for x, _ in h}
        gap = (min(option.q_value(h, x, False) for x in with_check if x not in asked)
               - option.q_value(h, PATIENCE_Q, False))
        if gap > TOL:
            better, top = better + 1, max(top, gap)
        elif gap < -TOL:
            worse += 1
        else:
            tied += 1
        if q != CHECK:
            todo += [h | {(q, a)} for a, p in m.answer_probs(h, q).items() if p > 0]
        elif n + k <= m.short:
            todo += [h | {(CHECK, a)} for a, p in m.answer_probs(h, CHECK).items() if p > 0]

    return SimpleNamespace(
        m=m, plans=dict(plain=plain, mixed=mixed, option=option, knows=knows), loss=loss,
        counts=(worse, tied, better), top=top,
        check_use=m.share_asked(lambda L: mixed.choose),
        asks=m.share_asked(lambda L: option.choose, PATIENCE_Q)[0],
        opens=(option.choose(ROOT, False), knows[m.short].choose(ROOT, False),
               knows[m.long].choose(ROOT, False)))


def gains(s):
    return s.loss["mixed"][2] - s.loss["may"][2] > TOL


HEADER = ("| Setting | No check | Knows | Plans for the mix | May ask | Worth knowing | Gain from asking "
          "| Asking it first costs | Better at | May ask: asks about patience "
          "| Mix: asks for the check / finished | First step |\n"
          "|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---|")


def row(label, k, **settings):
    s = summary(k, **settings)
    L = s.loss
    worse, tied, better = s.counts
    better_at = f"{better:,} of {worse + tied + better:,}" + (f" (up to ${s.top:.4f})" if better else "")
    started, finished = s.check_use
    return (f"| {label} | ${L['plain'][2]:.2f} | ${L['knows'][2]:.2f} | ${L['mixed'][2]:.2f} | "
            f"${L['may'][2]:.2f} | ${max(L['mixed'][2] - L['knows'][2], 0):.4f} | "
            f"${max(L['mixed'][2] - L['may'][2], 0):.4f} | ${L['first'][2] - L['may'][2]:.2f} | "
            f"{better_at} | {s.asks:.0%} | {started:.0%} / {finished:.0%} | {' / '.join(s.opens)} |"), s


def right(a):
    return f"patience question {a:.0%} right"


# (label, check length, settings, whether asking about patience gains there)
FLIP = [
    (f"check takes 6, {right(0.96)}", 6, dict(patience_accuracy=0.96), False),
    (f"check takes 6, {right(0.97)}", 6, dict(patience_accuracy=0.97), True),
    (f"check takes 6, {right(1.0)}", 6, dict(patience_accuracy=1.0), True),
    (f"check takes 6, 25% answer 8, {right(0.9)}", 6, dict(p_long=0.25, patience_accuracy=0.9), False),
    (f"check takes 6, 25% answer 8, {right(0.95)}", 6, dict(p_long=0.25, patience_accuracy=0.95), True),
    (f"check takes 6, 75% answer 8, {right(1.0)}", 6, dict(p_long=0.75, patience_accuracy=1.0), True),
    (f"check takes 7, {right(1.0)}", 7, dict(patience_accuracy=1.0), False),
]
HORIZONS = [
    (f"answers 4 or 8, check takes 5, {right(1.0)}", 5, dict(short=4, long=8, patience_accuracy=1.0), False),
    (f"answers 4 or 8, check takes 6, {right(1.0)}", 6, dict(short=4, long=8, patience_accuracy=1.0), True),
    (f"answers 4 or 8, check takes 6, {right(0.95)}", 6, dict(short=4, long=8, patience_accuracy=0.95), False),
    (f"answers 4 or 8, check takes 7, {right(1.0)}", 7, dict(short=4, long=8, patience_accuracy=1.0), True),
    (f"answers 5 or 10, check takes 6, {right(1.0)}", 6, dict(short=5, long=10, patience_accuracy=1.0), False),
    (f"answers 5 or 10, check takes 7, {right(1.0)}", 7, dict(short=5, long=10, patience_accuracy=1.0), False),
    (f"answers 5 or 10, check takes 8, {right(1.0)}", 8, dict(short=5, long=10, patience_accuracy=1.0), True),
]
EXPECTED = {label: (k, settings, gain) for label, k, settings, gain in FLIP + HORIZONS}
PAIRED = [f"check takes 6, {right(0.97)}", f"check takes 6, {right(1.0)}",
          f"answers 4 or 8, check takes 7, {right(1.0)}"]

SECTIONS = {
    "length": [(f"check takes {k}", k, {}) for k in range(2, 9)],
    "accuracy": [(f"check takes {k}, {right(a)}", k, dict(patience_accuracy=a))
                 for k in (5, 6, 7) for a in (0.9, 1.0)],
    "split": [(f"check takes {k}, {p:.0%} answer 8", k, dict(p_long=p))
              for k in (5, 6, 7) for p in (0.25, 0.75)],
    "flip": [(label, k, s) for label, k, s, _ in FLIP],
    "horizons": [(label, k, s) for label, k, s, _ in HORIZONS],
}


def check(n=60_000, seed=2026):
    """Simulate people under the main plans and compare with the exact losses."""
    rng = random.Random(seed)
    print(f"\n## Simulated, {n:,} people for each patience\n")
    print("| Check takes | Plan | Patience | Exact | Simulated (+/- one standard error) "
          "| Gap in standard errors |\n|---:|---|---:|---:|---:|---:|")
    worst = 0.0
    for k in (3, 5, 6, 7):
        s = summary(k)
        m, plans = s.m, s.plans
        for name, key, choose_for in (("Plans for the mix", "mixed", lambda L: plans["mixed"].choose),
                                      ("May ask", "may", lambda L: plans["option"].choose),
                                      ("Knows", "knows", lambda L: plans["knows"][L].choose)):
            for i, L in enumerate((m.short, m.long)):
                mean, se = m.simulate(choose_for, L, n, rng)
                z = (mean - s.loss[key][i]) / se
                worst = max(worst, abs(z))
                print(f"| {k} | {name} | {L} | ${s.loss[key][i]:.2f} | ${mean:.2f} +/- {se:.2f} | {z:+.1f} |",
                      flush=True)
        del s, m, plans
        gc.collect()  # the planners' caches hold a few hundred MB each
    print(f"\nLargest gap: {worst:.1f} standard errors.")


def paired(n=600_000, seed=2026):
    """Where asking about patience gains, find the gain two more ways: list
    every combination of answers, and simulate people who each meet both
    plans (the same type and the same answers)."""
    rng = random.Random(seed)
    print(f"\n## Gains, found two more ways ({n:,} simulated people meeting both plans)\n")
    print("| Setting | Gain, exact | Gain, every answer listed | Gain, simulated (+/- one standard error) "
          "| Gap in standard errors |\n|---|---:|---:|---:|---:|")
    for label in PAIRED:
        k, settings, _ = EXPECTED[label]
        s = summary(k, **settings)
        m, plans = s.m, s.plans
        exact = s.loss["mixed"][2] - s.loss["may"][2]
        if exact <= TOL:
            raise AssertionError(f"expected a gain from asking about patience: {label}")
        mixed, may = (lambda L: plans["mixed"].choose), (lambda L: plans["option"].choose)
        questions = USEFUL + [PATIENCE_Q]
        listed = m.listed_loss(mixed, questions) - m.listed_loss(may, questions)
        if abs(listed - exact) > SAME:
            raise AssertionError(f"{label}: exact gain {exact!r} but listed {listed!r}")
        mean, se = m.simulate_gain(mixed, may, n, rng)
        print(f"| {label} | ${exact:.4f} | ${listed:.4f} | ${mean:.4f} +/- {se:.4f} | "
              f"{(mean - exact) / se:+.1f} |", flush=True)
        del s, m, plans
        gc.collect()


def main(names):
    for name in names:
        if name == "check":
            check()
            continue
        if name == "paired":
            paired()
            continue
        print(f"\n## {name}\n\n{HEADER}")
        for label, k, settings in SECTIONS[name]:
            text, s = row(label, k, **settings)
            print(text, flush=True)
            if label in EXPECTED and gains(s) != EXPECTED[label][2]:
                raise AssertionError(f"the expected gain is out of date: {label}")
            del s
            gc.collect()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or ["length"]))
