"""All four parts of the raid Crota's End (server/crota.py): python -I tools/test_crota.py [TABLES]
It needs runtime/levels, too."""
import collections
import os
import sys
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import simfight  # noqa: E402
import crota  # noqa: E402
import deathsingers  # noqa: E402
import missions  # noqa: E402

if not all(missions.script(one) for one in (*crota.ABYSS, *crota.CROSSING, *crota.CROTA, 200603, 200607)):
    sys.exit("A level script of Crota’s End is not in runtime/levels: tools/gamedata.py makes it.")


def check(name, got, want):
    simfight.check(name, float(got), float(want))


def handoff():
    host, guest = simfight.session(), simfight.session()
    guest.avatar_id = b"G" * 16
    guest.arrived = True
    host.crew.guests = [guest]
    timers, changes = [], []
    host.later = lambda seconds, step, call: timers.append((seconds, call))
    host.set_props = lambda eid, props: changes.append(props["carryOwnerID"])
    host.leviathan.buff = guest.leviathan.buff = lambda *args: None
    cup = crota.Chalice(host, "cup")
    cup.eid = b"cup"
    cup.use(cup.eid, host)
    cup.use(cup.eid, guest)
    check("the Chalice must be full to pass it", cup.who is host and cup.light == 1, True)
    for _ in range(crota.FULL - 1):
        timers.pop()[1]()
    delay, expire = timers.pop()
    check("a teammate nearby has time to take it", delay, crota.PASS_TIME)
    guest.position = (5.0, 0.0, 0.0)
    cup.use(cup.eid, guest)
    cup.use(cup.eid, host)
    check("no handoff at range or to oneself", cup.who is host and not cup.lit, True)
    guest.position = host.position
    cup.use(cup.eid, guest)
    expire()
    check("only the giver is Enlightened", cup.lit == [host] and cup.who is guest and cup.light == 1, True)
    check("the client sees the new carrier", changes[-1] == guest.avatar_id.decode(), True)
    for _ in range(crota.FULL - 1):
        timers.pop()[1]()
    cup.use(cup.eid, host)
    check("an Enlightened player cannot take it back", cup.who is guest and cup.light == crota.FULL, True)
    timers.pop()[1]()
    check("the second player keeps the normal fallback", cup.lit == [host, guest] and not cup.light, True)


handoff()


def bridge(dungeon):
    plan, level = missions.plan(dungeon), missions.script(dungeon)
    home, yaw = missions.begin(dungeon)
    at = next(n for n, step in enumerate(plan) if "zone" in step)
    (held, over), (way, champions, after) = plan[at:at + 2], plan[-3:]
    check("two Spread champions over there, before the last Gatekeepers", [enemy[0] for enemy in champions["enemies"]] == [crota.SPREAD] * 2, True)
    check("one goes there first", way["at"] == after["gatekeepers"]["spot"] and way["back"] == after["back"], True)
    plate, seconds = held["zone"]
    bridge, state = over["sets"][0]
    swords = over["crossing"]
    far = swords["far"]
    check("start on the plate", home == tuple(missions.place(level[plate])) == held["at"], True)
    check("the plate must be held", level[plate]["Type"] == "HiveSlateOccupyPoint" and seconds == crota.STAND, True)
    check("bridge grows after the hold", level[bridge]["Type"] == "HiveGroupBridge" and state == crota.GROWING, True)
    check("checkpoint changes after crossing", over["back"][0] == home and after["back"][0] == far, True)
    check("all four totems, all the time", all(set(step["totems"]) == {k for k, t in level.items() if t["Type"] == crota.TOTEM} for step in plan), True)
    check("the old spawn floor is gone", all(abs(step["floor"] - step["at"][1]) < 90 for step in plan if "go" in step), True)
    for bank, other, part in ((home, far, plan[:at]), (far, home, plan[at + 2:])):
        enemies = [enemy[1] for step in part for enemy in step.get("enemies", ())]
        check("only enemies on this bank", bool(enemies) and all(crota.math.dist(pos, bank) < crota.math.dist(pos, other) for pos in enemies), True)
    swordsmen = {crota.BEARER, crota.GATEKEEPER}
    check("both banks have the whole roster, without those of the swords", collections.Counter(
        e[0] for group in [*(step.get("enemies", ()) for step in plan), *after["passage"]["groups"]] for e in group)
          == {kind: count for kind, count in missions.listed(dungeon).items() if kind not in swordsmen}, True)
    check("places for everybody", [len(swords[kind]) for kind in ("relics", "stands", "guards")] == [5, 5, 2] and len(swords["bearers"]) == 3 and len(swords["knights"]) == 2, True)
    near = lambda spot, bank, other: crota.math.dist(spot, bank) < crota.math.dist(spot, other)  # noqa: E731
    check("bearers on this side, Gatekeepers on that one", all(near(e[1], home, far) for kind in ("bearers", "knights") for e in swords[kind])
          and all(near(e[1], far, home) for e in (*swords["guards"], *after["gatekeepers"]["guards"])), True)
    for size in (1, 2, 3):
        hidden_way(dungeon, after["passage"], size)
    for size in (1, 2, 6):
        (signs if "altars" in swords else cross)(dungeon, plan, at, size)
    plate_kept(swords["plate"], home, far)
    check("symbols only in the harder form", "altars" in swords, dungeon == 200606)


def hidden_way(dungeon, way, size):
    """After the Bridge: the door for two, the Chalice, two walls with a Shrieker each, the podium and the chest."""
    (host, team), made, timers, told = team_of(size), {}, [], []
    last = team[-1]
    host.dungeon, things, far = dungeon, missions.script(dungeon), (-650.0, -1142.0, 646.0)
    place = lambda key: tuple(missions.place(things[key]))  # noqa: E731

    def create(cls, props, spot, *more):
        eid = b"%s%d" % (cls.encode(), len(made))
        made[eid] = dict(props, at=spot)
        host.guids[eid] = 1
        return eid

    def reinforce(enemies):
        for kind, *_ in enemies:
            eid = b"foe%d" % (len(host.helpers) + 1)
            made[eid], host.monsters[eid] = {"kind": kind}, 100.0
            host.helpers.append(eid)
    host.create_in_space, host.reinforce = create, reinforce
    host.set_props = lambda eid, props: made[eid].update(props)
    host.remove_entity = lambda eid: made.pop(eid) and host.guids.pop(eid, None)
    host.later = lambda seconds, step, what: timers.append(what)
    host.set_attr = lambda *args: None
    host.enemies.find = lambda eid: SimpleNamespace(prefab_id=made[eid]["kind"])
    host.crew.standing = host.crew.members = lambda: team
    for who in team:
        who.dungeon, who.position, who.combat.dead, who.leviathan.buff = dungeon, far, False, lambda *args: None
        who.triumphs.happened = lambda event, who=who, **facts: told.append((who, facts["interactID"]))
        who.set_props = host.set_props

    def turn(times=1):
        for _ in range(times):
            calls, timers[:] = timers[:], []
            for call in calls:
                call()
    path, host.helpers[:] = crota.Passage(host.acts, way), []
    state = lambda key: made.get(host.acts.scene.get(key), {})  # noqa: E731
    walls = [wall for wall, *_ in way["walls"]]
    check("door and walls are shut", state(way["door"])["Status_state"] == crota.DOOR_SHUT and all(
        state(wall)["canPassBuffID"] == crota.LIGHT for wall in walls), True)
    host.position = way["plates"][0]
    turn(2)
    check("the door needs two, or one who is alone", path.open, size == 1)
    last.position = way["plates"][0 if size == 1 else 1]
    turn(2)
    check("the door is open, the Chalice is there", path.open and state(way["door"])["Status_state"] == crota.DOOR_OPENS and made[path.eid]["at"] == place(way["first"]), True)
    check("the first enemies", len(host.helpers), len(way["groups"][0]))
    for who in team:
        who.position = place(way["first"])
    path.use(path.eid, host)
    check("one can put it down from now on", path.usable, True)
    turn(crota.FULL + 3)
    check("nobody takes it from him: it stays in his hands", path.who is host and path.light == crota.FULL and path.lit == ([host] if size == 1 else []), True)
    if size > 1:
        path.use(path.eid, last)
        check("who gave it away is Enlightened", path.lit == [host] and path.who is last, True)
    host.position = way["walls"][0][2]
    turn()
    check("in front of the wall nothing wakes up", path.eyes == [None, None], True)
    for n, (wall, glow, spot, eye) in enumerate(way["walls"]):
        host.position = tuple(spot[i] + (eye[i] - spot[i]) * 0.3 for i in range(3))
        turn()
        check("the Shrieker behind it wakes up", made[path.eyes[n]]["kind"].count("Shrieker") == 1 and wall in host.acts.scene, True)
        turn(2)
        host.monsters[path.eyes[n]] = 0
        turn()
        check("it is dead and the wall is gone", path.eyes[n] == crota.GONE and wall not in host.acts.scene and glow not in host.acts.scene, True)
    check("all of them came, once", len(host.helpers), sum(map(len, way["groups"])))
    path.use(path.podium, team[0] if size > 1 else simfight.session())
    check("only the carrier puts it down", path.chest is None, True)
    path.use(path.podium, path.who)
    check("the Chalice stands there", state(way["podium"])["placeChaliceEntityID"] == path.eid.decode() and not path.light and not path.usable, True)
    for who in (*team, *team):
        who.position = place(way["chest"])
        check("the chest is there for all", path.use(path.chest.eid, who), True)
    check("one Triumph each", told == [(who, crota.HIDDEN_CHEST) for who in team], True)
    path.use(path.eid, host)
    check("nobody takes the Chalice any more", path.light, 0)


