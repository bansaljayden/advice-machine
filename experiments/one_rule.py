"""One rule for savings next to card debt that people could use by themselves. It's IN_WORDS below.

safety.py finds the best amount for each family with thousands of made-up years. This looks at how much of that the rule gets,
beside the family's own number and what today's assistants told the same families (cushion_advice.csv), and at other amounts.

Some of the money has to stay for this month's bills. The survey asks for the average over the last month, so that's how far
an account falls below its own average between paydays. NOTES.md (ddddd, and the entry after it that corrects it) has what we
found. The first count took what has to be there right after a payday, which is too much for an average. It's still here.

Run: python experiments/one_rule.py   (about three minutes, needs numpy)
"""

import functools

import numpy as np

import cushion_advice as Q
import in_dollars as D
import number_or_price as N
import safety as S
import spoken_for as F
import what_it_catches as W

KEEP, LOW_RATE = 5000, 0.08       # the first version, which the talks in what_it_catches.py use
BETTER = 2000                      # what we say now, on top of a month of take-home pay
FIRST_WORDS = "Keep about a month of bills and $5,000 in the bank. Put what's above that on the card, up to what you owe. If the card charges 8% or less, there's no hurry."
SECOND_WORDS = "Keep what you spend in a month and about $2,000 more in the bank. Put what's above that on the card, up to what you owe. If the card charges 8% or less, there's no hurry."
IN_WORDS = "Keep a month of take-home pay and about $2,000 more in the bank. Put what's above that on the card, up to what you owe. If the card charges 8% or less, there's no hurry."
AMOUNTS = (0, 1000, 2000, 3000, 4000, 5000, 6000, 8000, 10000)
PAID = {"every week": 7, "every two weeks": 14, "twice a month": 15, "once a month": 30}   # days from one payday to the next
RENT_DAYS = range(0, 30, 3)
PRICES = (N.PRICE, N.BEFORE)
AVERAGE = 0.58            # what a dollar short costs in the studies, on average. The other two are their highest figure, and that one unadjusted
ALL_PRICES = (AVERAGE, *PRICES)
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


def falls(y, days, due):
    """How far the account falls below its own average over 420 days, when pay comes every `days` days, rent and loans go out on
    day `due` of every 30 and the rest a bit every day. What comes in is what goes out."""
    bills, rent, day = month(y)[:, None], np.minimum(get(y, "home_and_loans"), month(y))[:, None], np.arange(420)
    bank = bills * (day % days == 0).cumsum() * days / 30 - rent * (day % 30 == due).cumsum() - (bills - rent) / 30 * (day + 1)
    return bank.mean(1) - bank.min(1)


def rule(y, keep=KEEP, low=LOW_RATE):
    """What goes on the card."""
    return np.minimum(y.owed, np.maximum(0, y.cash - month(y) - keep)) * (y.rate > low)


def by_pay(y, keep=BETTER, low=LOW_RATE):
    """The same with a month of take-home pay, which people know and the older surveys have."""
    return np.minimum(y.owed, np.maximum(0, y.cash - COMES_HOME * get(y, "income") / 12 - keep)) * (y.rate > low)


def said(y, assistant):
    """What an assistant told each family to move, at most what it has and owes. NaN for a family it wasn't asked about."""
    answers = Q.said(assistant)
    raw = np.array([answers.get(n, np.nan) for n in Q.numbers(y)])
    return np.minimum(raw, np.minimum(y.owed, y.cash))


