"""Would families that keep savings next to card debt do the same with new money?

The 2025 survey asks what they'd do with an unexpected month of income: what percent they'd spend, save and use
to pay down debts. A family that wants its cash more than it wants the card gone should say so about new money
too. If the old money is just sitting there, new money would go on the card.

NOTES.md (dddd) has the rules, written before the answers were opened.

Run: python experiments/new_money.py   (a few seconds, needs numpy)
"""

import numpy as np

import in_dollars as D
import number_or_price as N
import safety as S
import short_prices as P

GROUPS = ("the card first", "the bank first", "some of each", "spent")


def column(families, key):
    return np.array([f[key] for f in families])


def groups(families):
    """Where each family would put a month of its normal income."""
    save, debts = column(families, "would_save"), column(families, "would_pay_debts")
    clears = column(families, "normal_income") / 12 * debts / 100 >= column(families, "bank_card_owed")
    card, bank, spent = (debts > 0) & ((save == 0) | clears), (debts == 0) & (save > 0), (debts == 0) & (save == 0)
    return dict(zip(GROUPS, (card, bank, ~(card | bank | spent), spent)))


def with_twice_the_number(families, draws=2000, seed=3):
    """How many more points of the new money a family would save if its number were twice as big, with the same
    income, cash and card debt. And the middle 95% with the families drawn again."""
    families = [f for f in families if f["emergency_number"] > 0 and f["normal_income"] > 0]
    x = np.column_stack([np.ones(len(families)), np.log2(column(families, "emergency_number")), np.log2(column(families, "normal_income")),
                         np.log2(np.maximum(100, column(families, "cash"))), np.log2(column(families, "bank_card_owed"))])
    save, weight = column(families, "would_save"), column(families, "weight")
    fit = lambda w: np.linalg.solve(x.T @ (w[:, None] * x), x.T @ (w * save))[1]
    rng, n = np.random.default_rng(seed), len(families)
    again = [fit(weight * np.bincount(rng.integers(0, n, n), minlength=n)) for _ in range(draws)]
    return fit(weight), *np.quantile(again, (0.025, 0.975)), n


def main():
    y = S.Years()
    kinds, purpose, found = D.kinds(y), N.saving_for(y) != "", groups(y.families)
    first = kinds[0]
    share = lambda x, who: y.share(np.asarray(x, float), who)
    print("With an extra month's income: " + " | ".join(P.KINDS))
    for name, group in found.items():
        ends = [S.drawn_again(group[kind].astype(float), y.weight[kind]) for kind in kinds]
        print(f"  {name}: " + " | ".join(f"{share(group, kind):.0%} ({(group & kind).sum()}; {low:.0%} to {high:.0%})" for kind, (low, high) in zip(kinds, ends)))
    for key in ("would_spend", "would_save", "would_pay_debts"):
        print(f"  {key.replace('_', ' ')}, on average: " + " | ".join(f"{share(column(y.families, key), kind):.0f}%" for kind in kinds))
    more, low, high, n = with_twice_the_number(S.FAMILIES)
    print(f"\nWith a number twice as big a family would save {more:+.1f} points of it ({low:+.1f} to {high:+.1f}, {n} families)")
    print("\nOf the ones who could clear the card:")
    asked = N.groups(y)
    mistake = asked["both say pay"] & ~purpose
    for title, who in (("a mistake by their own words", mistake), ("the others", ~mistake), *asked.items(), ("saving for a big expense", purpose), ("not saving for one", ~purpose)):
        who = who & first
        print(f"  {title} ({who.sum()}): " + ", ".join(f"{name} {share(group, who):.0%}" for name, group in found.items()) + f"; would save {share(column(y.families, 'would_save'), who):.0f}%")


if __name__ == "__main__":
    main()