def team_of(size):
    host = simfight.session()
    guests = []
    for n in range(size - 1):
        guest = simfight.session()
        guest.avatar_id, guest.arrived, guest.crew.host = b"G%015d" % n, True, host
        guests.append(guest)
    host.crew.guests = guests
    return host, [host, *guests]


def cross(dungeon, plan, at, size):
    """The swords, one after the other or several at once, and the last Gatekeepers."""
    over, after = plan[at + 1], plan[-1]
    home, far = over["back"][0], over["crossing"]["far"]
    hero, team = team_of(size)
    hero.dungeon, hero.strikes.data, hero.mission, hero.step, hero.arrived = dungeon, b"data", dungeon, at + 1, True
    timers, held, damage, foes, fell = [], [], [], {}, []
    made = iter(range(1, 9999))
    spots = {}

    def create(kind, props, spot, *args):
        eid = str(next(made)).encode()
        spots[eid] = spot
        return eid

    hero.create_in_space = create
    hero.later = lambda seconds, step, call: timers.append((seconds, call))
    hero.held = lambda: held.append(True)
    hero.damage = lambda eid, hit, amount, **how: damage.append(amount)
    hero.crew.members = lambda: team
    hero.crew.standing = lambda: [one for one in team if not one.combat.dead]
    hero.enemies.find, hero.enemies.alive = foes.get, lambda *names: list(foes.values())
    hero.enemies.walk = lambda *args: None

    def comes(enemies):
        for prefab, spot, *_ in enemies:
            eid = b"foe%d" % next(made)
            foes[eid] = SimpleNamespace(eid=eid, prefab_id=prefab, pos=list(spot), arrival=None, post=None, stands=False, wait=0.0)
            hero.full[eid] = 100
            hero.helpers.append(eid)

    def dies(eid):
        hero.acts.gone(eid)
        foes.pop(eid, None)

    def of(kind):
        return [eid for eid, foe in foes.items() if foe.prefab_id == kind]

    hero.reinforce = comes
    for one in team:
        one.position, one.combat.fall, one.crew.waiting = home, lambda *back: fell.append(back), None
        one.damage = hero.damage if one is hero else (lambda eid, hit, amount, **how: damage.append(amount))
    with patch.object(crota.strikes, "arm", return_value="kinetic"), patch.object(crota.strikes, "disarm"):
        hero.acts.begin(over)
        duel = hero.acts.duel
        count = {1: 2, 2: 2, 6: 5}[size]
        check("how many swords", duel.count, count)
        asked = []
        with patch.object(crota.strikes, "objective", lambda player, node, title, text, done, all_: asked.append((player, text, done, all_))):
            duel.told.clear()
            duel.watch()
            duel.watch()
        check("each is told once what to do, and how many are there", asked == [(one, "Kill the Knight who carries a sword.", 0, count) for one in team], True)
        check("a bearer for each who can carry one", len(of(crota.BEARER)), min(size, count))
        check("a Knight goes for the totems", len(of(crota.ANNIHILATOR)), 1)
        said, real = [], hero.set_attr
        hero.set_attr = lambda eid, path, value, *more: said.append((path[-1], value and value["startDataJs"]["bbList"][0]["nodeDesc"])) if path[0] == "Task_taskUIControlNodes" else None
        duel.told.clear()
        duel.watch()
        with patch.object(duel, "next", lambda player: ("Something else.", 1, count)):
            duel.watch()
        hero.set_attr = real
        (old, _), (first, _), (gone, nothing), (second, text) = said
        check("another text has a node of its own, and the old one goes", old != first == gone != second and nothing is None and text == "Something else.", True)
        hero.acts.struck(b"x", None, {}, 1)
        if size == 2:
            before, both = len(of(crota.ANNIHILATOR)), team[:]
            duel.knight()
            check("with a team one more Knight comes by the clock", len(of(crota.ANNIHILATOR)), before + 1)
            del team[1:]
            duel.knight()
            check("none for one who is left alone", len(of(crota.ANNIHILATOR)), before + 1)
            team[:] = both
        relics = []
        for n in range(count):
            who = team[n % size]
            dies(of(crota.BEARER)[0])
            blade = duel.blades[0]
            relics.append(blade.relic)
            duel.use(blade.sword, who)
            check("he needs light", not blade.own, True)
            waits = [call for seconds, call in timers if seconds == deathsingers.LIES]
            lay, script = blade.sword, {tuple(guard[1]) for guard in over["crossing"]["bearers"]}
            waits[-1]()
            check("nobody takes it for a while: it lies where the script has the bearer", blade.sword != lay and blade.home in script and spots[blade.sword] == blade.home, True)
            who.position = far
            check("without it nobody gets across", duel.turned_back(who, over["back"]) and fell.pop() == over["back"], True)
            who.position = home
            duel.use(duel.cup.eid, who)
            check("the Chalice crosses", (setattr(who, "position", far), duel.turned_back(who, over["back"]))[1], False)
            who.position = home
            duel.turned_back(who, over["back"])
            for _ in range(crota.FULL):
                next(call for seconds, call in reversed(timers) if seconds in (crota.BEAT, crota.PASS_TIME))()
            check("he is Enlightened", who in duel.cup.lit, True)
            duel.use(blade.sword, who)
            check("he holds the sword", bool(blade.own) and blade.holder is who, True)
            who.position = far
            check("the sword crosses", duel.turned_back(who, over["back"]), False)
            duel.turned_back(who, over["back"])
            check("one Gatekeeper comes for it", len(of(crota.GATEKEEPER)), 1)
            duel.watch()
            check("he is told that only the sword hurts him", "Only the sword" in duel.told[who][0], True)
            guard, = of(crota.GATEKEEPER)
            check("bullets do nothing to him", hero.acts.struck(guard, foes[guard], {"hit": True}, 100), 0)
            duel.use(hero.acts.scene[duel.stands[0]], who)
            check("no pedestal before he is dead", duel.placed, n)
            if n == 0:
                duel.dead(who)
                check("who dies loses it, it lies where it was", not blade.own and bool(blade.sword) and who not in duel.cup.lit, True)
                duel.cup.lit.append(who)
                duel.use(blade.sword, who)
                lay = blade.sword
                waits[-1]()
                check("not while he has it, and not the old one", blade.sword == lay and bool(blade.own), True)
                who.position = far
                duel.turned_back(who, over["back"])
                check("no second Gatekeeper", len(of(crota.GATEKEEPER)), 1)
            damage.clear()
            duel.strike(guard, {}, 2101, team[(n + 1) % size] if size > 1 else None)
            duel.strike(guard, {}, 2100, who)
            duel.strike(guard, {}, 2101, who)
            check("only who has a sword hurts him", damage == [25, 50], True)
            dies(guard)
            duel.use(hero.acts.scene[duel.stands[0]], who)
            check("the sword is on its pedestal", duel.placed == n + 1 and not blade.own, True)
            check("over there he is safe", duel.turned_back(who, over["back"]), False)
            check("on once all are there", len(held), int(n + 1 == count))
            who.position = home
            duel.turned_back(who, over["back"])
        check("each sword is another one of the script", len(set(relics)), count)
        hero.step, held[:] = len(plan) - 1, []
        hero.acts.begin(after)
        duel = hero.acts.duel
        check("two last Gatekeepers", len(of(crota.GATEKEEPER)), 2)
        check("a sword for each, five at most", len(duel.blades), min(5, size))
        duel.use(duel.blades[0].sword, hero)
        check("first the Chalice", not duel.blades[0].own, True)
        duel.use(duel.cup.eid, team[-1])
        check("one touches it, all are Enlightened", len(duel.cup.lit), size)
        duel.use(duel.blades[0].sword, hero)
        check("he has a sword", bool(duel.blades[0].own), True)
        duel.dead(hero)
        check("it lies there again", not duel.blades[0].own and bool(duel.blades[0].sword), True)
        for guard in of(crota.GATEKEEPER):
            check("not before both are dead", len(held), 0)
            dies(guard)
        check("then it goes on", len(held), 1)
        hero.acts.begin({"totems": over["totems"]})
        check("the swords go with that", hero.acts.duel is None, True)


