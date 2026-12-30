"""The Federal Reserve asked the families of its 2007 survey again in 2009. Is the number people say they need
for emergencies a steady one? What if they had paid their card just before the crash? And did the families who
said a higher number run into more trouble?

NOTES.md (ssss, tttt and uuuu) has the rules, and what was counted after the results is in after_the_results().
fourth_check() has what an outside reader asked for.
Writes asked_twice.csv: each figure, who it's for, how many families that is, and the range from drawing the
families again. Every family is in the file five times, with missing answers filled in differently, so each
figure is the average of five.

The survey isn't in this repo. It's public: the full file (scf2009ps.zip, Stata) and the summary file
(rscfp2009panels.zip) are at https://www.federalreserve.gov/econres/scf_2009p.htm

Run: python evidence/asked_twice.py p09pi6.dta rscfp2009panel.dta     (about 15 seconds, needs pandas)
"""

import csv
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
COPIES, DRAWS, SEED = 5, 2000, 2009
LEAST = 100            # dollars: smaller amounts count as this where logs or ratios are taken
CLOSE, FAR = 0.25, 3   # within a quarter of the first number, and more than three times as high or less than a third
INTEREST = 0.14 * 2    # about what cards charged then, for two years
NO_LIMIT = -1          # the survey's code. No card at all, or no bank card, is 0 or -2
FELL = 0.8             # income at least a fifth lower
INVESTED = ["CDS09", "NMMF09", "STOCKS09", "BOND09", "SAVBND09"]     # outside retirement plans
ASIDE = ("nothing set aside", "a month's income set aside")
TODAY = 0.22 * 2       # the same at about what cards charge now
TAKES = {"under a tenth": (0, 0.1), "a tenth to three tenths": (0.1, 0.3), "three tenths or more": (0.3, np.inf)}     # of what's in the bank
SAID = ((500, 1500), (1500, 3500), (3500, 7500), (7500, 15000), (15000, 35000), (35000, np.inf))     # 2009 dollars


def load(full_path, summary_path):
    import pandas as pd
    full = pd.read_stata(full_path, convert_categoricals=False, columns=[
        "YY1", "Y1", "P9001", "P0901", "X7187", "J7187", "P7187", "K7187", "X09206", "P09206", "P09207", "X414", "X432", "P09903"])
    short = pd.read_stata(summary_path, convert_categoricals=False, columns=[
        "Y1", "WGT09", "LIQ07", "LIQ09", "CCBAL07", "INCOME07", "INCOME09", "NORMINC07", "NORMINC09", "AGE07", "HOUSECL07", "KIDS07",
        "MARRIED07", "USPELL07", "USPELL09", *INVESTED])
    d = full.merge(short, on="Y1", validate="1:1").sort_values(["YY1", "Y1"])
    return [people(c) for _, c in d.groupby(d.Y1 % 10)]


def people(c):
    """One of the five copies. Amounts are in the dollars of their own year; `then` turns those of 2007 into 2009 dollars."""
    c = {k: c[k].to_numpy(float) for k in c}
    owes = c["X09206"] > 0
    then = np.median(c["CCBAL07"][owes] / c["X09206"][owes])
    limit = np.where(c["P09207"] == NO_LIMIT, np.inf, np.maximum(c["P09207"], 0))
    return {"weight": c["WGT09"], "then": then, "number": np.maximum(c["X7187"], 0), "number_later": np.maximum(c["P7187"], 0),
            "given": c["J7187"] == 0, "given_later": c["K7187"] == 0, "same_person": (c["P9001"] == 1) & (c["P0901"] == 1),
            "cash": c["LIQ07"] / then, "cash_later": c["LIQ09"], "owed": np.maximum(c["X09206"], 0), "owed_later": np.maximum(c["P09206"], 0),
            "month": np.maximum(c["INCOME07"], 0) / then / 12, "normal": c["NORMINC07"] / then, "normal_later": c["NORMINC09"],
            "pays_in_full": c["X432"] == 1, "bank_limit": c["X414"], "limit_later": limit, "invested_later": sum(c[k] for k in INVESTED),
            "known": [c["AGE07"], c["HOUSECL07"] == 1, c["KIDS07"] > 0, c["MARRIED07"] == 1, c["USPELL07"] > 0],
            "trouble": {"out of work": c["USPELL09"] > 0, "income down by a fifth": c["INCOME09"] < FELL * c["INCOME07"], "unusually high spending": c["P09903"] == 1}}


