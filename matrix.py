"""Step 1: the loss matrix.

Rows are kinds of customers, columns are kinds of credit cards. Each cell is
how many dollars a year the customer loses if they get that card instead of
the best card for them. Every number below is a made-up round assumption,
not data.

Run: python matrix.py
"""

# Spending is split three ways.
CATEGORIES = ("travel", "food", "other")  # food = groceries and dining

# name: (APR, yearly fee, cash back per category)
CARDS = {
    "Low rate": (0.16, 0, {"travel": 0.0, "food": 0.0, "other": 0.0}),
    "Flat 2% back": (0.26, 0, {"travel": 0.02, "food": 0.02, "other": 0.02}),
    "3% on food": (0.26, 0, {"travel": 0.01, "food": 0.03, "other": 0.01}),
    "Travel ($95 fee)": (0.27, 95, {"travel": 0.04, "food": 0.025, "other": 0.0125}),
}

EVERYDAY = {"travel": 0.05, "food": 0.30, "other": 0.65}

# name: (spending a month, share by category, average balance carried over the year)
CUSTOMERS = {
    "A. Pays in full, spends $1,500 a month": (1500, EVERYDAY, 0),
    "B. Pays in full, spends $4,000 a month, a lot on travel": (
        4000, {"travel": 0.30, "food": 0.25, "other": 0.45}, 0),
    "C. Carries a $6,000 balance all year": (1500, EVERYDAY, 6000),
    # $1,500 carried for 3 months of the year = $375 on average
    "D. Usually pays in full, short about 3 months a year": (1500, EVERYDAY, 1500 * 3 / 12),
    "E. Pays in full, spends $2,500 a month, mostly on food": (
        2500, {"travel": 0.02, "food": 0.55, "other": 0.43}, 0),
}


def yearly_cost(card, customer):
    """Interest plus fee minus cash back, in dollars a year."""
    apr, fee, back = CARDS[card]
    monthly, shares, balance = CUSTOMERS[customer]
    cash_back = sum(back[c] * shares[c] * monthly * 12 for c in CATEGORIES)
    return apr * balance + fee - cash_back


def loss_matrix():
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
    for customer, losses in rows.items():
        cells = ["best" if losses[c] < 0.5 else f"${losses[c]:,.0f}" for c in cards]
        print(f"| {customer} | " + " | ".join(cells) + " |")


if __name__ == "__main__":
    main()
