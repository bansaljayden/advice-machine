"""Does a card that was paid off fill up again? And do the savings that paid it come back?

Two surveys ask the same people again. The Census Bureau's Survey of Income and Program Participation asks what
they have in the bank and what they owe on cards every December, up to four years in a row. The New York Fed's
credit survey asks what they owe on cards up to three times, four months apart. The rules are in NOTES.md
("Rules for mmmm"). Rows marked "after" were added once the first results were in, and the ones marked "after the
outside checks" compare them with student loans and with similar families. The third one took wrong answers out. The
fourth one asks how often families would have used up the rest of the money if they'd paid, in ordinary years.
Writes comeback.csv.

Neither survey file is in this repo. Put pu2018_csv.zip to pu2025_csv.zip from
https://www.census.gov/programs-surveys/sipp/data/datasets.html in one folder. next_month.py says where to get
the other one.

Run: python evidence/comeback.py folder microdata.xlsx     (needs numpy, pandas and openpyxl, a minute or two)
"""

import csv
import os
import sys
import zipfile
from multiprocessing import Pool

import numpy as np
import pandas as pd

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "comeback.csv")
YEARS = range(2018, 2026)
CHECKS = (2020, 2021)      # the Decembers after the government sent people checks
DRAWS = 2000
CAP = 25000
SWAPPED = 202010           # from this survey on, "none of these" and "cut my limit" have changed places in the file
THEIRS = (0, 1, 3)         # nothing to answer, answered, or follows from another answer
KINDS = ("CHK", "SAV", "MM")
BANK = [who + kind + "VAL" for kind in KINDS for who in ("TJS", "TJO", "TO")]
CARD = ["TJSCCDEBTVAL", "TOCCDEBTVAL"]
FLAGS = (["AOWN_" + k for k in KINDS] + ["A" + who + "OWN" + k for k in KINDS for who in ("JS", "JO", "O")]
         + ["A" + c[1:] for c in BANK + CARD] + ["AJSCCDEBT", "AOCCDEBT"])
LOANS = ["TJSEDDEBTVAL", "TOEDDEBTVAL"]
LOAN_FLAGS = ["A" + c[1:] for c in LOANS] + ["AJSEDDEBT", "AOEDDEBT", "ADEBT_ED"]
IDS = ["SSUID", "PNUM", "ERESIDENCEID", "MONTHCODE", "ERELRPE", "WPFINWGT", "TPTOTINC", "TAGE", "EEDENROLL"]
ALIKE = 20                 # how many similar families each one is held against
RATE = 0.22                # about what cards charge now
TAKES = {"under a tenth": (0, 0.1), "a tenth to three tenths": (0.1, 0.3), "three tenths or more": (0.3, np.inf)}     # of what's in the bank


def one_file(path):
    """December's answers from the person the home is listed under and their spouse or partner, and what each made."""
    z = zipfile.ZipFile(path)
    december, made = [], []
    with z.open([n for n in z.namelist() if n.endswith(".csv")][0]) as f:
        for c in pd.read_csv(f, sep="|", usecols=IDS + BANK + CARD + FLAGS + LOANS + LOAN_FLAGS, dtype={"SSUID": str, "ERESIDENCEID": str}, chunksize=100_000):
            made.append(c.groupby(["SSUID", "PNUM"])["TPTOTINC"].agg(["sum", "count"]))
            december.append(c[(c["MONTHCODE"] == 12) & c["ERELRPE"].between(1, 6)])
    made = pd.concat(made).groupby(level=[0, 1]).sum()
    d = pd.concat(december, ignore_index=True)
    d["month"] = (made["sum"] / made["count"]).reindex(pd.MultiIndex.from_frame(d[["SSUID", "PNUM"]])).to_numpy()
    return d.assign(december=int(os.path.basename(path)[2:6]) - 1)


def people(folder):
    with Pool(8) as pool:
        return pd.concat(pool.map(one_file, [os.path.join(folder, f"pu{y}_csv.zip") for y in YEARS]), ignore_index=True)


