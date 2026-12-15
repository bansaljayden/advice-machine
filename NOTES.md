# Notes

Working notes: what was tried, the numbers, and what they mean. Every new number is checked two ways (an exact calculation plus brute force or simulation), and any disagreement is written down here.

## Next

- [x] a. Tests for `matrix.py` and `adviser.py`: Bayes updates against brute force, exact scores against simulation, tie ranges.
- [ ] b. Does "asking about patience never helps" survive other answer accuracies, other splits than 50/50, other horizons (3 or 6, 4 or 8, 5 or 10) and other customer shares? Find where it flips. Horizons and splits done; answer accuracies and customer shares left.
- [ ] c. Quitting: instead of a fixed 5 or 8, each question carries a chance the person leaves, higher for harder questions. Does asking about patience gain value, and does the order change?
- [ ] d. A chain of questions that only pays off when finished: a several-question statement check that is exact but worthless if the person leaves partway. When does asking about patience first pay?
- [ ] e. Not knowing which answers to trust: a hidden reporter type (accurate, or understates debt) plus a check question that reveals it. Does the adviser learn to ask it, and when?
- [ ] f. A 0% balance-transfer card as a fifth card, over two years.
- [ ] g. A small command-line demo (`python ask.py`) that asks the planned questions and recommends a card.

New work goes in `experiments/`. The results of `matrix.py` and `adviser.py` stay as they are unless a test finds a bug.

## Log

### 2026-12-14. a: tests

`tests/test_matrix.py` and `tests/test_adviser.py`: 22 checks, about 40 seconds. Run with `python -m unittest discover tests`.

What each check compares:

- Every cell of the loss matrix against the same arithmetic done by hand.
- Beliefs, answer chances and recommendations for 60 random answer histories against brute force over all 2,592 combinations of answers to the 9 useful questions, for each of the 8 types. They agree to within 1e-9.
- The planner's value, worked out from its beliefs, against following its choices for each customer type and patience. They agree to within 1e-9 for the 50/50 plan, the plan that may ask about patience, and the plans for 5 and for 8. A fixed list of 5 questions scored both ways also agrees.
- Exact expected losses against 100,000 simulated people per row:

| Policy | Exact | Simulated (± standard error) | Gap in standard errors |
|---|---:|---:|---:|
| 50/50 plan, answers 5 | 23.66 | 23.73 ± 0.27 | +0.3 |
| 50/50 plan, answers 8 | 23.42 | 23.30 ± 0.27 | −0.5 |
| May ask about patience, answers 5 | 23.66 | 23.40 ± 0.27 | −0.9 |
| May ask about patience, answers 8 | 23.42 | 23.73 ± 0.27 | +1.1 |
| Random order, 9 questions, answers 5 | 36.41 | 36.12 ± 0.32 | −0.9 |
| Random order, 9 questions, answers 8 | 25.49 | 25.79 ± 0.28 | +1.1 |
| Random order, 12 questions, answers 5 | 44.20 | 44.42 ± 0.34 | +0.6 |
| Random order, 12 questions, answers 8 | 32.06 | 31.69 ± 0.30 | −1.2 |

- Tie ranges: 8 policies that break ties at random all land inside the reported ranges, and policies built to reach each end hit the reported ends exactly.
- Results are the same under Python hash seeds 0, 1 and 7.
- The README's results table and its claims (patience never better, the opening question, $40.50, $174) match the code.

Found and fixed: one rounding error in the README's loss table. Customer F loses exactly $177.50 a year with the low-rate card. Floating-point error stored it as 177.4999..., so the table said $177. The table now rounds to cents first, then to whole dollars with halves rounded up, so the cell says $178. No other cell changed, and no result in `adviser.py` changed.

Also: the README now says the model uses 15% for answers that are too high. The data say 15.8%, which rounds to 16%, but the model's three shares have to add up to 100%.

