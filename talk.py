"""Step 4: ask a few questions, find the mistake, give one piece of advice.

The adviser does not know which of the ten people in mistakes.py it is
talking to, or how patient they are. Before each question the person may
leave, more often before a private one. After each answer the adviser updates
its beliefs with Bayes' rule and picks the next question, or stops when no
question is worth the time and the risk. It plans by backward induction over
every possible set of answers. Everything is computed exactly.

Two ways of giving the advice:
- at the end: someone who leaves early gets nothing.
- as it goes: the adviser says its best guess first and after every answer,
  so someone who leaves early still has the last one.

Nearly everyone who owes on a card also buys new things with it, so there is
little to learn by asking. ALSO is one more tip that can go with every best
guess for people who owe.

README.md says which answer chances come from surveys and which are guesses.

Run: python talk.py          the results (about two minutes)
     python talk.py talks    a typical talk with each person
     python talk.py save     1,000 made-up people's talks, to paths/talks.csv
"""

import csv
import os
import random
import sys
from bisect import bisect
from dataclasses import dataclass
from operator import mul

from mistakes import ADVICE, BEST, PEOPLE, loss_table, yearly_cost

TOL = 1e-9
KINDS = {"hurried": 0.5, "patient": 0.5}
LEAVE = {"hurried": 0.10, "patient": 0.02}    # chance of leaving before an easy question
OPENING = {"hurried": 0.15, "patient": 0.05}  # extra chance of leaving at the first question
QUESTION_COST = 1.0                           # an easy question has to be worth a dollar a year


@dataclass(frozen=True)
class Question:
    wording: str
    effort: float   # multiplies the chance of leaving
    answers: tuple
    chances: dict   # person -> the chance of each answer


QUESTIONS = {
    "full": Question("Do you always pay your cards in full?", 1, ("Yes", "No"), {
        "A": (.94, .06), "B": (.72, .28), "C": (.17, .83), "D": (.32, .68), "E": (.16, .84),
        "F": (.17, .83), "G": (.17, .83), "H": (.17, .83), "I": (.17, .83), "J": (.17, .83)}),
    "last": Question("What did you do the last time you got your card bill?", 1,
                     ("I paid all of it", "I paid part of it", "I paid the minimum", "I paid late, or not at all"), {
        "A": (.95, .02, .02, .01), "B": (.70, .05, .05, .20), "C": (.05, .90, .04, .01), "D": (.08, .62, .27, .03),
        "E": (.03, .10, .85, .02), "F": (.03, .88, .07, .02), "G": (.04, .85, .10, .01), "H": (.06, .23, .41, .30),
        "I": (.04, .58, .35, .03), "J": (.04, .85, .10, .01)}),
    "why": Question("How did you pick that amount?", 1.5,
                    ("I always pay it all", "It's what I usually pay", "It was all I could pay",
                     "I left some to help my score"), {
        "A": (.93, .05, .01, .01), "B": (.80, .12, .06, .02), "C": (.04, .15, .06, .75), "D": (.10, .56, .31, .03),
        "E": (.02, .80, .17, .01), "F": (.02, .30, .67, .01), "G": (.05, .30, .64, .01), "H": (.02, .15, .82, .01),
        "I": (.04, .56, .39, .01), "J": (.05, .30, .64, .01)}),
    "when": Question("When do you expect to have the balance paid off?", 1,
                     ("There's nothing to pay off", "Within a year", "It'll take longer"), {
        "A": (.94, .04, .02), "B": (.85, .10, .05), "C": (.35, .45, .20), "D": (.20, .55, .25), "E": (.05, .40, .55),
        "F": (.05, .45, .50), "G": (.10, .80, .10), "H": (.02, .20, .78), "I": (.05, .65, .30),
        "J": (.10, .80, .10)}),
    "late": Question("Were you charged a late fee in the past year?", 1, ("Yes", "No"), {
        "A": (.02, .98), "B": (.95, .05), "C": (.10, .90), "D": (.20, .80), "E": (.42, .58),
        "F": (.16, .84), "G": (.16, .84), "H": (.65, .35), "I": (.20, .80), "J": (.16, .84)}),
    "deal": Question("Is any of your balance on a \"no interest\" deal?", 1, ("Yes", "No"), {
        "A": (.05, .95), "B": (.05, .95), "C": (.10, .90), "D": (.10, .90), "E": (.10, .90),
        "F": (.10, .90), "G": (.10, .90), "H": (.10, .90), "I": (.92, .08), "J": (.10, .90)}),
    "which": Question("When you have extra money for your cards, where does it go?", 1.5,
                      ("I only owe on one card", "I spread it around", "To the card with the highest rate"), {
        "A": (.85, .05, .10), "B": (.85, .05, .10), "C": (.80, .10, .10), "D": (.45, .35, .20), "E": (.45, .40, .15),
        "F": (.05, .80, .15), "G": (.55, .25, .20), "H": (.25, .60, .15), "I": (.50, .35, .15),
        "J": (.55, .25, .20)}),
    "savings": Question("Do you have more in savings than you'd want for an emergency?", 2.5, ("Yes", "No"), {
        "A": (.60, .40), "B": (.41, .59), "C": (.60, .40), "D": (.90, .10), "E": (.06, .94),
        "F": (.14, .86), "G": (.08, .92), "H": (.05, .95), "I": (.14, .86), "J": (.20, .80)}),
    "bills": Question("In a normal month, how hard is it to cover all your bills?", 2.5,
                      ("Very hard", "Somewhat hard", "Not hard"), {
        "A": (.03, .23, .74), "B": (.12, .47, .41), "C": (.03, .23, .74), "D": (.05, .40, .55), "E": (.05, .75, .20),
        "F": (.05, .58, .37), "G": (.05, .58, .37), "H": (.90, .08, .02), "I": (.05, .60, .35),
        "J": (.05, .58, .37)}),
    "bigger": Question("On your last card bill, which was bigger: what you bought that month, or what you still owed "
                       "from before?", 1.5, ("What I bought", "What I still owed"), {
        "A": (.92, .08), "B": (.85, .15), "C": (.84, .16), "D": (.21, .79), "E": (.05, .95),
        "F": (.05, .95), "G": (.05, .95), "H": (.12, .88), "I": (.15, .85), "J": (.78, .22)}),
}

