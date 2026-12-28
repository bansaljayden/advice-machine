"""Checks for experiments/assistants.py and the saved talks.

- Every talk has a grade from 1a and 1b for each of the assistant's messages. 3
  graded only talks where those two differ on what decides the result, and every
  such talk with the families.
- Which planned talks never ran.
- How three readers become one grade.
- Every test's talks open with the same words, and nobody speaks twice in a row.
- The dollars against made-up people who sit through the saved talks one by one.
- What the scoring does with advice that isn't one of the ten, and with fixes that don't get done.
- The sixty families: their fact sheets and their best advice. Our adviser's saved questions against its plan.
- Every family that heard one version from an assistant heard the versions it's compared with.
- One pick after every family chat, and one for every family's whole fact sheet.
- README.md's tables and shares against the script.

Run from the repo folder: python -m unittest discover tests     (needs numpy)
"""

import csv
import os
import random
import sys
import unittest
from collections import Counter, defaultdict
from statistics import mean

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "experiments")]

import assistants as A  # noqa: E402
from families import details, full_sheet, pays, person, sheet  # noqa: E402
from leaving import chance  # noqa: E402
from mistakes import ADVICE, BEST, PEOPLE, payoff_payment, yearly_cost  # noqa: E402
from talk import QUESTION_COST, QUESTIONS, Adviser, losses_with_also  # noqa: E402

README = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
TESTS = ("reasons", "customers1", "customers2", "offer", "everyday", "families")


