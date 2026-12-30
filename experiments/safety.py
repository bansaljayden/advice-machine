"""How much cash does someone who owes on a card need to keep, and what does
keeping more cost them?

Paying down a card frees up room on it. For a cost that can go on a card, that
room does the same job as cash, unless the card is taken away. So the cash is for
costs a card can't pay, and for losing the card. The real families who owe on a
card and have more than a month's income in the bank go through made-up years of
real unexpected costs, time out of work and lost cards. That shows the interest
they'd save by paying the card down, and how much more often they'd come up short.

NOTES.md (zz) has the rules and where each number comes from. evidence/shocks.py
makes the two data files, and evidence/payments.py counts, from four years of
payment diaries, how often each kind of cost can go on a card.

Run: python experiments/safety.py     (a minute or two, needs numpy)
"""

import csv
import os

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KINDS = ("car", "home", "medical", "phone", "legal", "care", "other")
SIZES = {1: (100, 499), 2: (500, 999), 3: (1000, 1999), 4: (2000, 4999), 5: (5000, 20000), 9: (1000, 1999)}   # 9: doesn't know how much
LOSE = 0.0263          # chance of losing the cards in a quarter
OUT_OF_WORK = 4        # times as likely in a quarter out of work
LOST_INSURED, STUDY_INCOME = 470, 6334   # a month out of work, and a month's income before taxes, in the study
# Of a month's income: while insured, and after. The second isn't in the study: it's the $470 scaled by its 64% and 19%.
WORK = (LOST_INSURED / STUDY_INCOME, LOST_INSURED / STUDY_INCOME * 64 / 19)
WORK_WITH_CUTS = ((LOST_INSURED - 158) / STUDY_INCOME, (LOST_INSURED * 64 / 19 - 158 - 252) / STUDY_INCOME)   # less the spending they cut
# Its 19% and 64%, of all take-home pay: the study's $5,002 a month from work, less payroll tax and an income tax we put at 15%.
WORK_OF_PAY = tuple(x * (1 - 0.0765 - 0.15) * 5002 / STUDY_INCOME for x in (0.19, 0.64))
LOCKS = {"income": lambda f: f["income"] / 12,                 # what has to stay in the bank for ordinary bills
         "bills": lambda f: f["home_and_loans"] + f["food"],
         "none": lambda f: 0.0}
STAYS = {"income": "A month's income before taxes", "bills": "A month of rent, loans and food", "none": "Nothing"}
INSURED_WEEKS = 26     # unemployment insurance lasts six months
STILL_COMES_IN = 0.5   # of the family's income, in the rule as first written
SAVINGS_RATE = 0.004
PAYDAY = 520 / 375     # the usual payday borrower's fees in a year ($520) for each dollar of the loan ($375)
ADVANCE = 0.05 + 0.30  # a cash advance on a card: the fee, and a year at the most common rate
YEARS = 4000
STEPS = 40             # the amounts tried between moving nothing and moving all that can go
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


def for_each_dollar(saved, short, same=0.0):
    """Interest saved for each extra dollar short. With nothing more short there's no number: it's
    above every price if the move saves interest, and below every price if it costs interest.
    same: what to give when the move changes neither."""
    never = np.where(saved > 0, np.inf, np.where(saved < 0, -np.inf, same))
    return np.where(short > 1e-9, saved / np.maximum(short, 1e-9), never)