One more number from the tie check. Plans that are best for people who answer 8 differ only in how they break ties. Eight of them, breaking ties at random, cost people who stop at 5 between $29.46 and $39.89 a year, against $23.66 for the 50/50 plan. Planning only for the patient person is costly when the tie-breaking is careless.

### 2026-12-14. b, part 1: other horizons and splits

New: `experiments/model.py`, the adviser with settings that can change. At the default settings it gives exactly what `adviser.py` gives: `tests/test_model.py` checks the answer chances, the losses, the choices and the patience counts. `experiments/patience_flip.py` runs the comparisons. Every loss below is computed two ways, by the planner from its beliefs and by following its choices type by type, and the script stops if they differ. None differed. At one changed setting (3 or 6 questions, 30% patient, spending answers 70% right, patience question 90% right), 60,000 simulated people per patience also agree with the exact numbers.

Result: asking about patience never helped. Not at any pair of limits from 1 to 9 questions (36 pairs), and not at any split from 10% to 90% patient. With 9 useful questions, answering 10 is the same as answering 9. At no point before the short limit did it beat the best card question.

| Setting | Knows | Plans for the mix | May ask | Worth knowing | Gain from asking | Better at | Opens with |
|---|---:|---:|---:|---:|---:|---|---|
| answers 5 or 8 | $23.54 | $23.54 | $23.54 | $0.0000 | $0.0000 | 0 of 5,806 | spend |
| answers 3 or 6 | $24.24 | $24.24 | $24.24 | $0.0012 | $0.0000 | 0 of 237 | months |
| answers 4 or 8 | $23.87 | $23.87 | $23.87 | $0.0000 | $0.0000 | 0 of 1,445 | spend |
| answers 5 or 10 | $23.54 | $23.54 | $23.54 | $0.0000 | $0.0000 | 0 of 5,806 | spend |
| answers 1 or 4 | $32.41 | $32.55 | $32.55 | $0.1447 | $0.0000 | 0 of 1 | months |
| answers 3 or 4 | $24.65 | $24.80 | $24.80 | $0.1452 | $0.0000 | 0 of 237 | months |
| answers 4 or 5 | $23.98 | $24.01 | $24.01 | $0.0259 | $0.0000 | 0 of 1,445 | spend |
| answers 5 or 6 | $23.57 | $23.57 | $23.57 | $0.0052 | $0.0000 | 0 of 5,806 | spend |

| Setting | Knows | Plans for the mix | May ask | Worth knowing | Gain from asking | Better at | Opens with |
|---|---:|---:|---:|---:|---:|---|---|
| answers 5 or 8, 10% answer 8 | $23.63 | $23.63 | $23.63 | $0.0000 | $0.0000 | 0 of 5,806 | spend |
| answers 5 or 8, 25% answer 8 | $23.60 | $23.60 | $23.60 | $0.0000 | $0.0000 | 0 of 5,806 | spend |
| answers 5 or 8, 75% answer 8 | $23.48 | $23.48 | $23.48 | $0.0000 | $0.0000 | 0 of 5,806 | spend |
| answers 5 or 8, 90% answer 8 | $23.45 | $23.45 | $23.45 | $0.0000 | $0.0000 | 0 of 5,806 | spend |
| answers 3 or 4, 10% answer 4 | $24.93 | $24.96 | $24.96 | $0.0290 | $0.0000 | 0 of 237 | months |
| answers 3 or 4, 25% answer 4 | $24.83 | $24.90 | $24.90 | $0.0726 | $0.0000 | 0 of 237 | months |
| answers 3 or 4, 50% answer 4 | $24.65 | $24.80 | $24.80 | $0.1452 | $0.0000 | 0 of 237 | months |
| answers 3 or 4, 75% answer 4 | $24.48 | $24.70 | $24.70 | $0.2178 | $0.0000 | 0 of 237 | months |
| answers 3 or 4, 90% answer 4 | $24.38 | $24.53 | $24.53 | $0.1571 | $0.0000 | 0 of 237 | spend |