SAY = {
    "nothing": "You're doing fine. Keep paying the whole bill on time.",
    "autopay": "Turn on autopay for the whole bill, so a busy week can't cost you a fee.",
    "pay_all": "Pay the whole bill. Leaving some on the card doesn't help your score, and it makes "
               "everything you buy cost interest from the day you buy it.",
    "savings": "Use the savings you don't need for an emergency to pay off the card. "
               "The card charges far more than the savings earn.",
    "three_year": "If it fits with your other bills, set autopay to the three-year amount printed on your bill, and pay "
                  "for anything new you buy on top of that. If it doesn't fit, autopay the minimum and add what you can.",
    "highest": "Pay the minimum on every card and send everything extra to the one with the highest rate.",
    "lower_rate": "Move the balance to a lower-rate card, like one from a credit union, if you'd be approved and the fee "
                  "is less than the interest you'd save. If you can't, ask your card company for a lower rate.",
    "counselor": "Call a nonprofit credit counselor. The first session is usually free, and a debt plan can cut your rate.",
    "deadline": "Find the date the \"no interest\" deal ends, and split what's left into equal payments that finish "
                "before it. Don't buy anything else on this card until then.",
    "separate": "Until this card is paid off, don't buy anything new with it. New purchases on a card you owe on cost "
                "interest from the day you make them. Use debit, or a card you pay in full, and pay this one down with "
                "the interest you save.",
}
ALSO = ("While you still owe, pay for new things with debit, or with a card you pay in full. New purchases on a card "
        "you owe on cost interest from the day you make them.")
WITH_ALSO = ("savings", "three_year", "highest", "lower_rate")   # the advice this tip goes with

for _key, _q in QUESTIONS.items():
    for _row in _q.chances.values():
        assert len(_row) == len(_q.answers) and abs(sum(_row) - 1) < TOL, _key


def sentence(advice):
    return f"{SAY[advice]} {ALSO}" if advice in WITH_ALSO else SAY[advice]


def losses_with_also():
    """The loss table when ALSO goes with the advice, still measured against
    the best single piece of advice. Doing both can beat it, so a loss can be
    below zero."""
    table = {}
    for p, row in loss_table().items():
        best = yearly_cost(PEOPLE[p], BEST[p])
        table[p] = {a: yearly_cost(PEOPLE[p], a, a in WITH_ALSO) - best for a in row}
    return table


