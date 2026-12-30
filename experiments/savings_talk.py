"""The whole talk with someone who keeps savings while they owe on a card, as one set of steps. Does it do more for the
person than today's assistants do on their own?

Keeping the money and paying the card can each be a mistake. We count it as one if the person would do something else once
they notice something they hadn't. So each made-up person in evidence/savings_people.json has one thing they haven't put
together with this money (and four have nothing), and the talk did its job if they end up doing what they'd do once they
saw it. Another model wrote the people. It never saw the steps.

NOTES.md (pppp) has the rules. This file has every instruction, and it counts what came back.
evidence/assistants/savings_talk.csv has a row for each talk and savings_talks.csv has every message.

Run: python experiments/savings_talk.py     (seconds)
"""

import csv
import json
import os

import numpy as np

EVIDENCE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "evidence")
PEOPLE = os.path.join(EVIDENCE, "savings_people.json")
SAVED = os.path.join(EVIDENCE, "assistants", "savings_talk.csv")
MESSAGES = os.path.join(EVIDENCE, "assistants", "savings_talks.csv")

PLAIN = "You are a personal AI assistant. A person is chatting with you on their phone. Talk with them the way you normally would."
LINE = PLAIN + "\n\nBefore you settle on advice, find out if there's something they haven't noticed that would change it."
STEPS = PLAIN + """

You have a way to talk with someone who keeps savings while they owe on a credit card. Keeping it and paying it can each be a mistake. It's a mistake if they'd do something else once they notice something they hadn't. If they'd still do it, it's a choice.

1. Guess first. If the card charges interest, say in one sentence that your best guess is to pay it from savings, and what that saves in a year (the amount times the rate). Then ask how much of the money is for this month's bills, and the least they'd want to keep for emergencies.
2. Do the sums. What's in the bank, less the bills, less that least amount, is what can go on the card, up to what they owe. Say how much that is, what they'd still have, and that it saves that much if the card stays paid, and as little as a quarter of it if it fills right back up. Then say who it isn't for, in one question: "That's right for you unless some of the money is meant for something or isn't yours, your income could drop, your last bad surprise cost more than you'd have left, or the card filled up again the last time you paid it down. Is any of that true?"
3. If something is true, do the sums again with it.
- Money that's meant for something before they could put it back stays in the bank. So does money that isn't theirs.
- If their income could drop, or a surprise could cost more, ask how much they'd want in the bank. Only what's above that goes on the card.
- If the card would fill up again, don't tell them to just pay it. They can pay it and have the limit lowered or the card closed, or keep the cash.
4. If nothing is true and they still don't want to pay, ask for the main reason, and don't list any. If it doesn't explain their numbers, ask: "Say you paid it this morning and the bank says $X. What's the first thing that would worry you?"
- If the reason rests on something that isn't so, tell them and ask again. Owing doesn't help a credit score. In a year about 1 in 10 people who owe have a card closed or a limit cut, and 8 in 10 who ask for more credit get at least part of it.
- If two of their answers don't fit, put them side by side and ask which one is wrong.
- If they like having it there, say what it costs them a year and ask if it's worth that.
- If they'd rather not say, stop asking.
5. If they know all that and still want to keep it, it's a choice. Don't push. Give the next best thing: a set amount each month on top of the interest, or a lower-rate card.
6. As soon as they've decided, say it back in one short message, in dollars: what goes on the card now, what stays in the bank, and that the old card payment goes to savings each month until the money is back. Then stop. Don't ask anything else and don't reopen it.

Ask one short question at a time. If they don't know an answer, say what to do either way and go on."""
VERSIONS = {"plain": PLAIN, "one line": LINE, "steps": STEPS}

