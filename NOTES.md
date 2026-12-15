# Notes

Working notes: what was tried, the numbers, and what they mean. Every new number is checked two ways (an exact calculation plus brute force or simulation), and any disagreement is written down here.

## Next

- [x] a. Tests for `matrix.py` and `adviser.py`: Bayes updates against brute force, exact scores against simulation, tie ranges.
- [ ] b. Does "asking about patience never helps" survive other answer accuracies, other splits than 50/50, other horizons (3 or 6, 4 or 8, 5 or 10) and other customer shares? Find where it flips.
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
