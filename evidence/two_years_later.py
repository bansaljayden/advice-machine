"""Would the rule for savings next to card debt have held up for real families?

The Fed asked the same families in 2007 and in 2009. The Census Bureau asks the same families every December. This takes
the ones who owed on a card and had more than a month's income in the bank, and writes two files, in 2025 dollars:

  crash_families.csv   what each family had, made and owed in 2007 and what was left in 2009. Every family is there up to
                       five times, with missing answers filled in differently
  ordinary_years.csv   the same question for the families of the Census Bureau, counted. Its rows aren't here

experiments/what_happened.py reads both. NOTES.md (eeeee) has the rules, which were public before anything was counted.
asked_twice.py and comeback.py say where to get the surveys. The yearly consumer prices are from
https://www.minneapolisfed.org/about-us/monetary-policy/inflation-calculator/consumer-price-index-1913-

Run: python evidence/two_years_later.py p09pi6.dta rscfp2009panel.dta folder     (needs numpy and pandas, about two minutes)
"""

import csv
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CPI = {2007: 207.3, 2009: 214.5, 2017: 245.1, 2018: 251.1, 2019: 255.7, 2020: 258.8, 2021: 271.0, 2022: 292.7, 2023: 304.7, 2024: 313.7, 2025: 321.9}
A_MONTH = {2: 52 / 12, 3: 26 / 12, 4: 1, 5: 1 / 3, 6: 1 / 12, 11: 1 / 6, 12: 1 / 2, 31: 2}      # the survey's codes for how often rent is paid
RATE, YEARS, COMES_HOME = 0.22, 2, 0.8
AMOUNTS = (0, 1000, 2000, 3000, 4000, 5000, 6000, 8000, 10000)
KEEP = 3000
PRICES = (1.13, 2.13)
ALL_PRICES = (0.58, *PRICES)      # with the average of the studies, added after the first count
DRAWS, SEED = 2000, 2025
OUT = "the crash", "ordinary years"


def today(year):
    return CPI[2025] / CPI[year]


def ways(cash, income, owed, says=None):
    """How much goes on the card, for each way to decide. All of them in 2025 dollars and a year's income."""
    pays = lambda stays: np.minimum(owed, np.maximum(0, cash - stays))
    home = COMES_HOME * income / 12
    out = {"the rule": pays(home + KEEP), "a month of take-home pay and $5,000": pays(home + 5000), "a month of take-home pay and nothing more": pays(home),
           "all but a month's income": pays(income / 12), "all they have": pays(0)}
    return out | ({} if says is None else {"their own number for emergencies": pays(says)}) | {f"${k:,} on top": pays(home + k) for k in AMOUNTS}


def outcome(move, cash_later, owed_later, prices=1):
    """What they'd still owe without it, and how much of that has to go back because it's not in the bank any more. A dollar paid is a dollar
    less owed later, whatever prices do. `prices` turns what was paid into dollars of the second time."""
    still = np.minimum(move * prices, owed_later)
    back = still - cash_later
    return still, np.where(back > 1, back, 0)      # the amounts are rounded to dollars


def measures(move, cash_later, owed_later, home=None, prices=1):
    """One column for each thing that's counted: the top and the bottom of a share or an average."""
    still, back = outcome(move, cash_later, owed_later, prices)
    one = np.ones(len(move))
    ahead = {p: RATE * YEARS * still - p * back for p in ALL_PRICES}
    out = {"some of it goes back": (back > 0, one), "of what they paid, goes back": (back, move * prices), "of the ones who pay, some goes back": (back > 0, move > 0), "pay something": (move > 0, one),
           "paid on average": (move, one), "interest saved": (RATE * YEARS * still, one)}
    for p, x in ahead.items():
        out[f"ahead in the worst case, ${p}"] = (x, one)
        out[f"behind in the worst case, ${p}"] = (x < -1, one)
    if home is not None:
        out["less than a month of take-home pay left"] = (cash_later - still < home, one)
    return {k: (np.asarray(a, float), np.asarray(b, float)) for k, (a, b) in out.items()}


