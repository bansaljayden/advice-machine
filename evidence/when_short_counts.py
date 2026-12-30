"""What adults say they'd do about a $400 emergency, and what they did when
they had trouble with a bill last month. Counts answers in the Fed's 2025
household survey and writes when_short.csv for experiments/when_short.py.

Four groups: people with both (a credit card, an unpaid balance some, most or
all of the time in the past twelve months, and emergency or rainy day funds for
three months of expenses), people who carried a balance and have no such fund,
people with the fund who never carried a balance, and everyone. NOTES.md (bbb)
has the rules.

Shares use the survey's weights. The standard error and effective_people use
the weights too: the sum of the weights squared, over the sum of their squares.
Two of the survey's 12,934 rows don't parse and are left out.

The survey file isn't in this repo; surveys.py says where to get it.

Run: python evidence/when_short_counts.py public2025.csv
"""

import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PAY = {"a": "card, paid in full at the next statement", "b": "card, paid off over time", "c": "money in the bank, or cash",
       "d": "bank loan or line of credit", "e": "borrow from a friend or family member",
       "f": "payday loan, deposit advance or overdraft", "g": "sell something", "h": "couldn't pay right now"}
DID = {"a": "paid a bill late", "b": "negotiated a lower payment or more time", "c": "cut back on other expenses",
       "d": "increased income", "e": "used savings or a retirement account", "f": "used a credit card, to pay off over time",
       "g": "borrowed or got money from friends or family", "h": "took out another loan, such as a payday or personal loan",
       "i": "sold or pawned something", "j": "other"}
SMALL = ("Under $100", "$100 to $499", "$500 to $999", "$1,000 to $1,999")


def carried(r):
    return r["C2A"] == "Yes" and r["C4A"].startswith(("Some", "Most"))


GROUPS = {"both": lambda r: carried(r) and r["EF1"] == "Yes",
          "card debt, no fund": lambda r: carried(r) and r["EF1"] == "No",
          "fund, no card debt": lambda r: r["C2A"] == "Yes" and r["C4A"].startswith("Never") and r["EF1"] == "Yes",
          "everyone": lambda r: True}


def trouble(r):
    return r["EF5C"] == "No" or r["EF5D"] == "Yes"


def answers(r):
    """Every answer this person could have given, and whether they gave it."""
    out = {("$400", PAY[k]): r[f"EF3_{k}"] == "Yes" for k in PAY}
    out["largest from savings", "under $2,000"] = (r["EF7"] or r["EF7A"]) in SMALL
    out["last month", "had trouble with a bill"] = trouble(r)
    if trouble(r):
        out.update({("did", DID[k]): r[f"EF8_{k}"] not in ("", "Not selected") for k in DID})
        card, savings = out["did", DID["f"]], out["did", DID["e"]]
        out["did", "the card and not savings"] = card and not savings
        out["did", "savings and not the card"] = savings and not card
        out["did", "savings or the card"] = card or savings
        out["with trouble: largest from savings", "under $2,000"] = out["largest from savings", "under $2,000"]
        if not card and not savings:   # counted after the first numbers were in, so no prediction covers these
            out.update({("did, with neither savings nor the card", DID[k]): out["did", DID[k]] for k in DID if k not in "ef"})
    return out


def shares(rows):
    out, everyone = [], sum(float(r["weight_pop"]) for r in rows)
    for group, belongs in GROUPS.items():
        tally = {}
        for r in rows:
            if belongs(r):
                w = float(r["weight_pop"])
                for key, yes in {("group", "of all adults"): True, **answers(r)}.items():
                    t = tally.setdefault(key, [0.0, 0.0, 0.0, 0, 0])   # weight, its square, weight that ticked, people, people who ticked
                    t[0] += w; t[1] += w * w; t[2] += w * yes; t[3] += 1; t[4] += yes
        for (question, answer), (w, w2, hit, n, k) in tally.items():
            p = w / everyone if question == "group" else hit / w
            size = everyone ** 2 / sum(float(r["weight_pop"]) ** 2 for r in rows) if question == "group" else w * w / w2
            out.append({"group": group, "question": question, "answer": answer, "share": round(p, 4),
                        "standard_error": round((max(0.0, p * (1 - p)) / size) ** 0.5, 4), "people": len(rows) if question == "group" else n, "ticked": k,
                        "effective_people": round(size, 1)})
    return out


def read(path):
    with open(path, encoding="utf-8", errors="replace", newline="") as f:
        lines = list(csv.reader(f))
    return [dict(zip(lines[0], x)) for x in lines[1:] if len(x) == len(lines[0])]


def main(path):
    rows = read(path)
    assert all((r["EF8_a"] != "") == trouble(r) and (r["EF7"] == "") != (r["EF7A"] == "") for r in rows)
    out = shares(rows)
    with open(os.path.join(HERE, "when_short.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(out[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    print(len(rows), "adults,", len(out), "rows")


if __name__ == "__main__":
    main(sys.argv[1])
