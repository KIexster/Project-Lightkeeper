"""Who stands where, of all whom the client draws with the body of roster.HOST: for the bodies of bots and other players who are new characters
(loader/src/own_others.c, docs/new-characters.md). The loader sees where a body is drawn, but not whose it is."""
import asyncio
import itertools
import math
import time

import gate
import osiris
import roster

EVERY = 0.1  # seconds between two answers while there is anybody. Ours
_numbers, _count = {}, itertools.count(1)  # {entity id: a number that stays his}
_flights = []  # (number, who, character, from, to, when, seconds): the knives of bots


CLIP = 2.0  # seconds: longer than first.dat goes on after that
RELEASE = 0.2  # seconds of first.dat until the knife leaves the hand, if character.json does not say it


def thrown(bot, start, goal, takes, begins):
    """A bot throws his knife in so many seconds: the loader draws it (knife.osm), and moves him as first.dat does."""
    now = time.monotonic() + begins
    _flights[:] = [one for one in _flights if now < one[5] + max(one[6], CLIP)]
    _flights.append((next(_count), bot.avatar_id, bot.characters.role, tuple(start), tuple(goal), now, takes))


def release(role):
    return ((roster.everybody().get(role) or {}).get("parts", {}).get("first") or {}).get("release") or RELEASE


def body(role):
    return (gate.game_table("RoleData").get(role) or {}).get("charid") if role else None


def now(session):
    """A line for each: "7 h904 1.00 2.00 3.00", his number, the character and the feet. "me": the player; "none": a character of the game. Then the knives in
    the air: "k 8 h903 0.05 0.30", a number, whose, for how long already and for how long in all, and from where to where.
    And who does what first.dat is: "c 7 0.15", his number and for how long already, below 0 if it is still to come."""
    own = {*roster.everybody(), osiris.ROLE}
    host, lines = body(roster.HOST), []
    here = [(session.avatar_id, "me", session.characters.role, session.position)]
    here += [(eid, "", one.others.public.get("Role_roleID"), one.position) for eid, one in session.others.shown.items()]
    if not any(role in own for _, me, role, _ in here if not me):
        return ""
    for eid, me, role, at in here:
        if at and all(map(math.isfinite, at)) and (role in own or body(role) == host):
            number = _numbers[eid] if eid in _numbers else _numbers.setdefault(eid, next(_count))
            lines.append(f"{number} {me or (role if role in own else 'none')} {at[0]:.2f} {at[1]:.2f} {at[2]:.2f}")
    late = time.monotonic()
    lines += [" ".join([f"k {number} {role} {late - when:.3f} {takes:.3f}", *(f"{value:.2f}" for value in (*start, *goal))])
              for number, eid, role, start, goal, when, takes in _flights if late < when + takes and eid in session.others.shown]
    lines += [f"c {_numbers[eid]} {late - when + release(role):.3f}" for _, eid, role, _, _, when, _ in _flights if late < when + CLIP and eid in _numbers]
    return "\n".join(lines)


async def who_plays(was, wait=5):
    """now() of the player ten times a second, or nothing after some seconds. Nothing if there are two games, as in gate.who_plays."""
    end = time.monotonic() + wait
    while True:
        await asyncio.sleep(EVERY)
        there = [s for s in list(gate.GateUdp.here.sessions.values()) if not s.over and getattr(s, "avatar", None)] if gate.GateUdp.here else []
        said = now(there[-1]) if there and await gate.who_plays(None, 0) else ""
        if said or time.monotonic() > end:
            return said
