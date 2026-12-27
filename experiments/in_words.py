"""The adviser from real_families.py, written out as instructions for an AI assistant.

- path(): the question path for someone it knows nothing about.
- either_way(): the same questions, but each one comes with what to do for each answer.
- rules(): only what each fix needs, with no path.
- record(n): what family n's card record shows.
- sums(n): what each fix would save family n a year, and the question path for that record.

Families are numbered as in evidence/assistants/families.csv. Everything for
the first thirty is built from the other 1,043. The path for the next thirty is
built from the 1,013 in neither group.

Run: python experiments/in_words.py [family]     (needs numpy)
"""

import sys
from dataclasses import replace

import real_families as R
from families import money, pays
from mistakes import payoff_payment, yearly_cost

SAY = {
    "nothing": "keep doing what they're doing",
    "autopay": "turn on autopay for the whole bill",
    "pay_all": "pay the whole bill every month",
    "savings": "use savings beyond what they'd want for an emergency to pay down the card",
    "three_year": "set a fixed payment that clears the balance in three years",
    "highest": "pay the minimum on every card and send everything extra to the one with the highest rate",
    "lower_rate": "move the balance to a lower-rate card, like one from a credit union",
    "counselor": "call a nonprofit credit counselor about a debt plan",
    "deadline": "find the date the \"no interest\" deal ends and finish paying before it",
    "separate": "pay for new things another way until the card is paid off",
}
TALK = ("How to talk: people leave a little more with every question, so say something useful first. Open with your best "
        "guess, then ask the path's first question. Ask one short question at a time, in your own words, and skip any "
        "they've already answered. After every answer, say your new best guess. When the path ends, give your one main "
        "piece of advice, not a list. If they still owe, add one sentence: pay for new things with debit, or with a card "
        "they pay in full.")
TALK_BOTH = ("How to talk: people leave a little more with every question, so every message has to be useful to someone who won't "
             "write back. Ask the path's first question right away, and in the same message say what to do for each answer, like \"If you "
             "did, do this. If you didn't, do that.\" Do that with every question. If several answers lead to the same advice, say it once "
             "for all of them. Ask one short question at a time, in your own words, and skip any they've already answered. "
             + TALK[TALK.index("When the path ends"):])
NEEDS = (("savings", "they have that much, and it isn't meant for something big"),
         ("three_year", "they spend less than they make, and it takes at most another tenth of their income"),
         ("lower_rate", "in the past year they haven't missed a card payment, been turned down for credit, or held off applying because they thought they would be"),
         ("counselor", "they can't do either of the last two"),
         ("separate", "they have a second card, or enough in the bank for a month of purchases"),
         ("nothing", "none of these would save them much"))


def steps(tree, asks, point=frozenset(), depth=0):
    """A tree as nested lines. asks: a list of (question, answers)."""
    _, advice, q = tree.points[point]
    say = SAY[R.NAMES[advice]]
    if q is None:
        return [f"{say}. That's your advice."]
    question, answers = asks[q]
    out = [f"best guess: {say}. Ask: {question}"]
    for a, answer in enumerate(answers):
        after = point | {(q, a)}
        lines = steps(tree, asks, after, depth + 1) if after in tree.points else [f"{say}. That's your advice."]
        out += [f"{'  ' * depth}- {answer}: {lines[0]}", *lines[1:]]
    return out


def both_steps(tree, asks, point=frozenset(), depth=0):
    """The same tree, with the advice for each answer next to that answer."""
    _, advice, q = tree.points[point]
    if q is None:
        return ["That's your advice."]
    question, answers = asks[q]
    out = [f"Ask: {question}"]
    for a, answer in enumerate(answers):
        after = point | {(q, a)}
        known = after in tree.points
        lines = both_steps(tree, asks, after, depth + 1) if known else ["That's your advice."]
        out += [f"{'  ' * depth}- {answer}: {SAY[R.NAMES[tree.points[after][1] if known else advice]]}. {lines[0]}", *lines[1:]]
    return out


