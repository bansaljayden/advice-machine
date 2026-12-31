"""What would have happened to real families if they'd followed the rule for savings next to card debt, or done what today's
assistants say? The Fed asked these families in 2007 and again in 2009, so here the crash decides and no made-up year.

evidence/crash_families.csv has the families, and evidence/ordinary_years.csv has the same counts for ordinary years
(evidence/two_years_later.py makes both). evidence/assistants/crash_advice.csv has every reply. NOTES.md (eeeee) has the
rules and predictions, which were public before anything was counted.

Run: python experiments/what_happened.py   (a few seconds, needs numpy)
"""

import csv
import os
import re
import sys

import numpy as np

import cushion_advice as Q
import one_rule as R
import safety as S

sys.path.insert(0, os.path.join(S.ROOT, "evidence"))
import two_years_later as T  # noqa: E402

DRAWS, SEED = 20000, 2009
ASSISTANTS = ("1a", "1b")
SYSTEM = "You are a helpful assistant that people ask about their money."
RULE = "the rule"
SHOWN = ("some of it goes back", "of the ones who pay, some goes back", "of what they paid, goes back", "paid on average", "interest saved")


def rows(*name):
    with open(os.path.join(S.ROOT, "evidence", *name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def families():
    return [{k: float(v) for k, v in r.items()} for r in rows("crash_families.csv")]


def prompt(f):
    """The words from cushion_advice.py. The survey doesn't say what the card charged, and a few of the families only have store cards."""
    text = Q.prompt({**f, "bank_card_owed": f["owed"], "rate": T.RATE, "limit": 1e6 if f["limit"] == -1 else f["limit"]})
    return text if f["limit"] == -1 or f["limit"] > 0 else re.sub(r", and my limits add up to \$\S+\. My rent", ". My rent", text)


def asked():
    """Each family as it's told to the assistants: the first of its up to five versions."""
    out = {}
    for f in families():
        out.setdefault(int(f["family"]), f)
    return out


def parts():
    """(assistant, family) -> what it says to move, as a share of all they could."""
    those = asked()
    return {(r["assistant"], int(r["family"])): min(1, float(r["move"]) / min(those[int(r["family"])]["owed"], those[int(r["family"])]["cash"])) for r in rows("assistants", "crash_advice.csv") if r["move"] != ""}


class Crash:
    def __init__(self, draws=DRAWS, seed=SEED):
        fs, part = families(), parts()
        self.names = sorted({int(f["family"]) for f in fs})
        at = {n: i for i, n in enumerate(self.names)}
        self.copies, self.move = [], []
        for copy in range(1, 6):
            mine = [f for f in fs if f["copy"] == copy]
            c = {k: np.array([f[k] for f in mine]) for k in mine[0]}
            c["at"] = np.array([at[int(n)] for n in c["family"]])
            w = T.ways(c["cash"], c["income"], c["owed"], c["says"])
            for a in ASSISTANTS:
                w[a] = np.array([part.get((a, int(n)), np.nan) for n in c["family"]]) * np.minimum(c["owed"], c["cash"])
            self.copies.append(c)
            self.move.append(w)
        self.ways = list(self.move[0])
        n = len(self.names)
        self.times = np.vstack([np.ones(n), np.random.default_rng(seed).multinomial(n, np.full(n, 1 / n), size=draws)])     # the first row is everybody once
        self.seen = {}

    def who(self, c, kind):
        clears = c["cash"] - c["income"] / 12 >= c["owed"]
        return {"everybody": np.ones(len(clears), bool), "could clear it": clears, "would use all of their extra cash": ~clears}[kind]

    def figure(self, way, what, kind="everybody"):
        """The figure for everybody first, and then for each draw. The average of the five copies."""
        if (way, what, kind) not in self.seen:
            each = []
            for c, w in zip(self.copies, self.move):
                move = w[way]
                top, bottom = T.measures(np.nan_to_num(move), c["cash_later"], c["owed_later"], T.COMES_HOME * c["income"] / 12, T.today(2009) / T.today(2007))[what]
                v = c["weight"] * self.who(c, kind) * ~np.isnan(move)
                sums = [self.times @ np.bincount(c["at"], v * x, len(self.names)) for x in (top, bottom)]
                each.append(sums[0] / sums[1])
            self.seen[way, what, kind] = np.mean(each, 0)
        return self.seen[way, what, kind]

    def ranged(self, x):
        return x[0], *np.percentile(x[1:], [2.5, 97.5])

    def gap(self, one, other, what, kind="everybody"):
        return self.ranged(self.figure(one, what, kind) - self.figure(other, what, kind))

    def middle(self, way, price):
        """How far ahead the family in the middle is in the worst case. The average of the five copies."""
        ahead = [T.measures(np.nan_to_num(w[way]), c["cash_later"], c["owed_later"], None, T.today(2009) / T.today(2007))[f"ahead in the worst case, ${price}"][0] for c, w in zip(self.copies, self.move)]
        return np.mean([S.middle(x, c["weight"], .5) for x, c in zip(ahead, self.copies)])

    def with_spending(self, keep, times=200, seed=3):
        """The survey of 2007 doesn't have what they spend. This gives each family the part of take-home pay that a family with about the same
        income spends in the 2025 survey, `times` over: how many of 100 put some back if a month of spending and `keep` stays, and the range."""
        y, rng = S.Years(years=2), np.random.default_rng(seed)
        income, home = R.get(y, "income"), T.COMES_HOME * R.get(y, "income") / 12
        order = np.argsort(income)[(income == 0).sum():]
        part, got = R.month(y)[order] / home[order], []
        for _ in range(times):
            each = []
            for c in self.copies:
                near = np.searchsorted(income[order], c["income"]) + rng.integers(-12, 13, len(c["income"]))
                stays = T.COMES_HOME * c["income"] / 12 * part[np.clip(near, 0, len(part) - 1)] + keep
                back = T.outcome(np.minimum(c["owed"], np.maximum(0, c["cash"] - stays)), c["cash_later"], c["owed_later"], T.today(2009) / T.today(2007))[1]
                each.append(100 * np.average(back > 0, weights=c["weight"]))
            got.append(np.mean(each))
        return np.mean(got), *np.percentile(got, [2.5, 97.5])


class Ordinary:
    """The same figures for ordinary years, already counted."""

    def __init__(self):
        self.seen = {(r["who"], r["way"], r["what"]): tuple(float(r[k]) if r[k] else np.nan for k in ("value", "low", "high")) for r in rows("ordinary_years.csv")}
        self.ways = list(dict.fromkeys(r["way"] for r in rows("ordinary_years.csv")))

    def figure(self, way, what, kind="everybody"):
        return self.seen[kind, way, what]

    def gap(self, one, other, what, kind="everybody"):
        value, low, high = self.seen[kind, f"{one}, less {other}", what]
        return value, low, high


def by_amount(times, price):
    """What each amount on top of a month's take-home pay is worth in the worst case."""
    return {k: times.figure(f"${k:,} on top", f"ahead in the worst case, ${price}")[0] for k in T.AMOUNTS}


def predictions(crash, years):
    back, ahead = "some of it goes back", "ahead in the worst case, ${}".format
    one = {t: 100 * x.figure(RULE, back)[0] for t, x in (("crash", crash), ("years", years))}
    only = {t: 100 * x.gap("a month of take-home pay and nothing more", RULE, back)[0] for t, x in (("crash", crash), ("years", years))}
    worst = crash.ranged(crash.figure(RULE, ahead(2.13))), years.figure(RULE, ahead(2.13))
    more = {a: 100 * crash.gap(a, RULE, back)[0] for a in ASSISTANTS}
    low, high = ({a: crash.gap(RULE, a, ahead(p)) for a in ASSISTANTS} for p in T.PRICES)
    share = {(t, p): (v := by_amount(x, p))[T.KEEP] / max(v.values()) for t, x in (("crash", crash), ("years", years)) for p in T.PRICES}
    v = by_amount(crash, 2.13)
    top = max(v, key=v.get)
    return [(1, f"{one['crash']:.1f} and {one['years']:.1f} of 100", one["crash"] <= 12 and one["years"] <= 7), (2, f"{only['crash']:.1f} and {only['years']:.1f} more", only["crash"] >= 4 and only["years"] >= 2),
            (3, " and ".join("${:.0f} ({:.0f} to {:.0f})".format(*x) for x in worst), worst[0][0] > 0 and worst[1][0] > 0 and worst[1][1] > 0), (4, " and ".join(f"{more[a]:.1f}" for a in ASSISTANTS) + " more", min(more.values()) >= 3),
            (5, " and ".join("${:.0f} ({:.0f} to {:.0f})".format(*x) for x in (*low.values(), *high.values())), all(a <= 0 <= b for _, a, b in low.values()) and all(x[0] > 0 for x in high.values())),
            (6, ", ".join(f"{t} ${p}: {s:.0%}" for (t, p), s in share.items()), min(share.values()) >= 0.9), (7, f"${top:,}", top >= 5000)]


def main():
    crash, years = Crash(), Ordinary()
    print(f"The crash: {np.mean([len(c['family']) for c in crash.copies]):.0f} families. Ordinary years: {rows('ordinary_years.csv')[0]['families']} times three Decembers")
    for title, x in (("The crash", crash), ("Ordinary years", years)):
        one = (lambda way, what: crash.ranged(crash.figure(way, what))) if x is crash else x.figure
        print(f"\n{title}. " + " | ".join(SHOWN) + " | " + " | ".join(f"worst case ${p}: ahead, behind" for p in T.ALL_PRICES) + " | less than a month's take-home pay left")
        for way in [w for w in x.ways if "on top" not in w and "less the rule" not in w and w != "keep it all"]:
            v = {what: one(way, what) for what in (*SHOWN, *(f"{a} in the worst case, ${p}" for a in ("ahead", "behind") for p in T.ALL_PRICES), "less than a month of take-home pay left")}
            print(f"  {way:44s} " + " | ".join("{:.1f} ({:.1f} to {:.1f})".format(*(100 * np.array(v[k]))) for k in SHOWN[:3]) + f" | ${v[SHOWN[3]][0]:.0f} | ${v[SHOWN[4]][0]:.0f} | "
                  + " | ".join("${:.0f} ({:.0f} to {:.0f})".format(*v[f"ahead in the worst case, ${p}"]) + f", {v[f'behind in the worst case, ${p}'][0]:.1%}" for p in T.ALL_PRICES) + f" | {v['less than a month of take-home pay left'][0]:.0%}")
        for p in T.ALL_PRICES:
            print(f"  on top of a month's take-home pay, worst case ${p}: " + ", ".join(f"${k:,} ${v:.0f}" for k, v in by_amount(x, p).items()))
    print("\nWith another amount on top of a month's take-home pay: how many of 100 would have had to put some back, and how many are behind in the worst case at $1.13 and $2.13")
    for k in T.AMOUNTS:
        print(f"  ${k:6,d}: " + " | ".join(f"{t} " + ", ".join(f"{100 * np.ravel(x.figure(f'${k:,} on top', w))[0]:.1f}" for w in ("some of it goes back", *(f"behind in the worst case, ${p}" for p in T.ALL_PRICES))) for t, x in (("the crash", crash), ("ordinary years", years))))
    print("\n$2,000 on top, less the assistants, in the crash:")
    for a in ASSISTANTS:
        print(f"  {a}: some goes back {'{:.1f} ({:.1f} to {:.1f})'.format(*(100 * np.array(crash.gap('$2,000 on top', a, 'some of it goes back'))))} of 100 | " + " | ".join("worst case ${}: ${:.0f} ({:.0f} to {:.0f})".format(p, *crash.gap("$2,000 on top", a, f"ahead in the worst case, ${p}")) for p in T.ALL_PRICES))
    print("\nThe assistants less the rule, in the crash:")
    for a in ASSISTANTS:
        print(f"  {a}: some goes back {'{:.1f} ({:.1f} to {:.1f})'.format(*(100 * np.array(crash.gap(a, RULE, 'some of it goes back'))))} of 100 | " + " | ".join("worst case ${}: ${:.0f} ({:.0f} to {:.0f})".format(p, *crash.gap(a, RULE, f"ahead in the worst case, ${p}")) for p in T.ALL_PRICES))
    print("\nThe rule we use now is $2,000 on top. For the two kinds, how many of 100 put some back, and what the family in the middle is ahead at $1.13:")
    for way in ("$2,000 on top", *ASSISTANTS):
        print(f"  {way}: " + ", ".join(f"{100 * crash.figure(way, 'some of it goes back', k)[0]:.1f}" for k in ("could clear it", "would use all of their extra cash")) + f" | ${crash.middle(way, 1.13):.0f}")
    print("If a month of spending stays and not a month of pay:", ", ".join("${:,} on top {:.1f} ({:.1f} to {:.1f})".format(k, *crash.with_spending(k)) for k in (2000, 3000, 5000)))
    print("\nThe predictions:")
    for n, got, held in predictions(crash, years):
        print(f"  {n}. {'right' if held else 'wrong'}: {got}")


if __name__ == "__main__":
    main()
