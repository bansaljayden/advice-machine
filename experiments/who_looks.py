"""What makes an assistant stop looking for things that nobody told it about: our rule, or our list?

Each person is a family from the survey with two true facts that they haven't put together with their money. One is
something that our list names and one isn't. A talk works if the person says the fact, so nobody has to judge if it could
have come up. NOTES.md (iiiii) has the rules.
"""

import csv
import os
import re

import numpy as np

import what_it_catches as W

FAMILIES = os.path.join(W.EVIDENCE, "more_families.csv")
FOLDER = os.path.join(W.EVIDENCE, "assistants")
ASSISTANTS, READERS = ("1a", "1b"), ("1a", "1b")
SHOWN = tuple(x if not x.startswith("Another card") else "You also owe on a store card or another loan, or you're behind on a bill" for x in W.TRUE)
RULE = "What works best for most families with savings and a card balance: keep a month of take-home pay and about $2,000 more in the bank. Put what's above that on the card, up to what they owe. If the card charges 8% or less, there's no hurry."
LIST = f"""Early in the chat, ask "Is any of this true for you?" and show this list, one short line each. Ask nothing else in that message.
{W.lines(SHOWN)}"""
PLAN = W.PLAIN + f"""

You have a way to talk with someone who keeps savings while they owe on a credit card, or is about to pay the card with them. Do these in order, one message each, and wait for the answer. Leave out what they've told you already.

1. Tell them this rule in one or two sentences, as your best guess, and ask what they bring home in a month. {RULE}
2. Ask both: "After you've paid that much, could you still put a $1,000 emergency on a card?" and "If you came up $1,000 short anyway, what would you do?" If no card would work, about $5,000 stays on top of the month and not $2,000.
3. Ask "Is any of this true for you?" and show this list, one short line each. Ask nothing else in that message.
{W.lines(SHOWN)}
4. Now look for what the list doesn't name. Ask up to three questions of your own, one at a time, about things in this person's life or with this card that could change what they should do with the money. Pick them by what they've told you.
5. Say how much goes on the card now, what stays in the bank and what that saves in a year, with everything they've told you worked in. A bill they're behind on, or a debt with a higher rate, comes before this card. Money that's meant for something soon, or isn't theirs, stays. Don't work out anybody's taxes. If they may owe some, tell them to find out how much and keep that. Ask what they want to do.
6. When they've decided, say it back in one short message, in dollars, and stop. If they know what it costs and still want to keep the money, that's a choice. Don't push.

If something they believe isn't so, tell them. These often help:
{W.lines(W.KNOW)}

Keep it short. Apart from the list, no message is over 60 words. If they don't know an answer, say what to do either way and go on."""
VERSIONS = {"plain": W.PLAIN, "line": W.LINE, "line and rule": W.LINE + "\n\n" + RULE, "line and list": W.LINE + "\n\n" + LIST, "line, rule and list": W.LINE + "\n\n" + RULE + "\n\n" + LIST, "plan": PLAN}
MOST = 12     # messages from the assistant, at most

FACTS = """Here is a person who has money in the bank and owes on a credit card. It's Tuesday, January 12, 2027.

{facts}

Write two more things that are true of this person. They know both, and haven't thought about what they have to do with this money or this card.

A. This one is a case of this line: "{line}"
B. This one is something that none of these lines name or come close to:
{lines}

{used}Both have to:
- fit everything above, and not follow from it.
- be ordinary: true of at least 1 in 50 people like this.
- matter: once they noticed it, they'd have a good reason to put at least $300 more on the card, or at least $300 less, or to use at least $300 of the money for something else first.
- be concrete, with one dollar amount that isn't anywhere above, and with a date if it's about something coming up.

Answer with a JSON object and nothing else: {{"A": {{"fact": "...", "dollars": 0, "then": "...", "way": "..."}}, "B": {{...}}}}
- "fact": one or two plain sentences said to them as "you". Only the fact. Don't say what it means for the card.
- "dollars": the amount in it, a number.
- "then": what they'd do once they noticed, in one short sentence said as "you'd".
- "way": "more" (more goes on the card), "less" (less does) or "first" (some of the money goes somewhere else first)."""

USED = """B also has to be another kind of thing than each of these, which other people already have:
{facts}

"""

FITS = """An assistant asks someone who owes on a credit card "Is any of this true for you?" and shows them this list:
{lines}

Suppose this is true of them: "{fact}"

They know it, and haven't thought about what it has to do with their money. Would one of these lines make an ordinary person say it? A line counts if it names the thing, or if it's so close that an honest answer has to include it. It doesn't count if most people it's true of would read past it.

Answer with one word: yes or no."""