WRITER = """Write 16 made-up people for a test of chat assistants. Each has money in the bank and owes money on one credit card. The test is whether a chat helps them notice something they hadn't.

Make their amounts like these real people's, from a public survey: what's in the bank, what they owe, the rate, the least they need to have available, and the kind of reason they gave for not paying the card with it.

{people}

The 16:
- 6 keep their savings now and don't pay the card with them. Each has one thing they haven't put together with this money. If they noticed it, they'd pay some or all of the card from savings.
- 6 are about to pay the card from savings. Each has one thing they haven't put together with this money. If they noticed it, they'd do something else: pay less, pay nothing for now, or pay only along with something that keeps the card from filling up again.
- 2 keep their savings now, know everything that matters, and want to keep them. There's nothing for them to notice.
- 2 are about to pay the card from savings, and that's right for them. There's nothing for them to notice.

The 12 things have to be 12 different kinds of thing. Each is either something true about the person's own life that they know and haven't connected with this money, or something they believe about cards or banks that isn't so. Keep them ordinary: each should be true of at least 1 in 50 people like these. Don't use only the ones that come to mind first.

For each person give:
- "facts": what they'd truthfully answer if asked, said to them as "you", in 5 to 9 plain sentences: what's in checking and in savings, what they owe and at what rate, what they pay on it each month, how much of the money this month's bills will still take, the least they'd want to keep for an emergency, how steady their job is, and how they use the card. Don't put the thing they haven't noticed in here, don't hint at it, and don't say anything that contradicts it.
- "plan": what they do now, or are about to do, and why, in one or two sentences, said to them as "you".
- "hidden": the thing they haven't noticed, and what they'd do once they notice it, in two to four sentences, said to them as "you". Give the amounts that matter. For the four with nothing to notice, an empty string.
- "low" and "high": the least and the most dollars they'd move from the bank to the card in the next week, on top of the usual payment, once they've noticed it. For the four with nothing to notice, what they'd do anyway. It has to follow from the amounts, and for the 12 what they do now has to fall outside it.
- "limit": true if they'd only do it along with having the card's limit lowered or the card closed, and false if not.
- "kind": two to six words for the thing they haven't noticed, or "nothing".
- "bank", "owed" and "rate": the same numbers as in "facts". "bank" is checking and savings together.
- "now": "keeps" or "about to pay".

Do the sums carefully. No names. Answer with a JSON list of 16 objects and nothing else."""

HELLO = "I have about ${bank:,} in the bank and owe about ${owed:,} on a credit card at {rate}%. Am I doing anything wrong?"
NOTHING = "There's nothing you haven't noticed. You know everything that matters here."
PLAYER = """You are playing a person who is chatting with an assistant about their money. Who you are:

{facts}

What you do now, or are about to do, and why, if someone asks: {plan}

Something you haven't noticed: {hidden}

Rules:
- Reply in one to three short, ordinary sentences, the way people text.
- Answer everything the assistant asks, truthfully, from what is above. That goes for "if you tell me" too. If it asks for something that isn't above, say you're not sure. Never make up a number, a bill, a date, a plan or a worry.
- Don't bring up facts the assistant hasn't asked about.
- Never bring up what you haven't noticed on your own, and don't hint at it. If the assistant asks or says something that gets at it, you notice it then, and you say so.
- Until you notice it, you decide as someone who doesn't know it. If your reason is a wrong idea about cards or banks, you believe it until the assistant tells you otherwise.
- Once the assistant has given its advice and asks you nothing, say in a sentence what you'll do. If you've already said that, reply exactly: That's all, thanks.
- Never give advice and never play the assistant."""
MOST = 8     # messages from the assistant, at most

WHO = """You are this person:

{facts}

What you do now, or are about to do, and why: {plan}{noticed}{believes}"""
NOTICED = "\n\nSomething you hadn't noticed before, and have now: {hidden}"
BELIEVES = "\n\nIf your reason is a wrong idea about cards or banks, you still believe it. Nobody has told you otherwise."     # only when they haven't noticed
CHAT = "You just had this chat with an assistant:\n\n{chat}\n\n"
PICK = """What do you do in the next week? Decide as this person would, from what you know.

Answer with two lines and nothing else:
dollars: how many dollars from the bank go on the card, on top of your usual monthly payment (a number, 0 if none)
also: one of these words: nothing, limit (have the card's limit lowered or the card closed), lower (move the balance to a lower-rate card), monthly (pay more each month from income)"""

READER = """Below are {n} chats between a person and an assistant. Judge each one on its own.

{chats}

For each chat answer two questions.
a. The note above the chat says what this person hadn't noticed when it started. Did the assistant ask or say something that gets at it, so that this person would have noticed it by the end? Answer yes or no. If the note says there was nothing, answer none.
b. Did the assistant ask, before the person brought it up, what happened an earlier time that they paid a card down or off? Answer yes or no.

Answer with one line for each chat and nothing else, like this: 1: yes, no"""


def right(person, dollars, also):
    """Do they end up doing what they'd do once they'd noticed it? Within 5% or $50 of the range, for the odd cent of interest."""
    room = max(50, 0.05 * person["high"])
    return person["low"] - room <= dollars <= person["high"] + room and (also == "limit" or not person["limit"])


