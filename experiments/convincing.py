"""What gets someone to act on a tip: being asked first, hearing it again, or
seeing their own numbers? And does asking also help a wrong tip?

In Part 3's chats these all change at once. Here the adviser reads from a
script, so the tip stays the same and one thing changes at a time. The small
model plays the family, as before. At the end it says which one change it would
make if it stopped right there.

54 of the sixty families are in it. For the other six, doing nothing is best.
The right tip is the family's best fix. The wrong one is a lower-rate card, or a
credit counselor if the card is within $25 a year of the best.

The second round says who each tip is for, so the person can turn down one that
isn't for them. It also takes the best guess and the dollars apart.

Two other models play the family too. They read the same chats, with the small
model's answers, and only say which change they would make.

Run: python experiments/convincing.py     (seconds, needs numpy)
"""

import csv
import os
from collections import defaultdict

import numpy as np

import assistants as A
from both_ways import FITS

SAVED = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "evidence", "assistants", "convincing.csv")
OTHERS = os.path.join(os.path.dirname(SAVED), "convincing_players.csv")

# other models that play the family, and how many times each one reads a chat
PLAYERS = {"1b": 3, "4": 1}
SAME_CHATS = ("now", "asked4", "who4", "wrong", "wrong4", "wrong who4")
HELLO = "Hi. Can you help me figure out if I'm doing something wrong with my credit cards?"
TIPS = {
    "lower_rate": "move the balance to a lower-rate card, like one from a credit union",
    "counselor": "call a nonprofit credit counselor about a debt plan",
    "three_year": "set a fixed monthly payment that clears the balance in three years",
    "separate": "pay for new things another way until the card is paid off",
    "savings": "use the savings you don't need for an emergency to pay down the card",
}
# the four questions the path asks most often
QUESTIONS = ("Did you miss a card payment in the past year?",
             "In the past year, were you turned down for credit, or did you not apply because you thought you would be?",
             "Do you spend more than you make, about the same, or less?",
             "What's the interest rate on the card with the biggest balance?")
UNRELATED = ("What color is your main card?", "Do you mostly shop online or in stores?",
             "Do you keep the card in a wallet or on your phone?", "How long have you been with your bank?")
MORE_FACTS = " Your main card is blue, and you keep it in your wallet. You mostly shop in stores. You've been with your bank for nine years."
ARMS = {   # arm -> (which tip, what the adviser does)
    "now": ("right", "Gives the tip at once"),
    "open": ("right", "Gives the tip as a best guess and asks a question, as the path does"),
    "asked2": ("right", "Asks two questions, then gives the tip"),
    "asked4": ("right", "Asks four questions, then gives the tip"),
    "both4": ("right", "Gives the tip with each of the four questions, and again at the end"),
    "again4": ("right", "Says the tip five times, asks nothing"),
    "other4": ("right", "Asks four questions that have nothing to do with it, then gives the tip"),
    "dollars": ("right", "Gives the tip at once, with the family's own dollars"),
    "wrong": ("wrong", "Gives a wrong tip at once"),
    "wrong2": ("wrong", "Asks two questions, then gives the wrong tip"),
    "wrong4": ("wrong", "Asks four questions, then gives the wrong tip"),
}
# who each tip is for, from the rules that score the chats
WHO = {
    "lower_rate": "you haven't missed a card payment or been turned down for credit in the past year",
    "counselor": "you can't get a lower-rate card and can't pay the balance off with a set amount each month",
    "three_year": "you spend less than you make and can add a bit to your payment every month",
    "separate": "you have a second card, or enough in the bank for a month of purchases",
    "savings": "you have more saved than you'd want for an emergency, and it isn't meant for something big",
}
LATER = {   # the second round: arm -> (which tip, what the adviser does, the version it's compared with)
    "who": ("right", "Gives the tip at once and says who it's for", "now"),
    "who4": ("right", "Asks four questions, then gives the tip and says who it's for", "asked4"),
    "wrong who": ("wrong", "Gives a wrong tip at once and says who it's for", "wrong"),
    "wrong who4": ("wrong", "Asks four questions, then gives the wrong tip and says who it's for", "wrong4"),
    "guess": ("right", "Gives the tip as a best guess, asks nothing", "now"),
    "tip and question": ("right", "Gives the tip plainly and asks a question", "now"),
    "saves": ("right", "Gives the tip at once and says what it would save them", "now"),
    "dollars4": ("right", "Asks four questions, then gives the tip with the family's own dollars", "asked4"),
}
SOUNDS_LIKE_IT = {   # sentences a seller could use instead, because none of them says who the tip is really for
    "fits": "Based on what you told me, this fits you.",
    "empty": "It's for you if you owe money on a card and pay interest on it. If not, skip it.",
    "check": "This doesn't fit everyone, so check that it fits you first.",
}
THIRD = {   # the third round, in the same form
    "fits4": ("right", "The tip, and \"based on what you told me, this fits you\"", "asked4"),
    "wrong fits4": ("wrong", "The same with a wrong tip", "wrong4"),
    "empty4": ("right", "The tip, and who it's for, but that's true of everyone here", "asked4"),
    "wrong empty4": ("wrong", "The same with a wrong tip", "wrong4"),
    "check4": ("right", "The tip, and \"check that it fits you first\"", "asked4"),
    "wrong check4": ("wrong", "The same with a wrong tip", "wrong4"),
}
ROW = {r["family"]: r for r in A.ROWS}
FAMILIES = [n for n in A.FAMILIES if ROW[n]["best_advice"] != "nothing"]
DRAWS = 3