class Years:
    """The same made-up years for every plan, so plans can be compared.
    top: the most a cost of "$5,000 or higher" can be, one number or one for each kind."""

    def __init__(self, years=YEARS, seed=2026, lose=LOSE, card=None, work=WORK, still=STILL_COMES_IN, top=20000,
                 savings=SAVINGS_RATE, lock="income"):
        rng, self.years, self.savings = np.random.default_rng(seed), years, savings
        self.families = [f for f in FAMILIES if f["cash"] > f["income"] / 12]
        n = len(self.families)
        self.cash_costs, self.card_costs, self.has_card = (np.zeros((n, years)) for _ in range(3))
        donors, workers = {}, {}
        for i in range(len(INCOMES) + 1):
            same = [f for f in FAMILIES if group(f["income"]) == i]
            workers[i] = np.array([f["weeks_out_of_work"] for f in same]), np.array([f["weight"] for f in same])
            for owns in (0, 1):
                rows = [s for s in SHOCKS if (s["income"], s["owns_home"], s["carries_a_balance"]) == (i, owns, 1)]
                donors[i, owns] = np.array([[s[k] for k in KINDS] for s in rows]), np.array([s["weight"] for s in rows])
        low, high = (np.array([SIZES.get(k, (1, 1))[end] for k in range(10)], float) for end in (0, 1))
        tops = np.array([top[k] if isinstance(top, dict) else top for k in KINDS], float)
        chance = np.array([(card or CAN)[k] for k in KINDS])
        for j, f in enumerate(self.families):
            i = group(f["income"])
            kinds, w = donors[i, int(f["owns_home"])]
            drawn = kinds[rng.choice(len(w), years, p=w / w.sum())].astype(int)
            most = np.where(drawn == 5, tops, high[drawn])
            cost = np.where(drawn > 0, low[drawn] * (most / low[drawn]) ** rng.random(drawn.shape), 0)
            can = rng.random(drawn.shape) < chance
            weeks, w = workers[i]
            weeks = weeks[rng.choice(len(w), years, p=w / w.sum())]
            months = weeks * 12 / 52
            if work is None:   # as first written: rent, loans and food that the income still coming in doesn't cover
                coming = still * f["income"] / 12
                lost = f["income"] / 12 - coming   # a month out of work can't cost more than the income it takes away
                bills = min(max(0.0, f["home_and_loans"] - coming), lost)
                in_cash = months * bills
                on_card = months * min(max(0.0, f["food"] - max(0.0, coming - f["home_and_loans"])), lost - bills)
            else:              # the gap between the income lost and the spending cut. Rent and loans need cash
                insured = np.minimum(weeks, INSURED_WEEKS) * 12 / 52
                gap = (insured * work[0] + (months - insured) * work[1]) * f["income"] / 12
                in_cash = np.minimum(gap, months * f["home_and_loans"])
                on_card = gap - in_cash
            self.cash_costs[j] = (cost * ~can).sum(1) + in_cash
            self.card_costs[j] = (cost * can).sum(1) + on_card
            quarters = np.ceil(weeks / 13)
            keeps = (1 - lose) ** (4 - quarters) * (1 - min(1, OUT_OF_WORK * lose)) ** quarters
            self.has_card[j] = rng.random(years) < keeps
        col = lambda k: np.array([f[k] for f in self.families])
        self.weight, self.owed, self.rate, self.income = col("weight"), col("bank_card_owed"), col("rate"), col("income")
        self.limit = col("limit")
        self.cash = col("cash")
        self.locked = np.minimum(self.cash, np.array([LOCKS[lock](f) for f in self.families]))
        self.extra = self.cash - self.locked
        self.room = np.maximum(0, self.limit - self.owed)
        self.says = col("emergency_number")

    def year_by_year(self, move, advance=None, cash=None):
        """Every family moves this much from the bank to the card. Returns, for each family in each year,
        the dollars short, the dollars put on the card, and the cash taken from it.
        advance: a working card also lends cash for costs that need it, up to
        this share of its limit, at ADVANCE for each dollar.
        cash: what's in the bank for all this. Left out, it's the extra cash less what moves."""
        cash = (self.extra - move if cash is None else cash)[:, None]
        room = np.maximum(0, self.limit - self.owed + move)[:, None] * self.has_card   # a family over its limit gets back under it first
        gap = np.maximum(0, self.cash_costs - cash)
        left = np.maximum(0, cash - self.cash_costs)
        on_card = np.minimum(np.maximum(0, self.card_costs - left), room)
        lent = np.zeros_like(gap)
        if advance is not None:
            lent = np.minimum(gap, np.minimum(room - on_card, advance * self.limit[:, None] * self.has_card))
        return gap - lent + np.maximum(0, self.card_costs - left - room), on_card, lent

    def plan(self, move, advance=None, cash=None):
        """The chance of coming up short, the dollars short, and the interest saved, for each family."""
        short, on_card, lent = self.year_by_year(move, advance, cash)
        # what goes on the card is owed for half of the year, on average
        interest = self.rate * (move - on_card.mean(1) / 2) - self.savings * move - ADVANCE * lent.mean(1)
        return (short > 0.5).mean(1), short.mean(1), interest

    def most(self):
        """What can go on the card: all of the extra cash, or less if that clears the card."""
        return np.minimum(self.owed, self.extra)

    def price(self, advance=None):
        """Interest saved for each extra dollar short, if they move all that can go on the card
        and not nothing. NaN for a family with nothing to move."""
        a, b = self.plan(np.zeros_like(self.extra), advance), self.plan(self.most(), advance)
        return np.where(self.most() > 0, for_each_dollar(b[2] - a[2], b[1] - a[1]), np.nan), a, b

    def cost(self, keep, hurts, advance=None):
        """Dollars a year a family loses by keeping this much extra cash:
        interest it could have saved, and being short, at this price a dollar."""
        move = np.minimum(self.owed, np.maximum(0, self.extra - keep))
        _, short, interest = self.plan(move, advance)
        return hurts * short - interest

    def share(self, x, among=None):
        w = self.weight if among is None else np.where(among, self.weight, 0)
        return float((w * x).sum() / w.sum())