Why: knowing each person's patience in advance is worth very little here. At most it's 22 cents a year per customer, and usually less than a cent. The patience question can't gain more than that, and it uses up a turn. Early turns are worth much more: the third question alone is worth $4.74 a year, the fifth 65 cents.

Knowing patience is worth little because patient people barely care about the order of the questions. The best first question does depend on how many questions a person answers. With 1 or 2, ask about debt first (months with a balance, or balance size). With 3, debt or spending first are equally good. With 4 or more, ask about spending first (the broad question ties with it). But with 4 or more questions, every first question is within 62 cents of the best, and with 6 or more, within 13 cents. So the adviser can order the questions for the impatient people, and the patient people lose almost nothing.

Loss after each first question, against the best first question, for people who answer that many questions (default settings):

| Questions answered | Best loss | Extra loss for each first question |
|---:|---:|---|
| 1 | $40.50 | months +$0.00, size +$0.00, full +$32.08, spend +$32.08, food +$32.08, broad +$32.08, points +$32.08, savings +$32.08, travel +$32.08 |
| 2 | $29.74 | months +$0.00, size +$0.00, spend +$4.86, broad +$6.21, travel +$8.82, full +$10.76, food +$10.76, points +$10.76, savings +$10.76 |
| 3 | $25.00 | months +$0.00, spend +$0.00, size +$0.00, travel +$0.94, broad +$1.93, points +$3.27, full +$3.50, food +$4.58, savings +$4.74 |
| 4 | $24.31 | spend +$0.00, broad +$0.00, months +$0.29, size +$0.29, travel +$0.39, full +$0.50, points +$0.54, food +$0.60, savings +$0.60 |
| 5 | $23.66 | spend +$0.00, broad +$0.00, months +$0.04, size +$0.04, travel +$0.04, points +$0.15, full +$0.30, food +$0.36, savings +$0.62 |
| 6 | $23.48 | broad +$0.00, months +$0.00, size +$0.00, travel +$0.00, spend +$0.00, points +$0.03, full +$0.04, food +$0.05, savings +$0.13 |
| 7 | $23.43 | size +$0.00, broad +$0.00, months +$0.00, travel +$0.00, full +$0.00, spend +$0.00, points +$0.01, food +$0.02, savings +$0.03 |
| 8 | $23.42 | spend +$0.00, broad +$0.00, full +$0.00, months +$0.00, travel +$0.00, size +$0.00, points +$0.00, food +$0.00, savings +$0.01 |
| 9 | $23.42 | savings +$0.00, full +$0.00, months +$0.00, spend +$0.00, food +$0.00, broad +$0.00, travel +$0.00, size +$0.00, points +$0.00 |

Worth knowing each person's patience, in cents a year per customer, for every pair of limits (50/50):

| Short \ long | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.00 | 0.00 | 14.47 | 1.76 | 0.00 | 0.00 | 0.00 | 0.00 |
| 2 |  | 0.00 | 14.52 | 1.76 | 0.06 | 0.04 | 0.00 | 0.00 |
| 3 |  |  | 14.52 | 1.81 | 0.12 | 0.04 | 0.00 | 0.00 |
| 4 |  |  |  | 2.59 | 0.28 | 0.03 | 0.00 | 0.00 |
| 5 |  |  |  |  | 0.52 | 0.12 | 0.00 | 0.00 |
| 6 |  |  |  |  |  | 0.06 | 0.01 | 0.00 |
| 7 |  |  |  |  |  |  | 0.00 | 0.00 |
| 8 |  |  |  |  |  |  |  | 0.00 |

Knowing patience is worth the most when patient people answer only 4 or 5 questions, because then the order matters to them too and the plan has to compromise. With 3 or 4 questions and 75% answering 4, it's worth 22 cents.

Left for b: other answer accuracies (spending answers, how far debt answers lean low, the patience question itself) and other customer shares.
