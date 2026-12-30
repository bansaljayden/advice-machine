"""What experiments/safety.py needs from two public Federal Reserve surveys.

Writes safety_families.csv: the families in card_families.csv, with their credit
limit, their monthly rent, mortgage and loan payments, the weeks someone was out of work, what they spend
on everything else in a month, whether emergencies, illness, losing a job or having cash on hand is among
their most important reasons for saving, the survey's codes for what they'd do in a money emergency and
for what they did if they spent more than they made (0: not asked), their income in a normal year, what
percent of an unexpected month's income they'd spend, save and use to pay down debts, and whether they save
regularly by putting money aside each month.
Writes shocks.csv: every combination of large unexpected costs that adults
reported for the past year, with how common it is, by income and home. The
survey's types are wider than the short names here: "a major house or appliance
repair", "a major vehicle repair or replacement", "legal expenses, taxes, or
fines" and "increases in childcare or dependent care expenses". Two of its
12,934 rows don't parse and are left out.

The survey files aren't in this repo; surveys.py says where to get them.

Run: python evidence/shocks.py p25i6.dta SCFP2025.csv shed2025.csv     (needs pandas)
"""

import csv
import os
import sys
from collections import Counter

import pandas as pd

import families

HERE = os.path.dirname(os.path.abspath(__file__))
KINDS = {"b": "car", "c": "home", "a": "medical", "d": "phone", "e": "legal", "f": "care", "g": "other"}
SIZES = {"$1 to $499": 1, "$500 to $999": 2, "$1,000 to $1,999": 3, "$2,000 to $4,999": 4, "$5,000 or higher": 5}
NO_LIMIT = 1_000_000   # three families say their cards have no limit
WHY = ["x3006", "x3007", "x7513", "x7514", "x7515", "x6848"]   # up to six reasons for saving
RAINY_DAY = {23, 24, 25, 92}
NEW_MONEY = {"would_spend": "x9375", "would_save": "x9376", "would_pay_debts": "x9377"}   # -1 is none
A_YEAR = {1: 365, 2: 52, 3: 26, 4: 12, 5: 4, 6: 1, 8: 1, 11: 2, 12: 6, 31: 24}   # the survey's codes for "per week" and so on
INCOMES = {"Less than $25,000": 0, "$25,000–$49,999": 1, "$50,000–$99,999": 2, "$100,000 or more": 3}


def scf(full_path, summary_path):
    d = families.load(full_path, summary_path)
    more = pd.read_stata(full_path, convert_categoricals=False, columns=["y1", "x414", "x6780", "x6781", "x6784", "x6785", "x7790", "x7797", "x7775", "x7507", "x9375", "x9376", "x9377", "x3020", *WHY])
    extra = pd.read_csv(summary_path, usecols=["Y1", "HOUSECL", "FOODHOME", "TPAY", "REVPAY", "NORMINC"])
    d = d.merge(more, on="y1", validate="1:1").merge(extra, left_on="y1", right_on="Y1", validate="1:1", suffixes=("", "_"))
    rows = []
    for r in d.itertuples():
        weeks = max((r.x6781 if r.x6780 == 1 else 0), (r.x6785 if r.x6784 == 1 else 0), 0)
        rows.append({"weight": round(r.WGT, 2), "owed": r.x413 + max(r.x421, 0), "bank_card_owed": r.x413, "limit": NO_LIMIT if r.x414 == -1 else max(r.x414, 0),
                     "rate": r.x7132 / 1e4, "cash": r.LIQ, "emergency_number": max(r.x7187, 0), "income": round(max(r.INCOME, 0)),
                     "owns_home": int(r.HOUSECL == 1), "home_and_loans": round(r.RENT + r.TPAY - r.REVPAY),
                     "food": round(r.FOODHOME / 12), "weeks_out_of_work": weeks,
                     "other_spending": round(r.x7790 * A_YEAR[r.x7797] / 12),
                     "saves_for_a_rainy_day": int(any(getattr(r, k) in RAINY_DAY for k in WHY)),
                     "in_an_emergency": int(r.x7775), "when_they_overspent": int(r.x7507),
                     "normal_income": round(max(r.NORMINC, 0)), **{name: f"{max(getattr(r, k), 0):g}" for name, k in NEW_MONEY.items()},
                     "saves_every_month": int(r.x3020 == 1), "saving_for_a_big_expense": int(r.x7186)})   # 1 yes, 5 no, 6 already saved for it, 0 none expected
    write("safety_families.csv", rows)
    return rows


def shed(path):
    with open(path, encoding="utf-8", errors="replace", newline="") as f:
        lines = list(csv.reader(f))
    seen = Counter()
    for x in lines[1:]:
        if len(x) != len(lines[0]):
            continue
        r = dict(zip(lines[0], x))
        costs = []
        for k in KINDS:
            size = r[f"E12_{k}"]
            costs.append(SIZES.get(size, 0 if not size else 9))   # 9: had it, doesn't know how much
        seen[(INCOMES[r["inc_4cat_50k"]], int(r["GH1"].startswith("Own")), int(r["C4A"].startswith(("Some", "Most"))), *costs)] += float(r["weight_pop"])
    rows = [dict(zip(("income", "owns_home", "carries_a_balance", *KINDS.values(), "weight"), (*k, round(w, 3)))) for k, w in sorted(seen.items())]
    write("shocks.csv", rows)
    return rows


def write(name, rows):
    with open(os.path.join(HERE, name), "w", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)
    print(f"{name}: {len(rows):,} rows")


if __name__ == "__main__":
    scf(*sys.argv[1:3])
    shed(sys.argv[3])
