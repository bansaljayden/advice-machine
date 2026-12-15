"""Quitting: people may leave before any question, more often before hard ones.

In adviser.py each person answers exactly 5 or 8 questions. Here there is
no fixed number. Each person is one of two kinds:

- hurried: before each question, leaves with chance 12% times its difficulty
- patient: 3% times its difficulty

Difficulty is 1 for yes/no questions, 1.5 for the spending amount, and 2 for
the questions about debt and the broad question, which take recall or
reading. Half the people are hurried. The adviser doesn't know which kind it
is talking to, but it learns as it goes: each answered question makes
"patient" more likely. It may also ask "do you have a few minutes?" (a yes/no
question). When the person leaves, or the questions run out, it recommends
the card with the lowest expected loss.

Every loss is computed two ways: backward from the adviser's beliefs (the
way the planner works), and forward, following the policy for every customer
type and kind of person through every answer and every point where they
might leave. The script stops if the two differ. The check section also
simulates people one at a time.

Run: python experiments/quitting.py          (about 30 seconds)
     python experiments/quitting.py check    (about a minute more)
"""

import math
import random
import statistics
import sys
from types import SimpleNamespace

from model import ANSWERS, FEW, PATIENCE_Q, TOL, TYPES, USEFUL, Model, first_best

KINDS = ("hurried", "patient")
EASY, MEDIUM, HARD = 1.0, 1.5, 2.0
DIFFICULTY = dict.fromkeys(ANSWERS, EASY)
DIFFICULTY["spend"] = MEDIUM
for _q in ("months", "size", "broad"):
    DIFFICULTY[_q] = HARD
ROOT = frozenset()
SAME = 1e-7  # two ways of computing one loss must agree this closely


def draw(probs, rng):
    """One draw from {outcome: probability}."""
    u, total, last = rng.random(), 0.0, None
    for x, p in probs.items():
        if p > 0:
            total += p
            last = x
            if u < total:
                return x
    return last


def mean_se(xs):
    return math.fsum(xs) / len(xs), statistics.stdev(xs) / math.sqrt(len(xs))


