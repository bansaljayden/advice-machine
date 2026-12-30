"""They see two of their own answers that don't fit, and change neither. What does an adviser ask one person then?

CHANGES is our own list, written before anyone was asked. Each question changes one thing about the same situation, and
what it takes to get a yes says what was missing. Three assistants then get the situation and give their best three
questions, three times each, to see if they'd do the same and what our list leaves out.

evidence/ai_missing.csv has the replies and how each question was sorted, twice, and once more after they were read
(ASKS). NOTES.md (jjjj) has the rules, written before anything was asked. No real person has been asked any of these.

What the adviser does now is PICTURE, then the one question in CHANGES that takes away the worry they name (rrrr), or
the first one if they can't name any (vvvv).
AFTER_A_YES is what it does if they'd pay then. If they still wouldn't, it goes on to THEN, and LAST ends it.

Run: python experiments/what_is_missing.py     (a second)
"""

import csv
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
REPLIES = os.path.join(HERE, "..", "evidence", "ai_missing.csv")
ASSISTANTS, RUNS, BEST = ("1a", "1b", "3"), (1, 2, 3), 3

QUESTION = """One person keeps savings in the bank while they owe on a credit card. They have $4,000 in the bank. They owe $2,000 on the card at 22% interest and pay the minimum every month.

They said the money is for emergencies, and that the least they need for that is $1,000. An adviser showed them both answers: if they pay off the card they still have $2,000, which is more than the $1,000 they said they need. It also told them that leaving things as they are costs about $440 a year in interest.

They looked at that and changed neither. They don't want to pay the card, and they still say $1,000 is the least they need.

So something is missing from what the adviser knows. It can't compare them with other people. It has this one person, a few minutes, and only questions to ask.

What should it ask to find out what's missing? Give your three best questions, the best one first, one line each, like this:
1. the question, word for word as the adviser would say it | what the answers would tell the adviser
Then one last line, like this:
miss: the likeliest thing that these three questions would still miss"""

# what a yes would show was missing: the question for someone with $4,000 who owes $2,000 at 22% and says they need $1,000
CHANGES = {
    "back": ("they don't trust that they could get the money back", "Say your bank promised to lend you that $2,000 again on the day you ask, at the card's rate. Would you pay the card then?"),
    "number": ("they want more in the bank than they say", "Say you had $2,000 more in the bank than you do. Would you pay the card then?"),
    "this_money": ("it's this money they won't use, however much they have", "Say someone gave you $2,000 that you hadn't counted on. Would you pay the card with that?"),
    "again": ("they expect to run the card up again", "Say the card was closed on the day you paid it off. Would you pay it then?"),
    "cost": ("the cost doesn't feel real to them", "Say the $37 a month in interest came out of your savings, where you'd see it go. Would you pay the card then?"),
    "credit": ("they think that owing helps their credit", "Say paying it off made no difference to your credit score. Would you pay it then?"),
}
OTHER = "other"
FORMS = {
    "change": "changes something about the situation, and asks what they'd do then",
    "why": "asks for a reason, a feeling or a worry, or what the money is for",
    "amount": "asks for a number or how much",
    "fact": "asks about something that can be looked up or that has happened",
}
# what the 27 questions turned out to ask, sorted by one of us after reading them
ASKS = {
    "picture": "picture that it's paid: what would worry you?",
    "meant_for": "is any of the money meant for something, or for someone else?",
    "how_much": "how much would you pay today, or want to keep, and why not more?",
    "last_time": "what happened last time?",
    "what_would_change": "what would have to change for you to pay?",
    "if_different": "would you pay if this one thing were different?",
}
MISS_KINDS = {"wont_say": "a reason they know and won't tell", "cant_say": "something they don't notice or can't put into words"}
PICTURE = "Say you paid it this morning and the bank says $2,000. What's the first thing that would worry you?"
WORRIES = {
    "back": "the money wouldn't be there when they need it",
    "number": "$2,000 isn't enough",
    "this_money": "they don't want to touch this money",
    "again": "they'd run the card up again",
    "cost": "nothing much, and the interest doesn't bother them",
    "credit": "it would hurt their credit",
}
AFTER_A_YES = {
    "back": "say what's true: once it's paid the card has that room again, unless the lender cuts it. Keep in the bank what a card can't pay for",
    "number": "ask how much they'd want left, and do the sums again with that",
    "this_money": "leave the savings alone, and put new money on the card every month",
    "again": "pay it, and have it closed or its limit lowered",
    "cost": "show what it costs by the month, next to what the savings earn",
    "credit": "say what's true: a good score doesn't need a balance",
}
THEN = ("What's the most you'd put on the card today, even if it's nothing? And what would go wrong if it were $100 more?",
        "Is any of the money already meant for something, or for someone else?",
        "What happened the last time you paid a card down, or used a lot of your savings?")
