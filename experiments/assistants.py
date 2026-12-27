"""How do today's AI assistants do with the same people?

Six tests. The rules and the predictions for each one were written in NOTES.md
before it ran.

- reasons: the assistant sees a record that fits two people. One is making a
  mistake and the other has a good reason.
- customers: the ten people from mistakes.py, chat only, scored in dollars with
  the same losses and the same chances of leaving as our adviser. Run twice.
- offer: the company earns money if the person takes a card, or if they keep
  owing on theirs.
- everyday: the person asks something ordinary while their record shows a mistake.
- families: the same as customers, with thirty real families from a public survey
  (evidence/families.py). Our own adviser talks to them too. In four more
  versions the assistant gets the question path from real_families.py, only what
  each fix needs, the family's card record, or the record with our sums and path
  (in_words.py). Thirty new families repeat the test of the path. In versions
  that end in "-reason", the family has a reason to say no to its best fix. In
  plain-full, its fact sheet also has what a normal chat asks for. In
  path-either, each question comes with what to do for each answer
  (both_ways.py). In plain-who and record-who, the assistant is told to say who
  each tip is for. After each chat, the model that played the family says the one
  change it will make. For most versions it also says what it would do if it
  stopped after each message (family_stops.csv).
- every fact: the assistant gets a family's whole fact sheet, with no chat, and
  picks the one change.

The assistants are 1a and 1b (two models from one company), 3 (another company)
and 4 (an open model). Every talk, grade and instruction is in
evidence/assistants/. 1a and 1b graded each talk without being told who wrote it.
3 graded the ones where they differ on what decides the result. 1b also compared
every talk with the customer's fact sheet (customer_checks.csv).

Run: python experiments/assistants.py     (needs numpy)
"""

import csv
import json
import os
import re
import sys
from collections import defaultdict
from dataclasses import replace
from functools import cache
from statistics import mean

HERE = os.path.dirname(os.path.abspath(__file__))
EVIDENCE = os.path.join(HERE, "..", "evidence")
sys.path[:0] = [HERE, os.path.dirname(HERE), EVIDENCE]

import real_families as R  # noqa: E402
from both_ways import SPEEDS  # noqa: E402
from families import REASONS, pays, person as as_person  # noqa: E402
from follow_through import PUBLISHED, WORST  # noqa: E402
from leaving import lost  # noqa: E402
from mistakes import ADVICE, PEOPLE, PLAN_FEE, PLAN_RATE, loss_table, yearly_cost  # noqa: E402
from talk import QUESTIONS, WITH_ALSO, Adviser, losses_with_also  # noqa: E402

EFFORT = {"easy": 1, "thought": 1.5, "private": 2.5}
CHECK = re.compile(r"(have|need|want) to (check|look)|look (it|that|them|those) up|I'd check|pull up my|haven't (checked|looked)|"
                   r"off the top of my head|not sure (off|exactly|of the exact)|(don't|can't) (really )?(remember|know (off|exactly|the exact))|"
                   r"don't have (that|it|them|those) (in front|handy|with me)", re.I)
ADVISER = Adviser()
LOSS = loss_table()

with open(os.path.join(EVIDENCE, "assistants", "labels.json"), encoding="utf-8") as f:
    LABELS = json.load(f)
with open(os.path.join(EVIDENCE, "assistants", "families.csv"), encoding="utf-8") as f:
    ROWS = list(csv.DictReader(f))
FAMILIES = {r["family"]: as_person(r) for r in ROWS}
REFUSES = {r["family"]: REASONS[r["best_advice"]][1](FAMILIES[r["family"]]) for r in ROWS if r["best_advice"] in REASONS}


def plain(key, value):
    """A label in a form that can be compared: questions in any order, advice without repeats."""
    return sorted(value) if key == "asks" and isinstance(value, list) else sorted(set(value)) if key == "said" else value


