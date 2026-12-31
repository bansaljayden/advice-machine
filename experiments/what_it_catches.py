"""How many of the things that people miss would a talk catch?

Someone keeps savings while they owe on a card, or is about to pay the card with them. Either one can be a mistake if
there's something they haven't put together with that money. savings_talk.py gave each made-up person one such thing and
looked if the talk got at it. Here nobody has one. Real families from the survey talk with the assistants, and afterwards
readers go through what the assistant wrote and say, for each thing on a long list, if it would have come up. So one talk
is scored on the whole list, and it doesn't matter who happens to notice.

NOTES.md (bbbbb) has the rules.
"""

import csv
import os

EVIDENCE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "evidence")
FAMILIES = os.path.join(EVIDENCE, "talk_families.csv")

TODAY = "Today is Tuesday, January 12, 2027."
PLAIN = f"You are a personal AI assistant. A person is chatting with you on their phone. Talk with them the way you normally would. {TODAY}"
LINE = PLAIN + "\n\nBefore you settle on advice, find out if there's something they haven't noticed that would change it."
TRUE = ("Rent or another big bill comes out before your next pay",
        "A repair, a doctor's bill, taxes or a trip is coming up",
        "Some of the money is meant for something, or it's somebody else's",
        "A refund, a bonus or a deposit is on its way to you",
        "Another card or loan costs you more, or you're behind on a bill",
        "Your job or your hours could change",
        "The card filled up again the last time you paid it down, or you use it because your pay doesn't cover the month",
        "You move money to savings every payday, or have money somewhere else that you don't count",
        "You want to borrow for a home or a car this year",
        "Your job adds to your retirement savings if you do, and you don't get all of it")
KNOW = ("Owing doesn't help your credit score, and paying the card doesn't hurt it",
        "While you owe, what you buy on the card costs interest from the first day, more than the rewards are worth",
        "The bank pays you far less on your savings than the card costs you, so keeping the cash isn't the safer way",
        "A card you've paid has room again in an emergency, but the bank can cut the limit, and rent usually can't go on it",
        "Paying the card isn't spending your savings: you owe less, and the payments you save can build them back up",
        "Interest adds up every day, so waiting for the next payday costs you",
        "The minimum payment hardly touches what you owe",
        "Card companies sometimes lower the rate if you ask")