def above(y, price, level, among=None):
    """The share whose cash costs more than this for each dollar short, of the families with something to move."""
    has = ~np.isnan(price) if among is None else ~np.isnan(price) & among
    return y.share(np.nan_to_num(price) > level, has)


def what_stays_would_cover(y, move):
    """Of the years these families come up short, the share in which the cash that had to stay in the bank is at least the gap."""
    short = y.year_by_year(move)[0]
    w = y.weight[:, None] * (short > 0.5)
    return float((w * (short <= y.locked[:, None])).sum() / w.sum())


def middle_price(y, advance=None, q=0.5):
    """The price for the family in the middle: of the ones who could clear the card, and of the ones who'd use all of the cash.
    It's the interest the cash costs for each dollar short it saves them from, so it's also what a dollar short
    has to cost a family before the cash is worth keeping. q=0.25 gives the family a quarter of the way up."""
    return middle_of(y, y.price(advance)[0], q)


def middle_of(y, x, q=0.5):
    """The family in the middle: of the ones who could clear the card, and of the ones who'd use all of the cash."""
    clears, has = y.owed < y.extra, ~np.isnan(x)
    return tuple(float(middle(x[m & has], y.weight[m & has], q)) for m in (clears, ~clears))


def part_or_all(y, advance=None, steps=STEPS):
    """The price sets moving all that can go against moving nothing, and moving part can beat both.
    For each family, of this many evenly spaced amounts: what a dollar short has to cost before moving
    it all stops being the best, and what it has to cost before keeping it all becomes the best."""
    plans = [y.plan(share * y.most(), advance) for share in np.linspace(0, 1, steps)]
    short, saved = (np.array([p[i] for p in plans]) for i in (1, 2))
    below = for_each_dollar(saved[-1] - saved[:-1], short[-1] - short[:-1], np.inf).min(0)   # an amount that does exactly the same is no rival
    above = for_each_dollar(saved[1:] - saved[0], short[1:] - short[0], -np.inf).max(0)
    return np.where(y.most() > 0, below, np.nan), np.where(y.most() > 0, above, np.nan)


def dollars_what_stays_would_cover(y, among=None):
    """Of the extra dollars short from moving what can go on the card, the share in years when the cash that had to stay in the bank is at least the gap."""
    before, after = y.year_by_year(np.zeros_like(y.extra))[0], y.year_by_year(y.most())[0]
    w = (y.weight if among is None else np.where(among, y.weight, 0))[:, None] * (after - before)
    return float((w * ((after > 0.5) & (after <= y.locked[:, None]))).sum() / w.sum())


def other_draws(seeds=(1, 2, 3, 4, 5)):
    """Other draws of the made-up years: the two middle prices, and the price a quarter of the ones who could clear the card are above."""
    return [(*middle_price(y), middle_price(y, q=0.75)[0]) for y in (Years(seed=seed) for seed in seeds)]


