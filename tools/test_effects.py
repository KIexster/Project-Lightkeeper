"""The effects of the abilities that only the server can start (server/scenery.py), in simulated fights: python -I tools/test_effects.py

Needs your own runtime/tables, see simfight.py. What they look like can only be seen in the game (docs/upgrades.md)."""
import math
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
from fighters import M, N, cast, check, done, hit, lost, seen, told, value, wait  # noqa: E402

import scenery  # noqa: E402


def watched(*args, **kwargs):
    """fields: what its client has got of areas on the ground; calls: which calls it has got, and with what."""
    s = seen(*args, **kwargs)
    s.fields, s.calls = [], []
    before = s.set_attr

    def set_attr(who, path, what):
        if path[0] == scenery.FIELDS:
            s.fields.append((path[1], what))
        return before(who, path, what)

    def call(name, *what, **where):
        s.calls.append((name, what))
    s.set_attr, s.entity_call = set_attr, call
    return s


def areas(s):
    return [what["logicClassID"] for _, what in s.fields if what]


def spells(s):
    return [event[2] for name, what in s.calls if name == "SkillLite.HandleTotalSkillLiteEventFromRPC" for event in what[0] if event[1] == scenery.NEW_SPELL]


# ---- the ways ----
s = watched("h102")
one = s.traits.scenery
one.field("area", 1145, (1.0, 2.0, 3.0), 4.0)
name, what = s.fields[-1]
check("an area: which one and where", (what["logicClassID"], what["pos"], what["camp"]) == (1145, [1.0, 2.0 + scenery.RISE, 3.0], scenery.OURS), 1)
check("an area: its name", what["uid"] == name, 1)
wait(s, 4.2)
check("an area: over", ("area" in one.all, len(s.fields)) == (False, 2), 1)
check("an area: the client is told", s.fields[-1][0] == name and not s.fields[-1][1], 1)
one.spell(218, (0.0, 0.0, 0.0), (0.0, 0.0, 10.0), M)
made = spells(s)[-1]
check("a projectile: its way", made[scenery.KEY_DIRECTION] == [0.0, 0.0, 1.0], 1)
check("a projectile: at whom", made[scenery.KEY_TARGET] == M.decode(), 1)
number = made[scenery.KEY_ID]
check("its hit does not count, the kit has it", one.made({scenery.KEY_ID: number}), 1)
check("nor what comes from it", one.made({scenery.KEY_ID: 77, scenery.KEY_SOURCE: number}) and one.made({scenery.KEY_ID: 77}), 1)
check("but what is his own does", one.made({scenery.KEY_ID: 78, scenery.KEY_SOURCE: 5}), 0)
for wrong in (None, 5, [], {}, {scenery.KEY_ID: "x"}, {scenery.KEY_ID: None, scenery.KEY_SOURCE: [1]}):
    check("nonsense", one.made(wrong), 0)
for _ in range(3 * scenery.MOST):
    one.spell(218, (0.0, 0.0, 0.0))
check("not without end", len(one.spells), scenery.MOST)
s.calls.clear()
one.link([M, None], "e305p_chain")
one.link([], "e305p_chain")
check("lightning needs two", len(s.calls), 0)
one.link([M, None, N], "e305p_chain")
check("lightning", s.calls[-1][1][3] == [M.decode(), N.decode()], 1)

# ---- Ikora: the Debris of Mini Nova ----
s = watched("h102")
cast(s, 41)
first = lost(s, M, lambda: hit(s, 41, 48))
check("102: the Debris is seen", areas(s).count(1145), 1)
later = lost(s, M, lambda: wait(s, value("102_a1_04") + 1))
check("102: it hurts every 0.6 s for 3 s, the burst is the first time", later / first, round(value("102_a1_04") / value("102_a1_05")) - 1, 1e-3)
check("102: nothing is left", len(s.kit.fields), 0)

# ---- Estela ----
s = watched("h108", range(1, 7), (1, 2, 3), 5, 5)
s.settled, s.abilities.corruption.amount = True, 100.0
cast(s, 2212)
wait(s, 3.0)
summons = [props for _, props in s.sent if isinstance(props, dict) and "Summon_ownerID" in props]
check("108: the client knows whose an Illusion is, without that it never breathes", bool(summons), 1)
check("108: the breath", any(name == "AttackAccess" and what[0] == M.decode() for name, what in s.calls), 1)
check("108: Ahamkara's Will around an Illusion that fights", areas(s).count(1337), 1)
wait(s, 6.0)
check("108: and not again before its time", areas(s).count(1337), 1)
s.abilities.corruption.illusions.clear()
wait(s, 0.3)
check("108: an Illusion that ends flies at somebody", any(name == "DisplayOnDestroy" and what[0] == M.decode() for name, what in s.calls), 1)
wait(s, 1.0)
check("108: and is gone", any(key[0] == "illusion" for key in s.kit.scenery.all), 0)
x, y, z = s.places[M]
check("108: an area is on the ground, also where she has hit a body", s.kit.floor((x, y + 1.5, z)) == (x, y, z), 1)
cast(s, 2374)
told(s, 2374, (2.0, 0.0, 2.0))
wait(s, 0.3)
check("108: Ahamkara's Will with the Super", 1338 in areas(s), 1)

# ---- the others with an area ----
for role, skill, area in (("h104", 1816, {1298, 1299}),):
    s = watched(role, range(1, 7), (1, 2, 3), 5, 5)
    cast(s, skill)
    told(s, skill, (0.0, 0.0, 0.0))
    wait(s, 0.5)
    check(f"{role}: its area", bool(area & set(areas(s))), 1)

# ---- Kabr's barrier, of which the client never says where it is ----
s = watched("h202", range(1, 7), (1, 2, 3), 5, 5)
cast(s, 1774)
wait(s, 0.6)
check("202: it does not wait for longer than the client takes", ("wall", 1) in s.kit.scenery.all, 1)
check("numbers", all(math.isfinite(one) for one in s.monsters.values()), 1)
done()