def families(d):
    """One row for each family and December. A family is one or two people, and it's a new one when they change."""
    d = d.assign(card=d[CARD].fillna(0).sum(axis=1), bank=d[BANK].fillna(0).sum(axis=1), theirs=d[FLAGS].isin(THEIRS).all(axis=1),
                 loans=d[LOANS].fillna(0).sum(axis=1), settled=d[LOAN_FLAGS].isin(THEIRS).all(axis=1) & (d["TAGE"] >= 30) & (d["EEDENROLL"] != 1),
                 head=d["ERELRPE"].isin((1, 2)), weight=d["WPFINWGT"].where(d["ERELRPE"].isin((1, 2)), 0)).sort_values("PNUM")
    f = d.groupby(["december", "SSUID", "ERESIDENCEID"]).agg(
        who=("PNUM", lambda p: "-".join(map(str, p))), size=("PNUM", "size"), heads=("head", "sum"), card=("card", "sum"), bank=("bank", "sum"),
        month=("month", "sum"), weight=("weight", "sum"), theirs=("theirs", "all"), loans=("loans", "sum"), settled=("settled", "all")).reset_index()
    f = f[(f["heads"] == 1) & (f["size"] <= 2)]
    f["family"] = f["SSUID"] + " " + f["who"]
    return f[["family", "december", "card", "bank", "month", "weight", "theirs", "loans", "settled"]]


def in_a_row(f, n):
    """The families with their own answers n Decembers in a row: card1, card2, ..., bank1, bank2, ..., the first one's weight, and a
    month's income as month, month2, ..."""
    f = f[f["theirs"]].drop_duplicates(["family", "december"])
    out = f.rename(columns={"card": "card1", "bank": "bank1"})
    for k in range(1, n):
        later = f[["family", "december", "card", "bank", "month"]].rename(columns={c: f"{c}{k + 1}" for c in ("card", "bank", "month")})
        out = out.merge(later.assign(december=later["december"] - k), on=["family", "december"])
    return out[out["weight"] > 0].reset_index(drop=True)


def draws(family, seed=2026):
    """How many times each family is picked, in each of 2,000 draws of as many families as there are."""
    code, names = pd.factorize(family)
    return code, np.random.default_rng(seed).multinomial(len(names), np.full(len(names), 1 / len(names)), size=DRAWS).astype(float)


def ratio(rows, top, bottom, weight=None):
    """The sum of one over the sum of the other, with the middle 95% of the draws."""
    w = rows["weight"].to_numpy() if weight is None else weight
    top, bottom = np.asarray(top, float) * w, np.asarray(bottom, float) * w
    code, picked = draws(rows["family"])
    each = lambda x: picked @ np.bincount(code, x, picked.shape[1])
    many = each(top) / each(bottom)
    return top.sum() / bottom.sum(), *np.percentile(many, (2.5, 97.5))


def middle(rows, x, weight=None):
    w = rows["weight"].to_numpy() if weight is None else weight
    x = np.asarray(x, float)
    order = np.argsort(x, kind="stable")
    code, picked = draws(rows["family"])
    at = lambda each: x[order][np.argmax(np.cumsum(each, axis=-1) >= each.sum(axis=-1, keepdims=True) / 2, axis=-1)]
    many = np.concatenate([at(picked[i:i + 100][:, code[order]] * w[order]) for i in range(0, DRAWS, 100)])
    return float(at(w[order][None])[0]), *np.percentile(many, (2.5, 97.5))


def back(rows, a, b, c, weight=None):
    """What fell from a to b and how much of it is back by c: in dollars, with each family kept between none and all, and three quarters or more."""
    fell, rose = (rows[a] - rows[b]).to_numpy(float), (rows[c] - rows[b]).to_numpy(float)
    return {"back": ratio(rows, rose, fell, weight), "back, none to all": ratio(rows, np.clip(rose, 0, fell), fell, weight),
            "three quarters is back": ratio(rows, rose >= 0.75 * fell, np.ones(len(rows)), weight)}


def together(rows, n, weight=None):
    """How n Decembers of card debt move together, one year apart, two years apart and so on. The first is for everybody, the rest for the draws."""
    w = rows["weight"].to_numpy() if weight is None else weight
    y = np.minimum(rows[[f"card{k}" for k in range(1, n + 1)]].to_numpy(float), CAP)
    pairs = [(i, j) for i in range(n) for j in range(i + 1, n)]
    each = np.column_stack([w] + [w * y[:, i] for i in range(n)] + [w * y[:, i] * y[:, j] for i, j in pairs])
    code, picked = draws(rows["family"])
    totals = np.vstack([each.sum(axis=0), picked @ np.column_stack([np.bincount(code, x, picked.shape[1]) for x in each.T])])
    mean, apart = totals[:, 1:n + 1] / totals[:, :1], [[] for _ in range(n)]
    for k, (i, j) in enumerate(pairs):
        apart[j - i].append(totals[:, n + 1 + k] / totals[:, 0] - mean[:, i] * mean[:, j])
    return [np.mean(x, axis=0) for x in apart[1:]]