def middle_drawn_again(y, draws=2000, seed=3, q=0.5):
    """The two middle prices with the families drawn again, with replacement and with their weights: the middle 95% of each.
    q=0.75 gives the price a quarter of each kind are above. It isn't the survey's own margin of error."""
    rng = np.random.default_rng(seed)
    price, clears, w = y.price()[0], y.owed < y.extra, y.weight
    has, found = ~np.isnan(price), ([], [])
    for pick in rng.integers(0, len(w), (draws, len(w))):
        for kind, out in zip((clears, ~clears), found):
            m = (kind & has)[pick]
            out.append(middle(price[pick][m], w[pick][m], q))
    return tuple(tuple(float(x) for x in np.quantile(out, (0.025, 0.975))) for out in found)


def middle(x, w, q=0.5):
    order = np.argsort(x)
    return float(x[order][np.searchsorted(np.cumsum(w[order]), q * w.sum())])


def drawn_again(flag, w, draws=2000, seed=3):
    """The share with the families drawn again, with replacement: the middle 95%."""
    rng = np.random.default_rng(seed)
    pick = rng.integers(0, len(w), (draws, len(w)))
    return np.quantile((w[pick] * flag[pick]).sum(1) / w[pick].sum(1), (0.025, 0.975))


RULES = {
    "Keep all of it": lambda y: np.full_like(y.extra, 1e9),
    "Keep what they say they need": lambda y: y.says,
    "Keep what they say they need, as the whole amount in the bank": lambda y: np.maximum(0, y.says - y.locked),
    "Keep three months of income": lambda y: 3 * y.income / 12,
    "Keep one month of income": lambda y: y.income / 12,
    "Keep $5,000": lambda y: np.full_like(y.extra, 5000),
    "Keep $2,000": lambda y: np.full_like(y.extra, 2000),
    "Keep $1,000": lambda y: np.full_like(y.extra, 1000),
    "Keep nothing extra": lambda y: np.zeros_like(y.extra),
}
KEEP = (0, 250, 500, 1000, 1500, 2000, 3000, 4000, 5000, 7500, 10000, 15000, 20000, 30000, 1e9)
PRICES = (PAYDAY, 5, 10)


def best(y, hurts, advance=None):
    """Every family's cost at each amount in KEEP, the best amount for each family on its own, and its cost."""
    table = np.array([y.cost(np.full_like(y.extra, k), hurts, advance) for k in KEEP])
    return table, np.array(KEEP)[table.argmin(0)], table.min(0)


def what_is_best(y, hurts=PAYDAY, advance=None):
    """For the families who could clear the card and have cash left, and for the ones who'd use
    all of it: the shares who do best, on our list of amounts, moving nothing, part, or all that can go."""
    keep = best(y, hurts, advance)[1]
    move, out = np.minimum(y.owed, np.maximum(0, y.extra - keep)), {}
    for name, m in (("clears", y.owed < y.extra), ("uses all", y.owed >= y.extra)):
        has = m & (y.most() > 0)
        nothing, everything = y.share(move < 0.5, has), y.share(move >= np.maximum(y.most() - 0.5, 0.5), has)
        out[name] = nothing, 1 - nothing - everything, everything
    return out


def one_amount(y, hurts, advance=None):
    """The single amount that's best for everyone together."""
    table = best(y, hurts, advance)[0]
    return KEEP[int(np.argmin([y.share(row) for row in table]))]


BANDS = ((0, 1000), (1000, 2000), (2000, 5000), (5000, 10000), (10000, 20000), (20000, 50000))


def by_the_thousand(y, advance=None):
    """What each slice of extra cash costs to keep, for the families who have it
    and could put it on the card: interest a year for each $1,000, the dollars
    short it saves them from, and the price. These are averages; the last number
    is how many of the families have a price of their own below a payday loan's."""
    rows = []
    for low, high in BANDS:
        has = (y.extra >= high) & (y.extra - low <= y.owed)   # the whole slice could go on the card
        if has.sum() < 20:
            continue
        less, more = (np.minimum(y.owed, np.maximum(0, y.extra - k)) for k in (low, high))
        a, b = y.plan(less, advance), y.plan(more, advance)
        w, size = np.where(has, y.weight, 0), (high - low) / 1000
        interest, short = ((w * x).sum() / w.sum() / size for x in (a[2] - b[2], a[1] - b[1]))
        own = (a[2] - b[2]) / np.maximum(a[1] - b[1], 1e-9)
        rows.append((low, high, int(has.sum()), interest, short, interest / short, int((own[has] < PAYDAY).sum())))
    return rows


