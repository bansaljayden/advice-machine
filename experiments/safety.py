"""How much cash does someone who owes on a card need to keep, and what does
keeping more cost them?

Paying down a card frees up room on it. For a cost that can go on a card, that
room does the same job as cash, unless the card is taken away. So the cash is for
costs a card can't pay, and for losing the card. This puts 1,073 real families
through made-up years of real unexpected costs, time out of work and lost cards,
and compares the interest they'd save with how much more often they'd come up
short.

NOTES.md (zz) has the rules and where each number comes from. evidence/shocks.py
makes the two data files, and evidence/payments.py counts, from four years of
payment diaries, how often each kind of cost can go on a card.

Run: python experiments/safety.py     (about a minute, needs numpy)
"""

import csv
import os

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KINDS = ("car", "home", "medical", "phone", "legal", "care", "other")
SIZES = {1: (100, 499), 2: (500, 999), 3: (1000, 1999), 4: (2000, 4999), 5: (5000, 20000), 9: (1000, 1999)}
LOSE = 0.0263          # chance of losing the cards in a quarter
OUT_OF_WORK = 4        # times as likely in a quarter out of work
STILL_COMES_IN = 0.5   # of the family's income while someone is out of work
SAVINGS_RATE = 0.004
PAYDAY = 520 / 375     # fees for each dollar a payday loan covers
YEARS = 4000
INCOMES = (25_000, 50_000, 100_000)


def read(name):
    with open(os.path.join(ROOT, "evidence", name), encoding="utf-8", newline="") as f:
        return [{k: float(v) for k, v in r.items()} for r in csv.DictReader(f)]


FAMILIES = read("safety_families.csv")
SHOCKS = read("shocks.csv")
with open(os.path.join(ROOT, "evidence", "can_go_on_card.csv"), encoding="utf-8", newline="") as _f:
    _rows = {r["kind"]: r for r in csv.DictReader(_f)}
CAN = {k: float(_rows[k]["can_go_on_card"]) for k in KINDS}    # the chance that a cost of this kind can go on a card
PAID = {k: float(_rows[k]["paid_by_card"]) for k in KINDS}     # the share that people did pay by card
FIRST = {k: float(k not in ("home", "care", "other")) for k in KINDS}   # the rules as first written


def group(income):
    return int(np.searchsorted(INCOMES, income, side="right"))


