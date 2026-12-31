"""What else the survey says about each family in safety_families.csv, for experiments/ask_why.py.

Writes reasons.csv, in the same order: 18 questions as a 1 or a 0. The survey file isn't in this repo; surveys.py
says where to get it.

Run: python evidence/reasons.py p25i6.dta SCFP2025.csv     (needs pandas)
"""

import sys

import pandas as pd

import families
from shocks import NO_LIMIT, WHY, write

COLUMNS = ["x7586", "x407", "x409", "x441", "x414", "x432", "x7557", "x7558", "x7559", "x7560", "x3008", "x5824", "x6030", "x6124", "x6772", "x3004", "x401", "x301", "x8023", "x7510"]
RIGHT = {"x7558": 5, "x7559": 1, "x7560": 5}   # the money questions and their right answers
RETIREMENT, FAMILY = 22, {1, 3}                # the survey's codes among the reasons for saving


def main(full_path, summary_path):
    d = families.load(full_path, summary_path)
    have = [c for c in COLUMNS + WHY if c not in d.columns]
    d = d.merge(pd.read_stata(full_path, convert_categoricals=False, columns=["y1", *have]), on="y1", validate="1:1")
    rows = []
    for r in d.itertuples():
        limit, month = NO_LIMIT if r.x414 == -1 else max(r.x414, 0), max(r.INCOME, 0) / 12
        why = {getattr(r, k) for k in WHY}
        rows.append({
            "no_idea_of_income": r.x7586 == 5,
            "might_be_turned_down": r.x407 in (1, 3) or r.x409 == 1 or r.x441 == 3,
            "little_room": limit - r.x413 < month,
            "low_rate": r.x7132 < 1200,
            "sometimes_pays_in_full": r.x432 == 3,
            "avoids_risk": r.x7557 <= 3,
            "misses_a_money_question": any(getattr(r, k) != right for k, right in RIGHT.items()),
            "looks_far_ahead": r.x3008 in (4, 5),
            "saves_for_retirement": RETIREMENT in why,
            "saves_for_family": bool(FAMILY & why),
            "estate_matters": r.x5824 in (1, 2),
            "poor_health": r.x6030 in (3, 4) or r.x6124 in (3, 4),
            "past_trouble": r.x6772 == 1 or r.x3004 == 5,
            "against_credit": r.x401 == 5,
            "expects_worse": r.x301 == 2,
            "two_people": r.x8023 in (1, 2),
            "spends_less": r.x7510 == 3,
            "small_debt": r.x413 < month / 2})
    write("reasons.csv", [{k: int(v) for k, v in row.items()} for row in rows])
    return d


if __name__ == "__main__":
    main(*sys.argv[1:3])