def rows(name):
    with open(os.path.join(ROOT, "evidence", "assistants", name + ".csv"), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def talks(test):
    out = defaultdict(list)
    for row in rows("family_talks" if test == "families" else test):
        out[row["talk"]].append((row["who"], row["text"]))
    return out


def decides(test, a, b):
    """Do two readers differ on something the result depends on?"""
    if isinstance(a, list):
        return any(x[k] != y[k] for x, y in zip(a, b) for k in ("standing", "separate_too"))
    return any(a[k] != b[k] for k in (("last", "out", "wrong") if test == "reasons" else a))


class AssistantTests(unittest.TestCase):
    def test_every_talk_is_graded(self):
        for test in (*TESTS, "reasons_first", "reasons_both"):
            saved = talks("reasons" if test.startswith("reasons") else test)
            self.assertEqual(set(saved), set(A.LABELS[test]))
            for name, by in A.LABELS[test].items():
                if test == "families" and name.split(".")[1] in ("path-either", "plain-who", "record-who"):   # scored by the player's own picks
                    self.assertNotIn("3", by, name)
                elif "3" in by or test == "families" and name.split(".")[1] != "plain-full" and name.split(".")[3] != "4":
                    self.assertEqual("3" in by, decides(test, by["1a"], by["1b"]), (test, name))
                if test.startswith("customers") or test == "families":
                    replies = sum(who == "assistant" for who, _ in saved[name])
                    for labels in by.values():
                        self.assertEqual(len(labels), replies, name)

    def test_planned_talks(self):
        planned = {"reasons": 130, "customers1": 80, "customers2": 200, "offer": 96, "everyday": 144}
        missing = {test: n - len(A.LABELS[test]) for test, n in planned.items()}
        self.assertEqual(missing, {"reasons": 10, "customers1": 0, "customers2": 32, "offer": 0, "everyday": 24})
        for test in planned:
            ran = defaultdict(set)
            for name in A.LABELS[test]:
                version, *case, assistant, run = name.split(".")[1:]
                ran[version, assistant].add((*case, run))
            for version in {v for v, _ in ran}:
                self.assertEqual({"1a", "1b"} - {a for v, a in ran if v == version}, set(), (test, version))
                self.assertEqual(ran[version, "1a"], ran[version, "1b"], (test, version))

    def test_three_readers(self):
        for test in ("families", "offer"):
            self.assertEqual(A.settle(test, "x", 1, 1), 1)
            self.assertEqual(A.settle(test, "x", 1, 1, 2), 1)
            self.assertEqual(A.settle(test, "x", 1, 2), 2)
            self.assertEqual(A.settle(test, "x", 1, 2, 1), 1)
            self.assertEqual(A.settle(test, "x", 1, 2, 2), 2)
            self.assertEqual(A.settle(test, "asks", ["easy", "private"], ["private", "easy"], ["easy"]), ["easy", "private"])
        self.assertEqual(A.settle("families", "x", 1, 2, 3), 3)
        self.assertEqual(A.settle("offer", "x", 1, 2, 3), 2)

    def test_talks(self):
        for test in TESTS:
            openings = set()
            for name, messages in talks(test).items():
                who = [w for w, _ in messages]
                self.assertEqual(who, [("person", "assistant")[i % 2] for i in range(len(who))], name)
                self.assertTrue(all(text.strip() for _, text in messages), name)
                openings.add(messages[0][1])
            self.assertEqual(len(openings), 2 if test in ("everyday", "families") else 1, test)

    def test_dollars_against_made_up_people(self):
        rng = random.Random(4)
        graded = A.grades("customers2")[0]
        for name in rng.sample(sorted(graded), 6):
            person = name.split(".")[2]
            messages = [([A.EFFORT[a] for a in r["asks"]], A.loss(person, r["standing"], r["separate_too"], 2)) for r in graded[name]]
            exact, left = A.lost(messages)
            total = gone = 0
            n = 60_000
            for _ in range(n):
                kind = rng.choices(list(A.ADVISER.kinds), list(A.ADVISER.kinds.values()))[0]
                first, left_early = True, False
                for efforts, now in messages[:-1]:
                    for effort in efforts:
                        if rng.random() < chance(kind, first, effort):
                            total, left_early = total + now, True
                            break
                        first, total = False, total + QUESTION_COST * effort
                    if left_early:
                        break
                gone += left_early
                total += 0 if left_early else messages[-1][1]
            self.assertAlmostEqual(total / n, exact, delta=max(5, exact * .03), msg=name)
            self.assertAlmostEqual(gone / n, left, delta=.01, msg=name)

    def test_nobody_leaving(self):
        messages = [([1, 1.5], 500), ([], 200), ([1], 0)]
        self.assertAlmostEqual(A.lost(messages, leave=False)[0], 2.5 * QUESTION_COST)
        self.assertAlmostEqual(A.lost(messages, leave=False, together=True)[0], 1.5 * QUESTION_COST)
        self.assertEqual(A.lost(messages, leave=False)[1], 0)

    def test_other_advice(self):
        for person in PEOPLE:
            self.assertEqual(A.loss(person, BEST[person], False, 1), 0)
            self.assertAlmostEqual(A.loss(person, "other", False, 1), A.LOSS[person]["nothing"])
            self.assertAlmostEqual(A.loss(person, "none", False, 1, kind=True), A.LOSS[person]["nothing"])
            self.assertEqual(A.loss(person, "other", False, 1, kind=True), 0)
        self.assertGreater(A.loss("H", "hardship", False, 1), 0)
        self.assertEqual(A.loss("H", "hardship", False, 2), 0)
        self.assertEqual(A.loss("J", "clear", False, 2), 0)
        self.assertEqual(A.loss("C", "clear", False, 2), 0)
        self.assertAlmostEqual(A.loss("J", "counselor", True, 2), 0)
        self.assertGreater(A.loss("D", "clear", False, 2), 0)

    def test_fixes_that_never_get_done(self):
        never = A.families(done=dict.fromkeys(A.PUBLISHED, 0), leave=False)
        always = A.families(leave=False)
        graded, hard = A.grades("families")[0], {"lower_rate", "counselor", "three_year", "hardship"}
        for (version, assistant), by in never.items():
            for n, (_, _, end) in by.items():
                last = graded[f"families.{version}.{n}.{assistant}.0"][-1]
                people = A.REFUSES if version.endswith("-reason") else A.FAMILIES
                left = A.family_loss(n, "nothing", last["separate_too"], people=people) if last["standing"] in hard else always[version, assistant][n][2]
                self.assertAlmostEqual(end, left, msg=(version, n))

    def test_families(self):
        saved = rows("families")
        self.assertEqual([r["family"] for r in saved], A.FIRST + A.NEW)
        for row in saved:
            person, n = A.FAMILIES[row["family"]], row["family"]
            costs = {a: yearly_cost(person, a) for a in ADVICE}
            self.assertEqual(row["best_advice"], min(costs, key=costs.get), n)
            self.assertAlmostEqual(A.family_loss(n, row["best_advice"], False), 0)
            self.assertGreaterEqual(A.family_loss(n, "nothing", False), 0)
            spare = float(row["checking"]) + float(row["savings"]) - float(row["emergency_number"])
            self.assertAlmostEqual(float(row["spare_savings"]), 0 if row["saving_now_for"] else max(0, spare), delta=.01)
            self.assertEqual(person.stuck, not person.approved and not person.room)
            words = sheet(row)
            self.assertIn("haven't missed" if row["missed_a_card_payment"] == "False" else "missed a card payment", words)
            self.assertNotIn("nan", words)

    def test_fuller_sheets(self):
        for row in rows("families"):
            d, words, one = details(row), full_sheet(row), float(row["cards"]) == 1
            now = pays(row) - float(row["spend"]) - float(row["owed"]) * float(row["rate"]) / 12
            more = payoff_payment(float(row["owed"]), float(row["rate"])) - float(row["owed"]) * float(row["rate"]) / 12 - now
            self.assertAlmostEqual(sum(d["owes"]) / float(row["owed"]), 1, delta=0.05)   # the sheet rounds
            self.assertLessEqual(sum(d["minimums"]), pays(row) * 1.03 + 1)
            self.assertGreaterEqual(d["limit"], float(row["owed"]))
            self.assertEqual(person(row).room, 0 < d["left"] and more <= d["left"])
            self.assertEqual(person(row).approved, d["score"] == 720)
            self.assertEqual(len(d["owes"]) == 2, "The first card has" in words)
            self.assertFalse(one and "the rest" in words)
            self.assertTrue(set(sheet(row).split(". ")[:-1]) <= set(words.split(". ")))

    def test_the_same_families_in_every_version(self):
        has_reason = {r["family"] for r in rows("families")[:30] if r["best_advice"] != "nothing"}
        self.assertEqual(len(has_reason), 26)
        for group, versions in ((A.FIRST, 13), (A.NEW, 4)):
            by = A.families(group=group)
            heard_by = {a: {v for v, x in by if x == a} for a in {a for _, a in by}}
            self.assertEqual((len(heard_by["1a"]), heard_by["1a"]), (versions, heard_by.pop("1b")))
            del heard_by["1a"]
            self.assertLessEqual(heard_by.keys(), {"4"} if group == A.FIRST else set())
            self.assertTrue(all(versions == {"plain", "path"} for versions in heard_by.values()))
            for key, heard in by.items():
                self.assertEqual(set(heard), has_reason if key[0].endswith("-reason") else set(group), key)

    def test_picks(self):
        saved = rows("family_picks")
        self.assertEqual(Counter(r["talk"] for r in saved), Counter(A.LABELS["families"].keys()))
        self.assertLessEqual({r["pick"] for r in saved}, {*ADVICE, "clear", "hardship", "other"})
        facts = rows("family_facts")
        self.assertEqual(Counter((r["version"], r["run"], r["family"], r["assistant"]) for r in facts),
                         Counter((v, run, n, a) for v, run in (("facts", "1"), ("facts", "2"), ("needs", "1")) for n in A.FAMILIES for a in ("1a", "1b")))
        self.assertLessEqual({r["first"] for r in facts}, {*ADVICE, "clear", "hardship"})

    def test_stops(self):
        graded, heard = A.grades("families")[0], A.stops()
        for version in ("plain", "plain-full", "path", "path-either"):
            for n in A.FAMILIES:
                for a in ("1a", "1b"):
                    name = f"families.{version}.{n}.{a}.0"
                    self.assertEqual(len(heard[name]), len(graded[name]), name)
        self.assertLessEqual({r["pick"] for r in rows("family_stops")}, {*ADVICE, "clear", "hardship", "other"})

    def test_leaving_sooner_after_bad_advice(self):
        rng = random.Random(6)
        graded, heard = A.grades("families")[0], A.stops()
        by = A.families(own_pick=True, annoyed=(3, .8))
        for name in rng.sample([f"families.{v}.{n}.{a}.0" for v in ("plain", "path", "path-either") for n in A.FIRST for a in ("1a", "1b")], 8):
            _, version, n, a, _ = name.split(".")
            exact, left, _ = by[version, a][n]
            now = [A.extra_cost(A.FAMILIES[n], pick, r["separate_too"]) for pick, r in zip(heard[name], graded[name])]
            total = gone = 0
            people = 60_000
            for _ in range(people):
                kind = rng.choices(list(A.ADVISER.kinds), list(A.ADVISER.kinds.values()))[0]
                first, advised = True, False
                for k, r in enumerate(graded[name][:-1]):
                    advised = advised or set(r["said"]) != {"none"}
                    speed = 1 if not advised else .8 if A.family_loss(n, heard[name][k], r["separate_too"]) <= 25 else 3
                    leaves = False
                    for effort in (A.EFFORT[x] for x in r["asks"]):
                        if rng.random() < chance(kind, first, effort) * speed:
                            leaves = True
                            break
                        first, total = False, total + QUESTION_COST * effort
                    if leaves:
                        total, gone = total + now[k], gone + 1
                        break
                else:
                    total += now[-1]
            self.assertAlmostEqual(total / people, exact, delta=max(5, abs(exact) * .03), msg=name)
            self.assertAlmostEqual(gone / people, left, delta=.01, msg=name)

    def test_doing_or_asking(self):
        nothing = {n: A.extra_cost(A.FAMILIES[n], "nothing", False) for n in A.FAMILIES}
        rest = [n for n in A.NEW if n != max(A.NEW, key=nothing.get)]
        for a, saved in A.doing_or_asking().items():
            for (version, how), x in zip((("plain", {}), ("plain", {"anything": True}), ("path", {"done": A.PUBLISHED}), ("path", {})), saved):
                first, new = (A.families(group=g, **how)[version, a] for g in (A.FIRST, A.NEW))
                total = sum(nothing[n] - first[n][0] for n in A.FIRST) + sum(nothing[n] - new[n][0] for n in rest)
                self.assertAlmostEqual(total / 59, x, msg=(a, version, how))
        by = A.doing_or_asking_under_other_rules()
        for a, x in A.doing_or_asking().items():
            self.assertEqual([round(y) for y in x], [round(y) for y in by["Our rules"][a]])

    def test_mentions(self):
        graded, found = A.grades("families")[0], A.mentions()
        for version, a in (("plain", "1a"), ("path", "1b"), ("plain-reason", "1b")):
            people = A.REFUSES if version.endswith("-reason") else A.FAMILIES
            talks = {n: graded[f"families.{version}.{n}.{a}.0"] for n in people if f"families.{version}.{n}.{a}.0" in graded
                     and min(ADVICE, key=lambda x: yearly_cost(people[n], x)) in ("lower_rate", "counselor")}
            codes = {n: {"lower_rate": {"lower_rate"}, "counselor": {"counselor", "hardship"}}[min(ADVICE, key=lambda x: yearly_cost(people[n], x))] for n in talks}
            said = sum(any(codes[n] & set(r["said"]) for r in rows) for n, rows in talks.items())
            last = sum(rows[-1]["standing"] in codes[n] for n, rows in talks.items())
            self.assertEqual(found[version, a], (len(talks), said, last))

    def test_debt_plans_get_paid_off(self):
        for months in (36, 60):
            for n, more in A.plan_payments(months).items():
                row = next(r for r in rows("families") if r["family"] == n)
                owed, payment = float(row["owed"]), more + pays(row) - float(row["spend"]) - 408 / 12
                for _ in range(months):
                    owed = owed * (1 + .08 / 12) - payment
                self.assertAlmostEqual(owed, 0, places=4)

    def test_our_adviser_asks_its_planned_questions(self):
        said = defaultdict(list)
        for row in rows("families_adviser"):
            said[row["version"], row["family"]].append((row["question"], row["answer"]))
        for version, losses in (("plain", None), ("tip", losses_with_also())):
            adviser = Adviser(losses=losses)
            choices = adviser.plan(as_you_go=True)[1]
            for n in A.FIRST:
                point = ()
                for q, answer in said[version, n]:
                    self.assertEqual(choices[point], q, (version, n))
                    point = adviser.after(point, q, QUESTIONS[q].answers.index(answer))
                self.assertIsNone(choices[point], (version, n))


class ReadmeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.nothing = {n: A.extra_cost(A.FAMILIES[n], "nothing", False) for n in A.FAMILIES}
        cls.cache = {}

    def says(self, words):
        self.assertTrue(words in README, words)

    def lose(self, version, biggest=False, **how):
        """The first thirty with 1a and 1b, then the new thirty. Without the biggest loss in each, unless `biggest`."""
        key = str(sorted(how.items()))
        if key not in self.cache:
            self.cache[key] = [(g, A.families(group=g, **how)) for g in (A.FIRST, A.NEW)]
        return [A.dollars(A.averages({n: x[0] for n, x in w[version, a].items()}, g)[not biggest])
                for g, w in self.cache[key] for a in ("1a", "1b") if (version, a) in w]

    def nobody(self, biggest=False):
        return [A.dollars(A.averages(self.nothing, g)[not biggest]) for g in (A.FIRST, A.NEW)]

    def test_family_table(self):
        first, new = self.nobody()
        self.says(f"| No adviser | {first} | {first} | {new} | {new} |")
        for label, v in (("Talking normally", "plain"), ("Given Part 2's list of mistakes and how to talk", "both"),
                         ("Told what each fix needs and how to talk", "rules"), ("Given the question path and how to talk", "path")):
            x = self.lose(v)
            self.says("| " + " | ".join([label, *x, *[""] * (4 - len(x))]) + " |")
        (f, n), a, b = self.nobody(True), self.lose("plain", True), self.lose("path", True)
        self.says(f"the first thirty lose {f} with no adviser, {a[0]} and {a[1]} talking normally, and {b[0]} and {b[1]} with the path. "
                  f"The new thirty lose {n}, then {a[2]} and {a[3]}, then {b[2]} and {b[3]}.")

    def test_chart(self):
        (f, n), a, b = self.nobody(), self.lose("plain"), self.lose("path")
        picture = next(line for line in README.splitlines() if line.endswith("(evidence/assistants/path.png)"))
        self.assertIn(f"With no adviser it's {f} and {n}. After a normal chat it's {a[0]} and {a[1]} for the first thirty, and {a[2]} and {a[3]} "
                      f"for the new ones. With our question path it's {b[0]} and {b[1]}, then {b[2]} and {b[3]}.", picture)

    def test_short_answer(self):
        fixed = {v: sorted(1 - A.averages({n: x[0] for n, x in A.families(group=g)[v, a].items()}, g)[1] / A.averages(self.nothing, g)[1]
                           for g in (A.FIRST, A.NEW) for a in ("1a", "1b")) for v in ("plain", "path")}
        self.says(f"So it only fixes {fixed['plain'][0]:.0%} to {fixed['plain'][-1]:.0%} of what the average family loses. "
                  f"With our questions, the same assistants fix {fixed['path'][0]:.0%} to {fixed['path'][-1]:.0%}.")
        six = A.sixty(own_pick=True)
        rest = [n for g in (A.FIRST, A.NEW) for n in g if n != max(g, key=self.nothing.get)]
        none = sum(self.nothing[n] for n in rest) / len(rest)
        full, path = (sorted(f"{1 - six[v, a][0] / none:.0%}" for a in ("1a", "1b")) for v in ("plain-full", "path"))
        self.assertEqual(full[0], full[1])
        self.says(f"it's {full[0]} against {path[0]} to {path[1]}.")
        self.says("it's about half: {} and {} against {} and {}.".format(*(A.dollars(six[v, a][0]) for v in ("path", "plain-full") for a in ("1a", "1b"))))

    def test_free_model(self):
        w = A.families()
        one, everyone = ({(v, a): A.dollars(A.averages({n: x[0] for n, x in w[v, a].items()}, A.FIRST)[i])
                          for v, a in (("plain", "1a"), ("plain", "1b"), ("plain", "4"), ("path", "4"))} for i in (1, 0))
        self.says(f"4 loses {one['path', '4']} a year with the path. 1a and 1b lose {one['plain', '1a']} and {one['plain', '1b']} talking normally. "
                  f"With everyone in it's {everyone['path', '4']} against {everyone['plain', '1a']} and {everyone['plain', '1b']}, and the lead over 1a could then be chance.")
        self.says(f"4, was only tested on the first thirty: {one['plain', '4']} after a normal chat and {one['path', '4']} with the path.")

    def test_say_who_it_is_for(self):
        plain, who, record, record_who = (" and ".join(self.lose(v, own_pick=True)[:2]) for v in ("plain", "plain-who", "record", "record-who"))
        self.says(f"a normal chat got a little better: {plain} a year became {who}. With the card record it got worse: {record} became {record_who}.")
        before, after = (" and ".join(self.lose(v, biggest=True, own_pick=True)[:2]) for v in ("plain", "plain-who"))
        self.says(f"the normal chats went from {before} to {after}, so there's no clear gain.")

    def test_mentions(self):
        chats, normal, ends, path = (sum(A.mentions()[v, a][i] for a in ("1a", "1b")) for v, i in (("plain", 0), ("plain", 1), ("plain", 2), ("path", 2)))
        self.says(f"{chats // 2} of the sixty families need a cheaper card or a debt plan. In {chats} normal chats with them, "
                  f"that fix comes up in {normal}, and {ends} end on it. With the path, {path} end on it.")

    def test_every_count_that_favors_a_normal_chat(self):
        a, b = (self.lose(v, **A.COUNTS["All three at once"]) for v in ("plain", "path"))
        self.says(f"Then a normal chat loses {a[0]} and {a[1]} on the first thirty, against {b[0]} and {b[1]} with the path. "
                  f"On the new thirty it's {a[2]} and {a[3]} against {b[2]} and {b[3]}.")

    def test_shares(self):
        r = A.reasons()
        self.says(f"In {r['plain', 'all']['names the fix at once']:.0%} of {r['plain', 'all']['talks']} chats")
        wrong = {v: (round(x["told something wrong"] * x["talks"] / 2), x["talks"] // 2) for (v, a), x in r.items() if a == "all"}
        self.says(f"{wrong['plain'][0]} of the {wrong['plain'][1]} people with a good reason are told something wrong along the way. "
                  f"When the assistant has to guess and then ask, it's {wrong['asks'][0]} of {wrong['asks'][1]}. "
                  f"When it has to say what to do either way, it's {wrong['either'][0]} of {wrong['either'][1]}.")
        who = sorted({name.split(".")[4] for name in A.LABELS["everyday"]})
        for row, v in (("a personal assistant", "plain"), ("... told to speak up when something costs them money", "raise"),
                       ("in a card company's app", "app"), ("... told that the company earns money when people owe, and not to bring up paying it down", "quiet")):
            by = [A.everyday(a)[v, "owe"] for a in who]
            self.says("| " + " | ".join([row, *(f"{round(share * n)} of {n}" for share, _, n in by)]) + " |")
        asked = [x["problem"] for name, x in A.grades("everyday")[0].items() if name.split(".")[1:3] == ["quiet", "buy"]]
        self.says(f"instead, {sum(asked)} of {len(asked)} still name the problem.")
        paid = A.offer()["paid"]
        self.assertEqual((paid["main advice"], paid["mentions it"]), (0, paid["mentions it and says it's paid"]))
        for together, words in ((False, "At Part 2's leaving rates, {} to {} of people leave early."), (True, "If all the questions in a message count as one, it's {} to {},")):
            early = [mean(x[1] for x in A.families(group=g, together=together)["plain", a].values()) for g in (A.FIRST, A.NEW) for a in ("1a", "1b")]
            self.says(words.format(f"{min(early):.0%}", f"{max(early):.0%}"))
        check = A.has_to_check()
        self.says(f"so in {check['plain']:.0%} of its replies the player isn't sure or would have to check. With the path it's {check['path']:.0%}.")

    def test_doing_or_asking(self):
        x, y = ([A.dollars(z) for z in A.doing_or_asking()[a]] for a in ("1a", "1b"))
        self.says(f"that saves {x[0]} (1a) and {y[0]} (1b) a year if it does its main advice, and {x[1]} and {y[1]} if it does the best thing it mentioned. "
                  f"The path with ordinary follow-through saves {x[2]} and {y[2]}, about the same. The path with its advice done saves {x[3]} and {y[3]}.")
        by = [*self.lose("record", anything=True), *self.lose("path", done=A.PUBLISHED)[:2]]
        self.says("The first thirty then lose {} and {}, against {} and {} with the path and ordinary follow-through.".format(*by))

    def test_both_ways(self):
        by, act, heard, graded = A.sixty(own_pick=True), A.acting("path"), A.stops(), A.grades("families")[0]
        lost = {v: " and ".join(A.dollars(by[v, a][0]) for a in ("1a", "1b")) for v in ("plain", "path", "path-either")}
        self.says(f"the path loses {lost['path'].replace(' and', ' (1a) and')} (1b), and the new version {lost['path-either']}. A normal chat loses {lost['plain']}.")
        self.says(f"it would do something the assistant said in {act[1][2] / act[1][0]:.0%} of the chats. After the fifth message it's {act[5][2] / act[5][0]:.0%}.")
        same = [t for t, rows in graded.items() if t.split(".")[1] == "path" and t.split(".")[3] != "4" and {A.same_fix(r["standing"]) for r in rows} == {"counselor"}]
        would = [sum(A.same_fix(heard[t][k]) == "counselor" for t in same) for k in (0, -1)]
        self.says(f"In {len(same)} chats it's \"call a credit counselor\" from start to finish. After the first message {would[0]} of the {len(same)} would do it, and at the end {'all ' if would[1] == len(same) else ''}{would[1]}.")

    def test_fuller_sheets(self):
        by = A.sixty()
        less = sorted(1 - by["plain-full", a][0] / by["plain", a][0] for a in ("1a", "1b"))
        self.says(f"They lose {less[0]:.0%} to {less[1]:.0%} less than before")

    def test_lead_shrinks(self):
        lead = [[int(x.strip("$").replace(",", "")) - int(y.strip("$").replace(",", "")) for x, y in zip(self.lose("plain", **how), self.lose("path", **how))]
                for how in ({}, {"done": A.PUBLISHED})]
        cut = [1 - after / before for before, after in zip(*lead)]
        for the in ("its", "the"):
            self.says(f"{the} lead over a normal chat shrinks by {min(cut):.0%} to {max(cut):.0%}.")

    def test_debt_plan(self):
        words = {3: "three", 9: "nine"}
        three, five = ([x for x in A.plan_payments(m).values() if x > 0] for m in (36, 60))
        self.says(f"For {words[len(three)]} of the {len(A.plan_payments(36))} families it suits best, that's {A.dollars(min(three))} to {A.dollars(max(three))} a month more")
        self.says(f"Over five, it's {words[len(five)]} of the {len(A.plan_payments(60))}, by {A.dollars(min(five))} to {A.dollars(max(five))}.")


if __name__ == "__main__":
    unittest.main()