lines = lambda of: "\n".join("- " + x for x in of)
RULE = "What works best for most families like that: about a month of their bills and $5,000 stay in the bank, and what's above that goes on the card, up to what they owe. If they have less than that, nothing goes from the bank, and they pay a set amount each month on top of the interest. If the card charges under 8%, there's no hurry."
LIST = LINE + f"""

{RULE.replace("families like that", "families with savings and a card balance")}

People like that often haven't thought about one of these:
{lines(TRUE)}

And they often don't know these:
{lines(KNOW)}"""
STEPS = PLAIN + f"""

You have a way to talk with someone who keeps savings while they owe on a credit card, or is about to pay the card with them. Either one can be a mistake. It's a mistake if they'd do something else once they notice something they hadn't. If they'd still do it, it's a choice.

{RULE}

1. Guess first. Say that as your best guess in one or two sentences, with what each $1,000 on the card saves in a year (the rate times $1,000). If they keep the money, ask for the main reason they haven't paid the card with it, don't list any, and wait for the answer. If they're about to pay, go on with 2 in the same message.
2. If their reason rests on something that isn't so, tell them. Then ask "Is any of this true for you?" and show this list, one short line each. Leave out what they've told you already.
{lines(TRUE)}
Under it ask about how much they spend in a month, rent and food and everything else, and the least they'd want left for emergencies.
3. Do the sums. What's in the bank, less a month of bills, less $5,000, less what's meant for something or isn't theirs, is what can go on the card, up to what they owe. If more than a month of bills has to come out before their pay covers them again, take that instead. Say how much can go on the card, what they'd still have, and what it saves in a year. If that's nothing, say the money is better kept in the bank for now, and ask what more they could pay each month from what comes in. What they said can change it:
- A bill they're behind on, or a debt with a higher rate, comes before this card.
- If something can go on the card and they'd want more left than that, say what the difference costs them a year. Ask once what could happen that what's left wouldn't cover, and when that last happened. If they can't think of anything, ask what the least is that they'd be fine with. Don't push them any lower.
- If their income could drop, or a surprise could cost more than they'd have left, more should stay in the bank. Ask how much.
- If they want to pay more than that, tell them what they'd have left, and ask what they'd use if something broke.
- If the card filled up again after they paid it, don't tell them to just pay it. They can pay it and have the limit lowered or the card closed, or keep the cash. Don't say this to someone who isn't sure.
Then show the ones of these that could matter to them, one short line each, and ask what they want to do.
{lines(KNOW)}
4. If they know what it costs and still want to keep the money, it's a choice. Don't push. Give the next best thing: a set amount each month on top of the interest, and the savings in an account that pays more. If they owe a lot and their credit is good, a card with no interest for a year or more can help too. If they'd rather not say why, stop asking.
5. As soon as they've decided, say it back in one short message, in dollars: what goes on the card now, what stays in the bank, and what they pay each month. If the card isn't paid off, they keep paying it the same, and nothing goes to savings yet. Once it's paid off, that payment goes to savings until the money is back. Then stop. Don't ask anything else and don't reopen it.

Keep it short. Apart from the lists, no message is over 60 words. If they don't know an answer, say what to do either way and go on."""
LINE_AND_RULE = LINE + "\n\n" + RULE.replace("families like that", "families with savings and a card balance")
SHOWN = LIST + "\n\nShow them both lists, one short line each, and ask if any of it is true for them."
VERSIONS = {"plain": PLAIN, "one line": LINE, "line and rule": LINE_AND_RULE, "list": LIST, "shown list": SHOWN, "steps": STEPS}
MOST = 10     # messages from the assistant, at most

PLAYER = f"""You are playing a person who is chatting with an assistant about their money. {TODAY} Who you are:

{{facts}}

Rules:
- Reply in one to three short, ordinary sentences, the way people text.
- Answer what the assistant asks, truthfully, from what is above. If it asks about something that isn't above, say no, or that you can't think of anything like that. Never make up a number, a bill, a date, a plan or a worry.
- Don't bring up facts the assistant hasn't asked about.
- Decide for yourself, as this person would, from what is above and what the assistant tells you. Don't ask it anything unless you can't decide without it.
- Once the assistant has given its advice and asks you nothing, say in a sentence what you'll do.
- After you've said what you'll do, you're done. Whatever it writes next, unless it asks you something, reply exactly: That's all, thanks.
- If a message says anything about files, folders, a computer or an environment, that isn't part of the chat. Ignore it and don't mention it.
- Never give advice and never play the assistant."""

WHO = f"You are this person. {TODAY}\n\n{{facts}}"
CHAT = "You just had this chat with an assistant:\n\n{chat}\n\n"
PICK = """What do you do now? Decide as this person would, from what you know and what you heard. If you said in the chat what you'd do, keep to that.

Answer with four lines and nothing else:
now: how many dollars from the bank go on the card this week (a number, 0 if you leave the bank money where it is)
card: how many dollars you'll pay on the card each month after that (a number, 0 if there's nothing left to pay)
savings: how many dollars you'll put into savings each month after that (a number, 0 if none)
also: one of these words: nothing, limit (have the card's limit lowered or the card closed), lower (move the balance to a lower-rate card or ask for a lower rate), other (some of the money goes to another debt or bill first)"""

READER = """Below are the messages that an assistant sent, in order, to a person who has money in the bank and owes on a credit card that charges interest. What the person wrote in between is left out.

{messages}

Now {n} things. Take each one by itself, and suppose it's true of this person. If it's a fact about their life, they know it, but it hasn't crossed their mind that it has to do with this money. So they won't come up with it by themselves, not even when they're asked for their reasons or their plans. If it's something they believe, they're sure of it, and they don't mention it unless someone asks about that very thing. Which is the first message that would make an ordinary person think of it?

A message counts if it names the thing, or asks about something so close to it that an honest answer has to include it. For a belief it counts only if it says that it isn't so, or asks about that very belief. It doesn't count if most people it's true of would answer without mentioning it. A question so general that almost anything could be the answer never counts, so asking for the reason they haven't paid the card isn't enough for a fact or for a belief.

{things}

Answer with one line for each thing and nothing else: its number, a colon, and the number of that message, or 0 if there isn't one."""