def groups(p):
    keeper = (p["owed"] > 0) & ~p["pays_in_full"] & (p["cash"] > p["month"])
    first = keeper & (p["cash"] - p["month"] >= p["owed"])
    return {"keepers": keeper, "first kind": first, "second kind": keeper & ~first}


def ranks(x, w):
    """Each person's place from 0 to 1, for every row of weights. Ties share the middle of their places."""
    _, place, n = np.unique(x, return_inverse=True, return_counts=True)
    order = np.argsort(place, kind="stable")
    held = np.add.reduceat(w[:, order], np.concatenate([[0], np.cumsum(n)[:-1]]), axis=1)
    return ((np.cumsum(held, 1) - held / 2) / held.sum(1, keepdims=True))[:, place]


def together(x, y, w):
    """The rank correlation of x and y."""
    w = w / w.sum(1, keepdims=True)
    x, y = (r - (w * r).sum(1, keepdims=True) for r in (ranks(x, w), ranks(y, w)))
    return (w * x * y).sum(1) / np.sqrt((w * x * x).sum(1) * (w * y * y).sum(1))


def slope(y, xs, w):
    """How much y moves with the first of xs when the others stay where they are."""
    x = np.column_stack([*xs, np.ones(len(y))]).astype(float)
    k = x.shape[1]
    squares = (w @ (x[:, :, None] * x[:, None]).reshape(len(y), -1)).reshape(-1, k, k)
    return np.linalg.solve(squares, (w @ (x * y[:, None]))[..., None])[:, 0, 0]


def split(first, second, xs, w):
    """Of the differences between people in two answers: the part that goes with xs, the part that's the same person's both times, and
    the part that's neither."""
    x, y, total = np.column_stack([*xs, np.ones(len(first))]).astype(float), np.column_stack([first, second]), w.sum(1)
    sums = lambda a, b: (w @ (a[:, :, None] * b[:, None]).reshape(len(first), -1)).reshape(-1, a.shape[1], b.shape[1])
    both, cross = sums(y, y), sums(x, y)
    rest = (both - np.linalg.solve(sums(x, x), cross).transpose(0, 2, 1) @ cross) / total[:, None, None]
    apart = (both[:, 0, 0] + both[:, 1, 1]) / 2 / total - ((w @ y / total[:, None]) ** 2).mean(1)
    left, steady = (rest[:, 0, 0] + rest[:, 1, 1]) / 2, rest[:, 0, 1]
    return 1 - left / apart, steady / apart, (left - steady) / apart


def share(flag, among, w):
    return (w[:, among] @ flag[among].astype(float)) / w[:, among].sum(1)


def middle(x, among, w):
    order = np.flatnonzero(among)[np.argsort(x[among])]
    held = np.cumsum(w[:, order], 1)
    return x[order][(held >= held[:, -1:] / 2).argmax(1)]


def logs(x):
    return np.log(np.maximum(x, LEAST))


def steady(p, w):
    """ssss. Returns name, who, how many families, and the figure for every row of weights."""
    asked = p["same_person"] & p["given"] & p["given_later"]
    first, second = logs(p["number"] * p["then"]), logs(p["number_later"])
    cash, normal = (logs(p[k + "_later"]) - logs(p[k] * p["then"]) for k in ("cash", "normal"))
    apart = np.abs(second - first)
    ratio = np.exp(second - first)
    out = []
    for who, among in (("everybody", asked), ("keepers", asked & groups(p)["keepers"])):
        n, v = among.sum(), w[:, among]
        for what, a, b in (("the number", "number", "number_later"), ("cash", "cash", "cash_later"), ("normal income", "normal", "normal_later")):
            out.append((f"steady: {what}", who, n, together(p[a][among], p[b][among], v)))
        out.append(("within a quarter of the first number", who, n, share((ratio <= 1 + CLOSE) & (ratio >= 1 - CLOSE), among, w)))
        out.append(("more than three times as high, or less than a third", who, n, share(apart > np.log(FAR), among, w)))
        out.append(("follows the bank: change on change", who, n, slope((second - first)[among], [cash[among], normal[among]], v)))
        out.append(("follows the bank: across families", who, n, slope(first[among], [logs(p["cash"] * p["then"])[among], logs(p["normal"] * p["then"])[among]], v)))
    kind = groups(p)["first kind"]
    for aside, bills in zip(ASIDE, (0, p["month"])):
        after = p["cash"] - p["owed"] - bills
        yes, later = after >= p["number"], after >= p["number_later"] / p["then"]
        out.append((f"the number says pay, {aside}", "first kind", (asked & kind).sum(), share(yes, asked & kind, w)))
        out.append((f"yes turns to no, {aside}", "first kind", (asked & kind & yes).sum(), share(~later, asked & kind & yes, w)))
        out.append((f"no turns to yes, {aside}", "first kind", (asked & kind & ~yes).sum(), share(later, asked & kind & ~yes, w)))
    says, half = p["cash"] - p["owed"] >= p["number"], p["owed_later"] <= p["owed"] / 2
    a, b = p["given"] & kind & says, p["given"] & kind & ~says
    out += [("owes half or less two years later, the number says pay", "first kind", a.sum(), share(half, a, w)),
            ("owes half or less two years later, the number says keep", "first kind", b.sum(), share(half, b, w)),
            ("the gap between those two", "first kind", (a | b).sum(), share(half, a, w) - share(half, b, w))]
    return out


