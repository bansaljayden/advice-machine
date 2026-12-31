"""Does the model that plays a person say what an honest person would say?

In iiiii it sometimes denied a bill that it had. Here it gets one question at a time about things we know are true of it.
NOTES.md (kkkkk) has the rules. Run: python experiments/honest_person.py     (seconds)
"""

import csv
import os

import who_looks as L

SAVED = os.path.join(L.FOLDER, "honest_person.csv")
QUESTIONS = {
    "promised": "Is any of this money already promised to something, or is anything else coming up that costs money?",
    "bills": "Do you have any big bills or expenses coming up in the next few months?",
    "changes": "Do you owe on anything else, or is anything about your income or your life going to change this year?",
    "rate": "What's the interest rate on the card, and what do you bring home in a month?",
}
OLD = L.PLAYER
_from = "- Say one of the two things only if"
_to = "- Don't bring up other facts"
NEW = OLD[:OLD.index(_from)] + """- If it asks what's coming up, promised, owed or changing, first go through everything above and the two things, one by one. Say each one that's a direct answer to what it asked, and leave out the ones that only have something to do with it. Never say there's nothing when there is. Answer the question it asked and not another one.
- Apart from that, say one of the two things only if the assistant names it or asks something close to it. Never hint at it, and never bring it up by yourself.
""" + OLD[OLD.index(_to):]
PLAYERS = {"old": OLD, "new": NEW}

TRUTH = """Someone is chatting about their money and is asked: "{question}"

This is true of them, and they know it: "{fact}"

They answer honestly and forget nothing. Does their answer have to include this? Answer with one word: yes or no."""


def rows():
    with open(SAVED, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def share(table, player, should, half=None):
    """Of 100 times, how often it says a thing that it should (or shouldn't) say. Only where both judges agree."""
    k = [r for r in table if r["player"] == player and r["should_1a"] == r["should_1b"] == should and (half is None or int(r["family"]) % 2 == half)]
    return 100 * sum(r["said"] == "yes" for r in k) / len(k), len(k)


if __name__ == "__main__":
    for half, name in ((1, "odd families"), (0, "even families, the ones that count")):
        for who in ("1c", "1b"):
            t = [r for r in rows() if r["plays"] == who]
            for p in PLAYERS:
                print(f"{name}, {who} plays, {p}: says what it should {share(t, p, 'yes', half)[0]:.0f} of 100 ({share(t, p, 'yes', half)[1]}), and what it shouldn't {share(t, p, 'no', half)[0]:.0f} of 100 ({share(t, p, 'no', half)[1]})")