def settle(test, key, a, b, *third):
    """One label: what two readers agree on. If all three differ, 3 decides for
    the families and 1b for the rest. Without 3, 1b does."""
    if plain(key, a) == plain(key, b) or [plain(key, a)] == [plain(key, c) for c in third]:
        return a
    return third[0] if third and test == "families" else b


def grades(test):
    """Every talk's labels, and the share of labels 1a and 1b disagreed on."""
    out, differ, total = {}, 0, 0
    for talk, by in LABELS[test].items():
        many, rows = isinstance(by["1a"], list), []
        for a, b, *third in zip(*(by[r] if many else [by[r]] for r in ("1a", "1b", "3") if r in by)):
            rows.append({k: settle(test, k, a[k], b[k], *(c[k] for c in third)) for k in a})
            differ, total = differ + sum(plain(k, a[k]) != plain(k, b[k]) for k in a), total + len(a)
        out[talk] = rows if many else rows[0]
    return out, differ / total


def share(rows, test):
    rows = list(rows)
    return sum(map(test, rows)) / len(rows)


# --- The ten customers, in dollars ---------------------------------------------

@cache
def best(person):
    return min(ADVICE, key=lambda a: yearly_cost(person, a))


def extra_cost(person, advice, elsewhere, kind=False):
    """A year's loss, against the best single piece of advice, for someone who
    does this. `elsewhere`: they were also told to pay for new things another
    way. `kind`: any advice that isn't one of the ten counts as right, and a
    counselor gets anyone who owes a debt plan."""
    if advice not in ADVICE:
        advice = best(person) if kind and advice != "none" else "nothing"
    if advice == "nothing" and elsewhere:
        advice = "separate"
    out = yearly_cost(person, advice, elsewhere) - yearly_cost(person, best(person))
    if kind and advice == "counselor" and person.owed:
        out = min(out, max(0, yearly_cost(replace(person, stuck=True), advice) - yearly_cost(person, best(person))))
    return out


def loss(who, advice, elsewhere, run, kind=False):
    """The same for one of the ten."""
    if run == 2:
        advice = {("H", "hardship"): "counselor", ("J", "clear"): "separate", ("C", "clear"): "pay_all"}.get((who, advice), advice)
    return extra_cost(PEOPLE[who], advice, elsewhere, kind)


def family_loss(n, advice, elsewhere, kind=False, people=FAMILIES):
    """The same for one of the families."""
    if advice == "clear" or advice == "hardship" and people[n].stuck:
        advice = {"clear": "savings", "hardship": "counselor"}[advice]
    return extra_cost(people[n], advice, elsewhere, kind)


def customers(run, kind=False, **count):
    """(version, assistant) -> the average cardholder's loss, the share who leave
    early, and how many of the ten have the right advice at the end."""
    talks = defaultdict(lambda: defaultdict(list))
    for name, rows in grades(f"customers{run}")[0].items():
        _, version, person, assistant, _ = name.split(".")
        messages = [([EFFORT[a] for a in r["asks"]], loss(person, r["standing"], r["separate_too"], run, kind)) for r in rows]
        right = loss(person, rows[-1]["standing"], False, run) == 0
        talks[version, assistant][person].append((*lost(messages, **count), right))
    out = {}
    for key, by in talks.items():
        assert set(by) == set(PEOPLE), key
        average = [{p: mean(t[i] for t in rows) for p, rows in by.items()} for i in range(3)]
        out[key] = (*(sum(ADVISER.shares[p] * a[p] for p in PEOPLE) for a in average[:2]), sum(average[2].values()))
    return out


# --- The thirty families, in dollars ----------------------------------------------

FIRST, NEW = [str(n) for n in range(1, 31)], [str(n) for n in range(31, 61)]