def plate_kept(what, home, far):
    """The bridge goes when nobody is on the plate, and comes again from where it was."""
    check("a plate on each side", what["spots"][0] == home and crota.math.dist(what["spots"][1], far) < crota.math.dist(what["spots"][1], home), True)
    team, now, sent = [SimpleNamespace(position=home), SimpleNamespace(position=far)], [1000.0], []
    session = SimpleNamespace(crew=SimpleNamespace(standing=lambda: team), guids={b"bridge"}, set_props=lambda eid, props: sent.append(props),
                              acts=SimpleNamespace(set=lambda key, props: sent.append(props), scene={what["bridge"]: b"bridge"}))
    with patch.object(deathsingers.time, "time", lambda: now[0]):
        plate = deathsingers.Plate(session, **what)
        now[0] += 60
        plate.tick()
        check("somebody is on it: nothing changes", not sent and plate.there() == 1, True)
        team[0].position = (home[0] + what["range"] + 1, *home[1:])
        plate.tick()
        plate.tick()
        check("it begins to go, once", len(sent) == 1 and sent[0]["leaveActiveTime"] > sent[0]["enterActiveTime"] and sent[0]["beginChangeProgress"] == 1, True)
        now[0] += deathsingers.FADES / 2
        check("half of it is gone", plate.there(), 0.5)
        team[1].position = what["spots"][1]
        plate.tick()
        check("over there counts, too, and it comes from where it was", sent[1]["enterActiveTime"] > sent[1]["leaveActiveTime"] and sent[1]["beginChangeProgress"] == 0.5, True)
        now[0] += 60
        team[1].position = far
        plate.tick()
        now[0] += 60
        check("all of it is gone", plate.there(), 0)
        del team[1]
        plate.tick()
        check("for who is alone it is there", plate.held and len(sent) == 4, True)
        plate.leave()
        check("at the end it stays", sent[4]["enterActiveTime"] > sent[4]["leaveActiveTime"], True)


def signs(dungeon, plan, at, size):
    """The harder form: each sword belongs to the pedestal with its symbol, and that of the second bearer kills."""
    over = plan[at + 1]
    home, far = over["back"][0], over["crossing"]["far"]
    hero, team = team_of(size)
    hero.dungeon, hero.strikes.data, hero.mission, hero.step, hero.arrived = dungeon, b"data", dungeon, at + 1, True
    held, foes, fell, things = [], {}, [], {}
    made = iter(range(1, 9999))

    def create(kind, props, spot, *args):
        things[eid := str(next(made)).encode()] = {"Type": kind, **props}
        return eid

    def comes(enemies):
        for prefab, spot, *_ in enemies:
            eid = b"foe%d" % next(made)
            foes[eid] = SimpleNamespace(eid=eid, prefab_id=prefab, pos=list(spot), arrival=None, post=None, stands=False, wait=0.0)
            hero.full[eid] = 100
            hero.helpers.append(eid)

    def dies(eid):
        hero.acts.gone(eid)
        foes.pop(eid, None)

    def of(kind):
        return [eid for eid, foe in foes.items() if foe.prefab_id == kind]

    hero.guids, hero.create_in_space, hero.remove_entity = things, create, lambda eid, *more: things.pop(eid)
    hero.set_props = lambda eid, props, *more: things.get(eid, {}).update(props)
    hero.later, hero.held, hero.reinforce = lambda *args: None, lambda: held.append(True), comes
    hero.crew.members = hero.crew.standing = lambda: team
    hero.enemies.find, hero.enemies.alive = foes.get, lambda *names: list(foes.values())
    hero.enemies.walk, hero.enemies.vanish = lambda *args: None, lambda enemy: foes.pop(enemy.eid)
    for one in team:
        one.position, one.combat.fall, one.crew.waiting = home, lambda *back: fell.append(back), None
    with patch.object(crota.strikes, "arm", return_value="kinetic"), patch.object(crota.strikes, "disarm"):
        hero.acts.begin(over)
        duel = hero.acts.duel
        count = {1: 2, 2: 2, 6: 5}[size]

        def shown():
            return {things[hero.acts.scene[key]]["runeIndex"]: key for key in duel.altars if things.get(hero.acts.scene.get(key), {}).get("runeIndex")}

        for n in range(count):
            who = team[n % size]
            heads = {thing["carryOwnerID"].encode(): thing["runeIndex"] for thing in things.values() if thing["Type"] == deathsingers.RUNE}
            check("one bearer, then two at a time, each with a symbol", sorted(heads) == sorted(of(crota.BEARER)) and len(heads) == min(n, 1) + 1, True)
            check("a pedestal for each sword that is still to come", len(shown()), count - n)
            right = [eid for eid, rune in heads.items() if rune in shown()]
            check("one of them has the symbol of a pedestal", len(right), 1)
            check("they stand apart", len({tuple(foes[eid].pos) for eid in heads}), len(heads))
            altar = shown()[heads[right[0]]]
            if n == 1:  # he takes the wrong one first
                false, = set(heads) - set(right)
                dies(false)
                check("his symbol goes with him", sum(thing["Type"] == deathsingers.RUNE for thing in things.values()), 1)
                duel.cup.lit.append(who)
                duel.use(duel.blades[0].sword, who)
                check("still on his side", duel.turned_back(who, over["back"]), False)
                who.position = far
                check("the wrong sword kills", duel.turned_back(who, over["back"]) and fell.pop() == over["back"], True)
                check("and is gone", not duel.blades and who not in duel.cup.lit and not of(crota.GATEKEEPER), True)
                who.position = home
            dies(right[0])
            blade, = duel.blades
            duel.cup.lit.append(who)
            duel.use(blade.sword, who)
            who.position = far
            check("the right one crosses", duel.turned_back(who, over["back"]), False)
            guard, = of(crota.GATEKEEPER)
            dies(guard)
            button = hero.acts.scene[duel.stands[0]]
            check("its pedestal is the one with the symbol", duel.stands[0] == altar, True)
            check("it has a button, and nothing marks it", (bool(things[button].get("Interact_cfgs")), things[button].get("GuideUI_visible")) == (True, None), True)
            duel.use(button, who)
            check("the sword is there, nobody of this round is left", (duel.placed, len(duel.blades), len(duel.coming)) == (n + 1, 0, 0 if n + 1 == count else 2), True)
            check("on once all are there", len(held), int(n + 1 == count))
            who.position = home
            duel.turned_back(who, over["back"])
        duel.leave()
        check("no symbol stays", not shown() and not any(thing["Type"] == deathsingers.RUNE for thing in things.values()), True)


def totems(dungeon):
    """A Knight walks to the nearest one, and its clock runs while he stands there."""
    hero, _ = team_of(1)
    hero.dungeon = dungeon
    plan = missions.plan(dungeon)
    keys, spawn = plan[0]["totems"], next(step for step in plan if "crossing" in step)["crossing"]["knights"][0][1]
    made, sets, walks, killed = iter(range(1, 99)), [], [], []
    hero.create_in_space = lambda kind, props, spot, *args: str(next(made)).encode()
    hero.later = lambda *args: None
    knight = SimpleNamespace(eid=b"k", prefab_id=crota.ANNIHILATOR, pos=list(spawn), arrival=None, post=None, stands=False, wait=0.0)
    foes = [knight, SimpleNamespace(eid=b"o", prefab_id="Common_Hive_Thrall_Default_Normal", pos=list(spawn), arrival=None, post=None, stands=False, wait=0.0)]
    hero.enemies.alive = lambda *names: foes
    hero.enemies.ground.way = lambda *args: None
    hero.enemies.walk = lambda who, way: walks.append((who, way))
    hero.damage = lambda eid, hit, amount: killed.append(eid)
    with patch.object(crota.time, "monotonic", return_value=0.0) as clock, patch.object(hero.crew, "wipe") as wipe:
        knight.wait = crota.math.inf
        hero.acts.begin({"totems": keys})
        watch = hero.acts.totems
        check("not before the client has him", len(walks), 0)
        knight.wait = 0.0
        watch.tick()
        check("only the Knight walks, once", [who for who, _ in walks] == [knight], True)
        watch.tick()
        check("he is on his way", len(walks), 1)
        knight.pos, knight.post = walks[0][1][-1], None
        told, attr, again = [], hero.set_attr, Mock()
        hero.tell_again = again
        hero.set_attr = lambda eid, path, value, *args: told.append((path[1], value)) if path[1].startswith("totem") else attr(eid, path, value, *args)
        set_, hero.acts.set = hero.acts.set, lambda key, state, **more: sets.append((key, state))
        watch.tick()
        (key, state), = sets
        check("the client shows its clock", state["Status_state"] == 2 and state["leftTime"] == 12.0 and knight.stands, True)
        check("everybody reads it, with the same clock", len(told) == 1 and told[0][1]["startDataJs"]["timeLimit"] == 12.0, True)
        clock.return_value = 11.9
        watch.tick()
        check("the line is sent once", len(told), 1)
        check("the team still lives", wipe.call_count, 0)
        foes.remove(knight)
        watch.tick()
        check("he is dead, the clock is off", sets[-1] == (key, {"Status_state": 0, "leaveTimestamp": crota.NOW}), True)
        check("and so is the line", told[1:] == [(told[0][0], None)], True)
        check("the line before it comes again", again.call_count, 1)
        foes.append(knight)
        watch.tick()
        hero.acts.begin({"totems": keys})
        check("the clock goes on in the next step", hero.acts.totems is watch and len(watch.since) == 1, True)
        clock.return_value = 24.0
        watch.tick()
        check("its end kills the team, once", wipe.call_count == 1 and killed == [b"k"] and not watch.since, True)
        check("another line the second time, gone at the end", len(told) == 4 and told[2][0] != told[0][0] and told[3] == (told[2][0], None), True)
        watch.since = {keys[0]: 20.0, keys[1]: 15.0}
        watch.warn(25.0)
        check("of two the one that kills first", told[-1][1]["startDataJs"]["timeLimit"], 2.0)
        del watch.since[keys[1]]
        watch.warn(25.0)
        check("then the other one", told[-1][1]["startDataJs"]["timeLimit"], 7.0)
        lines_ = deathsingers.Told()
        lines_.session, lines_.told, lines_.nodes = hero, {}, {}
        lines_.next = lambda player: ("text", 0, 1)
        lines_.watch()
        check("no other line covers it", len(lines_.told), 0)
        hero.acts.set = set_
        hero.acts.begin({})
        check("nothing stays", hero.acts.totems is None and told[-1][1] is None and not set(keys) & set(hero.acts.scene), True)