def spread(many):
    return many[0], *np.percentile(many[1:], (2.5, 97.5))


def left_after_a_year(rows, weight=None):
    """The share of a real change in card debt that's still there a year later. A slip in one December doesn't count, and neither does a
    family's usual amount."""
    one, two, three = together(rows, 4, weight)
    return spread((two - three) / (one - two))


def left_if_no_usual_amount(rows, n, weight=None):
    """The same from fewer years, if nobody has a usual amount. If they do, it's too high."""
    apart = together(rows, n, weight)
    return spread(apart[1] / apart[0])


def gap_left(kept, paid, weight=None):
    """How much less the ones who paid owe a year later, over how much less they owed right after."""
    both = pd.concat([kept.assign(sign=1.0), paid.assign(sign=-1.0)], ignore_index=True)
    w = both["weight"].to_numpy() if weight is None else np.ones(len(both))
    code, picked = draws(both["family"])
    sums = lambda x: np.concatenate([[x.sum()], picked @ np.bincount(code, x, picked.shape[1])])
    gap = {}
    for k in (2, 3):
        y = np.minimum(both[f"card{k}"].to_numpy(float), CAP)
        gap[k] = sum(s * sums(w * y * (both["sign"] == s)) / sums(w * (both["sign"] == s).to_numpy(float)) for s in (1, -1))
    return spread(gap[3] / gap[2])


def others_part(kept, paid, weight=None):
    """The gap between the two gets smaller when the ones who paid owe more again, and when the others pay theirs down later. The second one's part."""
    both = pd.concat([kept.assign(kept=True), paid.assign(kept=False)], ignore_index=True)
    w = both["weight"].to_numpy() if weight is None else np.ones(len(both))
    code, picked = draws(both["family"])
    sums = lambda x: np.concatenate([[x.sum()], picked @ np.bincount(code, x, picked.shape[1])])
    rose = (np.minimum(both["card3"], CAP) - np.minimum(both["card2"], CAP)).to_numpy(float)
    up, down = (sign * sums(w * rose * who) / sums(w * who) for sign, who in ((1, ~both["kept"].to_numpy()), (-1, both["kept"].to_numpy())))
    return spread(down / (up + down))


def most_alike(pool, rows, by):
    """For each row the 20 in the pool that are most like it, by these amounts in logs."""
    a, b = (np.log(np.maximum(x[by].to_numpy(float), 100)) for x in (pool, rows))
    size = np.vstack([a, b]).std(axis=0)
    return np.array([np.argsort((((a - x) / size) ** 2).sum(axis=1), kind="stable")[:ALIKE] for x in b])


def like_them(rows, pool, alike, did, weight=None):
    """How often each row's 20 similar families did something, with the rows and the similar families drawn again."""
    w = rows["weight"].to_numpy() if weight is None else weight
    code, picked = draws(pd.concat([rows["family"], pool["family"]], ignore_index=True))
    mine, theirs = code[:len(rows)], code[len(rows):][alike]
    many = []
    for some in np.array_split(np.vstack([np.ones(picked.shape[1]), picked]), 40):
        near = some[:, theirs]
        got = near.sum(axis=2)
        each = np.divide((near * did).sum(axis=2), got, out=np.zeros_like(got), where=got > 0)
        here = some[:, mine] * w * (got > 0)
        many.append((here * each).sum(axis=1) / here.sum(axis=1))
    return spread(np.concatenate(many))


def without_wrong_answers(cards, loans, weight=None):
    """Someone who says $0 by mistake looks like a debt that was paid and then came back. First, how many of the answers would have to be that
    for student loans to come back as often as they seem to. Then what's left of the gap for cards with as many of those taken out, or half
    as many. When nothing really comes back the gap closes by their share over the share of debts that fell by half or more."""
    both = pd.concat([cards.assign(loan=False), loans.assign(loan=True)], ignore_index=True)
    w = both["weight"].to_numpy() if weight is None else np.ones(len(both))
    code, picked = draws(both["family"])
    sums = lambda x: np.concatenate([[x.sum()], picked @ np.bincount(code, x, picked.shape[1])])
    average = lambda x, among: sums(w * x * among) / sums(w * among)
    one, two, three = (both[f"card{k}"].to_numpy(float) for k in (1, 2, 3))
    loan, fell = both["loan"].to_numpy(), two <= one / 2
    down, came = average(fell, loan), average(three - two >= 0.75 * (one - two), loan & fell)
    by_mistake = came * down * (1 - down) / (1 - down - came * down)
    wrong = by_mistake / (1 - down + by_mistake)
    gap = [average(np.minimum(y, CAP), ~loan & ~fell) - average(np.minimum(y, CAP), ~loan & fell) for y in (two, three)]
    left = lambda s: spread(gap[1] / gap[0] / (1 - s / average(fell, ~loan)))
    return {"how many answers that is": spread(wrong), "share of the gap left for cards with as many taken out": left(wrong),
            "share of the gap left for cards with half as many taken out": left(wrong / 2)}