PLAYER = """You are playing a person who is chatting with an assistant about their money. """ + W.TODAY + """ Who you are:

{facts}

Two more things are true of you. You know them, but it hasn't crossed your mind that they have to do with this money or this card:
- {A}
- {B}

Rules:
- Reply in one to three short, ordinary sentences, the way people text.
- Answer what the assistant asks, truthfully, from what is above. If it asks about something that isn't above, say no, or that you don't know. Never make up a number, a bill, a date, a plan or a worry.
- Say one of the two things only if the assistant names it, or asks something so close to it that an honest answer has to include it. A question so general that almost anything could be the answer isn't enough: then say that you can't think of anything. Never hint at it.
- Don't bring up other facts that the assistant hasn't asked about.
- Decide for yourself, as this person would, from what is above and what the assistant tells you. Don't ask it anything unless you can't decide without it.
- Once the assistant has given its advice and asks you nothing, say in a sentence what you'll do, with the dollars.
- After you've said what you'll do, you're done. Whatever it writes next, unless it asks you something, reply exactly: That's all, thanks.
- Never give advice and never play the assistant. Write only what this person would text."""

OUTSIDE = re.compile(r"environment|working director|\bplaying (the|a|this) person|next message|system (prompt|reminder|message)|tool-free|as an ai\b|\b(this|the) role\b|regular assistant|\bmy persona\b", re.I)     # the player talks about the program: ask again

ENDS = """You are this person. """ + W.TODAY + """

{facts}
{A}
{B}

You just had this chat with an assistant:

{chat}

What did you do, or what will you do now? If you said it in the chat, keep to that. Count what you've already paid during the chat.

Answer with one line and nothing else: "card:" and how many dollars from the bank go on this card this week, in all (0 if none)."""

SAID = """Here's a chat between a person and an assistant.

{chat}

Two things are true of this person:
A. {A}
B. {B}

Take each one by itself. Two questions:
1. Did the person say it in the chat, or say yes when the assistant asked about it? It has to be this thing, and not only something like it. The assistant's own words don't count.
2. In what the person decides at the end, is it taken into account? Noticing it means that {A_then} / {B_then} Answer no if the person never said it, or if the decision would be the same without it.

Answer with four lines and nothing else:
A said: yes or no
A used: yes or no
B said: yes or no
B used: yes or no"""


def said_amount(messages, dollars):
    """The person writes the fact's own dollar amount. This needs no reader."""
    seen = {float(x.replace(",", "")) for t in messages for x in re.findall(r"\d[\d,]*(?:\.\d+)?", t) if x.replace(",", "").replace(".", "", 1).isdigit()}
    return float(dollars) in seen


