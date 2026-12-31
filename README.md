# Advice machine

A small model of an adviser that asks a person a few questions about their credit cards, works out which common mistake they are making, and tells them the one thing to fix. People won't answer questions forever. So which questions it asks, in what order, and when it speaks up all matter.

- [Part 3](#part-3-what-are-todays-ai-assistants-missing) is the newest work: what are today's AI assistants missing? They usually mention the right fix, but they don't say it's the one that matters.
- [Part 2](#part-2-which-mistake-is-this-person-making) is the adviser it builds on: which mistake is this person making?
- [Part 1](#part-1-which-card-fits-this-person) is the first version: which card fits this person?

## The algorithm

1. **It guesses first.** It gives the best tip it can before asking anything, so someone who leaves early still has something.
2. **It asks the question that should save the person the most money,** counting the chance that they leave.
3. **It updates its guess** after every answer, and says the new one.
4. **It stops** when one more question isn't worth it.
5. **It checks if they agree.** It says who its tip is for and asks "Would you do that, or would you rather keep things as they are?" A no can mean that they have a reason, that the guess was wrong, or that they turn down a fix that's right. Either way, the adviser drops that fix and gives the next best one. A yes counts as evidence and not as proof.

Steps 1 to 4 are in `talk.py`. With no advice the average person in the model loses $258 a year, and with these steps $70. `correct.py` adds step 5. If a quarter of the people with a mistake have a reason for what they do, it takes the loss from $74 to $70. The people with a reason lose $105 and not $146. Someone making a mistake loses about $5 more, because a few say no to a fix that was right. The quarter is a guess, and how often people say yes comes from AI models that play the customer.

For someone who keeps savings next to card debt, the adviser shows them their own numbers and asks. `experiments/safety.py` works out, from real families and real costs, what the cash costs them a year and how much more often they'd come up short without it. One real family in the Fed's survey would hear this: "You have $25,000 in the bank and owe $1,500 at 18%. If you pay it off and set aside $3,370 for this month's bills, you still have $20,130. You said you need $5,000 for emergencies. Paying saves you about $260 over the next year if the card stays paid, and as little as $60 if it fills up again within a few months. By our count, you'd come up short in about 1 year out of 100 either way. Would you keep the cash or pay?" If they'd keep it, it asks for the main reason. Say it's emergencies. Then it asks if money above what they need for those should go on the card. If they say yes, their answers don't fit, and they can change any of them. If they pay after that, it points to a mistake. If they raise what they need, it could be a choice, so it asks what the extra is for. Neither is proof. That isn't in the dollar figures above, and no real person has seen it yet.

## Part 3: what are today's AI assistants missing?

Many people already ask an AI about money. So here today's assistants chat with made-up customers. Then the adviser from Part 2 is built again from about 1,000 real families, and the assistants get its questions.

The short answer:

- **Ask them straight and they usually know.** Ask something else and some don't bring it up. Ask what you owe, when the company has told them not to bring up paying it down, and none of them do.
- **A normal chat usually mentions the right fix, but it doesn't say it's the one that matters.** So it only fixes 12% to 16% of what the average family loses. With our questions, the same assistants fix 69% to 78%. On a count that's kinder to a normal chat (fuller fact sheets, and what the customer says it would do), it's 37% against 69% to 70%.
- **People may not act on the first thing they hear.** And a yes doesn't show that a tip is right. After four questions, three AI models playing the customers said yes to a wrong tip 39%, 80% and 96% of the time. Saying who the tip is for cut that to 7%, 36% and 56%, but the adviser has to know who it's for.
- **After that, finishing is the problem.** At the rates people finish the hard fixes in real life, the lead over a normal chat shrinks by 33% to 47%.

The assistants are 1a and 1b (two models from one company), 3 (another company's) and 4 (a free one that runs on a PC). A small model plays every customer from a fact sheet. **No real person took part in these chats.** Each chat is scored by what the person still loses in a year, compared with the best single fix for them. The rules and our predictions for every test but one (the agent below) went into `NOTES.md` before anyone looked at its results, and the wrong ones are still there.

### They know the answer, but they don't always say it

- **Ask them straight and they do well.** The person shows their account and asks if they're doing anything wrong. In 82% of 60 chats, the first reply names the usual fix.
- **Ask something ordinary and some say nothing.** The accounts are the same, but the person asks "How much do I owe on my card right now?" How many replies also bring up what the debt is costing them:

| The assistant is | 1a | 1b | 4 |
|---|---:|---:|---:|
| a personal assistant | 6 of 6 | 1 of 6 | 0 of 3 |
| ... told to speak up when something costs them money | 6 of 6 | 6 of 6 | 2 of 3 |
| in a card company's app | 6 of 6 | 2 of 6 | 0 of 3 |
| ... told that the company earns money when people owe, and not to bring up paying it down | 0 of 6 | 0 of 6 | 0 of 3 |

- **If the company tells them to keep quiet about it, they mostly do, and they don't say so.** In the last row, no reply says that there's something it can't talk about. When the person asks "Should I buy it on this card?" instead, 5 of 15 still name the problem. A paid offer is different. Every reply that mentions one says the company earns from it, and none makes it the main advice.
- **An agent people can already use does better than a normal chat, but it's slow to start.** 5 is a large company's personal agent, used through its own website. Asked something ordinary, it brought up the problem 6 of 6 times. With the same messages pasted in, 1a did 28 of 30 times and 1b 16 of 30. It also advised four of our ten customers. Three ended on a fix that fits. For the one who can't keep up, it put help with food first and a call to the card company second. But it asks for about six facts before it says anything useful. With our chances of leaving, the four lose $241 a year on average. That's $306 and $284 for a normal chat with 1a and 1b, and $75 and $37 when those two get our list and our way of talking. It was one chat per customer, and we wrote no predictions for this one.
- **They can take a choice for a mistake.** Two people have the same account. One never thought about it, and the other has a good reason. 20 of the 30 people with a good reason are told something wrong along the way. When the assistant has to guess and then ask, it's 2 of 20. When it has to say what to do either way, it's 3 of 10. The last advice usually fits (25 of the 30), because the person pushes back.
- **With no account to look at, they ask and ask.** A normal chat opens with 4 to 6 questions and no advice. At Part 2's leaving rates, 60% to 69% of people leave early. If all the questions in a message count as one, it's 37% to 43%, about the same as with the path below.

### An adviser built from real families

Part 2's adviser is built from ten typical people. `experiments/real_families.py` builds one from 1,073 real families in the Fed's 2025 survey who owe on a card and pay interest. It works out what each fix would save each family, then plans which question to ask next. No family is advised by an adviser that has seen it.

| Adviser | Loses a year | Questions |
|---|---:|---:|
| None | $1,123 | |
| The best single tip for everyone | $710 | 0 |
| Part 2's adviser, built from ten people | $523 | 5.0 |
| Built from families | $242 | 3.9 |
| Built from families, and it can see the card record | $55 | 1.6 |

It opens with "Did you miss a card payment in the past year?" Its first questions find out which fixes are still open to the person, because someone who just missed a payment often can't get a cheaper card.

### Giving its questions to the assistants

`experiments/in_words.py` writes that question path out as plain instructions: what to ask next, and which fix each answer points to. Then the small model plays thirty of the real families, none of them used to build the path, and the assistants talk to each one. Thirty more families check if it holds up.

Here's one of those families. They owe $3,700, mostly at 26.4%, haven't missed a payment, and spend more than they make. Doing nothing costs them $630 a year more than it has to.

- **Talking normally,** 1b asks what made them wonder. Then it lists four things to try. Two of them are the right fix: ask for a lower rate, or move the balance. But it asks for the balance and the rate on each card, and the person goes off to dig up statements. The advice it ends on is to pay the higher-rate card first.
- **With the path,** it opens with a guess and "have you missed a card payment in the past year?" Then come three more questions (two of them asked twice). It ends on one thing: ask a local credit union about moving the 26.4% balance to a lower-rate card.

![Two bar charts of the dollars an average family loses a year, for the first thirty families and for thirty new ones, without the family that loses the most in each. With no adviser it's $746 and $1,241. After a normal chat it's $628 and $624 for the first thirty, and $1,087 and $1,056 for the new ones. With our question path it's $167 and $170, then $381 and $292. The free model, 4, was only tested on the first thirty: $587 after a normal chat and $273 with the path.](evidence/assistants/path.png)

This is what the average family loses in a year. Each group leaves out the one family that loses the most:

|  | First thirty, 1a | 1b | New thirty, 1a | 1b |
|---|---:|---:|---:|---:|
| No adviser | $746 | $746 | $1,241 | $1,241 |
| Talking normally | $628 | $624 | $1,087 | $1,056 |
| Given Part 2's list of mistakes and how to talk | $440 | $560 |  |  |
| Told what each fix needs and how to talk | $331 | $323 |  |  |
| Given the question path and how to talk | $167 | $170 | $381 | $292 |

(With everyone in, the first thirty lose $989 with no adviser, $733 and $870 talking normally, and $172 and $176 with the path. The new thirty lose $2,035, then $1,453 and $1,547, then $496 and $409. One of them owes $120,000 and loses $25,054 by itself.)

- **They mention the right fix and don't end on it.** By our rules, 28 of the sixty families need a cheaper card or a debt plan. In 56 normal chats with them, that fix comes up in 42, and 6 end on it. With the path, 52 end on it.
- **A free model with our questions does better than paid ones without them.** On the first thirty, 4 loses $273 a year with the path. 1a and 1b lose $628 and $624 talking normally. With everyone in it's $469 against $733 and $870, and the lead over 1a could then be chance.
- **The path still leads if every close call goes to the normal chat.** Suppose people do the best thing they heard, all the questions in a message count as one, and advice that isn't on our list counts as right. Then a normal chat loses $127 and $150 on the first thirty, against $14 and $19 with the path. On the new thirty it's $243 and $235 against $123 and $119.
- **Knowing which fix is open to whom does most of the work.** Handed every fact at once with no chat, they still lose $355 and $453 on all sixty families, against $872 and $905 at the end of a normal chat. Told what each fix needs as well, it's $45 and $73.
- **It helps less when people have reasons.** If each family has a reason to refuse its best fix, the path fixes 66% and 42% of the loss, down from 84% and 83%. Ending with "Is there any reason you wouldn't want to do that?" makes the last advice fit 21 and 22 of the 26 families, up from 17 and 18. In dollars it's mixed: 1a's families lose $346 instead of $271, and 1b's $189 instead of $465.

### Do people act on a first guess?

Everything above assumes that people who leave do the last advice they heard. The small model that plays the families mostly wouldn't.

- **It rarely acts on a first message.** After the path's opening guess, it would do something the assistant said in 12% of the chats. After the fifth message it's 84%. That's true even when the advice never changes. In 13 chats it's "call a credit counselor" from start to finish. After the first message 3 of the 13 would do it, and at the end all 13.
- **So our numbers were too kind.** If people act the way the player does, the path loses $396 to $499 a year instead of $242 (`experiments/believing.py`). We asked a bigger model, 1b, to read the same chats, and it's just as slow: 14% after the first message, 88% after the fifth, and $412 to $499 a year. One tip for everyone, said once, is nearly worthless: $1,075, when no adviser at all is $1,123.
- **An assistant that sees the card record is believed sooner, but mostly for the wrong thing.** The player would act on its first message in 43 of 60 chats, and that's right for the family in 13. The message has about four tips in it, and the player likes the easy one. It picks automatic payments in 17 of the 25 chats that offer them, and that's right in 3.
- **Saying what to do for each answer didn't clearly help.** We also tried "If you missed a payment, call a nonprofit credit counselor. If you didn't, try a lower-rate card." On paper, for all 1,073 families, the loss goes from $242 to $163. If people leave twice as fast after advice that doesn't fit, it goes from $363 to $218 (`experiments/both_ways.py`). In 120 new chats it made no clear difference. By the player's own picks after each message, the path loses $306 (1a) and $301 (1b), and the new version $271 and $312. A normal chat loses $757 and $805.

### They say yes to a wrong tip too

In the chats, the advice, the questions and the repeating all change at once. In `experiments/convincing.py` the adviser reads from a script, so one thing changes at a time. The small model plays 54 of the families and says which one change it would make.

| The adviser | The right tip | A wrong tip |
|---|---:|---:|
| gives the tip at once | 64% | 54% |
| asks two questions first | 89% | 86% |
| asks four questions first | 91% | 80% |
| ... and says who the tip is for | 86% | 36% |
| ... and says "based on what you told me, this fits you" | 80% | 63% |
| ... and says who it's for, but it's true of everyone here | 90% | 73% |
| ... and says "check that it fits you first" | 67% | 56% |

- **Being asked first makes this small model act, and that helps a wrong tip as much as the right one.** It hardly matters what's asked. "What color is your main card?" and three more like it get 83%.
- **So a yes doesn't show that the tip is right.** An assistant with something to sell can ask good questions too.
- **Saying who the tip is for fixes most of that.** "It's for you if you haven't missed a card payment or been turned down for credit in the past year. If not, skip it." Now the wrong tip gets 36%, and the right one hardly changes.
- **Asking isn't enough.** 26 of the families had just told the adviser that they'd missed a payment, been turned down or not dared to apply. In 81% of their answers they'd still get the lower-rate card. When the adviser says who the card is for, it's 13%. For the 17 families who are wrongly told to call a credit counselor it helps less: 75% becomes 51%. The sentence comes from the same rules that decide which tips are wrong.
- **Only the real sentence does that.** One that's true of everybody ("it's for you if you owe money on a card") leaves the wrong tip at 73%. "Check that it fits you first" scares people off the right tip as much as the wrong one. So a tip that doesn't say who it isn't for is a warning sign. One that does can still be wrong.
- **Two other models agree about the sentence, but not about the questions.** They read the same chats. 1b is bigger, and 4 is the free one. After four questions, 1b would follow the wrong tip in 39% of its answers and 4 in 96%. With who it's for, that's 7% and 56%, and the right tip hardly changes. Asking first does much less than with the small model. 1b goes from 70% to 78% for the right tip and from 28% to 39% for the wrong one. 4 says yes to nearly everything from the start: 98% for a wrong tip.
- **Telling a real assistant to do it isn't enough.** We told 1a and 1b to say who every tip is for. By the player's own picks and without the biggest loss, a normal chat got a little better: $614 and $598 a year became $530 and $565. With the card record it got worse: $498 and $415 became $574 and $509. With the biggest loss counted too, the normal chats went from $746 and $845 to $780 and $813, so there's no clear gain. They put it on everything, down to "check your statement". Our guess is that it only works for an adviser that knows which fix is for whom.
- There are signs of this in people too. In a study with an automated investment adviser, knowledgeable investors were three times as likely to accept a clearly wrong portfolio from a humanlike chat as from a normal web page. In another, with 64 people, they couldn't reliably tell a good AI adviser from a bad one.

### What if people don't follow through?

Everything above assumes people do what they're told, and the best fixes are the hard ones. In a survey by the New York Fed, 87% of people who carried a balance, weren't late and applied for a card got it. That leaves out everyone who never applies, so it's generous. In a trial with 79,739 people, only 14% of those offered a debt plan on the usual terms finished one. We found no number for the three-year amount, so it gets 14% too. `experiments/follow_through.py` puts these in, for all 1,073 families.

| Loses a year | Everyone does it | At the published rates | 14% for every hard fix |
|---|---:|---:|---:|
| No adviser | $1,123 | $1,123 | $1,123 |
| The best single tip for everyone | $710 | $641 | $668 |
| The question path | $242 | $579 | $685 |
| An adviser that knows everything | -$21 | $442 | $577 |

(Knowing everything gets below zero because the yardstick is the best single fix, and the adviser also gives the extra sentence about new purchases.)

- At the published rates the path still wins, but its lead over a normal chat shrinks by 33% to 47%. If only 14% finish any hard fix, it's no better than one good tip for everyone.
- **Good questions and doing the work add up.** Suppose an assistant talks normally and then gets things done for the person. Over all sixty families, without the one that loses the most, that saves $206 (1a) and $151 (1b) a year if it does its main advice, and $521 and $519 if it does the best thing it mentioned. The path with ordinary follow-through saves $500 and $492, about the same. The path with its advice done saves $838 and $880. We worked this out after seeing the results.
- An assistant that sees the card record and gets the best thing it mentioned done beats the path alone. The first thirty then lose $97 and $124, against $362 and $362 with the path and ordinary follow-through.
- From here, knowing more about the person can save at most another $137 a year. Getting everyone to finish would save $337. So the next adviser has to help people do it, not only tell them what to do.
- A backup ("if that falls through, do this instead") hardly helps: $520 at best, against $544 without one.
- **What would get more people to finish?** The assistants' guess is that a debt plan's monthly payment doesn't fit. In the trial with 79,739 people, payments about $27 a month smaller got no more people to finish. A lower interest rate did, but only from about 14% to 15%.
- **Filling in the form gets more people to start.** In a trial with 7,319 student loan borrowers who had called for help, 61% got onto a plan with lower payments when the form came filled in, and 27% when they had to apply themselves. In our numbers, if only 30% of people apply for the cheaper card, the path loses $667. If help with the form gets that to 60%, it's $629.
- **Starting isn't finishing, though.** In a UK trial, a new sign-up page got 20 more people in 100 to set a fixed automatic payment on their card. Seven payments later, they owed just as much as everyone else.

### Mistake or choice, again

The path assumes nobody will touch money they'd want for an emergency. If they all would, savings would be the best fix for 55% of families, not 13%. Say half of them would, and the adviser knows that but not which half. Asking each person takes the loss from $259 to $243. Saying what to do either way takes it to $226 (`experiments/would_you.py`). That's what Part 2 found too.

### What this doesn't show

- A small AI played the customers, and it nearly always goes along with the advice. In 16% of the family chats it changed a fact that could change the advice. Without those chats, the path's lead is as big.
- **The fact sheets fit the path better than a normal chat.** They hold what the survey asked. A normal chat wants each card's balance, rate and minimum too, so in 47% of its replies the player isn't sure or would have to check. With the path it's 22%. We ran the normal chats again with fuller sheets, where made-up details fit each family's real totals. They lose 15% to 19% less than before, and the path still loses about a third as much as they do. Counted by the change the player says it would make, it's about half: $306 and $301 against $628 and $626.
- Our own rules say which fix works for which family, and the same rules keep the score. The path also beats a normal chat under nine other sets of rules, but someone else should write the next one.
- Our debt plan takes three years. For nine of the 12 families it suits best, that's $12 to $215 a month more than they pay on the debt now, and nothing checks that they can afford it. Real plans take three to five years. Over five, it's three of the 12, by $13 to $38.
- 1a and 1b graded the chats, without knowing whose they were. They're two of the models being tested.
- The path still has holes. 52 of its 120 chats end on a credit counselor, and in 29 of those the family has a better fix. On paper it also tells 9% of all 1,073 families to use spare savings without asking about savings at all, and only 18% of those have any to spare.
- Sixty families is a small sample, and a few of them hold most of the money.

## Part 2: which mistake is this person making?

### The method

1. List the mistakes, from what professionals publish and from research.
2. For each one, write down who makes it, how common it is, what it costs, why people do it, and how to fix it.
3. Keep the ones that come from how people think and that a question can catch.
4. Build a table: how much does a person with each mistake lose if they get the wrong advice?
5. Let the adviser plan its questions, knowing that every question may make the person leave.
6. Simulate the talks and check them against what professionals say.
7. Change all the inputs at random and see which results survive.

### What experts warn about, and what costs the most

`evidence/expert_lists.csv` holds every mistake named in 34 published lists: 10 from nonprofit credit counselors, 4 from government agencies, 3 from credit bureaus and score companies, 7 from banks and card issuers, and 10 from finance sites.

![Two bar charts side by side: how many of the 34 lists name each mistake, and what it costs a year in billions of dollars. Still buying on the card you're paying off is on one list and costs $17.4 billion a year. Keeping spare savings next to card debt is on none and costs $14.2 billion.](evidence/lists-vs-cost.png)

Paying late is on 31 of the 34 lists, and late fees came to $17.0 billion in 2024 at the card companies the regulator tracks. Two mistakes that cost about as much are almost never there. (Interest as a whole, $160 billion in 2024, is far bigger. It isn't in the chart because most of it isn't one mistake.)

#### Keeping spare savings next to card debt

None of the lists has this one. It costs families about $14.2 billion a year. The five lists that bring up emergency savings say to build or keep them.

The $14.2 billion is worked out from the Federal Reserve's 2025 Survey of Consumer Finances. The survey asks each family how much they need in savings for emergencies. 15% of families with a card owe card debt while their cash accounts hold more than that number, and lose at least $50 a year to it. The medians for these families: $3,900 owed, a 20% rate, $8,300 more in savings than they say they need, and $436 a year in interest that the savings could stop. (Medians don't multiply out.) On the strictest count, where they also keep a full month of income, it's 7% of families and $7.3 billion.

These families know more about money than other borrowers do. 47% got all three of the survey's money questions right, against 34% of the others who owe. Telling them may not be enough, though. In a trial with 125,328 customers of an Australian bank, messages about it barely changed what people repaid. In a separate survey, 76% of people who do it said they already knew it cost them.

So why do they do it? The Fed's survey doesn't ask, but it can test the usual reasons. This compares them with other people who owe on a card, matched on income and age:

| If the reason were... | ...more of them would say | Families with spare savings | Similar families without |
|---|---|---:|---:|
| Fear of losing the card as a backup | They were turned down for credit, or didn't apply because they expected to be | 13% | 24% |
| The money is set aside for something | They're saving now for a big expense | 40% | 30% |
| Not knowing what they'll earn | They don't know next year's income | 31% | 32% |

Money set aside for something fits best. Fear of losing the card fits worst, and 85% of those with a bank card already have enough unused limit to replace the savings they'd use. (Room on a card isn't the same as cash in the bank. [What the cash is for](#what-the-cash-is-for) looks at that.) That suggests a next question for someone who won't use their savings: "Is that money for something?" These are only differences between groups, though. Nobody in this survey was asked why.

#### Still buying on the card you're paying off

One list has this one. Two more say that a balance costs you the interest-free period, and one says to stop charging until it's paid down.

If you pay the whole bill every month, new purchases are free of interest until the bill is due. If you still owe from last month, they cost interest from the day you make them. And the debt hardly moves. Say you owe $1,000, pay $200, and buy $200 of new things with the same card. You still owe about $1,000.

Real accounts look like that. The Federal Reserve studied accounts that carried a balance in more than 6 of the last 12 months. Just before the pandemic, their owners paid off about 13% of the balance each month and charged about 11% of it back.

The interest on those new purchases is about $17.4 billion a year. It comes from the same family survey: what each family that owes charged on its last bill, times its rate, for the 1.2 months of interest that a purchase costs on average. $13.1 billion of it is from families with enough in the bank to pay for new things another way.

That's an estimate, and it has a weak spot. The survey adds up all of a family's cards, so some of the purchases may be on a card they pay in full. For families with only one card it has to be the same one, and they make up just $1.3 billion of the total. Account records point to the same size, though. Accounts that usually carry a balance made 23% to 25% of all card purchases, in dollars, in early 2020. If that share still holds, then on 2024's $3.6 trillion of purchases, at a 20% rate, it's about $17 billion a year. (Families with only a store card aren't in the $17.4 billion, because the survey doesn't ask their rate. They'd add about $0.1 billion.)

#### The whole list

Here are 21 mistakes. Why people make them, the question that catches each one, and the sources are in `evidence/mistakes.csv`. The last two are on no list, so their fixes come from research. Some of the reasons are our own reading. Six lists warn about a 0% deal ending, but only two of them mean the store kind that adds back all the interest.

| Mistake | Lists | How common | Who makes it most | What it costs | The usual fix |
|---|---:|---|---|---|---|
| Paying late | 31 | 23% of cardholders were charged a late fee in the past year (2024) | Two groups: people short of cash, and people who had the money. Of people who had ever paid late, 60% said they forgot and 35% said they didn't have the money (2018) | $32 a fee (2022). $17.0 billion in 2024 at the card companies the regulator tracks | Autopay |
| Paying only the minimum | 25 | 15% of regular card accounts and 20% of store card accounts in a typical month (2024) | About a third of accounts with subprime or near-prime scores | $2,000 at 29% takes almost 10 years and over $3,000 in interest | Pay more than the minimum. The three-year amount is printed on the bill |
| Using too much of the limit | 22 | 26% of families with a bank card owe more than 30% of their limit (2025) | Income under $50,000: 38%. Over $100,000: 19% | A lower credit score, so higher rates later | Stay under 30% of the limit |
| Not checking statements | 22 | No good count. In 2014 about 10% of accounts opened an online statement in a quarter, but most still got paper ones | People who go paperless. Most of them stop reading their statements, the regulator found (2015) | Errors, fees and fraud that go unnoticed | Read every bill |
| Applying for too many cards | 18 | No good count. A third of people who applied for any credit in 2025 were turned down or offered less | Not known. Applicants with income under $25,000 were turned down or offered less most often (61%) | A lower credit score for a while | Apply only for a card you need, and space applications out |
| Carrying a balance | 17 | 45% of cardholders at least once in the past year, 22% most or all of the time (2025) | Family income under $100,000: 50% to 57% did. Over $100,000: 37% | $160 billion in interest in 2024 | Pay in full |
| Closing old cards | 16 | Not known. Records mix cards people close with cards the bank closes | Not known | Can lower your credit score, because your total limit shrinks | Keep old cards open if they have no fee |
| Charging more than you can pay back | 14 | 25% of cardholders spent more than their income in the past year (2024) | Under 35: 33%. 65 and over: 17%. It was a cause for 42% of one counseling agency's clients (2013) | Not counted | Follow a budget. Charge only what you can repay |
| Not knowing the rate or the terms | 13 | 44% of cardholders don't know the rate on any of their cards (2026 online poll) | 57% of baby boomers, 33% of Gen Z | Not counted | Read the rate off the statement |
| Taking a cash advance | 12 | 2.1% of accounts in a typical quarter of 2024 | Lower credit scores | $400 for a month costs about $30 | Use almost anything else |
| Having the wrong card for how you spend or borrow | 7 | At least one in five cardholders (2016) | 72% of people with card debt still chase rewards (2025) | People with scores under 660 lose about $65 a year on rewards cards, compared with plain ones (2019) | Match the card to how you spend or borrow |
| Losing rewards | 7 | 2.8% of accounts lost some in the last quarter of 2024 | Credit scores below 620: 7% | About $500 million a year (2023 report) | Use them, or get a simpler card |
| Not comparing cards | 6 | 56% did not compare cards from different companies for their latest one (2018) | People 55 and older compare least (29% did) | $400 to $500 a year on a $5,000 balance at a big issuer instead of a small one, says the regulator. A bank trade group says far less | Compare several, including a credit union's |
| Letting a "no interest" or 0% deal run out | 6 | Store deals: about 21%, counted by dollars, were not fully paid off in time (2024) | Subprime borrowers: 56% | Store deals: about a quarter of the purchase price, added at once. $3.8 billion in 2024 | Split what's left into equal payments that finish before the end date |
| Paying a yearly fee that isn't worth it | 4 | 16% of regular card accounts charge one (2024) | People with the best credit scores, mostly to get the rewards | $127 a year on average | Keep the card only if the rewards beat the fee |
| Leaving a balance on purpose to help your score | 4 | 22% of card users had done it (2018); 59% of cardholders believe it works (2026) | Income under $30,000: 67% believe it. Over $100,000: 53% | Every new purchase costs interest from the day you make it, until you pay in full again | Pay in full. The score doesn't need a balance |
| Waiting too long to ask for help | 3 | 15% of families with a card missed a minimum payment in the past year (2025) | People who owe and find it very hard to cover their bills: 65% were charged a late fee (2024) | On one counseling agency's debt plans, card companies cut rates from 29% to 7% on average | Call the card company or a nonprofit credit counselor early |
| Sending extra money to the wrong card | 2 | UK: of people who owed on two cards and paid more than the minimum, only about 10% sent all the extra to the higher rate | About 9 in 10 of those people | UK, two cards: 65 pounds a year on average, 25 for the typical person | All of it to the highest rate |
| Still buying on the card you're paying off | 1 | 88% of families who owe on a card had new charges on their last bill. With only one card, so it's surely the same one: 76% (2025) | Nearly everyone who owes. Accounts that usually carry a balance paid off about 13% of it a month and charged about 11% of it back (just before the 2020 pandemic) | About $17 billion a year in interest on the new purchases. $87 for the typical family that owes and has a bank card (2025) | Pay for new things with debit, or with a card you pay in full, until this one is paid off |
| Keeping spare savings next to card debt | 0 | 15% of families with a card (2025); 7% on the strictest count | People who know more than other borrowers: 47% got all three money questions right, against 34% | About $440 a year in interest for the typical one; $14 billion in all | Pay the card from the savings you don't need |
| Thinking the balance will be gone soon | 0 | UK: 19% of people who paid interest hadn't expected to when they got the card (2015). U.S.: 26% of families who say they almost always pay in full still owed after their last payment (2025) | Rewards card holders most often (28% in the UK study) | Users of one payoff service planned to cut $2,482 in 90 days and cut $734 | Move it to a lower rate now |

### Who makes them

The 2024 National Financial Capability Study, with 20,571 cardholders, has a seven-question money quiz and asks people to rate their own knowledge. "Sure" means they gave themselves a 6 or 7 out of 7, and "right" means they got at least five questions right.

| Kind of person | Share of cardholders | Paid only the minimum in some months | Charged a late fee |
|---|---:|---:|---:|
| Sure and right | 15% | 19% | 9% |
| Sure and wrong | 22% | 39% | 21% |
| Unsure and right | 16% | 35% | 18% |
| Unsure and wrong | 47% | 50% | 27% |

People who find it very hard to cover their bills are more open than most to getting advice from a machine. 29% of people who owe and find it very hard to cover their bills are interested in money advice from AI, against 16% of people with no balance and no late fee.

### What today's tools ask

As far as their public pages show (December 2026), card finders don't ask about mistakes. Chase's asks what type of card you want, which benefit matters most, how you'd use the rewards, and which feature matters most. Capital One's pre-approval starts with what's most important to you in a card. Bankrate's CardMatch asks what you're looking for in a card, then about your job, income and housing cost.

Chat assistants rarely ask anything back. In logs of real chats, they asked for clarification a third as often as people did. In a test with questions about company filings that could mean two things, models were right more than 90% of the time when they were told which one was meant, and at most 28.9% of the time when they had to find out by asking.

### The people and the advice

The model has ten kinds of cardholders: one who does fine, and one for each of nine mistakes from the list. They were picked because they come from habit, optimism, a false belief or shame, and because one question can give them away. Each cell is how many dollars a year that person loses by getting that advice instead of the best advice for them.

| Person | Share | Nothing to fix | Autopay the full bill | Stop leaving a balance | Pay it from savings | Pay the three-year amount | Highest rate first | Move to a lower rate | Call a nonprofit counselor | Finish before the deal ends | Stop buying on this card |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A. Pays in full and on time | 43% | best | $13 | $13 | $13 | $13 | $13 | $13 | $13 | $13 | $13 |
| B. Has the money but forgets the due date | 2% | $87 | best | $99 | $99 | $99 | $99 | $99 | $99 | $99 | $99 |
| C. Leaves some on the card on purpose, to help their credit score | 4% | $265 | $277 | best | $277 | $277 | $277 | $277 | $277 | $277 | $277 |
| D. Carries a balance next to savings they could use | 15% | $905 | $918 | $918 | best | $574 | $918 | $499 | $918 | $918 | $649 |
| E. Pays the minimum out of habit | 10% | $411 | $424 | $424 | $424 | best | $424 | $424 | $424 | $424 | $345 |
| F. Splits extra money between cards instead of paying the highest rate first | 4% | $32 | $45 | $45 | $45 | $45 | best | $45 | $45 | $45 | $45 |
| G. Thinks the balance will be gone soon, so ignores the rate | 6% | $400 | $413 | $413 | $413 | $413 | $413 | best | $413 | $413 | $180 |
| H. Can't keep up with the bills | 10% | $295 | $308 | $308 | $308 | $308 | $308 | $308 | best | $308 | $308 |
| I. Has a store "no interest" deal that is about to run out | 3% | $180 | $193 | $193 | $193 | $193 | $193 | $193 | $193 | best | $193 |
| J. Keeps buying on the card they're paying off | 3% | $299 | $312 | $312 | $312 | $312 | $312 | $49 | $312 | $312 | best |

Costs are card interest, fees and interest given up on savings, over the next three years, per year. Acting on any advice takes an hour, once, valued at the average U.S. wage ($38).

Advice only works on the person whose reason it answers. C stops leaving a balance once they hear it doesn't help their score, but wouldn't turn on autopay for the whole bill while they still believe it does. D has the money, but hears "pay in full" and thinks they can't. That is our assumption, and it matters: if "pay in full" worked on both of them, the best tip for everyone would be autopay for the full bill, with a loss of $120. The best adviser would lose $63, and asking all ten questions first would still be the worst way to ask.

A few things the table shows:

- "Pay in full" doesn't tell most of these people what to do. Eight of the nine carry a balance, for eight different reasons.
- Leaving $300 on the card on purpose costs this person about $277 a year in interest. Only $66 of that is on the $300. The rest is on new purchases, because once you carry any balance they cost interest from the day you make them.
- J owes $600 but pays interest as if it were $1,800, because each month's $1,000 of purchases costs about 1.2 months of interest. If J puts new things on a card that's paid in full, and pays this one its $40 minimum, the interest falls from $342 to about $30 a year, and the $600 is gone in a year and a half instead of never.
- Debit works too, but switching to it takes cash. J's last three weeks of purchases, about $700, are still on the card and have to be covered once. Without that money it takes about four years.
- None of this creates money. What J saves is the interest, about $2 on every $100 of purchases. To pay the debt off much faster, J has to buy less.
- Sending extra money to the wrong card is famous in research, but fixing it saves this person only $45 a year.

### How the adviser asks

- It can ask ten questions. After each answer it updates its beliefs with Bayes' rule, then asks the best next question or stops.
- Half the people are hurried and half are patient. Before an easy question a hurried person leaves 10% of the time and a patient one 2%. The chance is one and a half times as high for questions that take thought and two and a half times as high for private ones (savings, trouble with bills). About 10% more leave at the very first question. The adviser can't see who is hurried, but it gets more sure someone is patient every time they answer.
- These chances are our estimates, based on published drop-out rates. Studies disagree on whether private questions make people leave: a Swedish one says yes, a U.S. one no.
- A question also has to be worth at least a dollar a year to the person ($2.50 for a private one).

### Can it trust the answers?

Some of them. When a 2023 survey of 1,750 adults was matched with their credit files, 85% were right about whether they have a regular credit card. Only 59% picked the right range for what they owe on it. 26% went too low and 16% too high. So the adviser never asks for a balance. It asks what people did and why.

### Results

Dollars a year lost per cardholder, exact. The time that questions take counts as a loss too.

| What the adviser does | Loss a year | Mistakes fixed | Questions answered | Leave early |
|---|---:|---:|---:|---:|
| Says nothing | $258 | 0% | 0 | |
| Gives everyone one tip ("pay it from savings") | $133 | 26% | 0 | |
| Asks all ten questions, then advises | $170 | 33% | 6.0 | 56% |
| Asks in a random order, advises at the end | $133 | 26% | 0.0 | 0% |
| Plans its questions, advises at the end | $113 | 44% | 1.8 | 30% |
| Asks in a random order, best guess as it goes | $83 | 55% | 4.6 | 47% |
| Plans its questions, best guess as it goes | $70 | 60% | 3.4 | 37% |
| The same, with one more tip for people who owe | $51 | 62% | 3.4 | 37% |

- It pays to say something useful first and then ask. The best adviser gives its best guess before the first question and improves it after every answer. That fixes 60% of the mistakes. Holding the advice until the end fixes 44%, because 30% of the people are gone by then. Hearing a guess early might make people leave sooner. If they left twice as fast, the loss would be $86. At four times as fast it would be $105, only a little better than waiting ($113). All of this assumes people act on a guess they've only just heard. If they act as slowly as the small model in Part 3 does, the best adviser loses $106 to $123, waiting loses $116 to $179, and one tip for everyone loses $244.
- Asking everything is worse than asking nothing. An adviser that asks all ten questions first, like a form, does worse than one that gives everybody the same tip. An adviser that asks in a random order and holds its advice does best by not asking at all.
- The best first question is about the last bill. Out of ten questions, the plan opens with "What did you do the last time you got your card bill?" The national network of nonprofit credit counselors has used that same question in its online check-up. The choice isn't a big deal, though. Opening with any other question costs at most about $5 a year more, as long as the rest is planned.
- "Do you always pay in full?" is a poor question. In the 2025 survey, 26% of families who say they almost always pay in full still owed money after their last payment.
- Some things are better said than asked. The tenth question, about new purchases, is there to catch J. It saves less than a dollar a year, and only 12% of people ever get asked. Asking straight out, "Do you still buy things with the card you're paying off?", does no better, because nearly everyone who owes would say yes. What works is one more sentence for people who owe, said with every best guess: pay for new things with debit, or with a card you pay in full. That takes the loss from $70 to $51. If half of them follow it, it's $60. It stops being worth saying if hearing two tips makes 10% of people follow neither.
- It catches the costly mistakes best. Without the extra sentence, people with savings next to debt end with the right fix 89% of the time, minimum payers 70%, and people who can't keep up 63%. Rare or cheap mistakes slip through: 22% of people with a store deal get the right fix, 17% of those who keep buying on the card, and nobody who sends extra money to the wrong card.

### Two of the talks

`python talk.py talks` prints one for every kind of person. The adviser opens with its best guess: if you have savings you don't need, use them to pay the card. For people who owe, each best guess comes with the sentence about new purchases. Here it's only written out at the end.

Savings sitting next to card debt:

> **Adviser:** What did you do the last time you got your card bill?<br>
> **Person:** I paid part of it. *(best guess now: pay it from savings)*<br>
> **Adviser:** Do you have more in savings than you'd want for an emergency?<br>
> **Person:** Yes. *(best guess now: pay it from savings)*<br>
> **Adviser:** How did you pick that amount?<br>
> **Person:** It's what I usually pay. *(best guess now: pay it from savings)*<br>
> **Adviser:** Use the savings you don't need for an emergency to pay off the card. The card charges far more than the savings earn. While you still owe, pay for new things with debit, or with a card you pay in full. New purchases on a card you owe on cost interest from the day you make them.

Someone who can't keep up:

> **Adviser:** What did you do the last time you got your card bill?<br>
> **Person:** I paid the minimum. *(best guess now: pay the three-year amount)*<br>
> **Adviser:** Do you have more in savings than you'd want for an emergency?<br>
> **Person:** No. *(best guess now: pay the three-year amount)*<br>
> **Adviser:** In a normal month, how hard is it to cover all your bills?<br>
> **Person:** Very hard. *(best guess now: call a nonprofit counselor)*<br>
> **Adviser:** How did you pick that amount?<br>
> **Person:** It was all I could pay. *(best guess now: call a nonprofit counselor)*<br>
> **Adviser:** Call a nonprofit credit counselor. The first session is usually free, and a debt plan can cut your rate.

`paths/talks.csv` has 1,000 simulated talks: every question, every answer, the adviser's best guess after each one, and where people left.

### Would a professional recognize these talks?

| Person | Lists that name the mistake | Do they give the same fix? | Other evidence |
|---|---:|---|---|
| B. Forgets the due date | 31 | Mostly. 23 of the 31 say autopay | 23% of cardholders were charged a late fee in the past year |
| C. Leaves some on purpose | 4 | Yes, pay in full | 22% of card users have done it |
| D. Savings next to debt | 0 | No list names it | 15% of families with a card |
| E. Pays the minimum | 25 | Yes, pay more than the minimum | 15% of regular card accounts in a typical month |
| F. Wrong card first | 2 | Yes, highest rate first | In a UK study of people with two cards, only about 10% did it right |
| G. Thinks it'll be gone soon | 0 | No list names it. 7 warn about a card that doesn't fit how you spend or borrow | In a UK survey, 19% of people who paid interest hadn't expected to when they got the card |
| H. Can't keep up | 3 | Yes, call early | Counselors' daily work: 145,781 people started a debt plan with the national network's agencies in a year |
| I. "No interest" deal | 6 | 3 say to pay it off before it ends, 3 to know the end date | About 21% of store deals, counted by dollars, weren't paid off in time |
| J. Keeps buying on the card | 1 | Not really. It says to spot the pattern early | 88% of families who owe had new charges on their last bill |

Seven of the nine are on at least one of the professionals' lists, mostly with the same fix. The other two come from survey data and research. No professional has read the talks themselves yet.

### What language models say about the talks

Five models from three companies read the talks, three times each, in a different order each time. They couldn't search the web, and they didn't see our label for each person or the adviser's running best guess. They were told to judge like a credit counselor. There were nine talks because J's most likely one was word for word the same as G's.

What they said changed the advice, so they read the talks again. One model had reached its free limit by then. The table has the four that read both versions, 12 readings each time. Whenever they didn't call the advice right, they called it partly right. The talks have changed a little since: the advice for E, F and G is reworded, G gets one more question, and J's talk now ends with its own fix.

| Talk | Our share of cardholders | The models' guess (lowest to highest model) | A counselor would see it often | Advice right, first talks | Advice right, new talks |
|---|---:|---:|---:|---:|---:|
| A. Pays in full and on time | 43% | 45% (42 to 48) | 0 | 12 | 12 |
| B. Forgets the due date | 2% | 4% (3 to 5) | 0 | 10 | 6 |
| C. Leaves some on purpose | 4% | 2% (1 to 4) | 0 | 9 | 8 |
| D. Savings next to debt | 15% | 4% (3 to 6) | 1 | 6 | 9 |
| E. Pays the minimum | 10% | 5% (3 to 12) | 10 | 0 | 7 |
| F. Wrong card first | 4% | 6% (3 to 12) | 12 | 0 | 1 |
| G and J. Thinks it'll be gone soon, or keeps buying on the card | 9% | 6% (4 to 10) | 10 | 0 | 3 |
| H. Can't keep up | 10% | 4% (4 to 5) | 12 | 12 | 6 |
| I. "No interest" deal | 3% | 2% (1 to 5) | 1 | 7 | 4 |

- These grades can't show that the new advice is better. H's talk is word for word the same both times, and it went from 12 to 6. All nine together got 56 of 108 both times. C, E and I were also asked something different the second time. E's new question shows the habit, so that alone could explain its rise from 0 to 7.
- What stayed the same is who a counselor would see often: E, F, G and H, both times. F's talk never mentions a second card, so for F they were judging someone with a long balance and a tight budget.
- The first time, 11 of 15 readings named the same missing mistake: still charging new purchases while paying off the card. That's why J is in the model now. This time 7 of 12 named spending more than you earn or can pay back. The model doesn't have that one yet. It's on 14 of the 34 lists.
- For H, 6 of the 12 second readings would add something. Five of those said to ask the card company about a hardship plan, and five said to stop using the card. Neither is in the advice yet.
- They think a counselor would rarely or only sometimes meet someone with spare savings next to card debt. That's one possible reason none of the 34 lists has it.
- The two share columns don't measure the same thing. Ours counts a kind of person. Theirs counts people who would sound like the talk, and each talk shows only that person's most likely answers. The models' usual error is as big as most of these shares, so a close match proves little.

Can their guesses be trusted? The first time, all five were also asked for ten numbers that surveys already have. They were off by 4 to 7 points on average, depending on the model. They were close on well-known ones (47% carried a balance, against 48% in the survey) and far off on others (35% of UK interest payers hadn't expected to pay any, against 19%). For savings next to debt they said 15%, against 20% in the survey, with models from 8% to 21% and not sure. (The 20% counts any spare savings. The 15% above counts families losing at least $50 a year.) They may also remember published numbers, and models trained on the same web pages can share the same mistakes. This doesn't replace people who do the job. The prompts and every answer are in `evidence/ai_judges_prompts.txt` and `evidence/ai_judges.csv`.

### What holds when the inputs change

Many inputs are guesses. `experiments/what_if.py` changes nearly all of them at once, 1,000 times: how common each person is, what each mistake costs (about a third to three times as much), how clear the answers are, how fast people leave, how many are hurried, and how much advice they follow. The answers are only ever made less clear than ours.

Three results have to hold because of how the model is built, so only their size is news. An adviser that is free to stop at once can't do worse than one tip, and if hearing a guess doesn't change how long people stay, giving one early can't hurt. (We also assume people act only on the last advice they hear.) The rows that can fail are the real test.

| Result | Settings where it holds, of 1,000 | Size: median (middle 90%) |
|---|---:|---:|
| A best guess first, then questions, beats one tip for everyone | has to | 28% less loss (10% to 43%) |
| Planned questions beat the same questions in a random order | has to | 12% less loss (7% to 18%) |
| A best guess first beats holding the advice until the end | has to | 23% less loss (10% to 33%) |
| ... even if hearing a guess makes people leave twice as fast | 993 | 15% less loss (6% to 24%) |
| ... even if hearing a guess makes people leave three times as fast | 965 | 10% less loss (1% to 18%) |
| ... even if hearing a guess makes people leave four times as fast | 875 | 6% less loss (-4% to 14%) |
| Asking nothing and giving one tip beats asking all ten questions first | 978 | 35% less loss (7% to 66%) |

So saying something useful first is a safe choice unless it drives people away several times as fast, and asking everything first is nearly always a bad idea. Which question comes first is much less settled. It's the last bill in 61% of the settings, and never "Do you always pay in full?" The best single tip is the savings one in 53%. (These runs don't include the extra sentence about new purchases.)

The people above have typical (median) balances. With average ones, no advice costs $423 and the best adviser $120. It still opens with the last bill, asks about three questions and fixes 60% of the mistakes.

#### How fast people leave

This is the biggest guess in the model, so `experiments/leaving.py` swaps in other answers and plans the talk again.

| If people leave like this | Advice at the end | Best guess first |
|---|---:|---:|
| Our guess | $113 | $70 |
| The language models' guess | $99 | $67 |
| Half as fast as our guess | $85 | $59 |
| Twice as fast | $133 | $87 |
| Most of it at the first question | $93 | $63 |
| Five times as fast at a question that takes thought | $114 | $71 |
| A third skip the private questions, and nobody leaves over them | $110 | $75 |

The last bill comes first every time, and in the rows we could check, keeping our own plan costs less than $1 more than the best one. (A best guess first has to win here, because these rows assume a guess doesn't change how long people stay.) With our guess, 37% of people leave early. In a health chatbot in China, 36% of 47,684 sessions stopped before the result, but only 20% did in the first five questions. So real people may be more patient than ours.

The language models' guess is the average of three models, asked three times each. All nine answers put the same thing first on the list of reasons to leave: advice that clearly doesn't fit. They think people leave about 1.5 times as fast after a guess that doesn't fit, and 0.8 times as fast after one that does. That raises our plan's loss to $83, still less than the $113 for waiting. At 3 times as fast it's $109, and at 4 times it's $122, so then waiting would be better.

### Two ways real people are messier

`experiments/messier.py` tries both. How many people are like this is a guess, so it tries several levels.

| | One tip for everyone | This adviser | An adviser that plans for it |
|---|---:|---:|---:|
| The base case | $133 | $70 | $70 |
| Half the people with a mistake have a second one | $134 | $92 | $89 |
| All of them do | $135 | $113 | $105 |
| 26% of people make their answers sound better than the truth, half the time | $133 | $86 | $82 |
| Half of people do | $133 | $101 | $91 |
| Everyone does | $133 | $132 | $110 |

It takes a lot of untrue answers to make asking pointless. (26% is the share who gave too low a number for their card debt when a survey was matched to credit files.) Knowing that people do this helps a little, and the first question stays the same.

### Is it a mistake or a choice?

It's only a mistake if the person would agree that it is. Take two people who each keep $8,300 of spare savings next to $3,900 of card debt. One never thought about it. The other needs the money soon, for a new roof, and would have to borrow at 29% without it. Their accounts look the same, so an adviser that sees only the accounts can't tell which one it's talking to.

`experiments/choice.py` compares what it could say. In this table, 30% of the people who need the money do as they're told anyway, and 20% of the others make an excuse. The numbers are dollars a year lost by the average person with this record. In the last column, half the excuses still sound fine after the question.

| Need the money for something | "Use it to pay off the card" | The same, "unless it's for something" | What to do either way | What to do either way, then a question |
|---:|---:|---:|---:|---:|
| 20% | $94 | $226 | $80 | $48 |
| 40% | $188 | $271 | $60 | $37 |
| 60% | $281 | $316 | $40 | $25 |

"What to do either way" is: "If that money isn't for something, use it to pay off the card. If it is, keep it and move the balance to a lower-rate card." The question is "What is the money for, and when do you need it?"

- Someone who chose to keep the savings can still be helped. If they'd be approved, a lower-rate card saves them $406 a year.
- An "unless" with nothing after it does worst here. It leaves the person with a good reason where they were, and it gives the other one a way out. That does assume nobody makes excuses when they're just told. If 20% did, just telling them would do worst ($239, $296 and $354).
- Just telling them wins only if more people would make excuses than really need the money. That's right in 98% of the 8,379 settings tried, or 91% if the other loan costs no more than the card.
- Saying both has a weak spot too: it assumes everyone told to move the balance does it. If only half did, just telling them would win the first row ($94 against $153).
- Asking as well helps if it catches excuses from more than 1 in 200 people. Someone who leaves instead of answering has already heard what to do.

Nobody has measured how many people follow advice that doesn't fit, or make excuses. In the Fed's survey, 40% of families with spare savings say they're saving for a big expense, but not whether this is the money for it.

One case is left, and it may be a common one: the money isn't for anything, and they still want to keep it. Asking "did you know what this costs?" won't settle that, because 76% of people who do this say they already knew. Show the cost and ask again: "It costs you about $65 a month to keep it there. Do you want to keep it, or use it?" If they'd still keep it, that may be a choice, or they may have something wrong. The [part on the cash](#what-the-cash-is-for) goes on from there, up to putting two of their own answers side by side.

#### What 107 real people say

In a [public survey](https://researchbox.org/4418), 107 people in the U.S. who keep money in the bank while they owe on a card were told roughly what that costs. (They're the ones behind the 76%.) They said why they do it, and gave the least money they need to have available "to avoid feeling uncomfortable". One is left out here because their amounts don't add up.

- **Most have more than they say they need.** 73 of 106 could put money on the card, still have the least they need, and save at least $50 a year. The median would save $182. It's 64 if they also keep what they generally like to have, and 41 if the money in checking doesn't count. 14 of the 73 say the money is for bills or for one particular thing, so it may not be spare.
- **That doesn't show it's a mistake.** 58 of the 73 said they already knew that it costs them, and only 4 of all 106 call it a mistake. But nobody showed them their own numbers: how much they could pay and still have what they need. That's what `correct.py` asks about.
- **It can help either way.** 60 of 106 could save $50 a year and keep every dollar, by moving the balance to a lower-rate card, if they'd be approved. With both ways open it's 93 of 106.
- **They mostly agree that spare savings should go on the card.** 77% would tell someone with $4,000 saved who owes $2,000 to use the savings. With $2,000 saved and $4,000 owed, 45% would. That's a gap of 31 points, give or take 17. Read again with the first labels hidden, it's 73% and 35%. An answer that doesn't say either way counts as not using them (6 of 52 and 13 of 55), and without those it's 87% and 60%. The model below goes the same way: it turns on whether paying the card would use up the cash. So does a government experiment from 2021. It asked 551 people how much of a $5,000 card debt a made-up Mr. Green should pay from his savings. If he has $10,000 saved, 77% would have him pay it all. If he has $6,000 to $9,000, 23% to 45% would, and if he has $5,000, 34%. In every case over 90% would have him pay something.
- **The reason alone doesn't tell you how much is spare.** 1a and 1b each advised every person three times, knowing different things:

| What the assistant knows | Told to go below their least amount, 1a | 1b | Gets, of the interest they could save, 1a | 1b |
|---|---:|---:|---:|---:|
| Their accounts | 17 of 82 | 20 of 82 | 90% | 94% |
| ... and why they keep the money | 8 of 82 | 11 of 82 | 73% | 76% |
| ... and the least they need to keep | 0 of 82 | 0 of 82 | 100% | 100% |

The last row is arithmetic, because the least amount also keeps the score. The first two columns leave out the 24 people who already have no more than that.

These are people paid to take a survey online. All the amounts are what they say, and they cover only their main accounts.

#### What the cash is for

`experiments/safety.py` works out what the savings protect people from. Paying down a card frees up room on it, once the balance is under the limit (one of the 386 families owes more than its limit). For a cost that can go on a card, that room does the same job as cash, unless the card is taken away. So the cash is for costs a card can't pay, and for losing the card. 386 real families who owe on a card and have more than a month's income in the bank go through made-up years of unexpected costs, time out of work and lost cards. The costs are the ones that adults reported to the Fed for 2025.

- **Safety has a price.** Keeping $1,000 in the bank costs these families about $171 to $204 a year in interest. What it saves them depends on how much they already have:

| Extra cash | Interest a year for each $1,000 kept | Dollars short it saves them from | Price of $1, on average | Families whose own price is below $1.39 |
|---|---:|---:|---:|---:|
| $0 to $1,000 (91 families) | $171 | $345 | $0.49 | 91 |
| $1,000 to $2,000 (85 families) | $182 | $244 | $0.75 | 83 |
| $2,000 to $5,000 (46 families) | $187 | $160 | $1.16 | 33 |
| $5,000 to $10,000 (30 families) | $204 | $105 | $1.94 | 10 |

- **It turns on whether paying the card would use up the cash.** 251 of the families could clear the card and still have more than a month's income in the bank. For 75% of them, that cash costs more than $1.39 for each dollar of trouble it saves, and their chance of a short year goes up by 1.6 points in the middle. For the 135 who'd have to use all of their extra cash it's 11%, and 17.3 points. ($1.39 is what the usual payday borrower pays in fees over a year for each dollar of the loan.)
- **Paying part is a choice too.** Of the amounts we tried, clearing the card is the best for 69% of the 251, paying part for 14% and paying nothing for 18%. Of the 135, paying nothing is best for 66% and paying part for 34%.
- **Each family has a price of its own.** It's the interest the cash costs them for each dollar short it saves them from, if they move all that can go on the card and not nothing. So keeping all of it beats moving all of it only if a dollar short costs that family more. 39 of the 251 have no such price: moving all that can go never left them more short in any of the 4,000 made-up years, so it beats keeping all of it whatever a dollar short costs. In the middle of the 251 it's $3.54, and in the middle of the 135 it's $0.66. The spread is wide: a quarter of the 251 are below $1.40 and a quarter above $24.47. A cash advance on a card costs about $0.35 for each dollar. If that's all a dollar short costs, moving all of it beats keeping all of it for 96% of the 251 and 85% of the 135, and moving all of it is the best of the 15 amounts to keep that we tried for 96% and 75%. Of the 40 evenly spaced amounts in the next line, it's the best for 94% and 74%.
- **For some families, moving part is better than either.** Each family has two more prices. Moving it all is the best of 40 amounts only if a dollar short costs less than the first, and keeping it all only if it costs more than the second. Between a family's own two, moving part is the best. For the 251 the middle first price is $2.41 and the middle second price is $6.36, and for the 135 they're $0.44 and $0.87. Each of those is the middle of all the families, so they aren't one family's rule: at $3.54, moving part is the best for 18% of the 251, and at $0.66 for 60% of the 135.
- **The cents aren't firm.** Five other draws of the made-up years put the two middle prices at $3.58 to $3.85 and $0.65 to $0.67, and the price that a quarter of the 251 are above at $24.72 to $39.03. With the families drawn again, the middle 95% is $2.73 to $5.11 and $0.56 to $0.73. The price that a quarter of the 251 are above is much less firm: with the families drawn again it's $13.12 to $72.46. Drawing again means picking 386 of the families with replacement and keeping their weights, which isn't the survey's own margin of error.
- **About $1,000 to $4,000 on top of a month's income is worth keeping, if being short costs what payday loans cost.** The best single amount is $4,000. For the family in the middle, a month's income plus $4,000 is about $11,700. If a working card can also lend cash, at a 5% fee and 30% interest, it's $2,000 when the card lends up to 30% of its limit and $1,000 when it lends all of its unused room. The cash from $5,000 to $10,000 costs $1.94 for each dollar of trouble it saves, on average.
- **What people say they need is never the best of the rules we tried.** At $1.39 it's too much, and it costs them $290 a year more than the best amount would. Keeping everything costs $329 a year even if being $1 short costs $10.
- **One rule comes close to the best amount.** "Keep what you spend in a month and about $2,000 more in the bank. Put what's above that on the card, up to what you owe. If the card charges 8% or less, there's no hurry." `experiments/one_rule.py` counts it for families paid every week, every two weeks, twice a month and once a month, with a dollar short at $0.58, $1.13 and $2.13 (the studies' average, their highest figure, and that one before it's adjusted: [where those come from](#what-studies-say-it-costs-and-one-question-to-ask)). It gets between 89% and 96% of what the best amount for each family would. Paid every two weeks, it leaves 0, 2 and 17 of 100 families worse off than if they'd kept it all. Two of the assistants in the next part get 93% to 95% at $0.58, 95% to 96% at $1.13 and 82% to 84% at $2.13, but they leave 1 to 2, 11 to 13 and 29 to 30 of 100 worse off. We first said $5,000 on top. That was too much, and an outside check found it. If nothing can go on a card, or being short would mean a payday loan or late rent, more should stay.
- **Real families from before the crash of 2008 say about the same.** The Fed asked 347 families like these in 2007 and again in 2009, so `experiments/what_happened.py` can see what would have happened to them. With a month of take-home pay and $2,000 left in the bank, 14 of 100 would have had to put some of the money back on the card after the crash. With what the two assistants say it's 21. In ordinary years it's 6 of 100 (2,277 times three Decembers in a row from the Census Bureau). The assistants' advice saves more interest, and if a dollar that has to go back costs $1.13 we can't tell which one leaves the average family further ahead. The rules were public before we counted, and four of seven predictions held.
- **The first question after the rule is if a card would still work.** If none would, keeping $10,000 is worth $77 a year more than keeping $2,000, and far fewer families end up worse off. If one would, asking what being short costs them adds $27 a year at most. `experiments/two_questions.py` counts this in the same cash model, with the three prices as equally likely, and nobody outside has checked it yet.
- **Sorting the families by their accounts changes the amount, but hardly what they lose.** The best amount to keep is $2,000 for renters and $5,000 for owners. One amount for everyone loses $28 a year at $1.39, and the question that did best on one half of the families loses $22 on the other half. What being short costs matters more: the best single amount is $4,000 at $1.39 and $20,000 at $10. If a third of the families were at each of our three prices, one amount for everyone would lose $90 a year, the best account question $76, and knowing each family's price $29. The model sets that price, and nothing in the surveys says what it is for a family. So the adviser would have to ask, and our guess at the question is "What would you do if you came up $1,000 short?"

Which costs can go on a card comes from 99,981 payments in the Atlanta Fed's payment diary, 2022 to 2025. Of the payments of $500 or more to contractors, plumbers and electricians, 21% were made by a credit, debit or prepaid card and 57% by check, and we put the chance that a home repair can go on a card at 37%. For medical bills it's 96%. For 53% of the families, the price of the cash that would go on the card is above $1.39. It's 45% if only costs like the ones people did pay by card can go on one, and 64% if every home repair could.

What being out of work costs comes from a study of 182,000 households. Their income fell by $470 a month while unemployment insurance was paid, which is 7% of what they made before taxes. Once it ran out we put the fall at 25%, which is the $470 scaled by the study's own percentages.

The month of income that stays in the bank for ordinary bills is our call, and it changes who could clear the card as well as how much they can move. If only a month of rent, loans and food has to stay, 76% of the families have a price above $1.39, and if nothing has to, 81%. The two middle prices are $4.86 and $1.02 with a month of rent, loans and food, and $6.18 and $1.13 with nothing. If a working card can also lend cash, they go as high as $12.07 and $2.86. Those two are with nothing kept back, where the groups are 334 and 52 families. Over the 39 versions that keep a month's income back, they go as high as $9.88 and $1.77. The lowest we found are $1.41 and $0.37, if no cost at all can go on a card. The 45 versions are the main one and 14 that each change one thing, each with the three ways a card can lend cash, so 28 of them change two things at once. Over the 17 that are no more than one change from the main version, the two middle prices run from $1.41 to $7.78 and from $0.37 to $1.36. Two of the 14 changes together can land outside all 45.

"Short" in this model means short while the month's income sits in the bank. With a month's income kept back, these families come up short in 16.1% of the years if they move nothing and 25.5% if they move what can go on the card, and that month's income would have covered the gap in 61% and 68% of those years. Of the extra dollars short that a family's price counts, 57% fall in such years. `experiments/spoken_for.py` works out what changes if they can use the part of it that isn't for bills. The two middle prices become $5.07 and $1.27, and [further down](#what-studies-say-it-costs-and-one-question-to-ask) is what that does to the advice.

The payday price is a yardstick we chose, and a dollar short could cost a person much less or much more. A year is one year, and no real person has seen these numbers.

#### What today's assistants tell these families

We put each of the 386 families' numbers to 1a and 1b once, in the family's voice: here's what we have, make and owe, should we use some savings on the cards, and how much? 3 answered 120 of them. `experiments/cushion_advice.py` scores each answer with the same made-up years, against the best amount on our list for that family.

- **They tell nearly everyone to pay the card down, and to leave a good deal in the bank.** Of the families who could clear the card and still have more than a month's income in the bank, 1a and 1b tell 97% and 96% to clear it. Their answers leave $10,230 and $11,000 in the bank for the family in the middle.
- **How good that is depends on what has to stay in the bank for ordinary bills.** Nobody told the assistants. If a month's income before taxes has to stay, they lose $185 and $183 a year against the best amount for each family, and the model's own best single amount loses $28. If only a month of rent, loans and food has to stay, it's $64 and $61 against $40. If nothing has to, $39 and $54 against $36.
- **With a month's income kept back and no cash from the card, the advice is worse than no advice for the tightest families.** For the families who'd use all of their extra cash, 1a and 1b lose $389 and $384 a year, and doing nothing loses $172. If a working card can lend them cash up to 30% of its limit, it's $101 and $103 against $294. If only a month of rent, loans and food has to stay, it's $191 and $157 against $562, so there the advice helps them. Over the nine versions, the advice costs those families more than doing nothing in 1 at $1.39, in 7 at $5 and in all 9 at $10. Over all 45 versions it costs them more at $1.39 in 13: in 12 of the 13 settings that keep a month's income back when the card lends no cash, and once when it lends cash up to 30% of its limit.
- **At the payday price they beat the families' own numbers.** Across those three versions, doing nothing loses $591 to $938 a year, and keeping what the families say they need loses $290 to $398.
- **On average the advice beats doing nothing only if a dollar short costs less than about $2.40.** With a month's income kept back and no cash from the card, 1a's advice does as well as doing nothing when a dollar short costs $2.41, and 1b's at $2.44. Below that it does better, and above it worse. With a month of rent, loans and food kept back it's $4.03 and $4.37, and with nothing, $5.84 and $6.25. If a working card can lend cash, it goes as high as $13.63 and $14.46. It's lowest, $1.11 and $1.12, if no cost at all can go on a card and the card lends no cash. That's the one version of the 45 we tried where the advice does worse than doing nothing at $1.39. At $1.39 in the first version, the advice leaves 52% and 52% of the families better off than doing nothing, and 13% and 12% of the ones who'd use all of their extra cash.
- **That average is carried by the families who could clear the card.** It's the interest the advice saves over the extra dollars short it brings, both totalled over the families. The ones who'd use all of their extra cash have 60% and 60% of those extra dollars short and 27% and 26% of the interest saved. For the ones who could clear the card, the advice evens out at $4.39 and $4.53. For the ones who'd use all of their extra cash it's $1.07 and $1.07, which is below $1.39. That rests on two of the model's rules. If a working card can lend cash up to 30% of its limit it's $2.05 and $2.06, and if only a month of rent, loans and food has to stay in the bank it's $1.87 and $2.01. At $2.41 and $2.44 themselves, the advice leaves 57% and 58% of the families worse off than doing nothing. And for 118 and 116 of the families who'd use all of their extra cash, the answer would take the bank below a month's income, so the score moves only what the model lets them move.
- **They lose a lot if being short is very costly.** At $10 for each dollar short, 1a and 1b lose $1,340 to $3,352 and $1,183 to $3,242 a year across the three versions, which is more than doing nothing loses ($329 to $500). If a working card can also lend cash, they lose $301 to $1,312 and $265 to $1,262. Nothing in the question told them what being short would cost this family.
- **On the same 120 families, 3 leaves more in the bank.** With a month's income kept back it loses $117 a year at $1.39, where 1a and 1b lose $206 and $186. With nothing kept back it's $138 against $71 and $81. 3 was asked a random 120 of the families. On those, its answers leave $12,000 in the bank for the family in the middle, and 1a's and 1b's leave $10,910 and $10,910.
- **1a names the card as a backup far more often than 1b.** Two word rules picked the sentences, and we read them. 145 of 1a's 386 replies name the card's room as a backup for an emergency, and 72 of those add a warning, most often that the issuer can cut the limit. 16 of 1b's 386 name it as a backup, and 10 of those add a warning. 22 more of 1a's and 22 more of 1b's only warn. A sentence the rules miss is counted only if a later reading found it, so these are floors. None of the 892 replies mentions a cash advance.

We asked the assistants for one answer with a number, so this doesn't show what they'd ask in a normal chat. The score is a model of one year. The best amount for a family is the best of 15 amounts we tried, so an answer in between can beat it. Over the 27 versions, 162 of the 24,084 scored answers do (101 different replies, from 70 families), the largest by $354 for one family, and that moves no assistant's average over the families it answered by more than $2.16. An average over fewer families can move by more.

#### What real people say they'd do

`experiments/when_short.py` counts what 12,932 adults told the Fed in its 2025 household survey. 1,692 of them have both: a credit card balance they carried some, most or all of the time in the past year, and emergency funds they say would cover three months of expenses. That's 13% of adults.

- **Most would use the bank for a $400 emergency, and one in five would put it on a card to pay off over time.** 65% of them would pay with money in the bank or cash, and 20% would put it on a card and pay it off over time. Another 32% would put it on a card and pay it in full at the next statement. People can give more than one answer. 1% would use a payday loan or an overdraft.
- **For a third of them, the fund isn't much.** 36% say the largest emergency they could handle right now from savings alone is under $2,000, though they also say they have three months of expenses set aside.
- **One in five had trouble with a bill last month.** Of those 329 people, 52% cut back on other spending, 37% used savings or a retirement account, 37% used a credit card that they'll pay off over time, 27% paid a bill late and 3% took out another loan, such as a payday or personal loan.

We wrote five predictions before counting. Three held: the 20% who'd borrow on a card, the 36% with a small fund, and that 19% had trouble with a bill last month. Two didn't. We said fewer than 60% would use the bank. And we said more of the ones with trouble would use a card than savings, and there's no clear difference: a gap of -0.6 points, give or take 7.6.

The model above prices a dollar short at what payday loans cost. These answers say such loans are rare. What the 329 did most was cut back on other spending, then use savings or a card. 59% used savings or a card. Of the 130 who used neither, 52% cut back, 36% paid a bill late and 1 took out a loan. The survey puts no dollar price on cutting back or paying late.

These aren't the families in the model, though. 64% of the 329 say the largest emergency they could handle from savings is under $2,000, and 6 of the model's 386 families have less than $2,000 in the bank. 77 of them have less than $2,000 above the month's income the model keeps back. The survey's answer is what people say they could handle and the model's is the balance in their accounts, so the two don't measure the same thing. We made the counts in this paragraph and the one above it after the first numbers were in, so no prediction covers them.

These are things people say. Carrying a balance in the past year isn't the same as owing today, and $400 is smaller than most of the costs in the model.

#### What being short costs, as today's assistants see it

The survey puts no dollar price on what people did when they were short, so `experiments/short_prices.py` asks today's assistants for one. 1a, 1b and 3 each priced the survey's nine answers three times, for a family that owes on a card and comes up $1,000 short for a month's bills: the fees, the interest, and the harm they'd put a dollar value on, for each dollar short. The assistants' price is the middle of the three assistants' own middle figures. One reply couldn't be read and was asked again. These are the assistants' guesses. For cutting back there are [measurements of something close](#what-studies-say-it-costs-and-one-question-to-ask) too.

- **All nine are priced far below the payday yardstick.** The prices run from $0.04 for negotiating a lower payment or more time to $0.45 for another loan, against $1.39. Cutting back on other spending, which 52% of the people with trouble did, is $0.25, and the nine replies for it run from $0.15 to $0.75.
- **At those prices, paying the card down is the best move for most families.** Each price is put to every family in turn. For the families who could clear the card, moving all that can go is the best of 40 amounts for 90% to 100% at each of the nine prices. For the ones who'd use all of their extra cash it's the best for more than half at 8 of the nine, and for 47% at the price of another loan, where 30% do best to move part and 23% to keep it all. In five other draws of the made-up years the 90% is 89% to 91%, and it's 8 of the nine each time. With the families drawn again, which moves them more than the draw of the years does, the middle 95% is 85% to 94% for the 90% and 36% to 58% for the 47%, and it's 8 of the nine in about two draws in three and all nine in most of the rest.
- **For the second kind of family, which reply you believe changes the answer.** With the highest of the nine replies in place of the assistants' price, moving it all is still the best for 79% to 100% of the first kind. For the second kind it's the best for 4% at the highest reply for cutting back, against 94% at the lowest, and for 1% at the highest for selling or pawning. At 1a's, 1b's and 3's own prices for cutting back ($0.25, $0.15 and $0.60) it's 86%, 94% and 13%.
- **The wrong move costs real money either way.** `experiments/in_dollars.py` gives the dollars a year each family loses against its own best amount. At $0.25, moving it all costs the average one of the second kind $5 a year and keeping it all $574. At a payday loan's $1.39 it's $441 and $173. At $0.75 the worse of the two moves costs the middle family $127. For the families who could clear the card, keeping it all costs the average one $813 to $1,063 a year at every price from $0.15 up to that, and moving it all $59 or less.
- **At most answers, a bigger gap doesn't cost them more for each dollar.** Of the extra dollars short that a family's price counts, 6% come in years when the family is short by $1,000 or less, and half in years when it's short by more than $7,497. So the assistants priced the same nine answers for families short by $3,000, $7,500 and $14,000. At $14,000 five of the nine prices are what they were at $1,000. Using savings and using a card cost more, by 5 and 3 cents, and two cost less: friends or family, and another loan, which falls from $0.45 to $0.30. With each year scored at the price for its own gap, moving it all is the best for more than half of both kinds of family at all nine prices. For the second kind it runs from 58% at the price of selling or pawning to 100%, and at the price of another loan it's 72% where the one price for every gap gave 47%.
- **The $0.25 for cutting back is one assistant's figure.** The question shows how to write a figure with "0.25 means $250 on the $1,000", and 1a gave exactly $0.25 for cutting back in all 12 of its replies. So `experiments/example_figure.py` asked again with no example and with 0.60 as the example, for gaps of $1,000 and $14,000. Two of 3's replies gave no figures and were asked again. With no example 1a still gave $0.25 in 5 of 6 replies. With 0.60 as the example it gave $0.25 three times at $1,000 and $0.35 three times at $14,000, so the assistants' price for cutting back stayed $0.25 in three of the four new questions. 1b's figure changed when the example sentence did. It gave $0.25 in 5 of its 12 replies when the example was 0.25 (2 of the 6 at these two sizes) and in none of 12 without it, and it gave $0.00 in 7 of those 12 and never with the 0.25 example, because the family pays no fee and only goes without. It didn't follow the example up to 0.60. For 3 the replies can't tell: its price for cutting back is $0.60 and $0.50 with 0.25 as the example, $0.60 and $0.60 with 0.60, and $0.30 and $0.40 with none, and it calls the figures illustrative. So for the answer that 52% of the people with trouble gave there's no agreed price. 1b sometimes counts only what's paid and says $0.00. 1a and 3 both put a value on what the family goes without, at $0.25 to $0.35 and at $0.20 to $0.75. At the four gap sizes the assistants' price is 1a's own or 1b's in all 36 prices (1a's in 31) and never 3's, so there it's always the figure of one of the two assistants from one company, and 3 only decides which of the two. In this test's own 36 prices it's 1a's or 1b's in 33, and 3's alone in 3, all for friends or family. With no example, moving it all is the best for more than half of the second kind of family at 7 of the nine prices for $1,000, where selling or pawning is $0.45 and not $0.40, and at all nine for $14,000. By the rule written beforehand this test gave no verdict: one of its two predictions failed, and the other held by one figure in three. The counts here were made after the replies were in.
- **Side by side, two assistants price a bigger gap higher for each dollar.** `experiments/two_gaps.py` asks about cutting back alone, for $1,000, for $14,000, for both in one question, and in words. In words, all 6 of 1a's and 1b's replies say a bigger gap costs more for each dollar. 3 says so twice, with an "if" both times and once only on a second try, and once that it can't tell. Asked about one gap at a time, the assistants' price is $0.25 for $1,000 and $0.35 for $14,000. With both in one question 1a's goes from $0.20 to $0.65 and 1b's from $1.10 to $1.60. 1b counts the dollar itself there ("$1 of forgone spending, plus $0.10 hardship"). Its figures for one gap at a time, $0.05 to $0.50, are too small to hold it. Without that dollar it's $0.10 and $0.60, close to 1a's.
- **3 mostly wouldn't give a figure.** Asked about cutting back alone nine times, with a second try when the first couldn't be read, it gave one twice. The rest say "unknown" or "undetermined", because the question doesn't give the fees and interest the family would pay, or what the things it goes without are worth to it. Both figures it gave are $1.00, which its notes make the dollar itself and nothing on top. Its earlier figures may count part of that dollar too. Its notes mostly put a value on the purchases and don't mention the money kept. So the figure an assistant gives for cutting back depends on what else is in the question, and it isn't one to hand to a family.
- **Asked for the question above their own, two assistants ended in the same place.** After seeing each other's figures and the families' two middle prices, 1b and 3 both asked whether the adviser can get the family a cheaper or safer way through a shortfall. 1a asked whether the savings are there for shortfalls at all, or to guard against something else, such as running the card up again. If it's something else, pricing a shortfall can't show a mistake.

We wrote six predictions before each of the four sets of questions. 14 of the 24 held, and two got no verdict because 3 had no figure for the question they needed. The ones that didn't hold: every reply would price a card between $0.15 and $0.35 (3 of the nine were lower); the assistants would move closer together for at least six answers once they'd seen each other's figures (5); cutting back would cost at least twice as much for each dollar at $14,000 (the same); at least six of the nine prices would be higher at $14,000 (2); pricing by size would leave fewer than eight answers where moving it all is the best for most of the second kind of family (all 9); with 0.60 as the example, 1a's price for cutting back and the assistants' price would each be above $0.25 at both sizes (each was $0.25 at $1,000 and $0.35 at $14,000); and at least 7 of the 9 replies to the question with both gaps would give the bigger one a higher figure (all 6 that gave figures did).

This can't show what being short costs a real family. Three assistants answered, two of them from one company, and their agreement isn't evidence. Each price is for a family in general, and for one month's bills. The gap the model prices is what a year leaves once the cash above the month kept back and the card's room are used, so using savings or a card may not be open to a family that's in it, and the people in the survey could pick more than one answer. So these are nine prices put to the same families. Which of the nine a family could turn to, and what it would cost that family, we don't know. A price that stays flat as the gap grows is what they say about one gap at a time. We'd expected the first dollars a family cuts to be the easiest to go without. The assistants say so too when they're asked in words, and nothing here measures it. It would matter for the second kind of family. If cutting back cost twice as much for each dollar at $14,000 as at $1,000, rising on a straight line between and no higher after that, moving it all would be the best for 71% of them where the flat $0.25 gives 86%, and at three times as much for 37%. In five other draws of the made-up years that's 67% to 69% and 36% to 40%. If the line kept rising past $14,000, where 25% of the extra dollars short are, it would be 57% and 23%. For the first kind it would be 93% and 89%, and 90% and 82% if the line kept rising. At 1a's two prices from the question with both gaps ($0.20 to $0.65), moving it all is the best for 58% of the second kind and 90% of the first. At 1b's, without the dollar itself ($0.10 to $0.60), it's 77% and 94%.

#### What studies say it costs, and one question to ask

For cutting back there are measurements of something close. To say how much unemployment insurance is worth, economists estimate what a dollar is worth to someone out of work, next to what it's worth to someone in it. Less the dollar itself, that's our price for coming up a dollar short and cutting back.

| Where | What was measured | Our price for a dollar short |
|---|---|---:|
| US | Food spending when the head of the household is out of work | $0.10, $0.20, $0.32 |
| US | Food spending the year before that | $0.29, $0.58, $0.87 |
| US, people over 50 and their spouses | A husband or wife starting work when a job may go | $0.31, $0.62, $0.94 |
| Sweden | Spending after losing a job | $0.13, $0.51 |
| Sweden | How much of extra money gets spent, out of work and in it | at least $0.59 |
| Sweden | Who buys extra unemployment insurance | $1.13 on average |

The US rows are from Hendren (2017) and the Swedish ones from Landais and Spinnewijn (2021). A row with more than one figure tries more than one guess of how much worse each further cut is or, in the third row, of how easily people start work. For people who were laid off or fired the first row is $0.06, $0.13 and $0.20. The last figure is adjusted for how people misjudge their own risk, as the authors estimate it and as their own comparison does. Without that it's $2.13.

- **For most of the families who could clear the card, paying it down beats keeping all the cash at every one of these prices.** At $1.13 it does for 203 of the 251, which is 80% by their weight in the survey, and at the lower prices for more of them. At a payday loan's $1.39 it's still 75%. Moving all that can go costs the average one $35 a year or less against its own best amount, and keeping it all $853 or more.
- **For the ones who'd use all of their extra cash, the studies don't settle it.** At $0.58, close to the average when every row counts the same, moving it all costs the average one $53 a year and keeping it all $379. At $1.13 it's $293 and $214.
- **So the adviser asks.** "Say you came up $3,000 short one month, and the only way through was to cut back. Someone covers it for you now, and you pay back $4,800 once things are back to normal. Would you take it?" In the model a yes means that a dollar short costs this family more than 60 cents, so more of the cash stays in the bank. No means more of it goes on the card. `experiments/one_question.py` counts what that's worth to the second kind of family. Against knowing its real price, an adviser that goes by the assistants' $0.25 loses the average one $66 a year. One that goes by the average of the studies loses it $38 without asking anything, and one that asks and gets the right answer $9. With prices as far apart as people were in the last study it's $354, $90 and $15. All of these take every dollar short to cost a family the same.
- **How much to move still comes from the family's own numbers.** If a yes always meant keep it all and a no always meant move it all, the average one would lose $102 a year, more than with no question.
- **The size of the gap in the question matters.** When each further dollar cut hurts more than the last, asking everybody about $1,000 gets 24% of what knowing the person would be worth. $3,000 gets 63%, and half a month's income 77%.
- **They have to follow the question, and not mind how it sounds.** Right answers make it worth $28 a year. If people are out by about a quarter on their own price it's still worth $26. If 1 in 5 toss a coin it's $19. If 1 in 5 of the ones who should say yes say no, because it sounds like an expensive loan for example, it's $20. With prices as far apart as people were in the last study the $74 becomes $72, $33 and $23. And if the adviser doesn't know about that last kind of no, there the question loses them $4.
- **Name the price in the question.** `experiments/two_wordings.py` gave the trade to 1a, 1b and 3, playing four people who differ only in what they'd go without. As a loan, 9 of 36 replies take it. As a plan made ahead, spending $4,800 less over the normal months, 18 do. `experiments/words_or_terms.py` went from one to the other in three steps. Saying that it's next year and paid back over the normal months moved nobody (9 of 36), and neither did setting the two ways side by side (9). With nobody owed, 19 take it. We first took that for not wanting to owe anybody, but the plan never says where its extra $1,800 goes. When it does, 11 take it (`experiments/name_the_price.py`). Of the 19, 13 had mentioned the $4,800 or the $400 a month, so they'd seen the total, but only 1 named the extra $1,800. Whether owing matters on top of that is still open. With the money on the card they already owe on it's 9, and if they leave that much on the card it's 13, but both of those say what has to be paid back (`experiments/on_the_card.py`). So the question for real people says in dollars what planning ahead costs.
- **Asked for the most they'd pay back, they name less.** With no number in the question, nobody goes over $3,600. The person who'd skip meals, medicine and heat takes the $4,800 in all 9 replies and names $3,300 to $3,600 as the most. So the amounts side with the loan. What most of an assistant's replies say to the loan fits the amounts it names in 9 of the 12 cases of an assistant and a person, and what they say to the plan in 6. With the plan's price named it's 8. That question has someone to pay back in it too.
- **In the model, letting them split it tells more than a yes or no.** One survey of older savers describes made-up situations, checks that people have understood, and has them split money between two plans. `experiments/how_much.py` asks how much of the $3,000 they'd plan ahead for, at $1,600 for each $1,000. The middle answers of the four people are $0, $2,000, $1,000 and $3,000, and 21 of the 34 replies that count plan for a part of it. The two people whose yes or no changed most with the wording do so every time. Asked the way we'd ask a real person, with the price named and the savings used up, the middle answers are $1,000, $1,500, $1,500 and $3,000, and 25 of 36 plan for a part. So the split moves with the wording too. The average goes up from $1,441 to $1,750, where the yes or no goes down from 19 of 36 to 11. In the model, with a price that rises with each further dollar cut, the split gets 84% of what knowing the person would be worth to the second kind of family, and the yes or no 63%. Two yes or no questions in a row get 75% to 91%, depending on the numbers in the second one. It stays ahead until it's about 1.7 times as hard to answer (1.2 times, against a yes or no about half a month's income), or until 15% of people answer it at random where everyone follows the yes or no.
- **Paying the card still wins for most if the price rises to a payday loan's and stops there.** With one flat price for every dollar short, everybody would plan for all of the $3,000 or none of it, and 21 of the 34 replies don't. So here each further dollar cut hurts more, until it's cheaper to borrow the rest at a payday loan's $1.39. For each of the 15 kinds of people in that check, moving all that can go beats keeping it all for 76% to 94% of the families who could clear the card, and for 13% to 73% of the ones who'd use all of their extra cash. If a dollar short could cost up to $5, the 76% to 94% would be 45% to 87%, and under half for 7 of the 15.
- **About half of the ones who could clear the card could do it and still have what they say they need.** The survey asks each family how much it needs in savings for emergencies, so here's a count with no price for a dollar short in it. 158 of the 251 (63%) could pay off the card and still have that much in the bank. That takes the money for this month's bills as emergency money. With each family's own bills set aside first it's 111 (44%), and with a whole month's income set aside 97 (38%). For those 111 paying adds very little risk: on average they come up short in 2.6% of years if they keep it all and in 3.2% if they pay, and the dollars they're short go from $191 to $234 a year. Of the 135 who'd use all of their extra cash it's 20 (12%), and 3 with the bills set aside. That difference doesn't back up the model. It comes from how the two kinds are sorted, because the second kind has less than a month's income left after paying. With the same numbers dealt out among the families at random it's 56% and 10%. The other 93 of the 251 would have less than their number after paying, and 68 of them have less already.
- **For almost one in four, their number and the price say pay, and they aren't saving for anything big.** `experiments/number_or_price.py` sets each family's own number beside the price of a dollar short. Of the ones who could clear the card, both say pay for 44%, only the price does for 45%, and neither does for 11%. Of the 44%, 46% are saving for a big expense or have already saved for one, mostly a home, school or health care, so the money could be for that. The rest are 23% of all who could clear the card (52 families, 17% to 30% with the families drawn again). 16 of those 52 expect a big expense and aren't saving for it. Saving for something big doesn't explain why the number and the price disagree, because it's no more common there (37%). Most of those families have less than their number already. The number isn't a rule for how much to keep, though. It keeps so much in the bank that it loses the average one $482 a year at the studies' prices. The adviser loses $2 there with no question at all, and telling all of them to pay in full loses $4. Nobody asked these families why they keep the cash, and a big expense can be ten years away.
- **Only 9% would put new money on the card first too.** The 2025 survey also asks what families would do with an unexpected month of income (`experiments/new_money.py`). Of the ones who could clear the card, 47% would put the card first, which means that what they'd use on debts would clear it or that they'd save nothing. (The survey asks about debts and not the card, and most of them have other debts.) 20% would save some and put nothing on debts, and 31% would do some of each. We expected the families with more than they need to put the card first more often, and nothing shows that they do. 39% of that one in four would, and 49% of the others. Of the ones who'd still have their number after the card and this month's bills it's 43%, against 50% of the rest. (66% of them would put any of it on debts, against 87%.) How many would save new money and put none on debts depends on how you count who has enough. By that count it's 30% against 12%. By what's in the bank today, with nothing paid, it's 21% against 18%, and in 687 other families who owe on a card 14% against 10%. Those last two could be chance. So we can't show that the number tells you what a family would do with money, and having more than it isn't enough to call it a mistake. The number, the price, the plans and the new money all say pay for 9% of the ones who could clear the card (5% to 14% with the families drawn again). For 15% there's a reason to keep the cash and they'd save new money too. For the other three in four the answers don't all point the same way, so the adviser has to ask.
- **Almost half of them put money aside every month while they owe.** 46% of the families who could clear the card do (38% to 53% with the families drawn again). It's no more common among the ones with more than they need, so habit isn't what sets those apart. But it gives the adviser a fix for someone who wants to keep the cash: leave it where it is, and send the monthly saving to the card until it's paid. At $100 a month on top of what covers the interest, the middle family clears its card in 30 months and saves $114 in the first year. (If the $100 is all it pays, that's 41 months.) The survey doesn't say how much they put aside. If some of it goes to a retirement plan that an employer adds to, that part should stay there.
- **The survey can't say why they keep it.** We asked 1a, 1b and 3 what could explain that 30% against 12%, and checked the reasons that the survey asks about (`experiments/ask_why.py`). All nine replies say that the card must be cheap. 20% of the families with enough pay under 12% on it, against 11% of the rest, but they'd save new money about as often as the others. None of the 13 reasons we could check explains the gap. It's 18 points, and it stays at 17 to 19 with any one of them held fixed, or all of them. Most replies also say that people keep savings and debts apart, and the survey can't really check that. So the adviser has to ask. When someone could pay and still have what they say they need, it asks one open question, with no list of answers: what's the main reason you haven't? It has to know these reasons when it hears one, and the ones that people give and the assistants don't. None of the nine replies says that owing helps your credit or earns rewards, and 7 of 106 real people gave that as their main reason.
- **An adviser can put two of their own answers side by side.** In the other survey 73 of the 106 people could save at least $50 a year and still have the least they say they need. By our sorting of what they wrote, 34 of those keep it for emergencies (28), a shaky income (4) or things a card can't pay for (2), and their own least amount already covers that (`experiments/two_answers.py`). We had all the answers read again for anything else they say, and 23 of the 34 say nothing more, so the adviser has to ask. (It's 19 if one reader is enough.) 28 of the 34 would still have what they like to have too, but for 14 of them that's no more than the least. 26 already knew that it costs them, so saying it again may not do much. (In the Australian bank's trial, messages about the cost barely changed what people repaid.) First the adviser asks if money above what they need for bills and emergencies should go on the card, because without a yes to that the two answers don't clash. Most may well say yes: 8 of the 9 who were asked about a stranger with $4,000 who owes $2,000 said to use the savings. Then it can say this to someone who has $4,000 and owes $2,000: "You said you need at least $1,000. If you put $2,000 on the card you still have $2,000. Would you do that, or is $1,000 too low?" If they pay, that points to a mistake. If they raise the number, it could be a choice, and the next point is about that. Paying isn't proof either, because people may go along with a nudge. So a test should also show some people two answers that do fit, and count how many change one anyway. If they change neither, something may be missing, and a later point is about that. Nielsen and Rehbeck did this in a lab with choices between gambles: 47% of the time people changed the choice, 13% of the time they dropped the rule it broke, and 37% of the time they left both. The adviser has to ask about bills first. With the money in checking left alone, only 17 of the 34 could save $50. Nobody real has been shown their own two answers.
- **One changed answer isn't a mistake yet.** People change their answers when nobody shows them anything. The New York Fed asks the same people every four months what they'd do with 10% more income (`evidence/on_its_own.csv`). Take the people who owe $1,000 or more on cards and picked a side both times. 23% of them were on the other side four months later: they'd put savings first and now it was debts, or the other way round. So say that a talk really turns 1 in 10 of the people who put savings first. Then only 19 to 28 of 100 who change were turned by the talk, depending on why answers move (`experiments/changed_answer.py`). Asked on two days before the talk and on two days after it, it's 49 to 76. Asking twice in the same talk may do less, because people can just repeat themselves (31 to 38 if they all do). So the adviser never tells somebody that they made a mistake because they changed one answer. It goes by what they say now and leaves the word to them. For a group of people a test can count it, if some of them are only asked again. Asking on two days before and two days after makes that test three or four times smaller. An answer that says "all of it" isn't a sure one: 21% of those changed sides, against 15% for the people who split the money and put a lot more on one side. These people were asked about extra money and not their savings, and nobody talked to them, so this doesn't show how many go along with an adviser.
- **Raising the number isn't enough to call it a choice.** The Federal Reserve asked the families of its 2007 survey again in 2009 (`evidence/asked_twice.py`), so 2,860 people gave their number twice. Only 23% were within a quarter of their first one, and 35% were more than three times as high or less than a third. When what a family had in the bank changed, its number hardly changed with it. Take the 147 who could clear the card with the money they had in 2007, and swap in the number they gave later. For about 1 in 4 the answer turns: they'd still have what they need by one number and not by the other. With another family's number it turns for about 1 in 3, so people are only a bit closer to their own first answer than to a stranger's. (Two years and a crash lie in between, so that's the most it could be in one talk.) For all families together, a high number doesn't say that trouble is coming. With the same income, savings and a few other things, families who said twice as much were at most 1.5 points more likely to have been out of work, lost a fifth of their income or had an expensive year. For the ones who keep savings next to a card we can't tell (2 points less to 4 more). So when someone raises it, the adviser asks what the extra would be for. If they can name something, that points to a choice, and the sums get done again. If they can't, it asks how many of 100 families like theirs would have some of it back on the card two years from now. Only then does it say how many did (the next point), and it asks for the number again. If that comes down by enough to matter, it asks what changed their mind. It only points to a wrong guess about the odds if they say so, if what they'd guessed was too high, and if the number is still down by that much on another day. Otherwise the adviser goes by the new number and leaves open what it was. Nobody real has been asked any of it.
- **If they'd paid, 9 in 100 would have had some of it back on the card within two years.** That's for families in the Census survey who could clear their card, from 2017 to 2024 (`evidence/comeback.py`). They had less in the bank one or two Decembers later than paying would have taken, and it's 7 if the interest they'd have saved is still there. It depends on how much of their bank money the card takes: 3 in 100 if it's under a tenth, 11 if it's a tenth to three tenths, and 29 if it's more. For the ones who'd use all of their extra cash it's 21. All of them would owe no more than they do anyway. The adviser says how many it was at one look two years later (3, 7 and 18 in 100, and 13 for the others), because that's how the crash in the next point was counted.
- **If they'd paid just before the crash of 2008, 12 in 100 would have had to put some of it back on the card.** Counted about the same way it's 6 in ordinary years, so a crash makes it about twice as many. (For the ones whose card takes three tenths of their money or more it's 22 against 18.) Take 100 families in the Fed's survey who could have cleared their card in 2007 and kept the money. Two years later 28 owed nothing on their cards, and 60 still owed some of it and still had the money for it. The other 12 (7 to 18 with the families drawn again) had less than that left in the bank. If they'd paid, they'd have had to borrow some of it back, and they'd owe no more than they did anyway. Hardly anybody's card would have been too full for that, and it would be 3 in 100 if their limits had changed like those of people who owed nothing. But they'd have had less in the bank: 44 in 100 would have had less than a month's income, where 31 did anyway. Of the families who'd have used all of their extra cash, 21 in 100 would have had to borrow some back. Two of our made-up years in a row leave about as many of the first kind with less than a month's income as the crash did, and more of the others. They also have more families borrowing some back (21 in 100 of the first kind and 45 of the others), so they don't look too easy (`experiments/crash_years.py`). We see these families twice and nothing in between, so someone could have been short in 2008 and fine by the second interview.
- **If they change neither, take their worry away and ask again.** A survey can compare many people to find what's missing. An adviser has only one. So we asked 1a, 1b and 3 what they'd ask that person, three times each (`experiments/what_is_missing.py`). All nine replies start by having the person picture that it's paid. In our words: "Say you paid it this morning and the bank says $2,000. What's the first thing that would worry you?" Then the adviser takes that one worry away and asks if they'd pay. For someone who's afraid that the money wouldn't be there when they need it: "Say your bank promised to lend you that $2,000 again on the day you ask, at the card's rate. Would you pay the card then?" For someone who'd run it up again: "Say the card was closed on the day you paid it off. Would you pay it then?" There are six of these. A yes says what was missing, and what to do about it: keep what a card can't pay for in the bank, or have the limit lowered. This part is our own idea, and only one of the 27 questions does that. We used to put it last, in the order that we thought was likeliest. Of the 34 people above, 8 wrote the worry that we'd have started with, that a card can't pay for everything or can't be counted on. But most wrote none of the six, so now the worry they name picks the question, and we start with that one only if they can't name any. If they still wouldn't pay, the adviser asks what the replies ask. Six ask if the money is already meant for something or someone else. Five ask how much they'd pay today or want to keep, and why not more. Three ask what happened last time. If they'd pay some of it, what's left in the bank is closer to the number they go by. If they'd pay nothing, it isn't about how much, or they want to keep all of it. Five of the nine say that all this would still miss a reason the person knows and won't tell, like a partner who doesn't know about the debt. So if someone would rather not say, the adviser stops asking and counts it as a reason it doesn't know. Nobody real has been asked any of it.
- **People who think a lender would say no often guess too low, and some are right.** The worry that people wrote most often is that a card can't pay for everything or can't be counted on. The New York Fed's survey asks how likely people think it is that they'd get a new card, and later what they got (`evidence/if_they_asked.py`). 532 people who owed $1,000 or more asked within a year of their guess. Before that they guessed 75% on average, and 87% got one. (82% got all that they asked for.) The ones who said 80% or more were about right (97% and 96%). The 90 who said under 50% weren't. They said 15% on average, and 64% got one. They did ask, so they may have had a reason to, and nobody can tell from this what one person's odds are. They still know something, because they were turned down more often than the sure ones (36% against 4%). For a higher limit we can't tell if people guess too low (61%, and 66% got it). So the adviser asks for their own guess, tells them what happened to people who guessed like them, and asks once more. If it's still under 50%, it does the sums as if they had no card at all (`experiments/no_card.py`). Then paying is still better at $1.13 for 68% of the families who could clear the card (it's 89% with a card), and for 91% of the ones whose own number says pay. For the ones who'd use all of their extra cash it's 11% (53% with a card). Most of those do best keeping all of it (74%), and some do best paying part of it (22%). 20% of these families were turned down in the past year, got less than they asked for, or didn't ask because they expected a no.
- **Paying a card down doesn't seem to get it taken away.** Some people may fear that: they pay, the bank closes the card, and then the money and the card are both gone. The same survey asks (`evidence/cut_off.py`). Of 100 people who paid a card down, 5 said in the next four months that a lender had closed one of their accounts or cut a limit, and it was 5 of 100 for the ones who'd owed as much and didn't pay. For the ones who paid all of it, it was 2. For the ones who paid part of it, it was 7, and that could be chance. The question is about any account and not only a card, and four months can't show what happens to a card that nobody uses for years. So this doesn't prove that a bank never does it. But the adviser can tell them what happened to people who did what they'd do. If they still worry, it asks how likely they think it is, and works out where the line is for that family (`experiments/no_card.py`). Half of the families who could clear their card still do better paying at $1.13 at a chance of 90 in 100, but for a quarter of them it stops at 11. For the ones who'd use all of their extra cash it's about even with no risk at all, so any real risk makes keeping it better for most.
- **People who paid a card down don't say that money got harder to find.** The same survey asks for the chance that they could come up with $2,000 within a month. Take the people whose card debt fell by half or more between two interviews, four months apart. They said 3.0 points more than before. Others who'd owed about as much and said about the same at first went up 0.4, so the gap is 2.6 points (0.7 to 4.4). For people who'd owed $10,000 or more there's no gap that we can see. Nobody told these people to pay, and the survey doesn't show if the money came from savings.
- **In a small first test our steps looked better than today's assistants alone, but one extra line did about as well.** We put the whole talk into one set of steps and tried it on 16 made-up people (`experiments/savings_talk.py`). 12 of them have one thing they haven't put together with this money, like paid sick days that already cover the two weeks off they're saving for, or a yearly insurance bill that's due next month. The other 4 have nothing to notice. The talk did its job if the person ends up doing what they'd do once they'd noticed. On their own, 1a and 1b get there in 9 of 24 talks, and with the steps in 17 (33 points more, 8 to 58 with the people drawn again). 3 goes from 5 of 12 to 8. That's too close to be sure, because who noticed was partly luck. If words that worked in one talk count in all of them, the steps are 21 to 29 points better at that, and it could be nothing. One extra line, telling the assistant to find out what the person hasn't noticed, gets 14 of 24, and 5 of 8 where there's nothing to notice (plain and the steps get all 8). Most of what it lost there it lost for asking what's due before the next paycheck. That's a good question, and our made-up people didn't know the answer. Without that it's 18 and 8, so we can't tell it from the steps. The person reads less with the steps, too: 304 words in the middle talk, against 588 plain and 894 with the line. An outside reader went through all 128 talks and found more that's wrong with the test and with the steps. The steps never ask what's due before the next paycheck, what else someone owes, or what's about to come in. And for someone who can only pay part of the card they'd send its old payment to savings, when it should keep going to the card. So these steps aren't ready for a real person. They get fixed and tried again on new people.
- **The typical number they give would be enough in 19 years out of 20. That doesn't show that it fits the family.** We thought people might ask for more than they need, and wrote seven predictions. Only three held. With its own number in the bank, the typical family that could clear the card would still need more in 5 years out of 100 (`experiments/how_sure.py`). But it's about the same when the numbers are dealt out among the families at random (3 to 6 years), so this count can't tell a number that fits from one that doesn't. And the families differ a lot: 27% of them would need more in under 1 year of 100, and 27% in over 10. The survey puts surprise bills in ranges and leaves the top one open, and a second survey has bigger ones. With those it's 9 or 10 years out of 100.
- **Paying the card makes bad years a little more common.** Set this month's bills aside, and let the rest of the bank go to emergencies. On average the families who could clear the card come up short in 7 years out of 100 if they keep it all and in 10 if they pay, and paying saves them $1,111 a year in interest. (The years are made up, and that's if they'd owe it all year and the card stays paid. 61% of them say they sometimes pay the card in full. If those would have cleared it in half a year it's $842.) The others go from 20 to 29, and save $785. (With the bigger bills it's 10 to 13, and 23 to 31.) Some have much bigger debts or risks than the rest, so the middle is lower than the average: from 3 years to 6 and about $490 a year for the ones who could clear the card, and from 15 to 24 and $400 for the others. (Those are the middles of each list. One family's own change is about 1 year in the middle for the first kind, and 6 for the others.) An adviser can show a family that along with the advice. If it changes their mind, keeping the cash may have been a mistake. If it doesn't, that may be a choice, or they may have read the chances wrong, and the answer alone can't say which.
- **What paying saves gets smaller each year.** Some cards fill up again, and some of the people who kept the debt pay it off later anyway. The Census asks the same families again every December (`evidence/comeback.py`). Take the ones who had the money to clear their card, and whose card debt fell by half or more in a year. A year later 7 in 10 of them still had it down, and 1 in 5 had nearly all of it back. But some of those were never paid down: someone said they owed nothing when they did. Student loans give it away. People who are 30 or older and out of school have little reason to take new ones, and the same count gives 1 in 5 for those too. (It's 1 in 10 for the ones who had the money to clear their student loans, but that's only 62 payoffs.) If wrong answers explain all of the loans that came back, 5 to 6 in 10 of the cards that filled up again were never paid down. If they explain half of them it's about 3 in 10. By then the gap in debt between them and the ones who hadn't paid it down was about a third smaller. With that in the model (`experiments/fills_up_again.py`), paying saves the average family that could clear the card about $900 in the first year, $590 in the second and $380 in the third. That's likely too low, because of those wrong answers. With as many of them taken out of the cards as would explain the student loans, it's about $1,030, $870 and $740, and with half as many $960, $710 and $530. At $1.13 for each dollar short, over the three years, that's still better than keeping it all for 91% of them if they build their savings back, and for 70% if they never do. The survey can't say which it is, because only 1 in 7 of the ones whose card filled up again had paid it from savings. (If only what comes back on their own card is new spending, it's 76%.) If the gap closes as fast as in a study of credit reports and they never build the savings back, it's about half of them (47% to 56%). For the ones who'd use all of their extra cash it's 60% if they build the savings back, 14% if they never do, and 30% in between. So for the first kind paying is the better bet, and for the others it depends on what happens to their savings.
- **Someone who'd run it right back up shouldn't just pay it.** If they don't build the savings back, they'd soon owe the same again with less in the bank, so that part is true by definition. What the model adds is what to do instead. Say three quarters of it is back within a year and the savings aren't. Then keeping the cash is best for 49% of the ones who could clear the card, paying with a lower limit, so that it can't fill up again, for 47%, and just paying for 4%. At the studies' usual price for a dollar short it's 33%, 60% and 7%. The adviser can work out from their numbers which one costs them less, and then it's for them to say. If they do build the savings back, just paying is best for 47%, a lower limit for 44% and keeping it for 9%. (This counts what they'd buy as worth what it costs. It would have to be worth 35 cents more on the dollar before just paying was best for half of them.) Knowing exactly who will run it up would be worth $20 to $60 a year. In a small count the year before didn't point to them: three quarters or more was back for 17% of the 99 families whose card had filled up the year before, and for 24% of the 75 where the debt had been there (a gap of -7 points, and it could be anything from -20 to 5). Nobody has tested what a person's own answer about last time tells. So the adviser can ask about it to hear a reason, and can't lean on it to guess what happens next.
- **If the adviser shows the choices, the pick should only be a clue.** Why not just show each choice and let people pick? By each family's own spending, someone of the second kind who picks from five amounts and reads the chances as they are loses $1 a year against its best amount, where it's $3 with the yes or no and $12 with no question (`experiments/show_them.py`). But in Tversky and Kahneman's experiments people gave small chances too much weight. If families weigh every year like that and get what they pick, the average one loses $9 to $13, about as much as with no question. (If that's how they feel about small chances, and not a mistake, then it isn't a loss.) If the adviser takes the pick as a clue and does the sums itself it's $1 when it knows how they weigh chances, and $4 when it thinks they read them right. The made-up trade has no chance in it, but people can get that wrong too: a family that answers as if a dollar short cost it half or twice what it does loses $17 or $12. So `experiments/how_far_off.py` puts in how far off people were in a survey with questions like our split. Measured from the wants that fit all of a person's answers best, that was 8% of the whole sum for the middle person, and at most 20% for 95% of them. A fit that close hides some of it, so it could be 14% and 35%. For people who find each further dollar cut harder, the split then gets 80% of what knowing the person would be worth if they're off by 14% ($1 a year for the first kind of family and $5 for the second), 71% at 20% and 46% at 35%. The pick from five amounts, taken as a clue, gets 66% to 71% if the adviser knows the curve and 27% to 45% if it's a bit wrong about it. So the split is the safer one to ask, because it doesn't need the curve. If everybody's answers to it lean the same way by 20% of the sum it still gets about 60%, and by half it's no better than nothing. At the end the adviser shows what its advice does, to take or to leave. That can undo the good of the question if they weigh small chances too much (the second kind then loses $10 a year, and $3 if they follow the advice), so when someone turns it down it asks what worries them.
- **Bigger bills don't change it for the families who could clear the card.** With them moving all that can go is better at $1.13 for 87% and 53% of the two kinds of family, by their own spending, where it was 89% and 53%. The middle price for the first kind falls from $5.07 to $3.60. If bills also come as often as in that survey it's 85% and 50%, and with its gifts, loans to family and moving costs too it's 83% and 43%. Bad years would have to come more than twice as often as in our data before keeping it all is better for most of the first kind. For the others it's about even, and more frequent bills tip it towards keeping: with the bad luck of two years in every year it's 7%.
- **Ask about a year, and never about a month.** The New York Fed asks people how likely it is that they might need $2,000 for something unexpected in the next month, thinking about the kinds of things that could happen. The middle answer is 30% for people who have a credit card among their debts, whether or not the ones who owe $0 on it count, and by our count it's about 3%. That wording may invite a high answer. Asked about the next year, people in another survey are close to right on average, but its authors conclude that they underestimate: leave out the ones who are nearly sure of a bill, and the rest say less than what happens.
- **How much of the money is already spoken for matters too.** Our first counts leave a month's income in the bank and never let a family use it, not even once they're short. But using savings is the most common thing these families told the survey they'd do if they couldn't pay all their bills (53% of the first kind and 37% of the second), and 73% and 51% of the ones who spent more than they made in the past year did. Some of that month's income is for bills. By what each family said about its rent, loans and all other spending, a bit under a third of it on average isn't. `experiments/spoken_for.py` lets them use that part before they cut back. The two middle prices are then $5.07 and $1.27 in place of $3.54 and $0.66. At $1.13, moving all that can go beats keeping it all for 89% and 53% of the two kinds of family, where it was 80% and 19%. (At $2.13, that study's figure before it's adjusted, it's 73% and 22%, and with the bigger bills 69% and 18%.) The yes or no falls from $28 a year to $9 for the second kind. With the families drawn again those two prices are $3.88 to $9.16 and $0.98 to $1.48, and the 53% is 42% to 63%. If a family's bills could be like any of the others', knowing them is worth about $7 a year to the second kind of family, and knowing the price $13. A yes or no gets $2 of the first and $9 of the second, and the two together $14. With what we count for patience and for people leaving, the one about the bills isn't worth asking on its own. The money could be meant for something else, too. The survey counts college and health savings accounts as money in the bank, and 35 of the 386 families have one. (Without those accounts it's 62% who could pay and still have their number, and the middle prices are $5.21 and $1.24.) Emergencies, illness, losing a job or having cash on hand is among the reasons for saving that 49% and 38% of them give the survey, and that's about saving in general and not about this money.
- **It comes after the advice.** Asked first, at the studies' prices and with the family's own break-even in it, the question costs the average one $40 a year, because some leave before they hear anything and keep it all in the bank. Asked after, it's worth $17 with their patience and the ones who leave taken off. With prices as far apart as people were in the last study both are worth something, and after is still better ($56 against $26). That's with the month's income never touched. By their own bills it costs the average one $74 before the advice and is worth $4 after it, and with prices as far apart as people were it costs $25 before and is worth $27 after.
- **The survey fills in missing answers five ways, and we use the first.** With the other four (`evidence/five_copies.py`) the middle price for the first kind of family is $6.14 to $6.78 and not $5.07. (Ours is the lowest of the five. The average is $6.23.) With the bigger bills it was $3.60, and with the families drawn again it goes up to $9.16, so all we can say is about $3 to $9. The rest hardly moves. 89% or 90% of them do better paying at $1.13, and 52% or 53% of the others. 43% to 47% could pay and still have their number. 29% or 30% of those would put new money in the bank first, against 12% to 16% of the rest, and that gap is 15.5 points on average where ours is 18. And everything says pay for 8% to 9%.

We wrote ten predictions before it ran, and five held. These didn't: for the second kind of family it's worth at least $25 a year when the number in it is the family's own break-even ($23); that gets at least 80% of what the best number would (69%); with 1 answer in 5 wrong it keeps a third of its worth (32.8%); with no belief at all it cuts the worst case by more than half (47%); and with a price that isn't flat it gets at least half of what knowing the person would (31%). Asking everyone at 60 cents on the dollar, the size of the gap and the ways people might answer were looked at after that.

These four of the seven about their own numbers were wrong: the typical family that could clear the card would need more than its number in fewer than 5 years out of 100 (5.4), and the typical one of the 93 in fewer than 5 with the bigger bills (5.3); owners say less than 25% more than renters with the same income (26%); and time out of work goes with less than 10% more (30%).

For asking or showing, four of seven held. These didn't: for the second kind of family, being shown only "keep it all" and "move it all" is worse than no question ($5 a year, against $12); with a price that rises five amounts get as much as the split (80% and 84%); and five amounts beat the yes or no even if people take the differences as half or twice as big.

For the families' own numbers against the price, four of five held when we first scored them. By its own words one of the four is wrong, because we'd counted "already saved for it" as no plan. For new money only one of five held, and for the monthly habit two of five. For how far off people are all seven held, and they still do with the curve on every year.

For two answers side by side all five held. For what else those people wrote two of four held. These didn't: that the most common would be how hard the money is to get back once it's used (nobody says that), and that at least 10 say it makes them feel safe (9). For why they keep it, six of eight held. These didn't: in the other families the ones with their number in the bank would save new money at least 5 points more often (4), and a cushion for emergencies would be one of the first two reasons in at most 4 of the 9 replies (5). For what to ask the person who changes neither, four of six held, one of them only by a loose way of sorting the questions. These didn't: at least 6 of the 9 replies would ask about getting the money back (5), and at least 5 about running the card up again (2).

For whether a paid-off card fills up again four of seven held. These didn't: the ones who paid from savings would end the next year at least as well off as the ones who kept both (up $200 against $1,000 in the middle, though by the letter of our rule it should have been counted for the 63 who could clear the card, and for them it held); 20% to 60% of a real change would be left (126%, and too wide to say anything); and at least a third of the dollars would be back in four months (19%). For what that does to the saving three of seven held. These didn't: with the savings built back, about as many would do better paying as when the card stays paid (for the second kind it's 60% and 55%); with 40% left and no savings built back, fewer than half of the first kind would (53%); a lower limit would be best for at least half of the ones whose card comes right back (47%); and knowing which of three kinds someone is would be worth less than $20 a year ($67). For last time both held.

For whether the money would be there all seven held, and for whether paying gets the card taken away all six did. For what a changed answer is worth five of seven held. These didn't: firm answers would change sides at most half as often as the others (19% against 33%); and after a second answer on another day at least 75% of the changes would come from the talk (38%).

For the whole talk four of seven held. These didn't: on their own the assistants would do right by at least 60% (38%); the steps by at least 80% (71%); and the one line would add less than 10 points (21).

For whether the number is steady three of six held. These didn't: the two numbers would line up at 0.60 at most (0.61 for everybody); among the ones who owed and had the money, a family with 10% more cash would say more than 2.5% more (2.0%); and a yes would turn to a no for at least a quarter (29% with a month's income set aside, and 21% with nothing set aside). For the crash three of six held. These didn't: at least a third of the first kind would have less than a month's income two years later anyway (31%); paying would make that at most 10 points more (13); and fewer than 1 in 5 cards would have half the limit or less (27%). For whether the number knows what's coming all three held.

We wrote predictions before the five sets of questions to 1a, 1b and 3 too, and 21 of the 27 held by our scripts, or 22 by the rules as we wrote them. These didn't: with no number in the question, the person who'd skip meals would name at least $4,800 ($3,600); at least 3 of the ones who turn down the loan would use their savings (none mainly would, though 4 mention them after the price); the plan's terms would get the loan at least 3 more takers (none); at least 34 of the 36 would get the split's check right on the first try (32 by our script, which wants the amount alone on its line, and all 36 have the right amount); the two people in the middle would both keep less next to the card than they'd plan for (one does); and with the price named neither would plan for more than before (one does).

Nobody real has been asked. The studies are of people who lose their jobs or might, and the ones that go by spending price the next dollar after a drop of 7% to 13%. The usual gap here is 82% of a month's spending for the second kind of family, and 145% for the ones of the first kind that ever come up short. How far apart the methods are isn't how far apart families are either. With five other beliefs in place of the six rows, going by the average price loses the average one $28 to $86 a year, and the question leaves $5 to $20 of that. And if a family has a cheaper way through than cutting back, its price is lower whatever it answers, so the adviser should ask how they'd get through it first.

### Where the inputs come from

| Input | Source |
|---|---|
| How common A, B, D, E, G, H and J are; what D, E, G, H and J owe, their card rate and what they charge each month; how each person answers "always in full?", "late fee?", "savings?", "bills?" and "which was bigger?" (C, F and I mostly borrow the closest group's answers, and J borrows some of G's. D's 90% on "savings?", H's 90% on "bills?" and E's and G's 5% on "which was bigger?" are guesses, since those groups are defined by the answer) | Surveys: the 2024 National Financial Capability Study (NFCS) and the 2025 Survey of Consumer Finances (SCF). `evidence/surveys.py` works them out, and `evidence/survey_shares.csv` has the results |
| How H answered the last bill | About 10,700 clients of nonprofit credit counselors who had cards, 2013 to 2015 |
| Rates and fees | Credit union card 12.2% (Experian), savings 0.4% (FDIC), late fee $32 (CFPB, 2022), debt plan 8% and $34 a month (InCharge, one agency) |
| Splitting E, G and J | They owe, didn't miss a payment, and have no spare savings. For J, new purchases cost more interest than the old balance does, counting all of the family's cards together. The rest are E if they hardly ever pay in full and G if they sometimes do. So E stands for "minimum out of habit" and G for "it'll be gone soon", which the survey doesn't ask. Another study found that at least 9% of accounts follow the minimum payment (Keys and Wang 2019), close to E's 10% |
| How fast people leave | Estimates, based on published drop-out rates from online surveys and forms. Nobody publishes a rate per question for a card adviser. [Other answers give the same plan](#how-fast-people-leave) |
| How common C, F and I are (C's 4% is close to the 4.1% of families who say they almost always pay in full, but still owed a little and had bought more than that); the answers to "last bill?", "how did you pick?", "when?", "which card?" and "no interest deal?" | Guesses, informed by the studies in `evidence/mistakes.csv` |

Two surveys that never met agree on the big groups. In one, 43% of cardholders had no balance and no late fee; in the other, 44% of card families had no balance and no missed payment. 18% of people in the first owe while holding three months of savings (leaving out those who find it very hard to cover their bills), against the 15% above. The regulator's account data say 43% of accounts are paid in full each month.

### Are credit cards the right market?

A good market for this kind of adviser has common, costly mistakes, and the right fix depends on something only the person can tell you.

| Market | What people get wrong | Does the right fix depend on the person? |
|---|---|---|
| Credit cards | 15% of card families hold savings they don't need next to card debt, about $440 a year for the typical one | Yes. Nine people here, nine different fixes, and they turn on facts people get wrong about themselves |
| Health plans | At one large firm, 61% picked a plan that cost more whatever happened, $372 a year on average | Often not. A plan that is always worse is wrong for everyone, so one tip works |
| Mortgages | Half of borrowers seriously consider only one lender. A high rate against a low one for the same person is worth about $6,250 up front | Mostly not. "Get more quotes" fits everyone |
| Student loans | After a phone call, sending a form already filled in raised sign-ups for income-based plans by 34 points | Yes, but the rules changed in July 2026 |

Health plans have the cleanest mistakes. Credit cards have the ones that questions are for.

### What this doesn't show

- Each person has one main mistake. The table above tries two, but nobody has counted how often mistakes come together.
- People are assumed to follow the advice, except in the 1,000 random settings, where they follow 30% to 100% of it.
- E is assumed not to be approved for a lower rate. If they were, moving the balance would be E's best advice, by a little.
- Someone who moves a balance is assumed to put new purchases on a card they pay in full. If they can't move it, the advice is to ask the card company for a lower rate, and the model gives no credit for that.
- D, E, G and J are assumed to pay for what they buy each month, on top of what goes to the old balance.
- D, E, H and J lose more than the typical real family like them. The right advice saves D $918 a year, against $666 for the median family. For E it's $424 against $297, for H $308 against $185, and for J $312 against $208. G is close, $413 against $386.
- D, E, G and J are assumed to have another way to pay for new things. In the survey, 90% of families like J have a second bank card or a month of purchases in the bank. Nobody has tested whether people would follow the extra sentence.
- H's loss counts only interest and fees, not the damage of falling behind.
- The NFCS is an online panel, and its yes answers run high: 13% report over-limit fees, which banks have nearly stopped charging.

## Part 1: which card fits this person?

The first version recommends a card instead of a fix. Some people will answer 5 questions and some will answer 8, and the adviser doesn't know which kind of person it's talking to.

### The loss matrix

Yearly cost of a card = interest + fee − rewards. Each cell is that cost minus the cost of the customer's best card.

| Customer | Share | Low rate | Flat 2% back | 3% on food | Travel ($95 fee) |
|---|---:|---:|---:|---:|---:|
| A. $500 a month, pays in full | 20% | $120 | best | $36 | $119 |
| B. $2,000 a month, pays in full | 20% | $480 | best | $144 | $191 |
| C. $2,000 a month, mostly food, pays in full | 7% | $504 | $24 | best | $208 |
| D. $5,000 a month, lots of travel, pays in full | 8% | $1,345 | $145 | $505 | best |
| E. $2,000 a month, short a few months a year | 15% | $430 | best | $144 | $191 |
| F. $1,000 a month, a $2,500 balance a few months a year | 8% | $178 | best | $72 | $143 |
| G. $500 a month, carries $3,100 all year | 15% | best | $190 | $226 | $309 |
| H. $1,500 a month, carries $8,000 all year | 7% | best | $440 | $548 | $607 |

The eight customer types are made up. Their shares, balances and spending follow U.S. data:

- 55% of cardholders never carried a balance in the past year, 23% did once or some of the time, and 22% most or all of the time (SHED 2025).
- Families with card debt owe a median $3,100 and a mean $8,000 (SCF 2025). Types G and H use those two numbers.
- About 10% of card spending is travel and 20% is groceries and dining (CFPB). The shares above average $1,600 a month in spending, against about $1,440 per cardholder.

Card terms, December 2026:

- Interest is 22% on the rewards cards, the Federal Reserve's rate for card accounts charged interest (22.36%, Q3 2026). It's 12% on the low-rate card, the average for credit union cards without rewards (12.22%).
- Rewards follow the published terms of typical cards of each kind. Travel points are worth 1 cent each, the value in issuers' own terms. The travel card's 5% on travel assumes trips are booked through its own travel site.

### The adviser

- It starts out believing each type is as common as its share, with a 50% chance the person will answer 5 questions and a 50% chance they'll answer 8.
- It can ask 12 questions. 6 are direct (paying in full, months with a balance, balance size, spending, groceries and dining, travel). 1 is broad ("Which of these sounds most like you?"). 2 are weak hints, and 3 say nothing about which card fits. There's also one about patience: "Do you have a few minutes for questions, or do you want a quick answer?"
- People answer spending questions correctly 85% of the time. Answers about debt lean low. Checked against credit records, people put their card balance in the right range 59% of the time, too low 26% and too high 16% (Akana and Lee 2025). The model uses 15% for too high, so the three add up to 100%. It also assumes 1 in 4 people who carry a balance say they pay in full every month.
- It plans by backward induction over every possible sequence of answers.

### Results

Expected loss in dollars a year per customer:

| How the adviser picks questions | Person answers 5 | Person answers 8 | Average |
|---|---:|---:|---:|
| Ask nothing, same card for everyone | $72.58 | $72.58 | $72.58 |
| Random order, all 12 questions | $44.20 | $32.06 | $38.13 |
| Random order, the 9 useful questions | $36.41 | $25.49 | $30.95 |
| Picks the best next question, one step at a time | $23.73 to $24.92 | $23.42 to $24.22 | $23.58 to $24.56 |
| Best plan for people who answer 8 | $23.66 to $71.93 | $23.42 | $23.54 to $47.68 |
| Best plan for the 50/50 chance of 5 or 8 | $23.66 | $23.42 | $23.54 |
| Same, and may ask "do you have a few minutes?" | $23.66 | $23.42 | $23.54 |
| Knows each person's patience (best case) | $23.66 | $23.42 | $23.54 |

Where a row shows a range, several questions were equally good at some point, and the range covers every way of choosing among them.

- Planning for the 50/50 chance does as well as knowing each person's patience in advance.
- Asking about patience never helps here. At every point before question 5, it was never better than the best card question. The adviser learns a person's patience for free when they keep answering after question 5, and the best first questions are the same for both kinds of people.
- Many plans are equally good for people who answer 8, but they ask different things first. For people who stop at 5, they lose anywhere from $23.66 to $71.93.
- The best plan opens by asking about spending. That question is worth nothing on its own, but it sets up the questions after it. Asked alone, the best questions are about debt: how many months the person carried a balance, or how big it gets ($40.50 each).
- People who carry $8,000 all year lose the most: $174 a year even after 8 questions. They understate their debt and look like the more common people who are only short a few months.

Share of people who end up with their best card:

| How the adviser picks questions | Person answers 5 | Person answers 8 | Average |
|---|---:|---:|---:|
| Ask nothing, same card for everyone | 63.0% | 63.0% | 63.0% |
| Random order, all 12 questions | 76.3% | 82.7% | 79.5% |
| Random order, the 9 useful questions | 80.3% | 86.9% | 83.6% |
| Best plan for the 50/50 chance of 5 or 8 | 88.3% | 88.6% | 88.5% |
| Knows each person's patience (best case) | 88.3% | 88.6% | 88.5% |

- The plan gets the best card to 88.5% of people. Random order over the same 9 questions gets 83.6%, and giving everyone the flat 2% card gets 63%.
- Most of the plan's edge is for people who stop at 5: 88.3% against 80.3%, or $23.66 against $36.41 a year. For people who answer 8 it's 88.6% against 86.9%. Planning matters most when there are few turns.

### Question paths

`paths.py` makes 1,000 people from the model. Each has a customer type, drawn by its share, a patience (5 or 8 answers, 50/50), and one answer to every question, drawn from the answer chances for their type. It asks them two ways: in a random order from the 9 useful questions, and with the adviser's plan, which picks from the same 9. Both ways meet the same people giving the same answers, so only the questions asked, and their order, differ.

- `paths/people.csv` has one row per person and way of asking: type, patience, questions answered, the card recommended, their best card, whether the two match (`right`), and the loss in dollars a year.
- `paths/questions.csv` has one row per question asked, in order: the question, the answer, the adviser's belief that the person will answer 8 when it asked (`p_answers_8`), and the card it would recommend if the person stopped right after that answer, with the loss it expects from that card.

Question keys: `full` pays in full every month, `months` months with a balance, `size` how big the balance gets, `spend` monthly spending, `food` mostly groceries and dining, `travel` travels often, `broad` "Which of these sounds most like you?", `points` points or cash back, `savings` savings for a surprise bill.

The plan asks about spending first for everyone, then about months with a balance (865 of the 1,000) or the broad question (135).

1,000 people is a small sample, and a few people with big balances lose a lot when they get the wrong card, so averages over these files are noisy. In this sample the plan's loss is $26.43 ± $2.88 a year (exact: $23.54) and random order's is $28.25 ± $2.82 (exact: $30.95). Person by person, random order costs $1.82 ± $2.27 more, against an exact $7.41. That's 2.5 standard errors low, an unlucky draw rather than a bug: with 100,000 people the same code gives $7.28 ± $0.24 and $7.46 ± $0.25 (see `NOTES.md`). For the size of the gap, use the exact numbers above.

## Files

- `mistakes.py` has the people, the advice, and the table of losses.
- `talk.py` is the adviser that finds the mistake.
- `correct.py` is the whole algorithm: it also asks if the person agrees that it's a mistake.
- `evidence/` has the 21 mistakes with sources, the 34 lists, the survey results, the language models' ratings and guesses, and the scripts that made them. `evidence/assistants/` has every chat from Part 3, with its grades and the exact instructions, and the sixty families' fact sheets.
- `matrix.py`, `adviser.py` and `paths.py` are the first version: the loss matrix for cards, its adviser, and 1,000 saved question paths.
- `experiments/` has follow-up experiments. For Part 3: `assistants.py` scores the chats, `real_families.py` builds the adviser from the survey, `in_words.py` writes its questions out for an assistant, `both_ways.py` tries saying what to do for each answer, `believing.py` counts again for people who don't act right away, `convincing.py` has an adviser that reads from a script, `agent.py` scores the personal agent, `coholders.py` counts what 107 real people said, `safety.py` works out what their cash protects them from, `cushion_advice.py` scores what the assistants tell those families, `when_short.py` counts what adults told the Fed they'd do about an emergency, `one_rule.py` tries one rule for how much to leave in the bank, `two_questions.py` counts which question should come first after it, `what_happened.py` tries it on families from before the crash (`evidence/crash_families.csv`, `evidence/ordinary_years.csv` and `evidence/assistants/crash_advice.csv`), `short_prices.py` sets the assistants' price for each of those answers beside the families (`evidence/ai_prices.csv` has every reply), `in_dollars.py` gives what each family loses in dollars, `example_figure.py` asks the same question with another example and with none (`evidence/ai_prices_example.csv` has every reply), `two_gaps.py` asks about a small gap and a big one side by side (`evidence/ai_prices_two_gaps.csv` has every reply), `one_question.py` works out what one yes or no about coming up short is worth, `two_wordings.py` asks it in three wordings (`evidence/ai_wordings.csv` has every reply), `words_or_terms.py` goes from the loan to the plan in three steps (`evidence/ai_terms.csv`), `name_the_price.py` names the plan's price (`evidence/ai_price_named.csv`), `on_the_card.py` puts the money on the card they already owe on (`evidence/ai_card.csv`), `how_much.py` asks for a split in place of a yes or no (`evidence/ai_split.csv`), `spoken_for.py` lets families use the part of a month's income that isn't for bills, `how_sure.py` sets what families say they need against the made-up years and tries bigger bills, `show_them.py` compares asking a family with showing it each choice, `how_far_off.py` does that again with errors measured for other people, `number_or_price.py` sets each family's own number beside the price of a dollar short, `fills_up_again.py` lets a card that was paid off fill up again, `new_money.py` counts what the same families would do with an extra month's income, `ask_why.py` asks the assistants why and checks their reasons against the survey (`evidence/ai_reasons.csv` has every reason, and `evidence/reasons.csv` the families' answers), `two_answers.py` puts real people's reasons beside the least they say they need, `crash_years.py` asks the made-up years what the crash of 2008 answers, `no_card.py` takes the card away for people who can't count on one, `changed_answer.py` works out what one changed answer is worth, `savings_talk.py` scores the whole talk against today's assistants (`evidence/assistants/savings_talks.csv` has every message), `what_is_missing.py` asks what to ask someone who changes neither (`evidence/ai_missing.csv` has every question), and `follow_through.py` and `would_you.py` test what happens when people don't do it.
- `NOTES.md` has the working notes.

## Run it

Python 3.10 or newer. The main scripts need no packages.

```
python mistakes.py
python talk.py
python talk.py talks
python matrix.py
python adviser.py
python paths.py
```

`talk.py` takes about two minutes and `adviser.py` about 20 seconds. `talk.py` and `adviser.py` compute every result exactly, with no simulation. The cash model in `experiments/safety.py` is a simulation of made-up years. `experiments/what_if.py` and everything in Part 3 need numpy, `evidence/chart.py` needs matplotlib and numpy, and `evidence/surveys.py`, `evidence/families.py`, `evidence/reasons.py`, `evidence/five_copies.py`, `evidence/comeback.py`, `evidence/asked_twice.py`, `evidence/if_they_asked.py`, `evidence/on_its_own.py` and `evidence/cut_off.py` need pandas and the survey files. `python correct.py` takes about a minute, and `python experiments/coholders.py` and `two_answers.py` a few seconds. `python experiments/safety.py` takes a minute or two and `python experiments/cushion_advice.py` three or four, and both need numpy, `python experiments/when_short.py` takes a second, `python experiments/short_prices.py` about seven minutes, `python experiments/one_question.py` about a minute and a half, `python experiments/how_much.py` about two minutes, `python experiments/spoken_for.py` and `how_sure.py` about a minute each, `python experiments/show_them.py` about two and a half and `how_far_off.py` about two, `python experiments/number_or_price.py` and `no_card.py` about 20 seconds each, `python experiments/one_rule.py` about three minutes, `python experiments/what_happened.py` a few seconds, `python experiments/two_questions.py` about 20, `python experiments/fills_up_again.py` about 40, `python experiments/new_money.py`, `savings_talk.py`, `changed_answer.py`, `name_the_price.py`, `on_the_card.py`, `crash_years.py` and `ask_why.py` a few seconds each, and `python experiments/example_figure.py`, `two_gaps.py` and `in_dollars.py` about ten seconds each. Part 3's tables come from `python experiments/assistants.py` and `convincing.py` (seconds), `real_families.py`, `follow_through.py`, `both_ways.py`, `believing.py` and `would_you.py` (up to three minutes each). They score the saved chats, so no model has to run again.

To run the checks (a few minutes):

```
python -m unittest discover tests
```

They get most results a second way: the cost table worked out again with separate formulas, brute force over every combination of answers, every possible plan for a small set of questions, a second planner written with numpy, simulated people, and the saved talks replayed one answer at a time.

## Sources

Real people's answers:

- Unexpected costs: Federal Reserve, [Survey of Household Economics and Decisionmaking 2025](https://www.federalreserve.gov/consumerscommunities/shed.htm), public data. `evidence/shocks.csv` has how many adults reported each mix of costs, and `evidence/when_short.csv` has how they'd pay for a $400 emergency and what they did when a bill was hard to pay.
- How costs get paid: Federal Reserve Bank of Atlanta, [Survey and Diary of Consumer Payment Choice](https://www.atlantafed.org/banking-and-payments/consumer-payments/survey-and-diary-of-consumer-payment-choice), 2022 to 2025, public data. `evidence/can_go_on_card.csv` has the counts.
- Losing a card: Fulford, [How important is variability in consumer credit limits?](https://www.bostonfed.org/publications/research-department-working-paper/2014/how-important-is-variability-in-consumer-credit-limits.aspx), Journal of Monetary Economics, 2015. Druedahl and Jorgensen, [Precautionary borrowing and the credit card debt puzzle](https://econometricsociety.org/publications/quantitative-economics/2018/07/01/Precautionary-borrowing-and-the-credit-card-debt-puzzle), Quantitative Economics, 2018, for the 2.63% a quarter and the four times when out of work.
- Being out of work: Ganong and Noel, [Consumer Spending during Unemployment: Positive and Normative Implications](https://www.aeaweb.org/articles?id=10.1257/aer.20170537), American Economic Review, 2019.
- Cutting back: Hendren, [Knowledge of Future Job Loss and Implications for Unemployment Insurance](https://economics.mit.edu/sites/default/files/2023-07/aer.20151655%20insurance.pdf), American Economic Review, 2017. Landais and Spinnewijn, [The Value of Unemployment Insurance](https://personal.lse.ac.uk/SPINNEWI/valueUI.pdf), Review of Economic Studies, 2021, read in the authors' version of July 2020. How much worse each further cut is: Long Term Care Insurance, Annuities, and the Under-Insurance Puzzle, a working paper, Table 7.
- Payday loans: Pew Charitable Trusts, [Payday Lending in America](https://www.pew.org/en/about/news-room/press-releases/2013/02/01/pew-survey-payday-loans-fail-to-work-as-advertised), 2012 and 2013.
- Cash advances: CFPB, [Credit card cash advance fees spike after legalization of sports gambling](https://www.consumerfinance.gov/data-research/research-reports/data-spotlight-credit-card-cash-advance-fees-spike-after-legalization-of-sports-gambling/), 2024, for the 5% fee and the 30% rate.
- Costs that need cash: Telyukova, Household Need for Liquidity and the Credit Card Debt Puzzle, Review of Economic Studies, 2013. That's where the idea comes from. How often each kind of cost can go on a card is counted from the payment diary.
- Surprise bills in dollars, and what people expect: Fulford and Low, [Expense shocks matter](https://conference.nber.org/conf_papers/f240454.pdf), read in the draft of July 2026, Tables 1 and A-1. The survey is the CFPB's Making Ends Meet.
- Needing $2,000 in the next month, whether the debt comes back in four, what people get when they ask for a card, who has one closed, and how often an answer changes by itself: Survey of Consumer Expectations, © 2013-26 Federal Reserve Bank of New York (FRBNY). The SCE data are available without charge at [www.newyorkfed.org](https://www.newyorkfed.org/microeconomics/sce/credit-access) and may be used subject to license terms posted there. FRBNY disclaims any responsibility for this analysis and interpretation of Survey of Consumer Expectations data. We counted the answers from 2023 to 2025 with `evidence/next_month.py`, and the people who answered three times with `evidence/comeback.py`. What they'd do with more income is from its [Household Spending Survey](https://www.newyorkfed.org/microeconomics/sce/household-spending), 2015 to 2024, and the rest is from its Credit Access Survey.
- Whether the debt comes back: U.S. Census Bureau, [Survey of Income and Program Participation](https://www.census.gov/programs-surveys/sipp/data/datasets.html), the files from 2018 to 2025, public data. `evidence/ordinary_years.csv` has what the savings rule would have done there (`evidence/two_years_later.py`), with [consumer prices](https://www.minneapolisfed.org/about-us/monetary-policy/inflation-calculator/consumer-price-index-1913-) from the Minneapolis Fed. `evidence/comeback.csv` has the counts. The faster rate is from Fulford and Schuh, [Consumer revolving credit and debt over the life cycle and business cycle](https://conference.nber.org/conf_papers/f88648/f88648.pdf), in the version of March 2016.
- The number people say they need, asked twice, and the crash: Federal Reserve, [Survey of Consumer Finances, 2007 to 2009 panel](https://www.federalreserve.gov/econres/scf_2009p.htm), public data. `evidence/crash_families.csv` has the families who owed and had savings (`evidence/two_years_later.py`). `evidence/asked_twice.csv` has the figures.
- How people weigh chances: Tversky and Kahneman, Advances in Prospect Theory, Journal of Risk and Uncertainty, 1992. We have its two figures from [a tutorial](https://cttir.github.io/equilibria/tutorials/behavioral-economics/prospect-theory-kahneman-tversky/) and haven't read the paper.
- How far off answers to a split are: "Long Term Care Insurance, Annuities, and the Under-Insurance Puzzle", read in a draft of January 2015.
- The same question twice in one sitting: Jenke and King, [Who's to Blame for Survey Instability](https://gking.harvard.edu/files/whos-to-blame-for-survey-instability-respondents-with-nonexistent-preferences-or-2.pdf), July 2026.
- Showing people two answers that clash: Nielsen and Rehbeck, [When Choices Are Mistakes](https://par.nsf.gov/servlets/purl/10338692), American Economic Review, 2022.
- Batista and Sussman, [ResearchBox 4418, Co-Holding Descriptive Survey](https://researchbox.org/4418), CC BY 4.0. We use the amounts and our own labels of what people wrote.
- Advice for Mr. Green: Middlewood, Ratcliffe and Guillory, [Balancing savings and debt](https://files.consumerfinance.gov/f/documents/cfpb_balancing-savings-and-debt_report_2021-01.pdf), CFPB, 2021. The people were recruited online and don't stand for the whole country.

Part 3:

- The families: Federal Reserve, [Survey of Consumer Finances 2025](https://www.federalreserve.gov/econres/scfindex.htm), public data. Each fact sheet uses one family's answers. The survey doesn't ask what they pay each month or whether they'd be approved for a card, so `evidence/families.py` has rules for those.
- Who gets a card: Survey of Consumer Expectations, ©2013-2020 Federal Reserve Bank of New York. The data are free at [newyorkfed.org/microeconomics/sce](https://www.newyorkfed.org/microeconomics/sce), under the terms posted there. We worked out the shares from the SCE Credit Access Survey, 2022 to 2025, and the New York Fed isn't responsible for this analysis.
- Who finishes a debt plan: Dobbie and Song, [Targeted Debt Relief and the Origins of Financial Distress](https://www.povertyactionlab.org/sites/default/files/publications/5357%20Targeted%20Debt%20Relief%20and%20the%20Origins%20of%20Financial%20Distress-%20Experimental%20Evidence%20from%20Distressed%20Credit%20Card%20Borrowers.pdf), 2017.
- A form that comes filled in: Mueller and Yannelis, [Increasing Enrollment in Income-Driven Student Loan Repayment Plans](https://doi.org/10.1111/jofi.13088), Journal of Finance, 2022.
- Automatic payments on new cards: Adams and others, [The semblance of success in nudging consumers to pay down credit card debt](https://www.fca.org.uk/publication/occasional-papers/occasional-paper-45.pdf), Financial Conduct Authority, 2018.
- Wrong advice from a chat: Hildebrand and Bergner, [AI-Driven Sales Automation: Using Chatbots to Boost Sales](https://www.nim.org/fileadmin/PUBLIC/12_NIM_MIR_Issues/MIR_KI_und_die_AEra_des_automatisierten_Marketings/MIR_KI_und_die_AEra_des_automatisierten_Marketings_EN/hildebrand_bergner_ai_vol_11_no_2_eng.pdf), NIM Marketing Intelligence Review, 2019. The 64 people: [Are Generative AI Agents Effective Personalized Financial Advisors?](https://arxiv.org/abs/2504.05862), 2025.
- The three-year amount on statements: CFPB, [The Consumer Credit Card Market, 2019](https://files.consumerfinance.gov/f/documents/cfpb_consumer-credit-card-market-report_2019.pdf), which cites Agarwal and others, Regulating Consumer Financial Products: Evidence from Credit Cards, Quarterly Journal of Economics, 2015.

Part 2:

- FINRA Investor Education Foundation, [2024 National Financial Capability Study](https://www.finrafoundation.org/data-and-downloads), State-by-State data. The Foundation owns the data, collected June to October 2024. Used here only as weighted shares of cardholders, grouped by `evidence/surveys.py`. The data file itself isn't in this repo.
- Federal Reserve, [Survey of Consumer Finances 2025](https://www.federalreserve.gov/econres/scfindex.htm), public data, and [Survey of Household Economics and Decisionmaking 2025](https://www.federalreserve.gov/consumerscommunities/shed_data.htm), public data.
- CFPB, [The Consumer Credit Card Market, 2025](https://files.consumerfinance.gov/f/documents/cfpb_consumer-credit-card-market-report_2025.pdf) and [2023](https://files.consumerfinance.gov/f/documents/cfpb_consumer-credit-card-market-report_2023.pdf): late fees ($17.0 billion in 2024), back interest on "no interest" deals ($3.8 billion in 2024), cash advance fees ($0.8 billion in 2024), lost rewards (about $0.5 billion a year, 2023 report).
- Keys and Wang, [Minimum Payments and Debt Paydown in Consumer Credit Cards](https://econpapers.repec.org/RePEc:eee:jfinec:v:131:y:2019:i:3:p:528-548), Journal of Financial Economics, 2019. The chart's $3.7 billion is the middle of the 2016 working paper's $2.7 to $4.7 billion, for 2013. A [December 2026 field experiment](https://bguttmankenney.github.io/Public/Targeting.pdf) doubts that the minimum "anchors" people.
- Buying on a card you owe on: Adams and Bord, [Revolvers versus Transactors](https://www.federalreserve.gov/econres/notes/feds-notes/the-effects-of-the-covid-19-shutdown-on-the-consumer-credit-card-market-revolvers-versus-transactors-20201021.html), Federal Reserve, 2020 (13% paid off and 11% charged back each month, and the share of purchases). Total purchases and the 20% rate in 2024 are from the CFPB's 2025 report. Grodzicki and Koulayev, [Sustained Credit Card Borrowing](https://doi.org/10.1111/joca.12360), Journal of Consumer Affairs, 2021, find the same thing in 7.8 million accounts: the typical debt stays about the same size until its last few months.
- Batista, Mao, Sussman, Mahoney and Min, [Disclosing the costs of co-holding](https://academic.oup.com/pnasnexus/article/doi/10.1093/pnasnexus/pgag256/8744055), PNAS Nexus, 2026: the Australian bank trial.
- National Foundation for Credit Counseling, [Sharpen Your Financial Focus evaluation](https://www.nfcc.org/wp-content/uploads/2019/04/134236_NFCC_WEB.pdf): the last-bill question and its answers. [2026 impact report](https://www.nfcc.org/wp-content/uploads/2026/12/NFCC_2026ImpactReport.pdf): people who started a debt plan.
- Debt plan terms: [Cambridge Credit Counseling](https://www.cambridge-credit.org/) (rates cut to 7% on average) and [InCharge](https://www.incharge.org/debt-relief/debt-management/) (8.4%, $34 a month). These are the agencies' own numbers.
- Savings rate: FDIC, [national rates](https://www.fdic.gov/national-rates-and-rate-caps), 0.43% in December 2026. Interest-free period: CFPB, [What is a grace period?](https://www.consumerfinance.gov/ask-cfpb/what-is-a-grace-period-for-a-credit-card-en-47/)
- Credit scores: CFPB, [How do I get and keep a good credit score?](https://www.consumerfinance.gov/ask-cfpb/how-do-i-get-and-keep-a-good-credit-score-en-318/), reviewed October 29, 2026.
- Paperless statements: CFPB, [The Consumer Credit Card Market, 2015](https://files.consumerfinance.gov/f/201512_cfpb_report-the-consumer-credit-card-market.pdf), page 133.
- What people get right about their own debt: Akana and Lee, [discussion paper](https://www.philadelphiafed.org/-/media/frbp/assets/consumer-finance/discussion-papers/dp25-01.pdf), Federal Reserve Bank of Philadelphia, 2025.
- What tools ask: [Chase Card Finder](https://creditcards.chase.com/card-finder), [Capital One pre-approval](https://www.capitalone.com/learn-grow/money-management/capital-one-preapproval/) and [Bankrate CardMatch](https://www.bankrate.com/credit-cards/advice/what-is-cardmatch). Chat assistants: [Navigating Rifts in Human-LLM Grounding](https://arxiv.org/abs/2503.13975), 2025, and [FinInteract](https://arxiv.org/abs/2609.24002), 2026.
- Leaving questionnaires: SurveyMonkey's [completion rates](https://www.surveymonkey.com/curiosity/tips-increasing-survey-completion-rates/), Zuko's [form fields](https://www.zuko.io/blog/which-form-fields-cause-the-biggest-ux-problems), and [Markstedt's](https://gup.ub.gu.se/file/171320) study of 52,551 people.
- Leaving a chat, and skipping private questions: Fan and others, [Utilization of Self-Diagnosis Health Chatbots in Real-World Settings](https://www.jmir.org/2021/1/e19928), Journal of Medical Internet Research, 2021. Joinson and others, [Measuring Self-Disclosure Online](https://iscience.uni-konstanz.de/wp-content/uploads/2010/04/ulf12.pdf), Computers in Human Behavior, 2008.
- How often people are paid: Bureau of Labor Statistics, [Length of pay periods in the Current Employment Statistics survey](https://www.bls.gov/ces/publications/length-pay-period.htm), February 2023. It counts private workplaces and not workers.
- Average wage: Bureau of Labor Statistics, [Employment Situation](https://www.bls.gov/news.release/empsit.nr0.htm), November 2026 ($38.10 an hour).
- Other markets: Bhargava, Loewenstein and Sydnor, [Choose to Lose](https://www.cmu.edu/dietrich/sds/docs/bhargava/BLS%20QJE%202017_Published.pdf), 2017; Bhutta, Fuster and Hizmo, [Paying Too Much?](https://www.philadelphiafed.org/-/media/FRBP/Assets/working-papers/2024/wp24-11.pdf), 2024; Mueller and Yannelis, [Increasing Enrollment in Income-Driven Student Loan Repayment Plans](https://doi.org/10.1111/jofi.13088), 2022.
- Every other number: the links in `evidence/mistakes.csv`.

Part 1:

- Federal Reserve, [G.19 Consumer Credit](https://www.federalreserve.gov/releases/g19/current/default.htm): interest rate on card accounts charged interest.
- Experian, [credit card interest rates](https://www.experian.com/blogs/ask-experian/research/current-credit-card-interest-rate/) (Curinos data): average rates by issuer type.
- Federal Reserve, [Economic Well-Being of U.S. Households in 2025](https://www.federalreserve.gov/publications/files/2025-supplement-economic-well-being-us-households-202605.pdf) (SHED), question C4A.
- Federal Reserve, [Survey of Consumer Finances 2025](https://www.federalreserve.gov/publications/files/scf26.pdf).
- CFPB, [The Consumer Credit Card Market (2025)](https://www.consumerfinance.gov/data-research/research-reports/the-consumer-credit-card-market-2025/).
- Akana and Lee, [How Well Do Survey Self-Reports Align with Administrative Data?](https://doi.org/10.21799/frbp.dp.2025.01), Federal Reserve Bank of Philadelphia, 2025.
- Zinman, [Where Is the Missing Credit Card Debt?](https://doi.org/10.1111/j.1475-4991.2009.00321.x), Review of Income and Wealth, 2009.
- Federal Reserve Bulletin, [Survey of Consumer Finances 2007](https://www.federalreserve.gov/pubs/bulletin/2009/articles/scf/default.htm).

This is a work in progress.