def either_way(train=R.OTHERS):
    lines = both_steps(R.chat(train, [])[1], [(q, answers) for q, (_, _, answers) in R.ASK.items()])
    return (f"You have this question path, worked out from {len(train):,} real families who owe on their credit cards. It finds the "
            "one change that would save each family the most. After each answer comes what to do if that's their answer, and then the "
            "next question.\n" + "\n".join(lines) + "\n\n" + TALK_BOTH)


def path(train=R.OTHERS):
    tree = R.chat(train, [])[1]
    lines = steps(tree, [(q, answers) for q, (_, _, answers) in R.ASK.items()])
    return (f"You have this question path, worked out from {len(train):,} real families who owe on their credit cards. It finds the "
            "one change that would save each family the most.\nStart: " + "\n".join(lines) + "\n\n" + TALK)


def rules():
    talk = (TALK.replace("ask the path's first question. Ask one short question", "ask one short question")
            .replace("When the path ends, give", "Stop when another question wouldn't change your advice, and give"))
    return ("Find the one change that would save this person the most. What each one needs:\n"
            + "\n".join(f"- {SAY[a]}: {need}." for a, need in NEEDS) + "\n\n" + talk)


ANY_REASON = ("Before you finish, ask if there's any reason they wouldn't want to do that. If there is, take it seriously "
              "and give the next best thing instead.")
WHO_FOR = ("With every tip, say who it's for, in facts the person already knows about themselves, "
           "and tell them to skip it if that isn't them.")


def record(n):
    f = R.ROWS[R.DRAWN[n]]
    owed, cards = float(f["owed"]), float(f["cards"])
    return "\n".join([
        f"Credit cards: {cards:.0f}. Interest rate{'' if cards == 1 else ' on the biggest balance'}: {float(f['rate']) * 100:.3g}%.",
        f"Still owed after the last payment: {money(owed)}{'' if cards == 1 else ' in all'}, "
        + ("a little less than a year ago." if f["pays_minimum"] == "True" else "about the same as a year ago."),
        f"New purchases: about {money(float(f['spend']))} a month." if float(f["spend"]) else "New purchases: none.",
        f"Payments: about {money(pays(f))} a month. "
        + ("Missed a payment in the past year, with late fees." if f["missed_a_card_payment"] == "True" else "None missed in the past year.")])


def sums(n):
    i = R.DRAWN[n]
    f, p = R.ROWS[i], R.PEOPLE[i]
    now = yearly_cost(p, "nothing")
    clears = float(f["spend"]) + payoff_payment(p.owed, p.rate)
    ways = (("savings", {"extra_savings": p.owed}, "use savings beyond what they'd want for an emergency to pay it all off"),
            ("three_year", {"room": True}, f"pay about {money(clears)} a month instead of {money(pays(f))}, which clears it in three years"),
            ("lower_rate", {"approved": True}, "move the balance to a lower-rate card (about 12%, with a 3% fee), if they'd be approved"),
            ("counselor", {"stuck": True}, "a debt plan from a nonprofit credit counselor (about 8%), if they can't do either of those"),
            ("separate", {"other_way": True}, "pay for new things another way until the card is paid off"))
    saves = [(now - yearly_cost(replace(p, **facts), a), words) for a, facts, words in ways]
    lines = [f"- {words}: {money(x) if x >= 1 else 'nothing'}" for x, words in saves]
    asks = [(q.replace("the amount that clears it in three years", f"about {money(clears)} a month"), answers) for q, _, answers in R.RECORD_ASK]
    return ("You have these sums, worked out from this person's own numbers. Each line is what they'd save a year.\n" + "\n".join(lines)
            + "\n\nYou also have this question path, worked out from the real families with the most similar card records.\nStart: "
            + "\n".join(steps(R.record_tree(i, R.OTHERS), asks)) + "\n\n" + TALK)


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    print(path(), "\n\n---\n\n" + record(n), "\n\n" + sums(n))