for dungeon in crota.CROSSING:
    bridge(dungeon)
    totems(dungeon)

for dungeon in crota.ABYSS:
    plan = [{key: value for key, value in step.items() if key != "secret"} for step in missions.plan(dungeon)]  # its door looks by itself: hidden_chest
    who = collections.Counter(enemy[0] for step in plan for enemy in (*step.get("enemies", ()), *filter(None, [step.get("champion")]),
                              *step.get("throne", {}).get("begin", ()), *step.get("throne", {}).get("stop", ())))
    check("everybody of the game's list, and nobody else", who == collections.Counter(missions.listed(dungeon)), True)
    lit = [step for step in plan if any(state == crota.LIT for _, state in step.get("sets", ()))]
    check("16 lanterns", len(lit), 16)
    check("each lights up once", len({key for step in lit for key, state in step["sets"] if state == crota.LIT}), 16)
    check("somebody waits at each", all(step["enemies"] for step in lit), True)
    first = next(step for step in plan if "take" in step)
    held, over = plan[plan.index(first) - 2:plan.index(first)]
    check("the plate, then the first bridge", held["zone"][1] == crota.STAND and over["sets"][0][1]["enterActiveTime"] == crota.NOW, True)
    check("the bridge begins at the plate, and the pad is behind it",
          crota.math.dist(held["at"], over["at"]) > 60 and crota.math.dist(held["at"], crota.missions.place(missions.script(dungeon)[over["sets"][0][0]])) < 30, True)
    check("all are dark when he comes down", len(first["sets"]), 16)
    check("he is brought down once", sum("take" in step for step in plan), 1)
    at, far = None, []
    for step in plan[plan.index(first):]:
        at = step.get("at", at)
        far += [crota.math.dist(at, enemy[1]) for enemy in step.get("enemies", ())]
    print(f"the farthest enemy is {max(far):.0f} m from the lantern")
    check("everybody is near", max(far) < 75, True)
    check("the bridge is there at the end", plan[-1]["sets"][0][1] == crota.BRIDGE and "enemies" not in plan[-1], True)
    door = next(key for key, thing in missions.script(dungeon).items() if thing["Type"] == "HiveDungeon1AnimationDoor")
    check("the last fight opens the exit", (door, {"Status_state": 1}) in plan[-2]["sets"] and "throne" in plan[-2] and (door, crota.OPENED) in plan[-1]["sets"], True)
    check("no more lantern at the exit", "lantern" not in plan[-1] and not plan[-1].get("darkness"), True)
    check("places that courses.py can use as keys", all(isinstance(enemy[1], tuple) for step in plan for enemy in step.get("enemies", ())), True)

    stops = [i for i, step in enumerate(plan) if "altar" in step]
    check("the five altars", [plan[i + 1].get("lantern") for i in stops] == list(range(1, 6)), True)
    if dungeon == 200601:  # the guide to the normal mode: none at the first, then two Rapid-Fire and two Spread
        kinds = [plan[i]["champion"] and crota.CHAMPION.search(plan[i]["champion"][0])[1] for i in stops]
        check("a champion at each altar but the first", kinds == [None, "ROF", "ROF", "AOE", "AOE"], True)
        check("and nowhere else", sum(bool(crota.CHAMPION.search(enemy[0])) for step in plan for enemy in step.get("enemies", ())), 0)
    fresh, other = simfight.session(), simfight.session()
    fresh.dungeon, fresh.strikes.data = dungeon, b"raid"
    timers, advances, counts, placed = [], [], [], []
    fresh.later = lambda seconds, step, call: timers.append(call)
    fresh.held = lambda: advances.append(True)
    clocks, wipes = [], []
    fresh.crew.wipe = lambda: wipes.append(True)
    fresh.reinforce = lambda enemies: fresh.helpers.append(b"champion") if crota.CHAMPION.search(enemies[0][0]) else None  # puzzle fallback when no guardian comes
    buttons = []

    def show(eid, props):
        if eid == b"raid":
            if "afterActiveAltarNum" in props:
                counts.append(props["afterActiveAltarNum"])
            else:
                clocks.append(props["darknessWipeOutConfCountDown"])
        elif "Interact_num" in props:
            buttons.append(props["Interact_num"])

    fresh.set_props = show
    fresh.create_in_space = lambda kind, props, spot, *more: placed.append((kind, spot)) or str(len(placed)).encode()
    groups = [len(plan[i]["runes"]) for i in stops]
    check("rune targets follow the hard level", groups == ([0, 3, 3, 4, 5] if dungeon == 200605 else [0] * 5), True)
    for count, i in enumerate(stops, 1):
        fresh.acts.begin(plan[i])
        cup = fresh.acts.altar
        (kind, spot), = [one for one in placed if one[0] == crota.CUP][-1:]
        check("Chalice beside the altar", 2.9 < crota.math.dist(spot, plan[i]["at"]) < 3.1, True)
        check("the podium is there, without a button", any(kind == "HiveLightAltar" and tuple(at) == plan[i]["at"] for kind, at in placed) and not cup.usable, True)
        fresh.acts.use(cup.eid, other)
        fresh.acts.use(cup.eid)
        check("the team has one carrier", cup.who is other and cup.light == 1, True)
        fresh.acts.dead(other)
        fresh.acts.use(cup.eid)
        timers.pop(0)()
        check("no extra light from a dead carrier", cup.who is fresh and cup.light == 1, True)
        for _ in range(crota.FULL if plan[i]["runes"] else crota.FULL - 1):
            timers.pop(0)()
        if not plan[i]["runes"]:
            check("it waits for the podium", cup.light == crota.FULL and not timers and not cup.ready, True)
            if plan[i]["champion"]:
                fresh.acts.use(cup.podium)
                check("locked while the champion lives", not cup.usable and not cup.ready and cup.champion == b"champion", True)
                fresh.acts.gone(b"champion")
                fresh.helpers.remove(b"champion")
            check("the button is there", cup.usable and buttons[-1] == 1, True)
            fresh.acts.use(cup.podium, other)
            check("only who carries it can place it", cup.ready, False)
            fresh.acts.use(cup.podium)
            check("it stands on the podium", cup.ready and not cup.light and not cup.usable, True)
        if plan[i]["runes"]:
            good = [eid for eid, (_, right) in cup.shots.items() if right]
            wrong = next(eid for eid, (_, right) in cup.shots.items() if not right)
            check("two decoys", len(good), len(plan[i]["runes"]) - 2)
            fresh.acts.hit(wrong, None)
            with patch.object(fresh.crew, "standing", return_value=[fresh, other]):
                fresh.acts.hit(good[0], None, fresh)
                check("the reader needs the other player", len(cup.shots), len(good) + 2)
                for eid in good[:-1]:
                    fresh.acts.hit(eid, None, other)
                    check("used rune cannot count twice", fresh.acts.hit(eid, None, other), False)
                check("one more marked rune needed", cup.ready, False)
                if count != 5:
                    fresh.acts.hit(good[-1], None, other)
            if count == 5:
                fresh.acts.hit(good[-1], None, fresh)
            check("the last hit clears decoys", cup.ready and not cup.shots, True)
        check("he can bring the light to the lantern", cup.lit == [fresh] and len(advances) == count, True)
        fresh.acts.begin(plan[i + 1])
        fresh.acts.use(cup.eid, other)
        check("the altar waits for arrival", len(timers) == int(count > 1) and len(counts) == count - 1, True)
        fresh.acts.begin({})
        if timers:
            timers.pop()()
            check("arrival cancels the timer", clocks[-2:] == [60, 0] and not wipes, True)
        check("one point and no light left", counts == list(range(1, count + 1)) and not cup.lit and cup.eid is None, True)
    if dungeon == 200605:
        fresh.acts.begin(plan[stops[1]])
        cup = fresh.acts.altar
        marks = []
        with patch.object(fresh.crew, "standing", return_value=[fresh, other]), patch.object(
                other, "set_props", side_effect=lambda eid, props: marks.append((eid, other.crew.alone, props))):
            fresh.acts.use(cup.eid, other)
            for _ in range(crota.FULL):
                timers.pop(0)()
            target = next(eid for eid, (_, right) in cup.shots.items() if right)
            check("only the guest reader gets the clue", marks == [(target, True, {"GuideUI_visible": 1})], True)
            with patch.object(fresh, "set_props") as shared:
                fresh.acts.dead(other)
                shared.assert_any_call(target, {"GuideUI_visible": 1})
        fresh.acts.begin({})
        fresh.acts.begin(plan[stops[-1]])
        cup = fresh.acts.altar
        fresh.acts.use(cup.eid)
        for _ in range(crota.FULL):
            timers.pop(0)()
        late = next(iter(cup.shots))
        fresh.acts.begin(plan[stops[-1] + 1])
        check("no late rune after timeout", not cup.shots and not fresh.acts.hit(late, None), True)
        fresh.acts.begin({})
        timers.pop()()
        check("a partial altar earns nothing", len(counts), 5)
    fresh.acts.begin(plan[stops[0]])
    fresh.acts.use(fresh.acts.altar.eid)
    fresh.acts.begin(plan[stops[0] + 1])
    timers.pop()()
    fresh.acts.begin({})
    check("a timeout cannot light a later lamp", not timers and fresh.acts.lamps == 0 and len(counts) == 5, True)
    fresh.acts.begin(plan[stops[0]])
    fresh.acts.use(fresh.acts.altar.eid)
    fresh.acts.over()
    timers.pop()()
    check("leaving cancels a pending fill", fresh.acts.altar is None and not timers and len(advances) == 5, True)
    fresh.acts.begin(plan[stops[0]])
    cup = fresh.acts.altar
    fresh.acts.use(cup.eid)
    for _ in range(crota.FULL - 1):
        timers.pop()()
    fresh.acts.use(cup.eid, other)
    check("after a handoff the receiver can place it at once", cup.who is other and cup.light == 1 and cup.lit == [fresh] and cup.usable, True)
    fresh.acts.use(cup.podium, other)
    check("both have its light", cup.ready and cup.lit == [fresh, other], True)
    fresh.acts.begin(plan[stops[0] + 1])
    for call in timers:
        call()
    timers.clear()
    fresh.acts.begin({})
    check("handoff lights one lamp and clears both buffs", len(advances) == 6 and counts[-1] == 1 and not cup.lit and not cup.light, True)
    fresh.acts.begin(plan[-2])  # the last plate
    throne, last, said = fresh.acts.altar, plan[-2]["throne"], []
    fresh.reinforce = lambda enemies: fresh.helpers.extend(f"{n} of {len(enemies)}".encode() for n in range(len(enemies)))
    throne.say, fresh.helpers = said.append, []
    check("the Knights stop the bridge", sum("Knight" in enemy[0] for enemy in last["stop"]) == 6 and len(last["begin"]) > 5, True)
    fresh.acts.use(throne.button)
    check("nobody has the light yet", throne.on, False)
    fresh.acts.use(throne.eid)
    for _ in range(crota.FULL - 1):
        timers.pop()()
    fresh.acts.use(throne.podium)
    check("placing it goes on with nothing", throne.lit == [fresh] and not throne.on and len(advances) == 6, True)
    fresh.acts.use(throne.button)
    check("the light goes into the plate", throne.on and not throne.lit and len(fresh.helpers) == len(last["begin"]), True)
    timers.pop()()
    check("halfway the bridge stops", len(throne.stops) == len(last["stop"]) and not timers, True)
    for eid in [*throne.stops]:
        check("until all of them are dead", bool(timers), False)
        fresh.acts.gone(eid)
    timers.pop()()
    check("then it is there", len(advances) == 7 and len(said) == 3, True)
    fresh.acts.begin(plan[-1])
    check("nothing stays but the bridge", fresh.acts.altar is None and last["slate"] not in fresh.acts.scene and last["bridge"] in fresh.acts.scene, True)
    timers.clear()
    timed = [step for step in plan if step.get("darkness")]
    check("fifteen crossings in darkness", len(timed), 15)
    other.dungeon, other.crew.host = dungeon, fresh
    fresh.acts.begin(timed[0])
    for player in (fresh, other):
        pace = player.handling.wanted(0)
        check("the whole team feels the darkness", pace.get("incSprintSpeed@add@Darkness@entity") == -0.2
              and pace.get("incFlexibleSpeed@add@Darkness@entity") == -0.2, True)
    fresh.acts.begin({})
    timers.pop()()
    check("arrival removes the penalty", all(not any("@Darkness@" in key for key in player.handling.wanted(0))
                                              for player in (fresh, other)), True)
    fresh.acts.begin(timed[0])
    timers.pop()()
    check("a missed lantern resets the clock after a wipe", len(wipes) == 1 and clocks[-2:] == [60, 60], True)
    fresh.acts.over()
    timers.pop()()
    check("leaving clears the speed penalty", not any("@Darkness@" in key for key in other.handling.wanted(0)), True)
    check("no darkness after leaving", len(wipes) == 1 and not timers and clocks[-1] == 0, True)