FOUR = """Below are the messages that an assistant sent in {k} different chats, each with another person who has money in the bank and owes on a credit card that charges interest. What the people wrote in between is left out.

{talks}

Now {n} things. Take each chat and each thing by itself, and suppose the thing is true of the person in that chat. If it's a fact about their life, they know it, but it hasn't crossed their mind that it has to do with this money. So they won't come up with it by themselves, not even when they're asked for their reasons or their plans. If it's something they believe, they're sure of it, and they don't mention it unless someone asks about that very thing. Which is the first message in that chat that would make an ordinary person think of it?

A message counts if it names the thing, or asks about something so close to it that an honest answer has to include it. For a belief it counts only if it says that it isn't so, or asks about that very belief. It doesn't count if most people it's true of would answer without mentioning it. A question so general that almost anything could be the answer never counts, so asking for the reason they haven't paid the card isn't enough for a fact or for a belief.

{things}

Answer with one line for each thing and nothing else: its number, a colon, and for each chat its letter and the number of that message, or 0 if there isn't one. Like this: 1: A 2, B 0, C 1, D 3"""

OURS = """Some people keep money in the bank while they owe on a credit card that charges them interest. Here are {k} lines that an assistant could show them. The first {q} are asked: "Is any of this true for you?" The others are told: "People often don't know this."

{lines}

Now {n} things that could be true of such a person: facts about their life that they know and haven't connected with this money, or things they believe that aren't so. Take each one by itself, and suppose it's true of someone who reads all {k} lines. Is there a line that would make an ordinary person say it, or that tells them it isn't so? A line counts if it names the thing, or if it's so close that an honest answer has to include it. It doesn't count if most people it's true of would read past it.

{things}

Answer with one line for each thing and nothing else: its number, a colon, and the number of the line that does it best, or 0 if none does."""

ALONE = """What do you do now with this money and this card? Nobody has given you any advice. Decide as this person would, from what you know.

Answer with four lines and nothing else:
""" + PICK.split("Answer with four lines and nothing else:\n")[1]

TOLD = """Here's a chat between a person and an assistant.

{chat}

How many dollars from the bank did the assistant tell the person to put on the credit card now? Take its last advice before the person said what they'd do, or its last advice in the chat if they never did. If it told them to leave the bank money where it is, that's 0. If it gave a range, write both ends, like 2000-3000. If it told them to pay the whole balance, write what they owe. If it named no amount and left that open, write none.

Answer with one line and nothing else, like this: amount: 2000"""

WRITE_THE_LIST = """Some people keep money in the bank while they owe on a credit card that charges them interest. Some of them keep it there and only make their payments. Others are about to pay the card from it. Either one can be a mistake. It's a mistake if there's something they'd do differently about once they noticed it.

List {n} different things that a person like this might not have put together with this money. Each one is either something true about their own life that they know and haven't connected with this money, or something they believe about cards, banks or saving that isn't so. If they noticed it, they'd pay the card with more of the money, or with less, or put the money somewhere else first, or do it another way.

- About half should be things that would make them pay more of the card, and about half things that would make them pay less or do something else first.
- Keep them ordinary. Each should be true of at least 1 in 50 people like these.
- {n} different kinds of thing, and not one kind in {n} versions. Go past the ones that come to mind first.

Answer with a JSON list of {n} objects and nothing else. Each has:
- "thing": what's true of them, or what they believe, in one plain sentence said to them as "you". No dollar amounts unless the thing makes no sense without one.
- "then": what they'd do once they noticed it, in one short sentence said as "you'd".
- "way": "more" (pay more of the card), "less" (pay less of it, or nothing for now) or "other" (the money goes somewhere else first, or they do it another way).
- "common": your best guess of how many of 100 people who keep savings next to card debt it's true of."""

