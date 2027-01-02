"""Emotes and abilities of new characters with movements of the player's own (docs/new-characters.md): tells the loader when one begins and ends (own_clip.c).

The client does its own emote as always, and the others see that one. Only the body that the loader draws does something else, and only if
there is a file for it: runtime/characters/<id>/emote.dat, or first.dat, second.dat and super.dat for his abilities."""
import asyncio
import math
import os
import time

import roster

EMOTE = 44  # State.Handle: he makes an emote (docs/others.md)
ENDS = 3, 6, 45  # he walks, he jumps, the emote is over: seen in Haven on 2026-12-30
AWAY = 0.5  # metres: whatever else takes him away from where he began. Ours
LONGEST = 60.0  # seconds: as long as the longest file (own_clip.c)
playing = {}  # avatar_id -> (role, number, position, when, name)
NAMES = {"activeSkill_1": "first", "activeSkill_2": "second", "superAbility": "super", "activeSkill_3": "melee"}  # as in character.json (roster_kit.PLACES)
# Blazing Shot of Jaren, the shield of Jolder and the blade of Umeko: the use is heard when the button goes down, and they shoot or throw with this
# state, after it is let go
HELD = {1896: "ForbidFall", 228: "ForbidFall", 737: "ForbidFall"}
HOLDS = 15.0  # seconds: as long as he may hold it. Ours
EMPTY = 5.0  # seconds: as long as his hands are empty before it. If nothing comes of it, they get back then what they had. Ours
SINCE, SLOW = 0.3, 1.0  # seconds and metres a second: what tells which way he goes. The client says ten times a second where he is, while he moves. Ours
SOON = 1.0  # seconds: the client is in the Super (abilities.form) a little after its cast. Ours
waiting = {}  # avatar_id -> (role, state, name, when)
DECIDES, STEP = 0.15, 0.05  # seconds and metres: he stood when he used it, so where it takes him first tells the way. Ours
undecided = {}  # avatar_id -> (role, name, when, position, yaw)
goes = {}  # avatar_id -> (position, when, (x, z) metres a second)
_number = 0


def has(role, name="emote"):
    return bool(roster.ROLE.fullmatch(role or "")) and os.path.isfile(os.path.join(roster.FOLDER, role, name + ".dat"))


def roams(role):
    """Whether his Super is one in which he goes where he likes (roaming.py): his hands are empty until it is over."""
    return bool((roster.everybody().get(role) or {}).get("parts", {}).get("super", {}).get("roam"))


def bare(role, name):
    """Whether his hands are empty in it ("bare" in character.json): the game has the guns of somebody else in them. Not in the attacks of a Super."""
    return name != "super-shot" and has(role, name) and (roster.everybody().get(role) or {}).get("parts", {}).get(name.partition("-")[0], {}).get("bare", False)


def jumps(role, name):
    """Whether he leaps up with it ("jumpSlam" in character.json): the loader presses the game's own jump when the clip begins."""
    return (roster.everybody().get(role) or {}).get("parts", {}).get(name.partition("-")[0], {}).get("jumpSlam", False)


def begin(session, name):
    global _number
    if has(role := session.characters.role, name):
        _number = _number % 9999 + 1
        playing[session.avatar_id] = role, _number, tuple(session.position), time.monotonic(), name
    else:
        playing.pop(session.avatar_id, None)


def went(session):
    """He is in another place (prologue.on_game_update_pos_info)."""
    now, at = time.monotonic(), tuple(session.position)
    if one := undecided.get(session.avatar_id):
        x, z = at[0] - one[3][0], at[2] - one[3][2]
        if math.hypot(x, z) >= STEP:
            decide(session, side(x, z, one[4]))
    before, when, _ = goes.get(session.avatar_id, (at, 0.0, None))
    past = now - when
    goes[session.avatar_id] = at, now, ((at[0] - before[0]) / past, (at[2] - before[2]) / past) if 0 < past < SINCE else (0.0, 0.0)


def way(session):
    """Whether he goes back or to a side of where he looks: "-back", "-left", "-right", or "" for ahead, slowly and not at all."""
    _, when, (x, z) = goes.get(session.avatar_id, (None, 0.0, (0.0, 0.0)))
    if time.monotonic() - when > SINCE or math.hypot(x, z) < SLOW:
        return ""
    return side(x, z, session.yaw)


def side(x, z, yaw):
    turn = math.remainder(math.atan2(x, z) - yaw, 2 * math.pi)  # the bones say that his left is at +X when he looks to +Z
    return "" if abs(turn) <= math.pi / 4 else "-back" if abs(turn) >= math.pi * 3 / 4 else "-left" if turn > 0 else "-right"


def decide(session, way):
    role, name, *_ = undecided.pop(session.avatar_id)
    if role == session.characters.role:
        begin(session, name + way if has(role, name + way) else name)