class Quitting:
    def __init__(self, card_model=None, hurried=0.12, patient=0.03, p_patient=0.5,
                 difficulty=None, patience_accuracy=0.8, patient_difficulty=None):
        """difficulty applies to both kinds unless patient_difficulty is given,
        in which case hurried people use difficulty and patient people use
        patient_difficulty."""
        self.m = card_model or Model()
        self.rate = {"hurried": hurried, "patient": patient}
        self.p0 = p_patient
        d = difficulty or DIFFICULTY
        self.d = {"hurried": d, "patient": patient_difficulty or d}
        self.pa = patience_accuracy
        self._pp = {}

    # ---------- the person ----------

    def leave(self, kind, q):
        """Chance this kind of person leaves instead of answering q."""
        return min(1.0, self.rate[kind] * self.d[kind][q])

    def patience_answer(self, kind, a):
        few = self.pa if kind == "patient" else 1 - self.pa
        return few if a == FEW else 1 - few

    def answers_of(self, t, kind, q):
        """The true chance of each answer to q from this customer type and kind."""
        if q == PATIENCE_Q:
            return {a: self.patience_answer(kind, a) for a in ANSWERS[q]}
        return self.m.lik[q][t]

    # ---------- the adviser's beliefs ----------

    def p_patient(self, h):
        """P(patient | stayed for every question in h, and the patience answer if any)."""
        pp = self._pp.get(h)
        if pp is None:
            w = {"hurried": 1 - self.p0, "patient": self.p0}
            for q, a in h:
                for k in KINDS:
                    w[k] *= 1 - self.leave(k, q)
                    if q == PATIENCE_Q:
                        w[k] *= self.patience_answer(k, a)
            total = w["hurried"] + w["patient"]
            pp = self._pp[h] = w["patient"] / total if total > 0 else self.p0
        return pp

    def leave_chance(self, h, q, kind=None):
        if kind:
            return self.leave(kind, q)
        pp = self.p_patient(h)
        return pp * self.leave("patient", q) + (1 - pp) * self.leave("hurried", q)

    def answer_probs(self, h, q, kind=None):
        """Chance of each answer to q, given the person stays to answer it.
        Staying says nothing about the customer type, only about the kind.
        With kind given, the adviser knows the kind."""
        if q != PATIENCE_Q:
            return self.m.answer_probs(h, q)
        if kind:
            return {a: self.patience_answer(kind, a) for a in ANSWERS[q]}
        pp = self.p_patient(h)
        sp, sh = pp * (1 - self.leave("patient", q)), (1 - pp) * (1 - self.leave("hurried", q))
        pp = sp / (sp + sh)
        return {a: pp * self.patience_answer("patient", a) + (1 - pp) * self.patience_answer("hurried", a)
                for a in ANSWERS[q]}

    # ---------- planning, and scoring the backward way ----------

    def planner(self, pool, random_order=False, kind=None):
        """Best next question by backward induction. Asking never hurts here:
        if the person leaves, the adviser recommends what it would have
        recommended anyway. So it keeps asking until the questions run out.
        With random_order=True, value() is instead the loss when every
        remaining question is equally likely to come next. With kind given,
        the adviser knows the person's kind."""
        pool = tuple(pool)
        pick = (lambda xs: sum(xs) / len(xs)) if random_order else min
        values, choices = {}, {}

        def options(h):
            asked = {q for q, _ in h}
            return [q for q in pool if q not in asked]

        def value(h):
            v = values.get(h)
            if v is None:
                opts = options(h)
                v = values[h] = (pick([q_value(h, q) for q in opts]) if opts
                                 else self.m.recommend(h)[1])
            return v

        def q_value(h, q):
            leave = self.leave_chance(h, q, kind)
            stay = sum(p * value(h | {(q, a)})
                       for a, p in self.answer_probs(h, q, kind).items() if p > 0)
            return leave * self.m.recommend(h)[1] + (1 - leave) * stay

        def choose(h):
            if h not in choices:
                opts = options(h)
                choices[h] = first_best(opts, lambda q: q_value(h, q))[0] if opts else None
            return choices[h]

        return SimpleNamespace(choose=choose, value=value, q_value=q_value, values=values)

    def evaluate(self, choose, kind=None):
        """Expected loss of following `choose`, worked out backward from the
        adviser's beliefs, the planner's way. With kind given, for that kind."""
        memo = {}

        def value(h):
            v = memo.get(h)
            if v is None:
                here, q = self.m.recommend(h)[1], choose(h)
                if q is None:
                    v = here
                else:
                    leave = self.leave_chance(h, q, kind)
                    v = leave * here + (1 - leave) * sum(
                        p * value(h | {(q, a)}) for a, p in self.answer_probs(h, q, kind).items() if p > 0)
                memo[h] = v
            return v

        return value(ROOT)

    # ---------- scoring the forward way ----------

    def expected_loss(self, choose, t, kind):
        """Follow `choose` for one customer type and kind of person, through
        every answer and every point where they might leave."""
        def rec(h, prob):
            here = self.m.loss[t][self.m.recommend(h)[0]]
            q = choose(h)
            if q is None:
                return prob * here
            leave = self.leave(kind, q)
            return prob * leave * here + sum(rec(h | {(q, a)}, prob * (1 - leave) * p)
                                             for a, p in self.answers_of(t, kind, q).items() if p > 0)
        return rec(ROOT, 1.0)

    def expected_answers(self, choose, kind):
        """Average number of questions this kind of person answers."""
        def rec(t, h, prob):
            q = choose(h)
            if q is None:
                return 0.0
            leave = self.leave(kind, q)
            return prob * (1 - leave) + sum(rec(t, h | {(q, a)}, prob * (1 - leave) * p)
                                            for a, p in self.answers_of(t, kind, q).items() if p > 0)
        return sum(self.m.prior[t] * rec(t, ROOT, 1.0) for t in TYPES)

    def score(self, choose_for):
        """(loss for hurried people, for patient people, average). choose_for
        gives the policy for each kind."""
        by = {k: sum(self.m.prior[t] * self.expected_loss(choose_for(k), t, k) for t in TYPES)
              for k in KINDS}
        return by["hurried"], by["patient"], (1 - self.p0) * by["hurried"] + self.p0 * by["patient"]

    def random_order(self, pool):
        """Questions in a random order, forward, type by type: at each point
        every remaining question is equally likely to come next. (hurried,
        patient, average). Slow; the tests use it on a small pool."""
        pool = tuple(pool)

        def loss(t, kind):
            memo = {}

            def rec(h):
                if h in memo:
                    return memo[h]
                here = self.m.loss[t][self.m.recommend(h)[0]]
                opts = [q for q in pool if q not in {x for x, _ in h}]
                out = here if not opts else sum(
                    self.leave(kind, q) * here + (1 - self.leave(kind, q)) * sum(
                        p * rec(h | {(q, a)}) for a, p in self.m.lik[q][t].items() if p > 0)
                    for q in opts) / len(opts)
                memo[h] = out
                return out
            return rec(ROOT)

        by = {k: sum(self.m.prior[t] * loss(t, k) for t in TYPES) for k in KINDS}
        return by["hurried"], by["patient"], (1 - self.p0) * by["hurried"] + self.p0 * by["patient"]

    # ---------- simulation, a third way ----------

    def simulate(self, choose, kind, n, rng):
        """Draw n people of one kind and follow `choose` with each. Returns
        (mean loss, its standard error) and (mean answers, its standard error)."""
        losses, counts = [], []
        for _ in range(n):
            t, h = draw(self.m.prior, rng), ROOT
            while True:
                q = choose(h)
                if q is None or rng.random() < self.leave(kind, q):
                    break
                h = h | {(q, draw(self.answers_of(t, kind, q), rng))}
            losses.append(self.m.loss[t][self.m.recommend(h)[0]])
            counts.append(len(h))
        return mean_se(losses), mean_se(counts)

    def person(self, kind, rng):
        """One simulated person of this kind: a customer type, their answer to
        every question, and whether they would leave before each question.
        Drawing it all up front gives the same chances as drawing as you go,
        and lets two plans meet exactly the same person."""
        t = draw(self.m.prior, rng)
        answers = {q: draw(self.answers_of(t, kind, q), rng) for q in ANSWERS}
        leaves = {q: rng.random() < self.leave(kind, q) for q in ANSWERS}
        return t, answers, leaves

    def follow(self, choose, person):
        """(loss, number of answers) when `choose` meets this person."""
        t, answers, leaves = person
        h = ROOT
        while True:
            q = choose(h)
            if q is None or leaves[q]:
                break
            h = h | {(q, answers[q])}
        return self.m.loss[t][self.m.recommend(h)[0]], len(h)

    def simulate_gain(self, choose_a, choose_b, kind, n, rng):
        """Mean and standard error of loss under a minus loss under b, over n
        simulated people of this kind who each meet both plans."""
        diffs = []
        for _ in range(n):
            p = self.person(kind, rng)
            diffs.append(self.follow(choose_a, p)[0] - self.follow(choose_b, p)[0])
        return mean_se(diffs)