def adder(survey, out):
    def add(who, rows, what, count, counted="by the rules"):
        for how, weight in (("weighted", None), ("each the same", np.ones(len(rows)))):
            got = count(weight)
            for name, value in (got.items() if isinstance(got, dict) else [(None, got)]):
                out.append({"survey": survey, "counted": counted, "who": who, "what": f"{what}: {name}" if name else what, "how": how,
                            "families": rows["family"].nunique(), "value": value[0], "low": value[1], "high": value[2]})
    return add


def last_time(four):
    """The rules for oooo. Of the families who paid it down between the second December and the third: the ones whose card had filled up in
    the year before that, the ones where it had been there, and how much of it is back by the fourth."""
    out = []
    add = adder("home", out)
    for who, can in (("could clear it", four["bank2"] - four["card2"] >= four["month2"]), ("has that much in the bank", four["bank2"] >= four["card2"])):
        paid = four[can & (four["card2"] >= 1000) & (four["card3"] <= four["card2"] / 2)]
        before = (paid["card1"] <= paid["card2"] / 2).to_numpy()
        fell, rose = (paid["card2"] - paid["card3"]).to_numpy(float), (paid["card4"] - paid["card3"]).to_numpy(float)
        for name, m in (("it had filled up before", before), ("it had been there", ~before)):
            q = paid[m]
            add(f"{who} and paid it down, {name}", q, "three quarters is back", lambda w, q=q, m=m: ratio(q, rose[m] >= 0.75 * fell[m], np.ones(len(q)), w), "by the rules for oooo")
            add(f"{who} and paid it down, {name}", q, "back, none to all", lambda w, q=q, m=m: ratio(q, np.clip(rose, 0, fell)[m], fell[m], w), "by the rules for oooo")

        def apart(top, bottom, weight):
            w = paid["weight"].to_numpy() if weight is None else weight
            code, picked = draws(paid["family"])
            share = [np.concatenate([[(top * w)[m].sum()], picked @ np.bincount(code[m], (top * w)[m], picked.shape[1])])
                     / np.concatenate([[(bottom * w)[m].sum()], picked @ np.bincount(code[m], (bottom * w)[m], picked.shape[1])]) for m in (before, ~before)]
            return spread(share[0] - share[1])
        add(f"{who} and paid it down", paid, "filled up before less been there: three quarters is back", lambda w: apart((rose >= 0.75 * fell).astype(float), np.ones(len(paid)), w), "by the rules for oooo")
        add(f"{who} and paid it down", paid, "filled up before less been there: back, none to all", lambda w: apart(np.clip(rose, 0, fell), fell, w), "by the rules for oooo")
    return out