def thirds(x, train):
    """Low, middle or high, with the cutoffs taken from the learning half."""
    return np.searchsorted(np.quantile(x[train], (1 / 3, 2 / 3)), x, side="right")


QUESTIONS = {
    "How much room is left on the card?": lambda y, train: np.searchsorted((2000, 10000), y.room, side="right"),
    "Do you own your home?": lambda y, train: np.array([int(f["owns_home"]) for f in y.families]),
    "What do you make in a year?": lambda y, train: np.array([group(f["income"]) for f in y.families]),
    "What are your rent and loan payments?": lambda y, train: thirds(np.array([f["home_and_loans"] for f in y.families]), train),
    "What's your card's rate?": lambda y, train: thirds(y.rate, train),
    "How much do you want to keep?": lambda y, train: thirds(y.says, train),
    "How much do you owe?": lambda y, train: thirds(y.owed, train),
}
NO_QUESTION = "One amount for everyone"


def groupings(y, train):
    """The families sorted by the answer to each question, and to each pair of questions."""
    answers = {q: ask(y, train) for q, ask in QUESTIONS.items()}
    names = list(answers)
    return {NO_QUESTION: np.zeros(len(y.families), int), **answers,
            **{(a, b): answers[a] * 10 + answers[b] for i, a in enumerate(names) for b in names[i + 1:]}}


def amount_for_each(y, question, hurts=PAYDAY):
    """The best amount for each answer to a question, learned from all of the families."""
    table, everyone = best(y, hurts)[0], np.ones(len(y.families), bool)
    groups = QUESTIONS[question](y, everyone)
    amount = learn([table], groups, y.weight, everyone)
    return {int(g): KEEP[int(amount[groups == g][0])] for g in np.unique(groups)}


