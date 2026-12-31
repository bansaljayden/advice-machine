"""How often does an answer change sides when nobody says anything?

The New York Fed's spending survey asks the same people up to three times, four months apart, what they'd do with 10%
more income: save it, spend it or pay down debts. An adviser that shows somebody something and then sees a new answer
has to beat what happens here. What people owe, and the weights, come from the credit survey with the same people.
The rules are in NOTES.md ("Rules for yyyy"). Writes on_its_own.csv. The survey files aren't in this repo: both are
free at newyorkfed.org/microeconomics/sce, under "Household Spending" and "Credit Access".

Run: python evidence/on_its_own.py spending.xlsx credit.xlsx     (needs numpy, pandas and openpyxl, about a minute)
"""

import csv
import itertools
import os
import sys

import numpy as np
import pandas as pd

import if_they_asked as credit
from comeback import draws, ratio

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "on_its_own.csv")
FIRM = 50
MORE, LESS = ("qsp12", 0), ("qsp13", 1)        # 10% more income, 10% less. The number says which of the three percents is savings; the last one is always debt
PATTERNS = np.array(list(itertools.product((0, 1), repeat=3)))     # three answers in a row, 1 is debts first


def read(path):
    import openpyxl
    book = openpyxl.load_workbook(path, read_only=True)
    rows = book["Data"].iter_rows(min_row=2, values_only=True)
    names = next(rows)
    keep = ["userid", "date", "qsp12n", "qsp13new"] + [f"{q}a_{k}" for q in ("qsp12", "qsp13") for k in (1, 2, 3)]
    at = [names.index(k) for k in keep]
    d = pd.DataFrame([[r[i] for i in at] for r in rows], columns=keep).apply(pd.to_numeric, errors="coerce")
    book.close()
    d["when"] = d["date"] // 100 * 12 + d["date"] % 100
    return d.rename(columns={"userid": "family", "qsp12n": "qsp12", "qsp13new": "qsp13"}).drop_duplicates(["family", "when"])


def lean(d, question):
    """The percent for debts less the percent for savings. The first three choices are all of it in one box."""
    name, savings = question
    x = d[[f"{name}a_{k}" for k in (1, 2, 3)]].fillna(0).to_numpy(float).copy()
    for k in (1, 2, 3):
        x[d[name] == k] = 100 * np.eye(3)[k - 1]
    counts = d[name].notna() & (abs(x.sum(1) - 100) < 0.5)
    return pd.Series(x[:, 2] - x[:, savings], d.index).where(counts)


def answers(spending, owing, question):
    """Everyone's answers to one question, with what they owe from the credit interview two months before their first one, or else two months after."""
    a = spending.assign(x=lean(spending, question))[["family", "when", "x"]].dropna().sort_values(["family", "when"])
    first = a.groupby("family", as_index=False)["when"].min()
    near = [first.merge(owing.assign(when=owing["when"] - k)[["family", "when", "weight", "card", "find"]], on=["family", "when"]) for k in (-2, 2)]
    return a.merge(pd.concat(near).drop_duplicates("family").drop(columns="when"), on="family")


def in_a_row(a, *gaps):
    """Each answer with the ones this many months later, for the people who gave them all."""
    out = a
    for k in gaps:
        out = out.merge(a[["family", "when", "x"]].assign(when=a["when"] - k).rename(columns={"x": f"x{k}"}), on=["family", "when"])
    return out.reset_index(drop=True)


def ones(r):
    return np.ones(len(r))


def changed(r, a, b):
    """Of the ones with a side both times, the share on the other side."""
    both = r[(r[a] != 0) & (r[b] != 0)]
    return both, np.sign(both[a]) != np.sign(both[b])


def steady(three):
    """How much of the differences between people is steady: the link between the first and second answers times the one between the second and third, over the first and third."""
    code, picked = draws(three["family"])
    w, x = three["weight"].to_numpy(), three[["x", "x4", "x8"]].to_numpy() / 100

    def share(each):
        total, mean = each(w), [each(w * x[:, i]) for i in range(3)]
        cov = lambda i, j: each(w * x[:, i] * x[:, j]) / total - mean[i] * mean[j] / total ** 2
        link = lambda i, j: cov(i, j) / np.sqrt(cov(i, i) * cov(j, j))
        return link(0, 1) * link(1, 2) / link(0, 2), link(0, 1), link(1, 2), link(0, 2)

    many = share(lambda v: picked @ np.bincount(code, v, picked.shape[1]))
    return [(v, *np.percentile(m, (2.5, 97.5))) for v, m in zip(share(np.sum), many)]


