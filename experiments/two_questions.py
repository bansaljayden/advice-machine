"""Which question should come first after the savings rule: is there a card that would still work, or what does being short cost you?

The rule keeps a month of take-home pay and $2,000. This counts what a family gets when the adviser knows one of the two answers, or both,
and picks another amount. The three prices of a dollar short are taken as equally likely.

Run: python experiments/two_questions.py   (about 20 seconds, needs numpy)
"""

import numpy as np

import one_rule as R
import safety as S

PAID = "every two weeks"
NO_CARD = 5000                     # on top, if no card would work
CAREFUL = (0, 2000, 5000)          # on top, for each price: less than what gets the most dollars would risk
AMOUNTS = (0, 1000, 2000, 3000, 4000, 5000, 6000, 8000, 10000, 12000, 15000, 20000)
CARDS = {"a card works": {}, "no card works": R.OTHER["The card is gone from the first day"]}


def table(card, years=S.YEARS, how=R.by_pay):
    """amounts x prices: dollars a year for the average family against keeping it all, and how many of 100 are worse off than that. Then the best for each price."""
    y = S.Years(years=years, **CARDS[card])
    worth, mean = R.Worth(y), lambda x: np.average(x, weights=y.weight)
    got = [[worth(how(y, keep), PAID, p) for p in R.ALL_PRICES] for keep in AMOUNTS]
    return np.array([[mean(x) for x in row] for row in got]), np.array([[100 * mean(x < -1) for x in row] for row in got]), np.array([mean(worth.best(PAID, p)) for p in R.ALL_PRICES])


def one_amount(got):
    """The amount that does best when nobody asks about the price, and what it gets."""
    i = got.mean(1).argmax()
    return AMOUNTS[i], got.mean(1)[i]


def asked(got, right=1.0):
    """The best amount for each price, and what a family gets when the answer names the right price this often."""
    pick = got.argmax(0)
    chance = np.where(np.eye(len(R.ALL_PRICES), dtype=bool), right, (1 - right) / (len(R.ALL_PRICES) - 1))
    return [AMOUNTS[i] for i in pick], (chance * got[pick]).sum(0).mean()


def has_to_be_right(got, instead):
    """How often the answer has to name the right price to do as well as `instead` dollars without asking. Under a third means always worth it."""
    none, all_right = asked(got, 0)[1], asked(got)[1]
    return (instead - none) / (all_right - none)


def everybody(tables, none, right=1.0, picks=CAREFUL):
    """What each question adds for all who are asked, when no card would work for this part of them: dollars a year over the rule,
    and how many fewer of 100 are worse off, averaged over the prices. The price question picks `picks`, and names the right price this often."""
    got, worse = ((1 - none) * a + none * b for a, b in zip(*(t[:2] for t in tables)))
    rule, more = AMOUNTS.index(R.BETTER), AMOUNTS.index(NO_CARD)
    card = [none * (tables[1][k][more].mean() - tables[1][k][rule].mean()) for k in (0, 1)]
    pick = [AMOUNTS.index(p) for p in picks]
    chance = np.where(np.eye(len(pick), dtype=bool), right, (1 - right) / (len(pick) - 1))
    price = [(chance * x[pick]).sum(0).mean() - x[rule].mean() for x in (got, worse)]
    return {"card": (card[0], -card[1]), "price": (price[0], -price[1])}


def main():
    tables = [table(card) for card in CARDS]
    for card, (got, worse, best) in zip(CARDS, tables):
        rule, (one, without), (picks, with_it) = got[AMOUNTS.index(R.BETTER)].mean(), one_amount(got), asked(got)
        print(f"\n{card}. On top of a month of take-home pay: dollars a year at ${', $'.join(map(str, R.ALL_PRICES))}, on average, and how many of 100 are worse off than keeping it all")
        for keep, g, w in zip(AMOUNTS, got, worse):
            print(f"  ${keep:6,d}: " + " ".join(f"{x:5.0f}" for x in g) + f" | {g.mean():4.0f} | " + " ".join(f"{x:3.0f}" for x in w))
        print(f"  the best for each family: " + " ".join(f"{x:5.0f}" for x in best) + f" | {best.mean():4.0f}")
        print(f"  the rule ${rule:.0f}, the best single amount (${one:,}) ${without:.0f}, knowing the price ({', '.join(f'${k:,}' for k in picks)}) ${with_it:.0f}, right 8 times in 10 ${asked(got, .8)[1]:.0f}")
        print(f"  the answer has to be right {has_to_be_right(got, max(rule, without)):.0%} of the time to be worth asking")
    print("\nFor all who are asked: dollars a year over the rule, and how many fewer of 100 are worse off")
    for none in (.05, .1, .2, .3, .4, .5):
        line = {right: everybody(tables, none, right) for right in (1, .8, .6, 1 / 3)}
        print(f"  no card works for {none:3.0%}: the card question {line[1]['card'][0]:3.0f}, {line[1]['card'][1]:.1f} | the price question " + " | ".join(f"right {r:.0%} {v['price'][0]:3.0f}, {v['price'][1]:.1f}" for r, v in line.items()))


if __name__ == "__main__":
    main()
