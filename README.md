# Advice machine

A small model of an adviser that has to choose which questions to ask before it recommends a credit card.

People won't answer every question. Some will answer 5 and some will answer 8, and the adviser doesn't know which kind of person it's talking to. So the order of the questions matters.

## Files

- `matrix.py` builds the loss matrix. Rows are kinds of customers and columns are kinds of cards. Each cell is how many dollars a year that customer loses with that card instead of the best card for them.
- `adviser.py` is the adviser. It keeps a belief about which customer it's talking to and how patient they are, and updates it with Bayes' rule after every answer. When the person stops, it recommends the card with the lowest expected loss. The script compares several ways of choosing questions.
- `paths.py` asks the same 1,000 made-up people two ways, in a random order and with the adviser's plan, and saves every question and answer, in order, to `paths/`. See [Question paths](#question-paths).
- `experiments/` holds follow-up experiments, and `NOTES.md` has what they found.

## Run it

Python 3.10 or newer. No packages needed.

```
python matrix.py
python adviser.py
python paths.py
```

`adviser.py` takes about 15 seconds. Every result is computed exactly, with no simulation. `paths.py` takes a few seconds.

To run the checks (about two minutes):

```
python -m unittest discover tests
```

They compare each result with a second way of getting it: Bayes updates against brute force over every combination of answers, exact losses and shares against 100,000 simulated people, tie ranges against policies that break ties at random, and the saved question paths against the code, replayed one answer at a time. `NOTES.md` has the working notes.

## The loss matrix

Yearly cost of a card = interest + fee − rewards. Each cell is that cost minus the cost of the customer's best card.

| Customer | Share | Low rate | Flat 2% back | 3% on food | Travel ($95 fee) |
|---|---:|---:|---:|---:|---:|
| A. $500 a month, pays in full | 20% | $120 | best | $36 | $119 |
| B. $2,000 a month, pays in full | 20% | $480 | best | $144 | $191 |
| C. $2,000 a month, mostly food, pays in full | 7% | $504 | $24 | best | $208 |
| D. $5,000 a month, lots of travel, pays in full | 8% | $1,345 | $145 | $505 | best |
| E. $2,000 a month, short a few months a year | 15% | $430 | best | $144 | $191 |
| F. $1,000 a month, a $2,500 balance a few months a year | 8% | $178 | best | $72 | $143 |
| G. $500 a month, carries $3,100 all year | 15% | best | $190 | $226 | $309 |
| H. $1,500 a month, carries $8,000 all year | 7% | best | $440 | $548 | $607 |

The eight customer types are made up. Their shares, balances and spending follow U.S. data:

- 55% of cardholders never carried a balance in the past year, 23% did once or some of the time, and 22% most or all of the time (SHED 2025).
- Families with card debt owe a median $3,100 and a mean $8,000 (SCF 2025). Types G and H use those two numbers.
- About 10% of card spending is travel and 20% is groceries and dining (CFPB). The shares above average $1,600 a month in spending, against about $1,440 per cardholder.

Card terms, December 2026:

- Interest is 22% on the rewards cards, the Federal Reserve's rate for card accounts charged interest (22.36%, Q3 2026). It's 12% on the low-rate card, the average for credit union cards without rewards (12.22%).
- Rewards follow the published terms of typical cards of each kind. Travel points are worth 1 cent each, the value in issuers' own terms. The travel card's 5% on travel assumes trips are booked through its own travel site.

## The adviser

- It starts out believing each type is as common as its share, with a 50% chance the person will answer 5 questions and a 50% chance they'll answer 8.
- It can ask 12 questions. 6 are direct (paying in full, months with a balance, balance size, spending, groceries and dining, travel). 1 is broad ("Which of these sounds most like you?"). 2 are weak hints, and 3 say nothing about which card fits. There's also one about patience: "Do you have a few minutes for questions, or do you want a quick answer?"
- People answer spending questions correctly 85% of the time. Answers about debt lean low. Checked against credit records, people put their card balance in the right range 59% of the time, too low 26% and too high 16% (Akana and Lee 2025). The model uses 15% for too high, so the three add up to 100%. It also assumes 1 in 4 people who carry a balance say they pay in full every month.
- It plans by backward induction over every possible sequence of answers.

## Results

Expected loss in dollars a year per customer:

| How the adviser picks questions | Person answers 5 | Person answers 8 | Average |
|---|---:|---:|---:|
| Ask nothing, same card for everyone | $72.58 | $72.58 | $72.58 |
| Random order, all 12 questions | $44.20 | $32.06 | $38.13 |
| Random order, the 9 useful questions | $36.41 | $25.49 | $30.95 |
| Picks the best next question, one step at a time | $23.73 to $24.92 | $23.42 to $24.22 | $23.58 to $24.56 |
| Best plan for people who answer 8 | $23.66 to $71.93 | $23.42 | $23.54 to $47.68 |
| Best plan for the 50/50 chance of 5 or 8 | $23.66 | $23.42 | $23.54 |
| Same, and may ask "do you have a few minutes?" | $23.66 | $23.42 | $23.54 |
| Knows each person's patience (best case) | $23.66 | $23.42 | $23.54 |