def crash_families(full_path, summary_path):
    import pandas as pd
    import asked_twice as A
    more = pd.read_stata(full_path, convert_categoricals=False, columns=["Y1", "YY1", "X708", "X709"])
    pays = pd.read_stata(summary_path, convert_categoricals=False, columns=["Y1", "TPAY07", "REVPAY07"])
    more = more.merge(pays, on="Y1", validate="1:1").sort_values(["YY1", "Y1"])
    out = []
    for copy, (p, (_, m)) in enumerate(zip(A.load(full_path, summary_path), more.groupby(more.Y1 % 10)), 1):
        rent = np.where(m.X708 > 0, m.X708 * m.X709.map(A_MONTH).fillna(1), 0).astype(float)
        loans = (m.TPAY07 - m.REVPAY07).to_numpy(float) / p["then"]
        for i in np.flatnonzero(A.groups(p)["keepers"]):
            now, later = today(2007), today(2009)
            out.append({"family": int(m.YY1.iloc[i]), "copy": copy, "weight": round(p["weight"][i], 1), "cash": round(p["cash"][i] * now), "income": round(p["month"][i] * 12 * now),
                        "owed": round(p["owed"][i] * now), "limit": round(p["bank_limit"][i] * now) if p["bank_limit"][i] > 0 else int(p["bank_limit"][i]),
                        "home_and_loans": round((rent[i] + loans[i]) * now), "owns_home": int(p["known"][1][i]), "says": round(p["number"][i] * now),
                        "cash_later": round(p["cash_later"][i] * later), "owed_later": round(p["owed_later"][i] * later)})
    return sorted(out, key=lambda r: (r["family"], r["copy"]))


def ordinary_years(folder):
    import comeback as C
    three = C.in_a_row(C.families(C.people(folder)), 3)
    first, last = three["december"].map(today).to_numpy(), (three["december"] + 2).map(today).to_numpy()
    r = C.used_up(three)
    at = r.index.to_numpy()
    cash, income, owed = r["bank1"].to_numpy() * first[at], r["month"].clip(lower=0).to_numpy() * 12 * first[at], r["card1"].to_numpy() * first[at]
    cash_later, owed_later = r["bank3"].to_numpy() * last[at], r["card3"].to_numpy() * last[at]
    code, picked = C.draws(r["family"])
    w, kinds = r["weight"].to_numpy(), {"everybody": np.ones(len(r), bool), "could clear it": r["clears"].to_numpy(), "would use all of their extra cash": ~r["clears"].to_numpy()}
    out, sums = [], {}
    each = lambda x: np.concatenate([[x.sum()], picked @ np.bincount(code, x, picked.shape[1])])
    for who, k in kinds.items():
        for way, move in ways(cash, income, owed).items():
            for what, (top, bottom) in measures(move, cash_later, owed_later, COMES_HOME * income / 12, last[at] / first[at]).items():
                x = each(w * top * k) / each(w * bottom * k)
                sums[who, way, what] = x
                out.append({"who": who, "way": way, "what": what, "families": int(k.sum()), "value": x[0], "low": np.percentile(x[1:], 2.5), "high": np.percentile(x[1:], 97.5)})
        for way in ways(cash, income, owed):
            if way != "the rule":
                for what in ("some of it goes back", *(f"{a} in the worst case, ${p}" for a in ("ahead", "behind") for p in ALL_PRICES)):
                    x = sums[who, way, what] - sums[who, "the rule", what]
                    out.append({"who": who, "way": way + ", less the rule", "what": what, "families": int(k.sum()), "value": x[0], "low": np.percentile(x[1:], 2.5), "high": np.percentile(x[1:], 97.5)})
        out.append({"who": who, "way": "keep it all", "what": "less than a month of take-home pay left", "families": int(k.sum()), "value": (w * k * (cash_later < COMES_HOME * income / 12)).sum() / (w * k).sum(), "low": "", "high": ""})
    return out


def write(name, rows):
    with open(os.path.join(HERE, name + ".csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows({k: f"{v:.4f}" if isinstance(v, float) and name == "ordinary_years" else v for k, v in r.items()} for r in rows)
    print(name, len(rows))


if __name__ == "__main__":
    sys.path.insert(0, HERE)
    write("crash_families", crash_families(*sys.argv[1:3]))
    write("ordinary_years", ordinary_years(sys.argv[3]))