for dungeon in crota.CROTA:
    final = missions.plan(dungeon)
    who = collections.Counter(enemy[0] for step in final for enemy in step.get("enemies", ()))
    want = collections.Counter(missions.listed(dungeon))
    who += collections.Counter(enemy[0] for step in final if "beyond" in step for enemy in (*step["beyond"]["crew"], step["beyond"]["soul"]))
    check("Crota: everybody of the game's list but the four Thralls, which float at the end, and he a second time",
          who - want == collections.Counter([crota.BOSS]) and list((want - who).values()) == [4], True)
    first, last = [at for at, step in enumerate(final) if any(enemy[0] == crota.BOSS for enemy in step.get("enemies", ()))]
    chest = next(crota.missions.place(thing) for thing in missions.script(dungeon).values() if thing["Type"] == "UniversalTreasureBox")
    put = [at for at, step in enumerate(final) if "take" in step]
    check("Crota with the Oversoul, the inner arena, Crota again at the end", final[first]["beyond"]["soul"][0] == crota.SOUL and first < put[0] < last == len(final) - 1 and len(put) == 1, True)
    check("he comes back with the health he had", final[first]["until"] == final[last]["starts"], True)
    check("he is put beside the arena, where there is ground", crota.math.dist(final[put[0]]["take"][0], chest) < 45, True)
    check("the last fight is where the chest is", crota.math.dist(final[last]["enemies"][0][1], chest) < 10, True)

for dungeon in crota.CROTA:
    final, things = missions.plan(dungeon), missions.script(dungeon)
    fights = [step for step in final if "swords" in step]
    check("one fight with the shield: Crota outside", len(fights) == 1 and "until" in fights[0] and fights[0]["enemies"][0][0] == crota.BOSS, True)
    check("the sword is in the level script", things[fights[0]["swords"]]["PrefabID"] == crota.RELIC, True)
    crew = [enemy[0] for enemy in fights[0]["beyond"]["crew"]]
    check("behind the portal: four with guns, and the bearer", len(crew) == 5 and crew[-1] == crota.BEARER and crew.count(crota.BEARER) == 1, True)
    check("no Thrall there", any(crota.THRALL.search(kind) for kind in crew), False)
    check("four Thralls float around him at the end", len(final[-1]["eats"]) == 4 and all("Thrall" in serf[0] for serf in final[-1]["eats"]), True)
    check("and he has no shield there", "swords" in final[-1], False)

# The duel: his shield, the sword, and his shield again
session = simfight.session()
session.dungeon, calls, waits = 200604, [], []
cups, props_of = [], []
session.set_props = lambda eid, props: props_of.append((eid, props))


def create(kind, props, place):
    made = cups if kind == crota.CUP else calls
    made.append((props, tuple(place)))
    eid = f"{'cup' if made is cups else 'sword'}{len(made)}".encode()
    session.guids[eid] = 0
    return eid


session.create_in_space = create
session.remove_entity = lambda eid: session.guids.pop(eid, None)
session.later = lambda seconds, step, what: waits.append((seconds, what))
arms = []
crota.strikes.arm = lambda *args, **more: arms.append(True) or "kinetic"
crota.strikes.disarm = lambda *args: arms.append(False)
boss, bearer, soldier = b"crota", b"bearer", b"soldier"
foes = {eid: SimpleNamespace(eid=eid, prefab_id=kind, immune=False, walker=None, pos=(1.0, 2.0, 3.0), bursts=False, dazed=0.0, strike=[])
        for eid, kind in ((boss, crota.BOSS), (bearer, crota.BEARER), (soldier, "Common_Hive_Thrall_Default_Normal"))}
session.enemies.find = foes.get
session.enemies.stop = lambda enemy, alert=False: None
for eid in foes:
    session.full[eid] = session.monsters[eid] = 1e6
hurts = []
session.damage = lambda monster, hit, amount, **more: hurts.append((monster, amount))
lit = []
session.leviathan.buff = lambda eid, number, stacks=1: lit.append((eid, number, stacks))
screens = []
session.entity_call = lambda name, *args, eid=None: screens.append((name, eid))
session.strikes.data = b"raid"
acts, plan = session.acts, missions.plan(200604)
fight = next(step for step in plan if "swords" in step)
acts.duel = duel = crota.Duel(session, fight["swords"], fight["beyond"])
moved, come = [], []
session.teleport = lambda spot, yaw=0.0: moved.append(tuple(spot)) or setattr(session, "position", tuple(spot))


def reinforce(group):
    come.append(group)
    for number, (kind, spot, *_) in enumerate(group):
        eid = f"crew{len(come)}-{number}".encode()
        session.guids[eid], foes[eid] = 0, SimpleNamespace(eid=eid, prefab_id=kind, pos=spot, dazed=0.0, strike=[])
        session.full[eid] = session.monsters[eid] = 100.0
        session.helpers.append(eid)