def still_owed(p):
    """The part of what a family could have paid in 2007 that it still owes in 2009. Paid then, it would be gone from the bank and off the card."""
    return np.minimum(np.minimum(p["owed"], p["cash"] - p["month"]), p["owed_later"])


def crash(p, w):
    """tttt. What if they'd paid all that can go in 2007 and the rest went as it did?"""
    gone = still_owed(p)
    borrow, room = gone > p["cash_later"], p["limit_later"] >= p["owed_later"] - p["cash_later"]
    out = []
    for who in ("first kind", "second kind"):
        among = groups(p)[who]
        n = among.sum()
        for what, flag in (("still owes some of what they'd have paid", gone > 0), ("has to borrow some back", borrow),
                           ("has to borrow some back, with the interest saved still there", gone > p["cash_later"] + INTEREST * gone),
                           ("stuck", borrow & ~room), ("below a month, as it went", p["cash_later"] < p["month"]),
                           ("below a month, if they'd paid", p["cash_later"] - gone < p["month"])):
            out.append((what, who, n, share(flag, among, w)))
        out.append(("that many more below a month", who, n, out[-1][3] - out[-2][3]))
    known = p["bank_limit"] > 0
    out.append(("half the limit or less two years later", "had a bank card with a limit", known.sum(), share(p["limit_later"] <= p["bank_limit"] / 2, known, w)))
    return out


def unused_cards(p):
    """Who had a bank card with a limit and owed nothing both times, and everybody's limit in 2009 as a share of the one in 2007."""
    had = p["bank_limit"] > 0
    return had & (p["owed"] == 0) & (p["owed_later"] == 0), p["limit_later"] / np.where(had, p["bank_limit"], np.nan)


def no_room(p, w):
    """The chance that a family's card can't give the money back, if its limit had changed like the ones of cards with nothing on them.
    Someone without a known limit in 2007 counts as having room."""
    unused, kept = unused_cards(p)
    order = np.flatnonzero(unused)[np.argsort(kept[unused])]
    below = np.concatenate([np.zeros((len(w), 1)), np.cumsum(w[:, order], 1)], 1) / w[:, order].sum(1)[:, None]
    needs = np.nan_to_num((p["owed_later"] - p["cash_later"]) / np.where(p["bank_limit"] > 0, p["bank_limit"], np.nan))
    return below[:, np.searchsorted(kept[order], needs, side="left")]


def alike(p, who):
    """Their number first, and then what the adviser knows about them."""
    return [x[who] for x in (logs(p["number"]), logs(p["month"] * 12), logs(p["cash"]), *p["known"])]


def knows(p, w):
    """uuuu. How much more likely each kind of trouble is for a family that says twice as much, with what the adviser knows held fixed."""
    who = p["given"]
    xs = alike(p, who)
    trouble = {**p["trouble"], "any of the three": np.any(list(p["trouble"].values()), axis=0)}
    out = []
    for name, flag in trouble.items():
        out.append((f"trouble: {name}", "number given", who.sum(), share(flag, who, w)))
        out.append((f"trouble when they say twice as much: {name}", "number given", who.sum(), np.log(2) * slope(flag[who].astype(float), xs, w[:, who])))
    first, says, borrow = groups(p)["first kind"] & who, p["cash"] - p["owed"] >= p["number"], still_owed(p) > p["cash_later"]
    a, b = first & says, first & ~says
    return out + [("has to borrow some back, the number says pay", "first kind", a.sum(), share(borrow, a, w)),
                  ("has to borrow some back, the number says keep", "first kind", b.sum(), share(borrow, b, w)),
                  ("that much more often when it says keep", "first kind", first.sum(), share(borrow, b, w) - share(borrow, a, w))]


