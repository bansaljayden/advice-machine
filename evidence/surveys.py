"""Work out how common each kind of cardholder is, and how each kind answers
an adviser's questions, from three public surveys. Writes survey_shares.csv.

The survey files are not in this repo. Get them here:

- NFCS 2024 (FINRA Investor Education Foundation), "NFCS 2024 State Data
  250623.csv": https://www.finrafoundation.org/data-and-downloads. The
  Foundation owns this data. Read its terms before you download it: research
  use only, and nobody may pass the file on.
- SCF 2025 (Federal Reserve), p25i6.dta and SCFP2025.csv:
  https://www.federalreserve.gov/econres/scfindex.htm
- SHED 2025 (Federal Reserve), public2025.csv:
  https://www.federalreserve.gov/consumerscommunities/shed_data.htm

Run: python surveys.py NFCS.csv p25i6.dta SCFP2025.csv public2025.csv   (needs pandas)
"""

import csv
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mistakes import EFFORT, GRACE, PEOPLE, Person, yearly_cost  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "survey_shares.csv")
SAVINGS_RATE = 0.004
rows = []


class Survey:
    def __init__(self, name, data, weight, copies=1):
        self.name, self.d, self.w, self.copies = name, data, weight, copies

    def share(self, group, measure, hit, base):
        w = self.d.loc[base, self.w]
        p = w[hit[base]].sum() / w.sum()
        n = w.sum() ** 2 / (w ** 2).sum() / self.copies
        self.add(group, measure, round(p, 4), round((p * (1 - p) / n) ** 0.5, 4), base)

    def middle(self, group, measure, x, base, at=0.5):
        x, w = x[base], self.d.loc[base, self.w]
        order = np.argsort(x.values)
        w, x = w.values[order], x.values[order]
        self.add(group, measure, round(float(np.interp(at, (w.cumsum() - w / 2) / w.sum(), x)), 4), "", base)

    def mean(self, group, measure, x, base):
        w = self.d.loc[base, self.w]
        self.add(group, measure, round(float((x[base] * w).sum() / w.sum()), 2), "", base)

    def add(self, group, measure, value, error, base):
        rows.append((self.name, group, measure, value, error, int(base.sum() / self.copies)))


def nfcs(path):
    """25,539 adults, June to October 2024. People with a credit card."""
    d = pd.read_csv(path, low_memory=False).apply(pd.to_numeric, errors="coerce")
    s = Survey("NFCS 2024", d, "wgt_n2")
    card = d.F1.between(1, 6)
    full, carried, minimum, late, over, cash = (d[f"F2_{i}"] == 1 for i in range(1, 7))
    very, some, easy = (d.J4 == i for i in (1, 2, 3))
    savings, owes = d.J5 == 1, carried | minimum
    quiz = sum((d[q] == a).astype(int) for q, a in
               dict(M6=1, M7=3, M8=2, M31=2, M9=1, M10=2, M50=1).items())
    groups = {
        "everyone with a card": card,
        "no balance, no late fee": card & ~owes & ~late,
        "late fee, no balance": card & ~owes & late,
        "owes, has 3 months of savings": card & owes & ~very & savings,
        "owes, very hard to cover bills": card & owes & very,
        "owes, no savings, paid only the minimum": card & owes & ~very & ~savings & minimum,
        "owes, no savings, never only the minimum": card & owes & ~very & ~savings & ~minimum,
    }
    for g, m in groups.items():
        s.share(g, "share of cardholders", m, card)
        for name, hit in {
            "says they always pay in full": full, "carried a balance and paid interest": carried,
            "paid only the minimum in some months": minimum, "charged a late fee": late,
            "charged an over-limit fee": over, "took a cash advance": cash,
            "3 months of savings": savings, "bills very hard to cover": very,
            "bills somewhat hard to cover": some, "bills not hard to cover": easy,
            "two or more cards": d.F1.between(2, 6), "would like money advice from AI": d.B61 == 1,
            "spent more than their income": d.J3 == 2,
        }.items():
            s.share(g, name, hit, m)
    s.share("says they always pay in full", "but also carried a balance or paid only the minimum", owes, card & full)
    for g, ages in {"under 35": (1, 2), "65 and over": (6, 6)}.items():
        s.share(g, "spent more than their income", d.J3 == 2, card & d.A3Ar_w.between(*ages))
    sure, right = d.M4.between(6, 7), quiz >= 5
    for g, m in {"sure and right": sure & right, "sure and wrong": sure & ~right,
                 "unsure and right": ~sure & right, "unsure and wrong": ~sure & ~right}.items():
        s.share(g, "share of cardholders", card & m, card)
        s.share(g, "carried a balance and paid interest", carried, card & m)
        s.share(g, "paid only the minimum in some months", minimum, card & m)
        s.share(g, "charged a late fee", late, card & m)


