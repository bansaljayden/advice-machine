"""How likely do people think it is that they'll need $2,000 for an unexpected expense in the next month?

Counts the answers in the New York Fed's credit survey from 2023 on, for everybody, for people with card
debt, and for the ones among them who are at least 90% sure they could come up with the $2,000. Writes
next_month.csv. The survey file isn't in this repo: get "frbny-sce-credit-access-public-microdata" from
https://www.newyorkfed.org/microeconomics/sce/credit-access under the terms posted there.

Run: python evidence/next_month.py microdata.xlsx     (needs openpyxl)
"""

import csv
import os
import sys

import openpyxl

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "next_month.csv")
FROM = 202301
SURE = 90
NEED, COULD, CARD = "N24", "N25", "N1_1"   # the chance of needing it, the chance of coming up with it, and having card debt


def read(path):
    rows = openpyxl.load_workbook(path, read_only=True)["Data"].iter_rows(min_row=2, values_only=True)
    names = next(rows)
    at = [names.index(k) for k in ("date", "weight", NEED, COULD, CARD)]
    out = []
    for r in rows:
        date, weight, need, could, card = (r[i] for i in at)
        if int(date) >= FROM and weight and need not in (None, ""):
            out.append((float(weight), float(need), None if could in (None, "") else float(could), card is not None and float(card) == 1))
    return out


def middle(pairs, q=0.5):
    """The answer at this point when the answers are in order and each counts by its weight."""
    pairs, half, so_far = sorted(pairs), q * sum(w for _, w in pairs), 0
    for x, w in pairs:
        so_far += w
        if so_far >= half:
            return x


def counts(rows):
    pairs = [(need, w) for w, need, _, _ in rows]
    total = sum(w for _, w in pairs)
    share = lambda test: round(sum(w for x, w in pairs if test(x)) / total, 4)
    return {"answers": len(pairs), "average": round(sum(x * w for x, w in pairs) / total, 2),
            "quarter": middle(pairs, 0.25), "middle": middle(pairs), "three_quarters": middle(pairs, 0.75),
            "says_0": share(lambda x: x == 0), "says_5_or_less": share(lambda x: x <= 5), "says_50": share(lambda x: x == 50), "says_50_or_more": share(lambda x: x >= 50)}


def main(path):
    rows = read(path)
    groups = {"everybody": rows, "card debt": [r for r in rows if r[3]],
              "card debt and sure of the $2,000": [r for r in rows if r[3] and r[2] is not None and r[2] >= SURE]}
    table = [{"who": who, **counts(some)} for who, some in groups.items()]
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(table)
    for row in table:
        print(row)


if __name__ == "__main__":
    main(sys.argv[1])
