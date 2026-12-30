"""Would the money be there? What people who owe on a card expect, and what happens.

The New York Fed's credit survey asks the same people up to four times, four months apart. Part 1 sets the chance that
people gave for getting a card or a higher limit beside what they got when they asked later. Part 2 looks at people who
paid a card down: did they then say that it's harder to come up with $2,000? The rules are in NOTES.md ("Rules for
wwww"). Writes if_they_asked.csv. The survey file isn't in this repo, and next_month.py says where to get it. The parts
of the table that start with "after the results" weren't in the rules.

Run: python evidence/if_they_asked.py microdata.xlsx     (needs numpy, pandas and openpyxl, about a minute)
"""

import csv
import os
import sys

import numpy as np
import pandas as pd

from comeback import draws, ratio

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "if_they_asked.csv")
THINGS = {"a new card": 1, "a higher limit": 4}
OWES = 1000
SURE = 90
ANSWERS = [-1, 24.99, 49.99, 74.99, 89.99, 99.99, 100]     # under 25, 25 to 49, 50 to 74, 75 to 89, 90 to 99, 100
DEBTS = [0, 3000, 10000, np.inf]
HOW_SURE = {"said under 50%": (0, 50), "said 50% to 79%": (50, 80), "said 80% or more": (80, 101)}


def read(path):
    import openpyxl
    book = openpyxl.load_workbook(path, read_only=True)
    rows = book["Data"].iter_rows(min_row=2, values_only=True)
    names = next(rows)
    keep = ["userid", "date", "weight", "N1_1", "N2_1", "N22", "N24", "N25"] + [f"{n}_{k}" for n in ("N4", "N9", "N21") for k in THINGS.values()]
    at = [names.index(k) for k in keep]
    d = pd.DataFrame([[r[i] for i in at] for r in rows], columns=keep)
    book.close()
    d[keep[1:]] = d[keep[1:]].apply(pd.to_numeric, errors="coerce")
    d["when"] = d["date"] // 100 * 12 + d["date"] % 100
    d["card"] = d["N2_1"].clip(lower=0).where(d["N1_1"] == 1, d["N1_1"].map({0: 0.0}))
    return d.rename(columns={"userid": "family", "N22": "score", "N24": "need", "N25": "find"})[lambda x: x["weight"] > 0].drop_duplicates(["family", "when"])


def asked_later(d, k):
    """The first time someone says they've asked for this, with their last guess from before: at most a year earlier, when they hadn't asked in the past year."""
    guess = d[d[f"N21_{k}"].notna() & (d[f"N4_{k}"] == 0)][["family", "when", "weight", "card", "score", f"N21_{k}"]].rename(columns={f"N21_{k}": "guess"})
    got = d[(d[f"N4_{k}"] == 1) & d[f"N9_{k}"].isin((1, 2, 3))][["family", "when", f"N9_{k}"]].rename(columns={"when": "then", f"N9_{k}": "answer"})
    both = guess.merge(got, on="family")
    both = both[(both["then"] > both["when"]) & (both["then"] - both["when"] <= 12)].sort_values(["family", "then", "when"])
    first = both.groupby("family")["then"].transform("min")
    return both[both["then"] == first].groupby("family").tail(1).assign(thing=k)


def ones(r):
    return np.ones(len(r))


def said(guess, ends):
    return (guess >= ends[0]) & (guess < ends[1])


def guesses(r, add, who):
    some, everything = r["answer"].isin((1, 2)), r["answer"] == 1
    add(who, r, "the average guess", ratio(r, r["guess"] / 100, ones(r)))
    add(who, r, "got all or part of it", ratio(r, some, ones(r)))
    add(who, r, "got all of it", ratio(r, everything, ones(r)))
    add(who, r, "the guess less the share who got all or part", ratio(r, r["guess"] / 100 - some, ones(r)))
    for name, ends in HOW_SURE.items():
        which = said(r["guess"], ends)
        add(who + ", " + name, r[which], "turned down", ratio(r[which], ~some[which], ones(r[which])))
    add(who, r, "turned down, under 50% less 80% or more", apart(r, ~some, r["guess"] < 50, r["guess"] >= 80))


def apart(r, y, a, b):
    """The share in one group less the share in another, with the same people drawn for both."""
    w = r["weight"].to_numpy()
    code, picked = draws(r["family"])
    each = lambda x: picked @ np.bincount(code, np.asarray(x, float) * w, picked.shape[1])
    one = lambda x: (np.asarray(x, float) * w).sum()
    share = lambda f, g: f(y & g) / f(g)
    many = share(each, a) - share(each, b)
    return share(one, a) - share(one, b), *np.percentile(many, (2.5, 97.5))


