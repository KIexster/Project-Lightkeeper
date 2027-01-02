"""What the texts of the abilities say and nothing else of the server did (server/kits.py), in simulated fights: python -I tools/test_ability_texts.py
Corrupt, Suppression, the second press of a button, the barriers that the client draws by itself, and what the whole halo gives."""
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
from fighters import M, N, cast, hero, hit, lost, seen, shoot, told, value, wait  # noqa: E402
from simfight import check, done  # noqa: E402
import doubles  # noqa: E402
import kits  # noqa: E402
import relics  # noqa: E402
import scenery  # noqa: E402
import traits  # noqa: E402

CORRUPT, SUPPRESSED = traits.number("common_qinshi_ratio"), traits.number("common_yizhi_ratio")
FIRST, SECOND = scenery.LOCAL, 502

# ---- Corrupt: he takes more from everybody, for its time; Suppression: his hits hurt less ----
s = hero("h108")
plain = lost(s, M, lambda: shoot(s))
s.kit.corrupt(M, 2.0)
check("Corrupt: a weapon hurts more", lost(s, M, lambda: shoot(s)) / plain, 1 + CORRUPT, 1e-3)
check("Corrupt: only him", lost(s, N, lambda: shoot(s, N)) / plain, 1.0, 1e-2)
check("Corrupt: the client shows it", any(who == M and row == kits.NOTICES["h108"]["corrupt"][0] for who, row in s.kit.notices()), 1)
wait(s, 2.5)
check("Corrupt: it ends", lost(s, M, lambda: shoot(s)) / plain, 1.0, 1e-2)
s = hero("h206")
check("Suppression: nobody has it", s.traits.feeble(s.enemies.find(M)), 1.0)
s.kit.suppress(M, 2.0)
check("Suppression: his hits hurt less", s.traits.feeble(s.enemies.find(M)), 1 - SUPPRESSED)
wait(s, 2.5)
check("Suppression: it ends", s.traits.feeble(s.enemies.find(M)), 1.0)
for role, skill, spell in ("h204", 1811, 1173), ("h206", 1632, 947):
    s = hero(role)
    cast(s, skill)
    hit(s, skill, spell)
    check(f"{role}: gives Suppression", s.traits.feeble(s.enemies.find(M)) < 1, 1)

# ---- Jolder: the second press calls her shield back, before its time is over ----
def thrown(talent=()):
    s = hero("h204", talent)
    cast(s, 228)
    hit(s, 228, 214)
    wait(s, 1.0)
    return s


s = thrown()
stacks = s.kit.starlight
check("204: Starlight for a hit", stacks > 0, 1)
check("204: nothing before it is back", s.overshield.now, 0)
cast(s, SECOND)
s.traits.told({203: [[7, s.kit.CAUGHT]]})
check("204: an Overshield for each", s.overshield.now, stacks * s.kit.n("a1_06"), 1e-3)
check("204: faster, and Rage", s.kit.many("runs") == 1 and s.kit.energy > 0, 1)
shield = s.overshield.now
wait(s, 6.0)
check("204: only once", s.kit.starlight == 0 and s.overshield.now <= shield, 1)
s = thrown()
wait(s, 6.0)
check("204: without the second press there is the Overshield", s.overshield.now > 0, 1)
check("204: but she is not faster, and has no Rage for it", s.kit.many("runs") + s.kit.energy, 0)

# ---- Umeko: the second dash is another skill ----
for talent, heals in ((), 0), ((1,), 1):
    s = seen("h310", talent)
    cast(s, 217)
    s.combat.life["hp"] = 100.0
    if talent:
        cast(s, 621)
    check(f"310: the second dash, talent {talent}", s.combat.life["hp"] >= 100 + heals * s.abilities.number("@310_t1_02"), 1)
    check("310: she is invisible", s.buffs.unseen, 1)

# ---- Cassian: a square around the place where he lands. Its edges judge, and what crosses them hurts more ----
s = seen("h210")
cast(s, 1146)
told(s, 1146, (0.0, 0.0, 0.0))
wait(s, 0.5)
check("210: the client draws the square", [what["skillShieldID"] for name, what in s.sent if name == "barrier"] == [51], 1)
check("210: it is where he is", s.kit.walls[-1][0][0] ** 2 + s.kit.walls[-1][0][2] ** 2 < 0.1, 1)
wait(s, s.kit.n("a1_02") if s.kit.n("a1_02") < 60 else 7.0)
check("210: it ends", len(s.kit.walls), 0)

# ---- Gwynn: Void Dance takes those that lie around her with it ----
s = hero("h103")
s.kit.amounts[s.kit.SPIRITS] = 0.0
s.kit.spirit((2.0, 0.0, 0.0), 2)
s.kit.spirit((50.0, 0.0, 0.0), 1)
cast(s, s.kit.DANCE)
check("103: two fly, the one far away stays", (s.kit.fired, len(s.kit.lying)) == (2, 1), 1)

