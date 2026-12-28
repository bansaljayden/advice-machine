"""The whole algorithm: find the likely mistake, then ask if they agree it's one.

talk.py asks a few questions and gives a fix. It takes for granted that the
person wants it. But some people have a reason for what they do, and then it's
a choice. So when the adviser is done asking, it says who its tip is for and
asks if they'd do it. A no can mean that they have a reason, that the guess was
wrong, or that they turn down a fix that's right. Either way it drops that fix
and gives the best one that's left. The step is part of the plan, so the adviser skips it when it
isn't worth asking.

For savings next to card debt there's also a tip with their own numbers. It asks
for the least they need to keep, and works out what can go on the card. That
question isn't in the plan or in the results below.

A yes isn't proof. AI models playing the customer often said yes to a wrong
tip, and YES has how often. The adviser reads the answer with Bayes' rule.

Run: python correct.py          the results (about a minute)
     python correct.py talks    a talk with someone who has a reason
"""

import os
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from operator import mul

from mistakes import ADVICE, BEST, PEOPLE, SAVINGS_RATE, loss_table
from talk import TOL, Adviser, draw, sentence, typical_talk

ASK = "Would you do that, or would you rather keep things as they are?"
LEAST = "What's the least you need to keep in the bank to not feel uncomfortable?"
WORTH_IT = 50    # dollars a year. Below that, using the savings isn't worth bringing up
REASON = 0.25    # share of the people with each mistake who have a reason for it
YES = {"small": (.86, .36), "1b": (.81, .07), "4": (.91, .56)}  # says yes to a tip that fits, and to one that doesn't
EFFORT = 1       # as much as an easy question


def with_a_reason():
    """The loss table for people who won't use the usual fix. It's measured
    against the best fix they would use. Told the usual fix, they do nothing."""
    table = {}
    for p, row in loss_table().items():
        usual = BEST[p]
        best = min(v for a, v in row.items() if a != usual or a == "nothing")
        table[p] = {a: (row["nothing"] if a == usual else v) - best for a, v in row.items()}
    return table


def use_savings(has, owed, rate, savings_rate, least):
    """How much to put on the card so they keep what they need, and what it
    saves a year. (0, 0) if there's nothing to spare or it isn't worth it."""
    move = max(0.0, min(owed, has - least))
    saves = move * max(0.0, rate - savings_rate)
    return (move, saves) if saves >= WORTH_IT else (0.0, 0.0)


def savings_tip(has, owed, rate, savings_rate, least):
    move, saves = use_savings(has, owed, rate, savings_rate, least)
    if not move:
        return None
    return (f"You need ${least:,.0f} and you have ${has:,.0f}. Put ${move:,.0f} on the card and you still keep ${has - move:,.0f}. "
            f"That saves you about ${saves:,.0f} a year. {ASK}")


class Corrector(Adviser):
    def __init__(self, reason=REASON, yes=YES["small"], check=True, **settings):
        self.reason = {p: 0.0 if BEST[p] == "nothing" else reason for p in PEOPLE}
        self.fits, self.wrong = yes
        self.check = check
        self.habit, self.keeps = loss_table(), with_a_reason()
        self.theirs = {p: min((a for a in ADVICE if a != BEST[p]), key=self.keeps[p].get) for p in PEOPLE}
        mixed = {p: {a: (1 - self.reason[p]) * self.habit[p][a] + self.reason[p] * self.keeps[p][a] for a in ADVICE}
                 for p in PEOPLE}
        super().__init__(losses=mixed, **settings)
        self._yes, self._no = {}, {}
        for f in self.advice:
            rows = [((1 - self.reason[p], self.says_yes(p, False, f), self.habit[p]),
                     (self.reason[p], self.says_yes(p, True, f), self.keeps[p])) for p in self.people]
            self._yes[f] = [sum(c * y * loss[f] for c, y, loss in row) for row in rows]
            self._no[f] = {a: [sum(c * (1 - y) * loss[a] for c, y, loss in row) for row in rows]
                           for a in self.advice if a != f}

    def says_yes(self, person, has_reason, fix):
        return self.fits if fix == (self.theirs if has_reason else BEST)[person] else self.wrong

    def instead(self, w, fix):
        """After a no: the best of the other fixes, and its expected loss."""
        return min((sum(map(mul, w, row)), a) for a, row in self._no[fix].items())

    def close(self, w, stay, here):
        """The expected loss if the adviser stops asking here, and whether it checks."""
        total, fix = sum(stay), self._best_advice(w)[1]
        if not self.check or fix == "nothing":
            return here * total, False
        staying = sum(s * (1 - min(1.0, self.leave[k] * EFFORT)) for s, k in zip(stay, self.kinds))
        asked = (here * (total - staying) + EFFORT * sum(w) * staying
                 + staying * (sum(map(mul, w, self._yes[fix])) + self.instead(w, fix)[0]))
        return (asked, True) if asked < here * total - TOL else (here * total, False)

    def stopping(self, w, here, stay):
        return self.close(w, stay, here)[0]