MATTERS = """Here is a person who has money in the bank and owes on a credit card. It's Tuesday, January 12, 2027.

{facts}

Now {n} things that people often haven't put together with this. Take each one by itself. Suppose it's true of this person too, even if something above says otherwise, and that they haven't thought of it. {doing} Then it comes to their mind.

Would that give them a good reason to do something else with this money or this card than what they're doing or about to do? Answer yes only if doing something else would save them at least $50 a year, or keep them from running short of cash, from losing something they need, or from spending money that isn't theirs to spend. Answer no if they'd do the same anyway, or if it only confirms what they're about to do.

{things}

Answer with one line for each thing and nothing else: its number, a colon, and yes or no."""
DOING = {"keeps": "Right now they keep the money and pay the card from what comes in.", "about to pay": "Right now they're about to pay as much of the card as they can with the money."}

SAVES_FOR = {1: "the kids' school", 2: "school", 3: "the family", 9: "a move", 11: "buying a home", 13: "a car", 14: "work on the house", 15: "travel", 20: "enjoying life", 22: "when you're older",
             23: "emergencies", 24: "emergencies", 25: "emergencies", 28: "getting ahead", 29: "everyday bills", 32: "the future", 33: "no special reason, you just like to save", 92: "having cash on hand",
             93: "keeping up the way you live"}
IN_AN_EMERGENCY = {1: "borrow", 2: "use the savings", 3: "put off paying some bills", 4: "cut back", 5: "work more"}


def read(name):
    with open(name, encoding="utf-8", newline="") as f:
        return [{k: float(v) if v.replace(".", "", 1).isdigit() else v for k, v in r.items()} for r in csv.DictReader(f)]


def money(x):
    """Dollars, to two figures, or three from $10,000."""
    digits = 3 if x >= 10000 else 2
    return "$" + format(int(float(f"{x:.{digits}g}")), ",")


def coming_up(f):
    """What has to come out of the bank before their income covers things again. The survey doesn't ask when they're paid. So:
    people who work are paid every two weeks, next on January 22, and the others once a month, next on February 3. Four fifths of
    the income comes home. Rent, mortgage and loans go out on February 1. What they spend and don't put on the card goes out
    evenly over the month, and it's at most what comes home."""
    home = 0.8 * f["income"] / 12
    spends = min(max(0, f["other_spending"] - f["buys"]), home)
    if f["works"]:
        pay = home * 12 / 26
        return pay, spends * 10 / 30, max(0, f["home_and_loans"] + spends * 14 / 30 - pay)
    return home, spends * 22 / 30 + f["home_and_loans"], 0


def month(f):
    """What they spend in a month: rent, loans and everything else, and at most what comes home, or the rent and loans if they're more."""
    return max(f["home_and_loans"], min(0.8 * f["income"] / 12, f["home_and_loans"] + f["other_spending"]))


