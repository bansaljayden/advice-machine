"""If you pay your card down, does the bank take it away?

The New York Fed's credit survey asks the same people up to four times, four months apart, if a lender closed one of
their accounts or lowered a limit in the past year. This compares people who paid a card down with people who owed as
much and didn't. The rules are in NOTES.md ("Rules for zzzz"). Writes cut_off.csv. The survey file isn't in this repo,
and next_month.py says where to get it.

Run: python evidence/cut_off.py microdata.xlsx     (needs numpy, pandas and openpyxl, about a minute)
"""

import csv
import os
import sys

import numpy as np
import pandas as pd

import if_they_asked as asked
from comeback import credit_survey, draws, ratio

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cut_off.csv")
HAPPENED = {"a closed account or a lower limit": "either", "a closed account": "closed", "a lower limit": "cut"}
OWED = {"owes nothing": (0, 1), "owes under $1,000": (1, 1000), "owes $1,000 or more": (1000, np.inf)}


def read(path):
    d = credit_survey(path).drop_duplicates(["family", "when"])
    d = d.merge(asked.read(path)[["family", "when", "score"]], on=["family", "when"])
    d["closed"] = d["N14_2"]
    d["either"] = ((d["closed"] == 1) | (d["cut"] == 1)).astype(float).where(d["closed"].notna() & d["cut"].notna())
    return d


def in_a_row(d, times):
    """What each person said at this many interviews in a row, four months apart, if they owed $1,000 or more at the first."""
    out = d[d["card"] >= asked.OWES][["family", "when", "weight", "N1_1", "score", "card", "closed", "cut", "either"]]
    for k in range(1, times):
        later = d[["family", "when", "card", "closed", "cut", "either"]].assign(when=d["when"] - 4 * k)
        out = out.merge(later, on=["family", "when"], suffixes=("", str(k + 1)))
    return out[out["card2"].notna()].assign(paid=lambda x: x["card2"] <= x["card"] / 2).reset_index(drop=True)


def like(r, y, paid):
    """The average of y for the ones who paid, for the others, and the gap. The others count so that their debts and credit scores look like those of the ones who paid."""
    r = r.assign(y=np.asarray(y, float), paid=np.asarray(paid, bool))[lambda x: x["y"].notna()]
    cell = (r["score"].fillna(0) * 3 + np.digitize(r["card"], asked.DEBTS[1:-1], right=True)).astype(int).to_numpy()
    code, picked = draws(r["family"])
    w, y, paid = r["weight"].to_numpy(), r["y"].to_numpy(), r["paid"].to_numpy()

    def count(each):
        p, py, o, oy = (np.stack([each(x * (cell == c)) for c in np.unique(cell)]) for x in (w * paid, w * y * paid, w * ~paid, w * y * ~paid))
        here = (p > 0) & (o > 0)
        theirs, others = (py * here).sum(0) / (p * here).sum(0), (p * here * np.divide(oy, o, out=np.zeros_like(oy), where=o > 0)).sum(0) / (p * here).sum(0)
        return theirs, others, theirs - others

    one, many = count(lambda x: x.sum()), count(lambda x: picked @ np.bincount(code, x, picked.shape[1]))
    return int(paid.sum()), int((~paid).sum()), [(float(a), *np.percentile(b, (2.5, 97.5))) for a, b in zip(one, many)]


def new(r, what, before, after):
    """Of the people who said before that neither had happened, 1 if this one has by the later interview."""
    return r[what + after].where(r["either" + before] == 0)


def main(path):
    d, out = read(path), []

    def row(when, who, what, n, others, v):
        out.append(dict(zip(("when", "who", "what", "people", "others", "value", "low", "high"), (when, who, what, n, others, *map(float, v)))))

    def held_against(when, r, paid, before, after, name="paid it down"):
        for what, column in HAPPENED.items():
            n, others, three = like(r, new(r, column, before, after), paid)
            for who, v in zip((name, "the others", "the gap" if name == "paid it down" else "the gap, " + name), three):
                row(when, who, "something new: " + what, n, others, v)

    three = in_a_row(d, 3)
    held_against("the four months after they paid", three, three["paid"], "2", "3")
    all_of_it = three[(three["card2"] == 0) | ~three["paid"]].reset_index(drop=True)
    held_against("the four months after they paid", all_of_it, all_of_it["paid"], "2", "3", "owes nothing any more")
    two = in_a_row(d, 2)
    held_against("the four months in which they paid", two, two["paid"], "", "2")
    part = three[(three["card2"] > 0) | ~three["paid"]].reset_index(drop=True)
    held_against("the four months after they paid", part, part["paid"], "2", "3", "paid part of it")
    held_against("the four months in which they paid, three interviews in a row", three, three["paid"], "", "2")
    n, others, v = like(three, three["either"], three["paid"])
    for who, x in zip(("paid it down", "the others", "the gap"), v):
        row("the year before they paid", who, "a closed account or a lower limit", n, others, x)
    has = d[(d["N1_1"] == 1) & d["either"].notna() & d["card"].notna()]
    for who, (low, high) in OWED.items():
        some = has[(has["card"] >= low) & (has["card"] < high)]
        for what, column in HAPPENED.items():
            row("the past year", "has a card and " + who, what, some["family"].nunique(), "", ratio(some, some[column] == 1, np.ones(len(some))))
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        table = csv.DictWriter(f, fieldnames=list(out[0]), lineterminator="\n")
        table.writeheader()
        table.writerows({k: round(v, 5) if isinstance(v, float) else v for k, v in r.items()} for r in out)
    for r in out:
        print(f"{r['when']} | {r['who']} | {r['what']} | {r['people']} {r['others']} | {100 * r['value']:.1f} ({100 * r['low']:.1f} to {100 * r['high']:.1f})")


if __name__ == "__main__":
    main(sys.argv[1])