class Years:
    """The same made-up years for every plan, so plans can be compared."""

    def __init__(self, years=YEARS, seed=2026, lose=LOSE, card=None, still=STILL_COMES_IN, top=20000, families=None):
        rng, self.years = np.random.default_rng(seed), years
        sizes = {**SIZES, 5: (5000, top)}
        self.families = families or [f for f in FAMILIES if f["cash"] > f["income"] / 12]
        n = len(self.families)
        self.cash_costs, self.card_costs, self.has_card = (np.zeros((n, years)) for _ in range(3))
        donors, workers = {}, {}
        for i in range(len(INCOMES) + 1):
            same = [f for f in FAMILIES if group(f["income"]) == i]
            workers[i] = np.array([f["weeks_out_of_work"] for f in same]), np.array([f["weight"] for f in same])
            for owns in (0, 1):
                rows = [s for s in SHOCKS if (s["income"], s["owns_home"], s["carries_a_balance"]) == (i, owns, 1)]
                donors[i, owns] = np.array([[s[k] for k in KINDS] for s in rows]), np.array([s["weight"] for s in rows])
        low = np.array([sizes.get(k, (1, 1))[0] for k in range(10)], float)
        high = np.array([sizes.get(k, (1, 1))[1] for k in range(10)], float)
        chance = np.array([(card or CAN)[k] for k in KINDS])
        for j, f in enumerate(self.families):
            i = group(f["income"])
            kinds, w = donors[i, int(f["owns_home"])]
            drawn = kinds[rng.choice(len(w), years, p=w / w.sum())].astype(int)
            cost = np.where(drawn > 0, low[drawn] * (high[drawn] / low[drawn]) ** rng.random(drawn.shape), 0)
            can = rng.random(drawn.shape) < chance
            weeks, w = workers[i]
            weeks = weeks[rng.choice(len(w), years, p=w / w.sum())]
            months, coming = weeks * 12 / 52, still * f["income"] / 12
            bills = np.maximum(0, f["home_and_loans"] - coming)
            food = np.maximum(0, f["food"] - max(0, coming - f["home_and_loans"]))
            self.cash_costs[j] = (cost * ~can).sum(1) + months * bills
            self.card_costs[j] = (cost * can).sum(1) + months * food
            quarters = np.ceil(weeks / 13)
            keeps = (1 - lose) ** (4 - quarters) * (1 - min(1, OUT_OF_WORK * lose)) ** quarters
            self.has_card[j] = rng.random(years) < keeps
        col = lambda k: np.array([f[k] for f in self.families])
        self.weight, self.owed, self.rate, self.income = col("weight"), col("bank_card_owed"), col("rate"), col("income")
        self.extra = col("cash") - self.income / 12
        self.room = np.maximum(0, col("limit") - col("bank_card_owed"))
        self.says = col("emergency_number")

    def plan(self, move):
        """Every family moves this much from the bank to the card. Returns the
        chance of coming up short, the dollars short, and the interest saved."""
        cash = (self.extra - move)[:, None]
        room = (self.room + move)[:, None] * self.has_card
        short = np.maximum(0, self.cash_costs - cash)
        left = np.maximum(0, cash - self.cash_costs)
        on_card = np.minimum(np.maximum(0, self.card_costs - left), room)
        short = short + np.maximum(0, self.card_costs - left - room)
        # what goes on the card is owed for half of the year, on average
        interest = self.rate * (move - on_card.mean(1) / 2) - SAVINGS_RATE * move
        return (short > 0.5).mean(1), short.mean(1), interest

    def most(self):
        return np.minimum(self.owed, self.extra)

    def price(self, move=None):
        """Interest saved for each extra dollar short."""
        a, b = self.plan(np.zeros_like(self.extra)), self.plan(self.most() if move is None else move)
        with np.errstate(divide="ignore"):
            return np.where(b[1] - a[1] > 1e-9, (b[2] - a[2]) / np.maximum(b[1] - a[1], 1e-9), np.inf), a, b

    def cost(self, keep, hurts):
        """Dollars a year a family loses by keeping this much extra cash:
        interest it could have saved, and being short, at this price a dollar."""
        move = np.minimum(self.owed, np.maximum(0, self.extra - keep))
        _, short, interest = self.plan(move)
        return hurts * short - interest

    def share(self, x):
        return float((self.weight * x).sum() / self.weight.sum())


def middle(x, w, q=0.5):
    order = np.argsort(x)
    return float(x[order][np.searchsorted(np.cumsum(w[order]), q * w.sum())])


RULES = {
    "Keep all of it": lambda y: np.full_like(y.extra, 1e9),
    "Keep what they say they need": lambda y: y.says,
    "Keep three months of income": lambda y: 3 * y.income / 12,
    "Keep one month of income": lambda y: y.income / 12,
    "Keep $5,000": lambda y: np.full_like(y.extra, 5000),
    "Keep $2,000": lambda y: np.full_like(y.extra, 2000),
    "Keep $1,000": lambda y: np.full_like(y.extra, 1000),
    "Keep nothing extra": lambda y: np.zeros_like(y.extra),
}
KEEP = (0, 250, 500, 1000, 1500, 2000, 3000, 4000, 5000, 7500, 10000, 15000, 20000, 30000, 1e9)


def best(y, hurts):
    """The best amount for each family on its own, from KEEP."""
    table = np.array([y.cost(np.full_like(y.extra, k), hurts) for k in KEEP])
    return table, np.array(KEEP)[table.argmin(0)], table.min(0)


BANDS = ((0, 1000), (1000, 2000), (2000, 5000), (5000, 10000), (10000, 20000), (20000, 50000))