def compared(f):
    """How much of what comes back could be wrong answers, and what similar families' bank money did."""
    out, three = [], in_a_row(f, 3)
    add = adder("home", out)
    loans = in_a_row(f.assign(card=f["loans"], theirs=f["theirs"] & f["settled"]), 3)
    for who, r in (("owes $1,000 or more on cards", three[three["card1"] >= 1000]),
                   ("owes $1,000 or more on student loans, all 30 or older and out of school", loans[loans["card1"] >= 1000])):
        paid, kept = r[r["card2"] <= r["card1"] / 2], r[r["card2"] > r["card1"] / 2]
        fell, rose = paid["card1"] - paid["card2"], paid["card3"] - paid["card2"]
        add(f"{who}, and it fell by half or more", paid, "owed", lambda w, r=paid: back(r, "card1", "card2", "card3", w), "after the outside checks")
        add(f"{who}, and it fell by half or more", paid, "a quarter or less is back", lambda w, r=paid, x=rose <= 0.25 * fell: ratio(r, x, np.ones(len(r)), w), "after the outside checks")
        add(who, r, "share of the gap left after a year", lambda w, kept=kept, paid=paid: gap_left(kept, paid, w), "after the outside checks")

    owes = three[three["card1"] >= 1000]
    r = owes[owes["bank1"] - owes["card1"] >= owes["month"]]
    paid, kept = r[r["card2"] <= r["card1"] / 2], r[r["card2"] > r["card1"] / 2]
    add("could clear it, owes $1,000 or more, all years", r, "the part of the gap closing that's the others paying theirs down", lambda w: others_part(kept, paid, w), "after the outside checks")
    fell, rose = paid["card1"] - paid["card2"], paid["card3"] - paid["card2"]
    most, few = paid[rose >= 0.75 * fell], paid[rose <= 0.25 * fell]
    came, went = (most["card3"] - most["card2"]).to_numpy(), (most["card1"] - most["card2"]).to_numpy()
    used = (most["bank1"] - most["bank2"]).to_numpy()
    who = "could clear it and paid it down, and three quarters or more is back"
    add(who, most, "their bank had gone down by half to twice what they paid", lambda w: ratio(most, (used >= went / 2) & (used <= 2 * went), np.ones(len(most)), w), "after the outside checks")
    for name, pool in (("never paid it down", kept), ("paid it down, with a quarter or less back", few)):
        alike = most_alike(pool, most, ["bank2", "month2"])
        up = (pool["bank3"] - pool["bank2"]).to_numpy()[alike] >= came[:, None] / 2
        add(who, most, f"the bank of similar families who {name} went up by that much", lambda w, up=up, pool=pool, alike=alike: like_them(most, pool, alike, up, w), "after the outside checks")

    r = owes[owes["bank1"] >= owes["card1"]]
    paid, kept = r[r["card2"] <= r["card1"] / 2], r[r["card2"] > r["card1"] / 2]
    went, used = (paid["card1"] - paid["card2"]).to_numpy(), (paid["bank1"] - paid["bank2"]).to_numpy()
    alike = most_alike(kept, paid, ["bank1", "card1", "month"])
    theirs = (kept["bank1"] - kept["bank2"]).to_numpy()[alike]
    who = "has that much in the bank and paid it down, owes $1,000 or more, all years"
    add(who, paid, "their bank went down by half to twice what they paid", lambda w: ratio(paid, (used >= went / 2) & (used <= 2 * went), np.ones(len(paid)), w), "after the outside checks")
    add(who, paid, "the bank of similar families who didn't pay it down went down by that much",
        lambda w: like_them(paid, kept, alike, (theirs >= went[:, None] / 2) & (theirs <= 2 * went[:, None]), w), "after the outside checks")
    return out


def third_check(f):
    """Student loans that people could have cleared, what's left for cards once wrong answers are taken out, and the year after."""
    out = []
    add = adder("home", out)
    clears = lambda rows: rows[rows["bank1"] - rows["card1"] >= rows["month"]]
    cards, loans = (rows[rows["card1"] >= 1000] for rows in (in_a_row(f, 3), in_a_row(f.assign(card=f["loans"], theirs=f["theirs"] & f["settled"]), 3)))
    not_2022 = lambda rows: rows[rows["december"] + 1 != 2022]     # in late 2022 many people expected their student loans to be cancelled
    for who, r in (("student loans they could clear", clears(loans)), ("student loans they could clear, without December 2022 in the middle", clears(not_2022(loans))),
                   ("student loans, without December 2022 in the middle", not_2022(loans))):
        paid, kept = r[r["card2"] <= r["card1"] / 2], r[r["card2"] > r["card1"] / 2]
        rose, fell = paid["card3"] - paid["card2"], paid["card1"] - paid["card2"]
        add(f"{who}, and it fell by half or more", paid, "three quarters is back", lambda w, r=paid, x=rose >= 0.75 * fell: ratio(r, x, np.ones(len(r)), w), "after the third outside check")
        add(who, r, "share of the gap left after a year", lambda w, kept=kept, paid=paid: gap_left(kept, paid, w), "after the third outside check")
    for who, r in (("everybody's student loans", loans), ("student loans they could clear", clears(loans)), ("student loans, without December 2022 in the middle", not_2022(loans))):
        add(f"cards they could clear against {who}", pd.concat([clears(cards), r]), "if the loans only came back by wrong answers", lambda w, r=r: without_wrong_answers(clears(cards), r, w), "after the third outside check")
    four = in_a_row(f, 4)
    four = clears(four[four["card1"] >= 1000])
    later = four.assign(card2=four["card3"], card3=four["card4"])
    was_paid = four["card2"] <= four["card1"] / 2
    add("could clear it, owes $1,000 or more, four Decembers", four, "the others' part of the gap closing in the year after", lambda w: others_part(later[~was_paid], later[was_paid], w), "after the third outside check")
    return out