def cast(session, place, skill=None):
    """He uses an ability (Traits.cast). Its clip plays to its end, also while he runs: an ability can take him somewhere.
    If it does, there can be files for the other ways: second-back.dat, second-left.dat, second-right.dat."""
    if place not in NAMES:
        return
    waiting.pop(session.avatar_id, None)
    undecided.pop(session.avatar_id, None)
    if (skill := roster.games(skill)) in HELD:
        waiting[session.avatar_id] = session.characters.role, HELD[skill], NAMES[place], time.monotonic()
        if bare(session.characters.role, NAMES[place]):
            playing.pop(session.avatar_id, None)  # now() says that he waits
        return
    name, role = NAMES[place], session.characters.role
    if any(has(role, name + one) for one in ("-back", "-left", "-right")):
        undecided[session.avatar_id] = role, name, time.monotonic(), tuple(session.position), session.yaw
        _, when, (x, z) = goes.get(session.avatar_id, (None, 0.0, (0.0, 0.0)))
        if time.monotonic() - when <= SINCE and math.hypot(x, z) >= SLOW:  # he was on his way already
            decide(session, way(session))
        return
    begin(session, name)


def blow(session):
    """An attack of his Super (Traits.blow): super-shot.dat, if it is there. Whatever plays goes on if not."""
    if has(session.characters.role, "super-shot"):
        begin(session, "super-shot")


def move(session, name):
    """What he does in a Super in which he goes where he likes (roaming.py): super-charge.dat, super-blink.dat. If there is super-blink-back.dat and so on, the one for
    the way that he goes. Whatever plays goes on if there is none."""
    role = session.characters.role
    if name == "super-blink" and has(role, name + (turn := way(session))):
        name += turn
    if has(role, name):
        begin(session, name)


def drop(session, name):
    """This one is over before its end."""
    if playing.get(session.avatar_id, ("",) * 5)[4] == name:
        del playing[session.avatar_id]


def holds(session, name, since):
    """Whether his arms have the pose of super-hold.dat, under whatever else plays: as long as the Super lasts."""
    there = getattr(getattr(session, "abilities", None), "form", None) or name == "super" and time.monotonic() - since < SOON
    return bool(there) and has(session.characters.role, "super-hold")


def heard(session, call, what):
    """What the client says its player does (others.does)."""
    if isinstance(what, (list, tuple)):
        what = what[0] if what else None
    if call == "State.EnterStateFromRPC" and "Dead" in str(what):
        undecided.pop(session.avatar_id, None)
    if call == "State.EnterStateFromRPC" and session.avatar_id in waiting:
        role, state, name, when = waiting[session.avatar_id]
        if what == state or "Dead" in str(what):
            del waiting[session.avatar_id]
            if what == state and role == session.characters.role and time.monotonic() - when < HOLDS:
                begin(session, name)
                return
    if call == "State.HandleFromRPC" and what == EMOTE and type(what) is int:
        begin(session, "emote")
    elif playing.get(session.avatar_id, ("",) * 5)[4].partition("-")[0] in NAMES.values():  # an ability: only his death ends it before its time
        if call == "State.EnterStateFromRPC" and "Dead" in str(what):
            del playing[session.avatar_id]
    elif call == "State.HandleFromRPC" and type(what) is int and what in ENDS:
        playing.pop(session.avatar_id, None)
    elif call == "State.EnterStateFromRPC" and session.avatar_id in playing and "Emote" not in str(what) and "Idle" not in str(what):
        del playing[session.avatar_id]  # he jumps, aims, uses an ability


def now(session):
    """"h904-3" while an emote is on, "h904-4-super" from the use of an ability on, or "". "-h" at the end: with super-hold.dat.
    "h903-5-first-bare": with empty hands; "h903-0-first-wait": they are empty already, and the clip is still to come.
    "h904-6-second-bare-jump": he jumps when it begins. "h904-7-super-empty-h": his hands are empty as long as the stance lasts."""
    if (one := undecided.get(session.avatar_id)) and time.monotonic() - one[2] > DECIDES:
        decide(session, "")  # he stays where he is
    role, number, place, since, name = playing.get(session.avatar_id, (None, 0, (), 0.0, ""))
    if not role:
        role, _, name, since = waiting.get(session.avatar_id, (None, "", "", 0.0))
        if role != session.characters.role or time.monotonic() - since > EMPTY or not bare(role, name):
            return ""
        return f"{role}-0-{name}-wait" + ("-h" if holds(session, name, 0.0) else "")
    if role != session.characters.role or time.monotonic() - since > LONGEST or name == "emote" and math.dist(place, session.position) > AWAY:
        del playing[session.avatar_id]
        return ""
    free = name.startswith("super") and roams(role)
    return f"{role}-{number}" + ("" if name == "emote" else f"-{name}") + ("-empty" if free else "-bare" if bare(role, name) else "") + ("-jump" if jumps(role, name) else "") + ("-h" if holds(session, name, since) else "")


async def who_plays(was, wait=5):
    """now() of the player as soon as it is not was, or after some seconds. Nothing if there are two games, as in gate.who_plays."""
    import gate
    end = time.monotonic() + wait
    while True:
        role = await gate.who_plays(None, 0)
        there = [s for s in gate.GateUdp.here.sessions.values() if not s.over and getattr(s, "avatar", None) and s.characters.role == role] if role else []
        said = now(there[-1]) if there else ""
        if said != was or time.monotonic() > end:
            return said
        await asyncio.sleep(0.03)