def meet(adviser, choices, rng):
    """One talk with a made-up person. Returns (person, has a reason, loss,
    the fix they end with, checked)."""
    person = adviser.people[draw(rng, [adviser.shares[p] for p in adviser.people])]
    has_reason = rng.random() < adviser.reason[person]
    kind = list(adviser.kinds)[draw(rng, list(adviser.kinds.values()))]
    losses, point, spent = (adviser.keeps if has_reason else adviser.habit)[person], (), 0.0
    stay = [adviser.kinds[k] for k in adviser.kinds]
    while choices[point] is not None:
        q = choices[point]
        if rng.random() < adviser.leaves(kind, q, not point):
            fix = adviser.recommend(point)
            return person, has_reason, spent + losses[fix], fix, False
        spent += adviser.cost(q)
        stay = [s * (1 - adviser.leaves(k, q, not point)) for s, k in zip(stay, adviser.kinds)]
        point = adviser.after(point, q, draw(rng, adviser.questions[q].chances[person]))
    w, fix = adviser.weights(point), adviser.recommend(point)
    checks = adviser.close(w, stay, adviser._best_advice(w)[0])[1]
    if checks and rng.random() >= min(1.0, adviser.leave[kind] * EFFORT):
        spent += EFFORT
        if rng.random() >= adviser.says_yes(person, has_reason, fix):
            fix = adviser.instead(w, fix)[1]
    return person, has_reason, spent + losses[fix], fix, checks


def simulate(adviser, choices, n=100_000, seed=1):
    rng = random.Random(seed)
    return [meet(adviser, choices, rng) for _ in range(n)]


def by_group(adviser, choices):
    """The exact expected loss of each (person, has a reason)."""
    groups = [(p, r) for p in adviser.people for r in (False, True)]
    table = {(p, r): (adviser.keeps if r else adviser.habit)[p] for p, r in groups}
    out = dict.fromkeys(groups, 0.0)
    todo = [((), {p: 1.0 for p in adviser.people}, dict(adviser.kinds))]
    while todo:
        point, said, stay = todo.pop()
        w, q = adviser.weights(point), choices[point]
        fix = adviser.recommend(point)
        checks = q is None and adviser.close(w, list(stay.values()), adviser._best_advice(w)[0])[1]
        if q is None:
            left = {k: s * (1 - min(1.0, adviser.leave[k] * EFFORT)) if checks else 0.0 for k, s in stay.items()}
        else:
            left = {k: s * (1 - adviser.leaves(k, q, not point)) for k, s in stay.items()}
        here, gone = sum(left.values()), sum(stay.values()) - sum(left.values())
        after_no = adviser.instead(w, fix)[1] if checks else None
        for p, r in groups:
            loss = gone * table[p, r][fix]
            if checks:
                yes = adviser.says_yes(p, r, fix)
                loss += here * (EFFORT + yes * table[p, r][fix] + (1 - yes) * table[p, r][after_no])
            elif q is not None:
                loss += here * adviser.cost(q)
            out[p, r] += said[p] * loss
        if q is not None:
            for a in range(len(adviser.questions[q].answers)):
                todo.append((adviser.after(point, q, a), {p: x * adviser.questions[q].chances[p][a] for p, x in said.items()}, left))
    return out