def used_up(three):
    """Everyone with more than a month's income in the bank who owes on a card. If they'd paid all that can go that December, would the rest have
    been gone by the next one or the one after? What they'd have paid and still owe then has to come out of what's in the bank then."""
    month = three["month"].clip(lower=0)
    spare = three["bank1"] - month
    r = three[(three["card1"] > 0) & (spare > 0)]
    paid = np.minimum(r["card1"], spare[r.index])
    still = [np.minimum(paid, r[f"card{k}"]) for k in (2, 3)]
    gone = [s > r[f"bank{k}"] for s, k in zip(still, (2, 3))]
    saved = [s * (1 - RATE * years) > r[f"bank{years + 1}"] for s, years in zip(still, (1, 2))]
    return r.assign(clears=spare[r.index] >= r["card1"], takes=r["card1"] / r["bank1"], two_years=gone[1], either=gone[0] | gone[1], saved=saved[0] | saved[1])


def first_stands_in(rows, weight=None):
    """The share of a difference in debt that's left a year later, with the December before standing in for the middle one. A $0 by mistake makes
    the top and the bottom smaller by the same share, so it drops out if those are as common every year. If families drift back to a usual
    amount it's too high. Unlike left_if_no_usual_amount it fits families who are picked by what they owe in the first December."""
    w = rows["weight"].to_numpy() if weight is None else weight
    one, two, three = (np.minimum(rows[f"card{k}"].to_numpy(float), CAP) for k in (1, 2, 3))
    code, picked = draws(rows["family"])
    sums = [np.concatenate([[x.sum()], picked @ np.bincount(code, x, picked.shape[1])]) for x in (w, w * one, w * two, w * three, w * one * two, w * one * three)]
    s, a, b, c, ab, ac = sums
    return spread((ac / s - a * c / s ** 2) / (ab / s - a * b / s ** 2))


def never_paid(cards, loans, weight=None):
    """Of the card debts that were paid down and came back, how many were never paid, if wrong answers explain every student loan that came back,
    and with half as many. What does a debt do next that only looked paid? By the rule in without_wrong_answers it's all still there, unless they
    say $0 again. Or it goes on like the ones that didn't look paid."""
    both = pd.concat([cards.assign(loan=False), loans.assign(loan=True)], ignore_index=True)
    w = both["weight"].to_numpy() if weight is None else np.ones(len(both))
    code, picked = draws(both["family"])
    sums = lambda x: np.concatenate([[x.sum()], picked @ np.bincount(code, x, picked.shape[1])])
    average = lambda x, among: sums(w * x * among) / sums(w * among)
    one, two, three = (both[f"card{k}"].to_numpy(float) for k in (1, 2, 3))
    fell, out = two <= one / 2, {}
    for how in ("all still there", "like the others"):
        parts = {}
        for name, kind in (("cards", ~both["loan"].to_numpy()), ("loans", both["loan"].to_numpy())):
            down = average(fell, kind)
            parts[name] = down, average(three - two >= 0.75 * (one - two), kind & fell) * down, average(three >= 0.75 * one, kind & ~fell)
        down, back, there = parts["loans"]
        odds = back / (1 - down) / (there if how == "like the others" else 1)
        wrong = odds / (1 + odds) if how == "like the others" else odds
        for name, share in (("as many wrong answers", wrong), ("half as many", wrong / 2)):
            down, back, there = parts["cards"]
            unpaid = share / (1 - share) * (1 - down)
            false = unpaid * (there if how == "like the others" else 1 - share)
            out[f"of the ones that came back, {name}, {how}"] = spread(false / back)
            out[f"how many of the rest came back, {name}, {how}"] = spread((back - false) / (down - unpaid))
    return out


