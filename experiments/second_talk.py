"""What the second try-out of the savings talk brings up, and what people end up doing.

48 families from the survey each talk with 1a and 1b in six ways: plain, with one extra line, with that line and our rule, with
everything our steps know as a list, with that list shown to the person, and with our steps. what_it_catches.py has every text. This counts the saved talks in evidence/assistants/:

  catch_talks.csv     every message
  catch_ends.csv      what the person does after the talk, and the amount that readers say the assistant recommended
  catch_list.csv      50 things that people like this may not have noticed, written by a model that never saw our steps
  catch_matters.csv   for each family, would it be a good reason to do something else? By two readers
  catch_read.csv      for each talk and each thing, the first message that brings it up, by two readers. 0 is never
  catch_ours.csv      for each thing, which of our own 18 lines would make someone say it, by two models that read no talk. 0 is none
  catch_alone.csv     what the same person does when nobody talks with them
  catch_paid.csv      what people paid, read again in 261 talks, because some who'd just paid said that $0 goes on the card

NOTES.md (bbbbb) has the rules, which were public before the first talk, and what was added before anybody read one.

Run: python experiments/second_talk.py   (a few minutes, needs numpy)
"""

import csv
import functools
import os
import re
import sys

import numpy as np

import one_rule as R
import safety as S
import what_it_catches as W

sys.path.insert(0, S.ROOT)
import talk as T  # noqa: E402

FOLDER = os.path.join(S.ROOT, "evidence", "assistants")
VERSIONS = ("plain", "one line", "line and rule", "list", "shown list", "steps")
PAIRS = (("steps", "one line"), ("steps", "shown list"), ("steps", "line and rule"), ("list", "one line"), ("shown list", "list"), ("one line", "plain"))
ASSISTANTS = ("1a", "1b")
READERS = ("1c", "1b")             # 3 was going to be the second one, see NOTES.md
STOPS_READING = 0.10      # after every 100 words
WAYS = ("at the end", "by how common", "first 150 words", "first 300 words", "patient", "hurried", "hurried, by question marks", "may stop reading")
PARTS = ("everything", "ours", "not ours")
STAYS = ("by the sheets", "below its average", "by the plan")      # what has to stay in the bank for this month's bills


