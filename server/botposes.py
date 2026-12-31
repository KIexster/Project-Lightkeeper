"""How the body of a bot moves (docs/bots.md).

The client of a player says it for him (PositionInfo.sextra, docs/others.md): a Character.GraphSyncStateMsg, with the parameters of the nodes of his animation
graph and nineteen variables (EntityBehavior.SetSyncActorVariables). A bot has no client, so the server writes it: four poses with a rifle in the hand, read
from a recording of the live game of 2026-12-30 (Wolf, auto rifle). All but a few of the numbers stay the same in them: how far he is in his steps, and how far
he looks up or down.

The first node of each depends on the character: Ikora with the numbers of Wolf shoots with her weapon down. Hers were read from her own client with the
rifle of the bots, 2026-12-31. A node is written as the distance from the one before, so the next one makes up for it (BASE)."""
import gate

IKORA = "h102"
BASE = 1492  # where the nodes go on that all characters have in common

UNIT = 5000  # of a variable: metres per second, radians and shares are whole numbers
LOOK = 22  # so much of PITCH is one of a hundred steps of the bones that look up and down
WIDTH = 1.2  # radians: farther up or down nobody looks


def message(nodes, variables):
    """Character.GraphSyncStateMsg."""
    return b"".join(gate.pb_field(number, b"".join(gate.pb_varint(gate.zigzag(one)) for one in those)) for number, those in ((1, nodes), (2, variables)))


def variables(speed=0, throttle=0, sprints=0, pitch=0.0, up=1):
    pace = round(speed * UNIT)
    return [1, 3, pace, 0, 0, 0, 0, 0, throttle, pace or 36000, pace or 36000, sprints, round(pitch * UNIT), 0, up, 0, 0, 1, 1]


def look(pitch):
    return max(-100, min(100, round(pitch * UNIT / LOOK)))


def stands(role=None):
    """At ease, weapon low. The recording has it with 1970392: that is the weapon still up after a shot, which goes over to this one after some seconds."""
    first = 1970353 if role == IKORA else 1970395
    return message([1, first, 3, BASE - first, -50, 3, -397, -50, 1, -363, 3, 383, -50, 3, 1, -50, 3, 39, 2], variables())


def aims(seconds, pitch=0.0, role=None):
    """Weapon up. He breathes: once in six seconds. pitch: radians, down is more than 0."""
    first = 1970350 if role == IKORA else 1970392
    pitch, at = max(-WIDTH, min(WIDTH, pitch)), round(seconds % 6.0 * 100)
    return message([5, first, at, -301, 3, 1, 0, 3, BASE - 1 - first, -50, 3, -397, -50, 1, -363, 3, 383, -50, 3, 1, -50, 5, 38, look(pitch), 9], variables(pitch=pitch, up=UNIT))


class Run:
    """Two steps, again and again. metres: how far he gets with them."""
    def __init__(self, speed, seconds, length, nodes, sprints):
        self.speed, self.metres, self.length, self.nodes, self.sprints = speed, speed * seconds, length, nodes, sprints

    def body(self, share, role=None):
        """share: how far he is in them, from 0 to 1."""
        return message(self.nodes(round(share * self.length), role == IKORA), variables(self.speed, UNIT, self.sprints))


JOG = Run(4.75, 2.08, 600, lambda at, ikora: [*([3, 1970488, -50, 5, -96, at, -863, 3, -1968900] if ikora else
                                               [3, 1970526, -50, 7, -106, at, 97, -150, 3, 5, -4, 3, -1968933]), -50, 3, -397, -50, 0, 386, 5, -1290, at, -865, 3, 924, -50, 3, 1, -50, 5, 37, 0, -22], 0)
SPRINT = Run(7.2, 1.75, 533, lambda at, ikora: [*([3, 1970488, -50, 5, -92, at, -900, 3, -1968904] if ikora else
                                                 [3, 1970526, -50, 5, -102, at, -900, 3, -1968932]), -50, 3, -397, -50, 0, 386, 5, -1286, at, -902, 3, 921, -50, 3, 39, 0, 5, 375, 499, 999, 3, -437, 22], 1)