def with_and_without(adviser, choices):
    """The loss of the average person with a reason, and of the average person making a mistake."""
    loss, wrong = by_group(adviser, choices), [p for p in adviser.people if BEST[p] != "nothing"]
    share = sum(adviser.shares[p] for p in wrong)
    return tuple(sum(adviser.shares[p] * loss[p, r] for p in wrong) / share for r in (True, False))


def nothing(reason=REASON):
    a = Corrector(reason, check=False)
    return sum(a.shares[p] * a.losses[p]["nothing"] for p in a.people)


def lost(setting):
    reason, yes, check = setting
    return Corrector(reason, YES[yes], check).plan(as_you_go=True)[0]


REASONS = (0, .1, .25, .4, .5)


def results():
    settings = [(r, "small", c) for r in REASONS for c in (False, True)] + [(REASON, "1b", True), (REASON, "4", True)]
    with ProcessPoolExecutor(min(6, os.cpu_count() or 1)) as pool:
        loss = dict(zip(settings, pool.map(lost, settings)))
    print("| Have a reason | Says nothing | Never checks | Checks if they agree |\n|---:|---:|---:|---:|")
    for r in REASONS:
        print(f"| {r:.0%} | ${nothing(r):.0f} | ${loss[r, 'small', False]:.0f} | ${loss[r, 'small', True]:.0f} |")
    print("\n| Say yes to a tip that fits | To a wrong one | Never checks | Checks if they agree |\n|---:|---:|---:|---:|")
    for name, yes in YES.items():
        print(f"| {yes[0]:.0%} | {yes[1]:.0%} | ${loss[REASON, 'small', False]:.0f} | ${loss[REASON, name, True]:.0f} |")
    print("\n| Loses a year, if a quarter have a reason | Never checks | Checks if they agree |\n|---|---:|---:|")
    never = Corrector(check=False)
    before = with_and_without(never, never.plan(as_you_go=True)[1])
    a = Corrector()
    exact, choices = a.plan(as_you_go=True)
    for name, x, y in zip(("Has a reason", "Is making a mistake"), before, with_and_without(a, choices)):
        print(f"| {name} | ${x:.0f} | ${y:.0f} |")
    met = simulate(a, choices)
    fixes = [m for m in met if m[3] != "nothing" or m[4]]
    print(f"\nMade-up people: ${sum(m[2] for m in met) / len(met):.0f} (exact: ${exact:.0f}). "
          f"It checks in {sum(m[4] for m in met) / len(met):.0%} of all talks, and {sum(m[4] for m in fixes) / len(fixes):.0%} of those that end with a fix.")


def talks():
    a = Corrector()
    _, choices = a.plan(as_you_go=True)
    person = "D"
    steps, fix = typical_talk(a, choices, person)
    print(f"## {person}. {PEOPLE[person].label}, for a reason\n")
    point = ()
    for q, answer, _ in steps:
        point = a.after(point, q, answer)
        print(f"Adviser: {a.questions[q].wording}\nPerson:  {a.questions[q].answers[answer]}.")
    p = PEOPLE[person]
    print(f"Adviser: {LEAST}\nPerson:  $5,000.")
    print(f"Adviser: {savings_tip(5000 + p.extra_savings, p.owed, p.rate, SAVINGS_RATE, 5000)}\nPerson:  I'd rather keep things as they are.")
    print(f"Adviser: {sentence(a.instead(a.weights(point), fix)[1])}")


if __name__ == "__main__":
    talks() if sys.argv[1:] == ["talks"] else results()