Where a row shows a range, several questions were equally good at some point, and the range covers every way of choosing among them.

- Planning for the 50/50 chance does as well as knowing each person's patience in advance.
- Asking about patience never helps here. At every point before question 5, it was never better than the best card question. The adviser learns a person's patience for free when they keep answering after question 5, and the best first questions are the same for both kinds of people.
- Many plans are equally good for people who answer 8, but they ask different things first. For people who stop at 5, they lose anywhere from $23.66 to $71.93.
- The best plan opens by asking about spending. That question is worth nothing on its own, but it sets up the questions after it. Asked alone, the best questions are about debt: how many months the person carried a balance, or how big it gets ($40.50 each).
- People who carry $8,000 all year lose the most: $174 a year even after 8 questions. They understate their debt and look like the more common people who are only short a few months.

Share of people who end up with their best card:

| How the adviser picks questions | Person answers 5 | Person answers 8 | Average |
|---|---:|---:|---:|
| Ask nothing, same card for everyone | 63.0% | 63.0% | 63.0% |
| Random order, all 12 questions | 76.3% | 82.7% | 79.5% |
| Random order, the 9 useful questions | 80.3% | 86.9% | 83.6% |
| Best plan for the 50/50 chance of 5 or 8 | 88.3% | 88.6% | 88.5% |
| Knows each person's patience (best case) | 88.3% | 88.6% | 88.5% |

- The plan gets the best card to 88.5% of people. Random order over the same 9 questions gets 83.6%, and giving everyone the flat 2% card gets 63%.
- Most of the plan's edge is for people who stop at 5: 88.3% against 80.3%, or $23.66 against $36.41 a year. For people who answer 8 it's 88.6% against 86.9%. Planning matters most when there are few turns.

## Question paths

`paths.py` makes 1,000 people from the model. Each has a customer type, drawn by its share, a patience (5 or 8 answers, 50/50), and one answer to every question, drawn from the answer chances for their type. It asks them two ways: in a random order from the 9 useful questions, and with the adviser's plan, which picks from the same 9. Both ways meet the same people giving the same answers, so only the questions asked, and their order, differ.

- `paths/people.csv` has one row per person and way of asking: type, patience, questions answered, the card recommended, their best card, whether the two match (`right`), and the loss in dollars a year.
- `paths/questions.csv` has one row per question asked, in order: the question, the answer, the adviser's belief that the person will answer 8 when it asked (`p_answers_8`), and the card it would recommend if the person stopped right after that answer, with the loss it expects from that card.

Question keys: `full` pays in full every month, `months` months with a balance, `size` how big the balance gets, `spend` monthly spending, `food` mostly groceries and dining, `travel` travels often, `broad` "Which of these sounds most like you?", `points` points or cash back, `savings` savings for a surprise bill.

The plan asks about spending first for everyone, then about months with a balance (865 of the 1,000) or the broad question (135).

1,000 people is a small sample, and a few people with big balances lose a lot when they get the wrong card, so averages over these files are noisy. In this sample the plan's loss is $26.43 ± $2.88 a year (exact: $23.54) and random order's is $28.25 ± $2.82 (exact: $30.95). Person by person, random order costs $1.82 ± $2.27 more, against an exact $7.41. That's 2.5 standard errors low, an unlucky draw rather than a bug: with 100,000 people the same code gives $7.28 ± $0.24 and $7.46 ± $0.25 (see `NOTES.md`). For the size of the gap, use the exact numbers above.

## Sources

- Federal Reserve, [G.19 Consumer Credit](https://www.federalreserve.gov/releases/g19/current/default.htm): interest rate on card accounts charged interest.
- Experian, [credit card interest rates](https://www.experian.com/blogs/ask-experian/research/current-credit-card-interest-rate/) (Curinos data): average rates by issuer type.
- Federal Reserve, [Economic Well-Being of U.S. Households in 2025](https://www.federalreserve.gov/publications/files/2025-supplement-economic-well-being-us-households-202605.pdf) (SHED), question C4A.
- Federal Reserve, [Survey of Consumer Finances 2025](https://www.federalreserve.gov/publications/files/scf26.pdf).
- CFPB, [The Consumer Credit Card Market (2025)](https://www.consumerfinance.gov/data-research/research-reports/the-consumer-credit-card-market-2025/).
- Akana and Lee, [How Well Do Survey Self-Reports Align with Administrative Data?](https://doi.org/10.21799/frbp.dp.2025.01), Federal Reserve Bank of Philadelphia, 2025.
- Zinman, [Where Is the Missing Credit Card Debt?](https://doi.org/10.1111/j.1475-4991.2009.00321.x), Review of Income and Wealth, 2009.
- Federal Reserve Bulletin, [Survey of Consumer Finances 2007](https://www.federalreserve.gov/pubs/bulletin/2009/articles/scf/default.htm).

This is a work in progress.
