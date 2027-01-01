"""The runes, the locks and the choir before Ir Yut (server/deathsingers.py), without the game."""
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import simfight  # noqa: E402  (it loads the server's modules in the right order)
import crota  # noqa: E402
import deathsingers  # noqa: E402
import missions  # noqa: E402


def check(name, got, want):
    simfight.check(name, float(got), float(want))


things = missions.script(200607)
if not things:
    print("the level script is missing: nothing to test")
    sys.exit(0)
plan = missions.plan(200607)
gate, *rooms = deathsingers.locks(things)
check("the lock of the Chalice has four chains and its seven doors", (len(gate["chains"]), len(gate["doors"])) == (4, 7), True)
check("there are seven rooms", len(rooms), 7)
check("each has three runes, a door and a Wizard of its own", all(len(room["shots"]) == 3 and room["doors"] for room in rooms) and
      len({room["singer"] for room in rooms}) == 7, True)
songs = [step for step in plan if "song" in step]
check("the song is there once, before Ir Yut", len(songs) == 1 and plan.index(songs[0]) < next(
    at for at, step in enumerate(plan) if step.get("enemies") and step["enemies"][0][0] == crota.WIZARD), True)
crew = songs[0]["song"]
check("seven Knights with runes and the bearers come for it, not in a fight", len(crew[deathsingers.KNIGHT]) == 7 and crew[crota.BEARER] and not any(
    enemy[0] in crew for step in plan for enemy in step.get("enemies", ())), True)
check("Ir Yut still has her two phantoms", any("wards" in step for step in plan), True)
check("the normal form has it, too", sum("song" in step for step in missions.plan(200603)), 1)

fresh, shown = simfight.session(), []  # the step itself begins, as in the game
fresh.dungeon, fresh.position = 200607, (0.0, 0.0, 0.0)
fresh.create_in_space = lambda cls, props, spot, *more: f"{cls} {spot}".encode()
fresh.start_node = lambda kind, quest, text, **more: shown.append(text)
fresh.later = lambda *what: None
fresh.acts.begin(songs[0])
check("the step with the choir begins, with its words", shown[-1:] == [missions.GO], True)
check("and the song with it", type(fresh.acts.duel).__name__ == "Song", True)

session = simfight.session()
session.dungeon, waits, made, props_of, calls = 200607, [], [], {}, []


def create(kind, props, place):
    eid = f"{kind}{len(made)}".encode()
    made.append((kind, eid, props, tuple(place)))
    session.guids[eid] = 0
    return eid


session.create_in_space = create
session.remove_entity = lambda eid: session.guids.pop(eid, None)
session.set_props = lambda eid, props: props_of.setdefault(eid, {}).update(props)
session.later = lambda seconds, step, what: waits.append((seconds, what))
session.entity_call = lambda name, *args, eid=None: calls.append((name, eid))
session.leviathan.buff = lambda eid, number, stacks=1: None
arms, foes, ended = [], {}, []
crota.strikes.arm = lambda *args, **more: arms.append(True) or "kinetic"
crota.strikes.disarm = lambda *args: arms.append(False)
session.enemies.find = foes.get
session.held = lambda: ended.append(True)


def reinforce(group):
    for kind, spot, *_ in group:
        eid = f"enemy{len(foes)}".encode()
        foes[eid] = SimpleNamespace(eid=eid, prefab_id=kind, pos=spot)
        session.guids[eid], session.full[eid], session.monsters[eid] = 0, 100.0, 100.0
        session.helpers.append(eid)


def damage(monster, hit, amount, **more):
    session.monsters[monster] -= song.session.acts.struck(monster, foes[monster], hit, amount)
    if session.monsters[monster] <= 0:
        die(monster)


def die(monster):
    song.gone(foes[monster])


def there(kind):
    return [eid for eid, foe in foes.items() if foe.prefab_id == kind][-1]


session.reinforce, session.damage = reinforce, damage
friend = SimpleNamespace(avatar_id=b"friend", leviathan=session.leviathan, combat=session.combat, damage=damage)  # a second player of the team
acts = session.acts
acts.duel = song = deathsingers.Song(session, crew)
shut = [key for lock in (gate, *rooms) for key in lock["doors"]]
check("all doors are shut", all(key in acts.scene for key in shut), True)


def now():
    """The room that is next."""
    return song.rooms[0]