def fit(counts, turns=2000):
    """For each row of counts (one for each of PATTERNS): the share who put debts first for real, how often a real view goes from savings to debts
    in four months and from debts to savings, and how often an answer shows the wrong side."""
    counts = np.atleast_2d(counts) / np.atleast_2d(counts).sum(1, keepdims=True)
    p, to_debts, to_savings, wrong = (np.full(len(counts), v) for v in (0.5, 0.1, 0.1, 0.15))
    real, slips = PATTERNS, (PATTERNS[:, None] != PATTERNS[None]).sum(2)        # what was said, against what's real
    for _ in range(turns):
        start = np.where(real[:, 0], p[:, None], 1 - p[:, None])
        step = lambda i: np.where(real[:, i], np.where(real[:, i + 1], 1 - to_savings[:, None], to_savings[:, None]),
                                  np.where(real[:, i + 1], to_debts[:, None], 1 - to_debts[:, None]))
        both = (start * step(0) * step(1))[:, None] * wrong[:, None, None] ** slips * (1 - wrong[:, None, None]) ** (3 - slips)
        both = both / both.sum(2, keepdims=True) * counts[:, :, None]
        path = both.sum(1)
        moves = lambda a, b: sum((path * ((real[:, i] == a) & (real[:, i + 1] == b))).sum(1) for i in (0, 1))
        p, wrong = (path * real[:, 0]).sum(1), (both * slips).sum((1, 2)) / 3
        to_debts, to_savings = moves(0, 1) / (moves(0, 0) + moves(0, 1)), moves(1, 0) / (moves(1, 0) + moves(1, 1))
    return np.array([p, to_debts, to_savings, wrong])


def no_side(counts):
    """Another way to get the same answers: some people have no steady side and say either one each time, and the rest always say the same. For each row of counts:
    the share with no steady side, how often those say debts first, and the shares that always put savings and always put debts first."""
    counts = np.atleast_2d(counts) / np.atleast_2d(counts).sum(1, keepdims=True)
    never, once, twice, always = (counts[:, PATTERNS.sum(1) == k].mean(1) for k in range(4))
    debts = twice / (once + twice)
    share = once / (debts * (1 - debts) ** 2)
    return np.array([share, debts, never - share * (1 - debts) ** 3, always - share * debts ** 3])


def fitted(three):
    sided = three[(three[["x", "x4", "x8"]] != 0).all(axis=1)]
    pattern = (sided[["x", "x4", "x8"]].to_numpy() > 0) @ np.array([4, 2, 1])
    code, picked = draws(sided["family"])
    each = np.zeros((picked.shape[1], 8))
    np.add.at(each, (code, pattern), sided["weight"].to_numpy())
    ranges = lambda way, many: [(v, *np.percentile(m, (2.5, 97.5))) for v, m in zip(way(each.sum(0))[:, 0], way(picked[:many] @ each))]
    return sided, ranges(fit, 400), ranges(no_side, None), each.sum(0) / each.sum()


