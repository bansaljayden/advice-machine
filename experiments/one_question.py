"""One yes-or-no question about coming up short: what is it worth, and who should be asked?

If a family would use all of its extra cash, paying the card down is right or wrong for
them depending on what a dollar short costs them. Studies of people who lost their work put
that anywhere from 10 cents to $1.13. So the adviser asks. Would they take the money now, and
pay back this much more once things are back to normal? The number is the family's own
break-even, so yes means keep the cash and no means pay the card.

NOTES.md (nnn) has the rules and where each number comes from.

Run: python experiments/one_question.py     (a few minutes, needs numpy)
"""

import numpy as np

import in_dollars as D
import safety as S
import short_prices as P

# What a dollar is worth to someone out of work, over what it's worth when they work, less the dollar.
STUDIES = {"US, the drop in food spending after losing work": (0.098, 0.204, 0.319),
           "US, the drop in food spending the year before": (0.29, 0.58, 0.87),
           "US, a husband or wife starting work": (0.31, 0.62, 0.94),
           "Sweden, the drop in spending after losing work": (0.13, 0.51),
           "Sweden, how much of extra money gets spent": (0.59,),
           "Sweden, who buys extra insurance": (1.13,)}
PEOPLE = (0.0, 0.80, 1.33, 1.73, 2.03)        # the last study's spread between people, a tenth of the way up to nine tenths
MODELS = 0.25                                 # the assistants' price for cutting back
RISK = (2.04, 3.02, 4.52, 6.74, 10.11)        # how fast each further cut hurts more: the spread in a survey of older savers
MONTHS = (1, 3, 12)                           # how long a cut can be spread over
CAN_CUT = 158 / 0.06 / S.STUDY_INCOME         # spending in the study of 182,000 households, for each dollar of income before taxes
WRONG = (0.1, 0.2, 0.3)
EFFORT, LEAVE = 2.5, 0.15                     # talk.py's hardest questions: worth $2.50 a year of someone's patience, and 15% leave


def belief():
    """The prices the adviser holds possible, and how likely each is: every study method counts the same."""
    prices = np.array([p for values in STUDIES.values() for p in values])
    chance = np.array([1 / len(STUDIES) / len(values) for values in STUDIES.values() for _ in values])
    order = np.argsort(prices, kind="stable")
    return prices[order], chance[order]


def between_people():
    return np.array(PEOPLE), np.full(len(PEOPLE), 1 / len(PEOPLE))


def cost(saved, short, price):
    """Dollars a year, for each amount and family, when a dollar short costs this much."""
    return price * short - saved


def lost(saved, short, amount, price):
    """What each family loses against its own best amount."""
    c = cost(saved, short, price)
    return c[amount, np.arange(c.shape[1])] - c.min(0)


def go_by(saved, short, price):
    """Each family's best amount at a price. The cost is a straight line in the price, so an adviser who
    isn't sure of the price goes by its average."""
    return cost(saved, short, price).argmin(0)


def on_average(saved, short, amount, prices, chance):
    return sum(c * lost(saved, short, amount, p) for p, c in zip(prices, chance))


def break_even(saved, short):
    """What a dollar short has to cost before keeping it all beats moving it all."""
    return S.for_each_dollar(saved[-1] - saved[0], short[-1] - short[0])


def after_answer(prices, chance, at, wrong=0.0):
    """For each family asked at its own number: the chance of each price with a yes (it costs more than that),
    and with a no. Rows are prices."""
    more = prices[:, None] > at
    yes = chance[:, None] * np.where(more, 1 - wrong, wrong)
    return yes, chance[:, None] - yes


def asked(saved, short, prices, chance, at, wrong=0.0, trusts=False):
    """What each family loses on average when it's asked at its own number. wrong: the chance of the other answer.
    trusts: the adviser doesn't know that answers can be wrong."""
    n = np.arange(saved.shape[1])
    total = np.zeros(saved.shape[1])
    for real, believed in zip(after_answer(prices, chance, at, wrong), after_answer(prices, chance, at, 0.0 if trusts else wrong)):
        likely = believed.sum(0)
        mean = np.where(likely > 0, (believed * prices[:, None]).sum(0) / np.where(likely > 0, likely, 1), (prices * chance).sum())
        amount = go_by(saved, short, mean)
        for p, c in zip(prices, real):
            total += c * lost(saved, short, amount, p)[n]
    return total