def rune():
    """The Knight dies, and he takes the rune."""
    die(there(deathsingers.KNIGHT))
    eid = now().rune
    song.use(eid, session)
    return eid


eid = rune()
check("he carries the rune, and the lock shows three with his among them", props_of[eid]["carryOwnerID"] == session.avatar_id.decode() and
      len(now().shots) == 3 and list(now().shots.values()).count(now().index) == 1, True)
check("each rune at the lock has a model: else the client does not show it", all(
    props["charid"] == crota.RUNE_MODEL for kind, _, props, _ in made if kind == deathsingers.SHOT), True)
wrong = next(thing for thing, index in now().shots.items() if index != now().index)
check("a wrong one does nothing but a sound", acts.hit(wrong, None) and calls[-1] == ("RuneHitFailure", wrong) and song.total - song.locked() == 0, True)
session.combat.dead = False
song.dead(friend)
check("another one dies: he keeps the rune", now().holding and len(now().shots) == 3, True)
song.dead(session)
check("he dies: the rune lies there again, and the lock is dark", now().rune is not None and not now().holding and not now().shots, True)
song.use(now().rune, session)
acts.hit(next(thing for thing, index in now().shots.items() if index == now().index), None)
check("the gate is open, and the Chalice there", not any(key in acts.scene for key in (*gate["doors"], *gate["chains"])) and song.cup.eid is not None, True)
check("the rooms are still shut", all(key in acts.scene for room in rooms for key in room["doors"]), True)
for turn in range(deathsingers.ROOMS):
    rune()
    acts.hit(next(thing for thing, index in now().shots.items() if index == now().index), None)
    singer = now().singer
    check("the room is open: a Wizard, whom a shot does not hurt", foes[singer].prefab_id == deathsingers.SINGER and
          acts.struck(singer, foes[singer], {"hit": True}, 50.0) == 0.0, True)
    die(there(crota.BEARER))
    song.use(song.swords[0].sword, session)
    check("without the light he cannot take the sword", song.held_by(session) is None, True)
    lay = song.swords[0].sword
    next(what for seconds, what in reversed(waits) if seconds == deathsingers.LIES)()
    check("nobody takes it for a while: it lies where the script has the bearer", song.swords[0].sword != lay and
          made[-1][3] in {tuple(one[1]) for one in crew[crota.BEARER]}, True)
    song.cup.lit = [session]
    song.use(song.swords[0].sword, session)
    if turn == 1:
        song.dead(session)
        check("he dies with the sword: another bearer comes, the Wizard is still there", not song.swords and now().singer == singer, True)
        die(there(crota.BEARER))
        song.cup.lit = [session]
        song.use(song.swords[0].sword, session)
    if turn == 2:
        song.cup.lit.append(friend)
        song.use(song.swords[0].sword, friend)
        song.strike(singer, {"hit": True}, 2101, friend)
        check("only one of them has the sword, and only his blows count", song.held_by(friend) is None and session.monsters[singer] == 100.0, True)
        song.dead(friend)
        check("another one dies: the sword stays where it is", song.held_by(session) is not None and song.cup.lit == [session], True)
    song.strike(singer, {"hit": True}, 2101, session)
    check("a heavy blow takes half of its health", session.monsters[singer], 50.0)
    song.strike(singer, {"hit": True}, 2100, session)
    song.strike(singer, {"hit": True}, 2100, session)
    check("it is dead, and the sword used up", singer not in {room.singer for room in song.rooms} and not song.swords and not song.cup.lit, True)
