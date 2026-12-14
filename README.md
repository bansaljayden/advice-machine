# Advice machine

A small model of an adviser that has to choose which questions to ask before it recommends a credit card.

People won't answer every question. Some will answer 5 and some will answer 8, and the adviser doesn't know which kind of person it's talking to. So the order of the questions matters.

## Files

- `matrix.py` builds the loss matrix. Rows are kinds of customers and columns are kinds of cards. Each cell is how many dollars a year that customer loses with that card instead of the best card for them.
- `adviser.py` is the adviser. It keeps a belief about which customer it's talking to and how patient they are, and updates it with Bayes' rule after every answer. When the person stops, it recommends the card with the lowest expected loss. The script compares several ways of choosing questions.

## Run it

Python 3.10 or newer. No packages needed.

```
python matrix.py
python adviser.py
```

This is a work in progress, and every number in it is an assumption.