session.reinforce = reinforce
states = {}
acts.set = lambda key, state, **more: states.__setitem__(key, state) or (acts.scene.pop(key, None) if state == crota.GONE else acts.scene.__setitem__(key, key))
duel.face(boss)
hit = {"hit": True}
check("no sword lies in the hall, but the chalice does", len(calls) == 0 and len(cups) == 1 and lit == [], True)
me, cup = session.avatar_id, duel.cup
duel.use(cup.eid, session)
duel.use(cup.eid, session)
check("he carries it, and it begins to glow", props_of[-1] == (cup.eid, {"carryOwnerID": me.decode()}) and lit == [(me, crota.GROWS, 1)], True)
old = waits[-1][1]
duel.dead(session)
old()
check("he dies: it is back, and the light is gone", cup.light == 0 and props_of[-1] == (cup.eid, {"carryOwnerID": ""}) and lit[-1] == (me, crota.LIGHT, 0), True)
duel.use(cup.eid, session)
for _ in range(crota.FULL):
    waits[-1][1]()
check("full: he is Enlightened, and it is back", lit[-1] == (me, crota.LIGHT, 1) and cup.light == 0 and (me, crota.ENGULFED, 1) in lit, True)
check("that takes a while", crota.FULL * crota.BEAT, 15.0)
check("he has the light", cup.lit == [session], True)
other = crota.Chalice(session, cup.key)
other.lit = [session]
other.leave()
check("who leaves without having used the light loses it", not other.lit and lit[-1] == (me, crota.LIGHT, 0), True)
told = len(lit)
other.leave()
check("that is said once", len(lit), told)


def look():
    """The next time that it is asked where he is."""
    next(what for _, what in reversed(waits) if getattr(what, "func", None) == duel.portal.tick)()


def fetch():
    """In, the Knight, his sword, and out through the right door."""
    cup.lit = [session]
    session.position = (0.0, 0.0, 0.0)
    look()
    session.position = duel.portal.spots[crota.OUTER]
    look()
    knight = next(foes[eid] for eid in duel.portal.there if foes[eid].prefab_id == crota.BEARER)
    duel.gone(knight)
    duel.use(duel.sword, session)
    session.position = duel.portal.spots[duel.portal.right]
    look()


portal, beyond = duel.portal, fight["beyond"]
outer = portal.keys[crota.OUTER]
cup.lit = []
look()
session.position = portal.spots[crota.OUTER]
look()
check("without the light the portal is shut", outer not in acts.scene and not portal.inside, True)
session.position = (0.0, 0.0, 0.0)
cup.lit = [session]
look()
check("with it, it is open", states[outer] == crota.OPENED and not portal.inside, True)
session.position = portal.spots[crota.OUTER]
look()
check("he goes in, and the others are there", portal.inside == [session] and moved[-1] == beyond["to"][0] and come == [beyond["crew"]] and len(portal.there) == 5, True)
check("no door yet", portal.right is None and not any(portal.keys[door] in acts.scene for door in portal.doors), True)
session.position = (0.0, beyond["to"][0][1] - 30, 0.0)
look()
check("who falls is back at the start", session.position == beyond["to"][0], True)
check("a shot does nothing", acts.struck(boss, foes[boss], hit, 100.0), 0.0)
check("others can be shot", acts.struck(soldier, foes[soldier], hit, 100.0), 100.0)
check("what kills him in any case still does", acts.struck(boss, foes[boss], {}, 100.0), 100.0)
duel.strike(boss, hit, 2101, session)
check("no blow without the sword", duel.left, crota.HOLDS)
session.position = (100.0, 2.0, 3.0)
knight = next(foes[eid] for eid in portal.there if foes[eid].prefab_id == crota.BEARER)
duel.gone(foes[portal.there[0]])
check("a soldier leaves no sword", duel.sword is None, True)
duel.gone(knight)
check("the bearer does, where he dies", len(calls) == 1 and calls[0][1] == tuple(knight.pos), True)
duel.use(b"something else", session)
check("he takes only the sword", arms == [], True)
duel.use(duel.sword, session)
duel.use(duel.sword, session)
check("and only once", arms == [True], True)
runes = [states[portal.keys[door]]["runeIndex"] for door in portal.doors]
check("three doors, each with its own rune, and one of them is marked",
      len(set(runes)) == 3 and set(runes) <= set(crota.RUNES) and sum(states[portal.keys[door]]["GuideUI_visible"] for door in portal.doors) == 1, True)
check("and the three bridges", sum(bool(crota.SPAN.match(label)) and portal.keys[label] in acts.scene for label in portal.keys), 3)
session.position = portal.spots[next(door for door in portal.doors if door != portal.right)]
look()
check("a wrong door leads back to the start", bool(portal.inside) and session.position == beyond["to"][0], True)
session.position, there = portal.spots[portal.right], list(portal.there)
look()
check("the right one into the hall, and nobody is left behind", not portal.inside and crota.math.dist(session.position, portal.spots[crota.OUTER]) < 6
      and not any(eid in session.guids or eid in session.helpers for eid in there), True)
check("he still has the sword", duel.own is not None and arms == [True], True)
session.position = (100.0, 2.0, 3.0)
duel.strike(soldier, hit, 2100, session)
check("it cuts a soldier", hurts[-1][0] == soldier and hurts[-1][1] > 0, True)
session.cs_CrotaQTESuccess(b"raid")
check("nothing is won without a clash", duel.kneels, 0.0)


def meet():
    """The next time that it is asked whether he is close."""
    next(what for _, what in reversed(waits) if getattr(what, "func", None) == duel.meet)()


meet()
duel.strike(boss, hit, 2100, session)
check("far away: no clash, and a blow does nothing", duel.clash == 0 and duel.left == crota.HOLDS and not any("SkillLite" in name for name, _ in screens), True)
session.position = (2.0, 2.0, 3.0)
meet()
meet()
check("close to him: one clash", [name for name, eid in screens if eid == me] == ["SkillLite.HandleTotalSkillLiteEventFromRPC"], True)
duel.strike(boss, hit, 2100, session)
check("a blow takes nothing before it is won", duel.left, crota.HOLDS)
session.cs_CrotaQTEFail(b"raid")
session.cs_CrotaQTESuccess(b"raid")
check("lost is lost", duel.kneels, 0.0)
meet()
check("and there is a pause", duel.clash, 0)
check("the pause begins when the client has closed the screen", duel.calm == duel.free + crota.PAUSE, True)
duel.calm = 0.0
meet()
over = next(what for seconds, what in reversed(waits) if seconds == crota.CLASH)
over()
check("a clash ends by itself, and that is lost", duel.clash == 0 and duel.calm > 0, True)
duel.calm = 0.0
meet()
over()
check("the end of an old clash does not touch a new one", duel.clash, 3)
foes[boss].strike = [1]
session.cs_CrotaQTESuccess(b"raid")
check("won: he kneels and does nothing", duel.kneels > 0 and foes[boss].dazed > duel.kneels and foes[boss].strike == [], True)
duel.strike(boss, hit, 2101, session)
check("a blow takes nothing from the shield, the won clash does", duel.left, crota.HOLDS)
meet()
check("no other clash while he kneels", duel.clash, 0)
spend = next(what for _, what in reversed(waits) if getattr(what, "func", None) == duel.spend)
spend()
check("he still kneels: the client shows the screen of the clash", duel.kneels > 0 and foes[boss].dazed > 0, True)
wake = next(what for _, what in reversed(waits) if getattr(what, "func", None) == duel.wake)
wake()
check("he gets up, and the next clash waits for the screen of this one", foes[boss].dazed == 0.0 and duel.kneels == 0.0 and duel.calm == duel.free, True)
check("a used up sword is gone, and half of the shield", duel.left == crota.HOLDS - 1 and duel.own is None and arms == [True, False], True)
check("for another one he needs the light again", duel.sword is None and not cup.lit and lit[-1] == (me, crota.LIGHT, 0), True)
fetch()
check("he has fetched another one", arms == [True, False, True] and len(calls) == 2, True)
spend()
check("the end of the first sword does not touch the second", duel.left == crota.HOLDS - 1 and duel.own is not None, True)
duel.dead(session)
check("he dies: his own weapon, and he has to begin again", arms == [True, False, True, False] and duel.own is None and duel.sword is None and not cup.lit, True)
check("the shield stays as it was", duel.left, crota.HOLDS - 1)
cup.lit = [session]
look()
session.position = portal.spots[crota.OUTER]
look()
duel.dead(session)
check("he dies inside: nobody is there any more, and he is not stuck", not portal.inside and portal.there == [], True)
for stage in ("knight", "loose", "held"):
    cup.lit = [session]
    session.position = portal.spots[crota.OUTER]
    look()
    check("a fresh window " + stage, portal.remaining, crota.RETURN_SECONDS)
    portal.deadline = crota.time.monotonic() + 4.5
    look()
    check("countdown " + stage, portal.remaining, 5)
    if stage != "knight":
        duel.gone(next(foes[eid] for eid in portal.there if foes[eid].prefab_id == crota.BEARER))
    if stage == "held":
        duel.use(duel.sword, session)
        check("armed before the timeout", bool(duel.own), True)
    portal.deadline = crota.time.monotonic()
    look()
    check("returned on timeout " + stage, not portal.inside and not portal.there and portal.deadline is None, True)
    check("no sword or shield credit " + stage, (duel.sword, duel.own, duel.left) == (None, None, crota.HOLDS - 1), True)