def scf(full_path, summary_path):
    """4,360 families, 2025. Families with a bank or store card. Every family
    is in the file five times, once for each way of filling in missing answers."""
    missed = [f"x250{i:02d}" for i in range(8, 15)]
    d = pd.read_stata(full_path, convert_categoricals=False, columns=[
        "y1", "x7973", "x7974", "x411", "x413", "x421", "x414", "x7132", "x432", "x412", "x420", "x7187",
        "x7186", "x7586", *missed])
    extract = pd.read_csv(summary_path, usecols=[
        "Y1", "WGT", "INCOME", "LIQ", "EDCL", "FINLIT", "AGE", "TURNDOWN", "FEARDENIAL"])
    d = d.merge(extract, left_on="y1", right_on="Y1", validate="1:1")
    s = Survey("SCF 2025", d, "WGT", copies=5)
    pos = lambda c: d[c].clip(lower=0)
    owed, rate, need = pos("x413") + pos("x421"), pos("x7132") / 1e4, pos("x7187")
    spend, extra = pos("x412") + pos("x420"), (d.LIQ - need)
    late = (d[missed] == 3).any(axis=1)
    bank = d.x7973 == 1   # families with only a store card weren't asked for a rate
    card, owes = (d.x7973 == 1) | (d.x7974 == 1), owed > 0
    usable = np.minimum(extra.clip(lower=0), owed)
    cost = usable * (rate - SAVINGS_RATE).clip(lower=0)
    saver = card & owes & (cost >= 50)
    rest = card & owes & ~saver & ~late
    always, sometimes, hardly = (d.x432 == i for i in (1, 3, 5))
    buying = GRACE * spend > owed   # the interest on new purchases is more than on the old balance
    groups = {
        "everyone with a card": card,
        "owes nothing, no missed payment": card & ~owes & ~late,
        "owes nothing, missed a payment": card & ~owes & late,
        "savings could cut the debt": saver,
        "owes, missed a payment": card & owes & ~saver & late,
        "owes, no missed payment": rest,
        "owes, savings could not cut the debt": card & owes & ~saver,
        "mostly old debt, hardly ever pays in full": rest & hardly & ~buying,
        "mostly old debt, sometimes pays in full": rest & sometimes & ~buying,
        "mostly new purchases, doesn't usually pay in full": rest & ~always & buying,
        "mostly new purchases, almost always pays in full": rest & always & buying,
    }
    for g, m in groups.items():
        s.share(g, "share of card families", m, card)
        s.share(g, "says they almost always pay in full", always, m)
        s.share(g, "missed a minimum card payment in the past year", late, m)
        s.share(g, "new charges on the last bill", spend > 0, m)
        s.share(g, "new charges were more than what they still owed", spend > owed, m)
        s.share(g, "a month of new charges in the bank", d.LIQ >= spend, m)
        s.share(g, "two or more bank cards", d.x411 >= 2, m)
        s.share(g, "two or more bank cards, or a month of new charges in the bank", (d.x411 >= 2) | (d.LIQ >= spend), m)
        s.share(g, "savings above their own emergency number", extra > 0, m)
        s.share(g, "college degree", d.EDCL == 4, m)
        s.share(g, "all 3 money questions right", d.FINLIT == 3, m)
        s.middle(g, "median owed", owed, m)
        s.middle(g, "median card rate", rate, m & bank)
        s.middle(g, "median new charges a month", spend, m)
        s.middle(g, "median savings above their own emergency number", extra, m)
    s.share("says they almost always pay in full", "but still owed after the last payment", owes, card & always)
    limit = pos("x414")
    for g, m in {"has a bank card": d.INCOME >= 0, "has a bank card, income under $50,000": d.INCOME < 50000,
                 "has a bank card, income over $100,000": d.INCOME > 100000}.items():
        s.share(g, "owed more than 30% of the limit after the last payment", pos("x413") > 0.3 * limit,
                m & (d.x7973 == 1) & (limit > 0))
    debt = card & owes
    larger = np.maximum(need, d.INCOME.clip(lower=0) / 12)
    s.share("owes", "could pay it all and keep their own emergency number", extra >= owed, debt)
    s.share("owes", "could pay it all and keep one month of income", d.LIQ - d.INCOME.clip(lower=0) / 12 >= owed, debt)
    s.share("owes", "could pay it all and keep the larger of the two", d.LIQ - larger >= owed, debt)
    strict = np.minimum((extra - d.INCOME.clip(lower=0) / 12).clip(lower=0), owed) * (rate - SAVINGS_RATE).clip(lower=0)
    s.share("everyone with a card", "savings could cut the debt even after also keeping a month of income", debt & (strict >= 50), card)
    s.middle("savings could cut the debt", "median interest that savings could stop, a year", cost, saver)
    s.mean("savings could cut the debt", "average interest that savings could stop, a year", cost, saver)

    # The survey adds up all of a family's cards. With one card, new charges and debt share it.
    one = debt & bank & (d.x411 == 1) & (d.x7974 != 1)
    s.share("owes, has only one card", "new charges on the last bill", spend > 0, one)
    fresh = GRACE * spend * rate
    s.middle("owes, has a bank card", "median interest on new purchases, a year", fresh, debt & bank)

    # Why keep the savings? The survey doesn't ask, so test what each reason predicts.
    # The second group is weighted to match the first on income and age.
    others = groups["owes, savings could not cut the debt"]
    cell = (pd.cut(d.INCOME, [-np.inf, 30e3, 50e3, 75e3, 100e3, 150e3, 250e3, np.inf], labels=False) * 10
            + pd.cut(d.AGE, [0, 35, 50, 65, 120], labels=False))
    d["matched"] = d.WGT * cell.map(d.WGT[saver].groupby(cell[saver]).sum()
                                    / d.WGT[others].groupby(cell[others]).sum()).fillna(0)
    alike = Survey("SCF 2025", d, "matched", copies=5)
    for name, hit in {
        "turned down for credit, or didn't apply for fear of it": (d.TURNDOWN == 1) | (d.FEARDENIAL == 1),
        "saving now for a big expense": d.x7186 == 1,
        "doesn't know next year's income": d.x7586 == 5,
    }.items():
        s.share("savings could cut the debt", name, hit, saver)
        alike.share("owes, savings could not cut the debt, same income and age", name, hit, others)
    unused = limit - pos("x413")
    s.share("savings could cut the debt, has a bank card", "unused limit is already as big as the savings they'd use",
            unused >= usable, saver & bank)
    s.middle("savings could cut the debt, has a bank card", "median unused limit", unused, saver & bank)

    # What the right advice saves each real family, with the arithmetic in mistakes.py.
    for key, fix, group in (("D", "savings", "savings could cut the debt"),
                            ("E", "three_year", "mostly old debt, hardly ever pays in full"),
                            ("G", "lower_rate", "mostly old debt, sometimes pays in full"),
                            ("H", "counselor", "owes, missed a payment"),
                            ("J", "separate", "mostly new purchases, doesn't usually pay in full")):
        p, m = PEOPLE[key], groups[group] & bank
        saved = pd.Series(0.0, index=d.index)
        for i in d.index[m]:
            family = Person("", 0, owed=owed[i], rate=rate[i], spend=spend[i], minimum=p.minimum, late=p.late,
                            extra_savings=max(0.0, extra[i]), room=p.room, approved=p.approved, stuck=p.stuck,
                            other_way=p.other_way)
            saved[i] = yearly_cost(family, "nothing") - yearly_cost(family, fix) + EFFORT
        s.middle(group, "median saved by the right advice, a year", saved, m)
        s.mean(group, "average saved by the right advice, a year", saved, m)

    for name, x, m in (("interest that savings could stop", cost, card), ("interest on old balances", owed * rate, debt),
                       ("interest on new purchases, of those who owe and have a bank card", fresh, debt & bank),
                       ("interest on new purchases, of those who owe on store cards only, at a 30% rate",
                        GRACE * spend * 0.30, debt & ~bank),
                       ("interest on new purchases, of those who owe on their only card", fresh, one),
                       ("interest on new purchases, of those who owe and could pay for them from the bank", fresh,
                        debt & bank & (d.LIQ >= GRACE * spend))):
        rows.append(("SCF 2025", "everyone with a card", f"{name}, all families, $ billions a year",
                     round(float((x * d.WGT)[m].sum() / 1e9), 1), "", int(m.sum() / 5)))