def same(choose):
    """The same policy for both kinds."""
    return lambda kind: choose


def two_ways(qm, choose_for):
    """Forward and backward losses for each kind (and for the mix, when the
    policy is the same for both kinds) must agree. Returns the forward ones."""
    fwd = qm.score(choose_for)
    back = [qm.evaluate(choose_for(k), k) for k in KINDS]
    if choose_for("hurried") is choose_for("patient"):
        back.append(qm.evaluate(choose_for("hurried")))
    for name, f, b in zip(KINDS + ("average",), fwd, back):
        if abs(f - b) > SAME:
            raise AssertionError(f"{name}: forward {f!r} but backward {b!r}")
    return fwd


def path(choose, answer_probs, steps=9):
    """The questions a plan asks, following the most likely answer each time."""
    h, out = ROOT, []
    for _ in range(steps):
        q = choose(h)
        if q is None:
            break
        probs = answer_probs(h, q)
        h = h | {(q, max(probs, key=probs.get))}
        out.append(q)
    return ", ".join(out)


def reachable(choose, answer_probs):
    """Every point a plan can reach before it runs out of questions."""
    out, todo = [], [ROOT]
    while todo:
        h = todo.pop()
        q = choose(h)
        if q is not None:
            out.append(h)
            todo += [h | {(q, a)} for a, p in answer_probs(h, q).items() if p > 0]
    return out


