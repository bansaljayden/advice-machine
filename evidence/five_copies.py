"""The main numbers with each of the survey's five copies of every family.

The Fed fills in the answers people didn't give, five times over, so every family is in its file five times.
safety_families.csv has the first copy. This works the main numbers out with each one and writes five_copies.csv.
The survey file isn't in this repo; surveys.py says where to get it.

Run: python evidence/five_copies.py p25i6.dta SCFP2025.csv     (about a minute, needs pandas)
"""

import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "experiments"))

import families  # noqa: E402
import how_sure as H  # noqa: E402
import in_dollars as D  # noqa: E402
import new_money as M  # noqa: E402
import number_or_price as N  # noqa: E402
import one_question as O  # noqa: E402
import safety as S  # noqa: E402
import shocks  # noqa: E402
import show_them as T  # noqa: E402
import spoken_for as F  # noqa: E402

AT = 1.13   # the studies' highest main figure for a dollar short


def numbers(saving_for):
    """The main numbers for the families in S.FAMILIES. saving_for: what each of them is saving for now, or empty."""
    y = S.Years()
    at = {id(f): purpose != "" for f, purpose in zip(S.FAMILIES, saving_for)}
    purpose = np.array([at[id(f)] for f in y.families]) | N.already_saved(y)
    first, second = D.kinds(y)
    saved, short, _ = T.years(y)
    price, wins = O.break_even(saved, short), O.moving_wins(saved, short, AT)
    keep, pay, saves = H.what_paying_does(y, F.spoken_for(y)[F.SPOKEN_FOR[1]])
    has, found = N.number_says_pay(y), M.groups(y.families)
    card, bank = found["the card first"], found["the bank first"]
    share = lambda x, who: y.share(np.asarray(x, float), who)
    out = {}
    for name, kind in (("first", first), ("second", second)):
        out.update({f"{name}_families": int(kind.sum()), f"{name}_middle_price": round(D.middle(y, price, kind), 2), f"{name}_better_paying": round(share(wins, kind), 3),
                    f"{name}_short_keeping": round(share(keep, kind), 3), f"{name}_short_paying": round(share(pay, kind), 3),
                    f"{name}_saves": round(share(saves, kind)), f"{name}_middle_saves": round(D.middle(y, saves, kind))})
    return {**out, "has_its_number": round(share(has, first), 3), "bank_first_if_so": round(share(bank, first & has), 3), "bank_first_if_not": round(share(bank, first & ~has), 3),
            "all_say_pay": round(share(has & wins & ~purpose & card, first), 3), "all_say_keep": round(share((~has | purpose) & bank, first), 3)}


def main(full_path, summary_path):
    load, write, mine, rows = families.load, shocks.write, S.FAMILIES, []
    try:
        for copy in range(1, 6):
            families.load = lambda *paths: load(*paths, copy=copy)
            shocks.write = lambda *_: None
            S.FAMILIES = [{k: float(v) for k, v in r.items()} for r in shocks.scf(full_path, summary_path)]
            saving_for = [families.family(r)["saving_now_for"] for _, r in load(full_path, summary_path, copy).iterrows()]
            rows.append({"copy": copy, **numbers(saving_for)})
    finally:
        families.load, shocks.write, S.FAMILIES = load, write, mine
    shocks.write("five_copies.csv", rows)
    return rows


if __name__ == "__main__":
    main(*sys.argv[1:3])