class Worth:
    """What moving an amount is worth to each family in a year: the interest saved, less what the extra dollars short cost."""

    def __init__(self, y, after_a_payday=False):
        self.y, self.nothing, self.seen = y, np.zeros_like(y.cash), {}
        self.stays = {paid: [np.minimum(y.locked, x) for x in ([needs(y, days)] if after_a_payday else [falls(y, days, due) for due in RENT_DAYS])] for paid, days in PAID.items()}
        self.best = functools.lru_cache(None)(lambda paid, price: np.max([self(share * np.minimum(y.owed, y.cash), paid, price) for share in STEPS], 0))

    def count(self, move):
        """The interest saved, and the dollars short for each way of being paid. The same as number_or_price.interest and spoken_for.left."""
        if (key := move.tobytes()) not in self.seen:
            y, (gap, on_card, _) = self.y, self.y.year_by_year(move)
            self.seen[key] = y.rate * (move - on_card.mean(1) / 2) - y.savings * move, {paid: np.mean([F.left(gap, y, x).mean(1) for x in stays], 0) for paid, stays in self.stays.items()}
        return self.seen[key]

    def __call__(self, move, paid, price):
        (saved, short), (saved0, short0) = self.count(np.asarray(move, float)), self.count(self.nothing)
        return saved - saved0 - price * (short[paid] - short0[paid])


def ways(y):
    """Every way to decide that's in the table."""
    pays = lambda stays: np.minimum(y.owed, np.maximum(0, y.cash - stays))
    out = {"the rule": rule(y),
           "a month of take-home pay and $3,000": by_pay(y, 3000),   # needs only what the assistants were told
           "a month of bills and nothing more": rule(y, 0), "their own number for emergencies": pays(y.says)}
    return out | {f"{a} said": said(y, a) for a in ("1a", "1b", "3")}


def scores(worth, move, among=None, prices=PRICES):
    """(paid, price) -> what it gets on average, the share of the best, and the share of families it leaves worse off than keeping it all."""
    move = np.asarray(move, float)
    asked = ~np.isnan(move) if among is None else among & ~np.isnan(move)
    w, out = worth.y.weight * asked, {}
    for paid in PAID:
        for price in prices:
            x = worth(np.nan_to_num(move), paid, price)
            out[paid, price] = (w @ x) / w.sum(), (w @ x) / (w @ worth.best(paid, price)), (w @ (x < -1)) / w.sum()
    return out


def near(worth, move, paid, price, by=50):
    """The share of families that end up within $50 a year of their best."""
    asked = ~np.isnan(move)
    w = worth.y.weight * asked
    return w @ (worth.best(paid, price) - worth(np.nan_to_num(move), paid, price) <= by) / w.sum()


def in_the_talks(y):
    """The families that the savings talk is tried on (what_it_catches.py). The amount was picked without them."""
    those = {(round(f["checking"] + f["savings"]), round(f["owed"]), round(f["food"])) for f in W.read(W.FAMILIES) if f["use"] == "test"}
    return np.array([(round(f["cash"]), round(f["bank_card_owed"]), round(f["food"])) in those for f in y.families])


def shares(worth, among=None, prices=PRICES, what=1, how=rule):
    """The share of the best for each amount to keep, each way of being paid and each price. With what=2, how many end up worse off."""
    return np.array([[v[what] for v in scores(worth, how(worth.y, keep), among, prices).values()] for keep in AMOUNTS])


def on_the_other_half(worth, among, splits=300, seed=11, prices=PRICES):
    """Pick the amount on half of the families, by the average of all the versions, and score it on the other half."""
    y, rng = worth.y, np.random.default_rng(seed)
    versions = [(paid, price) for paid in PAID for price in prices]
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


def print_amounts(worth, how, of):
    print(f"\nAnother amount on top of a month of {of}. The lowest and the highest share of the best over the four ways of being paid, and how many of 100 are worse off:")
    got, worse = (shares(worth, prices=ALL_PRICES, what=k, how=how).reshape(len(AMOUNTS), len(PAID), -1) for k in (1, 2))
    for keep, row, bad in zip(AMOUNTS, got, worse):
        print(f"  ${keep:6,d}: " + " | ".join(f"${price}: {row[:, i].min():.0%} to {row[:, i].max():.0%} ({100 * bad[:, i].min():.0f} to {100 * bad[:, i].max():.0f})" for i, price in enumerate(ALL_PRICES)) + f" | lowest of all {row.min():.0%}, average {row.mean():.0%}")