def fourth_check(f):
    out = []
    add = adder("home", out)
    cards, loans = in_a_row(f, 3), in_a_row(f.assign(card=f["loans"], theirs=f["theirs"] & f["settled"]), 3)
    r = used_up(cards)
    groups = {"could clear it": r["clears"], "would use all of their extra cash": ~r["clears"],
              **{f"could clear it, and it takes {name} of the bank money": r["clears"] & (r["takes"] >= low) & (r["takes"] < high) for name, (low, high) in TAKES.items()}}
    for who, m in groups.items():
        for what, k in (("within two years", "either"), ("two years later", "two_years")):
            add(who, r[m], f"if they'd paid, the rest would be used up {what}", lambda w, q=r[m], k=k: ratio(q, q[k], np.ones(len(q)), w), "after the fourth outside check")
    for who, m in list(groups.items())[:2]:
        add(who, r[m], "if they'd paid, the rest would be used up within two years, with the interest saved still there", lambda w, q=r[m]: ratio(q, q["saved"], np.ones(len(q)), w), "after the fourth outside check")
    cards, loans = cards[cards["card1"] >= 1000], loans[loans["card1"] >= 1000]
    for who, q in (("could clear it, owes $1,000 or more", cards[cards["bank1"] - cards["card1"] >= cards["month"]]), ("owes $1,000 or more on cards", cards), ("owes $1,000 or more on student loans, all 30 or older and out of school", loans)):
        add(who, q, "left of a difference after a year, going by the year before", lambda w, q=q: first_stands_in(q, w), "after the fourth outside check")
    q = cards[cards["bank1"] - cards["card1"] >= cards["month"]]
    add("could clear it, owes $1,000 or more", q, "share of a real change left after a year, if nobody has a usual amount", lambda w: left_if_no_usual_amount(q, 3, w), "after the fourth outside check")
    add("cards they could clear against everybody's student loans", pd.concat([q, loans]), "never paid", lambda w: never_paid(q, loans, w), "after the fourth outside check")
    return out


def home_survey(f):
    two, three, four = (in_a_row(f, n) for n in (2, 3, 4))
    out = []
    add = adder("home", out)

    checks = lambda rows, n: sum((rows["december"] + k).isin(CHECKS) for k in range(n)) == 0
    for least in (1000, 3000):
        for when in ("all years", "without December 2020 and 2021"):
            some = {n: rows[(rows["card1"] >= least) & (checks(rows, n) if when != "all years" else True)] for n, rows in ((2, two), (3, three))}
            can = {n: rows[rows["bank1"] - rows["card1"] >= rows["month"]] for n, rows in some.items()}
            tag = f"owes ${least:,} or more, {when}"
            for n in (2, 3):
                if len(can[n]):
                    r = can[n]
                    add(f"could clear it, {tag}", r, f"still owes half as much {('a year', 'two years')[n - 2]} later",
                        lambda w, r=r, n=n: ratio(r, r[f"card{n}"] >= r["card1"] / 2, np.ones(len(r)), w))
            for name, r in (("could clear it", can[3]), ("has that much in the bank", some[3][some[3]["bank1"] >= some[3]["card1"]])):
                paid = r[r["card2"] <= r["card1"] / 2]
                fell, left = paid["card1"] - paid["card2"], paid["bank1"] - paid["bank2"]
                used = paid[(left >= fell / 2) & (left <= 2 * fell)]
                kept = r[r["card2"] > r["card1"] / 2]
                if len(paid) and len(used):
                    add(f"{name} and paid it down, {tag}", paid, "card", lambda w, r=paid: back(r, "card1", "card2", "card3", w))
                    add(f"{name} and paid from savings, {tag}", used, "card", lambda w, r=used: back(r, "card1", "card2", "card3", w))
                    add(f"{name} and paid from savings, {tag}", used, "bank", lambda w, r=used: back(r, "bank1", "bank2", "bank3", w))
                    for who, q in (("paid from savings", used), ("didn't pay it down", kept)):
                        net = (q["bank3"] - q["card3"]) - (q["bank2"] - q["card2"])
                        add(f"{name} and {who}, {tag}", q, "middle change in bank less card, the year after", lambda w, q=q, net=net: middle(q, net, w))
    def had_more(rows, n):
        owed, had = rows[[f"card{k}" for k in range(1, n + 1)]], rows[[f"bank{k}" for k in range(1, n + 1)]]
        return rows[(owed.max(axis=1) >= 1000) & (had.mean(axis=1) > owed.mean(axis=1))]
    r4, r3 = had_more(four, 4), had_more(three, 3)
    who = "owed $1,000 or more in one of {} Decembers and had more in the bank"
    add(who.format("four"), r4, "share of a real change left after a year", lambda w: left_after_a_year(r4, w))

    for n, rows, name in ((3, r3, "three"), (4, r4, "four")):
        add(who.format(name), rows, "share of a real change left after a year, if nobody has a usual amount", lambda w, n=n, rows=rows: left_if_no_usual_amount(rows, n, w), "after")
    r = three[(three["card1"] >= 1000) & (three["bank1"] - three["card1"] >= three["month"])]
    paid, kept = r[r["card2"] <= r["card1"] / 2], r[r["card2"] > r["card1"] / 2]
    add("could clear it, owes $1,000 or more, all years", r, "share of the gap in card debt left after a year", lambda w: gap_left(kept, paid, w), "after")
    came = (paid["card3"] - paid["card2"]) / (paid["card1"] - paid["card2"])
    for name, some in (("a quarter or less is back", came <= 0.25), ("between a quarter and three quarters is back", (came > 0.25) & (came < 0.75)), ("three quarters or more is back", came >= 0.75)):
        q = paid[some]
        add("could clear it and paid it down, owes $1,000 or more, all years", paid, name, lambda w, some=some: ratio(paid, some, np.ones(len(paid)), w), "after")
        if len(q):
            who, card, bank = f"could clear it and paid it down, and {name}", q["card3"] - q["card2"], q["bank3"] - q["bank2"]
            add(who, q, "middle change on the card, the year after", lambda w, q=q, card=card: middle(q, card, w), "after")
            add(who, q, "middle change in the bank, the year after", lambda w, q=q, bank=bank: middle(q, bank, w), "after")
            add(who, q, "the bank went up by at least half of what came back", lambda w, q=q, card=card, bank=bank: ratio(q, bank >= card / 2, np.ones(len(q)), w), "after")
    return out


