"""Step 1: the loss matrix.

Rows are kinds of customers, columns are kinds of credit cards. Each cell is
how many dollars a year a customer loses by getting that card instead of the
best card for them.

The customers differ in the four things an adviser would want to know:
how much they spend, what they spend it on, how steady they are, and how
often they carry a balance. The customers are made up. The interest rates
are close to 2026 averages: about 22% for card accounts that pay interest
(Federal Reserve, G.19) and about 13 to 15% at credit unions. The cash back
rates and the fee are round, typical numbers, not any one bank's card.

Run: python matrix.py
"""

from dataclasses import dataclass

CATEGORIES = ("travel", "food", "other")  # food = groceries and dining

# name: (APR, yearly fee, cash back per category)
CARDS = {
    "Low rate": (0.14, 0, {"travel": 0.0, "food": 0.0, "other": 0.0}),
    "Flat 2% back": (0.22, 0, {"travel": 0.02, "food": 0.02, "other": 0.02}),
    "3% on food": (0.22, 0, {"travel": 0.01, "food": 0.03, "other": 0.01}),
    "Travel ($95 fee)": (0.22, 95, {"travel": 0.04, "food": 0.025, "other": 0.0125}),
}

EVERYDAY = {"travel": 0.05, "food": 0.25, "other": 0.70}
MOSTLY_FOOD = {"travel": 0.02, "food": 0.55, "other": 0.43}
LOTS_OF_TRAVEL = {"travel": 0.35, "food": 0.25, "other": 0.40}


@dataclass(frozen=True)
class Customer:
    label: str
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
    "A": Customer("$800 a month, pays in full", 800, EVERYDAY, "none", 0),
    "B": Customer("$2,000 a month, pays in full", 2000, EVERYDAY, "none", 0),
    "C": Customer("$2,000 a month, mostly food, pays in full", 2000, MOSTLY_FOOD, "none", 0),
    "D": Customer("$5,000 a month, lots of travel, pays in full", 5000, LOTS_OF_TRAVEL, "none", 0),
    "E": Customer("$2,000 a month, short a few months a year", 2000, EVERYDAY, "a few", 2000),
    "F": Customer("$5,000 a month, lots of travel, short a few months a year", 5000, LOTS_OF_TRAVEL, "a few", 5000),
    "G": Customer("$800 a month, carries $2,500 all year", 800, EVERYDAY, "most", 2500),
    "H": Customer("$2,000 a month, carries $8,000 all year", 2000, EVERYDAY, "most", 8000),
}


def yearly_cost(card, customer):
    """Interest plus fee minus cash back, in dollars a year."""
    apr, fee, back = CARDS[card]
    c = CUSTOMERS[customer]
    cash_back = sum(back[k] * c.mix[k] * c.monthly * 12 for k in CATEGORIES)
    return apr * c.average_balance + fee - cash_back


def loss_matrix():
    """customer -> card -> dollars a year lost against that customer's best card."""
    rows = {}
    for customer in CUSTOMERS:
        costs = {card: yearly_cost(card, customer) for card in CARDS}
        best = min(costs.values())
        rows[customer] = {card: costs[card] - best for card in CARDS}
    return rows


def main():
    rows = loss_matrix()
    cards = list(CARDS)
    print("| Customer | " + " | ".join(cards) + " |")
    print("|---|" + "---:|" * len(cards))
    for key, losses in rows.items():
        cells = ["best" if losses[c] < 0.5 else f"${losses[c]:,.0f}" for c in cards]
        print(f"| {key}. {CUSTOMERS[key].label} | " + " | ".join(cells) + " |")


if __name__ == "__main__":
    main()