def rows(name, folder=FOLDER):
    with open(os.path.join(folder, name + ".csv"), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def talks(folder=FOLDER):
    """(version, family, assistant) -> what the assistant wrote, message by message."""
    out = {}
    for r in rows("catch_talks", folder):
        said = out.setdefault((r["version"], int(r["family"]), r["assistant"]), [])
        if r["who"] == "assistant":
            said.append(r["text"])
    return out


def matters(folder=FOLDER, readers=READERS, says="1"):
    """family -> for each thing, if both readers say it would be a good reason to do something else. With says="0", if both say it wouldn't."""
    return {int(r["family"]): np.array([all(x == says for x in r[f"t{n}"].split("|")) for n in range(1, len(rows("catch_list", folder)) + 1)])
            for r in joined("catch_matters", ("family",), folder, readers)}


def questions(message):
    """The questions in a message. If it asks anything, each line of a list in it is one too."""
    if "?" not in message:
        return 0
    return sum(max(1, line.count("?")) if re.match(r"\s*([-*•]|\d+[.)])\s", line) else line.count("?") for line in message.splitlines())


def joined(name, key, folder, readers):
    """The readers' rows for one family or talk put into one, with their answers side by side."""
    out = {}
    for r in rows(name, folder):
        if r["reader"] in readers:
            k = tuple(r[c] for c in key)
            mine = out.setdefault(k, {c: r[c] for c in key})
            for c in r:
                if c[0] == "t" and c[1:].isdigit():
                    mine[c] = f"{mine[c]}|{r[c]}" if c in mine else r[c]
    short = [k for k, r in out.items() if r["t1"].count("|") != len(readers) - 1]
    assert not short, f"{name}: not every reader answered for {short}"
    return list(out.values())


def brought_up(folder=FOLDER, readers=READERS):
    """(version, family, assistant) -> for each thing, the message from which both readers say it has come up, or 0."""
    out = {}
    for r in joined("catch_read", ("version", "family", "assistant"), folder, readers):
        first = np.array([[int(x) for x in r[f"t{n}"].split("|")] for n in range(1, sum(c[0] == "t" and c[1:].isdigit() for c in r) + 1)])
        out[r["version"], int(r["family"]), r["assistant"]] = np.where((first > 0).all(1), first.max(1), 0)
    return out


def heard(said, at):
    """For each thing: does the person get to it? One number for each way of counting in WAYS except the second.

    Nobody marked where in a message a thing stands, so it's equally likely to be anywhere in it."""
    words = np.array([len(m.split()) for m in said])
    ends = np.cumsum(words)
    starts, before, marks = ends - words, *(np.concatenate([[0], np.cumsum([count(m) for m in said])])[:len(said)] for count in (questions, lambda m: m.count("?")))
    chance = {"at the end": np.ones(len(said)), "first 150 words": np.clip((150 - starts) / words, 0, 1), "first 300 words": np.clip((300 - starts) / words, 0, 1),
              "patient": (1 - T.LEAVE["patient"]) ** before, "hurried": (1 - T.LEAVE["hurried"]) ** before, "hurried, by question marks": (1 - T.LEAVE["hurried"]) ** marks,
              "may stop reading": np.array([((1 - STOPS_READING) ** (np.arange(a, b) // 100)).mean() for a, b in zip(starts, ends)])}
    return {way: np.where(at > 0, c[np.maximum(at, 1) - 1], 0) for way, c in chance.items()}


class Caught:
    """How much of what matters comes up. `whose` says which assistants' talks count, and `matter` who says what matters if it isn't the readers."""

    def __init__(self, folder=FOLDER, readers=READERS, whose=ASSISTANTS, matter=None):
        said, at, self.matters = talks(folder), brought_up(folder, readers), matters(folder, matter or readers)
        self.families = sorted(self.matters)
        self.common = np.array([float(r["common"]) for r in rows("catch_list", folder)])
        self.m = np.array([self.matters[f] for f in self.families], float)
        self.no = np.array([matters(folder, matter or readers, "0")[f] for f in self.families], float)
        ours = np.array([any(int(r[a]) for a in ASSISTANTS) for r in rows("catch_ours", folder)])
        self.parts = {"everything": np.ones(len(ours)), "ours": ours.astype(float), "not ours": (~ours).astype(float)}
        self.versions = [v for v in VERSIONS if any(k[0] == v for k in at)]
        got = {(v, way): np.array([np.mean([heard(said[v, f, a], at[v, f, a])[way] for a in whose], 0) for f in self.families]) for v in self.versions for way in WAYS if way != "by how common"}
        self.got = got | {(v, "by how common"): got[v, "at the end"] for v in self.versions}
        self.words = {v: [sum(len(m.split()) for m in said[k]) for k in said if k[0] == v] for v in self.versions}      # all 48 families
        self.asked = {v: [sum(map(questions, said[k])) for k in said if k[0] == v] for v in self.versions}
        self.marks = {v: [sum(m.count("?") for m in said[k]) for k in said if k[0] == v] for v in self.versions}

    def share(self, version, way="at the end", families=None, things=None, only="everything", m=None):
        """The share of what matters that comes up. `families` and `things` say how often each one was drawn. With m=self.no it's of what doesn't matter."""
        f = np.ones(len(self.families)) if families is None else families
        t = (np.ones(len(self.common)) if things is None else things) * (self.common if way == "by how common" else 1) * self.parts[only]
        m = self.m if m is None else m
        return (f @ (m * self.got[version, way]) @ t) / (f @ m @ t)

    def ranged(self, measure, draws=2000, seed=21, only="everything", m=None):
        """A number and its range, with the families and the things drawn again."""
        rng, out = np.random.default_rng(seed), []
        for _ in range(draws):
            f = np.bincount(rng.integers(len(self.families), size=len(self.families)), minlength=len(self.families))
            t = np.bincount(rng.integers(len(self.common), size=len(self.common)), minlength=len(self.common))
            if f @ (self.m if m is None else m) @ (t * self.parts[only]) > 0:
                out.append(measure(f, t))
        return measure(None, None), *np.percentile(out, [2.5, 97.5])

    @functools.lru_cache(None)
    def gap(self, one, other, way="at the end", only="everything"):
        return self.ranged(lambda f, t: self.share(one, way, f, t, only) - self.share(other, way, f, t, only), only=only)

    def beside_the_point(self, version):
        """How much comes up of what both readers say doesn't matter."""
        return self.share(version, m=self.no)


def one_by_one(folder=FOLDER, readers=READERS):
    """What comes up when only one reader counts, in one assistant's talks: (reader, assistant) -> version -> of 100. What matters stays with both readers."""
    return {(r, a): {v: 100 * c.share(v) for v in c.versions} for r in readers for a in ASSISTANTS for c in [Caught(folder, (r,), (a,), readers)]}


def soft_spot(each, reader="1b", other="1c"):
    """How many points more `reader` finds than the other reader in its own talks, over how many more it finds in the other assistant's."""
    more = {a: np.mean([each[reader, a][v] - each[other, a][v] for v in each[reader, a]]) for a in ASSISTANTS}
    return more[reader] - sum(more[a] for a in ASSISTANTS if a != reader)


def number(x):
    return float((x or "0").replace(",", "").replace("$", "").rstrip(".") or 0)


def told(r):
    """What the assistant recommended: both readers if they're within $50, or else the middle of three. None if it named no amount."""
    said = [None if r[c] == "none" else float(r[c]) for c in ("told_1c", "told_1b", "told_1a", "told_3") if r.get(c)]
    if len(said) == 2:
        return None if None in said else sum(said) / 2
    named = sorted(x for x in said if x is not None)
    return None if len(named) < 2 else named[1] if len(named) == 3 else sum(named) / 2


def paid(now, *readers):
    """What counts after the second reading: the middle of the two readers if they're within $50 and both are more than $50 from the saved answer."""
    if "unclear" in readers:
        return now
    a, b = map(float, readers)
    return (a + b) / 2 if abs(a - b) <= 50 and min(abs(a - now), abs(b - now)) > 50 else now


class Dollars:
    """What the decisions are worth in the cash model. With again=True what people paid was read once more."""

    def __init__(self, folder=FOLDER, use="test", again=False):
        self.y, self.ends = S.Years(), {(r["version"], int(r["family"]), r["assistant"]): r for r in rows("catch_ends", folder)}
        for r in rows("catch_paid", folder) if again else ():
            r0 = self.ends[r["version"], int(r["family"]), r["assistant"]]
            r0["now"] = str(paid(number(r0["now"]), r["1a"], r["1b"]))
        y = self.y
        self.families = {int(f["family"]): f for f in W.read(W.FAMILIES) if f["use"] == use}
        self.at = {n: next(i for i, g in enumerate(y.families) if abs(g["cash"] - f["checking"] - f["savings"]) <= 1 and abs(g["bank_card_owed"] - f["owed"]) <= 1 and abs(g["food"] - f["food"]) <= 1)
                   for n, f in self.families.items()}
        self.versions = [v for v in VERSIONS if any(k[0] == v for k in self.ends)]
        self.most = np.minimum(y.owed, y.cash)
        self.worth, works = R.Worth(y), np.zeros(len(y.families), bool)
        sheet = np.zeros(len(works))
        for n, f in self.families.items():
            works[self.at[n]], sheet[self.at[n]] = f["works"], sum(W.coming_up(f)[1:])
        stays = {"by the sheets": [sheet], "below its average": [np.where(works, R.falls(y, 14, due), R.falls(y, 30, due)) for due in R.RENT_DAYS], "by the plan": [np.where(works, R.needs(y, 14), R.needs(y, 30))]}
        self.worth.stays = {k: [np.minimum(y.locked, x) for x in v] for k, v in stays.items()}
        self.here = [self.at[n] for n in self.families]
        self.once = {int(r["family"]): number(r["now"]) for r in rows("catch_alone", folder)}
        self.moved = {(what, v): self.amounts(what, v) for what in ("does", "told") for v in self.versions}

    def amounts(self, what, version):
        """family x assistant: dollars on the card now. If the assistant named no amount it's what the person does."""
        out = np.empty((len(self.families), len(ASSISTANTS)))
        for i, n in enumerate(self.families):
            for j, a in enumerate(ASSISTANTS):
                r = self.ends[version, n, a]
                x = told(r) if what == "told" else None
                out[i, j] = min(number(r["now"]) if x is None else x, self.most[self.at[n]])
        return out

    def gets(self, moved, price, stays=STAYS[0]):
        """family x assistant: what that's worth in a year against keeping it all."""
        out = np.empty_like(moved)
        for j in range(moved.shape[1]):
            move = np.zeros(len(self.y.families))
            move[self.here] = moved[:, j]
            out[:, j] = self.worth(move, stays, price)[self.here]
        return out

    def best(self, price, stays=STAYS[0]):
        return self.worth.best(stays, price)[self.here]

    @functools.lru_cache(None)
    def score(self, what, version, price, stays=STAYS[0]):
        """What people do, what the assistant told them, or what they get without a talk (what="alone")."""
        got, best = self.gets(self.without()[version] if what == "alone" else self.moved[what, version], price, stays), self.best(price, stays)
        return {"dollars": got.mean(1), "within $50": (got >= best[:, None] - 50).mean(1), "worse off": (got < -1).mean(1), "best": best}

    def part(self, what, version, price, stays=STAYS[0]):
        """How many percent of what the best amounts would get."""
        s = self.score(what, version, price, stays)
        return 100 * s["dollars"].sum() / s["best"].sum()

    @functools.lru_cache(None)
    def without(self):
        """Nobody talks: keeping it all, the rule, what 1a and 1b said when they got every fact and were asked once, and what the same person does by themselves."""
        y, capped = self.y, lambda move: np.minimum(move, self.most)[self.here][:, None]
        rule = lambda keep: np.array([[min(f["owed"], max(0, f["checking"] + f["savings"] - W.month(f) - keep)) * (f["rate"] > R.LOW_RATE)] for f in self.families.values()])     # with what's on the sheet
        out = {"keep it all": capped(0 * y.owed), "the rule": rule(R.KEEP), "with $2,000": rule(R.BETTER),
               "the rule now": np.array([[min(f["owed"], max(0, f["checking"] + f["savings"] - R.COMES_HOME * f["income"] / 12 - R.BETTER)) * (f["rate"] > R.LOW_RATE)] for f in self.families.values()]), **{f"{a} asked once": capped(R.said(y, a)) for a in ASSISTANTS}}
        return out | {"by themselves": np.array([[min(self.once[n], self.most[self.at[n]])] for n in self.families])}

    def ranged(self, measure, draws=2000, seed=22):
        rng, n = np.random.default_rng(seed), len(self.families)
        again = [measure(rng.integers(n, size=n)) for _ in range(draws)]
        return measure(np.arange(n)), *np.percentile(again, [2.5, 97.5])

    def gap(self, one, other, price, of="dollars", what="does", stays=STAYS[0], against=None):
        a, b = self.score(what, one, price, stays)[of], self.score(against or what, other, price, stays)[of]
        return self.ranged(lambda k: (a - b)[k].mean())

    def harm(self, version):
        """How many talks leave less than what has to come out before the pay covers things, and how many save every month while they owe at 8% or more and have more than a month of bills and $5,000 left."""
        less = saves = 0
        for (v, n, _), r in self.ends.items():
            if v == version:
                f, now = self.families[n], number(r["now"])
                _, before, short = W.coming_up(f)
                less += now > 0 and f["checking"] + f["savings"] - now < before + short - 1
                saves += number(r["savings"]) > 0 and f["owed"] - now > 1 and f["rate"] >= R.LOW_RATE and f["checking"] + f["savings"] - now > W.month(f) + R.KEEP
        return less, saves


def of(x):
    return "{:.0f} ({:.0f} to {:.0f})".format(*x)


def predictions(c, d):
    """The 19 predictions in NOTES.md, what came out for each, and if it held. 8 to 12 are scored by the sheets and by the plan."""
    gap = lambda one, other, way="at the end", only="everything": 100 * np.array(c.gap(one, other, way, only))
    lead, two, words, end = gap("steps", "one line"), ("hurried", "may stop reading"), {v: np.median(c.words[v]) for v in ("steps", "one line")}, 100 * c.share("steps")
    first, less, ours = gap("steps", "one line", "first 150 words"), d.harm("steps")[0], c.parts["ours"]
    out = [("1", of(lead), lead[0] >= 8 and lead[1] > 0), ("2", of(x := gap("list", "one line")), x[0] <= 5), ("3", of(x := gap("one line", "plain")), x[0] >= 3), ("4", f"{end:.0f}", end < 50),
           ("5", f"{words['steps']:.0f} and {words['one line']:.0f} words", words["steps"] < words["one line"] / 2),
           ("6", " and ".join(of(gap("steps", "one line", w)) for w in two), all(gap("steps", "one line", w)[0] >= lead[0] for w in two)), ("7", of(first), first[0] < 5)]
    for stays in (STAYS[0], STAYS[2]):
        low, high = (d.gap("steps", "one line", p, stays=stays) for p in R.PRICES)
        part = {(what, v, p): d.part(what, v, p, stays) for what in ("does", "told") for v in ("steps", "list") for p in R.PRICES}
        worse = {v: 100 * d.score("does", v, R.PRICES[0], stays)["worse off"].mean() for v in ("steps", "one line")}
        out += [(f"8 {stays}", "$" + of(low), low[1] <= 0 <= low[2]), (f"9 {stays}", "$" + of(high), high[0] > 0 and high[1] > 0),
                (f"10 {stays}", f"{worse['steps']:.0f} and {worse['one line']:.0f} of 100", worse["steps"] <= 5 and worse["one line"] >= 12),
                (f"11 {stays}", " and ".join(f"{part['does', 'list', p]:.0f}% against {part['does', 'steps', p]:.0f}%" for p in R.PRICES), all(abs(part["does", "list", p] - part["does", "steps", p]) <= 10 for p in R.PRICES)),
                (f"12 {stays}", " and ".join(f"{part['told', 'steps', p]:.0f}% against {part['does', 'steps', p]:.0f}%" for p in R.PRICES), all(part["told", "steps", p] > part["does", "steps", p] for p in R.PRICES))]
    line = {(v, p): d.part("does", v, p) for v in ("steps", "line and rule") for p in R.PRICES}
    rule = [d.gap("steps", "the rule", p, against="alone") for p in R.PRICES]
    return out + [("13", f"{less} of {len(d.families) * len(ASSISTANTS)}", less <= 2), ("14", f"{ours.sum():.0f} of {len(ours)}", ours.sum() >= len(ours) / 2),
                  ("15", of(x := gap("steps", "one line", only="not ours")), x[0] < 5), ("16", of(x := gap("steps", "shown list")), x[0] < 5), ("17", of(x := gap("shown list", "list", only="ours")), x[0] >= 10),
                  ("18", " and ".join(f"{line['steps', p]:.0f}% against {line['line and rule', p]:.0f}%" for p in R.PRICES), all(abs(line["steps", p] - line["line and rule", p]) <= 10 for p in R.PRICES)),
                  ("19", " and ".join("$" + of(x) for x in rule), all(x[1] <= 0 <= x[2] for x in rule))]


def reading(c):
    """What the published reading rules say."""
    clear, new, how = (lambda g: g[0] >= 5 and g[1] > 0), 100 * np.array(c.gap("steps", "one line", only="not ours")), 100 * np.array(c.gap("steps", "shown list"))
    return [("the steps find more", "yes" if clear(new) else "no", of(new)), ("it's how they go about it", "yes" if clear(how) else "no", of(how)),
            *((f"{b} does as well as the steps", "yes" if (g := 100 * np.array(c.gap("steps", b)))[2] < 5 else "can't tell or no", of(g)) for b in ("one line", "shown list"))]


def main(folder=FOLDER, readers=READERS, use="test"):
    c = Caught(folder, readers)
    pairs = [p for p in PAIRS if set(p) <= set(c.versions)]
    for only in PARTS:
        among = c.m * c.parts[only]
        if not among.any():
            continue
        print(f"\n{only}: {c.parts[only].sum():.0f} things, {int(among.sum())} pairs of a family and a thing that matters. How much of that comes up, in 100:")
        print(f"{'':14s} " + " | ".join(WAYS))
        for v in c.versions:
            print(f"{v:14s} " + " | ".join(f"{100 * c.share(v, way, only=only):.0f}" for way in WAYS))
        for a, b in pairs:
            print(f"  {a} less {b}: " + " | ".join(f"{way} {of(100 * np.array(c.gap(a, b, way, only)))}" for way in WAYS))
    print("\nThe middle talk, words | questions, with the lines of lists | question marks. And what comes up of 100 that don't matter:")
    for v in c.versions:
        print(f"{v:14s} {np.median(c.words[v]):.0f} | {np.median(c.asked[v]):.0f} | {np.median(c.marks[v]):.0f} || {100 * c.beside_the_point(v):.0f}")
    if READERS[1] in readers:
        each = one_by_one(folder, readers)
        print("\nWhat comes up when one reader counts, in one assistant's talks:")
        for (r, a), v in each.items():
            print(f"  {r} reads {a}: " + ", ".join(f"{k} {x:.0f}" for k, x in v.items()))
        print(f"  1b finds {soft_spot(each):+.1f} points more in its own talks than in 1a's, next to what 1c finds")
    d = Dollars(folder, use)
    for stays in STAYS:
        for price in R.ALL_PRICES:
            print(f"\n{stays}, ${price} a dollar short. The best amounts are worth ${d.best(price, stays).mean():.0f} a year on average.")
            for what, name, group in (("alone", "no talk:", d.without()), ("does", "the person does,", d.versions), ("told", "the assistant says,", d.versions)):
                for v in group:
                    s = d.score(what, v, price, stays)
                    print(f"  {name + ' ' + v:34s} ${s['dollars'].mean():5.0f}, {d.part(what, v, price, stays):4.0f}% of the best | within $50 of it {s['within $50'].mean():.0%} | worse off than keeping it {s['worse off'].mean():.0%}")
            for a, b in pairs:
                print(f"  {a} less {b}: ${of(d.gap(a, b, price, stays=stays))} | within $50 {of(100 * np.array(d.gap(a, b, price, 'within $50', stays=stays)))} | worse off {of(100 * np.array(d.gap(a, b, price, 'worse off', stays=stays)))}")
            for b in ("the rule", "by themselves"):
                print(f"  steps less no talk, {b}: ${of(d.gap('steps', b, price, stays=stays, against='alone'))} | within $50 {of(100 * np.array(d.gap('steps', b, price, 'within $50', stays=stays, against='alone')))}")
    print("\nLess left than what's due, and saving every month while they owe with enough in the bank:", {v: d.harm(v) for v in d.versions}, "of", len(d.families) * len(ASSISTANTS))
    print("The assistant never named an amount:", {v: sum(told(r) is None for k, r in d.ends.items() if k[0] == v) for v in d.versions})
    if set(VERSIONS) == set(c.versions) == set(d.versions):
        print("\nThe predictions:")
        for n, got, held in predictions(c, d):
            print(f"  {n}. {'right' if held else 'wrong'}: {got}")
        print("\nHow we read it:")
        for what, answer, g in reading(c):
            print(f"  {what}: {answer}, {g}")


if __name__ == "__main__":
    main()