# ---- Rossi: the client sends out six threads if it finds his cage or his gate among what he has summoned ----
s, known = seen("h109", [6]), {}
s.set_attr = lambda who, path, what, *kind: known.update({path[1]: what}) if path[0] == scenery.OWN else None
s.kit.lock_up((5.0, 0.0, 0.0))
check("109: the cage is among them", list(known.values()) == ["shield65"], 1)
s.kit.scenery.gone("cage")
check("109: and not any more", list(known.values()) == [None], 1)

# ---- what goes off later, which the client knows but never begins ----
def spells(s):
    """The effects that the server has begun with the client."""
    begun = []
    s.entity_call = lambda method, *args, **_: begun.append(args[0][0][2][11]) if method.endswith("EventFromRPC") and args[0][0][1] == 2 else None
    return begun


s = seen("h115")
begun = spells(s)
cast(s, 1414)
first = lost(s, M, lambda: hit(s, 1414, 754))
later = lost(s, M, lambda: wait(s, value("115_a1_05") + 0.2))
check("115: what Stellar Projection leaves goes off a second later", later > 2 * first > 0, 1)
check("115: once", lost(s, M, lambda: wait(s, 3.0)), 0)
check("115: one sees it", 950 in begun, 1)

s = seen("h205")
begun = spells(s)
cast(s, 2522)
first = lost(s, M, lambda: hit(s, 2522, 1712))
later = lost(s, M, lambda: wait(s, 1.5))
check("205: an enemy with Arc energy explodes when he comes down", later / first, value("205_a1_02") / value("205_a1_01"), 1e-2)
check("205: one sees it", 1727 in begun, 1)
cast(s, 2522)
hit(s, 2522, 1712)
wait(s, 0.3)
shoot(s)
check("205: or when he is hit again", M in s.kit.infused, 0)

# ---- Ikora: the Supernova hurts and pulls on its way, and no more once it has burst ----
s = hero("h102")
x, y, z = s.kit.spot(M)
s.kit.flies(s.kit.FLIGHT, (x - 4.0, y + scenery.CHEST, z), (1.0, 0.0, 0.0))
passing = lost(s, M, lambda: wait(s, 0.6))
check("102: the Supernova hurts who it passes", passing > 0, 1)
check("102: and takes them along", s.kit.spot(M)[0] > x, 1)
s.abilities.began[s.kit.BURST] = s.kit.now
check("102: until it bursts", lost(s, M, lambda: wait(s, 2.0)), 0)

# ---- Xuan Wei: the third claw of his Super is the heavy one ----
s, claws = hero("h205"), []
for press, pause in (1, 0.43), (0, 0.85), (0, 0.75), (0, 0.43), (1, 0.5):
    if press:
        s.abilities.began[s.kit.CLAWS] = s.kit.now
    claws += {s.kit.ability(one, None, s.kit.CLAWS) for one in (M, N)}
    wait(s, pause)
third = value("205_s1_04") / value("205_s1_03")
check("205: the third claw is the heavy one, and another press begins again", claws == [1.0, 1.0, third, 1.0, 1.0] and third > 1, 1)

# ---- Efrideet: who the javelin throws into another enemy is hurt by the crash, and so is the other one ----
for meets in True, False:
    s = seen("h312")
    begun = spells(s)
    s.position, s.yaw = [0.0, 0.0, 0.0], 0.0
    for one, place in (M, [0.0, 0.0, 6.0]), (N, [0.0, 0.0, 9.0] if meets else [20.0, 0.0, -9.0]):
        s.enemies.find(one).pos = s.places[one] = place
    hurt = lost(s, M, lambda: s.kit.crash(M, (0.0, 0.0, 6.0)))
    check(f"312: {'the crash hurts' if meets else 'nobody behind him, no crash'}", hurt > 0 and s.kit.CRASH in begun, meets)

# ---- Jolder: her shield meets the Barrier of Starlight ----
def throw(stand, way=(0.0, 0.0, 1.0), dome=(0.0, 0.0, 5.0), hits=()):
    """Her Starlight after a throw from there, with the barrier in that place."""
    s = seen("h204")
    s.position = list(stand)
    if dome:
        s.kit.bubble = [dome, s.kit.now + 10.0, 1e9]
    cast(s, 228)
    s.kit.flies(214, (stand[0], stand[1] + scenery.CHEST, stand[2]), way)
    for one in hits:
        hit(s, 228, 214, one)
    wait(s, 0.3)
    return s.kit.starlight