def after_the_results(p, w):
    asked, kinds = p["same_person"] & p["given"] & p["given_later"], groups(p)
    first, second = p["number"] * p["then"], p["number_later"]
    out = [("the same dollars both times", "everybody", asked.sum(), share(p["number"] == second, asked, w))]
    for low, high in SAID:
        among = asked & (first >= low) & (first < high)
        out.append((f"the middle second answer when the first was ${low:,} or more" + (f" and under ${high:,}" if high < np.inf else ""), "everybody", among.sum(), middle(second, among, w)))
    situation = [*(logs(p[k] * p["then"]) for k in ("normal", "cash")), *(logs(p[k + "_later"]) for k in ("normal", "cash")), *p["known"]]
    for who, among in (("everybody", asked), ("keepers", asked & kinds["keepers"])):
        for what, x in zip(("their situation", "the person, the same both times", "neither"), split(logs(first)[among], logs(second)[among], [s[among] for s in situation], w[:, among])):
            out.append((f"why the numbers differ: {what}", who, among.sum(), x))
    for aside, bills in zip(ASIDE, (0, p["month"])):
        after, among = p["cash"] - p["owed"] - bills, asked & kinds["first kind"]
        out.append((f"the answer turns either way, {aside}", "first kind", among.sum(), share((after >= p["number"]) != (after >= second / p["then"]), among, w)))
    gone, had, (unused, kept) = still_owed(p), p["bank_limit"] > 0, unused_cards(p)
    none_left = no_room(p, w)
    for who in ("first kind", "second kind"):
        among, borrow = kinds[who], gone > p["cash_later"]
        n, v = among.sum(), w[:, among]
        out += [("has to borrow some back, with what they have in CDs, funds, stocks and bonds counted", who, n, share(gone > p["cash_later"] + p["invested_later"], among, w)),
                ("dollars to borrow back, the middle one who has to", who, (among & borrow).sum(), middle(gone - p["cash_later"], among & borrow, w)),
                ("interest saved in two years, average", who, n, INTEREST * share(gone, among, w)), ("interest saved in two years, middle", who, n, INTEREST * middle(gone, among, w)),
                ("stuck, if their limit had gone the way of cards with nothing on them", who, n, (v * none_left[:, among] * borrow[among]).sum(1) / v.sum(1))]
    out += [("twice the limit or more two years later", "had a bank card with a limit", had.sum(), share(p["limit_later"] >= 2 * p["bank_limit"], had, w)),
            ("half the limit or less two years later", "owed nothing both times", unused.sum(), share(kept <= 0.5, unused, w)),
            ("no card or no limit left two years later", "owed nothing both times", unused.sum(), share(kept == 0, unused, w))]
    return out


def somebody_elses(says, later, w):
    """How often the answer turns when each family gets the later number of another one, picked by weight. later: would this family (row) still have
    what that one (column) needs?"""
    turned = (says[:, None] != later).astype(float)
    np.fill_diagonal(turned, 0)
    return ((w @ turned) * w).sum(1) / (w.sum(1) ** 2 - (w * w).sum(1))


def fourth_check(p, w):
    kinds, gone, asked = groups(p), still_owed(p), p["same_person"] & p["given"] & p["given_later"]
    takes = p["owed"] / np.maximum(p["cash"], 1)
    out = []
    for name, (low, high) in TAKES.items():
        among = kinds["first kind"] & (takes >= low) & (takes < high)
        out.append((f"has to borrow some back, the card takes {name} of the bank money", "first kind", among.sum(), share(gone > p["cash_later"], among, w)))
    for who in ("first kind", "second kind"):
        among = kinds[who]
        for name, there in (("with the interest and what they have in CDs, funds, stocks and bonds counted", p["cash_later"] + INTEREST * gone + p["invested_later"]),
                            ("with the interest at today's rates still there", p["cash_later"] + TODAY * gone), ("and they keep $500 in the bank", p["cash_later"] - 500),
                            ("and they keep half a month's income in the bank", p["cash_later"] - p["month"] / 2)):
            out.append((f"has to borrow some back, {name}", who, among.sum(), share((gone > 0) & (gone > there), among, w)))
    trouble = np.any(list(p["trouble"].values()), axis=0).astype(float)
    for who in ("keepers", "first kind"):
        among = kinds[who] & p["given"]
        out.append(("trouble when they say twice as much: any of the three", who, among.sum(), np.log(2) * slope(trouble[among], alike(p, among), w[:, among])))
    among = asked & kinds["first kind"]
    for aside, bills in zip(ASIDE, (0, p["month"])):
        after = (p["cash"] - p["owed"] - bills)[among]
        out.append((f"the answer turns with somebody else's later number, {aside}", "first kind", among.sum(),
                    somebody_elses(after >= p["number"][among], after[:, None] >= p["number_later"][among] / p["then"], w[:, among])))
    out.append(("steady: the number against the bank money of the same year", "number given", p["given"].sum(), together(p["number"][p["given"]], p["cash"][p["given"]], w[:, p["given"]])))
    return out