def best_number(saved, short, prices, chance):
    """The least a family can lose with one yes-or-no question about the price, whatever number is in it."""
    return np.min([asked(saved, short, prices, chance, np.full(saved.shape[1], t)) for t in (prices[1:] + prices[:-1]) / 2], axis=0)


def worst(saved, short, low, high):
    """The least that the worst case can be, when the price is anywhere from low to high. A family's loss is
    curved upward in the price, so the worst case is at one of the ends."""
    ends = [cost(saved, short, p) - cost(saved, short, p).min(0) for p in (low, high)]
    return np.maximum(*ends).min(0)


def worst_if_asked(saved, short, low, high, at):
    at = np.clip(at, low, high)
    return np.maximum(worst(saved, short, low, at), worst(saved, short, at, high))


def cutting(gap, can_cut, risk, most=S.PAYDAY):
    """Dollars lost by covering a gap out of spending, over the dollars themselves. Each further dollar cut hurts more.
    Once one hurts more than a payday loan costs, the rest is borrowed."""
    cut = np.minimum(gap, can_cut * (1 - (1 + most) ** (-1 / risk)))
    return can_cut * (1 - (1 - cut / can_cut) ** (1 - risk)) / (1 - risk) - cut + most * (gap - cut)


def middle_gap(y):
    """The gap in the question: the middle one of the years that come up short with all of it on the card, to the nearest $100."""
    gaps = y.year_by_year(y.most())[0]
    return np.array([max(100.0, round(float(np.median(g[g > 0.5])), -2)) if (g > 0.5).any() else np.nan for g in gaps])


def when_cutting_hurts_more(y, saved, steps=S.STEPS):
    """A check with a price that isn't flat. For each kind of person (how fast a cut hurts more, and how long it can be
    spread over): each amount's cost to each family, and what a dollar of the gap in the question costs them."""
    gap, out = middle_gap(y), {}
    amounts = [y.year_by_year(share * y.most())[0] for share in np.linspace(0, 1, steps)]
    for risk in RISK:
        for months in MONTHS:
            can_cut = months * CAN_CUT * y.income / 12
            hurts = np.array([cutting(short, can_cut[:, None], risk).mean(1) for short in amounts])
            out[risk, months] = hurts - saved, cutting(np.nan_to_num(gap, nan=100.0), can_cut, risk) / np.nan_to_num(gap, nan=100.0)
    return out


def sorted_by_answer(costs, price, at):
    """The check, scored. costs: kind of person by amount by family. price: what a dollar of the gap in the question costs each kind
    of person, by family. The adviser holds every kind equally likely, and goes by the average of the ones the answer leaves.
    Returns what each family loses without the question and with it, against knowing the kind of person."""
    n, least = np.arange(costs.shape[2]), costs.min(1)
    pick = lambda keep: np.where(keep.any(0), (costs * keep[:, None]).sum(0), costs.sum(0)).argmin(0)
    loses = lambda amount, keep: ((costs[:, amount, n] - least) * keep).sum(0) / len(costs)
    everyone, yes = np.ones(price.shape, bool), price > at
    return loses(pick(everyone), everyone), loses(pick(yes), yes) + loses(pick(~yes), ~yes)


def top_quarter(y, x, among):
    """The share of the total that goes to the quarter of the families who get the most."""
    order = np.argsort(-x[among], kind="stable")
    w, x = y.weight[among][order], x[among][order]
    before = np.cumsum(w) - w
    part = np.clip(w.sum() / 4 - before, 0, w)
    return float((part * x).sum() / (w * x).sum())


def results(y, saved, short):
    """Everything the predictions need, for each family."""
    at = break_even(saved, short)
    out = {"at": at}
    for name, (prices, chance) in (("studies", belief()), ("people", between_people())):
        r = out[name] = {"mean": float((prices * chance).sum())}
        r["without"] = on_average(saved, short, go_by(saved, short, r["mean"]), prices, chance)
        r["asked"] = asked(saved, short, prices, chance, at)
        r["best number"] = best_number(saved, short, prices, chance)
        r["wrong"] = {w: asked(saved, short, prices, chance, at, w) for w in WRONG}
        r["trusts"] = asked(saved, short, prices, chance, at, WRONG[1], trusts=True)
        r["keeps it all"] = on_average(saved, short, np.zeros(len(at), int), prices, chance)
        r["models"] = on_average(saved, short, go_by(saved, short, MODELS), prices, chance)
        r["before"] = r["without"] - (1 - LEAVE) * r["asked"] - LEAVE * r["keeps it all"] - EFFORT
        r["after"] = (1 - LEAVE) * (r["without"] - r["asked"]) - EFFORT
    low, high = belief()[0][[0, -1]]
    out["worst"], out["worst if asked"] = worst(saved, short, low, high), worst_if_asked(saved, short, low, high, at)
    curved = when_cutting_hurts_more(y, saved, len(saved))
    out["curved"] = sorted_by_answer(np.array([c for c, _ in curved.values()]), np.array([p for _, p in curved.values()]), at)
    out["curved prices"] = {k: p for k, (_, p) in curved.items()}
    return out


