"""Step 1: the loss matrix.

Rows are kinds of customers, columns are kinds of credit cards. Each cell is
how many dollars a year a customer loses by getting that card instead of the
best card for them. Yearly cost of a card = interest + fee - rewards.

The customers differ in the things an adviser would want to know: how much
they spend, what they spend it on, and how often they carry a balance. The
eight types are made up, but their shares, balances and spending follow
U.S. data (see README.md for sources):

- Carrying a balance in the past year (Federal Reserve SHED 2025, people):
  never 55%, some of the time 23%, most or all of the time 22%.
- Balance of families who carry one (Survey of Consumer Finances 2025):
  median $3,100, mean $8,000. Types G and H use these two numbers.
- Average card spending per cardholder: about $1,440 a month (CFPB). The
  shares below average about $1,600.
- Everyday mix: about 10% travel and 20% groceries and dining (CFPB 2024).

Card terms, December 2026:
- Interest: 22% on the rewards cards (Federal Reserve G.19, Q3 2026, card
  accounts charged interest: 22.36%); 12% on the low-rate card (average
  credit union card without rewards: 12.2%).
- Rewards follow the published terms of typical cards of each kind. Travel
  points are worth 1 cent, the value in issuers' own terms, and the travel
  card's 5% on travel assumes trips are booked through its own travel site.

Run: python matrix.py
"""

from dataclasses import dataclass

CATEGORIES = ("travel", "food", "other")  # food = groceries and dining

# name: (APR, yearly fee, rewards per dollar by category)
CARDS = {
    "Low rate": (0.12, 0, {"travel": 0.0, "food": 0.0, "other": 0.0}),
    "Flat 2% back": (0.22, 0, {"travel": 0.02, "food": 0.02, "other": 0.02}),
    "3% on food": (0.22, 0, {"travel": 0.01, "food": 0.03, "other": 0.01}),
    # 5x travel booked on its site, 3x dining and 1x groceries (about 2x on
    # food, since card spending on the two is about equal), 1x everything else
    "Travel ($95 fee)": (0.22, 95, {"travel": 0.05, "food": 0.02, "other": 0.01}),
}

EVERYDAY = {"travel": 0.10, "food": 0.20, "other": 0.70}
MOSTLY_FOOD = {"travel": 0.02, "food": 0.55, "other": 0.43}
LOTS_OF_TRAVEL = {"travel": 0.30, "food": 0.20, "other": 0.50}


@dataclass(frozen=True)
class Customer:
    label: str
    share: float        # share of cardholders
    monthly: float      # spending a month on the card
    mix: dict           # share of spending by category
    months: str         # months a year with a balance: "none", "a few" or "most"
    top_balance: float  # how big the balance gets when they carry one

    @property
    def average_balance(self):
        if self.months == "a few":  # carried for 3 months of the year
            return self.top_balance * 3 / 12
        if self.months == "most":   # carried all year
            return self.top_balance
        return 0.0


CUSTOMERS = {
    # never carry a balance: 55%
    "A": Customer("$500 a month, pays in full", 0.20, 500, EVERYDAY, "none", 0),
    "B": Customer("$2,000 a month, pays in full", 0.20, 2000, EVERYDAY, "none", 0),
    "C": Customer("$2,000 a month, mostly food, pays in full", 0.07, 2000, MOSTLY_FOOD, "none", 0),
    "D": Customer("$5,000 a month, lots of travel, pays in full", 0.08, 5000, LOTS_OF_TRAVEL, "none", 0),
    # some of the time: 23%
    "E": Customer("$2,000 a month, short a few months a year", 0.15, 2000, EVERYDAY, "a few", 2000),
    "F": Customer("$1,000 a month, a $2,500 balance a few months a year", 0.08, 1000, EVERYDAY, "a few", 2500),
    # most or all of the time: 22%
    "G": Customer("$500 a month, carries $3,100 all year", 0.15, 500, EVERYDAY, "most", 3100),
    "H": Customer("$1,500 a month, carries $8,000 all year", 0.07, 1500, EVERYDAY, "most", 8000),
}

assert abs(sum(c.share for c in CUSTOMERS.values()) - 1) < 1e-9


def yearly_cost(card, customer):
    """Interest plus fee minus rewards, in dollars a year."""
    apr, fee, back = CARDS[card]
    c = CUSTOMERS[customer]
    rewards = sum(back[k] * c.mix[k] * c.monthly * 12 for k in CATEGORIES)
    return apr * c.average_balance + fee - rewards


def loss_matrix():
    """customer -> card -> dollars a year lost against that customer's best card."""
    rows = {}
    for customer in CUSTOMERS:
        costs = {card: yearly_cost(card, customer) for card in CARDS}
        best = min(costs.values())
        rows[customer] = {card: costs[card] - best for card in CARDS}
    return rows


def dollars(x):
    """Whole dollars, half dollars rounded up. Rounding to cents first keeps
    floating-point error (177.4999...) from moving a cell."""
    return f"${int(round(x, 2) + 0.5):,}"


def main():
    rows = loss_matrix()
    cards = list(CARDS)
    print("| Customer | Share | " + " | ".join(cards) + " |")
    print("|---|---:|" + "---:|" * len(cards))
    for key, losses in rows.items():
        cells = ["best" if losses[c] < 0.5 else dollars(losses[c]) for c in cards]
        c = CUSTOMERS[key]
        print(f"| {key}. {c.label} | {c.share:.0%} | " + " | ".join(cells) + " |")
    spend = sum(c.share * c.monthly for c in CUSTOMERS.values())
    print(f"\nAverage spending across the shares: ${spend:,.0f} a month")


if __name__ == "__main__":
    main()
