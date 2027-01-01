"""How the body of a bot moves (docs/bots.md).

The client of a player says it for him (PositionInfo.sextra, docs/others.md): a Character.GraphSyncStateMsg, with the parameters of the nodes of his animation
graph and nineteen variables (EntityBehavior.SetSyncActorVariables). A bot has no client, so the server writes it: four poses with a Primary weapon in the
hand. All but a few of the numbers stay the same in them: how far he is in his steps, and how far he looks up or down.

A node is a page of the graph of the weapon (4096 nodes each) and a place in it, or one below 4096 that all weapons share. The client has three pages for each
kind of weapon and takes them in turn, so which of them it is does not matter. The places in the page depend on the character too: with the numbers of
somebody else he shoots with his weapon down. All were read from the player's own client on 2027-01-01, which was each character with each kind of
Primary weapon that he can carry, and with the rifle of the other bots. They come down to two numbers for each (PLACES): where he
jogs, and where he runs. From the first all others are equally far with a kind of weapon, whoever carries it (Arm)."""
import functools
import typing

import combat
import gate

UNIT = 5000  # of a variable: metres per second, radians and shares are whole numbers
LOOK = 22  # so much of PITCH is one of a hundred steps of the bones that look up and down
WIDTH = 1.2  # radians: farther up or down nobody looks
WOLF, RIFLE, PISTOLS, BOW = "h308", 1, 7, 11  # kinds of weapon (GunTypeData)
PAGE, RUNS = 4096, 1481  # nodes of a page; the node of who runs
FULL = -50  # of a node that is there as a whole


class Arm(typing.NamedTuple):
    """What a kind of weapon has of its own. up, low: so far before the place of the jog are those of the weapon up and low; breath: from up to the
    node after it. legs: the steps below the waist. hand, still, looks: shared nodes. first: one that is always
    there, in the page; beyond: one so far after the place of the run."""
    page: int
    up: int = 42
    low: int = 39
    breath: int = 1
    legs: int = 191
    hand: int = 1116
    still: int = 1155
    looks: int = 1154
    first: int = 0
    beyond: int = 0

    def always(self, run):
        at = self.first or self.beyond and run + self.beyond
        return [(self.page * PAGE + at,)] if at else []

    def hands(self):
        return [(self.hand, FULL)] if self.hand else []


ARMS = {  # GunTypeData: its number
    1: Arm(480),
    2: Arm(498, up=43, low=40),
    3: Arm(504, up=43, low=40, breath=2),
    4: Arm(510),
    6: Arm(522, up=45, low=42, breath=2, beyond=68),
    7: Arm(528, up=41, legs=412, hand=1121, still=1171, looks=1170),
    8: Arm(534, up=41, legs=231, hand=1118, still=1160, looks=1159),
    BOW: Arm(558, up=18, low=18, legs=269, hand=0, still=1164, looks=1167),
    14: Arm(588, low=40, legs=248, hand=1120, still=1163, looks=1162, first=72),
}
PLACES = {  # character: {kind of weapon: (jog, run)}, and where the legs are in a sprint of his own, which four have with the weapon that they begin with
    "h102": {1: (216, 312), 14: (213, 295)},
    "h103": {1: (210, 300), 4: (208, 291), 7: (205, 283)},
    "h104": {1: (214, 308), 3: (212, 305, 198), 8: (212, 294), 11: (212, 309)},
    "h105": {1: (214, 304), 3: (212, 301), 8: (212, 290), 11: (212, 305)},
    "h108": {1: (218, 312), 2: (215, 311, 199), 6: (224, 323)},
    "h109": {1: (210, 300), 3: (208, 297), 8: (208, 286), 11: (208, 301)},
    "h115": {1: (221, 312), 14: (218, 295)},
    "h202": {1: (221, 313), 2: (218, 312), 6: (227, 324)},
    "h204": {1: (224, 314), 2: (221, 313), 6: (230, 325)},
    "h205": {1: (235, 325), 4: (233, 316), 7: (230, 308)},
    "h206": {1: (278, 379), 14: (275, 362, 256)},
    "h207": {1: (228, 319), 2: (225, 318), 6: (234, 330)},
    "h210": {1: (206, 297), 3: (204, 294), 8: (204, 283), 11: (204, 298)},
    "h211": {1: (223, 315), 3: (221, 312), 8: (221, 301), 11: (221, 316)},
    "h301": {1: (218, 308), 2: (215, 307), 6: (224, 319)},
    "h303": {1: (252, 343), 3: (250, 340), 8: (250, 329), 11: (250, 344)},
    "h305": {1: (228, 319), 2: (225, 318), 6: (234, 330, 196)},
    "h308": {1: (258, 350), 2: (255, 349), 6: (264, 361)},
    "h309": {1: (219, 316), 3: (217, 313), 8: (217, 302), 11: (217, 317)},
    "h310": {1: (238, 332), 3: (236, 329), 8: (236, 318), 11: (236, 333)},
    "h311": {1: (227, 318), 4: (225, 309), 7: (222, 301)},
    "h312": {1: (221, 311), 3: (219, 308), 8: (219, 297), 11: (219, 312)},
}