check("not over before the third", len(ended), 0)
waits[-1][1]()
check("after the third Wizard it goes on", len(ended), 1)
# the normal form: four Knights, four runes at the gate, one for each chain
session.dungeon, waits[:], ended[:] = 200603, [], []
things, acts.scene = missions.script(200603), {}
gate, *rooms = deathsingers.locks(things)
crew = next(step for step in missions.plan(200603) if "song" in step)["song"]
check("its Knights and bearers are those of the level script", (len(crew[deathsingers.KNIGHT]), len(crew[crota.BEARER])) == (7, 6), True)
told = []
crota.strikes.objective = lambda player, node, title, text, done, total: told.append((text, done, total))
acts.duel = song = deathsingers.Song(session, crew)
check("he is told what to do", told == [("Kill the Knight with the rune.", 0, 7)], True)
check("the four runes show from the start, all different", len(song.signs) == 4 == len(set(song.signs.values())) and all(key in acts.scene for key in song.signs), True)
for left in (3, 2, 1, 0):
    check("the rune of the Knight is one of them", now().index in song.signs.values(), True)
    rune()
    check("the lock shows those that are left", len(now().shots), left + 1)
    for wrong in [thing for thing, index in now().shots.items() if index != now().index]:
        acts.hit(wrong, None)
    check("wrong ones open nothing", len(song.signs), left + 1)
    if left == 3:
        song.dead(session)
        check("he dies: the runes at the gate stay", len(song.signs) == 4 and not now().shots and all(key in acts.scene for key in song.signs), True)
        song.use(now().rune, session)
    acts.hit(next(thing for thing, index in now().shots.items() if index == now().index), None)
    check("one chain less", sum(key in acts.scene for key in gate["chains"]), left)
    check("the Chalice only when all are open", (song.cup.eid is not None) == (not left) == (not any(key in acts.scene for key in gate["doors"])), True)
rune()
check("a room has only the right rune", list(now().shots.values()) == [now().index], True)
acts.hit(next(iter(now().shots)), None)
check("and its Wizard", foes[now().singer].prefab_id == deathsingers.SINGER, True)
told.clear()
song.watch()
check("the four at the gate are done, this one when she is dead", told == [("Kill the Knight who carries a sword.", 4, 7)], True)
song.leave()
# She lives when her time is over: the same once more, in the middle of her fight
fight = next(step for step in missions.plan(200603) if "ir_yut" in step)
check("her fight knows the choir and the two Zealots", fight["choir"] == crew and len(fight["zealots"]), 2)
over = []
rounds = SimpleNamespace(zealots={b"one", b"two"}, step=fight, silent=lambda: over.append(True))
rounds.gone = lambda monster: monster in rounds.zealots and (rounds.zealots.discard(monster) or not rounds.zealots)
before, made[:] = len(foes), []
busy = rooms[2]
session.position = tuple(missions.place(things[busy["singer"]]))
acts.scene = {}
told.clear()
acts.duel = song = deathsingers.Song(session, crew, rounds)
check("first the Zealots", told == [("Defeat the Shinka Zealots.", 0, 2)] and len(foes) == before, True)
check("the gate is open, and the Chalice there", not any(key in acts.scene for key in (*gate["doors"], *gate["chains"])) and song.cup.eid is not None, True)
check("nobody is shut in", not any(key in acts.scene for key in busy["doors"]) and
      busy["singer"] not in {lock["singer"] for lock in (*song.locks, *(room.lock for room in song.rooms))}, True)
check("three rooms", song.locked() == song.total == 3, True)
song.gone(SimpleNamespace(eid=b"one", prefab_id="", pos=(0, 0, 0)))
check("one of them is not enough", len(foes), before)
song.gone(SimpleNamespace(eid=b"two", prefab_id="", pos=(0, 0, 0)))
check("then the first Knight with a rune", foes[there(deathsingers.KNIGHT)].prefab_id == deathsingers.KNIGHT and len(foes) == before + 1, True)
for turn in range(deathsingers.ROOMS):
    rune()
    acts.hit(next(thing for thing, index in now().shots.items() if index == now().index), None)
    die(there(crota.BEARER))
    song.cup.lit = [session]
    song.use(song.swords[0].sword, session)
    singer = now().singer
    song.strike(singer, {"hit": True}, 2101, session)
    song.strike(singer, {"hit": True}, 2101, session)
waits[-1][1]()
check("after three Wizards she can be hurt again", len(over), 1)
song.leave()
waits.clear()
song.watch()
check("its lines are over", not waits, True)
# The harder form for six: three rooms at once, and ten seconds for all three Wizards
session.dungeon, waits[:], made[:], ended[:], calls[:] = 200607, [], [], [], []
things, acts.scene = missions.script(200607), {}
gate, *rooms = deathsingers.locks(things)
crew = next(step for step in missions.plan(200607) if "song" in step)["song"]
falls = []


def player(name):
    one = simfight.session()
    one.combat.dead, one.position = False, (0.0, 0.0, 0.0)
    one.avatar_id, one.leviathan, one.damage = name.encode(), session.leviathan, damage
    return one