def patience_vs_cards(qm, option, points, pool=USEFUL):
    """At each of the points (with card questions left), compare asking about
    patience with the best card question, both followed by the best plan that
    may ask. Counts the points where it is worse, tied or better, the ties
    where nothing left to ask can lower the expected loss (settled), and the
    largest gain (top)."""
    vs = dict(worse=0, tied=0, better=0, settled=0, top=0.0)
    for h in points:
        asked = {q for q, _ in h}
        cards = [q for q in pool if q not in asked]
        if cards and PATIENCE_Q not in asked:
            card = min(option.q_value(h, q) for q in cards)
            gap = card - option.q_value(h, PATIENCE_Q)
            if gap > TOL:
                vs["better"] += 1
                vs["top"] = max(vs["top"], gap)
            elif gap < -TOL:
                vs["worse"] += 1
            else:
                vs["tied"] += 1
                vs["settled"] += abs(card - qm.m.recommend(h)[1]) <= TOL
    return vs


def compare(**settings):
    """Every policy in one setting, each loss checked two ways."""
    qm = Quitting(**settings)
    best = qm.planner(USEFUL)
    option = qm.planner(USEFUL + [PATIENCE_Q])
    knows = {k: qm.planner(USEFUL, kind=k) for k in KINDS}
    fixed = qm.m.planner(USEFUL, None)  # the 5-or-8 plan from adviser.py

    def fixed_choose(h):
        return fixed.choose(h, len(h) >= qm.m.short)

    def ask_first(h):
        return PATIENCE_Q if not h else option.choose(h)

    def ask_nothing(h):
        return None

    def random_for(kind, rng):
        def choose(h):
            asked = {q for q, _ in h}
            left = [q for q in USEFUL if q not in asked]
            return rng.choice(left) if left else None
        return choose

    policies = [
        ("Ask nothing", same(ask_nothing)),
        ("The 5-or-8 plan from adviser.py", same(fixed_choose)),
        ("Best plan for quitting", same(best.choose)),
        ("Same, may ask about patience", same(option.choose)),
        ("Opens with the patience question", same(ask_first)),
        ("Knows each person's kind (best case)", lambda k: knows[k].choose),
    ]
    rows = [SimpleNamespace(name=name, loss=two_ways(qm, choose_for),
                            sim_choose=lambda k, rng, f=choose_for: f(k))
            for name, choose_for in policies]
    # the planners' own values are a third backward computation
    for row, v in zip(rows[2:5], (best.value(ROOT), option.value(ROOT),
                                  option.q_value(ROOT, PATIENCE_Q))):
        if abs(row.loss[2] - v) > SAME:
            raise AssertionError((row.name, row.loss, v))

    # random order: per kind, and for the mix, which must be their average
    rand = [qm.planner(USEFUL, random_order=True, kind=k).value(ROOT) for k in KINDS]
    rand.append((1 - qm.p0) * rand[0] + qm.p0 * rand[1])
    mix = qm.planner(USEFUL, random_order=True).value(ROOT)
    if abs(mix - rand[2]) > SAME:
        raise AssertionError(("random order", rand, mix))
    rows.insert(1, SimpleNamespace(name="Random order", loss=tuple(rand), sim_choose=random_for))

    # the extra loss for each first question, then the best plan
    openings = {}
    for q in USEFUL:
        loss = two_ways(qm, same(lambda h, q=q: q if not h else best.choose(h)))[2]
        if abs(loss - best.q_value(ROOT, q)) > SAME:
            raise AssertionError(("opening", q, loss, best.q_value(ROOT, q)))
        openings[q] = loss - best.value(ROOT)

    # the 5-or-8 plan's choices for the first k questions, then the best plan
    blend = {k: two_ways(qm, same(lambda h, k=k: fixed_choose(h) if len(h) < k else best.choose(h)))
             for k in (1, 2, 3, 4, 8)}

    points = reachable(best.choose, qm.answer_probs)  # the plan without the patience question
    vs = patience_vs_cards(qm, option, points)
    return SimpleNamespace(
        patience_vs_cards=vs,
        qm=qm, rows=rows, openings=openings, blend=blend,
        worth=best.value(ROOT) - rows[-1].loss[2],
        points=len(points),
        differ=sum(knows["hurried"].choose(h) != knows["patient"].choose(h) for h in points),
        answered={k: qm.expected_answers(best.choose, k) for k in KINDS},
        paths={"Best plan for quitting": path(best.choose, qm.answer_probs),
               "The 5-or-8 plan": path(fixed_choose, qm.answer_probs)})