@functools.lru_cache(None)
def holds(role, gun):
    """(Arm, where its page begins, *PLACES). The kind is that of the graph of the weapon: some Exotics have that of another kind. Who was not recorded with it gets the
    numbers of somebody who was, Wolf first. Ours."""
    graph = str(combat.table("WeaponData").get(gun, {}).get("graphID") or "")[2:4]
    kind = int(graph) if graph.isdigit() and int(graph) in ARMS else RIFLE
    mine = PLACES.get(role, {}).get(kind) or PLACES[WOLF].get(kind) or next(one[kind] for one in PLACES.values() if kind in one)
    return ARMS[kind], ARMS[kind].page * PAGE, *mine


def message(groups, variables):
    """Character.GraphSyncStateMsg. groups: (node, its numbers); a node is written as the distance from the one before."""
    nodes, last = [], 0
    for node, *more in groups:
        nodes += [0 if node == RUNS else len(more) * 2 + 1, node - last, *more]
        last = node
    return b"".join(gate.pb_field(number, b"".join(gate.pb_varint(gate.zigzag(one)) for one in those)) for number, those in ((1, nodes), (2, variables)))


def variables(arm, speed=0, throttle=0, sprints=0, pitch=0.0, up=1):
    pace, drawn = round(speed * UNIT), up if up > 1 and arm is ARMS[BOW] else 0
    return [int(arm is not ARMS[PISTOLS]), 3, pace, 0, 0, 0, 0, 0, throttle, pace or 36000, pace or 36000, sprints, round(pitch * UNIT), 0, up, drawn, 0, 1, 1]


def look(pitch):
    return max(-100, min(100, round(pitch * UNIT / LOOK)))


def stands(role=None, gun=None):
    """At ease, weapon low."""
    arm, page, jog, run, *_ = holds(role, gun)
    return message([*arm.always(run), (page + jog - arm.low,), (1492, FULL), (1095, FULL), (732,), (1115, FULL), *arm.hands(), (arm.still,)], variables(arm))


def aims(seconds, pitch=0.0, role=None, gun=None):
    """Weapon up. He breathes: once in six seconds. pitch: radians, down is more than 0. A bow is drawn, and stays so."""
    arm, page, jog, run, *_ = holds(role, gun)
    pitch, at, up = max(-WIDTH, min(WIDTH, pitch)), round(seconds % 6.0 * 100), page + jog - arm.up
    if arm is ARMS[BOW]:
        return message([(up + 98, FULL), (page + 98, 50), (up + 1, 0), (1492, FULL), (1095, FULL), (735,), (1115, FULL), (arm.looks, look(pitch), 0)],
                       variables(arm, pitch=pitch, up=UNIT))
    held = [(up, at, -301), (up + arm.breath, 0)]
    return message([*arm.always(run), *held, (1492, FULL), (1095, FULL), (732,), (1115, FULL), *arm.hands(), (arm.looks, look(pitch), 9)], variables(arm, pitch=pitch, up=UNIT))


class Run:
    """Two steps, again and again. metres: how far he gets with them. after: so far behind the nodes of the jog are those of this one."""
    def __init__(self, speed, seconds, length, after, sprints):
        self.speed, self.metres, self.length, self.after, self.sprints = speed, speed * seconds, length, after, sprints

    def body(self, share, role=None, gun=None):
        """share: how far he is in them, from 0 to 1."""
        arm, page, jog, run, *own = holds(role, gun)
        at = round(share * self.length)
        string = [(page + jog + 5,), (page + jog + 6, 0)] if arm is ARMS[BOW] and not self.sprints else []  # a bow is low, too
        return message([*arm.always(run), (page + run, FULL), (page + jog + self.after, at, -900), *string, (1492, FULL), (1095, FULL), (RUNS,), (own[0] if own and self is OWN[own[0]] else arm.legs + self.after, at, -880),
                        *([] if self.sprints else [(1115, FULL)]), *arm.hands(), (arm.still,), (1093, 22, 50)], variables(arm, self.speed, UNIT, self.sprints))


JOG = Run(4.75, 2.08, 600, 0, 0)
SPRINT = Run(7.2, 1.75, 533, 4, 1)
OWN = {196: Run(7.2, 2.01, 668, 5, 1), 198: Run(7.2, 1.33, 446, 5, 1), 199: Run(7.2, 1.40, 445, 5, 1), 256: Run(7.2, 1.34, 446, 5, 1)}  # by where the legs are


def run(sprints, role=None, gun=None):
    """How he gets on: these are JOG, SPRINT or a sprint of his own."""
    own = holds(role, gun)[4:]
    return JOG if not sprints else OWN[own[0]] if own else SPRINT
