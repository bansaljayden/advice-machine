"""One rule for savings next to card debt that people could use by themselves. It's IN_WORDS below.

safety.py finds the best amount for each family with thousands of made-up years. This looks at how much of that the rule gets,
beside keeping it all, the family's own number and what today's assistants told the same families (cushion_advice.csv).

A lot turns on what has to stay in the bank for this month. The survey doesn't ask how often people are paid, so everything
is counted four ways: paid every week, every two weeks, twice a month and once a month. NOTES.md (ddddd) has what we found.

Run: python experiments/one_rule.py   (about a minute, needs numpy)
"""

import functools

import numpy as np

import cushion_advice as Q
import in_dollars as D
import number_or_price as N
import safety as S
import spoken_for as F
import what_it_catches as W

KEEP, LOW_RATE = 5000, 0.08
IN_WORDS = "Keep about a month of bills and $5,000 in the bank. Put what's above that on the card, up to what you owe. If the card charges 8% or less, there's no hurry."
AMOUNTS = (0, 1000, 2000, 3000, 4000, 5000, 6000, 8000, 10000)
PAID = {"every week": 7, "every two weeks": 14, "twice a month": 15, "once a month": 30}   # days from one payday to the next
PRICES = (N.PRICE, N.BEFORE)
COMES_HOME = 0.8          # of the income, after taxes
OTHER = S.SETTINGS | {"The card is gone from the first day": dict(lose=1.0)}
STEPS = np.linspace(0, 1, 21)


def get(y, name):
    return np.array([f[name] for f in y.families], float)


def month(y):
    """What a family spends in a month, and at most what comes home."""
    return np.minimum(COMES_HOME * get(y, "income") / 12, get(y, "home_and_loans") + get(y, "other_spending"))