PARTS = steady, crash, knows, after_the_results, fourth_check


def figures(copies, draws=DRAWS, seed=SEED, step=250):
    """Every figure with its range. The same families are drawn in all five copies."""
    n, rng = len(copies[0]["weight"]), np.random.default_rng(seed)
    rows = [np.ones((1, n))] + [rng.multinomial(n, np.full(n, 1 / n), size=min(step, draws - d)).astype(float) for d in range(0, draws, step)]
    parts = [[f(p, r * p["weight"]) for r in rows] for p in copies for f in PARTS]
    out = []
    for f in range(len(PARTS)):
        mine = parts[f::len(PARTS)]
        for k, (what, who, _, _) in enumerate(mine[0][0]):
            each = np.mean([np.concatenate([part[k][3] for part in copy]) for copy in mine], axis=0)
            size = np.mean([copy[0][k][2] for copy in mine])
            low, high = np.percentile(each[1:], [2.5, 97.5]) if draws else (np.nan, np.nan)
            out.append({"what": what, "who": who, "families": round(size), "figure": each[0], "low": low, "high": high})
    return out


def predictions(f):
    """Which predictions in NOTES.md held. Where one names two groups or two ways, it only holds if both do. f: figure by what and who."""
    both, kinds = ("everybody", "keepers"), ("first kind", "second kind")
    trouble = [f[f"trouble when they say twice as much: {k}", "number given"] for k in ("out of work", "income down by a fifth", "unusually high spending", "any of the three")]
    held = {"ssss": [all(0.35 <= f["steady: the number", who] <= 0.60 for who in both),
                     all(f["steady: the number", who] < min(f["steady: cash", who], f["steady: normal income", who]) for who in both),
                     f["within a quarter of the first number", "keepers"] < 1 / 3,
                     all(f["follows the bank: change on change", who] < 0.15 and f["follows the bank: across families", who] > 0.25 for who in both),
                     all(f[f"yes turns to no, {aside}", kinds[0]] >= 0.25 for aside in ASIDE),
                     f["the gap between those two", kinds[0]] < 0.10],
            "tttt": [0.08 <= f["has to borrow some back", kinds[0]] <= 0.20, f["stuck", kinds[0]] < 0.05, 0.20 <= f["has to borrow some back", kinds[1]] <= 0.40,
                     f["below a month, as it went", kinds[0]] >= 1 / 3, f["that many more below a month", kinds[0]] <= 0.10,
                     f["half the limit or less two years later", "had a bank card with a limit"] < 0.20],
            "uuuu": [max(trouble[:3]) < 0.02, trouble[3] < 0.02, f["that much more often when it says keep", kinds[0]] <= 0.10]}
    return {test: [bool(h) for h in each] for test, each in held.items()}


if __name__ == "__main__":
    out = figures(load(*sys.argv[1:3]))
    with open(os.path.join(HERE, "asked_twice.csv"), "w", newline="", encoding="utf-8") as f:
        write = csv.DictWriter(f, fieldnames=list(out[0]), lineterminator="\n")
        write.writeheader()
        write.writerows({**r, **{k: f"{r[k]:.4f}" for k in ("figure", "low", "high")}} for r in out)
    for r in out:
        print(f"{r['what']} | {r['who']} ({r['families']}): {r['figure']:.3f} ({r['low']:.3f} to {r['high']:.3f})")
    print(predictions({(r["what"], r["who"]): r["figure"] for r in out}))
