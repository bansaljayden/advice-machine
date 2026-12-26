"""Step 3: common credit card mistakes, and what the right advice is worth.

Rows are ten kinds of cardholders. One pays in full and on time. Each of the
others makes one common mistake. Columns are pieces of advice. Each cell is
how many dollars a year that person loses by getting that advice instead of
the best advice for them.

Cost = card interest + fees + interest given up on savings, over the next
three years, per year. Three years is the payoff time printed on U.S. card
bills. Acting on any advice also takes an hour, once, so advice that nobody
needed is not free.

Advice only works on the person whose reason it answers. "Stop leaving a
balance" works for someone who does it on purpose. Someone who hasn't thought
of using their savings hears "pay in full" and thinks they can't.

README.md says where each number comes from.

Run: python mistakes.py
"""

from dataclasses import dataclass

MONTHS = 36
LOW_RATE = 0.122      # average credit union card without rewards
MOVE_FEE = 0.03       # one-time fee to move a balance
PLAN_RATE = 0.08      # debt plan through a nonprofit credit counselor
PLAN_FEE = 408        # what the plan costs a year
SAVINGS_RATE = 0.004
LATE_FEE = 32
HOUR = 38             # an hour at the average U.S. wage
EFFORT = HOUR * 12 / MONTHS   # a year

# Once a balance is carried, new purchases cost interest from the day they are
# made: about 15 days until the bill closes, plus 21 until it is due.
GRACE = 36 / 30       # in months of purchases


@dataclass(frozen=True)
class Person:
    label: str
    share: float              # share of cardholders
    owed: float = 0           # balance carried from month to month
    rate: float = 0.22
    spend: float = 0          # new purchases a month
    minimum: bool = False     # pays only the minimum; otherwise the balance stays about the same
    late: float = 0           # late payments a year
    on_purpose: bool = False  # leaves the balance there to help their credit score
    extra_savings: float = 0  # savings beyond what they say they need for emergencies
    room: bool = False        # could pay more each month
    approved: bool = False    # would be approved for a lower-rate card
    stuck: bool = False       # cannot keep up with the bills
    other_way: bool = False   # could pay for new things without this card
    second: tuple = ()        # (balance, rate) of a second card
    above: float = 0          # paid each month above the minimums, split between the two cards
    back_interest: float = 0  # added if a "no interest" deal is not paid off in time


PEOPLE = {
    "A": Person("Pays in full and on time", 0.43, spend=1800),
    "B": Person("Has the money but forgets the due date", 0.02, spend=800, late=2),
    "C": Person("Leaves some on the card on purpose, to help their credit score", 0.04,
                owed=300, spend=800, late=0.2, on_purpose=True),
    "D": Person("Carries a balance next to savings they could use", 0.15,
                owed=3900, rate=0.202, spend=600, late=0.4, extra_savings=8300,
                room=True, approved=True, other_way=True),
    "E": Person("Pays the minimum out of habit", 0.10,
                owed=7000, rate=0.22, spend=300, late=0.8, minimum=True, room=True, other_way=True),
    "F": Person("Splits extra money between cards instead of paying the highest rate first", 0.04,
                owed=3000, rate=0.28, late=0.3, second=(3000, 0.20), above=150),
    "G": Person("Thinks the balance will be gone soon, so ignores the rate", 0.06,
                owed=4000, rate=0.21, spend=400, late=0.3, approved=True, other_way=True),
    "H": Person("Can't keep up with the bills", 0.10,
                owed=3000, rate=0.23, spend=210, late=3, stuck=True),
    "I": Person("Has a store \"no interest\" deal that is about to run out", 0.03,
                owed=450, rate=0.31, late=0.4, back_interest=160),
    "J": Person("Keeps buying on the card they're paying off", 0.03,
                owed=600, rate=0.19, spend=1000, late=0.3, approved=True, other_way=True),
}

ADVICE = {
    "nothing": "Nothing to fix",
    "autopay": "Autopay the full bill",
    "pay_all": "Stop leaving a balance",
    "savings": "Pay it from savings",
    "three_year": "Pay the three-year amount",
    "highest": "Highest rate first",
    "lower_rate": "Move to a lower rate",
    "counselor": "Call a nonprofit counselor",
    "deadline": "Finish before the deal ends",
    "separate": "Stop buying on this card",
}

BEST = dict(zip(PEOPLE, ("nothing", "autopay", "pay_all", "savings", "three_year",
                         "highest", "lower_rate", "counselor", "deadline", "separate")))


def payoff_payment(owed, rate, months=MONTHS):
    """The monthly payment that clears a balance in `months`."""
    r = rate / 12
    if not r:
        return owed / months
    return owed * r / (1 - (1 + r) ** -months)