def shed(path):
    """12,934 adults, October 2025. People with a credit card."""
    with open(path, newline="", encoding="utf-8", errors="replace") as f:
        lines = list(csv.reader(f))
    head = lines[0]
    d = pd.DataFrame([x for x in lines[1:] if len(x) == len(head)], columns=head)
    d["weight_pop"] = d.weight_pop.astype(float)
    s = Survey("SHED 2025", d, "weight_pop")
    card, savings = d.C2A == "Yes", d.EF1 == "Yes"
    for name, start in {"never carried a balance": "Never", "carried a balance once": "Once",
                        "carried a balance some of the time": "Some",
                        "carried a balance most or all of the time": "Most"}.items():
        m = card & d.C4A.str.startswith(start)
        s.share(name, "share of cardholders", m, card)
        s.share(name, "3 months of savings", savings, m)
    applied, refused = d.A0 == "Yes", (d.A1_a == "Yes") | (d.A1_b == "Yes")
    income = d.inc_4cat_50k.str[:9]
    for name, m in {"applied for credit": applied, "applied for credit, income under $25,000": applied & (income == "Less than"),
                    "applied for credit, income $100,000 or more": applied & (income == "$100,000 ")}.items():
        s.share(name, "turned down or offered less", refused, m)


def main(nfcs_path, scf_full, scf_summary, shed_path):
    nfcs(nfcs_path)
    scf(scf_full, scf_summary)
    shed(shed_path)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(("survey", "group", "measure", "value", "standard_error", "respondents"))
        out.writerows(rows)
    print(f"Wrote {len(rows)} rows to {OUT}")


if __name__ == "__main__":
    main(*sys.argv[1:5])
