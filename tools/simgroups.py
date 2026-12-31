"""Several groups at the same time, without the game: do they stay apart? Simulated players (tools/simplayers.py) come into a server that this script
runs itself, on a save of its own under runtime/load/, over loopback only.

    python -I tools/simgroups.py missions    # two fireteams of six in the same raid and two of three in the same strike, others in Haven: 6 minutes
    python -I tools/simgroups.py world       # 70 in Haven, then 40 in the zone of a public event, which two of the copies play: 2 minutes

The script moves the players and does the damage; nothing hurts them. What it checks is printed as "ok" or "BAD"; it ends with 1 if something is wrong.
Needs the game tables and level scripts in runtime/ (docs/load.md)."""
import argparse
import asyncio
import builtins
import math
import os
import subprocess
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, os.path.join(ROOT, "server"))
RAID, STRIKE = 1010101, 1010201  # ActivityRuleData
EVENT = 9000101  # PE1: three circles to hold
COUNT = {"missions": 24, "world": 70}
OUT = 40  # how many of them go to the public event
MUCH = 1e9
wrong = []


def check(what, ok, *more):
    print("ok  " if ok else "BAD ", what, *more, flush=True)
    if not ok:
        wrong.append(what)
    return ok


async def until(what, seconds):
    end = time.monotonic() + seconds
    while not what() and time.monotonic() < end:
        await asyncio.sleep(0.2)
    return bool(what())


def name(one):
    return one.avatar["name"]


def there(one):
    return one.arrived and one.settled


def seen(one):
    """The names of those whom he has on his screen."""
    return {name(other) for other in one.others.shown.values() if other is not one.others.ghost}


def names(those, but=None):
    return {name(one) for one in those if one is not but}