def predictions(y, r):
    first, second = D.kinds(y)
    s, p = r["studies"], r["people"]
    worth = s["without"] - s["asked"]
    on = lambda x, kind=second: y.share(x, kind)
    lone, both = r["curved"]
    return [("1. first kind: worth under $10 a year on average", on(worth, first), on(worth, first) < 10),
            ("2. second kind: worth at least $25 a year on average", on(worth), on(worth) >= 25),
            ("3. second kind: at least 80% of what the best number gets", on(worth) / on(s["without"] - s["best number"]), on(worth) >= 0.8 * on(s["without"] - s["best number"])),
            ("4. second kind: at least half of what knowing the price is worth", on(worth) / on(s["without"]), on(worth) >= 0.5 * on(s["without"])),
            ("5. second kind: 1 answer in 5 wrong, still a third of its worth", on(s["without"] - s["wrong"][0.2]) / on(worth), on(s["without"] - s["wrong"][0.2]) >= on(worth) / 3),
            ("6. second kind: a quarter of the families get more than half of it", top_quarter(y, worth, second), top_quarter(y, worth, second) > 0.5),
            ("7. second kind: the least worst case falls by more than half", 1 - on(r["worst if asked"]) / on(r["worst"]), on(r["worst if asked"]) < 0.5 * on(r["worst"])),
            ("8. second kind, price that isn't flat: at least half of what knowing the person is worth", 1 - on(both) / on(lone), on(lone - both) >= 0.5 * on(lone)),
            ("9. second kind, spread between people: worth at least twice as much as with the spread between studies", on(p["without"] - p["asked"]) / on(worth), on(p["without"] - p["asked"]) >= 2 * on(worth)),
            ("10. second kind: before the advice it does harm, after the advice it's worth at least $15", (on(s["before"]), on(s["after"])), on(s["before"]) < 0 and on(s["after"]) >= 15)]


def main():
    y = S.Years()
    saved, parts = P.amounts(y)
    r = results(y, saved, parts.sum(1))
    usd = lambda x: f"${x:,.2f}"
    kinds = D.kinds(y)
    both = lambda x: " | ".join(f"{usd(y.share(x, k))}, middle {usd(D.middle(y, x, k))}" for k in kinds)
    print("Dollars a year lost against knowing the price:", " | ".join(P.KINDS))
    print("  the family's own number, a dollar short:", both(r["at"]))
    for name, what in (("studies", "the spread between studies"), ("people", "the last study's spread between people")):
        b = r[name]
        print(f"\nBelief: {what}, average ${b['mean']:.2f}")
        for label, x in (("no question", b["without"]), ("goes by the assistants' $0.25", b["models"]), ("asked", b["asked"]), ("asked, the best number", b["best number"]),
                         *((f"asked, {w:.0%} of the answers wrong", x) for w, x in b["wrong"].items()), ("asked, 20% wrong and nobody knows", b["trusts"]), ("keeps it all", b["keeps it all"])):
            print(f"  {label}: {both(x)}")
        worth = b["without"] - b["asked"]
        print(f"  worth of the question: {both(worth)}; worth over ${EFFORT:.2f} to", " | ".join(f"{y.share(worth > EFFORT, k):.0%}" for k in kinds))
        print(f"  less patience and people who leave: before the advice {both(b['before'])}; after it {both(b['after'])}")
    print("\nNo belief at all, prices from $0.10 to $1.13. The least the worst case can be:", both(r["worst"]), "\n  if asked:", both(r["worst if asked"]))
    print("\nA price that isn't flat. No question:", both(r["curved"][0]), "\n  if asked:", both(r["curved"][1]))
    for (risk, months), price in r["curved prices"].items():
        print(f"  {risk} over {months} months: a dollar of the usual gap costs", both(price))
    print()
    for text, got, held in predictions(y, r):
        got = ", ".join(f"{g:,.2f}" for g in got) if isinstance(got, tuple) else f"{got:,.2f}"
        print(f"{'held ' if held else 'WRONG'}  {text}: {got}")


if __name__ == "__main__":
    main()