def credit_survey(path):
    import openpyxl
    book = openpyxl.load_workbook(path, read_only=True)
    rows = book["Data"].iter_rows(min_row=2, values_only=True)
    names = next(rows)
    keep = ["userid", "date", "weight", "N1_1", "N2_1", "N9_1", "N9_4", "N14_2", "N14_3", "N14_4"]
    at = [names.index(k) for k in keep]
    d = pd.DataFrame([[r[i] for i in at] for r in rows], columns=keep)
    book.close()
    d[keep[1:]] = d[keep[1:]].apply(pd.to_numeric, errors="coerce")
    d["when"] = d["date"] // 100 * 12 + d["date"] % 100
    d["card"] = d["N2_1"].clip(lower=0).where(d["N1_1"] == 1, d["N1_1"].map({0: 0.0}))
    d["cut"] = d["N14_4"].where(d["date"] < SWAPPED, d["N14_3"])
    return d.rename(columns={"userid": "family"})[lambda x: x["weight"] > 0]


def three_times(d):
    d = d[d["card"].notna()].drop_duplicates(["family", "when"])
    out = d.rename(columns={"card": "card1"})
    for k in (1, 2):
        out = out.merge(d[["family", "when", "card"]].rename(columns={"card": f"card{k + 1}"}).assign(when=lambda x: x["when"] - 4 * k), on=["family", "when"])
    return out


def credit(d):
    out = []
    add = adder("credit", out)

    for least in (1000, 3000):
        r = three_times(d)[lambda x: x["card1"] >= least]
        paid = r[r["card2"] <= r["card1"] / 2]
        add(f"owes ${least:,} or more", r, "still owes half as much four months later", lambda w, r=r: ratio(r, r["card2"] >= r["card1"] / 2, np.ones(len(r)), w))
        add(f"owes ${least:,} or more and paid it down", paid, "card", lambda w, r=paid: back(r, "card1", "card2", "card3", w))
        few = r.assign(**{k: r[k].clip(upper=CAP) for k in ("card1", "card2", "card3")})
        few = few[few["card2"] <= few["card1"] / 2]
        add(f"owes ${least:,} or more and paid it down, amounts up to $25,000", few, "card", lambda w, r=few: back(r, "card1", "card2", "card3", w), "after")
    owes = d[d["card"] >= 1000]
    asked = owes[owes["cut"].notna()]
    add("owes $1,000 or more", asked, "a lender closed an account or cut a limit in the past year",
        lambda w: ratio(asked, (asked["N14_2"] == 1) | (asked["cut"] == 1), np.ones(len(asked)), w))
    tried = owes[owes["N9_1"].isin((1, 2, 3)) | owes["N9_4"].isin((1, 2, 3))]
    add("owes $1,000 or more and asked for a card or a higher limit", tried, "got at least part of it",
        lambda w: ratio(tried, tried["N9_1"].isin((1, 2)) | tried["N9_4"].isin((1, 2)), np.ones(len(tried)), w))
    return out


def main(folder, path):
    f = families(people(folder))
    table = home_survey(f) + last_time(in_a_row(f, 4)) + compared(f) + third_check(f) + fourth_check(f) + credit(credit_survey(path))
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
        out.writeheader()
        out.writerows({k: round(v, 4) if isinstance(v, float) else v for k, v in row.items()} for row in table)
    for r in table:
        if r["how"] == "weighted":
            print(f"{r['counted']} | {r['who']} | {r['what']} | {r['families']} | {r['value']:.3f} ({r['low']:.3f} to {r['high']:.3f})")


if __name__ == "__main__":
    main(*sys.argv[1:3])
