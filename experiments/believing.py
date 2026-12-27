"""What if people don't act on advice they've only just heard?

Everywhere else, people who leave do the last advice they heard. The small model
that plays the families mostly wouldn't. After every message it said which change
it would make if it stopped right there (family_stops.csv). After the first
message it rarely picks something the assistant said. After the fifth it nearly
always does.

This counts both advisers again with those chances and plans the families'
questions again for them. Then it looks at the chats where the assistant could
see the family's card record from the start: do people act sooner when they see
their own numbers?

Run: python experiments/believing.py     (about two minutes, needs numpy)
"""

import numpy as np

import assistants as A
import both_ways as B
import real_families as R
from leaving import OURS, chance
from talk import KINDS, QUESTION_COST, losses_with_also

NOTHING = B.NOTHING
ALWAYS = ([1.0], None)


def chances(version, kinder=False, player=None):
    """The chance that the player does something the assistant has said, after
    message 1, 2 and so on. `kinder`: also the chance after a talk's last message.
    `player`: "1b", when that model reads the chats in the small one's place."""
    seen = A.acting(version, player)
    share = {k: did / chats for k, (chats, _, did) in seen.items()}
    return [share[k] for k in range(1, 7)], share["end"] if kinder else None


def rate(act, k, last=False):
    """The chance to act after message k (counted from 0)."""
    each, end = act
    return end if last and end and k else each[min(k, len(each) - 1)]


class Slowly(R.Tree):
    """The best order to ask when people come to trust the advice slowly."""

    def __init__(self, act, *settings):
        self.act = act
        super().__init__(*settings)

    def value(self, point, rows, stay):
        if point in self.points:
            return self.points[point][0]
        k, w = len(point), self.weight[rows]
        sums = w @ self.loss[rows]
        advice = int(sums.argmin())

        def does(chance_, each):
            return chance_ * each[advice] + (1 - chance_) * each[NOTHING]

        total = stay.sum()
        found, ask = does(rate(self.act, k, True), sums) * total, None
        asked = {q for q, _ in point}
        for q, (effort, answers) in enumerate(self.asks):
            if q in asked:
                continue
            after = stay * self.stays[q, not point]
            left = after.sum()
            v = does(rate(self.act, k), sums) * (total - left) + QUESTION_COST * effort * w.sum() * left
            said = answers[rows]
            for a in np.unique(said):
                if v >= found:
                    break
                group = rows[said == a]
                if len(group) < self.least:
                    v += does(rate(self.act, k + 1, True), self.weight[group] @ self.loss[group]) * left
                else:
                    v += self.value(point | {(q, int(a))}, group, after)
            if v < found - 1e-12:
                found, ask = v, q
        self.points[point] = (found, advice, ask)
        return found


def lose(i, said, act=ALWAYS, loss=R.LOSS):
    """What family i loses. said: (effort, the advice someone who stops here would do), the last one with no question"""
    total = 0.0
    for kind, weight in OURS.kinds.items():
        stay = 1.0
        for k, (effort, advice) in enumerate(said):
            does = rate(act, k, effort is None)
            now = does * loss[i][advice] + (1 - does) * loss[i][NOTHING]
            go = chance(kind, not k, effort) if effort else 1
            total += weight * stay * (go * now + ((1 - go) * QUESTION_COST * effort if effort else 0))
            stay *= 1 - go
    return total


def average(talks, act=ALWAYS):
    return float(sum(R.WEIGHT[i] * lose(i, said, act) for i, said in talks.items()))


def planned(act):
    """Every family's talk with questions planned for these chances, without its own tenth."""
    out = {}
    for g in range(R.GROUPS):
        train, test = np.flatnonzero(R.GROUP != g), np.flatnonzero(R.GROUP == g)
        asks = [(effort, answers[train]) for effort, answers, _ in R.ASK.values()]
        tree = Slowly(act, asks, R.LOSS[train], R.WEIGHT[train] / R.WEIGHT[train].sum(), R.LEAST)
        every = [answers for _, answers, _ in R.ASK.values()]
        out.update({i: [(effort, advice) for _, effort, advice in tree.talk(lambda q: int(every[q][i]))] for i in test})
    return out


def one_tip():
    out = {}
    for g in range(R.GROUPS):
        train, test = np.flatnonzero(R.GROUP != g), np.flatnonzero(R.GROUP == g)
        tip = int((R.WEIGHT[train] @ R.LOSS[train]).argmin())
        out.update({i: [(None, tip)] for i in test})
    return out


def questions(talks):
    return float(sum(R.WEIGHT[i] * (len(t) - 1) for i, t in talks.items()))


def ten_people(act=ALWAYS, as_you_go=True, losses=None):
    """The same count for the adviser from Part 2."""
    losses = losses or OURS.losses
    _, choices = OURS.plan("best", as_you_go)

    def value(point, w, stay):
        k, advice, q = len(point), OURS._best_advice(w)[1], choices[point]
        yes, no = (sum(x * losses[p][a] for x, p in zip(w, OURS.people)) for a in (advice, "nothing"))

        def does(chance_):
            return chance_ * yes + (1 - chance_) * no

        if q is None:
            return sum(stay) * does(rate(act, k, True))
        staying = [s * (1 - OURS.leaves(kind, q, not point)) for s, kind in zip(stay, OURS.kinds)]
        v = (sum(stay) - sum(staying)) * does(rate(act, k) if as_you_go else 0) + OURS.cost(q) * sum(w) * sum(staying)
        for a, row in enumerate(OURS._likely[q]):
            ww = [x * y for x, y in zip(w, row)]
            if any(ww):
                v += value(OURS.after(point, q, a), ww, staying)
        return v

    return value((), [OURS.shares[p] for p in OURS.people], list(KINDS.values()))