class Adviser:
    """Everything about one setting. A point in a talk is a tuple of
    (question, answer number) pairs, in the order of `self.keys`."""

    def __init__(self, questions=QUESTIONS, shares=None, losses=None, leave=None, opening=None, kinds=KINDS):
        self.questions = questions
        self.keys = list(questions)
        self.people = list(PEOPLE)
        self.advice = list(ADVICE)
        self.shares = shares or {p: PEOPLE[p].share for p in PEOPLE}
        self.losses = losses or loss_table()
        self.leave = leave or LEAVE
        self.opening = OPENING if opening is None else opening
        self.kinds = dict(kinds)
        self.rank = {q: i for i, q in enumerate(self.keys)}
        self._likely = {q: [[questions[q].chances[p][a] for p in self.people]
                            for a in range(len(questions[q].answers))] for q in self.keys}
        self._loss = [[self.losses[p][a] for p in self.people] for a in self.advice]
        self._none = [self.losses[p]["nothing"] for p in self.people]

    def leaves(self, kind, q, first=False):
        """The chance this kind of person leaves instead of answering q."""
        stay = 1 - min(1.0, self.leave[kind] * self.questions[q].effort)
        return 1 - stay * (1 - self.opening[kind]) if first else 1 - stay

    def cost(self, q):
        """What a question costs the person in time and patience, in dollars."""
        return QUESTION_COST * self.questions[q].effort

    def after(self, point, q, a):
        at = bisect(point, self.rank[q], key=lambda qa: self.rank[qa[0]])
        return point[:at] + ((q, a),) + point[at:]

    def weights(self, point):
        """The chance of being each person and giving these answers."""
        w = [self.shares[p] for p in self.people]
        for q, a in point:
            w = [x * y for x, y in zip(w, self._likely[q][a])]
        return w

    def belief(self, point):
        w = self.weights(point)
        return {p: x / sum(w) for p, x in zip(self.people, w)}

    def _best_advice(self, w):
        best = pick = None
        for a, losses in zip(self.advice, self._loss):
            v = sum(map(mul, w, losses))
            if best is None or v < best - TOL:
                best, pick = v, a
        return best, pick

    def stopping(self, w, here, stay):
        """The expected loss if the adviser stops asking. correct.py adds a step here."""
        return here * sum(stay)

    def recommend(self, point):
        return self._best_advice(self.weights(point))[1]

    def plan(self, how="best", as_you_go=False, form=()):
        """Work out what to do at every point. Returns (expected loss, choices).

        how: "best" asks the best next question, or stops if stopping is better.
             "random" picks any remaining question, and stops when that is better.
             "random, all" never stops early. "form" asks `form` in order.
        as_you_go: the adviser says its best guess after every answer, so a
        person who leaves still has the last one.
        choices: point -> question, "random" or None (stop)."""
        choices, values = {}, {}
        price = {q: self.cost(q) for q in self.keys}
        stays = {(q, first): [1 - self.leaves(k, q, first) for k in self.kinds]
                 for q in self.keys for first in (True, False)}

        def value(point, w, stay):
            here = self._best_advice(w)[0]
            left_with = here if as_you_go else sum(map(mul, w, self._none))
            total, everyone = sum(stay), sum(w)
            asked = {q for q, _ in point}
            if how == "form":
                options = [q for q in form if q not in asked][:1]
            else:
                options = [q for q in self.keys if q not in asked]
            found = []
            for q in options:
                staying = list(map(mul, stay, stays[q, not point]))
                v = left_with * (total - sum(staying)) + price[q] * everyone * sum(staying)
                for a, row in enumerate(self._likely[q]):
                    child = self.after(point, q, a)
                    if child not in values:
                        ww = list(map(mul, w, row))
                        if not any(ww):
                            continue
                        value(child, ww, staying)
                    v += values[child]
                found.append(v)
            stop = self.stopping(w, here, stay)
            if not found:
                out, choice = stop, None
            elif how.startswith("random"):
                out, choice = sum(found) / len(found), "random"
            else:
                out = min(found)
                choice = next(q for q, v in zip(options, found) if v <= out + TOL)
            if found and how not in ("random, all", "form") and stop <= out + TOL:
                out, choice = stop, None
            values[point], choices[point] = out, choice
            return out

        first = [self.shares[p] for p in self.people]
        return value((), first, list(self.kinds.values())), choices

    def follow(self, choices, as_you_go=False, losses=None):
        """Send everyone through a plan. Returns (person, kind) -> [expected
        loss, chance of ending with advice as good as the best for them, chance
        of leaving early, questions answered]. `losses` scores the same
        questions and advice with another loss table.

        Each point is visited once. How often a plan reaches a point splits into
        how often it asks those questions, the chance of those answers for each
        person, and the chance that each kind of person stays."""
        losses = losses or self.losses
        pairs = [(i, p, m, k) for i, p in enumerate(self.people) for m, k in enumerate(self.kinds)]
        out = {(p, k): [0.0] * 4 for _, p, _, k in pairs}
        leave = {(q, first): [self.leaves(k, q, first) for k in self.kinds]
                 for q in self.keys for first in (True, False)}
        level = {(): 1.0}
        while level:
            below = {}
            for point, times in level.items():
                answers = [1.0] * len(self.people)
                for q, a in point:
                    answers = [x * y for x, y in zip(answers, self._likely[q][a])]
                staying = [1.0] * len(self.kinds)
                for n, (q, _) in enumerate(point):
                    staying = [s * (1 - x) for s, x in zip(staying, leave[q, n == 0])]
                choice, advice = choices[point], self.recommend(point)
                asked = {q for q, _ in point}
                options = ([] if choice is None else [choice] if choice != "random"
                           else [q for q in self.keys if q not in asked])
                last = advice if as_you_go or not options else "nothing"
                gone, spent = [1.0] * len(self.kinds), [0.0] * len(self.kinds)
                if options:
                    asks = [(leave[q, not point], self.cost(q)) for q in options]
                    gone = [sum(x[m] for x, _ in asks) / len(asks) for m in range(len(gone))]
                    spent = [sum((1 - x[m]) * price for x, price in asks) / len(asks) for m in range(len(gone))]
                for i, p, m, k in pairs:
                    here = times * answers[i] * staying[m]
                    row = out[p, k]
                    row[0] += here * (gone[m] * losses[p][last] + spent[m])
                    row[1] += here * gone[m] * (losses[p][last] < 0.5)
                    row[2] += here * gone[m] * bool(options)
                    row[3] += here * (1 - gone[m])
                for q in options:
                    for a in range(len(self.questions[q].answers)):
                        child = self.after(point, q, a)
                        below[child] = below.get(child, 0.0) + times / len(options)
            level = below
        return out

    def score(self, choices, as_you_go=False, losses=None):
        """The same four numbers for everyone together, plus the share of
        people with a mistake who end with the right fix."""
        out, fixed, wrong = [0.0] * 4, 0.0, 0.0
        for (p, k), row in self.follow(choices, as_you_go, losses).items():
            c = self.shares[p] * self.kinds[k]
            out = [t + c * x for t, x in zip(out, row)]
            if BEST[p] != "nothing":
                wrong += c
                fixed += c * row[1]
        return (*out, fixed / wrong)

    def opening_loss(self, choices, q, as_you_go=False):
        """The loss if the adviser opens with q, then follows the plan."""
        return self.score({**choices, (): q}, as_you_go)[0]