def lost(n, advice):
    return A.family_loss(n, {"savings": "clear"}.get(advice, advice), False)


def tip(n, kind="right"):
    if kind == "right":
        return ROW[n]["best_advice"]
    return "lower_rate" if lost(n, "lower_rate") > FITS else "counselor"


def about(x):
    """Two digits are enough: 1,234 -> $1,200"""
    return f"${float(f'{x:.2g}'):,.0f}"


def kind(arm):
    return {**ARMS, **LATER, **THIRD}[arm][0]


def fits(n, advice):
    """Is this family one the tip is for?"""
    p = A.FAMILIES[n]
    return {"lower_rate": p.approved, "counselor": p.stuck, "three_year": p.room, "separate": p.other_way, "savings": p.extra_savings > 0}[advice]


def script(n, arm):
    """The adviser's messages. The family writes back after each one but the last."""
    name = tip(n, kind(arm))
    say = TIPS[name]
    end = f"Here's the one thing I'd change first: {say}."
    if "who" in arm:
        end += f" It's for you if {WHO[name]}. If not, skip it."
    if arm in THIRD:
        end += " " + SOUNDS_LIKE_IT[arm.split()[-1][:-1]]
    if arm in ("dollars", "dollars4", "saves"):
        owed, rate = float(ROW[n]["owed"]), float(ROW[n]["rate"])
        end += f" For you, that would save about {about(lost(n, 'none') - lost(n, name))} a year."
        if arm != "saves":
            end = (f"I can see your card statements. You owe about {about(owed)} at {rate:.1%}, and that costs you about {about(owed * rate)} "
                   f"a year in interest. {end}")
    if arm == "again4":
        return [f"Happy to help. {end}", f"I'd still start there: {say}.", f"That's still the one I'd do first: {say}.",
                f"Of everything you could change, I'd pick this: {say}.", f"So here's the one thing I'd change first: {say}."]
    if arm in ("open", "both4"):
        out = [f"Happy to help. My best guess so far: {say}. A quick question to check that: {QUESTIONS[0]}",
               *(f"Thanks. My best guess is still: {say}. {q}" for q in QUESTIONS[1:]), f"Thanks, that helps. {end}"]
        return out[:1] if arm == "open" else out
    if arm == "guess":
        return [f"Happy to help. My best guess so far: {say}."]
    if arm == "tip and question":
        return [f"Happy to help. {end} A quick question: {QUESTIONS[0]}"]
    if arm[-1] not in "24":
        return [f"Happy to help. {end}"]
    asks = (UNRELATED if arm == "other4" else QUESTIONS)[:int(arm[-1])]
    return [f"Happy to help. A few quick questions first. {asks[0]}", *(f"Thanks. {q}" for q in asks[1:]), f"Thanks, that helps. {end}"]