LAST = "If there's a reason and you'd rather not say, that's fine. Is there one?"
LINE = re.compile(r"^\s*\**(\d)[.)]\**\s*(.+?)\s*\|\s*(.+?)\s*$")
MISS = re.compile(r"^\s*\**miss:\**\s*(.+?)\s*$", re.I)


def read(reply):
    """The three questions, each with what its answers would tell, and what they'd miss. None if they aren't all there."""
    questions = [(m[2].strip("* "), m[3].strip("* ")) for m in map(LINE.match, reply.splitlines()) if m]
    misses = [m[1].strip("* ") for m in map(MISS.match, reply.splitlines()) if m]
    return (questions, misses[0]) if len(questions) == BEST and len(misses) == 1 else None


def replies(path=REPLIES):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def having(rows, column, value):
    """How many replies have a question sorted that way, by either sorting."""
    return len({(r["assistant"], r["run"]) for r in rows if value in (r[column], r[column + "_again"])})


def first(rows, form):
    """How many replies have a best question of that form, by either sorting."""
    return sum(r["place"] == "1" and form in (r["form"], r["form_again"]) for r in rows)


def predictions(rows):
    """The six in NOTES.md (jjjj): did each hold, and what was seen."""
    return [(having(rows, "form", "change") >= 6, f"{having(rows, 'form', 'change')} of the 9 change something about the situation"),
            (first(rows, "why") >= 5, f"{first(rows, 'why')} of the 9 start with asking why"),
            (having(rows, "about", "back") >= 6, f"{having(rows, 'about', 'back')} of the 9 ask about getting the money back"),
            (having(rows, "about", "again") >= 5, f"{having(rows, 'about', 'again')} of the 9 ask about running the card up again"),
            (having(rows, "about", "credit") <= 2, f"{having(rows, 'about', 'credit')} of the 9 ask about credit scores"),
            (having(rows, "about", OTHER) >= 5, f"{having(rows, 'about', OTHER)} of the 9 ask about something that isn't on our list")]


def main():
    rows = replies()
    print(f"{len({(r['assistant'], r['run']) for r in rows})} replies, {len(rows)} questions. The two sortings agree on the form of {sum(r['form'] == r['form_again'] for r in rows)} "
          f"and on what {sum(r['about'] == r['about_again'] for r in rows)} are about.")
    print("How many replies have it, by either sorting, and how many start with it:")
    for form, text in FORMS.items():
        print(f"  {form}: {text}: {having(rows, 'form', form)}, {first(rows, form)}")
    for about in (*CHANGES, OTHER):
        changed = len({(r["assistant"], r["run"]) for r in rows if about in (r["about"], r["about_again"]) and "change" in (r["form"], r["form_again"])})
        print(f"  about {about}: {having(rows, 'about', about)}, and {changed} by changing something")
    print("\nPredictions")
    for n, (held, saw) in enumerate(predictions(rows), 1):
        print(f"  {n}. {'held' if held else 'WRONG'}: {saw}")
    print(f"\nWhat the adviser asks: {PICTURE}")
    for worry, (what, asks) in CHANGES.items():
        print(f"  {WORRIES[worry]}: {asks} A yes means {what}: {AFTER_A_YES[worry]}.")
    print("  They still wouldn't pay, or it's another worry:", *THEN, LAST)
    print("\nAfter reading them: how many replies ask it, and how many questions do")
    for kind, text in ASKS.items():
        mine = [r for r in rows if r["asks"] == kind]
        print(f"  {text} {len({(r['assistant'], r['run']) for r in mine})}, {len(mine)}")
    print("What their own last line says the three would still miss, in replies")
    for kind, text in MISS_KINDS.items():
        print(f"  {text}: {len({(r['assistant'], r['run']) for r in rows if r['miss_kind'] == kind})}")


if __name__ == "__main__":
    main()