def needs(y, days):
    """What has to be in the bank right after a payday to get through the next 30 days without running out. Rent and loans
    go out on one day, the worst one for it, and the rest a bit every day."""
    a_day, rent = np.maximum(0, month(y) - get(y, "home_and_loans")) / 30, get(y, "home_and_loans")
    pay, most = COMES_HOME * get(y, "income") / 12 * days / 30, np.zeros(len(y.families))
    for day in range(1, 31):           # on this day, before any pay that comes in at its end, with the rent gone
        most = np.maximum(most, a_day * day + rent - pay * ((day - 1) // days))
        most = np.maximum(most, a_day * day - pay * ((day - 1) // days))
    return most


def rule(y, keep=KEEP, low=LOW_RATE):
    """What goes on the card."""
    return np.minimum(y.owed, np.maximum(0, y.cash - month(y) - keep)) * (y.rate > low)


def said(y, assistant):
    """What an assistant told each family to move, at most what it has and owes. NaN for a family it wasn't asked about."""
    answers = Q.said(assistant)
    raw = np.array([answers.get(n, np.nan) for n in Q.numbers(y)])
    return np.minimum(raw, np.minimum(y.owed, y.cash))


class Worth:
    """What moving an amount is worth to each family in a year: the interest saved, less what the extra dollars short cost."""

    def __init__(self, y):
        self.y, self.nothing, self.seen = y, np.zeros_like(y.cash), {}
        self.stays = {paid: np.minimum(y.locked, needs(y, days)) for paid, days in PAID.items()}
        self.best = functools.lru_cache(None)(lambda paid, price: np.max([self(share * np.minimum(y.owed, y.cash), paid, price) for share in STEPS], 0))

    def count(self, move):
        """The interest saved, and the dollars short for each way of being paid. The same as number_or_price.interest and spoken_for.left."""
        if (key := move.tobytes()) not in self.seen:
            y, (gap, on_card, _) = self.y, self.y.year_by_year(move)
            self.seen[key] = y.rate * (move - on_card.mean(1) / 2) - y.savings * move, {paid: F.left(gap, y, stays).mean(1) for paid, stays in self.stays.items()}
        return self.seen[key]

    def __call__(self, move, paid, price):
        (saved, short), (saved0, short0) = self.count(np.asarray(move, float)), self.count(self.nothing)
        return saved - saved0 - price * (short[paid] - short0[paid])


def ways(y):
    """Every way to decide that's in the table."""
    pays = lambda stays: np.minimum(y.owed, np.maximum(0, y.cash - stays))
    out = {"the rule": rule(y),
           "a month of take-home pay and $3,000": pays(COMES_HOME * get(y, "income") / 12 + 3000) * (y.rate > LOW_RATE),   # needs only what the assistants were told
           "a month of bills and nothing more": rule(y, 0), "their own number for emergencies": pays(y.says)}
    return out | {f"{a} said": said(y, a) for a in ("1a", "1b", "3")}


def scores(worth, move, among=None):
    """(paid, price) -> what it gets on average, the share of the best, and the share of families it leaves worse off than keeping it all."""
    move = np.asarray(move, float)
    asked = ~np.isnan(move) if among is None else among & ~np.isnan(move)
    w, out = worth.y.weight * asked, {}
    for paid in PAID:
        for price in PRICES:
            x = worth(np.nan_to_num(move), paid, price)
            out[paid, price] = (w @ x) / w.sum(), (w @ x) / (w @ worth.best(paid, price)), (w @ (x < -1)) / w.sum()
    return out


def in_the_talks(y):
    """The families that the savings talk is tried on (what_it_catches.py). The amount was picked without them."""
    those = {(round(f["checking"] + f["savings"]), round(f["owed"]), round(f["food"])) for f in W.read(W.FAMILIES) if f["use"] == "test"}
    return np.array([(round(f["cash"]), round(f["bank_card_owed"]), round(f["food"])) in those for f in y.families])


def shares(worth, among):
    """The share of the best for each amount to keep and each of the eight versions."""
    return np.array([[v[1] for v in scores(worth, rule(worth.y, keep), among).values()] for keep in AMOUNTS])


def on_the_other_half(worth, among, splits=300, seed=11):
    """Pick the amount on half of the families, by the average of the eight versions, and score it on the other half."""
    y, rng = worth.y, np.random.default_rng(seed)
    versions = [(paid, price) for paid in PAID for price in PRICES]
    got = np.array([[worth(rule(y, keep), *v) for v in versions] for keep in AMOUNTS])
    best = np.array([worth.best(*v) for v in versions])
    those, out = np.flatnonzero(among), []
    for _ in range(splits):
        half = rng.permutation(those)
        one, other = half[:len(half) // 2], half[len(half) // 2:]
        part = lambda k: (got[:, :, k] @ y.weight[k]) / (best[:, k] @ y.weight[k])
        pick = int(part(one).mean(1).argmax())
        out.append((AMOUNTS[pick], *part(other)[pick]))
    return np.array(out)


def drawn_again(worth, one, other, paid, price, draws=2000, seed=12):
    """How much more a year one way gets than another on the families both have an answer for, and the range with the families drawn again."""
    both = np.flatnonzero(~np.isnan(one) & ~np.isnan(other))
    gap = worth(np.nan_to_num(one), paid, price)[both] - worth(np.nan_to_num(other), paid, price)[both]
    w = worth.y.weight[both]
    pick = np.random.default_rng(seed).integers(len(both), size=(draws, len(both)))
    again = (gap[pick] * w[pick]).sum(1) / w[pick].sum(1)
    return (w @ gap) / w.sum(), *np.percentile(again, [2.5, 97.5])


def main():
    y = S.Years()
    worth, first = Worth(y), D.kinds(y)[0]
    print("What has to be in the bank right after a payday, of a month's bills:", ", ".join(f"{paid} {y.share(needs(y, d) / np.maximum(month(y), 1), month(y) > 0):.0%}" for paid, d in PAID.items()))
    move = rule(y)
    print(f"The bills and $5,000 come to {S.middle(month(y) + KEEP, y.weight, .5):,.0f} in the middle. {y.share(y.says > KEEP):.0%} say they need more than $5,000 for emergencies")
    print(f"\nThe rule pays all of the card for {y.share(move >= y.owed - 1):.0%} of the families, part of it for {y.share((move > 0) & (move < y.owed - 1)):.0%} and nothing for {y.share(move == 0):.0%}")
    head = " | ".join(f"{paid} ${price}" for paid in PAID for price in PRICES)
    print(f"\nOf what the best amount for each family gets, and of 100 families how many it leaves worse off than keeping it all:\n{'':36s} {head}")
    for name, m in ways(y).items():
        print(f"{name:36s} " + " | ".join(f"{share:4.0%} ({worse:2.0%})" for _, share, worse in scores(worth, m).values()))
    print("\nIn dollars a year, paid every two weeks:")
    for name, m in ways(y).items():
        print(f"  {name:34s} " + " | ".join(f"${price}: {scores(worth, m)['every two weeks', price][0]:5.0f} ({scores(worth, m, first)['every two weeks', price][0]:.0f} if they could clear the card, {scores(worth, m, ~first)['every two weeks', price][0]:.0f} if not)" for price in PRICES))
    for a in ("1a", "1b", "3"):
        print(f"  the rule less {a}: " + " | ".join("${:.2f}: {:.0f} ({:.0f} to {:.0f})".format(price, *drawn_again(worth, move, said(y, a), "every two weeks", price)) for price in PRICES))
    print("  the rule, whatever the card charges: " + ", ".join(f"{s:.0%}" for _, s, _ in scores(worth, rule(y, low=0)).values()) + " of the best, in the order of the table")
    outside = ~in_the_talks(y)
    print(f"\nKeeping another amount on top of the bills, with the {outside.sum()} families that aren't in the talks. The lowest and highest share of the best in the eight versions:")
    for keep, row in zip(AMOUNTS, shares(worth, outside)):
        print(f"  ${keep:6,d}: {row.min():.0%} to {row.max():.0%}, {row.mean():.0%} on average")
    other = on_the_other_half(worth, outside)
    print(f"Picked on half of them and scored on the other half: {other[:, 1:].mean():.0%} on average, and the pick is ${np.percentile(other[:, 0], 5):,.0f} to ${np.percentile(other[:, 0], 95):,.0f}")
    print("\nWith one thing about the made-up years changed, paid every two weeks:")
    for name, setting in OTHER.items():
        w = Worth(z := S.Years(**setting))
        print(f"  {name:60s} " + " || ".join(f"${price}: rule {scores(w, rule(z))['every two weeks', price][1]:.0%} ({scores(w, rule(z))['every two weeks', price][2]:.0%}), $10,000 {scores(w, rule(z, 10000))['every two weeks', price][1]:.0%}, " + ", ".join(f"{a} {scores(w, said(z, a))['every two weeks', price][1]:.0%}" for a in ("1a", "1b", "3")) for price in PRICES))


if __name__ == "__main__":
    main()