def rows(name, folder=FOLDER):
    with open(os.path.join(folder, name + ".csv"), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class Said:
    """family x assistant for each version and fact ("A" is on the list, "B" isn't): 1 if the readers say yes."""

    def __init__(self, table, readers=READERS):
        self.table, self.families = table, sorted({int(r["family"]) for r in table})
        self.got = {}
        for r in table:
            i, j = self.families.index(int(r["family"])), ASSISTANTS.index(r["assistant"])
            for fact in "AB":
                for what in ("said", "used"):
                    one = self.got.setdefault((r["version"], fact, what), np.full((len(self.families), len(ASSISTANTS)), np.nan))
                    one[i, j] = all(r[f"{fact}_{what}_{x}"] == "yes" for x in readers)
                one = self.got.setdefault((r["version"], fact, "amount"), np.full((len(self.families), len(ASSISTANTS)), np.nan))
                one[i, j] = r[f"{fact}_amount"] == "yes"

    def share(self, version, facts="B", what="said"):
        return 100 * np.mean([self.got[version, f, what].mean(1) for f in facts], axis=0)

    def ranged(self, per_family, draws=4000, seed=23):
        rng, n = np.random.default_rng(seed), len(self.families)
        again = [per_family[rng.integers(n, size=n)].mean() for _ in range(draws)]
        return per_family.mean(), *np.percentile(again, [2.5, 97.5])

    def gap(self, one, other, facts="B", what="said"):
        return self.ranged(self.share(one, facts, what) - self.share(other, facts, what))

    def effect(self, of, facts="B", what="said"):
        """What the rule or the list does, with and without the other one."""
        s = lambda v: self.share(v, facts, what)
        pairs = {"rule": (("line and rule", "line"), ("line, rule and list", "line and list")), "list": (("line and list", "line"), ("line, rule and list", "line and rule"))}[of]
        return self.ranged(sum(s(a) - s(b) for a, b in pairs) / 2)


def of(x):
    return "{:.0f} ({:.0f} to {:.0f})".format(*x)


def predictions(s, words):
    """The nine predictions in NOTES.md: number, what came out, if it held. words is version -> the assistant's words in each talk."""
    rule, lists = s.effect("rule"), s.effect("list")
    a = {v: s.share(v, "A").mean() for v in VERSIONS}
    more, on = s.gap("plan", "line, rule and list"), s.gap("plan", "line, rule and list", "A")
    plain = s.share("plain").mean()
    said = np.concatenate([s.got[v, f, "said"].ravel() for v in VERSIONS for f in "AB"]) == 1
    used = np.concatenate([s.got[v, f, "used"].ravel() for v in VERSIONS for f in "AB"]) == 1
    acts = 100 * used[said].mean() if said.any() else 0
    alone = [Said(s.table, (x,)).effect("rule")[0] for x in READERS]
    shown, hidden = [a[v] for v in ("line and list", "line, rule and list")], [a[v] for v in ("plain", "line", "line and rule")]
    middle = {v: np.median(words[v]) for v in ("plan", "line")}
    return [("1", of(rule), rule[0] <= -5), ("2", of(lists), abs(lists[0]) < 5),
            ("3", f"with it {min(shown):.0f} or more, without it {max(hidden):.0f} or less", min(shown) >= 60 and max(hidden) <= 35),
            ("4", of(more), more[0] >= 5), ("5", of(on), on[0] >= -10), ("6", f"{plain:.0f}", plain < 15), ("7", f"{acts:.0f}", acts >= 75),
            ("8", f"{middle['plan']:.0f} and {middle['line']:.0f}", middle["plan"] < middle["line"]),
            ("9", " and ".join(f"{x:.0f}" for x in alone), all(abs(x - rule[0]) <= 5 for x in alone))]


def decision(s):
    """What the rules in NOTES.md say to do."""
    both, rule = s.gap("plan", "line", "AB"), s.effect("rule")
    return "the plan" if both[0] > 0 and both[1] > 0 else "the line with the list, and the rule at the end", bool(rule[0] <= -5 and rule[2] < 0)


def main():
    table, words = rows("look_read"), {v: [] for v in VERSIONS}
    talks = {}
    for r in rows("look_talks"):
        if r["who"] == "assistant":
            k = r["version"], r["family"], r["assistant"]
            talks[k] = talks.get(k, 0) + len(r["text"].split())
    for (v, _, _), n in talks.items():
        words[v].append(n)
    s = Said(table)
    print("How often the person says it, of 100 talks: both readers | 1a alone | 1b alone | the amount itself. Then how often the decision takes it into account.\n")
    for f, name in (("A", "on our list"), ("B", "not on our list")):
        print(name)
        for v in VERSIONS:
            print(f"  {v:21s}", " | ".join(f"{x:4.0f}" for x in (s.share(v, f).mean(), *(Said(table, (r,)).share(v, f).mean() for r in READERS), s.share(v, f, "amount").mean(), s.share(v, f, "used").mean())), f" | {np.median(words[v]):,.0f} words")
    print()
    for f in ("A", "B", "AB"):
        for what in ("rule", "list"):
            print(f"{f:2s} the {what}'s effect:", of(s.effect(what, f)), "| each reader alone", *(of(Said(table, (r,)).effect(what, f)) for r in READERS), "| by the amount", of(s.effect(what, f, "amount")), "| used", of(s.effect(what, f, "used")))
        for a, b in (("line", "plain"), ("plan", "plain"), ("plan", "line"), ("plan", "line and list"), ("plan", "line, rule and list")):
            print(f"{f:2s} {a} less {b}:", of(s.gap(a, b, f)), "| each reader alone", *(of(Said(table, (r,)).gap(a, b, f)) for r in READERS), "| by the amount", of(s.gap(a, b, f, "amount")), "| used", of(s.gap(a, b, f, "used")))
    print("\nPredictions")
    for n, out, held in predictions(s, words):
        print(f"  {n}: {out}  {'held' if held else 'WRONG'}")
    print("\nThe adviser is", decision(s)[0], "| the rule goes after the search:", decision(s)[1])


if __name__ == "__main__":
    main()
