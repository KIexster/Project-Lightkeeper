"""Threads of nanites from the hands of a new character to somebody else (docs/new-characters.md, "look": "nanites"): tells the loader to whom they go (own_threads.c), which draws them.

An effect of the game that links two bodies (Scenery.link) is a flat ribbon, and begins at a hand of the body that the client has, not at those of a clip of ours."""
import asyncio
import math
import time

CHEST = 1.1  # metres from the feet: where a thread ends. Ours
MOST = 3  # as many at once as the loader draws
NANITES = "nanites"  # as the look of a rule
tied = {}  # avatar_id -> {(key, whom): (number, where, until)}
marked = {}  # avatar_id -> {whom: the same}: who keeps nanites around him after his thread
_number = 0  # of each thread
_said = 0, ""  # the last thing that was told to the loader, and its number


def tie(session, key, whom, where, seconds):
    """where: a function that gives the place of his feet. seconds: it goes by itself a little after that, whatever happens."""
    global _number
    _number = _number % 99999999 + 1
    tied.setdefault(session.avatar_id, {})[key, whom] = _number, where, time.monotonic() + seconds + 0.5


def mark(session, whom, where, seconds):
    """A burst at whom, and nanites that stay around him. where: as for tie; None as soon as he is no more."""
    global _number
    _number = _number % 99999999 + 1
    his = marked.setdefault(session.avatar_id, {})
    his.pop(whom, None)  # the last marks go first if there are too many
    his[whom] = _number, where, time.monotonic() + seconds


def untie(session, key, whom):
    tied.get(session.avatar_id, {}).pop((key, whom), None)


def now(session):
    """"h111", and for each thread a line: its number, where it ends, and 0. The same with 1 for each mark."""
    if session is None:
        return ""
    lines = []
    for kind, all_of in enumerate((tied, marked)):
        his, some = all_of.get(session.avatar_id, {}), []
        for one, (number, where, until) in list(his.items()):
            at = where()
            if time.monotonic() > until or kind and not at:
                del his[one]
            elif at and all(math.isfinite(value) for value in at):
                some.append(f"{number} {at[0]:.2f} {at[1] + CHEST:.2f} {at[2]:.2f} {kind}")
        lines += some[-MOST:] if kind else some[:MOST]
    return "\n".join([session.characters.role, *lines])


async def who_plays(was, wait=5):
    """The number of now() and now(), as soon as the number is not was, or after some seconds, as in clips.who_plays."""
    global _said
    import gate
    end = time.monotonic() + wait
    while True:
        role = await gate.who_plays(None, 0)
        there = [s for s in gate.GateUdp.here.sessions.values() if not s.over and getattr(s, "avatar", None) and s.characters.role == role] if role else []
        if (says := now(there[-1] if there else None)) != _said[1]:
            _said = _said[0] + 1, says
        if str(_said[0]) != was or time.monotonic() > end:
            return f"{_said[0]} {says}"
        await asyncio.sleep(0.03)