def by_the_thousand(y):
    """What each slice of extra cash costs to keep, for the families who have it
    and could put it on the card: interest a year for each $1,000, the dollars
    short it saves them from, and the price."""
    rows = []
    for low, high in BANDS:
        has = (y.extra >= high) & (y.extra - low <= y.owed)   # the whole slice could go on the card
        if has.sum() < 20:
            continue
        less, more = (np.minimum(y.owed, np.maximum(0, y.extra - k)) for k in (low, high))
        a, b = y.plan(less), y.plan(more)
        w, size = np.where(has, y.weight, 0), (high - low) / 1000
        interest, short = ((w * x).sum() / w.sum() / size for x in (a[2] - b[2], a[1] - b[1]))
        rows.append((low, high, int(has.sum()), interest, short, interest / short))
    return rows


def thirds(x):
    return np.searchsorted(np.quantile(x, (1 / 3, 2 / 3)), x, side="right")


QUESTIONS = {
    "How much room is left on the card?": lambda y: np.searchsorted((2000, 10000), y.room, side="right"),
    "Do you own your home?": lambda y: np.array([int(f["owns_home"]) for f in y.families]),
    "What do you make in a year?": lambda y: np.array([group(f["income"]) for f in y.families]),
    "What are your rent and loan payments?": lambda y: thirds(np.array([f["home_and_loans"] for f in y.families])),
    "What's your card's rate?": lambda y: thirds(y.rate),
    "How much do you want to keep?": lambda y: thirds(y.says),
    "How much do you owe?": lambda y: thirds(y.owed),
}


def fit(table, groups, w, train):
    """The best amount to keep in each group, learned from the families in `train`."""
    whole = int(np.argmin((table[:, train] * w[train]).sum(1)))
    return {g: int(np.argmin((table[:, m] * w[m]).sum(1))) if (m := train & (groups == g)).sum() >= 15 else whole for g in np.unique(groups)}