class Trial:
    def __init__(self, proto):
        self.proto = proto

    def everybody(self):
        those = [one for one in self.proto.sessions.values() if not one.over and one.avatar_id]
        return sorted(those, key=lambda one: int(one.avatar["roleid"]))

    async def feet(self):
        """What a client says when it stands in a new place. The simulated ones only say it at their login."""
        since = {}
        while True:
            for one in self.everybody():
                if not there(one) and time.monotonic() - since.setdefault((one, one.space_id), time.monotonic()) > 1.5:
                    del since[one, one.space_id]
                    one.cs_Space__OnTeleportDone(one.avatar_id, False)
                    one.cs_Space__OnTeleportDoneSec(one.avatar_id, False)
                    if one.dungeon:
                        one.gets_somewhere()
            await asyncio.sleep(0.2)

    async def team(self, those):
        first = those[0]
        for one in those[1:]:
            first.cs_Team__RequestInvitePlayer(first.avatar_id, one.avatar_id.decode(), int(one.avatar["roleid"]), 0)
            await asyncio.sleep(0.1)
            one.cs_Team__AcceptBeInvited(one.avatar_id, first.avatar_id.decode())
            await asyncio.sleep(0.1)
        check("fireteam of " + name(first), self.is_team(those))

    @staticmethod
    def is_team(those):
        return all(set(one.strikes.fireteam.mates()) == set(those) - {one} for one in those)

    # ---- missions ----
    async def missions(self):
        everybody = self.everybody()
        self.teams = {"A": everybody[0:6], "B": everybody[6:12], "C": everybody[12:15], "D": everybody[15:18]}
        self.other = {"A": "B", "B": "A", "C": "D", "D": "C"}
        teams, rest, games = self.teams, everybody[18:], {"A": RAID, "B": RAID, "C": STRIKE, "D": STRIKE}
        self.won, self.tries, self.hurt, strangers = {one: [] for one in everybody}, 0, [], set()
        for one in everybody:
            one.combat.wound = lambda *args, **more: None

            def won(game, right, *args, one=one, old=one.rewards.won, **more):
                self.won[one].append((game, bool(right)))
                return old(game, right, *args, **more)
            one.rewards.won = won
        for those in teams.values():
            await self.team(those)
        for key, those in teams.items():
            those[0].strikes.enter(games[key], those[1:])
        check("all are in", await until(lambda: all(there(one) and one.dungeon for those in teams.values() for one in those), 60))
        await asyncio.sleep(3)
        check("four missions", len({those[0].space_id for those in teams.values()}) == 4, [those[0].dungeon for those in teams.values()])
        for key, those in teams.items():
            check(key + " together", len({one.space_id for one in those}) == 1 and set(those[0].crew.members()) == set(those))
        await asyncio.sleep(2)
        check("each sees his own", all(seen(one) == names(those, one) for those in teams.values() for one in those))

        async def guard():
            while True:
                for those in teams.values():
                    strangers.update((name(one), *sorted(seen(one) - names(those))) for one in those
                                     if one.dungeon and there(one) and seen(one) - names(those))
                home = names(one for one in everybody if not one.dungeon)
                strangers.update((name(one), *sorted(seen(one) - home)) for one in rest if seen(one) - home)
                await asyncio.sleep(0.5)
        task = asyncio.create_task(guard())
        await asyncio.gather(*map(self.play, teams))
        await asyncio.sleep(3)
        task.cancel()
        check("nobody saw a stranger", not strangers, sorted(strangers)[:4])
        check("hits on the enemies of another group do nothing", self.tries and not self.hurt, self.tries, self.hurt[:4])
        for key, those in teams.items():
            check(key + ": one reward each, of their own mission", all(self.won[one] == [(games[key], True)] for one in those))
        check("no reward for those in Haven", not any(self.won[one] for one in rest))
        check("still the same fireteams", all(map(self.is_team, teams.values())))
        check("in Haven all see each other again", await until(lambda: all(seen(one) == names(everybody, one) for one in everybody), 20))

    async def play(self, key):
        """One group, from the first step to the way home."""
        those, begin = self.teams[key], time.monotonic()
        host = those[0]
        while not host.strikes.done and 0 <= host.step < len(host.story):
            number = host.step
            step = host.story[number]

            def goes_on():
                return host.step != number or host.strikes.done
            await self.act(key, step, goes_on)
            if "hold" in step and not await until(goes_on, 8):  # what is asked for there is not played here: its time is over at once
                host.held()
            if not await until(goes_on, 18):
                return check(key + " goes on", False, "step", number, list(step)[:5])
            await asyncio.sleep(0.3 if key in "AC" else 0.8)  # so that they are at different places
        check(key + " is done", host.strikes.done, len(host.story), "steps in", round(time.monotonic() - begin), "s")
        await asyncio.sleep(4)
        for one in those:
            if box := one.strikes.box and one.strikes.things.get(one.strikes.box):
                one.cs_Interact__OnInteractEnd(box, 0)
        await asyncio.sleep(2)
        for one in those:
            if one.dungeon:
                one.strikes.exit()
        check(key + " is home", await until(lambda: all(not one.dungeon and there(one) for one in those), 60))

    async def act(self, key, step, goes_on):
        those = self.teams[key]
        host, last, acts = those[0], those[-1], those[0].acts
        if "paired" in step:
            for _ in range(4):
                host.teleport(tuple(step["paired"]), 0.0)
                for one in those[1:]:
                    one.teleport(tuple(step["at"]), 0.0)
                await asyncio.sleep(0.6)
                if goes_on():
                    break
        elif "go" in step:
            for one in those:
                one.teleport(tuple(step["at"]), 0.0)
        elif "zone" in step and acts.zone:
            x, y, z = acts.zone.spot
            for number, one in enumerate(those):
                one.teleport((x + 1.2 * (number - 1), y + 0.15, z), 0.0)
            for _ in range(20):
                await asyncio.sleep(3)
                if goes_on() or not acts.zone:
                    break
                for eid in [eid for eid in host.helpers if host.monsters.get(eid, 0) > 0]:
                    last.damage(eid, {}, MUCH)
        elif "key" in step:
            last.cs_Interact__OnInteractEnd(acts.key, 0)
        elif "breaks" in step:
            if gun := next((eid for eid in host.helpers if "Vandal_Cannon" in (host.enemies.find(eid).prefab_id or "")), None):
                last.damage(gun, {}, MUCH)
                await asyncio.sleep(0.6)
            if acts.cannons:
                last.cs_Interact__OnInteractEnd(next(iter(acts.cannons)), 0)
            for eid in list(acts.things):
                acts.hit(eid, lambda kind: MUCH, last)
        elif "fight" in step:
            theirs = self.teams[self.other[key]][0]
            for eid in list(theirs.fight or ()):
                was, self.tries = theirs.monsters.get(eid), self.tries + 1
                last.damage(eid, {}, MUCH)
                if theirs.monsters.get(eid) != was or eid in host.fight:
                    self.hurt.append((key, eid))
            for number, eid in enumerate(list(host.fight)):
                those[number % len(those)].damage(eid, {}, MUCH)

    # ---- the open world ----
    async def world(self):
        import combat
        import copies
        import fights
        import publicevents
        everybody, hit = self.everybody(), {combat.KEY_HIT_POS: [0, 0, 0]}

        def split(those):
            return {number: [one for one in those if copies.number(one) == number] for number in sorted(set(map(copies.number, those)))}

        def apart(those):
            return all(seen(one) == names(some, one) for some in split(those).values() for one in some)
        havens, most = split(everybody), copies.size(everybody[0].spaceno)
        check("Haven", len(havens) == math.ceil(len(everybody) / most) and max(map(len, havens.values())) <= most, {n: len(some) for n, some in havens.items()})
        check("each sees those of his Haven only", await until(lambda: apart(everybody), 10))
        full, other = max(havens.values(), key=len)[0], min(havens.values(), key=len)[0]
        await self.team([full, other])
        check("to a friend in a full one: no", copies.join(other, full) is False)
        check("the friend comes over", copies.join(full, other) and await until(lambda: name(full) in seen(other) and name(other) in seen(full), 20))

        row = publicevents.destination(EVENT)
        place, out = row["bubbleID"], [one for one in everybody if one not in (full, other)][:OUT - 2]
        out[10:10] = full, other  # one after the other: if the copy is full in between, they are not together
        for one in out:
            one.conditions.unlocked = lambda *args, **more: True
            one.combat.wound = lambda *args, **more: None
            one.enter_space(place, list(row["pos"]), 0.0)
            await asyncio.sleep(0.05)
        check("in the zone", await until(lambda: all(there(one) and one.spaceno == place for one in out), 60))
        await asyncio.sleep(3)
        zones, most = split(out), copies.size(place)
        check("its copies", len(zones) == math.ceil(OUT / most) and max(map(len, zones.values())) <= most, {n: len(some) for n, some in zones.items()})
        check("the fireteam is in one", copies.number(full) == copies.number(other))
        check("each sees those of his copy only", await until(lambda: apart(out), 10))
        fronts = [{one.publicevents.front for one in some} for some in zones.values()]
        check("each copy has its own event", all(len(some) == 1 for some in fronts) and len(set.union(*fronts)) == len(zones))

        def states():
            return [some[0].publicevents.state for some in zones.values()]
        first, second, *others = zones.values()
        check("the flags", await until(lambda: set(states()) == {publicevents.PRE_ACTIVE}, 90))
        check("the first copy begins", first[0].publicevents.use(first[0].publicevents.eid))
        await asyncio.sleep(6)
        check("it runs only there", states() == [publicevents.ACTIVE] + [publicevents.PRE_ACTIVE] * (len(zones) - 1), states())
        check("the second one begins later", second[0].publicevents.use(second[0].publicevents.eid))
        await asyncio.sleep(12)
        here, their = ({enemy.eid for enemy in some[0].publicevents.alive()} for some in (first, second))
        check("enemies of their own", here and their and not here & their, len(here), len(their))
        for eid in their:
            first[1].damage(eid, hit, MUCH)
        check("hits from the other copy do nothing", their <= {enemy.eid for enemy in second[0].publicevents.alive()})

        async def win(some, pause):
            event = some[0].publicevents
            for number, one in enumerate(some):  # the circles have to be held
                one.position = tuple(fights.place(list(event.front.course.pads.sites.values())[number % 3]))
            while event.state == publicevents.ACTIVE:
                for number, enemy in enumerate(event.alive()[:4]):
                    some[number].damage(enemy.eid, hit, MUCH)
                await asyncio.sleep(pause)
            return event.ends - time.time()
        left = await asyncio.gather(win(first, 0.8), win(second, 1.5))
        check("both are won", all(seconds > 0 for seconds in left), [round(seconds) for seconds in left], "s left")
        await asyncio.sleep(3)
        check("everybody there has a chest", all(one.publicevents.boxes for one in first + second))
        check("nobody else has one", not any(one.publicevents.boxes for some in others for one in some))
        foreign = set(second[0].publicevents.boxes) - set(first[0].publicevents.boxes)
        check("a chest of the other copy stays closed", foreign and not any(map(first[0].publicevents.use, foreign)))
        check("each opens his own", all(one.publicevents.use(eid) for one in first + second for eid in list(one.publicevents.boxes)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=COUNT)
    ap.add_argument("--port", type=int, default=48500)
    ap.add_argument("--root", help="where dump/ is, if not here (drserver.py)")
    a = ap.parse_args()
    folder = os.path.join(ROOT, "runtime", "load", time.strftime("%m%d-%H%M%S-") + a.what)
    os.makedirs(folder)
    os.environ.setdefault("DRGATE_LEVELS", "0")  # without the people and enemies of the open world: they are not asked for here
    os.environ["DRGATE_DB"] = save = os.path.join(folder, "gate_db.json")
    players, count = [sys.executable, "-I", os.path.join(TOOLS, "simplayers.py"), "--count", str(COUNT[a.what])], COUNT[a.what]
    subprocess.run([*players, "--fill", save], check=True)
    import drserver
    import gate
    import social
    ready, begin = asyncio.Event(), gate.GateUdp.connection_made

    def made(self, transport):
        begin(self, transport)
        self.trial = Trial(self)
        ready.trial = self.trial
        ready.set()
    gate.GateUdp.connection_made = made
    sys.argv = ["drserver.py", "--port", str(a.port), "--log", os.path.join(folder, "server.log"), *(["--root", a.root] if a.root else [])]
    screen, sys.stdout = sys.stdout, open(os.path.join(folder, "server.out"), "w", encoding="utf-8")  # the server says a lot
    globals()["print"] = lambda *what, **how: builtins.print(*what, file=screen, **how)

    async def both():
        server = asyncio.create_task(drserver.main())
        await asyncio.wait_for(ready.wait(), 30)
        trial = ready.trial
        with open(os.path.join(folder, "players.out"), "w", encoding="utf-8") as out:
            crowd = subprocess.Popen([*players, "--join", folder, "--port", str(a.port), "--still", "--every", "0.1", "--seconds", "600"], stdout=out, stderr=out)
        try:
            if check("all are in Haven", await until(lambda: len([one for one in trial.everybody() if there(one)]) == count, 120), count):
                social.sessions.update({str(one.avatar["roleid"]): one for one in trial.everybody()})  # else the social service does that
                feet = asyncio.create_task(trial.feet())
                await asyncio.sleep(3)
                await getattr(trial, a.what)()
                check("the travels went well", not feet.done(), *([feet.exception()] if feet.done() else []))
        finally:
            crowd.kill()
            server.cancel()
    try:
        asyncio.run(both())
    except asyncio.CancelledError:
        pass
    print("wrong:", len(wrong), *wrong)
    print(folder, flush=True)
    os._exit(bool(wrong))


if __name__ == "__main__":
    main()
