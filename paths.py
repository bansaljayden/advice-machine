"""Saved question paths: every question and answer, in order, for made-up people.

The same 1,000 made-up people are asked two ways: in a random order from the
9 useful questions, and by the adviser's plan for the 50/50 chance of 5 or 8,
which picks from the same 9. Each person has a customer type (drawn in
proportion to its share), a patience (answers 5 or 8, 50/50), and one answer
to every question, drawn from the model's answer chances for their type. So
both ways of asking meet the same people giving the same answers. Only which
questions get asked, and in what order, differs.

Writes two files:
- paths/people.csv: one row per person and way of asking: customer type,
  patience, how many questions they answered, the card recommended, their
  best card, whether the two match, and the loss in dollars a year.
- paths/questions.csv: one row per question asked, in order: the question,
  the answer, the adviser's belief that the person will answer 8 at the time
  it asked, and the card it would recommend if the person stopped right
  after answering, with its expected loss under the adviser's belief.

Run: python paths.py   (takes a few seconds)
"""

import csv
import os
import random
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache

import adviser as A

N = 1000
SEED = 2026
HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.path.join(HERE, "paths")
POLICIES = ("random_order", "adviser_plan")

PEOPLE_COLUMNS = ("policy", "person", "type", "patience", "answered",
                  "card", "best_card", "right", "loss")
QUESTION_COLUMNS = ("policy", "person", "step", "question", "answer",
                    "p_answers_8", "card_if_stop", "expected_loss_if_stop")


@dataclass(frozen=True)
class Person:
    id: int
    type: str
    patience: int
    answers: dict   # question -> the answer this person gives
    order: tuple    # the order the random way asks the 9 useful questions


def draw(rng, probs):
    """One key of {key: probability}, drawn at random."""
    r, last = rng.random(), None
    for key, p in probs.items():
        if p <= 0:
            continue
        last = key
        if r < p:
            return key
        r -= p
    return last


def make_people(n=N, seed=SEED):
    rng = random.Random(seed)
    people = []
    for i in range(1, n + 1):
        t = draw(rng, A.PRIOR)
        patience = A.LONG if rng.random() < A.P_LONG else A.SHORT
        answers = {q: draw(rng, A.LIK[q][t]) for q in A.QUESTIONS}
        answers[A.PATIENCE_Q] = draw(rng, A.PATIENCE_LIK[patience])
        order = tuple(rng.sample(A.USEFUL, len(A.USEFUL)))
        people.append(Person(i, t, patience, answers, order))
    return people


def choosers():
    """policy -> choose(person, history) -> next question, or None to stop."""
    plan = A.make_planner(A.USEFUL, None)
    pick = lru_cache(maxsize=None)(lambda h: plan.choose(h, len(h) >= A.SHORT))
    return {
        "random_order": lambda person, h: person.order[len(h)] if len(h) < len(person.order) else None,
        "adviser_plan": lambda person, h: pick(h),
    }


def ask(person, choose):
    """Ask until the person stops. Returns the steps, each
    (question, answer, belief they answer 8, card if they stop now, its
    expected loss), and the card recommended at the end."""
    h, steps = frozenset(), []
    while len(h) < person.patience:
        q = choose(person, h)
        if q is None:
            break
        p8 = 1.0 if len(h) >= A.SHORT else A.p_long(h)
        a = person.answers[q]
        h = h | {(q, a)}
        card, loss = A.recommend(h)
        steps.append((q, a, p8, card, loss))
    return steps, A.recommend(h)[0]


def run(people):
    """policy -> [(person, steps, card)] for every person."""
    return {policy: [(person, *ask(person, choose)) for person in people]
            for policy, choose in choosers().items()}


def rows(results):
    """The two tables, as lists of rows of text."""
    people_rows, question_rows = [], []
    for policy, runs in results.items():
        for person, steps, card in runs:
            best = A.BEST[person.type]
            people_rows.append((policy, str(person.id), person.type, str(person.patience),
                                str(len(steps)), card, best, "1" if card == best else "0",
                                f"{A.LOSS[person.type][card]:.2f}"))
            for k, (q, a, p8, stop_card, stop_loss) in enumerate(steps, 1):
                question_rows.append((policy, str(person.id), str(k), q, a, f"{p8:g}",
                                      stop_card, f"{stop_loss:.2f}"))
    return people_rows, question_rows


def write(path, columns, table):
    with open(path, "w", newline="", encoding="utf-8") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(columns)
        out.writerows(table)


def mean_se(xs):
    n = len(xs)
    m = sum(xs) / n
    return m, (sum((x - m) ** 2 for x in xs) / (n - 1) / n) ** 0.5


def loss_and_right(person, card):
    return A.LOSS[person.type][card], 1.0 if card == A.BEST[person.type] else 0.0


def main():
    people = make_people()
    results = run(people)
    people_rows, question_rows = rows(results)
    os.makedirs(FOLDER, exist_ok=True)
    write(os.path.join(FOLDER, "people.csv"), PEOPLE_COLUMNS, people_rows)
    write(os.path.join(FOLDER, "questions.csv"), QUESTION_COLUMNS, question_rows)
    print(f"Wrote paths/people.csv ({len(people_rows):,} rows) and "
          f"paths/questions.csv ({len(question_rows):,} rows)\n")

    plan = A.make_planner(A.USEFUL, None)
    exact = {
        "random_order": (A.random_order(A.USEFUL)[2], A.random_order_right(A.USEFUL)[2]),
        "adviser_plan": (A.score(lambda p: plan.choose)[2], A.right_share(lambda p: plan.choose)[2]),
    }
    print(f"The same {len(people):,} made-up people, asked two ways (exact value in brackets):")
    outcome = {policy: [loss_and_right(person, card) for person, _, card in runs]
               for policy, runs in results.items()}
    for policy in POLICIES:
        loss, loss_se = mean_se([x[0] for x in outcome[policy]])
        right, right_se = mean_se([x[1] for x in outcome[policy]])
        exact_loss, exact_right = exact[policy]
        print(f"  {policy}: loss ${loss:.2f} +/- {loss_se:.2f} (${exact_loss:.2f}), "
              f"best card {right:.1%} +/- {right_se:.1%} ({exact_right:.1%})")
    gaps = [a[0] - b[0] for a, b in zip(outcome["random_order"], outcome["adviser_plan"])]
    gap, gap_se = mean_se(gaps)
    exact_gap = exact["random_order"][0] - exact["adviser_plan"][0]
    print(f"  Random order minus the plan, person by person: ${gap:.2f} +/- {gap_se:.2f} "
          f"(${exact_gap:.2f}, {(gap - exact_gap) / gap_se:+.1f} standard errors)")
    cheaper = sum(g > 0 for g in gaps), sum(g < 0 for g in gaps)
    print(f"  The plan gave a cheaper card to {cheaper[0]} people, random order to {cheaper[1]}, "
          f"the same card to {len(gaps) - sum(cheaper)}")

    steps_by_k = Counter((k, s[0]) for _, steps, _ in results["adviser_plan"]
                         for k, s in enumerate(steps, 1) if k <= 3)
    for k in (1, 2, 3):
        asked = {q: n for (j, q), n in steps_by_k.most_common() if j == k}
        print(f"The plan's question {k}: {asked}")


if __name__ == "__main__":
    main()