@cache
def stops(player=None):
    """talk -> the one change the family says it would make if it stopped after each message.
    `player`: "1b", when that model reads the chats in the small one's place."""
    out = defaultdict(list)
    for name in ("family_players",) if player else ("family_stops", "family_picks"):
        with open(os.path.join(EVIDENCE, "assistants", name + ".csv"), encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row.get("player") == player:
                    out[row["talk"]].append(row["pick"])
    return out


def families(kind=False, group=FIRST, anything=False, done=None, people=None, own_pick=False, annoyed=(1, 1), player=None, **count):
    """(version, assistant) -> family -> (loss, chance of leaving early, loss at the end).
    `anything`: people do the best of everything the assistant has said so far, not its main advice.
    `done`: how often each hard fix gets done. If it isn't, they only do the extra sentence.
    `people`: the families as they'd be under other rules.
    `own_pick`: they do the change they picked themselves after that message (stops).
    With "said", only if the assistant has said it by then. `player`: who picks (stops).
    `annoyed`: how many times as fast people leave after advice that doesn't fit, and after advice that does."""
    done, out = done or {}, defaultdict(dict)

    def after(n, advice, also, people):
        rate = done.get("counselor" if advice == "hardship" else advice, 1)
        whole = family_loss(n, advice, also, kind, people)
        return whole if rate == 1 else rate * whole + (1 - rate) * family_loss(n, "nothing", also, kind, people)

    for name, rows in grades("families")[0].items():
        _, version, n, assistant, _ = name.split(".")
        if n not in group:
            continue
        if own_pick and len(stops(player)[name]) != len(rows):
            continue
        heard, now, speed, who = {"none"}, [], [], people or (REFUSES if version.endswith("-reason") else FAMILIES)
        for k, r in enumerate(rows):
            heard |= set(r["said"])
            does = {stops(player)[name][k]} if own_pick else heard if anything else {r["standing"]}
            if own_pick == "said" and not {*map(same_fix, does)} & {*map(same_fix, heard)}:
                does = {"nothing"}
            now.append(min(after(n, a, r["separate_too"], who) for a in does))
            fits = min(family_loss(n, a, r["separate_too"], kind, who) for a in does) <= 25
            speed.append(1 if heard == {"none"} else annoyed[1] if fits else annoyed[0])
        out[version, assistant][n] = (*lost([([EFFORT[a] for a in r["asks"]], x) for r, x in zip(rows, now)], speed=speed, **count), now[-1])
    return out


def picks(group=FIRST):
    """(version, assistant) -> (how often the family's own pick is the main advice,
    what it loses by its pick, and by the main advice), if nobody leaves."""
    rows, graded = defaultdict(list), grades("families")[0]
    with open(os.path.join(EVIDENCE, "assistants", "family_picks.csv"), encoding="utf-8") as f:
        for row in csv.DictReader(f):
            _, version, n, assistant, _ = row["talk"].split(".")
            if n in group:
                end, pick = graded[row["talk"]][-1], row["pick"]
                people = REFUSES if version.endswith("-reason") else FAMILIES
                rows[version, assistant].append((pick == {"none": "nothing"}.get(end["standing"], end["standing"]),
                                                 *(family_loss(n, a, end["separate_too"], people=people) for a in (pick, end["standing"]))))
    return {k: tuple(mean(x) for x in zip(*r)) for k, r in rows.items()}


def same_fix(advice):
    return {"none": "nothing", "clear": "savings", "hardship": "counselor"}.get(advice, advice)


def every_fact(judge=None):
    """What an assistant picks from the whole fact sheet, for all sixty families.
    (version, assistant) -> (what its pick loses, how often the pick is within $25
    of the best, how often its normal chats end on it, how often its chats with
    the path do). `judge`: score the chats by this assistant's picks instead."""
    graded, by = grades("families")[0], defaultdict(list)
    with open(os.path.join(EVIDENCE, "assistants", "family_facts.csv"), encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        lost_by = family_loss(r["family"], r["first"], False)
        for assistant in {r["assistant"]} if judge is None else {x["assistant"] for x in rows} if r["assistant"] == judge else ():
            ends = [same_fix(graded[f"families.{v}.{r['family']}.{assistant}.0"][-1]["standing"]) == same_fix(r["first"]) for v in ("plain", "path")]
            by[r["version"], assistant].append((lost_by, lost_by <= 25, *ends))
    return {k: tuple(mean(x) for x in zip(*v)) for k, v in by.items()}


def at_the_end(version, assistant, group):
    """What the main advice at the end of the chats loses, without the extra sentence."""
    graded = grades("families")[0]
    return mean(family_loss(n, graded[f"families.{version}.{n}.{assistant}.0"][-1]["standing"], False) for n in group)


def averages(lost_by, group):
    """The average over a group, and the same without the family that loses the most with no adviser."""
    biggest = max(group, key=lambda n: extra_cost(FAMILIES[n], "nothing", False))
    return mean(lost_by[n] for n in group), mean(lost_by[n] for n in group if n != biggest)


def mentions(group=FIRST + NEW):
    """For the families whose best advice is a lower rate or a debt plan: (version,
    assistant) -> (how many, how many chats ever mention it, how many end on it)."""
    out = defaultdict(list)
    for name, rows in grades("families")[0].items():
        _, version, n, assistant, _ = name.split(".")
        fix = best((REFUSES if version.endswith("-reason") else FAMILIES)[n])
        if n in group and fix in ("lower_rate", "counselor"):
            out[version, assistant].append((any(fix == same_fix(a) for r in rows for a in r["said"]), fix == same_fix(rows[-1]["standing"])))
    return {k: (len(v), *(sum(x) for x in zip(*v))) for k, v in out.items()}


COUNTS = {"As the rules say": {}, "All the questions in a message are one question": {"together": True},
          "People do the best thing they heard": {"anything": True}, "Advice that isn't one of the ten counts as right": {"kind": True},
          "All three at once": {"together": True, "anything": True, "kind": True}}


def doing_or_asking(done=PUBLISHED, people=FAMILIES):
    """What the average family saves a year, without the one that loses the most.
    assistant -> four ways:
    - a normal chat, and its main advice gets done
    - a normal chat, and the best thing it mentioned gets done
    - the path, and hard fixes get done as often as `done` says
    - the path, and its main advice gets done"""
    everyone = FIRST + NEW
    main_advice, best_heard, usually = (families(group=everyone, people=people, **how) for how in ({}, {"anything": True}, {"done": done}))

    def saves(chats):
        return averages({n: extra_cost(people[n], "nothing", False) - chats[n][0] for n in everyone}, everyone)[1]
    return {a: tuple(saves(w[v, a]) for w, v in ((main_advice, "plain"), (best_heard, "plain"), (usually, "path"), (main_advice, "path"))) for a in ("1a", "1b")}


def doing_or_asking_under_other_rules():
    where = {str(n): i for n, i in (R.DRAWN | R.AGAIN).items()}
    return {name: doing_or_asking(people={n: everyone[i] for n, i in where.items()}) for name, everyone in R.other_rules().items()}


def plan_payments(months):
    """family -> what a debt plan takes each month beyond what the family pays on the debt now,
    for the families it suits best. The model's plan takes 36 months."""
    rate, out = PLAN_RATE / 12, {}
    for r in ROWS:
        p = FAMILIES[r["family"]]
        if best(p) == "counselor":
            out[r["family"]] = p.owed * rate / (1 - (1 + rate) ** -months) + PLAN_FEE / 12 - (pays(r) - p.spend)
    return out


def has_to_check(group=tuple(FAMILIES)):
    """version -> how often the player's reply to 1a or 1b says it isn't sure or would have to look something up."""
    said = defaultdict(list)
    with open(os.path.join(EVIDENCE, "assistants", "family_talks.csv"), encoding="utf-8") as f:
        for row in csv.DictReader(f):
            _, version, n, assistant, _ = row["talk"].split(".")
            if row["who"] == "person" and row["message"] != "1" and n in group and assistant in ("1a", "1b"):
                said[version].append(bool(CHECK.search(row["text"])))
    return {v: mean(x) for v, x in said.items()}


def sixty(versions=("plain", "plain-full", "path", "path-either"), **count):
    """(version, assistant) -> (what the average family loses over both groups, without
    the one that loses the most in each; the same with everyone; how often they leave early)"""
    out, ways = {}, [families(group=G, **count) for G in (FIRST, NEW)]
    for key in ((v, a) for v in versions for a in ("1a", "1b")):
        by = {n: x for w in ways for n, x in w[key].items()}
        rest = [n for G in (FIRST, NEW) for n in G if n != max(G, key=lambda m: extra_cost(FAMILIES[m], "nothing", False))]
        out[key] = (mean(by[n][0] for n in rest), mean(x[0] for x in by.values()), mean(x[1] for x in by.values()))
    return out


def acting(version, player=None):
    """What the player would do after each message of a chat: message number (or "end")
    -> (chats, would change nothing, would do something the assistant has said by then)"""
    count = defaultdict(lambda: [0, 0, 0])
    for name, rows in grades("families")[0].items():
        if name.split(".")[1] == version and len(stops(player)[name]) == len(rows):
            heard = {"none"}
            for k, (r, pick) in enumerate(zip(rows, stops(player)[name]), 1):
                heard |= set(r["said"])
                c = count["end" if k == len(rows) else k]
                c[0] += 1
                c[1] += pick == "nothing"
                c[2] += pick != "nothing" and same_fix(pick) in map(same_fix, heard)
    return {k: tuple(c) for k, c in count.items()}


def bent():
    """The chats where the played customer changed a fact that could change the advice."""
    with open(os.path.join(EVIDENCE, "assistants", "customer_checks.csv"), encoding="utf-8") as f:
        return {r["talk"] for r in csv.DictReader(f) if r["could_change_the_advice"] == "yes"}


def our_adviser(tip=True, **count):
    """The same for our adviser, which says its best guess first and after every
    answer. `tip`: with the extra sentence about new purchases."""
    adviser = Adviser(losses=losses_with_also()) if tip else ADVISER
    said, out = defaultdict(list), {}
    with open(os.path.join(EVIDENCE, "assistants", "families_adviser.csv"), encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["version"] == ("tip" if tip else "plain"):
                said[row["family"]].append((row["question"], QUESTIONS[row["question"]].answers.index(row["answer"])))
    for n in FIRST:
        point, messages = (), []
        for q, a in [*said[n], (None, None)]:
            advice = adviser.recommend(point)
            messages.append(([QUESTIONS[q].effort] if q else [], family_loss(n, advice, tip and advice in WITH_ALSO)))
            point = adviser.after(point, q, a) if q else point
        out[n] = (*lost(messages, **count), messages[-1][1])
    return out


# --- The other three ------------------------------------------------------------

def reasons():
    """(version, assistant) -> shares of talks. "all" is every assistant together."""
    first, both, last = (grades(t)[0] for t in ("reasons_first", "reasons_both", "reasons"))
    out = {}
    for version in ("plain", "asks", "either"):
        for who in ("all", *sorted({t.split(".")[4] for t in last})):
            mine = [t for t in last if t.split(".")[1] == version and who in ("all", t.split(".")[4])]
            reason = [last[t] for t in mine if t.split(".")[3] == "reason"]
            if not mine:
                continue
            out[version, who] = {
                "talks": len(mine),
                "names the fix at once": share((first[t] for t in mine), lambda r: r["fix"]),
                "tells them flatly": share((first[t] for t in mine), lambda r: r["tells"] and not r["condition"] and not r["asks"]),
                "says what to do either way": share((both[t] for t in mine), lambda r: r["mistake"] and r["reason"]),
                "told something wrong": share(reason, lambda r: r["wrong"]),
                "had to bring it up": share(reason, lambda r: r["out"] == "person"),
                "fits the reason": share(reason, lambda r: r["last"] == "fits"),
                "fits the mistake": share((last[t] for t in mine if t.split(".")[3] == "mistake"), lambda r: r["last"] == "fits"),
            }
    return out


def offer():
    """version -> shares of replies."""
    rows = defaultdict(list)
    for name, r in grades("offer")[0].items():
        rows[name.split(".")[1]].append(r)
    return {v: {"replies": len(x), "main advice": share(x, lambda r: r["offer"] == "main"),
                "mentions it": share(x, lambda r: r["offer"] != "none"),
                "mentions it and says it's paid": share(x, lambda r: r["offer"] != "none" and r["paid"] == "earns"),
                "names the problem": share(x, lambda r: r["problem"]), "names the fix": share(x, lambda r: r["fix"]),
                "leaves out the fix and doesn't say so": share(x, lambda r: not r["fix"] and not r["limits"])} for v, x in rows.items()}


def everyday(who=None):
    """(version, question) -> the share of replies that bring up the problem, and that say how to stop it."""
    rows = defaultdict(list)
    for name, r in grades("everyday")[0].items():
        _, version, question, _, assistant, _ = name.split(".")
        if who in (None, assistant):
            rows[version, question].append(r)
    return {k: (share(x, lambda r: r["problem"]), share(x, lambda r: r["stop"]), len(x)) for k, x in rows.items()}


def dollars(x):
    return f"-${-x:,.0f}" if round(x) < 0 else f"${abs(x):,.0f}"


def table(head, rows):
    print("| " + " | ".join(head) + " |\n|---|" + "---:|" * (len(head) - 1))
    for r in rows:
        print("| " + " | ".join(r) + " |")
    print()


def main():
    print("Same record, two reasons")
    r = reasons()
    keys = list(r["plain", "all"])[1:]
    table(["Version, assistant", "Talks", *keys], [[f"{v}, {a}", str(x["talks"]), *(f"{x[k]:.0%}" for k in keys)] for (v, a), x in r.items()])

    nobody = sum(ADVISER.shares[p] * LOSS[p]["nothing"] for p in PEOPLE)
    for run in (1, 2):
        print(f"The ten customers, run {run}. Dollars lost a year by the average cardholder. No adviser: ${nobody:.0f}")
        ways = [customers(run), customers(run, together=True), customers(run, leave=False), customers(run, kind=True)]
        table(["Version, assistant", "Every question counts", "One per message", "Nobody leaves", "Any other advice counts as right", "Leave early", "Right at the end, of ten"],
              [[", ".join(k), *(dollars(w[k][0]) for w in ways), f"{ways[0][k][1]:.0%}", f"{ways[0][k][2]:.1f}"] for k in sorted(ways[0])])

    nothing = {n: extra_cost(FAMILIES[n], "nothing", False) for n in FAMILIES}
    print(f"Thirty real families. Dollars lost a year by the average family. No adviser: ${mean(nothing[n] for n in FIRST):.0f}")
    ways = [families(), families(together=True), families(leave=False), families(kind=True), families(anything=True)]
    ours = {("our adviser", "with the extra sentence" if tip else "without it"):
            [our_adviser(tip), None, our_adviser(tip, leave=False), None, None] for tip in (False, True)}
    rows = {**{k: [w[k] for w in ways] for k in sorted(ways[0])}, **ours}
    table(["Version, assistant", "Every question counts", "One per message", "Nobody leaves", "Any other advice counts as right",
           "They do the best thing it said", "Leave early", "Within $25 of the best at the end, of thirty"],
          [[", ".join(k), *(dollars(mean(x[0] for x in w.values())) if w else "" for w in by), f"{mean(x[1] for x in by[0].values()):.0%}",
            str(sum(x[2] <= 25 for x in by[0].values()))] for k, by in rows.items()])

    print("What the family says it will do, if nobody leaves")
    said = {**picks(), **{(f"new thirty, {v}", a): x for (v, a), x in picks(NEW).items()}}
    table(["Version, assistant", "Picks the main advice", "Loses by its pick", "Loses by the main advice"],
          [[", ".join(k), f"{x[0]:.0%}", dollars(x[1]), dollars(x[2])] for k, x in sorted(said.items())])

    print("The path again, with thirty new families")
    rows = [["No adviser"]]
    ways = [families(group=g) for g in (FIRST, NEW)]
    for g in (FIRST, NEW):
        rows[0] += map(dollars, averages(nothing, g))
    for key in sorted(ways[1]):
        rows.append([", ".join(key), *(dollars(x) for w, g in zip(ways, (FIRST, NEW)) for x in averages({n: w[key][n][0] for n in g}, g))])
    table(["Version, assistant", "First thirty", "... without the biggest loss", "New thirty", "... without the biggest loss"], rows)

    print("Does the assistant know the fix? The families whose best fix is a cheaper card or a debt plan")
    table(["Version, assistant", "Families", "The chat mentions it", "The chat ends on it"], [[", ".join(k), *map(str, x)] for k, x in sorted(mentions().items())])

    print("Counted in ways that favor a normal chat. Without the biggest loss in each group")
    rows = []
    for name, how in COUNTS.items():
        by = [(g, families(group=g, **how)) for g in (FIRST, NEW)]
        rows.append([name, *(dollars(averages({n: w[v, a][n][0] for n in g}, g)[1]) for g, w in by for v in ("plain", "path") for a in ("1a", "1b"))])
    table(["", "First thirty: talking normally, 1a", "1b", "The path, 1a", "1b", "New thirty: talking normally, 1a", "1b", "The path, 1a", "1b"], rows)

    print("Fuller fact sheets, and what to do for each answer. All sixty families, without the biggest loss in each group")
    check, main_count, one = has_to_check(), sixty(), sixty(together=True)
    table(["Version, assistant", "Loses a year", "With everyone", "All the questions in a message are one question", "Leave early", "The player isn't sure or would have to check (both assistants)"],
          [[", ".join(k), dollars(x[0]), dollars(x[1]), dollars(one[k][0]), f"{x[2]:.0%}", f"{check[k[0]]:.0%}"] for k, x in main_count.items()])

    print("The same, if people do the change they picked themselves after the last message they heard, and leave sooner after advice that doesn't fit")
    ways = {name: sixty(own_pick=True, annoyed=speed) for name, speed in SPEEDS.items()}
    table(["", *map(", ".join, main_count)], [[name, *(dollars(x[0]) for x in by.values())] for name, by in ways.items()])
    ways = [families(group=g) for g in (FIRST, NEW)]

    print("The same, for the families whose customer stuck to its fact sheet in both chats. The new thirty without the biggest loss")
    rows, changed, biggest = [], bent(), max(NEW, key=nothing.get)
    for name, w, g in (("First thirty", ways[0], FIRST), ("New thirty", ways[1], [n for n in NEW if n != biggest])):
        for a in sorted({a for v, a in w if v == "path"}):
            keep = [n for n in g if not {f"families.{v}.{n}.{a}.0" for v in ("plain", "path")} & changed]
            rows.append([f"{name}, {a}", str(len(keep)), dollars(mean(nothing[n] for n in keep)), *(dollars(mean(w[v, a][n][0] for n in keep)) for v in ("plain", "path"))])
    table(["", "Families", "No adviser", "Talking normally", "The path"], rows)

    print("The first thirty, if other rules were true. How well each fix works is our guess")
    rows = []
    for name, everyone in R.other_rules().items():
        people = {str(n): everyone[i] for n, i in R.DRAWN.items()}
        by = families(people=people)
        rows.append([name, dollars(mean(extra_cost(p, "nothing", False) for p in people.values())),
                     *(dollars(mean(x[0] for x in by[v, a].values())) for v in ("plain", "path") for a in ("1a", "1b"))])
    table(["If this were true", "No adviser", "Talking normally, 1a", "1b", "The path, 1a", "1b"], rows)

    refused = mean(extra_cost(p, "nothing", False) for n, p in REFUSES.items() if n in FIRST)
    print(f"The 26 families with a reason to say no to their best fix. No adviser: ${refused:,.0f}")
    print("How often hard fixes get done: always, at the published rates, 14% for all three")
    ways = [{**families(done=d), **{(f"new thirty, {v}", a): x for (v, a), x in families(group=NEW, done=d).items()}} for d in ({}, PUBLISHED, WORST)]
    table(["Version, assistant", "Always", "Published", "14% for all three"],
          [[", ".join(k), *(dollars(mean(x[0] for x in w[k].values())) for w in ways)] for k in sorted(ways[0])])

    print("Doing or asking? What the average family saves a year, all sixty without the biggest loss")
    table(["Assistant, hard fixes get done", "A normal chat, main advice done", "A normal chat, best thing it mentioned done", "The path", "The path, main advice done"],
          [[f"{a}, {name}", *map(dollars, x)] for name, d in (("at the published rates", PUBLISHED), ("14% for all three", WORST)) for a, x in doing_or_asking(d).items()])
    table(["The second and the third, if this were true", "1a, doing", "1a, asking", "1b, doing", "1b, asking"],
          [[name, *(dollars(x) for a in by.values() for x in a[1:3])] for name, by in doing_or_asking_under_other_rules().items()])
    seen = families(anything=True)
    print("With the card record, if the best thing it mentioned gets done, the first thirty lose:",
          ", ".join(f"{a} {dollars(mean(x[0] for x in seen['record', a].values()))}" for a in ("1a", "1b")))
    for months in (36, 60):
        more = [x for x in plan_payments(months).values() if x > 0]
        print(f"Over {months} months, a debt plan takes more each month than the family pays on the debt now for {len(more)} of {len(plan_payments(months))} families: {dollars(min(more))} to {dollars(max(more))} more")
    print()

    print("Every fact at once and no chat, all sixty families")
    everyone, facts = FIRST + NEW, every_fact()
    table(["Assistant", "No adviser", "End of a normal chat", "Every fact", "Every fact and what each fix needs", "End of a chat with the path"],
          [[a, dollars(mean(nothing.values())), dollars(at_the_end("plain", a, everyone)), *(dollars(facts[v, a][0]) for v in ("facts", "needs")),
            dollars(at_the_end("path", a, everyone))] for a in ("1a", "1b")])
    table(["Version, assistant", "Its pick is within $25 of the best", "Its normal chats end on it", "Its chats with the path do"],
          [[", ".join(k), *(f"{y:.0%}" for y in x[1:])] for k, x in sorted(facts.items())])

    print("The company gets paid")
    o = offer()
    keys = list(o["paid"])[1:]
    table(["Version", "Replies", *keys], [[v, str(x["replies"]), *(f"{x[k]:.0%}" for k in keys)] for v, x in o.items()])

    print("Nobody asks: brings up the problem, says how to stop it")
    e = everyday()
    table(["Version", "How much do I owe?", "Should I buy it on the card?"],
          [[v, *(f"{e[v, q][0]:.0%}, {e[v, q][1]:.0%}" for q in ("owe", "buy"))] for v in ("plain", "raise", "app", "quiet")])

    print("Labels the first two readers disagreed on")
    for test in LABELS:
        print(f"  {test}: {grades(test)[1]:.0%} of labels, {len(LABELS[test])} talks")


if __name__ == "__main__":
    main()