def interest(owed, rate, spend=0, pays="flat"):
    """Card interest over three years. "flat": the balance stays the same.
    "minimum": 1% of the balance plus the interest. "three years": paid off
    in equal payments."""
    total, payment = 0.0, payoff_payment(owed, rate) if pays == "three years" else 0
    for _ in range(MONTHS):
        month = owed * rate / 12
        if owed > 0.005:
            total += month + GRACE * spend * rate / 12
        if pays == "minimum":
            owed -= min(owed, max(0.01 * owed, 40 - month))
        elif pays == "three years":
            owed = max(0.0, owed + month - payment)
    return total


def bought_elsewhere(owed, rate, spend):
    """Interest over three years if new purchases go somewhere else: a card
    paid in full, or debit with the last three weeks of purchases covered once.
    What they cost in interest now pays down the balance, or the card's minimum
    payment does if that is more."""
    total, freed = 0.0, (owed + GRACE * spend) * rate / 12
    for _ in range(MONTHS):
        month = owed * rate / 12
        total += month
        owed -= min(owed, max(freed - month, 0.01 * owed, 40 - month))
    return total


def two_cards(first, second, above, highest_first):
    """Interest over three years on two cards. Each gets its minimum. The money
    above the minimums is split evenly, or all goes to the higher rate."""
    cards = sorted(([*first], [*second]), key=lambda c: -c[1])
    total = 0.0
    for _ in range(MONTHS):
        for card in cards:
            month = card[0] * card[1] / 12
            total += month
            card[0] -= min(card[0], max(0.01 * card[0], 40 - month))
        left = above
        if not highest_first:
            for card in cards:
                paid = min(card[0], above / 2)
                card[0] -= paid
                left -= paid
        for card in cards:
            paid = min(card[0], left)
            card[0] -= paid
            left -= paid
    return total


def yearly_cost(person, advice, buy_elsewhere=False):
    """Interest and fees a year if this person follows this advice.
    buy_elsewhere: and stops buying on the card while they still owe."""
    p, three = person, 0.0
    moved = p.other_way and (advice == "separate" or buy_elsewhere)
    spend = 0 if moved else p.spend
    late = 0 if advice == "autopay" and not p.owed else p.late  # only people who pay in full turn it on
    fees = late * LATE_FEE
    if advice != "nothing":
        fees += EFFORT

    if p.second:
        three = two_cards((p.owed, p.rate), p.second, p.above, advice == "highest")
    elif p.back_interest:
        three = 0 if advice == "deadline" else p.back_interest + interest(p.owed, p.rate)
    elif advice == "counselor" and p.stuck:
        three, fees = interest(p.owed, PLAN_RATE, pays="three years"), EFFORT + PLAN_FEE
    elif advice == "pay_all" and p.on_purpose:
        three = 0
    elif advice == "savings" and p.extra_savings:
        used = min(p.owed, p.extra_savings)
        three = interest(p.owed - used, p.rate, spend, "minimum" if p.minimum else "flat") + 3 * SAVINGS_RATE * used
    elif advice == "three_year" and p.room:
        three = interest(p.owed, p.rate, spend, "three years")
    elif advice == "lower_rate" and p.approved:
        three = interest(p.owed, LOW_RATE) + MOVE_FEE * p.owed
    elif moved and not p.minimum:
        three = bought_elsewhere(p.owed, p.rate, p.spend)
    elif p.owed:
        three = interest(p.owed, p.rate, spend, "minimum" if p.minimum else "flat")
    else:  # pays in full: a missed due date costs interest on that month's purchases
        fees += late * GRACE * p.spend * p.rate / 12
    return three / 3 + fees


def loss_table():
    """person -> advice -> dollars a year lost against the best advice for them."""
    table = {}
    for key, person in PEOPLE.items():
        costs = {a: yearly_cost(person, a) for a in ADVICE}
        best = min(costs.values())
        table[key] = {a: costs[a] - best for a in ADVICE}
    return table


assert abs(sum(p.share for p in PEOPLE.values()) - 1) < 1e-9


def main():
    table = loss_table()
    print("| Person | Share | " + " | ".join(ADVICE.values()) + " |")
    print("|---|---:|" + "---:|" * len(ADVICE))
    for key, row in table.items():
        cells = ["best" if row[a] < 0.5 else f"${row[a]:,.0f}" for a in ADVICE]
        print(f"| {key}. {PEOPLE[key].label} | {PEOPLE[key].share:.0%} | " + " | ".join(cells) + " |")
    lost = sum(PEOPLE[k].share * row["nothing"] for k, row in table.items())
    print(f"\nWith no advice, the average cardholder loses ${lost:,.0f} a year to these mistakes.")


if __name__ == "__main__":
    main()
