"""Which unexpected costs can go on a card? Counts payments in the Atlanta Fed's
Diary of Consumer Payment Choice, 2022 to 2025, and writes can_go_on_card.csv
for experiments/safety.py.

For each kind of cost: the payments of $500 or more to that kind of payee, how
many were made with a card, and how many cash payers there (any amount) said
the payee takes cards. NOTES.md (zz) has the rule.

In the 2022 and 2023 files the answer about taking cards is coded the other way
round from what their codebooks say (see NOTES.md), so YES reads it by year.

The diary files aren't in this repo. They're free at
https://www.atlantafed.org/banking-and-payments/consumer-payments/survey-and-diary-of-consumer-payment-choice

Run: python evidence/payments.py tran2022.csv tran2023.csv tran2024.csv tran2025.csv
"""

import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CARDS = {"3", "4", "5"}   # credit, debit, prepaid
YES = {"2022": ("0", "1"), "2023": ("0", "1"), "2024": ("1", "0"), "2025": ("1", "0")}   # (takes cards, doesn't)
PAYEES = {"car": {"6"}, "home": {"11"}, "medical": {"18"}, "phone": {"5"}, "legal": {"12", "19"}, "care": {"20"},
          "other": {str(k) for k in range(1, 22)} - {"14", "15", "16", "17"}}
CHECKS = {"rent": {"14"}, "gas stations": {"2"}}
LARGE, FALLBACK, ENOUGH = 500, 100, 30


def read(paths):
    rows = []
    for path in paths:
        year = next(y for y in YES if y in os.path.basename(path))
        with open(path, encoding="utf-8", errors="replace", newline="") as f:
            for r in csv.DictReader(f):
                if r["payment"] == "1" and r["merch"] not in ("", "NA") and r["pi"] not in ("", "NA", "0"):
                    yes, no = YES[year]
                    takes = {yes: True, no: False}.get(r["accept_card"])
                    rows.append((year, r["merch"], r["pi"], float(r["amnt"] or 0), takes))
    return rows


def count(rows, payees):
    here = [r for r in rows if r[1] in payees]
    large = [r for r in here if r[3] >= LARGE]
    least = LARGE
    if len(large) < ENOUGH:
        large, least = [r for r in here if r[3] >= FALLBACK], FALLBACK
    asked = [r for r in here if r[2] == "1" and r[4] is not None]
    by_card, takes = sum(r[2] in CARDS for r in large), sum(r[4] for r in asked)
    share = by_card / len(large)
    return {"at_least": least, "payments": len(large), "by_card": by_card, "by_check": sum(r[2] == "2" for r in large),
            "cash_payers_asked": len(asked), "said_it_takes_cards": takes,
            "paid_by_card": round(share, 4), "can_go_on_card": round(share + (1 - share) * takes / len(asked), 4)}


def main(paths):
    rows = read(paths)
    out = [{"kind": k, **count(rows, m)} for k, m in {**PAYEES, **CHECKS}.items()]
    with open(os.path.join(HERE, "can_go_on_card.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    print(f"{len(rows):,} payments")
    for r in out:
        print(r)


if __name__ == "__main__":
    main(sys.argv[1:])