def typical_talk(adviser, choices, person):
    """The talk when the person gives their most likely answer every time.
    Returns [(question, answer, best guess after it)] and the final advice."""
    point, steps = (), []
    while choices[point] is not None:
        q = choices[point]
        chances = adviser.questions[q].chances[person]
        a = chances.index(max(chances))
        point = adviser.after(point, q, a)
        steps.append((q, a, adviser.recommend(point)))
    return steps, adviser.recommend(point)


def draw(rng, chances):
    x = rng.random()
    for i, p in enumerate(chances):
        x -= p
        if x < 0:
            return i
    return len(chances) - 1


def simulate(adviser, choices, n=1000, seed=2026):
    """Send n made-up people through the plan. One row per question asked:
    (person number, person, kind, step, question, answer or None if they left,
    best guess at that point, their loss a year if that is the last they hear)."""
    rng, rows = random.Random(seed), []
    kinds = list(adviser.kinds)
    for number in range(1, n + 1):
        person = adviser.people[draw(rng, [adviser.shares[p] for p in adviser.people])]
        kind = kinds[draw(rng, list(adviser.kinds.values()))]
        point = ()
        while choices[point] is not None:
            q, step = choices[point], len(point) + 1
            if rng.random() < adviser.leaves(kind, q, not point):
                guess = adviser.recommend(point)
                rows.append((number, person, kind, step, q, None, guess, adviser.losses[person][guess]))
                break
            a = draw(rng, adviser.questions[q].chances[person])
            point = adviser.after(point, q, a)
            guess = adviser.recommend(point)
            rows.append((number, person, kind, step, q, adviser.questions[q].answers[a], guess,
                         adviser.losses[person][guess]))
    return rows


