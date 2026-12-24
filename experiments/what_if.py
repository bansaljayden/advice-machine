"""Which results hold up when the inputs change?

Many inputs of talk.py are guesses or rough averages. This script draws 1,000
settings at random. Each one changes all of these at once:

- how common each kind of person is
- what each mistake costs (about a third to three times the base number)
- how telling the answers are
- how fast people leave, and how many of them are the hurried kind
- how much of each piece of advice people follow
- what an hour of their time is worth, and what a question costs them

It counts how often each result still holds. Three of the results have to hold
as the model is built: a planner that may stop at once can't do worse than one
tip, for example. For those, only the size is news. The table says which ones.
The other rows let people leave two to four times as fast once they have heard
a best guess, which can turn the result around.

It solves the plan with numpy,
working on every possible set of answers at once. That is a second way of
getting the numbers in talk.py, and tests/test_talk.py checks that they agree.

Run: python experiments/what_if.py            1,000 settings, about 10 minutes
     python experiments/what_if.py averages   average instead of typical balances
     python experiments/what_if.py leaving    what if early advice makes people leave sooner?
     python experiments/what_if.py full       what if "pay in full" worked on C and D?
     python experiments/what_if.py also       is one more tip for people who owe worth it?
Needs numpy.
"""

import csv
import os
import sys
from collections import Counter
from multiprocessing import Pool

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import talk as T  # noqa: E402
from mistakes import ADVICE, EFFORT, LATE_FEE, PEOPLE, loss_table  # noqa: E402

KEYS, WHO, SAY = list(T.QUESTIONS), list(PEOPLE), list(ADVICE)
SIZES = [len(T.QUESTIONS[q].answers) for q in KEYS]
SEED = 2026


