"""What if people leave the way studies find, or the way language models guess?

talk.py guesses how fast people leave. This swaps in other answers and plans
the talk again each time:

- Three language models each guessed, three times, how many people would leave
  instead of answering each question (evidence/ai_leaving.csv).
- Half and twice as fast as our guess.
- Most people who leave do it at the first question. In a health chatbot
  in China, 35.6% of 47,684 sessions stopped before the result, and 56% of
  those did so in the first five rounds (Fan and others, 2021).
- A question that takes thought puts people off five times as much as an easy one.
- People skip a private question instead of leaving. On a sign-up form for a
  student panel, 37.5% chose "I prefer not to say" for income (Joinson and
  others, 2008).

It also checks what happens if a best guess that doesn't fit makes people leave
sooner. The models put that at about 1.5 times as fast, and 0.8 times after one
that fits.

Run: python experiments/leaving.py     (about two minutes)
"""

import csv
import os
import sys
from dataclasses import replace
from statistics import mean

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from mistakes import BEST  # noqa: E402
from talk import LEAVE, OPENING, QUESTION_COST, QUESTIONS, Adviser  # noqa: E402

OURS = Adviser()
SPREAD = {k: LEAVE[k] / mean(LEAVE.values()) for k in LEAVE}   # hurried people leave this many times the average
PRIVATE, THOUGHT = 2.5, 1.5


def guesses():
    """The models' average guess for each question. One vote per company."""
    with open(os.path.join(ROOT, "evidence", "ai_leaving.csv"), encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    of = {m: {q: mean(float(r[q]) for r in rows if r["model"] == m) / 100 for q in QUESTIONS} for m in ("1a", "1b", "3")}
    return {q: mean((mean((of["1a"][q], of["1b"][q])), of["3"][q])) for q in QUESTIONS}


class Leaves(Adviser):
    """An adviser for people who leave with chance f(kind, question, first question?)."""

    def __init__(self, f, **settings):
        self.f = f
        super().__init__(**settings)

    def leaves(self, kind, q, first=False):
        return min(0.95, self.f(kind, q, first))


def chance(kind, first, effort):
    return 1 - (1 - LEAVE[kind] * effort) * (1 - (OPENING[kind] if first else 0))


def lost(messages, together=False, leave=True, speed=None):
    """The expected loss of one talk, and the chance the person leaves before it
    ends. messages: the effort of each question asked, and the loss if they
    follow the advice so far. `together` counts the questions in one message as
    one, the hardest. `speed`: how many times as fast they leave after each message."""
    total = gone = 0.0
    for kind, weight in OURS.kinds.items():
        stay, first = 1.0, True
        for n, (efforts, now) in enumerate(messages[:-1]):
            for effort in [max(efforts)] if efforts and together else efforts:
                go = min(1, chance(kind, first, effort) * (speed[n] if speed else 1)) if leave else 0
                first = False
                total += weight * stay * (go * now + (1 - go) * QUESTION_COST * effort)
                stay *= 1 - go
        total += weight * stay * messages[-1][1]
        gone += weight * (1 - stay)
    return total, gone


def skipping(share):
    """The same questions, but this share of people won't answer the private ones."""
    out = {}
    for q, x in QUESTIONS.items():
        if x.effort == PRIVATE:
            x = replace(x, answers=x.answers + ("I'd rather not say",),
                        chances={p: tuple(c * (1 - share) for c in row) + (share,) for p, row in x.chances.items()})
        out[q] = x
    return out


def ways():
    model, effort = guesses(), {q: x.effort for q, x in QUESTIONS.items()}
    return {
        "Our guess": OURS,
        "The language models' guess": Leaves(lambda k, q, first: SPREAD[k] * model[q]),
        "Half as fast as our guess": Leaves(lambda k, q, first: OURS.leaves(k, q, first) / 2),
        "Twice as fast": Leaves(lambda k, q, first: OURS.leaves(k, q, first) * 2),
        "Most of it at the first question": Leaves(
            lambda k, q, first: OURS.leaves(k, q, True) if first else LEAVE[k] * effort[q] / 3),
        "Five times as fast at a question that takes thought": Leaves(
            lambda k, q, first: chance(k, first, 5 if effort[q] == THOUGHT else effort[q])),
        "A third skip the private questions, and nobody leaves over them": Leaves(
            lambda k, q, first: chance(k, first, 1 if effort[q] == PRIVATE else effort[q]), questions=skipping(1 / 3)),
    }


def loss_if_wrong_guesses_annoy(adviser, choices, wrong=1.0, right=1.0):
    """The loss of a plan if people leave `wrong` times as fast after a best
    guess that doesn't fit them, and `right` times as fast after one that does."""
    total = 0.0
    for p in adviser.people:
        for kind, share in adviser.kinds.items():
            todo = [((), adviser.shares[p] * share)]
            while todo:
                point, w = todo.pop()
                q, say = choices[point], adviser.recommend(point)
                if q is None:
                    total += w * adviser.losses[p][say]
                    continue
                go = min(1.0, adviser.leaves(kind, q, not point) * (right if say == BEST[p] else wrong))
                total += w * (go * adviser.losses[p][say] + (1 - go) * adviser.cost(q))
                for i, c in enumerate(adviser.questions[q].chances[p]):
                    if c:
                        todo.append((adviser.after(point, q, i), w * (1 - go) * c))
    return total


def main():
    print("| If people leave like this | Advice at the end | Best guess first | First question | Questions | Leave early |")
    print("|---|---:|---:|---|---:|---:|")
    for name, adviser in ways().items():
        late = adviser.plan()[0]
        value, choices = adviser.plan(as_you_go=True)
        score = adviser.score(choices, True)
        assert abs(value - score[0]) < 1e-6
        print(f"| {name} | ${late:.0f} | ${value:.0f} | {QUESTIONS[choices[()]].wording} | {score[3]:.1f} | {score[2]:.0%} |",
              flush=True)
        if adviser is OURS:
            annoyed = {n: loss_if_wrong_guesses_annoy(adviser, choices, *n) for n in ((1.5, .8), (2, 1), (3, 1), (4, 1))}
    print("\nOur plan, if a best guess that doesn't fit makes people leave sooner:")
    for (wrong, right), loss in annoyed.items():
        print(f"  {wrong} times as fast after a wrong one, {right} times after a right one: ${loss:.0f}")


if __name__ == "__main__":
    main()