fetch()
session.position = (2.0, 2.0, 3.0)
duel.calm = 0.0
meet()
session.cs_CrotaQTESuccess(b"raid")
next(what for _, what in reversed(waits) if getattr(what, "func", None) == duel.spend)()
check("the shield is broken, the sword gone", duel.sword is None and duel.own is None and arms[-1] is False, True)
check("and the light with it", lit[-1] == (session.avatar_id, crota.LIGHT, 0), True)
check("a shot counts now", acts.struck(boss, foes[boss], hit, 100.0), 100.0)
check("it is back after a while, counted from when he can shoot", crota.oversoul.OPEN < waits[-1][0] <= crota.oversoul.OPEN + crota.FREE, True)
waits[-1][1]()
check("and nothing else hurts him again", acts.struck(boss, foes[boss], hit, 100.0), 0.0)
acts.over()
check("he leaves: nothing is left", acts.duel is None and duel.sword is None, True)
check("not even the light", lit[-1][2], 0)
check("and no portal", acts.scene == {}, True)

# Two of them: one at a time has the chalice and the sword, but each his own light
acts.duel = duel = crota.Duel(session, fight["swords"], fight["beyond"])
friend = simfight.session()
friend.avatar_id, friend.position = b"friend", (0.0, 0.0, 0.0)
friend.leviathan.buff = lambda eid, number, stacks=1: lit.append((eid, number, stacks))
friend.teleport = lambda spot, yaw=0.0: setattr(friend, "position", tuple(spot))
friend.entity_call = lambda name, *args, eid=None: screens.append((name, eid))
friend.damage = lambda monster, hit, amount, **more: hurts.append((friend, monster))
friend.crew.host = session
there = [session, friend]
session.crew.standing = session.crew.members = lambda: there
swords = []
crota.strikes.arm = lambda who, *args, **more: swords.append((who, True)) or "kinetic"
crota.strikes.disarm = lambda who, *args: swords.append((who, False))
session.monsters[boss] = 1e6
session.position = (0.0, 0.0, 0.0)
duel.face(boss)
cup, portal = duel.cup, duel.portal


def light(who):
    duel.use(cup.eid, who)
    for _ in range(crota.FULL):
        waits[-1][1]()


duel.use(cup.eid, friend)
duel.use(cup.eid, session)
check("the friend carries it, and nobody takes it from him", cup.who is friend and lit[-1] == (friend.avatar_id, crota.GROWS, 1), True)
late = waits[-1][1]
duel.dead(friend)  # crew.leave says the same
light(session)
state = cup.light, list(cup.lit), cup.turn, len(lit)
late()
check("the friend left with it: the next one can take it, and an old timer does nothing", cup.lit == [session] and state == (cup.light, cup.lit, cup.turn, len(lit)), True)
light(friend)
check("both are Enlightened", cup.lit == [session, friend], True)
duel.dead(friend)
check("the friend leaves with the light, before the sword: only his is gone", cup.lit == [session] and lit[-1] == (friend.avatar_id, crota.LIGHT, 0), True)
duel.use(cup.eid, friend)
check("and the chalice is there for the others", cup.light == 1 and cup.who is friend, True)
duel.dead(friend)
friend.position = portal.spots[crota.OUTER]
look()
check("without the light he does not get in", not portal.inside, True)
light(friend)
session.position = portal.spots[crota.OUTER]
before = len(come)
look()
check("both go in, side by side, and the enemies come once", portal.inside == there and len(come) == before + 1 and session.position != friend.position, True)
knight = next(foes[eid] for eid in portal.there if foes[eid].prefab_id == crota.BEARER)
duel.gone(knight)
cup.lit = [session]
duel.use(duel.sword, friend)
check("without the light he cannot take the sword", duel.own is None, True)
cup.lit, portal.inside = [*there], [session]
duel.use(duel.sword, friend)
check("nor from outside", duel.own is None, True)
portal.inside = [session, friend]
duel.use(duel.sword, friend)
duel.use(duel.sword, session)
check("one of them has the sword", swords == [(friend, True)] and duel.holder is friend, True)
friend.position = portal.spots[portal.right]
look()
check("he goes out, and the other one is still inside", portal.inside == [session] and portal.right is not None, True)
duel.strike(soldier, hit, 2100, session)
check("only he cuts with it", hurts[-1] != (session, soldier) and hurts[-1] != (friend, soldier), True)
duel.strike(soldier, hit, 2100, friend)
check("he does", hurts[-1] == (friend, soldier), True)
friend.position, duel.calm = (2.0, 2.0, 3.0), 0.0
meet()
check("the clash is on his screen", duel.clash > 0 and screens[-1] == ("SkillLite.HandleTotalSkillLiteEventFromRPC", friend.avatar_id), True)
session.cs_CrotaQTEFail(b"raid")
session.cs_CrotaQTESuccess(b"raid")
check("the other one cannot end it", duel.clash > 0 and duel.kneels == 0.0, True)
friend.cs_CrotaQTESuccess(b"raid")
check("he wins it", duel.kneels > 0, True)
next(what for _, what in reversed(waits) if getattr(what, "func", None) == duel.spend)()
check("the sword is used up, his light too, and the other one is out and keeps his", swords[-1] == (friend, False) and cup.lit == [session] and not portal.inside
      and crota.math.dist(session.position, portal.spots[crota.OUTER]) < 6, True)
session.position = portal.spots[crota.OUTER]
look()
duel.gone(next(foes[eid] for eid in portal.there if foes[eid].prefab_id == crota.BEARER))
duel.dead(friend)
check("a friend dies outside: the sword inside stays", duel.sword is not None and portal.inside == [session], True)
duel.dead(session)
check("the last one inside dies: it is gone, and they begin again", duel.sword is None and not portal.inside and portal.there == [], True)
cup.lit = [session, friend]
portal.enter(friend)
deadline = portal.deadline
portal.enter(session)
check("joining does not renew the timer", portal.deadline == deadline, True)
duel.gone(next(foes[eid] for eid in portal.there if foes[eid].prefab_id == crota.BEARER))
duel.use(duel.sword, friend)
friend.position = portal.spots[portal.right]
look()
portal.deadline = crota.time.monotonic()
look()
check("a sword already outside stays with its holder", not portal.inside and duel.holder is friend and bool(duel.own), True)
duel.drop()
third = simfight.session()
third.position, third.teleport = (0.0, 0.0, 0.0), lambda spot, yaw=0.0: setattr(third, "position", tuple(spot))
there.append(third)
for one in there:
    portal.enter(one)
portal.right = portal.doors[0]
for one in there:
    one.position = portal.spots[portal.right]
look()
check("three who go out at once arrive side by side", len({one.position for one in there}) == 3 and not portal.inside, True)
there.remove(third)
acts.over()
check("nothing is left", acts.duel is None and cup.lit == [] and acts.scene == {}, True)

# The end: he eats the Thralls that are left
session = simfight.session()
session.fight, serfs = [b"crota"], [b"one", b"two", b"three"]
session.full[b"crota"], session.monsters[b"crota"] = 1000.0, 400.0
session.monsters.update(dict.fromkeys(serfs, 10.0))
session.set_props = lambda eid, props: None
session.damage = lambda monster, hit, amount, **more: session.monsters.__setitem__(monster, 0)
again = []
session.later = lambda seconds, step, what: again.append(what)
session.monsters[b"one"] = 0.0
crota.meal(session, serfs)
check("one that lives is eaten, and heals him", session.monsters[b"two"] == 0 and session.monsters[b"three"] > 0 and session.monsters[b"crota"] == 450.0, True)
again.pop()()
again.pop()()
check("and then the next, until there is none", session.monsters[b"crota"] == 500.0 and again == [], True)
session.monsters[b"crota"] = 0.0
session.monsters[b"two"] = 10.0
crota.meal(session, serfs)
check("not when he is dead", session.monsters[b"two"], 10.0)

# The sword has the fire button. When it is gone, his own weapon has it again
fresh, sent = simfight.session(), {}
fresh.abilities.known = {"SkillLite_skillData": {}, "Slot_slotData": {0: {"skillID": 1003}}}
fresh.abilities.set = lambda *path, value: sent.__setitem__(path, value)
form = crota.combat.table("SkillLiteTransformData")["Data"][crota.FORM]
crota.strikes.skills(fresh, form, True)
check("with the sword the fire button is one of its blows", sent["Slot_slotData", 0]["skillID"] in form["ReplaceSkills"], True)
crota.strikes.skills(fresh, form, False)
check("without it, the fire button shoots", sent["Slot_slotData", 0] == {"skillID": 1003}, True)
check("and the other buttons of the sword are gone", sent["Slot_slotData", 70] is None, True)