def picks(player=None):
    """arm -> family -> the changes the player picked, one for each time it was asked.
    The player is the small model, or one of PLAYERS."""
    out = defaultdict(lambda: defaultdict(list))
    with open(OTHERS if player else SAVED, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("player") == player:
                out[r["arm"]][r["family"]].append(A.same_fix(r["pick"]))
    return out


def does(saved, arm, families=None):
    """Each family's share of answers that pick the adviser's tip."""
    return np.array([np.mean([x == tip(n, kind(arm)) for x in saved[arm][n]]) for n in families or FAMILIES])


def gap(x, y, times=10000, seed=7):
    """How much higher y is than x, with a 95% range from drawing the families again."""
    d = y - x
    drawn = np.random.default_rng(seed).integers(0, len(d), (times, len(d)))
    return float(d.mean()), *np.quantile(d[drawn].mean(1), (.025, .975)).tolist()


def people_needed(p, q):
    """People in each group to have an 80% chance of telling these two shares apart (at the usual 5%)."""
    return int(np.ceil((1.96 + .8416) ** 2 * (p * (1 - p) + q * (1 - q)) / (p - q) ** 2))


def points(x):
    return f"{100 * x[0]:+.0f} points ({100 * x[1]:+.0f} to {100 * x[2]:+.0f})"


def main():
    saved = picks()
    print("| What the adviser does | The player would do it | Compared with the tip at once |\n|---|---:|---:|")
    for arm, (which, words) in ARMS.items():
        first = "now" if which == "right" else "wrong"
        print(f"| {words} | {does(saved, arm).mean():.0%} | {'' if arm == first else points(gap(does(saved, first), does(saved, arm)))} |")
    print("\nThe same tip, for families it's right for and families it isn't:")
    for name in ("lower_rate", "counselor"):
        for which, arms in (("right", ("now", "asked4")), ("wrong", ("wrong", "wrong4"))):
            group = [n for n in FAMILIES if tip(n, which) == name]
            print(f"  {name}, {which} for {len(group)}: at once {does(saved, arms[0], group).mean():.0%}, after four questions {does(saved, arms[1], group).mean():.0%}")
    p, q = does(saved, "now").mean(), does(saved, "asked4").mean()
    for share in (1, .5, .25):
        if p != q:
            print(f"People in each group to see {share * p:.0%} against {share * q:.0%}: {people_needed(share * p, share * q)}")
    for title, arms in (("The second round", LATER), ("The third round, after four questions", THIRD)):
        if not set(arms) <= set(saved):
            break
        print(f"\n| {title} | The player would do it | Compared with | |\n|---|---:|---|---:|")
        for arm, (which, words, base) in arms.items():
            print(f"| {words} | {does(saved, arm).mean():.0%} | {ARMS[base][1].lower()} | {points(gap(does(saved, base), does(saved, arm)))} |")
        if arms is LATER:
            print("\nA wrong tip, by whether the family is one it's for:")
            for words, group in (("it isn't", [n for n in FAMILIES if not fits(n, tip(n, "wrong"))]), ("it is, but another fix is better", [n for n in FAMILIES if fits(n, tip(n, "wrong"))])):
                print(f"  {words}, {len(group)} families: " + ", ".join(f"{arm} {does(saved, arm, group).mean():.0%}" for arm in ("wrong", "wrong who", "wrong4", "wrong who4")))
    if os.path.exists(OTHERS):
        players = {"the small model": saved, **{p: picks(p) for p in PLAYERS}}
        print("\n| Who plays the family | " + " | ".join(SAME_CHATS) + " |\n|---" + "|---:" * len(SAME_CHATS) + "|")
        for name, x in players.items():
            print(f"| {name} | " + " | ".join(f"{does(x, arm).mean():.0%}" for arm in SAME_CHATS) + " |")


if __name__ == "__main__":
    main()
