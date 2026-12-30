"""The whole talk with someone who keeps savings while they owe on a card, as one set of steps. Does it do more for the
person than today's assistants do on their own?

Keeping the money and paying the card can each be a mistake. We count it as one if the person would do something else once
they notice something they hadn't. So each made-up person in evidence/savings_people.json has one thing they haven't put
together with this money (and four have nothing), and the talk did its job if they end up doing what they'd do once they
saw it. Another model wrote the people. It never saw the steps.

NOTES.md (pppp) has the rules. This file has every instruction.

Run: python experiments/savings_talk.py     (seconds)
"""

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