def main(spending, owing):
    out = []

    def row(who, what, r, v):
        out.append(dict(zip(("who", "what", "people", "value", "low", "high"), (who, what, r["family"].nunique(), *map(float, v)))))

    spending, owing = read(spending), credit.read(owing)
    groups = {"owes $1,000 or more": lambda a: a[a["card"] >= credit.OWES], "everybody": lambda a: a,
              "owes, and at least 90% sure of finding $2,000": lambda a: a[(a["card"] >= credit.OWES) & (a["find"] >= credit.SURE)]}
    for question, sides in ((MORE, ("savings", "debts")), (LESS, ("savings", "borrowing"))):
        everyone = answers(spending, owing, question)
        for who, some in groups.items():
            a = some(everyone)
            who += "" if question == MORE else ", 10% less income"
            first = a.groupby("family").head(1)
            for side, sign in zip(sides, (-1, 1)):
                row(who, f"{side} first", first, ratio(first, np.sign(first["x"]) == sign, ones(first)))
            two = in_a_row(a, 4)
            both, other = changed(two, "x", "x4")
            row(who, "changed sides in four months", both, ratio(both, other, ones(both)))
            for (here, there), sign in zip((sides, sides[::-1]), (-1, 1)):
                r = two[np.sign(two["x"]) == sign]
                row(who, f"from {here} to {there} in four months", r, ratio(r, np.sign(r["x4"]) == -sign, ones(r)))
            for name, which in (("a firm answer", abs(both["x"]) >= FIRM), ("an answer that isn't firm", abs(both["x"]) < FIRM)):
                row(who, f"{name} changed sides in four months", both[which], ratio(both[which], other[which], ones(both[which])))
            three = in_a_row(a, 4, 8).groupby("family").head(1).reset_index(drop=True)
            sided = three[(three[["x", "x4", "x8"]] != 0).all(axis=1)]
            four = sum((np.sign(sided[a]) != np.sign(sided[b])).astype(float) for a, b in (("x", "x4"), ("x4", "x8"))) / 2
            eight = (np.sign(sided["x"]) != np.sign(sided["x8"])).astype(float)
            row(who, "three answers: changed sides in four months", sided, ratio(sided, four, ones(sided)))
            row(who, "three answers: changed sides in eight months", sided, ratio(sided, eight, ones(sided)))
            row(who, "three answers: eight months less four", sided, ratio(sided, eight - four, ones(sided)))
            for what, v in zip(("the steady share", "link of the first and second", "link of the second and third", "link of the first and third"), steady(three)):
                row(who, what, three, v)
            turned = three[(three["x"] < 0) & (three["x4"] > 0)]
            for what, sign in ((f"went from {sides[0]} to {sides[1]}: back at {sides[0]} the next time", -1), (f"went from {sides[0]} to {sides[1]}: still {sides[1]} the next time", 1)):
                row(who, what, turned, ratio(turned, np.sign(turned["x8"]) == sign, ones(turned)))
            again = three[(three["x"] < 0) & (three["x4"] < 0)]
            for how, least in (("", 0), (", by 50 points or more both times", FIRM), (", all of it both times", 100)):
                r = again[(again["x"] <= -least) & (again["x4"] <= -least)]
                row(who, f"after the results: {sides[0]} twice in a row{how}: {sides[1]} the next time", r, ratio(r, r["x8"] > 0, ones(r)))
            if question == LESS:
                continue
            size = abs(both["x"])
            for name, which in (("all of it in one box", size == 100), ("a split by 50 to 99 points", (size >= FIRM) & (size < 100))):
                row(who, f"after an outside check: {name} changed sides in four months", both[which], ratio(both[which], other[which], ones(both[which])))
            row(who, "after an outside check: the other side four months later, of everybody", two, ratio(two, np.sign(two["x"]) * np.sign(two["x4"]) == -1, ones(two)))
            _, slips, none, seen = fitted(three)
            for what, v in zip(("debts first for real", "a real view goes from savings to debts in four months", "a real view goes from debts to savings in four months", "an answer shows the wrong side"), slips):
                row(who, "model: " + what, sided, v)
            for what, v in zip(("no steady side", "how often they say debts first", "always savings first", "always debts first"), none):
                row(who, "after the results, another model: " + what, sided, v)
            for p, v in zip(PATTERNS, seen):
                row(who, "three answers: " + ", ".join(sides[k] for k in p), sided, (v, v, v))
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        table = csv.DictWriter(f, fieldnames=list(out[0]), lineterminator="\n")
        table.writeheader()
        table.writerows({k: round(v, 5) if isinstance(v, float) else v for k, v in r.items()} for r in out)
    for r in out:
        print(f"{r['who']} | {r['what']} | {r['people']} | {r['value']:.3f} ({r['low']:.3f} to {r['high']:.3f})")


if __name__ == "__main__":
    main(*sys.argv[1:3])