class Points:
    """Every set of answers, numbered. Digit q of the number is 0 if question q
    has not been asked, or 1 + the answer."""

    def __init__(self):
        radix = [n + 1 for n in SIZES]
        self.step = np.cumprod([1] + radix[:-1])
        self.n = int(np.prod(radix))
        number = np.arange(self.n)
        self.digit = [(number // s) % r for s, r in zip(self.step, radix)]
        asked = sum((d > 0).astype(int) for d in self.digit)
        self.open = [[np.flatnonzero((asked == k) & (d == 0)) for d in self.digit]
                     for k in range(len(KEYS))]
        self.level = [np.flatnonzero(asked == k) for k in range(len(KEYS))]


def base_setting():
    losses = loss_table()
    return {
        "shares": np.array([PEOPLE[p].share for p in WHO]),
        "losses": np.array([[losses[p][a] for a in SAY] for p in WHO]),
        "chances": [np.array([T.QUESTIONS[q].chances[p] for p in WHO]).T for q in KEYS],
        "leave": np.array([[min(1, T.LEAVE[k] * T.QUESTIONS[q].effort) for q in KEYS] for k in T.KINDS]),
        "opening": np.array([T.OPENING[k] for k in T.KINDS]),
        "kinds": np.array(list(T.KINDS.values())),
        "cost": np.array([T.QUESTION_COST * T.QUESTIONS[q].effort for q in KEYS]),
    }


def solve(points, s, how="best", as_you_go=False):
    """(expected loss, question chosen at every point or -1 to stop, average
    number of questions answered). Works backward from the last question."""
    who = np.broadcast_to(s["shares"], (points.n, len(WHO))).copy()
    stay = np.broadcast_to(s["kinds"], (points.n, len(s["kinds"]))).copy()
    stay[1:] *= 1 - s["opening"]
    for q in range(len(KEYS)):
        rows = np.vstack([np.ones(len(WHO)), s["chances"][q]])
        who *= rows[points.digit[q]]
        stay *= np.where(points.digit[q][:, None] > 0, 1 - s["leave"][:, q], 1.0)
    here = (who @ s["losses"]).min(axis=1)
    left_with = here if as_you_go else who @ s["losses"][:, SAY.index("nothing")]
    everyone, staying = who.sum(axis=1), stay.sum(axis=1)
    value, choice = here * staying, np.full(points.n, -1)
    for k in range(len(KEYS) - 1, -1, -1):
        best, pick = np.full(points.n, np.inf), np.full(points.n, -1)
        total, count = np.zeros(points.n), np.zeros(points.n)
        for q in range(len(KEYS)):
            at = points.open[k][q]
            still = (stay[at] * (1 - s["leave"][:, q]) * ((1 - s["opening"]) if k == 0 else 1)).sum(axis=1)
            v = left_with[at] * (staying[at] - still) + s["cost"][q] * everyone[at] * still
            for a in range(1, SIZES[q] + 1):
                v = v + value[at + a * points.step[q]]
            better = v < best[at] - T.TOL
            best[at[better]], pick[at[better]] = v[better], q
            total[at] += v
            count[at] += 1
        at = points.level[k]
        ask = best[at] if how == "best" else total[at] / count[at]
        go = np.ones(len(at), bool) if how == "random, all" else ask < value[at] - T.TOL
        value[at] = np.where(go, ask, value[at])
        choice[at] = np.where(go, pick[at], -1)
    asked = 0.0
    if how == "best":
        reach = np.zeros(points.n)
        reach[0] = 1.0
        for k in range(len(KEYS)):
            for q in range(len(KEYS)):
                at = points.level[k][choice[points.level[k]] == q]
                at = at[reach[at] > 0]
                for a in range(1, SIZES[q] + 1):
                    to = at + a * points.step[q]
                    reach[to] += reach[at]
                    asked += (reach[at] * who[to].sum(axis=1) * stay[to].sum(axis=1)).sum()
    return value[0], choice, asked


def resize(losses, size, hour=EFFORT, follow=1.0):
    """Change what each person's mistake costs, what an hour is worth, and how
    much of each piece of advice people follow."""
    acting = np.array([0.0] + [1.0] * (len(SAY) - 1))
    cost = losses - EFFORT * acting
    cost = (cost - cost.min(axis=1, keepdims=True)) * size[:, None]
    cost = follow * (cost + hour * acting) + (1 - follow) * cost[:, :1]
    return cost - cost.min(axis=1, keepdims=True)


def random_setting(rng):
    s = base_setting()
    shares = s["shares"] * np.exp(rng.normal(0, 0.35, len(WHO)))
    size = np.exp(rng.normal(0, 0.55, len(WHO)))   # 95% between a third and three times
    hour = EFFORT * rng.uniform(0.25, 2)
    follow = np.append(1.0, rng.uniform(0.3, 1, len(SAY) - 1))
    blur = rng.uniform(0, 0.4, len(KEYS))
    hard = rng.uniform(1.5, 3.5)
    effort = np.array([hard if T.QUESTIONS[q].effort > 2 else T.QUESTIONS[q].effort for q in KEYS])
    leave = np.array([rng.uniform(0.04, 0.17), rng.uniform(0.01, 0.04)])
    s.update(
        shares=shares / shares.sum(),
        losses=resize(s["losses"], size, hour, follow),
        chances=[(1 - b) * c + b / len(c) for b, c in zip(blur, s["chances"])],
        leave=np.minimum(1, leave[:, None] * effort),
        opening=np.array([1.5, 0.5]) * rng.uniform(0.05, 0.17),
        cost=rng.uniform(0.25, 3) * effort,
    )
    hurried = rng.uniform(0.25, 0.75)
    s["kinds"] = np.array([hurried, 1 - hurried])
    return s


def averages():
    """The base setting with what the right advice saves the average real family
    instead of the typical one (evidence/survey_shares.csv)."""
    with open(os.path.join(ROOT, "evidence", "survey_shares.csv"), encoding="utf-8") as f:
        saved = {row["group"]: float(row["value"]) for row in csv.DictReader(f)
                 if row["measure"] == "average saved by the right advice, a year"}
    groups = {"D": "savings could cut the debt", "E": "mostly old debt, hardly ever pays in full",
              "G": "mostly old debt, sometimes pays in full", "H": "owes, missed a payment",
              "J": "mostly new purchases, doesn't usually pay in full"}
    s, losses = base_setting(), loss_table()
    size = np.array([saved[groups[p]] / (losses[p]["nothing"] + EFFORT) if p in groups else 1.0 for p in WHO])
    s["losses"] = resize(s["losses"], size)
    ad = T.Adviser(losses={p: dict(zip(SAY, row)) for p, row in zip(WHO, s["losses"])})
    print("What the right advice saves the average family: "
          + ", ".join(f"{p} ${saved[g]:,.0f}" for p, g in groups.items()))
    print(f"No advice: ${s['shares'] @ s['losses'][:, 0]:.0f}. One tip: ${(s['shares'] @ s['losses']).min():.0f}.")
    for name, early in (("Best guess as it goes", True), ("Advice at the end", False)):
        _, choices = ad.plan(as_you_go=early)
        loss, _, _, asked, fixed = ad.score(choices, early)
        print(f"{name}: ${loss:.0f}, fixes {fixed:.0%}, {asked:.1f} questions, "
              f"opens with \"{T.QUESTIONS[choices[()]].wording}\"")


def leaving():
    """Someone who hears a best guess early may have less reason to stay."""
    print(f"Advice at the end: ${T.Adviser().plan()[0]:.0f}")
    for times in (1, 2, 3, 4):
        ad = T.Adviser(leave={k: x * times for k, x in T.LEAVE.items()},
                       opening={k: x * times for k, x in T.OPENING.items()})
        value, choices = ad.plan(as_you_go=True)
        _, _, left, _, fixed = ad.score(choices, True)
        print(f"Best guess as it goes, people leave {times}x as fast: ${value:.0f}, "
              f"fixes {fixed:.0%}, {left:.0%} leave early")


def pay_in_full():
    """C and D have the money. What if "pay in full" or autopay worked on them too?"""
    losses = loss_table()
    for p, fix in (("C", "pay_all"), ("D", "savings")):
        row = losses[p]
        row["pay_all"], row["autopay"] = row[fix], row[fix] - PEOPLE[p].late * LATE_FEE
        losses[p] = {a: x - min(row.values()) for a, x in row.items()}
    ad = T.Adviser(losses=losses)
    tips = {a: sum(ad.shares[p] * losses[p][a] for p in WHO) for a in SAY}
    tip = min(tips, key=tips.get)
    print(f"One tip: ${tips[tip]:.0f} (\"{ADVICE[tip].lower()}\")")
    for name, how, early in (("Asks all ten first", "random, all", False), ("Plans, advises at the end", "best", False),
                             ("Plans, best guess as it goes", "best", True)):
        value, choices = ad.plan(how, early)
        print(f"{name}: ${value:.0f}, {ad.score(choices, early)[3]:.1f} questions")


def also():
    """Nearly everyone who owes still buys new things on a card. Ask about it, or just say it?"""
    nine = {q: x for q, x in T.QUESTIONS.items() if q != "bigger"}
    # who had new charges on the last bill (evidence/survey_shares.csv; F and I borrow from everyone who owes).
    # A and B have no card to pay off.
    yes = dict(A=0, B=0, C=.99, D=.90, E=.86, F=.90, G=.86, H=.79, I=.90, J=.99)
    plain = T.Question("Do you still buy things with the card you're paying off?", 1, ("Yes", "No"),
                       {p: (x, 1 - x) for p, x in yes.items()})
    for name, extra in (("The first nine questions", {}), (f"... and \"{plain.wording}\"", {"buys": plain}),
                        (f"... and \"{T.QUESTIONS['bigger'].wording}\"", {"bigger": T.QUESTIONS["bigger"]})):
        print(f"{name}: ${T.Adviser(questions={**nine, **extra}).plan(as_you_go=True)[0]:.2f}")

    # the same questions and advice each time, so the loss moves in a straight line between these
    ad = T.Adviser()
    choices = ad.plan(as_you_go=True)[1]
    neither = {p: {a: row["nothing"] if a in T.WITH_ALSO else x for a, x in row.items()} for p, row in ad.losses.items()}
    one, two, none = (ad.score(choices, True, losses)[0] for losses in (ad.losses, T.losses_with_also(), neither))
    print(f"All ten questions: ${one:.2f}. With one more tip for people who owe: ${two:.2f}. "
          f"If half of them follow that tip: ${(one + two) / 2:.2f}")
    print(f"It stops paying once {(one - two) / (none - two):.1%} of people hear two tips and follow neither")


def sooner(s, times):
    """The same setting with everyone leaving `times` as fast."""
    return {**s, "leave": np.minimum(1, times * s["leave"]), "opening": np.minimum(1, times * s["opening"])}


POINTS = []


def try_setting(s):
    if not POINTS:
        POINTS.append(Points())
    points, tips = POINTS[0], s["shares"] @ s["losses"]
    first, choice, asked = solve(points, s, as_you_go=True)
    return dict(
        tip=tips.min(), say=SAY[int(tips.argmin())], guess_first=first, asked=asked,
        opens=KEYS[choice[0]] if choice[0] >= 0 else "no question",
        any_order=solve(points, s, "random", as_you_go=True)[0],
        advice_last=solve(points, s)[0], all_ten=solve(points, s, "random, all")[0],
        **{f"sooner{k}": solve(points, sooner(s, k), as_you_go=True)[0] for k in (2, 3, 4)})


def main(n=1000):
    rng = np.random.default_rng(SEED)
    settings = [random_setting(rng) for _ in range(n)]
    with Pool(min(5, os.cpu_count() or 1)) as pool:
        results = pool.map(try_setting, settings, chunksize=5)

    def row(text, better, worse, sure=False):
        holds = sum(r[better] < r[worse] - 0.01 for r in results)
        cut = np.percentile([1 - r[better] / r[worse] for r in results], [50, 5, 95])
        print(f"| {text} | {'has to' if sure else f'{holds:,}'} | {cut[0]:.0%} less loss ({cut[1]:.0%} to {cut[2]:.0%}) |")

    print(f"{n:,} random settings\n\n| Result | Settings where it holds | Size: median (middle 90%) |\n|---|---:|---:|")
    row("A best guess first, then questions, beats one tip for everyone", "guess_first", "tip", True)
    row("Planned questions beat the same questions in a random order", "guess_first", "any_order", True)
    row("A best guess first beats holding the advice until the end", "guess_first", "advice_last", True)
    for k, word in ((2, "twice"), (3, "three times"), (4, "four times")):
        row(f"... even if hearing a guess makes people leave {word} as fast", f"sooner{k}", "advice_last")
    row("Asking nothing and giving one tip beats asking all ten questions first", "tip", "all_ten")
    q = np.percentile([r["asked"] for r in results], [50, 5, 95])
    print(f"\nQuestions answered, on average: {q[0]:.1f} ({q[1]:.1f} to {q[2]:.1f})")
    for title, key, names in (("The first question", "opens", {q: T.QUESTIONS[q].wording for q in KEYS}),
                              ("The best single tip for everyone", "say", ADVICE)):
        print(f"\n{title}:")
        for x, k in Counter(r[key] for r in results).most_common():
            print(f"  {k / n:.1%}  {names.get(x, x)}")


if __name__ == "__main__":
    modes = {"averages": averages, "leaving": leaving, "full": pay_in_full, "also": also}
    if sys.argv[1:] and sys.argv[1] in modes:
        modes[sys.argv[1]]()
    else:
        main(int(sys.argv[1]) if len(sys.argv) > 1 else 1000)