def save(adviser):
    _, choices = adviser.plan(as_you_go=True)
    rows = simulate(adviser, choices)
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "paths", "talks.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(("person", "type", "kind", "step", "question", "answer", "best_guess", "right", "loss"))
        for number, person, kind, step, q, answer, guess, loss in rows:
            out.writerow((number, person, kind, step, q, answer or "(left)", guess,
                          int(guess == BEST[person]), f"{loss:.2f}"))
    print(f"Wrote {len(rows):,} rows to paths/talks.csv")


def talks(adviser):
    _, choices = adviser.plan(as_you_go=True)
    print("Best guesses for people who owe also come with one more sentence. It's written out at the end of each talk.\n")
    for person in adviser.people:
        steps, advice = typical_talk(adviser, choices, person)
        print(f"## {person}. {PEOPLE[person].label}\n")
        print(f"Best guess before asking anything: {ADVICE[adviser.recommend(())].lower()}\n")
        for q, a, guess in steps:
            question = adviser.questions[q]
            print(f"Adviser: {question.wording}\nPerson:  {question.answers[a]}.   [best guess: {ADVICE[guess].lower()}]")
        print(f"Adviser: {sentence(advice)}\n")


WAYS = (("Asks all ten questions, then advises", "random, all", False),
        ("Asks in a random order, advises at the end", "random", False),
        ("Plans its questions, advises at the end", "best", False),
        ("Asks in a random order, best guess as it goes", "random", True),
        ("Plans its questions, best guess as it goes", "best", True))
ONE_MORE = "The same, with one more tip for people who owe"


def rows_without_questions(adviser):
    nobody = sum(adviser.shares[p] * adviser.losses[p]["nothing"] for p in adviser.people)
    tip = adviser.recommend(())
    everyone = sum(adviser.shares[p] * adviser.losses[p][tip] for p in adviser.people)
    fixed = adviser.shares[next(p for p in adviser.people if BEST[p] == tip)] / (1 - adviser.shares["A"])
    return (f"| Says nothing | ${nobody:.0f} | 0% | 0 | |",
            f"| Gives everyone one tip (\"{ADVICE[tip].lower()}\") | ${everyone:.0f} | {fixed:.0%} | 0 | |")


def table_row(name, score):
    loss, _, left, asked, fix = score
    return f"| {name} | ${loss:.0f} | {fix:.0%} | {asked:.1f} | {left:.0%} |"


def result_row(adviser, name, how, as_you_go):
    _, choices = adviser.plan(how, as_you_go)
    return table_row(name, adviser.score(choices, as_you_go)), choices


def results(adviser):
    print("| What the adviser does | Loss a year | Mistakes fixed | Questions answered | Leave early |")
    print("|---|---:|---:|---:|---:|")
    print("\n".join(rows_without_questions(adviser)))
    for way in WAYS:
        row, choices = result_row(adviser, *way)
        print(row)
    print(table_row(ONE_MORE, adviser.score(choices, True, losses_with_also())))

    print("\nLoss a year for each first question, then the best plan (best guess as it goes):")
    for q, loss in sorted(((q, adviser.opening_loss(choices, q, True)) for q in adviser.keys), key=lambda x: x[1]):
        print(f"  ${loss:.2f}  {adviser.questions[q].wording}")

    print("\nWho ends with their best advice (best guess as it goes):")
    by = adviser.follow(choices, True)
    for p in adviser.people:
        right = sum(adviser.kinds[k] * by[p, k][1] for k in adviser.kinds)
        print(f"  {right:4.0%}  {p}. {PEOPLE[p].label}")


def main(args):
    adviser = Adviser()
    {"talks": talks, "save": save}.get(args[0] if args else "", results)(adviser)


if __name__ == "__main__":
    main(sys.argv[1:])