team = [session, *(player(f"p{number}") for number in range(5))]
session.crew.members = session.crew.standing = lambda: team
session.crew.wipe = lambda: (falls.append(True), [song.dead(one) for one in team])


def begins():
    """The gate opens, and the first three Knights and bearers are there."""
    acts.duel = song = deathsingers.Song(session, crew)
    globals()["song"] = song
    rune()
    acts.hit(next(thing for thing, index in now().shots.items() if index == now().index), None)
    return song


def fetch(runes, swords):
    for room, one in zip(song.rooms, runes):
        if room.knight:
            die(room.knight)
        song.use(room.rune, one)
    for bearer in [*song.coming]:
        die(bearer)
    for sword, one in zip([*song.swords], swords):
        song.cup.lit.append(one)
        song.use(sword.sword, one)


def shoot(room):
    return acts.hit(next(thing for thing, index in room.shots.items() if index == room.index), None)


def slay(room, who):
    singer = room.singer
    song.strike(singer, {"hit": True}, 2101, who)
    song.strike(singer, {"hit": True}, 2101, who)


song = begins()
check("three rooms, Knights and bearers at once", len(song.rooms) == len({room.knight for room in song.rooms}) == len(song.coming) == 3, True)
fetch(team[:1], [])
song.cup.lit.append(team[0])
song.use(song.swords[0].sword, team[0])
check("who has a rune gets no sword", song.held_by(team[0]) is None, True)
check("he is told to wait for the others", "Shoot only when" in song.next(team[0])[0], True)
fetch(team[:3], team[3:])
check("six hands, six things", all(song.carries(one) for one in team[:3]) and all(song.held_by(one) for one in team[3:]), True)
song.use(song.rooms[1].rune, team[3])
check("who has a sword gets no rune", song.carries(team[3]) is None, True)
check("each rune is at one door only", sorted(index for room in song.rooms for index in room.shots.values() if index in {one.index for one in song.rooms}) ==
      sorted(room.index for room in song.rooms), True)
check("now he may shoot, and no clock runs yet", song.ready() and song.song is None, True)
three = [*song.rooms]
told.clear()
crota.strikes.objective = lambda player, node, title, text, done, total, *more, seconds=0.0: told.append(seconds)
shoot(three[0])
check("the first door begins the Deathsong: ten seconds", told[-1:] == [deathsingers.SINGS] and ("ShowTipsByMessageID", session.avatar_id) in calls, True)
clock = next(what for seconds, what in waits if seconds == deathsingers.SINGS)
shoot(three[1])
shoot(three[2])
check("one clock for all", told.count(deathsingers.SINGS), 1)
for room, one in zip(three, team[3:]):
    slay(room, one)
check("all three in time: it goes on", song.song is None and not song.rooms and not song.swords and not falls, True)
clock()
check("and the clock does nothing more", not falls, True)
waits[-1][1]()
check("after one round it is over", len(ended), 1)
song.leave()

waits.clear()
song = begins()
fetch(team[:3], team[3:])
three = [*song.rooms]
shoot(three[0])
slay(three[0], team[3])
shoot(three[1])
alive = three[1].singer
next(what for seconds, what in waits if seconds == deathsingers.SINGS)()
check("too late: the team dies", len(falls), 1)
check("the Wizards who live are gone, and their doors are shut again", alive not in session.guids and len(song.rooms) == 2 and all(
    key in acts.scene for room in song.rooms for key in room.lock["doors"]), True)
check("new Knights bring their runes", all(room.knight in session.guids and not room.holding for room in song.rooms) and song.song is None, True)
del team[3:]
fetch(team[:1], team[1:])
check("half of them have left: whoever is there can go on", song.carries(team[0]) is not None, True)
last = [*song.rooms]
shoot(last[0])
check("with too few of them there is no clock", song.song is None, True)
song.leave()

team[:] = [session, *(player(f"q{number}") for number in range(3))]
song = begins()
check("four of them: two rooms at once", len(song.rooms), 2)
fetch([], team[2:])
del team[:2]
check("only those with a sword are left", all(song.held_by(one) for one in team), True)
song.unstick()
check("one of them has his hands free for the runes", sum(song.held_by(one) is not None for one in team), 1)
song.leave()
team[:] = [session, player("r")]
song = begins()
check("two of them: one after the other, and no clock", len(song.rooms) == 1 and not song.clocked, True)
song.leave()
simfight.done()