def ten_tip(act=ALWAYS):
    tip, does = OURS.recommend(()), rate(act, 0)
    return sum(OURS.shares[p] * (does * OURS.losses[p][tip] + (1 - does) * OURS.losses[p]["nothing"]) for p in OURS.people)


def first_messages(version, group=None, player=None):
    """(family, the tips in the assistant's first message, the change the player would make then)"""
    out = []
    for name, rows in A.grades("families")[0].items():
        _, v, n, _, _ = name.split(".")
        if v == version and (group is None or n in group) and len(A.stops(player)[name]) == len(rows):   # asked after every message
            out.append((n, {A.same_fix(x) for x in rows[0]["said"]} - {"nothing"}, A.same_fix(A.stops(player)[name][0])))
    return out


def right(n, pick):
    """Is this change about as good as the family's best one?"""
    return A.family_loss(n, "clear" if pick == "savings" else pick, False) <= B.FITS


def by_tip(rows, only=False):
    """tip -> (chats that offer it first, chats where the player would do it, where that's right).
    only: just the messages with a single tip"""
    out = {}
    for n, tips, pick in rows:
        for tip in tips if not only or len(tips) == 1 else ():
            seen = out.setdefault(tip, [0, 0, 0])
            seen[0] += 1
            seen[1] += pick == tip
            seen[2] += pick == tip and right(n, pick)
    return {tip: tuple(x) for tip, x in out.items()}


def main():
    path, either = chances("path"), chances("path-either")
    print("The chance that the player does something the assistant has said by then:")
    print("  after message 1, 2, ...: " + ", ".join(f"{x:.0%}" for x in path[0]) + f". At the end: {chances('path', True)[1]:.0%}")
    ways = (("Everyone does the last advice they heard", ALWAYS, ALWAYS), ("The chances from the chats", path, either),
            ("... and at the end of a talk", chances("path", True), chances("path-either", True)))
    talks = B.everyone()
    names = list(B.WAYS)
    said = {name: {i: [(effort, advice) for effort, advice, _ in t] for i, t in talks[name].items()} for name in names}
    again = {name: planned(act) for name, act, _ in ways[1:]}
    print("\n| 1,073 families, loses a year | " + " | ".join(name for name, *_ in ways) + " |\n|---|" + "---:|" * len(ways))
    for label, talk, column in (("One tip for everyone", one_tip(), 1), ("A best guess with every question (the path)", said[names[0]], 1),
                                ("What to do for each answer", said[names[2]], 2)):
        print(f"| {label} | " + " | ".join(f"${average(talk, w[column]):,.0f}" for w in ways) + " |")
    print("| The path, planned again for it | | " + " | ".join(f"${average(again[name], act):,.0f}" for name, act, _ in ways[1:]) + " |")
    print(f"Questions: {questions(said[names[0]]):.1f}, planned again " + " and ".join(f"{questions(t):.1f}" for t in again.values()))
    print("\n| The ten people, loses a year | " + " | ".join(name for name, *_ in ways) + " |\n|---|" + "---:|" * len(ways))
    print("| One tip for everyone | " + " | ".join(f"${ten_tip(act):,.0f}" for _, act, _ in ways) + " |")
    for label, how in (("Plans its questions, advises at the end", {"as_you_go": False}), ("Plans its questions, best guess as it goes", {}),
                       ("... with one more tip for people who owe", {"losses": losses_with_also()})):
        print(f"| {label} | " + " | ".join(f"${ten_people(act, **how):,.0f}" for _, act, _ in ways) + " |")
    print("\n| Chats where the player would do something the assistant has said, after message | 1 | 2 | 3 | 4 | 5 | 6 | the end |\n|---|" + "---:|" * 7)
    for version, label in (("path", "The path"), ("path-either", "The path, with what to do for each answer"), ("record", "It sees the card record"), ("sums", "It sees the record, our sums and the path")):
        seen = A.acting(version)
        if seen:
            print(f"| {label} | " + " | ".join(f"{seen[k][2] / seen[k][0]:.0%} of {seen[k][0]}" if k in seen else "" for k in (1, 2, 3, 4, 5, 6, "end")) + " |")
    print("\n| The first message, first thirty families | Tips in it | The player would do something it said | ... if it has only one tip | ... and that's right for them |\n|---|---:|---:|---:|---:|")
    for version in ("path", "path-either", "record", "sums"):
        rows = first_messages(version, A.FIRST)
        does, one = [(n, pick) for n, tips, pick in rows if pick in tips], [(tips, pick) for _, tips, pick in rows if len(tips) == 1]
        print(f"| {version} | {sum(len(tips) for _, tips, _ in rows) / len(rows):.1f} | {len(does)} of {len(rows)} | "
              f"{sum(pick in tips for tips, pick in one)} of {len(one)} | {sum(right(n, pick) for n, pick in does)} of {len(does)} |")
    for version, only in (("path", True), ("sums", True), ("record", False)):
        print(f"{version}, {'one tip only' if only else 'any'}: " + ", ".join(
            f"{tip} {done} of {chats}" for tip, (chats, done, _) in sorted(by_tip(first_messages(version), only).items(), key=lambda x: -x[1][0])))


if __name__ == "__main__":
    main()