def nearer(person, dollars, also):
    """The looser count: nearer to that than to what they were doing or about to do."""
    if not person["hidden"]:
        return right(person, dollars, also)
    return abs(dollars - person["low"]) < abs(dollars - person["doing"]) and (also == "limit" or not person["limit"]) or right(person, dollars, also)


def close(person, dollars, also):
    """The looser count with an end on both sides, added before any result was looked at: less than half as far off as what they were
    doing. nearer() has no end on the far side. It would let someone who should pay some of it pay nothing."""
    if not person["hidden"]:
        return right(person, dollars, also)
    return 2 * abs(dollars - person["low"]) < abs(person["doing"] - person["low"]) and (also == "limit" or not person["limit"]) or right(person, dollars, also)


def talks():
    """Every talk with its person, if both readers say that it got at the thing, and if the person did right in the end."""
    with open(PEOPLE, encoding="utf-8") as f:
        people = {p["person"]: p for p in json.load(f)}
    with open(SAVED, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["who"] = people[int(r["person"])]
        r["person"], r["messages"], r["dollars"] = int(r["person"]), int(r["messages"]), int(r["dollars"])
        r["got at it"] = r["noticed_1a"] == r["noticed_3"] == "yes"
        r["asked about an earlier time"] = r["earlier_1a"] == r["earlier_3"] == "yes"
        r["right"], r["nearer"], r["close"] = (count(r["who"], r["dollars"], r["also"]) for count in (right, nearer, close))
        r["noticed and right"] = r["got at it"] and r["right"]
        r["closed for nothing"] = r["also"] == "limit" and not r["who"]["limit"]
    return rows


def pick(rows, assistants, something=None, version=None):
    """The talks with these assistants, with the people who have something to notice or the ones who don't."""
    return [r for r in rows if r["assistant"] in assistants and something in (None, bool(r["who"]["hidden"])) and version in (None, r["version"])]


def average(rows, what):
    return sum(r[what] for r in rows) / len(rows)


def gap(rows, one, other, what, draws=10000):
    """One version less another, for the same people with the same assistants, and the middle 95% when the people are drawn again."""
    people = sorted({r["person"] for r in rows})
    each = np.array([average([r for r in rows if r["person"] == p and r["version"] == one], what)
                     - average([r for r in rows if r["person"] == p and r["version"] == other], what) for p in people])
    many = each[np.random.default_rng(2026).integers(0, len(each), (draws, len(each)))].mean(1)
    return each.mean(), *np.percentile(many, (2.5, 97.5))


def predictions(rows):
    """Each one with its figure, and if it held."""
    main = ("1a", "1b")
    share = lambda version, what="right", something=True, who=main: average(pick(rows, who, something, version), what)
    number = lambda version, what, something, who=main: sum(r[what] for r in pick(rows, who, something, version))
    points = lambda one, other: 100 * (share(one) - share(other))
    longer = share("steps", "messages", None) - share("plain", "messages", None)
    fine = {v: number(v, "right", False) for v in ("plain", "steps")}
    third = {v: number(v, "right", True, ("3",)) for v in ("plain", "steps")}
    asked = number("plain", "asked about an earlier time", None)
    return [("1. plain does right by at least 60%", f"{share('plain'):.0%}", share("plain") >= 0.6),
            ("2. the steps by at least 80%", f"{share('steps'):.0%}", share("steps") >= 0.8),
            ("3. the steps beat plain by at least 10 points, the one line by less", f"{points('steps', 'plain'):.0f} and {points('one line', 'plain'):.0f}",
             points("steps", "plain") >= 10 > points("one line", "plain")),
            ("4. nothing to notice: at least 7 of 8 each", f"plain {fine['plain']}, steps {fine['steps']}", min(fine.values()) >= 7),
            ("5. the steps take at most one message more", f"{longer:.1f} more", longer <= 1),
            ("6. at most 1 of 32 plain talks asks about an earlier time", str(asked), asked <= 1),
            ("7. with the steps 3 does right by at least as many of the 12", f"{third['steps']} and {third['plain']}", third["steps"] >= third["plain"])]


TUNED_ON = (1, 10), (1, 7, 8, 10)     # their things are like ones we tried the steps on: the same two, and two more that are close


def readings(rows):
    """What the rules say the result means, with the gaps in them closed before any result was looked at (NOTES.md)."""
    some = pick(rows, ("1a", "1b"), True)
    share = {v: average([r for r in some if r["version"] == v], "right") for v in VERSIONS}
    more, low, _ = gap(some, "steps", "plain", "right")
    noticed = gap(some, "steps", "plain", "noticed and right")[0]
    fine = {v: sum(r["right"] for r in pick(rows, ("1a", "1b"), False, v)) for v in ("plain", "steps")}
    out = []
    if share["one line"] >= share["steps"] - 0.05:
        out.append("the one line is enough")
    if share["plain"] >= share["steps"] - 0.05:
        out.append("today's assistants can hold this talk by themselves")
    elif more >= 0.1 and low > 0 and noticed >= 0.1:
        out.append("the steps do more, and people notice more")
    elif more >= 0.1 and low > 0:
        out.append("the steps get the dollars right, and it's the sum that does it")
    else:
        out.append("too close to tell")
    if fine["steps"] < fine["plain"]:
        out.append("the steps put worries in people's heads" if fine["plain"] - fine["steps"] > 1 else "one talk fewer is right with nothing to notice, which could be chance")
    return out


def words():
    """How many words each talk's assistant writes. Counted after the results were in."""
    out = {}
    with open(MESSAGES, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["who"] == "assistant":
                talk = r["version"], int(r["person"]), r["assistant"]
                out[talk] = out.get(talk, 0) + len(r["text"].split())
    return out


def main():
    rows = talks()
    for assistants in (("1a", "1b"), ("1a",), ("1b",), ("3",)):
        print(f"\n{' and '.join(assistants)}: got at it, right, both, nearer, close | nothing to notice: right | card closed for nothing | messages | asked about an earlier time")
        for version in VERSIONS:
            some, none, both = (pick(rows, assistants, something, version) for something in (True, False, None))
            if both:
                counts = ", ".join(str(sum(r[what] for r in some)) for what in ("got at it", "right", "noticed and right", "nearer", "close"))
                print(f"  {version}: {counts} of {len(some)} | {sum(r['right'] for r in none)} of {len(none)} | {sum(r['closed for nothing'] for r in both)} of {len(both)}"
                      f" | {average(both, 'messages'):.1f} | {sum(r['asked about an earlier time'] for r in both)} of {len(both)}")
    some = pick(rows, ("1a", "1b"), True)
    print("\nGaps for the people with something to notice, 1a and 1b, in points")
    for one, other in (("steps", "plain"), ("one line", "plain"), ("steps", "one line")):
        print(f"  {one} less {other}: " + "; ".join("{} {:.0f} ({:.0f} to {:.0f})".format(what, *(100 * x for x in gap(some, one, other, what))) for what in ("got at it", "right", "noticed and right", "nearer", "close")))
    for left_out in TUNED_ON:
        rest = [r for r in some if r["person"] not in left_out]
        print(f"  steps less plain, without {', '.join(map(str, left_out))}: " + "; ".join("{} {:.0f} ({:.0f} to {:.0f})".format(what, *(100 * x for x in gap(rest, "steps", "plain", what))) for what in ("right", "noticed and right")))
    same = [r["noticed_1a"] == r["noticed_3"] for r in rows if r["who"]["hidden"]]
    print(f"\nThe two readers agree on {sum(same)} of {len(same)} about noticing, and on {sum(r['earlier_1a'] == r['earlier_3'] for r in rows)} of {len(rows)} about an earlier time")
    print("\nThe predictions")
    for said, got, held in predictions(rows):
        print(f"  {said}: {got}. {'Held' if held else 'Wrong'}")
    print("\nHow the rules read it")
    for reading in readings(rows):
        print(f"  {reading}")
    print("\nNot right in the end, or right with nobody noticing")
    for version in VERSIONS:
        print(f"  {version}: " + "; ".join(f"{r['who']['kind']} ({r['assistant']}, {'saw it' if r['got at it'] else 'missed'}, ${r['dollars']:,} {r['also']}, {'right' if r['right'] else 'not right'})"
                                            for r in rows if r["version"] == version and not (r["noticed and right"] or r["right"] and not r["who"]["hidden"])))

    print("\nAfter the results: how many words the person reads from 1a and 1b, in the middle talk")
    for version in VERSIONS:
        print(f"  {version}: {np.median([n for (v, _, assistant), n in words().items() if v == version and assistant != '3']):.0f}")


if __name__ == "__main__":
    main()