def questions(y, hurts, splits=40, seed=7):
    """The loss when the amount to keep is learned from half of the families and
    used on the other half: one amount for everyone, after one question, and
    after the best two."""
    table, _, floor = best(y, hurts)
    w, rng, n = y.weight, np.random.default_rng(seed), len(y.families)
    answers = {q: ask(y) for q, ask in QUESTIONS.items()}
    names, out = list(answers), {}
    tries = {"One amount for everyone": np.zeros(n, int), **answers,
             **{(a, b): answers[a] * 10 + answers[b] for i, a in enumerate(names) for b in names[i + 1:]}}
    halves = [rng.permutation(n) < n // 2 for _ in range(splits)]
    for q, groups in tries.items():
        loss = []
        for train in halves:
            amount, test = fit(table, groups, w, train), ~train
            got = np.array([table[amount.get(g, 0), i] for i, g in enumerate(groups)])
            loss.append(((got - floor)[test] * w[test]).sum() / w[test].sum())
        out[q] = float(np.mean(loss))
    return out


PRICES = (PAYDAY, 5, 10)
SETTINGS = {"Only costs like the ones people did pay by card": dict(card=PAID),
            "Home repairs, care and other costs always need cash": dict(card=FIRST),
            "Nothing can go on a card": dict(card=dict.fromkeys(KINDS, 0.0)),
            "Home repairs can always go on a card": dict(card={**CAN, "home": 1.0}),
            "Cards are lost twice as often": dict(lose=2 * LOSE), "No income while out of work": dict(still=0),
            "Big costs go up to $50,000": dict(top=50000)}


def not_knowing(y):
    """If a third of the people are at each price: the loss with one amount for
    everyone, and with one amount for each price. The gap is what it's worth to
    know what being short costs a person."""
    tables = [np.array([y.share(row) for row in best(y, h)[0]]) for h in PRICES]
    floors = [y.share(best(y, h)[2]) for h in PRICES]
    blind = min(sum(t[k] for t in tables) for k in range(len(KEEP)))
    return (blind - sum(floors)) / 3, (sum(t.min() for t in tables) - sum(floors)) / 3


def example(y, keep=4000):
    """The family in the middle by extra cash, with its own numbers."""
    i = int(np.argsort(y.extra)[len(y.extra) // 2])
    move = np.minimum(y.owed, np.maximum(0, y.extra - keep))
    before, after = y.plan(np.zeros_like(y.extra)), y.plan(move)
    return (f"You have ${y.extra[i]:,.0f} more than a month's income in the bank, and you owe ${y.owed[i]:,.0f} at {y.rate[i]:.0%}. "
            f"If you put ${move[i]:,.0f} on the card, you still have ${y.extra[i] - move[i]:,.0f} of it, and you save about "
            f"${after[2][i] - before[2][i]:,.0f} a year. The chance that a bad year leaves you short goes from {before[0][i]:.0%} to {after[0][i]:.0%}.")


def main():
    y = Years()
    price, now, then = y.price()
    w = y.weight
    print(f"{len(y.families)} families have cash beyond a month's income ({w.sum() / sum(f['weight'] for f in FAMILIES):.0%} of those who owe). "
          f"The middle one has ${middle(y.extra, w):,.0f} extra, owes ${middle(y.owed, w):,.0f} and has ${middle(y.room, w):,.0f} left on the card.")
    print(f"Use all of it on the card: saves ${middle(then[2] - now[2], w):,.0f} a year in the middle, ${y.share(then[2] - now[2]):,.0f} on average")
    print(f"Chance of coming up short: {middle(now[0], w):.1%} to {middle(then[0], w):.1%} in the middle; average {y.share(now[0]):.1%} to {y.share(then[0]):.1%}; "
          f"middle change {100 * middle(then[0] - now[0], w):.1f} points; dollars short {y.share(now[1]):,.0f} to {y.share(then[1]):,.0f}")
    print("Price of safety: " + ", ".join(f"above ${x:g}: {y.share(price > x):.0%}" for x in (PAYDAY, 5, 10, 25)) + f"; middle ${middle(price, w):.2f}")
    print("\n| If... | Price above $1.39 | Above $10 | Middle change in the chance of being short |\n|---|---:|---:|---:|")
    for name, setting in SETTINGS.items():
        z = Years(**setting)
        p, a, b = z.price()
        print(f"| {name} | {z.share(p > PAYDAY):.0%} | {z.share(p > 10):.0%} | {100 * middle(b[0] - a[0], z.weight):.1f} points |")
    print("\n| A year's cost against the best amount for each family | $1.39 | $5 | $10 |\n|---|---:|---:|---:|")
    floor = {h: best(y, h) for h in PRICES}
    for name, rule in RULES.items():
        print(f"| {name} | " + " | ".join(f"${y.share(y.cost(rule(y), h) - floor[h][2]):,.0f}" for h in floor) + " |")
    print("\n| Extra cash | Interest a year for each $1,000 kept | Dollars short it saves them | Price of $1 |\n|---|---:|---:|---:|")
    for low, high, n, interest, short, tag in by_the_thousand(y):
        print(f"| ${low:,} to ${high:,} ({n} families) | ${interest:,.0f} | ${short:,.0f} | ${tag:.2f} |")
    print("\n| Lost a year against the best amount for each family | $1.39 | $5 | $10 |\n|---|---:|---:|---:|")
    found = {h: questions(y, h) for h in floor}
    single = [q for q in found[PAYDAY] if isinstance(q, str)]
    for q in sorted(single, key=lambda q: found[PAYDAY][q]):
        print(f"| {q} | " + " | ".join(f"${found[h][q]:,.0f}" for h in floor) + " |")
    for h in floor:
        pair = min((q for q in found[h] if not isinstance(q, str)), key=found[h].get)
        print(f"Best two questions at ${h:.2f}: {pair[0]} {pair[1]} ${found[h][pair]:,.0f}")
    blind, knows = not_knowing(y)
    print(f"A third at each price: one amount for everyone loses ${blind:,.0f} a year, and one amount for each price ${knows:,.0f}.")
    print(example(y))
    print("Best single amount: " + ", ".join(f"${KEEP[int(np.argmin([y.share(row) for row in floor[h][0]]))]:,.0f} at ${h:.2f}" for h in floor))


if __name__ == "__main__":
    main()