ONE, BARRIER = value("204_a1_12"), value("204_a1_15")
check("204: nothing in the way", throw((0.0, 0.0, -5.0), dome=None), 0)
check("204: her shield meets her barrier", throw((0.0, 0.0, -5.0)), BARRIER)
check("204: it flies past it", throw((0.0, 0.0, -5.0), (1.0, 0.0, 0.0)), 0)
check("204: from inside it goes out freely", throw((0.0, 0.0, 5.0)), 0)
check("204: through it to an enemy", throw((0.0, 0.0, -5.0), hits=[M]), BARRIER + ONE)
check("204: once for each throw", throw((0.0, 0.0, -5.0), hits=[M, N, M]), BARRIER + 3 * ONE)
check("204: from one enemy through it to the next", throw((0.0, 0.0, -5.0), (1.0, 0.0, 0.0), (1.0, 0.0, 35.0), [N, b"F" * 16]), BARRIER + 2 * ONE)
check("204: an enemy before it is in the way", throw((0.0, 0.0, 0.0), dome=(0.0, 0.0, 30.0), hits=[M]), ONE)

# ---- both Kabrs: for a second nothing interrupts their Recovery ----
for role in "h202", "h211":
    s = hero(role)
    s.kit.recover()
    healing = s.combat.hurt
    s.combat.wound(s.enemies.find(M), 1.0, None)
    check(f"{role}: a hit does not interrupt Recovery", s.combat.hurt, healing)
    wait(s, value("202_b1_01") + 0.1)
    s.combat.wound(s.enemies.find(M), 1.0, None)
    check(f"{role}: a second later it does", s.combat.hurt > healing, 1)

# ---- Maru: her sixth talent counts when Resonance is full, and not before ----
for share, more in (0.99, 0.0), (1.0, value("206_t6_01")):
    got = []
    for talent in (), (6,):
        s = hero("h206", talent)
        cast(s, 1638)
        s.kit.gain(share * s.kit.full() - s.kit.energy)
        before = s.overshield.now
        s.kit.absorb(100.0)
        got.append(s.overshield.now - before)
    check(f"206: the sixth talent at {share:.0%}", got[1] / got[0], 1 + more, 1e-3)

# ---- Efrideet: the Phantom Javelin of her sixth talent goes to the same enemy if there is nobody else ----
hurt = []
for talent in (), (6,):
    s = hero("h312", talent)
    for one in s.enemies.groups[0].members[1:]:
        s.monsters[one.eid] = 0
    cast(s, 855)
    strength = s.kit.power(M, 855)
    hurt.append(lost(s, M, lambda s=s: hit(s, 855, 478)) / strength)
check("312: one enemy alone, the sixth talent", (hurt[1] - hurt[0]) / value("312_a2_02"), value("312_p1_01"), 0.1)

# ---- what the client has to know so that it does its own part: that he has the node, and which parts of his spells it opens ----
for talent in (), (1, 6):
    s = hero("h202", talent)
    sent = {}
    s.set_attr = lambda who, path, value, s=s, sent=sent: sent.__setitem__(tuple(path), value)
    s.guids[s.avatar_id] = s.abilities.inborn.guid = 77
    s.abilities.inborn.traits = {}
    s.abilities.inborn.tick()
    known = s.abilities.known["SkillLite_skillData"]
    check(f"202: the client can ask for his talents {talent}", sum(bool(known.get(n, {}).get("servercid")) for n in (1800, 1806)), 2 * bool(talent))
    check(f"202: one number for both, talents {talent}", all(known[n]["servercid"] == known[n]["cid"] for n in s.abilities.inborn.cids), True)
    check(f"202: the beam goes on, talents {talent}", sent.get(("SkillTrait_spellActivateInfo",)) == {12: 1}, bool(talent))

# ---- the whole halo: wings and the other portrait ----
for role in "h103", "h104", "h108", "h303", "h305", "h204":
    s, told_of = hero(role, range(1, 7)), {}
    s.set_props = lambda who, props, told_of=told_of: told_of.update(props)
    s.set_attr = lambda who, path, what, *kind, told_of=told_of: told_of.update({path[-1]: what})
    places = [place for place in relics.HALO if relics.abilities(role, place)]
    for place in places[:-1]:
        s.relics.levels[role][place] = 1
    check(f"{role}: nothing before the last step", s.relics.wings(role), 0)
    check(f"{role}: nor on his card", doubles.shown(s, role, "")["haloEffectLevel"], 0)
    if places:
        s.rewards.spend = lambda cost: True
        s.relics.halo(role, len(places) - 1)
        check(f"{role}: wings with the last one", (told_of.get("haloEffectLevel"), told_of.get("Dress_haloEffectLevel")) == (2, 2), 1)
        check(f"{role}: and on his card", doubles.shown(s, role, "")["haloEffectLevel"], 2)
check("Jolder has no halo", any(relics.abilities("h204", place) for place in relics.HALO), 0)
done()