def asked_or_not(d, k, ends=(0, 101)):
    """Everyone who owes and gave a guess, beside what the people who asked got when they put their own credit score in the same range.
    ends: only the ones whose guess is in this range."""
    owes = d[(d["card"] >= OWES) & d["score"].notna()].sort_values("when")
    gave = owes[owes[f"N21_{k}"].notna()].groupby("family").head(1)
    gave = gave[said(gave[f"N21_{k}"], ends)]
    got = owes[(owes[f"N4_{k}"] == 1) & owes[f"N9_{k}"].isin((1, 2, 3))].groupby("family").head(1)
    r = pd.concat([gave.assign(gave=1), got.assign(gave=0)])
    code, picked = draws(r["family"])
    w, one, score = r["weight"].to_numpy(), r["gave"].to_numpy() == 1, r["score"].to_numpy()
    guess, some = r[f"N21_{k}"].fillna(0).to_numpy() / 100, r[f"N9_{k}"].isin((1, 2)).to_numpy()

    def both(each):
        theirs, like = each(one * guess) / each(one), 0
        for s in range(1, 7):
            like = like + each(one & (score == s)) * each(~one & (score == s) & some) / each(~one & (score == s))
        return theirs, like / each(one), theirs - like / each(one)

    many = both(lambda x: picked @ np.bincount(code, x * w, picked.shape[1]))
    return int(one.sum()), int((~one).sum()), [(a, *np.percentile(b, (2.5, 97.5))) for a, b in zip(both(lambda x: (x * w).sum()), many)]


def ten_points(r, score):
    """How many points fewer are turned down when the guess is 10 points higher: a straight line, with the score they gave held fixed or not."""
    r = r[r["score"].notna()].reset_index(drop=True)
    same = r["thing"].astype(str) + (r["score"].astype(int).astype(str) if score else "")
    x = np.c_[r["guess"] / 100, pd.get_dummies(same, dtype=float)]
    w, no = r["weight"].to_numpy(), (r["answer"] == 3).to_numpy(float)
    code, picked = draws(r["family"])
    left, right = np.zeros((picked.shape[1], x.shape[1], x.shape[1])), np.zeros((picked.shape[1], x.shape[1]))
    np.add.at(left, code, w[:, None, None] * x[:, :, None] * x[:, None, :])
    np.add.at(right, code, (w * no)[:, None] * x)
    line = lambda a, b: -0.1 * (np.linalg.pinv(a) @ b)[0]
    many = [line(np.tensordot(p, left, 1), p @ right) for p in picked.astype(float)]
    return len(r), (line(left.sum(0), right.sum(0)), *np.percentile(many, (2.5, 97.5)))


def in_a_row(d, before=0, after=4):
    """Two interviews four months apart by people who owe at the first, with a third one before them or after them if it's asked for."""
    out = d[d["card"] >= OWES]
    for k in sorted({4, before, after} - {0}):
        out = out.merge(d[["family", "when", "card", "find", "need"]].assign(when=d["when"] - k), on=["family", "when"], suffixes=("", str(k) if k > 0 else "_before"))
    return out.assign(paid=out["card4"] <= out["card"] / 2).reset_index(drop=True)


def like(r, y, first):
    """The average of y for the ones who paid, for the others, and the gap. The others count so that their first answers and debts look like those of the ones who paid."""
    r = r.assign(y=np.asarray(y, float), first=np.asarray(first, float))[lambda x: x["y"].notna() & x["first"].notna()]
    cell = (np.digitize(r["first"], ANSWERS[1:-1], right=True) * 3 + np.digitize(r["card"], DEBTS[1:-1], right=True)).astype(int)
    code, picked = draws(r["family"])
    w, y, paid = r["weight"].to_numpy(), r["y"].to_numpy(), r["paid"].to_numpy()

    def count(many):
        table = np.zeros((picked.shape[1], 18, 4))
        for i, (x, who) in enumerate(((w, paid), (w * y, paid), (w, ~paid), (w * y, ~paid))):
            np.add.at(table[:, :, i], (code[who], cell[who]), x[who])
        s = np.tensordot(picked, table, 1) if many else table.sum(axis=0)[None]
        here = (s[:, :, 0] > 0) & (s[:, :, 2] > 0)
        p, py, o, oy = (np.where(here, s[:, :, i], 0) for i in range(4))
        theirs = py.sum(1) / p.sum(1)
        others = (p * np.divide(oy, o, out=np.zeros_like(oy), where=o > 0)).sum(1) / p.sum(1)
        return theirs, others, theirs - others

    return int(paid.sum()), int((~paid).sum()), [(a[0], *np.percentile(b, (2.5, 97.5))) for a, b in zip(count(False), count(True))]