def main():
    y = S.Years()
    worth, first, move, paid = Worth(y), D.kinds(y)[0], rule(y), "every two weeks"
    of_bills = lambda x: y.share(x / np.maximum(month(y), 1), month(y) > 0)
    print("What has to stay for this month, of a month's bills:", ", ".join(f"paid {p} {of_bills(np.mean([falls(y, d, due) for due in RENT_DAYS], 0)):.0%}" for p, d in PAID.items()))
    print("What has to be there right after a payday:", ", ".join(f"paid {p} {of_bills(needs(y, d)):.0%}" for p, d in PAID.items()))
    print(f"The bills and $5,000 come to ${S.middle(month(y) + KEEP, y.weight, .5):,.0f} in the middle. {y.share(y.says > KEEP):.0%} say they need more than $5,000 for emergencies")
    print(f"The rule pays all of the card for {y.share(move >= y.owed - 1):.0%} of the families, part of it for {y.share((move > 0) & (move < y.owed - 1)):.0%} and nothing for {y.share(move == 0):.0%}")
    print("\nThe share of what the best amount for each family gets, for the four ways of being paid. In brackets how many of 100 families are worse off than keeping it all, and paid every two weeks how many are within $50 a year of their best:")
    rows = {"a month of take-home pay and $2,000": by_pay(y)} | ways(y) | {"a month of bills and $2,000": rule(y, BETTER)}
    for name, m in rows.items():
        s = scores(worth, m, prices=ALL_PRICES)
        print(f"  {name:36s} " + " | ".join(f"${price}: " + ", ".join(f"{s[p, price][1]:.0%} ({100 * s[p, price][2]:.0f})" for p in PAID) + f"; {near(worth, m, paid, price):.0%}" for price in ALL_PRICES))
    print("\nIn dollars a year, paid every two weeks, and the share of the best for the ones who could clear the card and the others:")
    for name, m in rows.items():
        one, two, all_ = (scores(worth, m, k, ALL_PRICES) for k in (first, ~first, None))
        print(f"  {name:36s} " + " | ".join(f"${price}: {all_[paid, price][0]:5.0f}, {one[paid, price][1]:.0%} and {two[paid, price][1]:.0%}" for price in ALL_PRICES))
    for name, m in (("a month of take-home pay and $2,000", by_pay(y)), ("a month of bills and $5,000", rule(y)), ("a month of bills and $2,000", rule(y, BETTER))):
        for a in ("1a", "1b", "3"):
            print(f"  {name} less {a}: " + " | ".join("${:.2f}: {:.0f} ({:.0f} to {:.0f})".format(price, *drawn_again(worth, m, said(y, a), paid, price)) for price in ALL_PRICES))
    for how, of in ((by_pay, "take-home pay"), (rule, "bills")):
        print_amounts(worth, how, of)
    outside = ~in_the_talks(y)
    for prices in (PRICES, ALL_PRICES):
        other = on_the_other_half(worth, outside, prices=prices)
        print(f"  Picked on half of the {outside.sum()} families that aren't in the talks and scored on the other half, with {len(prices)} prices: {other[:, 1:].mean():.0%} on average, and the pick is ${np.percentile(other[:, 0], 5):,.0f} to ${np.percentile(other[:, 0], 95):,.0f}")
    old = Worth(y, after_a_payday=True)
    print("\nThe first count, with what has to be there right after a payday:")
    for name, m in ways(y).items():
        print(f"  {name:36s} " + " | ".join(f"{share:4.0%} ({worse:2.0%})" for _, share, worse in scores(old, m).values()))
    print("\nWith one thing about the made-up years changed, paid every two weeks:")
    for name, setting in OTHER.items():
        w = Worth(z := S.Years(**setting))
        print(f"  {name:60s} " + " || ".join(f"${price}: " + ", ".join(f"${keep:,} {scores(w, rule(z, keep), prices=(price,))[paid, price][1]:.0%}" for keep in (0, 2000, KEEP, 10000)) + " | " + ", ".join(f"{a} {scores(w, said(z, a), prices=(price,))[paid, price][1]:.0%}" for a in ("1a", "1b", "3")) for price in ALL_PRICES))


if __name__ == "__main__":
    main()
