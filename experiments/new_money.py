"""Would families that keep savings next to card debt do the same with new money?

The 2025 survey asks what they'd do with an unexpected month of income: what percent they'd spend, save and use
to pay down debts. A family that wants its cash more than it wants the card gone should say so about new money
too. If the old money is just sitting there, new money would go on the card. It also counts how many put money
aside every month while they owe on the card, and what that money does if it goes to the card.

NOTES.md (dddd and eeee) has the rules, written before the answers were opened.

Run: python experiments/new_money.py   (a few seconds, needs numpy)
"""

import numpy as np

import in_dollars as D
import number_or_price as N
import safety as S
import short_prices as P

GROUPS = ("the card first", "the bank first", "some of each", "spent")
EACH_MONTH = 100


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


def more_likely(hit, reasons, weight):
    """How much more likely each reason makes it, with the others held fixed."""
    x = np.column_stack([np.ones(len(hit)), *reasons]).astype(float)
    return np.linalg.solve(x.T @ (weight[:, None] * x), x.T @ (weight * hit))[1:]


def to_the_card(y, each_month=EACH_MONTH):
    """If this much a month goes to the card and not to the bank: the months until the card is clear, and what that saves in the first year."""
    paid = np.minimum(y.owed[:, None], each_month * np.arange(1, 13))
    return np.ceil(y.owed / each_month), (y.rate - y.savings) / 12 * paid.sum(1)


def months_with_interest(y, each_month=EACH_MONTH):
    """The months until the card is clear if this is all they pay. It never clears where the interest alone is more."""
    left, months = y.owed.astype(float), np.zeros(len(y.owed))
    for _ in range(1200):
        months += left > 0.005
        left = np.maximum(0, left * (1 + y.rate / 12) - each_month)
    return np.where(left > 0.005, np.inf, months)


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

    monthly, has = column(y.families, "saves_every_month") == 1, N.number_says_pay(y)
    bank, months = found["the bank first"], to_the_card(y)
    has_use, card = purpose | N.already_saved(y), found["the card first"]
    those = asked["both say pay"] & ~has_use
    print(f"  With \"already saved for it\" counted as a use for the money too (kkkk): the card first for {share(card, first & those):.0%} of the {(first & those).sum()} and {share(card, first & ~those):.0%} of the others")
    for title, who in (("the number, the price, the plans and the new money all say pay", those & card), ("a reason to keep it, and the bank first", (~has | has_use) & bank)):
        low, high = S.drawn_again(who[first].astype(float), y.weight[first])
        print(f"    {title}: {share(who, first):.0%} ({(who & first).sum()}; {low:.0%} to {high:.0%})")
    print(f"\nPut money aside every month: {share(monthly, first):.0%} ({(monthly & first).sum()}; " + " to ".join(f"{end:.0%}" for end in S.drawn_again(monthly[first].astype(float), y.weight[first])) + ")")
    print(f"  the ones who'd still have their number after paying {share(monthly, first & has):.0%}, the rest {share(monthly, first & ~has):.0%}")
    print(f"  would put the bank first: {share(bank, first & monthly):.0%} of the ones who do and {share(bank, first & ~monthly):.0%} of the others")
    alone, held = (more_likely(bank[first].astype(float), [x[first] for x in reasons], y.weight[first]) for reasons in ([has], [has, monthly]))
    print(f"  still having their number makes the bank first {alone[0]:.0%} more likely, and {held[0]:.0%} with the habit held fixed")
    print(f"  have more than their number and still put money aside every month: {share(has & monthly, first):.0%} ({(has & monthly & first).sum()})")
    print(f"  ${EACH_MONTH} a month to the card and not to the bank: the middle family clears it in {D.middle(y, months[0], first):.0f} months and saves ${D.middle(y, months[1], first):.0f} in the first year")
    print(f"    that's if what they pay now covers the interest. If the ${EACH_MONTH} is all they pay, it's {D.middle(y, months_with_interest(y), first):.0f} months")


if __name__ == "__main__":
    main()