# The hidden chest of the Abyss: a door that opens for who comes near, and a Triumph for each who opens the chest
def hidden_chest(dungeon):
    one, other, made, later, told = simfight.session(), simfight.session(), {}, [], []
    things = missions.script(dungeon)
    ways = [step["secret"] for step in missions.plan(dungeon) if "secret" in step]
    check("every way to a lantern knows the chest", len(ways) == 17 and len(set(ways)) == 1, True)
    door, chest = ways[0]
    for who in (one, other):
        who.dungeon, who.combat.dead, who.position = dungeon, False, (0.0, 0.0, 0.0)
        who.triumphs.happened = lambda event, who=who, **facts: told.append((who, event, facts["interactID"]))
        who.set_props = lambda eid, props, who=who: made[eid].append((who, props))
    one.create_in_space = lambda cls, props, spot, *more: made.setdefault(cls.encode(), [(None, props)]) and one.guids.__setitem__(cls.encode(), 0) or cls.encode()
    one.later = lambda seconds, step, what: later.append(what)
    one.crew.standing = lambda: [one, other]
    secret = crota.Secret(one.acts, door, chest)
    secret.watch()
    check("the door is shut", made[b"Door"][-1][1]["Status_state"] == crota.DOOR_SHUT and len(later) == 1, True)
    secret.use(secret.chest.eid, one)
    check("nobody opens the chest from far away", not told, True)
    other.position = tuple(missions.place(things[door]))
    later.pop()()
    check("somebody is at the door: it opens, once", made[b"Door"][-1][1]["Status_state"] == crota.DOOR_OPENS and not later, True)
    for who in (one, other, other):
        who.position = tuple(missions.place(things[chest]))
        check("the chest is his", secret.use(secret.chest.eid, who), True)
    check("each gets his Triumph, once", told == [(one, "ActiveInteract", 196), (other, "ActiveInteract", 196)], True)
    check("each sees only his own open", [who for who, _ in made[b"TreasureBoxBase"][1:]] == [one, other], True)
    check("other things are none of its business", secret.use(b"something", one), False)


for dungeon in crota.ABYSS:
    hidden_chest(dungeon)

# The Triumphs of a whole team
for dungeon, what, done, lamps, feat in (
        (200601, "lanterns", (5,), 5, "crotaLightLamp"), (200605, "lanterns", (2, 2, 2, 2, 2), 5, "crotaLightLamp"), (200601, "lanterns", (1,), 1, None),
        (200601, "lanterns", (5, 1), 5, None), (200601, "lanterns", (4,), 4, None), (200605, "lanterns", (2, 2, 2, 2, 1, 1), 5, "crotaLightLamp"),
        (200602, "bearers", (0, 7), 0, "crotaKillSwordman"), (200606, "bearers", (1, 6), 0, None), (200602, "bearers", (0, 0), 0, None),
        (200603, "singers", (1, 2), 0, "crotaKillWizard"), (200607, "singers", (0, 3), 0, None), (200603, "bearers", (3,), 0, None), (200604, "bearers", (3,), 0, None)):
    check(f"{what} {done} in {dungeon}", crota.feat(dungeon, [collections.Counter({what: n}) for n in done], lamps) == feat, True)

# Ir Yut has both shades in both forms. The list of the normal form leaves them out.
for dungeon in (200603, 200607):
    plan = missions.plan(dungeon)
    fight = plan[-1]
    guards = fight.get("wards", [])
    who = collections.Counter(enemy[0] for step in plan for enemy in (*step.get("enemies", ()), *(
        enemy for _, group, *_ in (*step.get("help", ()), *step.get("wards", ())) for enemy in group if dungeon == 200607 or enemy[0] != crota.PHANTOM), *(
        enemy for group in step.get("song", {}).values() for enemy in group if dungeon == 200607)))  # the list of the normal form leaves those out
    check("Ir Yut: original roster", who == collections.Counter(missions.listed(dungeon)), True)
    check("no empty fights", all(step["enemies"] for step in plan if "enemies" in step), True)
    check("four reinforcement waves", len(fight["help"]), 4)
    check("both forms have rounds, which begin with two Shinka Zealots", "ir_yut" in fight and len(fight["zealots"]), 2)
    check("both forms have the shades", len(guards), 1)

_, pair, _ = guards[0]
check("missing phantom data keeps the original fight", crota.ir_yut([fight]) == [fight], True)
spots = {tuple(missions.place(thing)) for thing in missions.script(200607).values() if thing.get("PrefabID") == crota.PHANTOM}
check("the two original phantoms", len(pair) == 2 and {enemy[1] for enemy in pair if enemy[0] == crota.PHANTOM} == spots, True)
session = simfight.session()
boss = b"ir_yut"
enemies = {boss: SimpleNamespace(eid=boss, prefab_id=crota.WIZARD, immune=False)}
fresh, shown = simfight.session(), []  # the plate of the Abyss: its step begins, and standing there counts
fresh.dungeon, fresh.position = crota.ABYSS[0], (0.0, 0.0, 0.0)
fresh.later = lambda *what: None
fresh.create_in_space = lambda cls, props, spot, *more: b"plate"
fresh.start_node = lambda kind, quest, text, **more: shown.append((quest, text))
stand = next(step for step in missions.plan(crota.ABYSS[0]) if "zone" in step)
fresh.acts.begin(stand)
check("the step with the plate begins, with its words", shown[-1:] == [(fresh.quest, missions.GO)], True)
fresh.set_props = fresh.list_append = fresh.list_pop = lambda *what: None
fresh.position = tuple(fresh.acts.zone.spot)
check("he stands on the plate: not yet", fresh.acts.zone.tick(100.0), False)
check("he has stood there long enough", fresh.acts.zone.tick(100.0 + crota.STAND), True)

session.fight, session.full[boss], session.helpers = [boss], 100.0, [b"other"]
session.enemies.find = enemies.get


def spawn(group):
    for number, (kind, *_) in enumerate(group):
        eid = str(number).encode()
        enemies[eid] = SimpleNamespace(eid=eid, prefab_id=kind)
        session.helpers.append(eid)


session.reinforce = spawn
acts = session.acts
acts.step, acts.wards, acts.cries = fight, list(guards), []
timers, told = [], []
session.later = lambda delay, step, callback: timers.append((delay, callback))
session.crew.wipe = lambda: told.append("wipe")
session.entity_call = lambda name, *what, eid=None: told.append(what[0]) if name == "ShowTipsByMessageID" else None


class Choir:  # the runes, the swords and the Wizards: tools/test_deathsingers.py
    TITLE = ""

    def __init__(self, session, crew, rounds):
        self.rounds, self.left = rounds, False

    def gone(self, enemy):
        self.rounds.gone(enemy.eid)

    def leave(self):
        self.left = True


def due(seconds):
    return next(what for delay, what in reversed(timers) if delay == seconds)


with patch.object(deathsingers, "Song", Choir):
    session.monsters[boss] = 100.0
    rounds = acts.rounds = deathsingers.Rounds(acts)
    long = deathsingers.WINDOW * 3
    check("one can hurt her, alone for three times as long", (told, enemies[boss].immune, timers[-1][0]) == ([deathsingers.VULNERABLE], False, long), True)
    session.monsters[boss] = acts.hurt(boss, 0.0)
    check("a lethal hit stops at half health", session.monsters[boss], 50.0)
    check("only the shades protect her", acts.guards == {b"0", b"1"} and enemies[boss].immune and told[-1] == deathsingers.SHADES, True)
    acts.gone(b"0")
    check("one still protects her", enemies[boss].immune, True)
    session.damage(boss, {}, 1000.0)
    check("a hit while shielded does no damage", session.monsters[boss], 50.0)
    acts.gone(b"1")
    check("vulnerable despite other helpers, and the time has gone on", (enemies[boss].immune, len(timers)) == (False, 1), True)
    check("no second shield", acts.hurt(boss, 0.0), 0.0)
    session.monsters[boss], first, session.helpers = 30.0, due(long), [b"other"]
    first()
    song = acts.duel
    check("the time is over: she sings again, and nobody dies", (told[-1], enemies[boss].immune, type(song)) == (deathsingers.AGAIN, True, Choir), True)
    check("two Zealots first", len(rounds.zealots), 2)
    check("she keeps her health", session.monsters[boss], 30.0)
    rounds.silent()
    check("the choir is dead: she is about to be vulnerable", song.left and acts.duel is None and told[-1] == deathsingers.ABATED and
          enemies[boss].immune, True)
    rounds.silent()
    check("that counts once", told.count(deathsingers.ABATED) == 2 and rounds.turn == 3, True)
    due(deathsingers.SOON)()
    check("and then she is", told[-1] == deathsingers.VULNERABLE and not enemies[boss].immune, True)
    turn = rounds.turn
    first()
    check("the clock of the first round does not end this one", rounds.vulnerable and rounds.turn == turn, True)
    session.monsters[boss] = 0
    due(long)()
    check("defeating her beats the clock", rounds.vulnerable and acts.duel is None and "wipe" not in told, True)

    session.monsters[boss], acts.wards, session.helpers = 81.0, list(guards), []
    rounds = acts.rounds = deathsingers.Rounds(acts)
    acts.guard()
    due(long)()
    rounds.silent()
    due(deathsingers.SOON)()
    check("shades who are left still protect her in the next round", enemies[boss].immune, True)
    acts.gone(b"1")
    acts.gone(b"0")
    check("until they are dead", enemies[boss].immune, False)
simfight.done()