def money(x):
    return f"${x:,.2f}"


def report(r):
    print("## Losses\n\n| Policy | Hurried | Patient | Average |\n|---|---:|---:|---:|")
    for row in r.rows:
        print(f"| {row.name} | " + " | ".join(money(x) for x in row.loss) + " |")
    print(f"\nQuestions answered under the best plan: hurried {r.answered['hurried']:.2f}, "
          f"patient {r.answered['patient']:.2f}.")
    print(f"Knowing each person's kind in advance is worth ${r.worth:.6f}. The best plans for "
          f"the two kinds differ at {r.differ} of the {r.points:,} points the best plan can reach.")
    vs = r.patience_vs_cards
    print(f"At points with card questions left, asking about patience is worse than the best card "
          f"question at {vs['worse']:,}, ties at {vs['tied']:,} and is better at {vs['better']}. "
          f"At {vs['settled']:,} of the ties no remaining question can change the card.")
    print("\n## Extra loss for each first question, then the best plan\n")
    print("| First question | Extra loss |\n|---|---:|")
    for q, x in sorted(r.openings.items(), key=lambda kv: (round(kv[1], 9), kv[0])):
        print(f"| {q} | ${x:.4f} |")
    print("\n## The 5-or-8 plan's choices for the first questions, then the best plan\n")
    print("| From the 5-or-8 plan | Hurried | Patient | Average |\n|---|---:|---:|---:|")
    for k, loss in r.blend.items():
        print(f"| first {k} | " + " | ".join(money(x) for x in loss) + " |")
    print("\n## Order of questions, following the most likely answers\n")
    for name, p in r.paths.items():
        print(f"- {name}: {p}")


def check(r, n=30_000, seed=2026):
    """Simulate people of each kind under each policy and compare."""
    rng = random.Random(seed)
    print(f"\n## Simulated, {n:,} people of each kind for each policy\n")
    print("| Policy | Kind | Exact | Simulated | Exact answers | Simulated answers |\n"
          "|---|---|---:|---:|---:|---:|")
    worst = worst_answers = 0.0
    for row in r.rows:
        for i, k in enumerate(KINDS):
            choose = row.sim_choose(k, rng)
            (m, se), (c, cse) = r.qm.simulate(choose, k, n, rng)
            exact_c = None if row.name == "Random order" else r.qm.expected_answers(choose, k)
            worst = max(worst, abs(m - row.loss[i]) / se if se else 0.0)
            if exact_c is not None and cse:
                worst_answers = max(worst_answers, abs(c - exact_c) / cse)
            answers = f"{exact_c:.3f}" if exact_c is not None else ""
            print(f"| {row.name} | {k} | {money(row.loss[i])} | {money(m)} +/- {se:.2f} | "
                  f"{answers} | {c:.3f} +/- {cse:.3f} |")
    print(f"\nLargest gap: {worst:.1f} standard errors for a loss, "
          f"{worst_answers:.1f} for a number of answers.")


def main(args):
    r = compare()
    report(r)
    if "check" in args:
        check(r)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