def halves(n, splits=40, seed=7):
    rng = np.random.default_rng(seed)
    return [rng.permutation(n) < n // 2 for _ in range(splits)]


def learn(tables, groups, w, train):
    """For each family, the amount that loses least for its group on the training half."""
    total = sum(tables)
    whole = int(np.argmin((total[:, train] * w[train]).sum(1)))
    pick = {}
    for g in np.unique(groups):
        m = train & (groups == g)
        pick[g] = int(np.argmin((total[:, m] * w[m]).sum(1))) if m.sum() >= 15 else whole
    return np.array([pick[g] for g in groups])


def lost(table, floor, amount, w, m):
    got = table[amount, np.arange(len(amount))]
    return float(((got - floor)[m] * w[m]).sum() / w[m].sum())


def questions(y, hurts):
    """The amount to keep is learned from half of the families and used on the
    other half. Returns each question's loss on the other half, and the loss
    when the question (or pair) is the one that did best on the learning half."""
    table, _, floor = best(y, hurts)
    w, seen, one, two = y.weight, {}, [], []
    for train in halves(len(w)):
        score = {}
        for q, groups in groupings(y, train).items():
            amount = learn([table], groups, w, train)
            score[q] = lost(table, floor, amount, w, train), lost(table, floor, amount, w, ~train)
            seen.setdefault(q, []).append(score[q][1])
        one.append(score[min((q for q in QUESTIONS), key=lambda q: score[q][0])][1])
        two.append(score[min((q for q in score if isinstance(q, tuple)), key=lambda q: score[q][0])][1])
    return {q: float(np.mean(v)) for q, v in seen.items()}, float(np.mean(one)), float(np.mean(two))


def not_knowing(y):
    """If a third of the people are at each price, and the adviser can't tell
    who: the loss on the other half with one amount for everyone, with the
    account question that did best on the learning half, and with one amount for
    each price. The last one is what it's worth to know what being short costs a person."""
    found = [best(y, h) for h in PRICES]
    tables, w = [t for t, _, _ in found], y.weight
    both = lambda amount, m: float(np.mean([lost(t, floor, amount, w, m) for t, _, floor in found]))
    blind, asked, knows = [], [], []
    for train in halves(len(w)):
        tries = groupings(y, train)
        amounts = {q: learn(tables, tries[q], w, train) for q in (NO_QUESTION, *QUESTIONS)}
        blind.append(both(amounts[NO_QUESTION], ~train))
        asked.append(both(amounts[min(QUESTIONS, key=lambda q: both(amounts[q], train))], ~train))
        knows.append(float(np.mean([lost(t, floor, learn([t], tries[NO_QUESTION], w, train), w, ~train) for t, _, floor in found])))
    return float(np.mean(blind)), float(np.mean(asked)), float(np.mean(knows))


SETTINGS = {"Only costs like the ones people did pay by card": dict(card=PAID),
            "Home repairs, care and other costs always need cash": dict(card=FIRST),
            "Nothing can go on a card": dict(card=dict.fromkeys(KINDS, 0.0)),
            "Home repairs can always go on a card": dict(card={**CAN, "home": 1.0}),
            "Cards are lost twice as often": dict(lose=2 * LOSE),
            "Only a month of rent, loans and food has to stay in the bank": dict(lock="bills"),
            "Nothing has to stay in the bank": dict(lock="none"),
            "Nobody gets unemployment insurance": dict(work=(WORK[1], WORK[1])),
            "Out of work, less the spending the study saw them cut": dict(work=WORK_WITH_CUTS),
            "Out of work, with the study's percentages of all take-home pay": dict(work=WORK_OF_PAY),
            "Out of work as first written: only rent, loans and food beyond half of the income": dict(work=None),
            "Big costs go up to $50,000": dict(top=50000),
            "Savings earn 2%": dict(savings=0.02),
            "Savings earn 4%": dict(savings=0.04)}
ADVANCES = {"A working card also lends cash, up to all of its unused room": 1.0,
            "A working card also lends cash, up to 30% of its limit": 0.3}
LENDS = {"none": None, "up to 30% of its limit": 0.3, "all of its unused room": 1.0}   # cash from a working card


def other_settings():
    """The model under each of the other settings, one change at a time."""
    return {name: Years(**setting) for name, setting in SETTINGS.items()}


def their_numbers(y, i, keep=None):
    """What the adviser can show one family: what the cash costs, and what it buys.
    keep: how much of the extra cash stays. Left out, everything that can go on the card moves."""
    move = y.most() if keep is None else np.minimum(y.owed, np.maximum(0, y.extra - keep))
    before, after = y.plan(np.zeros_like(y.extra)), y.plan(move)
    then = "and the card is paid off" if move[i] >= y.owed[i] - 0.5 else f"and you'd still owe ${y.owed[i] - move[i]:,.0f}"
    return (f"You have ${y.extra[i]:,.0f} more than a month's income in the bank, and you owe ${y.owed[i]:,.0f} at {y.rate[i]:.0%}. "
            f"If you put ${move[i]:,.0f} on the card, you still have ${y.extra[i] - move[i]:,.0f} of it, {then}. That saves you about "
            f"${after[2][i] - before[2][i]:,.0f} a year. By our count, the chance that a bad year leaves you short goes from "
            f"{before[0][i]:.0%} to {after[0][i]:.0%}. Would you keep the cash or move it?")


def example(y):
    """A family near the middle by extra cash."""
    return their_numbers(y, int(np.argsort(y.extra)[len(y.extra) // 2]))


def main():
    y = Years()
    price, now, then = y.price()
    w, clears = y.weight, y.owed < y.extra
    print(f"{len(y.families)} families have cash beyond a month's income ({w.sum() / sum(f['weight'] for f in FAMILIES):.0%} of those who owe). "
          f"The middle one has ${middle(y.extra, w):,.0f} extra, owes ${middle(y.owed, w):,.0f} and has ${middle(y.room, w):,.0f} left on the card.")
    print(f"{int(clears.sum())} could clear the card and have cash left ({y.share(clears):.0%}); {int((~clears).sum())} would use all of it.")
    print(f"Moving what can go on the card saves ${middle(then[2] - now[2], w):,.0f} a year in the middle, ${y.share(then[2] - now[2]):,.0f} on average. "
          f"The card is lost in {1 - y.has_card.mean():.0%} of the years.")
    low, high = drawn_again(price > PAYDAY, w)
    print(f"Price above $1.39: {above(y, price, PAYDAY):.0%} ({low:.0%} to {high:.0%} with the families drawn again); above $5: {above(y, price, 5):.0%}; above $10: {above(y, price, 10):.0%}")
    for name, m in (("Could clear the card", clears), ("Would use all of it", ~clears)):
        print(f"  {name}: above $1.39 {above(y, price, PAYDAY, m):.0%}; chance of being short {y.share(now[0], m):.1%} to {y.share(then[0], m):.1%}; "
              f"middle change {100 * middle((then[0] - now[0])[m], w[m]):.1f} points")
    print("\n| Has to stay in the bank | Could clear the card: families | Cash costs more than $1.39 | Best to move nothing / part / all | "
          "Would use all of it: families | Cash costs more than $1.39 | Best to move nothing / part / all |\n|---|---:|---:|---:|---:|---:|---:|")
    versions = {lock: y if lock == "income" else Years(lock=lock) for lock in LOCKS}
    for lock, z in versions.items():
        p, m, top = z.price()[0], z.owed < z.extra, what_is_best(z)
        print(f"| {STAYS[lock]} | {int(m.sum())} | {above(z, p, PAYDAY, m):.0%} | " + " / ".join(f"{x:.0%}" for x in top["clears"]) + f" | {int((~m & (z.most() > 0)).sum())} | "
              f"{above(z, p, PAYDAY, ~m):.0%} | " + " / ".join(f"{x:.0%}" for x in top["uses all"]) + " |")
    print("\n| Has to stay in the bank | Cash from the card | Price in the middle: could clear the card | Would use all of it |\n|---|---|---:|---:|")
    for lock, z in versions.items():
        for lends, advance in LENDS.items():
            print(f"| {STAYS[lock]} | {lends} | " + " | ".join(f"${x:.2f}" for x in middle_price(z, advance)) + " |")
    (low, lower), (high, higher) = middle_price(y, q=0.25), middle_price(y, q=0.75)
    print(f"A quarter of the ones who could clear the card have a price below ${low:.2f} and a quarter above ${high:.2f}. For the rest it's ${lower:.2f} and ${higher:.2f}.")
    print(f"At ${ADVANCE:.2f} for each dollar short, what a cash advance costs, the price is above it for {above(y, price, ADVANCE, clears):.0%} of the ones "
          f"who could clear and {above(y, price, ADVANCE, ~clears):.0%} of the rest, and the best single amount is ${one_amount(y, ADVANCE):,.0f}.")
    cheap = what_is_best(y, ADVANCE)
    print(f"At ${ADVANCE:.2f}, moving all that can go is the best amount on our list for {cheap['clears'][2]:.0%} of the ones who could clear and {cheap['uses all'][2]:.0%} of the rest.")
    (all_1, all_2), (keep_1, keep_2) = (middle_of(y, x) for x in part_or_all(y))
    print(f"Of {STEPS} amounts from nothing to all that can go: for the middle family that could clear the card, moving it all is the best only below ${all_1:.2f} "
          f"and keeping it all only above ${keep_1:.2f}. For the rest it's ${all_2:.2f} and ${keep_2:.2f}.")
    print("Five other draws of the made-up years. The two middle prices, and the price a quarter of the ones who could clear are above: "
          + "; ".join(f"${a:.2f}, ${b:.2f}, ${c:.2f}" for a, b, c in other_draws()))
    print("The families drawn again, the middle 95% of the two middle prices: " + " and ".join(f"${a:.2f} to ${b:.2f}" for a, b in middle_drawn_again(y)))
    print("And of the price a quarter of the ones who could clear the card are above: ${:.2f} to ${:.2f}".format(*middle_drawn_again(y, q=0.75)[0]))
    nothing = np.zeros_like(y.extra)
    print(f"A short year, all of the families: {y.share(now[0]):.1%} if they move nothing and {y.share(then[0]):.1%} if they move what can go on the card. "
          f"The month's income that stays in the bank would have covered {what_stays_would_cover(y, nothing):.0%} and {what_stays_would_cover(y, y.most()):.0%} of those years.")
    print(f"Of the extra dollars short from moving what can go, {dollars_what_stays_would_cover(y):.0%} fall in years the month's income would have covered: "
          f"{dollars_what_stays_would_cover(y, clears):.0%} for the ones who could clear and {dollars_what_stays_would_cover(y, ~clears):.0%} for the rest.")
    print("\n| If... | Price above $1.39 | Above $10 | The best single amount at $1.39 |\n|---|---:|---:|---:|")
    others = other_settings()
    for name, z in others.items():
        p = z.price()[0]
        print(f"| {name} | {above(z, p, PAYDAY):.0%} | {above(z, p, 10):.0%} | ${one_amount(z, PAYDAY):,.0f} |")
    for name, advance in ADVANCES.items():
        p = y.price(advance)[0]
        print(f"| {name} | {above(y, p, PAYDAY):.0%} | {above(y, p, 10):.0%} | ${one_amount(y, PAYDAY, advance):,.0f} |")
    print("\n| If... | Price in the middle: could clear the card | Would use all of it |\n|---|---:|---:|")
    for name, z in others.items():
        print(f"| {name} | " + " | ".join(f"${x:.2f}" for x in middle_price(z)) + " |")
    every = {(name, lends): middle_price(z, advance) for name, z in {"": y, **others}.items() for lends, advance in LENDS.items()}
    kept = [v for (name, _), v in every.items() if "lock" not in SETTINGS.get(name, {})]
    for label, some in ((f"all {len(every)} versions", list(every.values())), (f"the {len(kept)} that keep a month's income back", kept)):
        print(f"Over {label}, the two middle prices run from " + " and from ".join(f"${min(v[i] for v in some):.2f} to ${max(v[i] for v in some):.2f}" for i in (0, 1)) + ".")
    floor = {h: best(y, h) for h in PRICES}
    print("\n| A year's cost against the best amount for each family | $1.39 | $5 | $10 |\n|---|---:|---:|---:|")
    for name, rule in RULES.items():
        print(f"| {name} | " + " | ".join(f"${y.share(y.cost(rule(y), h) - floor[h][2]):,.0f}" for h in PRICES) + " |")
    print("Best single amount: " + ", ".join(f"${one_amount(y, h):,.0f} at ${h:.2f}" for h in PRICES))
    for name, advance in ((None, None), *ADVANCES.items()):
        print(f"\n| Extra cash{', ' + name[0].lower() + name[1:] if name else ''} | Interest a year for each $1,000 kept | Dollars short it saves them from | Price of $1, on average | Families with a price of their own below $1.39 |\n|---|---:|---:|---:|---:|")
        for low, high, n, interest, short, tag, below in by_the_thousand(y, advance):
            print(f"| ${low:,} to ${high:,} ({n} families) | ${interest:,.0f} | ${short:,.0f} | ${tag:.2f} | {below} |")
    print("\n| Lost a year against the best amount for each family | $1.39 | $5 | $10 |\n|---|---:|---:|---:|")
    found = {h: questions(y, h) for h in PRICES}
    for q in sorted((q for q in found[PAYDAY][0] if isinstance(q, str)), key=found[PAYDAY][0].get):
        print(f"| {q} | " + " | ".join(f"${found[h][0][q]:,.0f}" for h in PRICES) + " |")
    print("| The question that did best on the learning half | " + " | ".join(f"${found[h][1]:,.0f}" for h in PRICES) + " |")
    print("| The pair of questions that did best on the learning half | " + " | ".join(f"${found[h][2]:,.0f}" for h in PRICES) + " |")
    print("The best amount for each answer: " + "; ".join(f"{q} " + ", ".join(f"${a:,.0f}" for a in amount_for_each(y, q).values())
                                                          for q in ("Do you own your home?", "What's your card's rate?", "How much room is left on the card?")))
    blind, asked, knows = not_knowing(y)
    print(f"A third at each price: one amount for everyone loses ${blind:,.0f} a year, the best account question ${asked:,.0f}, and knowing the price ${knows:,.0f}.")
    print(example(y))


if __name__ == "__main__":
    main()
