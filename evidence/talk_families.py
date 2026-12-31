"""Real families for trying out the savings talk. Writes talk_families.csv, and more_families.csv and last_families.csv for the tests after it.

They're drawn by survey weight from the 386 families in safety_families.csv who owe on a bank card and have more than a
month's income in the bank. The first 6 are for practice and the next 48 for the test: the talks with 1 to 24 are read for
what comes up, and what the decisions are worth is counted for all 48. more_families.csv has 36 others and last_families.csv 24 more. What they have, owe, earn, spend and expect is what
they told the Federal Reserve's 2025 Survey of Consumer Finances, a public file with no names in it. It isn't
in this repo; surveys.py says where to get it.

Run: python evidence/talk_families.py p25i6.dta SCFP2025.csv     (needs pandas)
"""

import csv
import os
import sys

import numpy as np
import pandas as pd

import families
from shocks import WHY, write

HERE = os.path.dirname(os.path.abspath(__file__))
PRACTICE, READ, MORE_FAMILIES, SEED = 6, 24, 24, 2031
NEW, NEW_SEED = 36, 2032
LAST, LAST_SEED = 24, 2033
LOANS = {"car_loans": [("x2218", "x2219"), ("x2318", "x2319"), ("x2418", "x2419"), ("x7169", "x7170"), ("x2519", "x2520"), ("x2619", "x2620")],
         "other_loans": [("x2723", "x2724"), ("x2740", "x2741"), ("x2823", "x2824"), ("x2840", "x2841"), ("x2923", "x2924"), ("x2940", "x2941")],
         "credit_lines": [("x1108", "x1111"), ("x1119", "x1122"), ("x1130", "x1133")]}      # what's owed and the rate
MORE = ["x414", "x3004", "x6341", "x6443", "x7364", "x7586", "x7650", "x7775", "x4106", "x4706", *WHY]


def family(r, f):
    """One survey row and its row in safety_families.csv."""
    owed = {k: [(max(getattr(r, a), 0), max(getattr(r, b), 0) / 1e4) for a, b in pairs] for k, pairs in LOANS.items()}
    had = families.family(r)
    return {
        "checking": round(r.CHECKING), "savings": round(r.LIQ - r.CHECKING), "owed": round(r.x413), "rate": r.x7132 / 1e4, "cards": r.x411,
        "limit": f["limit"], "store_cards": round(max(r.x421, 0)), "buys": round(had["spend"]), "pays": round(families.pays(had)), "pays_in_full": had["pays_in_full"],
        "income": f["income"] if r.x7650 == 3 else f["normal_income"], "works": int(r.x4106 > 0 or r.x4706 > 0), "self_employed": int(2 in (r.x4106, r.x4706)), "owns_home": f["owns_home"], "home_and_loans": f["home_and_loans"], "food": f["food"],
        "other_spending": f["other_spending"], "emergency_number": f["emergency_number"],
        **{k: round(sum(a for a, _ in v)) for k, v in owed.items()}, **{k + "_rate": max((b for a, b in v if a > 0), default=0) for k, v in owed.items()},
        "student_loans": round(r.EDN_INST), "weeks_out_of_work": f["weeks_out_of_work"], "income_last_year": {1: "high", 2: "low", 3: "normal"}[r.x7650],
        "income_next_year": {1: "more", 2: "less", 3: "the same"}[r.x7364], "knows_next_income": int(r.x7586 == 1), "got_behind": int(r.x3004 == 5),
        "insured": int(r.x6341 == 1), "could_get_3000": int(r.x6443 == 1), "big_expense": families.KINDS.get(r.x3011, "something big") if r.x3010 == 1 else "",
        "saving_for_it": int(r.x3010 == 1 and r.x7186 == 1), "in_an_emergency": int(r.x7775), "saves_for": " ".join(str(int(getattr(r, k))) for k in WHY if getattr(r, k) > 0)}


def main(full_path, summary_path):
    d = families.load(full_path, summary_path)
    columns = {c for c in MORE + [c for v in LOANS.values() for pair in v for c in pair]} - set(d.columns)
    d = d.merge(pd.read_stata(full_path, convert_categoricals=False, columns=["y1", *sorted(columns)]), on="y1", validate="1:1")
    f = pd.read_csv(os.path.join(HERE, "safety_families.csv"))
    assert len(f) == len(d) and np.allclose(f.bank_card_owed, d.x413, atol=1)
    on = (f.cash > f.income / 12).to_numpy()
    d, f = d[on].reset_index(drop=True), f[on].reset_index(drop=True)
    rng, p = np.random.default_rng(SEED), (f.weight / f.weight.sum()).to_numpy()
    drawn = rng.choice(len(d), PRACTICE + READ, replace=False, p=p)
    rest = np.setdiff1d(np.arange(len(d)), drawn)
    drawn = [*drawn, *rng.choice(rest, MORE_FAMILIES, replace=False, p=p[rest] / p[rest].sum())]
    rows = []
    for n, i in enumerate(drawn, 1):
        test = n > PRACTICE
        rows.append({"family": n - PRACTICE if test else n, "use": "test" if test else "practice", "opens": "about to pay" if n % 2 == 0 else "keeps", **family(d.iloc[i], f.iloc[i])})
    write("talk_families.csv", rows)
    rng, left = np.random.default_rng(NEW_SEED), np.setdiff1d(np.arange(len(d)), drawn)
    new = rng.choice(left, NEW, replace=False, p=p[left] / p[left].sum())
    write("more_families.csv", [{"family": n, "use": "test", "opens": "about to pay" if n % 2 == 0 else "keeps", **family(d.iloc[i], f.iloc[i])} for n, i in enumerate(new, 1)])
    rng, left = np.random.default_rng(LAST_SEED), np.setdiff1d(left, new)
    last = rng.choice(left, LAST, replace=False, p=p[left] / p[left].sum())
    write("last_families.csv", [{"family": n, "use": "test", "opens": "about to pay" if n % 2 == 0 else "keeps", **family(d.iloc[i], f.iloc[i])} for n, i in enumerate(last, 1)])
    return rows


if __name__ == "__main__":
    main(*sys.argv[1:3])