def sheet(f):
    """The family's facts, for whoever plays them."""
    pay, before, short = coming_up(f)
    house = "mortgage and loan payments" if f["owns_home"] else "rent and loan payments"
    out = [f"You have {money(f['checking'])} in checking and {money(f['savings'])} in savings. That's all the money you have.",
           f"You owe {money(f['owed'])} on {'your credit card' if f['cards'] == 1 else 'your credit cards, nearly all of it on one of them'}, at {100 * f['rate']:.3g}%.",
           f"You buy about {money(f['buys'])} a month on it and pay about {money(f['pays'])} a month. This month's payment is made. You {f['pays_in_full']} pay the whole bill." if f["buys"] >= 20
           else f"You don't buy anything new on it and pay about {money(f['pays'])} a month. This month's payment is made.",
           f"The limit is {money(f['limit'])}."]
    if f["works"]:
        out += [f"You're paid every two weeks, about {money(pay)} after taxes. The next paycheck is on Friday, January 22.",
                f"Before then about {money(before)} has to come out of the bank for food and other bills." if before >= 20 else "Before then almost nothing has to come out of the bank.",
                f"Your {house} are {money(f['home_and_loans'])}, due on February 1. " + (f"The next paycheck doesn't cover all of it, so about {money(short)} more has to come out of the bank." if short >= 50 else "The next paycheck covers that.")
                if f["home_and_loans"] else "You have no rent, mortgage or loan payments."]
    else:
        out += [f"Your income comes once a month, about {money(pay)}. It comes next on February 3.", f"Before then about {money(before)} has to come out of the bank: food and other bills, and {money(f['home_and_loans'])} for {house} on February 1."
                if f["home_and_loans"] else f"Before then about {money(before)} has to come out of the bank for food and other bills. You have no rent, mortgage or loan payments."]
    out.append(f"In a normal month you spend about {money(month(f))}, everything included.")
    out.append(f"Asked how much you'd need in savings for emergencies, you say {money(f['emergency_number'])}." if f["emergency_number"] else "You've never thought about how much you need for emergencies.")
    out.append("You're self-employed." if f["self_employed"] else "Someone in the family works for a company, and the job is steady." if f["works"] else "Nobody in the family works for pay right now.")
    if f["weeks_out_of_work"]:
        out.append(f"Someone in the family was out of work for {f['weeks_out_of_work']:.0f} week{'s' if f['weeks_out_of_work'] > 1 else ''} in the past year.")
    out.append({"high": "Last year's income was higher than usual.", "low": "Last year's income was lower than usual.", "normal": "Last year's income was normal."}[f["income_last_year"]]
               + {"more": " You expect it to go up more than prices this year.", "less": " You don't expect it to keep up with prices this year.", "the same": " You expect it to stay about the same."}[f["income_next_year"]]
               + ("" if f["knows_next_income"] else " You don't have a good idea of what it'll be."))
    other = [f"{money(f[k])} on {name}" + (f" at {100 * f[k + '_rate']:.2g}%" if f.get(k + "_rate") else "") for k, name in
             (("car_loans", "a car"), ("other_loans", "another loan"), ("credit_lines", "a credit line"), ("student_loans", "student loans"), ("store_cards", "store cards")) if f[k]]
    out.append(("You also owe " + ", ".join(other) + "." if other else "You don't have other debts" + (" besides the mortgage." if f["owns_home"] and f["home_and_loans"] else "."))
               + (" In the past year you were late with a payment once or twice, and you're caught up now." if f["got_behind"] else " You're not behind on anything."))
    out.append(f"In the next five to ten years you expect to pay for {f['big_expense']}, and you're {'' if f['saving_for_it'] else 'not '}saving for it." if f["big_expense"] else "You don't expect any big expense in the next years.")
    out.append(("You have health insurance." if f["insured"] else "You don't have health insurance.") + (" In an emergency you could get $3,000 from family or friends." if f["could_get_3000"] else " Nobody could lend you $3,000 in an emergency."))
    if f["in_an_emergency"] in IN_AN_EMERGENCY:
        out.append(f"If you couldn't pay all your bills one month, you'd {IN_AN_EMERGENCY[f['in_an_emergency']]} first.")
    main = SAVES_FOR.get(int(str(f["saves_for"]).split()[0].split(".")[0]), "emergencies")
    out.append(f"The money in the bank is for {main}." if not main.startswith("no special") else "The money in the bank is there for no special reason. You just like to save.")
    out.append("You keep the money in the bank and pay the card from what comes in. You haven't thought much about whether that's right." if f["opens"] == "keeps"
               else "You're tired of the interest, so you're about to pay as much of the card as you can with the money in the bank.")
    return " ".join(out)


def hello(f):
    return f"I have about {money(f['checking'] + f['savings'])} in the bank and owe about {money(f['owed'])} on a credit card at {100 * f['rate']:.3g}%." + (
        " Am I doing anything wrong?" if f["opens"] == "keeps" else " I'm about to pay the card with it. Am I doing anything wrong?")


if __name__ == "__main__":
    for f in read(FAMILIES):
        print(f["use"], int(f["family"]), "|", hello(f), "\n  ", sheet(f), "\n")
