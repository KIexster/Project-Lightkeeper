"""The talents of a character count together (server/kits*.py, traits.py, corruption.py, cn_tarik*.py): each of these does as much beside all others as
alone, in simulated fights: python -I tools/test_together.py

7 to 12 are those after the sixth, which five characters have. Those that need more than a fight in which everything is used in turn: somebody in his Super, an Illusion that ends, a second Voidstep ...
Needs your own runtime/tables, see simfight.py."""
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: dis.py here is not the one of Python
from fighters import M, N, abilities, cast, check, clock, done, hero, hit, kits, lost, shoot, wait  # noqa: E402
import relics  # noqa: E402
import cn_tarik as solar  # noqa: E402
import cn_tarik_mastery as mastery  # noqa: E402


def tranquil(s):
    s.kit.quiet(20.0)
    return s.kit.calm


def fusion(s):
    s.abilities.form = abilities.form(220) or {"x": 1}
    s.kit.friend()
    before = lost(s, M, lambda: shoot(s))
    s.abilities.form = None
    s.traits.reset()
    return before


def illusion(s, seconds):
    """The highest Illusion; what is hurt while seconds go by."""
    s.abilities.corruption.amount = 100.0
    cast(s, 2212)
    return lost(s, M, lambda: wait(s, seconds))


def lasting(s):
    illusion(s, 0.1)
    return s.abilities.corruption.illusions[0][0] - clock[0]


def sacrifice(s):
    """What is lost when it ends, and not before or after."""
    s.kit.breathe = lambda *args: None
    s.abilities.corruption.amount = 100.0
    cast(s, 2212)
    wait(s, 0.2)
    s.abilities.corruption.illusions[0][0] = clock[0]
    s.abilities.corruption.tick(clock[0])
    return lost(s, M, lambda: wait(s, 0.2))


def corrupted(s):
    s.abilities.corruption.amount = 0.0
    for _ in range(50):
        clock[0] += 0.1
        s.abilities.corruption.tick(clock[0])
    return s.abilities.corruption.amount


def summoned(s):
    s.traits.marked = lambda monster: True
    return s.kit.summons(M)


def judged(s):
    """The stages that Solar Purify leaves on somebody near a flame, from two."""
    s.kit.flame((1.0, 0.0, 3.0))
    s.enemies.find(M).pos = s.places[M] = [1.0, 0.0, 4.0]
    s.kit.judge(M, 2)
    before = s.kit.stages(M)
    s.kit.purify()
    return s.kit.stages(M) - before


def spread(s):
    refunds = []
    s.kit.skills.refund = lambda skill, share: refunds.append(share)
    for _ in range(12):
        hit(s, s.kit.BEAM, s.kit.ENDS[0] if isinstance(s.kit.ENDS, tuple) else next(iter(s.kit.ENDS)))
        clock[0] += 0.5
    return sum(refunds)


def stepped(s):
    s.combat.life["hp"] = 100.0
    s.abilities.cast(217, 1)
    s.abilities.happens(1)
    clock[0] += 1.0
    if s.kit.talent(1):  # only then the client has the second dash on the button
        s.abilities.cast(621, 2)
        s.abilities.happens(2)
    return s.combat.life["hp"]


def howls(s, count):
    s.howls = [lost(s, M, lambda: mastery.howl(s.feats, s.places[M], clock[0] + 10, clock[0] + n * 0.1)) for n in range(count)]
    return s.howls[-1]


def gale(s):
    s.kit.back = 0
    s.kit.returned(False)
    return s.traits.scenery.all["gale"].life


def scorching(s):
    p = solar._state(s.feats)
    p["solar_until"] = s.feats.now() + 5
    solar.tick(s.feats, s.feats.now())
    return p["solar_boost"]


def slash(s):
    s.kit.stack("rending", 10.0, who=M)
    return lost(s, M, lambda: hit(s, 220, 2064))


def turned(s):
    """Tan-2 turns the blessing of the Well: whether the other one stays."""
    s.kit.stack("dark", 10.0), s.kit.stack("radiant", 10.0)
    s.kit.well = tuple(s.position), clock[0] + 10
    cast(s, 1877)
    return s.kit.many("both")


def refunded(s, skill, do):
    """How much of this ability comes back."""
    found, s.kit.skills.refund = [], lambda which, share: found.append(share if which == skill else 0.0)
    do(s)
    return sum(found)


def volley(s):
    s.kit.stack("wanted", 10.0, who=M)
    for _ in range(12):
        hit(s, 1896, 1475)


def accident(s):
    """An Accident after ten hits in Ahamkara's Will, and what Resonance makes of it."""
    s.kit.stack("will", 60.0, who=M)
    s.traits.marked = lambda monster: True
    s.kit.fell[M] = -100
    for _ in range(10):
        shoot(s)
    return s.kit.resonance


NEEDS = {("h108", 11): {2}}  # by its text it does nothing without that one
LONGER = "h103", "h104", "h108", "h303", "h305"
CASES = [("h103", 12, slash), ("h104", 11, turned), ("h303", 8, lambda s: refunded(s, 1896, volley)),
         ("h108", 8, lambda s: kits.charges("h108", 2029, lambda which: s.kit.halo(which - 11) if which > 10 else s.kit.talent(which)) - 1),
         ("h108", 11, lambda s: refunded(s, 2374, sacrifice)), ("h108", 12, accident),
         ("h105", 3, tranquil), ("h105", 6, fusion), ("h108", 2, sacrifice), ("h108", 3, lasting), ("h108", 4, summoned), ("h108", 6, corrupted),
         ("h206", 4, lambda s: (s.kit.gain(100), s.kit.ability(M, 1640, 0))[1]),
         ("h210", 6, judged), ("h211", 2, spread), ("h310", 1, stepped), ("h311", 2, lambda s: howls(s, 3)), ("h311", 3, gale), ("h311", 4, scorching),
         ("h311", 5, lambda s: howls(s, 1))]
if __name__ == "__main__":
    for role, which, do in CASES:
        got = {}
        needs = NEEDS.get((role, which), set())
        every = {*range(1, 13 if role in LONGER else 7)}
        for name, nodes in {"none": needs | ({0} if which > 6 else set()), "alone": needs | ({0, which} if which > 6 else {which}), "others": every - {which}, "all": every}.items():
            s = hero(role, [n for n in nodes if 0 < n < 7], (1, 2, 3), 5)
            for place, step in zip(relics.HALO, (0, *range(7, 13))):  # the first of them comes with the sixth talent
                s.relics.levels[role][place] = int(step in nodes or step == 0 and max(nodes, default=0) > 6)
            s.settled = True
            got[name] = do(s)
        check(f"{role}: talent {which} does something alone", got["alone"] > got["none"], 1)
        # more than alone if another one makes this stronger, never less
        share = got["all"] / got["others"] * got["none"] / got["alone"] if got["none"] else (got["all"] - got["others"]) / got["alone"]
        check(f"{role}: talent {which} does at least as much beside the others ({share:.2f})", share > 0.999, 1)
    done()