def main(path):
    d, out = read(path), []
    row = lambda part, who, what, n, others, v: out.append({"part": part, "who": who, "what": what, "people": n, "others": others, "value": v[0], "low": v[1], "high": v[2]})
    asked = {thing: asked_later(d, k) for thing, k in THINGS.items()}
    asked["either"] = pd.concat(asked.values())
    for thing, r in asked.items():
        for who, some in (("owes $1,000 or more", r[r["card"] >= OWES]), ("everybody", r)):
            guesses(some, lambda group, rows, what, v: row(f"asked for {thing}", group, what, len(rows), "", v), who)
    for thing, k in THINGS.items():
        n, others, three = asked_or_not(d, k)
        for what, v in zip(("the average guess", "what people with the same score got", "the guess less what they got"), three):
            row(f"asked or not, {thing}", "owes $1,000 or more", what, n, others, v)

    def paid_down(name, r, y, first, what):
        n, others, three = like(r, y, first)
        for who, v in zip(("paid it down", "the others", "the gap"), three):
            row(name, who, what, n, others, v)

    two = in_a_row(d)
    change = two["find4"] - two["find"]
    paid_down("four months later", two, change, two["find"], "change in the chance of finding $2,000")
    paid_down("four months later", two, two["need4"] - two["need"], two["need"], "change in the chance of needing $2,000")
    paid_down("four months later", two, (change <= -10).astype(float).where(change.notna()), two["find"], "the chance of finding it fell by 10 points or more")
    sure = two[two["find"] >= SURE]
    paid_down("four months later", sure, (sure["find4"] >= SURE).astype(float).where(sure["find4"].notna()), sure["find"], "was at least 90% sure and still is")
    three = in_a_row(d, before=-4)
    paid_down("the four months before", three, three["find"] - three["find_before"], three["find_before"], "change in the chance of finding $2,000")
    three = in_a_row(d, after=8)
    paid_down("eight months later", three, three["find8"] - three["find"], three["find"], "change in the chance of finding $2,000")

    for thing, r in asked.items():
        for name, ends in HOW_SURE.items():
            some = r[(r["card"] >= OWES) & said(r["guess"], ends)]
            for what, y in (("the average guess", some["guess"] / 100), ("got all or part of it", some["answer"] != 3)):
                row(f"after the results: asked for {thing}", "owes $1,000 or more, " + name, what, len(some), "", ratio(some, y, ones(some)))
    for thing, k in THINGS.items():
        for name, ends in HOW_SURE.items():
            n, others, three = asked_or_not(d, k, ends)
            for what, v in zip(("the average guess", "what people with the same score got"), three):
                row(f"after the results: asked or not, {thing}", "owes $1,000 or more, " + name, what, n, others, v)
    owes = asked["either"][asked["either"]["card"] >= OWES]
    for what, held in (("turned down, for 10 points more in the guess", False), ("the same, with the same credit score", True)):
        n, v = ten_points(owes, held)
        row("after the results: asked for either", "owes $1,000 or more", what, n, "", (-v[0], -v[2], -v[1]))
    for name, some in (("second amount known", two["card4"].notna()), ("paid all of it", ~two["paid"] | (two["card4"] == 0)), ("owes under $3,000", two["card"] < 3000),
                       ("owes $3,000 to $10,000", (two["card"] >= 3000) & (two["card"] < 10000)), ("owes $10,000 or more", two["card"] >= 10000)):
        n, others, three = like(two[some], change[some], two["find"][some])
        row("after the results: four months later", f"the gap, {name}", "change in the chance of finding $2,000", n, others, three[2])
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        table = csv.DictWriter(f, fieldnames=list(out[0]), lineterminator="\n")
        table.writeheader()
        table.writerows({k: round(v, 5) if isinstance(v, float) else v for k, v in r.items()} for r in out)
    for r in out:
        print(f"{r['part']} | {r['who']} | {r['what']} | {r['people']} {r['others']} | {r['value']:.3f} ({r['low']:.3f} to {r['high']:.3f})")


if __name__ == "__main__":
    main(sys.argv[1])
