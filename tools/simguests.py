"""Many guests at once, through the door (server/door.py): each one with an account, an address of his own on this computer, TLS, the encrypted datagrams and
the signs of life, as guest.py does it for a real one. Behind that he is a player of tools/simplayers.py, who walks about in Haven. For the question how many
an open server holds, whether the line works when it is full, and whether anything grows in hours (docs/load.md).

    python -I tools/simguests.py --count 40 --seconds 40 [--most 60] [--accounts 300] [--churn 2] [--missions 12] [--parts 4] [--body 120]

--churn N: all the time somebody leaves, N in ten seconds, half of them without a word, and comes back a little later. --most: the places of the server; who
is above that waits in the line. Everything stays on 127.x.x.x, with a save of its own in the system's temp, which is removed at the end if all went well."""
import argparse
import asyncio
import collections
import ctypes
import json
import math
import os
import random
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import time
import traceback
import weakref

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(HERE, "..", "server")
sys.path[:0] = [SERVER, HERE]
import gate         # noqa: E402  (first: the others need it whole)
import players      # noqa: E402
import simplayers   # noqa: E402
import rules  # noqa: E402
import tunnel       # noqa: E402

ADDR = "127.0.0.2"
SIGN, AGAIN = 5, 1


def key_of(number):
    """The secret of his computer. Made up, and only ever in the save of this test."""
    return f"{number + 1:064x}"


def name_of(number):
    return f"Guest{number + 1}"


# ---- the server, in a process of its own ----
def megabytes():
    class Counters(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_uint32), ("faults", ctypes.c_uint32), *[(name, ctypes.c_size_t) for name in ("peak", "now", "a", "b", "c", "d", "file", "peakfile")]]
    here = Counters(cb=ctypes.sizeof(Counters))
    ctypes.windll.kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(ctypes.windll.kernel32.GetCurrentProcess()), ctypes.byref(here), here.cb)
    return here.file / 1e6


async def watch(path):
    """Once a second: the time, how late a sleep of 50 ms comes back at most, the share of a processor, MB, how many are in and in the line,
    and how many sessions of the game server are in memory, also of those who have left."""
    import door
    seen = weakref.WeakSet()
    with open(path, "w", encoding="ascii") as f:
        while True:
            worst, begin, work = 0.0, time.perf_counter(), time.process_time()
            while time.perf_counter() - begin < 1:
                at = time.perf_counter()
                await asyncio.sleep(0.05)
                worst = max(worst, time.perf_counter() - at - 0.05)
            seen.update(gate.GateUdp.here.sessions.values() if gate.GateUdp.here else ())
            f.write(f"{time.time():.1f} {worst:.4f} {(time.process_time() - work) / (time.perf_counter() - begin):.3f} {megabytes():.1f} "
                    f"{len(players.here)} {len(door.DOOR.line) if door.DOOR else 0} {len(seen)}\n")
            f.flush()


def stands(before):
    """Their steps are those of Haven. In a mission they are where the fight is, and walk around there."""
    def moved(self, f):
        if not (spot := getattr(self, "sim_spot", None)) or not self.arrived:
            return before(self, f)
        info = gate.pb_parse(f[2][0])
        way = time.monotonic()
        self.position, self.yaw = (spot[0] + 3 * math.cos(way), spot[1], spot[2] + 3 * math.sin(way)), way % 6
        self.others.moved(1.5, info[8][0] if 8 in info else b"")
        self.gets_somewhere()
    return moved


async def missions(path, count):
    """The first guests play strikes, again and again, with whom the server puts them together. They arrive, shoot what is nearest as fast as a good rifle does, and leave
    after a minute. What their games would send for that is called here, so the door does not see these shots."""
    import combat
    import prologue
    gate.GateSession.on_game_update_pos_info = stands(gate.GateSession.on_game_update_pos_info)
    since, done = weakref.WeakKeyDictionary(), collections.Counter()  # weak: this file must not keep those who have left
    while True:
        await asyncio.sleep(0.15)
        now = time.monotonic()
        for one in list(gate.GateUdp.here.sessions.values()) if gate.GateUdp.here else []:
            avatar = getattr(one, "avatar", None) or {}
            number = int(avatar.get("roleid") or simplayers.FIRST + count) - simplayers.FIRST
            if number >= count or not one.space_id:
                continue
            where, at = since.get(one, (None, 0))
            if where != one.space_id:
                since[one] = where, at = one.space_id, now
                one.sim_spot = None
            stays = now - at
            try:
                if not one.settled:
                    if stays > 3 and where != getattr(one, "sim_first", where):
                        one.cs_Space__OnTeleportDone(one.avatar_id, False)
                        one.cs_Space__OnTeleportDoneSec(one.avatar_id, False)
                        done["arrivals"] += 1
                    one.sim_first = getattr(one, "sim_first", where)
                elif not one.dungeon:
                    if stays > 5 and now - getattr(one, "sim_asked", 0) > 60:
                        one.sim_asked = now
                        one.strikes.match(1300101)
                elif one.strikes.film and stays > 6:  # they do not watch it to the end
                    one.strikes.film = None
                    if one.crew.lead is one:
                        one.strikes.begin()
                elif stays > 70:
                    done["missions"] += 1
                    one.cs_Dungeon__OnPlayerExitDungeon(one.avatar_id)
                elif foes := [foe for foe in one.enemies.alive() if foe.eid in one.monsters]:
                    foe = min(foes, key=lambda foe: math.dist(foe.pos, one.position))
                    one.sim_spot = tuple(foe.pos)
                    one.damage(foe.eid, {combat.KEY_HIT_POS: list(foe.pos)}, one.full.get(foe.eid, 1000) / 12)
                    done["shots"] += 1
                elif one.crew.lead is one and now - getattr(one, "sim_went", 0) > 3 and (story := prologue.story_of(one.dungeon)) and 0 <= one.step < len(story):
                    one.sim_went, step = now, story[one.step]  # nobody is left: on to where the step wants them, and if that is not all, past it
                    if "at" in step and one.step != getattr(one, "sim_step", None):
                        for who in (one, *one.strikes.fireteam.mates()):
                            who.sim_spot = tuple(step["at"])
                    else:
                        one.next_step()
                        done["steps"] += 1
                    one.sim_step = one.step
            except Exception:
                traceback.print_exc()
                one.sim_first = one.space_id  # not ten times a second
                count = min(count, number)
        with open(path, "w", encoding="ascii") as f:
            json.dump({**done, "now": sum(bool(one.dungeon) for one in list(since) if one in set(gate.GateUdp.here.sessions.values()))}, f)


async def serve(folder, fights):
    import drserver
    tasks = [asyncio.create_task(watch(os.path.join(folder, "watch.txt")))]
    if fights:
        tasks.append(asyncio.create_task(missions(os.path.join(folder, "missions.txt"), fights)))
    for task in tasks:
        task.add_done_callback(lambda task: task.cancelled() or task.print_stack())
    await drserver.main()
    for task in tasks:
        task.cancel()


def save(path, count, accounts, size):
    """The guests have an account each that knows their computer, with one character; and there are others who are not here today."""
    simplayers.save(path, count)
    with open(path, encoding="utf-8") as f:
        whole = json.load(f)
    known = whole["players"] = {}
    full = {"uuid": "x" * 24, "level": 1, "props": [[1, 2, 3], [4, 5, 6]], "text": "y" * 40}  # about what one artifact takes
    for number in range(count + accounts):
        who, mine = f"{number:016x}", str(simplayers.FIRST + number)
        known[who] = {"name": name_of(number), "salt": "00", "pass": "x", "recovery": "x", "keys": [players.hashed(key_of(number))], "first": 1}
        if number >= count:
            whole["avatars"][mine] = {**next(iter(whole["avatars"].values())), "roleid": mine, "name": f"Away{number}"}
        whole["avatars"][mine].update(owner=who, sim_ballast=[full] * (size * 1000 // 130))
    with open(path, "w", encoding="utf-8") as f:
        json.dump(whole, f)


# ---- a guest ----
class Link(asyncio.DatagramProtocol):
    def __init__(self, guest):
        self.guest = guest

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        guest = self.guest
        if guest.player:
            if guest.player.reads():
                opened = guest.seal.open(data)
                data = opened and opened[1]
            else:  # a real one has a computer of his own to check the mark; here it would only cost the time of those who measure
                data = data[tunnel.HEAD.size:-tunnel.MARK]
            if data:
                guest.player.datagram_received(data, addr)

    def error_received(self, exc):
        pass


class Player(simplayers.Player):
    guest = None

    def reads(self):
        return not (self.avatar and self.inside and self.number % 20 >= self.world.listen)

    def raw(self, b):
        self.guest.link.transport.sendto(self.guest.seal.close(self.guest.flow, self.prefix + b))

    def message(self, b):
        if self.reads():
            number, self.number = self.number, -1  # the base only reads for the first ones
            try:
                super().message(b)
            finally:
                self.number = number


class Guest:
    def __init__(self, world, number, port, print_, told):
        self.world, self.number, self.port, self.print, self.told = world, number, port, print_, told
        self.address = f"127.1.{number // 200}.{number % 200 + 1}"
        self.key = key_of(number)
        self.player = self.writer = self.link = None
        self.flow, self.place, self.since, self.ended = 0, 0, 0.0, ""
        self.tls = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        self.tls.check_hostname, self.tls.verify_mode = False, ssl.CERT_NONE  # he compares the fingerprint, as guest.py does
        self.tls.minimum_version = ssl.TLSVersion.TLSv1_3

    async def live(self):
        """He comes in, stays, and comes back when he is out. Who is asked to leave is away for a while."""
        while True:
            try:
                await self.once()
            except (OSError, EOFError, asyncio.TimeoutError, tunnel.Refused) as error:
                if not self.ended:
                    self.told("out" if self.since else "not in", f"{type(error).__name__} {error}"[:90])
            self.leave(True)
            await asyncio.sleep(random.uniform(1, 12) if self.ended else AGAIN)

    async def once(self):
        self.ended, self.since, self.place, began = "", 0.0, 0, time.monotonic()
        async with asyncio.timeout(30):
            reader, writer = await asyncio.open_connection(ADDR, self.port, ssl=self.tls, server_hostname="lightkeeper", local_addr=(self.address, 0))
        self.writer = writer
        if tunnel.fingerprint(writer.get_extra_info("ssl_object").getpeercert(True)) != self.print:
            raise tunnel.Refused("another host")
        writer.write(tunnel.MAGIC + tunnel.pack({"version": tunnel.VERSION, "release": rules.release(), "key": self.key, "invite": None, "account": None, "voice": 7}))
        while "wait" in (answer := await asyncio.wait_for(tunnel.take(reader), 40)):
            self.place = answer["wait"]
            writer.write(tunnel.pack({}))
        if "session" not in answer:
            raise tunnel.Refused(str(answer.get("why")))
        if self.place:
            self.told("waited", time.monotonic() - began)
        self.place = 0
        self.seal = tunnel.Seal(bytes.fromhex(answer["number"]), bytes.fromhex(answer["key"]), tunnel.TO_HOST, tunnel.TO_GUEST)
        self.link = Link(self)
        self.flow = self.flow % 65535 + 1
        await asyncio.get_running_loop().create_datagram_endpoint(lambda: self.link, local_addr=(self.address, 0), remote_addr=(ADDR, self.port))
        player = Player(self.world, self.number)
        player.guest, self.since = self, time.monotonic()
        self.player = player
        player.connection_made(self.link.transport)
        while True:
            writer.write(tunnel.pack({}))
            async with asyncio.timeout(20):
                if "end" in (answer := await tunnel.take(reader)):
                    raise tunnel.Refused(str(answer["end"]))
            await asyncio.sleep(SIGN)

    def leave(self, quiet=False, ended=""):
        """Without a word, or with one; the game server is not told either way, as when the game is closed."""
        self.ended = ended or self.ended
        if self.player and self.player.inside and ended:
            self.told("stayed", time.monotonic() - self.since)
        self.player = None
        if self.writer:
            if quiet:
                self.writer.transport.abort()
            else:
                self.writer.write(tunnel.pack({"bye": True}))
                self.writer.close()
        if self.link:
            self.link.transport.close()
        self.writer = self.link = None


async def part(a):
    """Some of the guests, in a process of their own. What they see goes to the one who has started it, a line each second."""
    first, count = a.part
    world = simplayers.World(a, gate.keys.Key.load(os.path.join(a.folder, "gate_login.key")))
    told, notes = collections.Counter(), collections.defaultdict(list)

    def tell(what, more=None):
        told[what] += 1
        notes[what].append(more)
    guests = [Guest(world, first + n, a.port, bytes.fromhex(a.print), tell) for n in range(count)]
    tasks, turn, line, begun = [], 0, time.monotonic(), time.monotonic()
    while True:
        at = time.monotonic()
        while len(tasks) < count and at - begun >= (len(tasks) * a.parts + first / count) * a.every:
            tasks.append(asyncio.create_task(guests[len(tasks)].live()))
        for task in tasks:
            if task.done():
                task.result()  # a fault in this file
        for guest in guests:
            if guest.player:
                guest.player.step(turn)
        turn += 1
        if at - line >= 1:
            line, there = at, [guest for guest in guests if guest.player and guest.player.inside]
            if a.churn and len(tasks) == count and random.random() < a.churn / 10 / a.parts and there:
                one = random.choice(there)
                there.remove(one)
                one.leave(random.random() < 0.5, "his own wish")
            pings = [ping for guest in there for ping in guest.player.pings]
            for guest in there:
                guest.player.pings.clear()
                if at - guest.player.inside > 10 and at - guest.player.last > 5:
                    tell("silent", guest.number)
                    guest.player.last = at
            print(json.dumps({"at": time.time(), "in": len(there), "line": sum(bool(guest.place) for guest in guests), "pings": [round(ping * 1000, 1) for ping in pings],
                              "logins": [round(guest.player.inside - guest.player.began - 2, 2) for guest in there if at - guest.player.inside < 1],
                              "got": sum(guest.player.got for guest in there), "resent": world.resent, "told": told, "notes": notes}), flush=True)
            told, notes = collections.Counter(), collections.defaultdict(list)
        await asyncio.sleep(max(0.0, 0.1 - (time.monotonic() - at)))


# ---- all of it ----
def middle(those, share=0.5):
    return simplayers.middle(those, share)


async def run(a):
    folder = tempfile.mkdtemp(prefix="simguests_")
    db, log = os.path.join(folder, "gate_db.json"), os.path.join(folder, "server.log")
    save(db, a.count, a.accounts, a.size)
    out = open(os.path.join(folder, "server.out"), "wb")
    command = [sys.executable, "-I", os.path.abspath(__file__)]
    server = subprocess.Popen([*command, "--server", folder, str(a.missions), "--open", f"{ADDR}:0", "--port", "0", "--log", log, "--most", str(min(100, a.most))],
                              env={**os.environ, "DRGATE_DB": db, "PYTHONUTF8": "1", "DRGATE_LEVELS": "0"}, stdout=out, stderr=out, creationflags=0x4000)  # below normal, as the launcher does
    parts, lines = [], []
    try:
        port = None
        for _ in range(300):
            await asyncio.sleep(0.1)
            if os.path.exists(log) and (found := re.search(re.escape(f"open for guests at {ADDR}:") + r"(\d+)", open(log, encoding="utf-8", errors="replace").read())):
                port = int(found[1])
                break
        if not port:
            raise SystemExit(f"the server did not open its door: {folder}")
        where = next(path for path, _, files in os.walk(folder) if "door.crt" in files and "gate_login.key" in files)
        shutil.copy(os.path.join(where, "gate_login.key"), folder)
        with open(os.path.join(where, "door.crt"), encoding="ascii") as f:
            print_ = tunnel.fingerprint(ssl.PEM_cert_to_DER_cert(f.read()))

        async def hear(number):
            count = a.count // a.parts + (number < a.count % a.parts)
            first = sum(a.count // a.parts + (n < a.count % a.parts) for n in range(number))
            one = await asyncio.create_subprocess_exec(*command, "--part", str(first), str(count), "--folder", folder, "--port", str(port), "--print", print_.hex(), "--parts", str(a.parts),
                                                       "--every", str(a.every), "--churn", str(a.churn), "--body", str(a.body), "--listen", str(a.listen),
                                                       stdout=subprocess.PIPE, limit=1 << 22)
            parts.append(one)
            async for line in one.stdout:
                lines.append({**json.loads(line), "part": number})
        hears = [asyncio.create_task(hear(number)) for number in range(a.parts)]
        whole, began, said = None, time.time(), time.monotonic()
        want = min(a.count, a.most)
        while True:
            await asyncio.sleep(0.5)
            last = {one["part"]: one for one in lines[-3 * a.parts:]}
            there = sum(one["in"] for one in last.values())
            if whole is None and there >= want * (0.7 if a.churn else 1):
                whole = time.time()
                print(f"{there} in after {whole - began:.0f} s, {sum(one['line'] for one in last.values())} in the line", flush=True)
            if time.monotonic() - said > a.say:
                said = time.monotonic()
                report(folder, lines, time.time() - a.say, a, short=True)
                with open(db, encoding="utf-8") as f:
                    text = f.read()
                print(f"  the save: {len(text) / 1e6:.1f} MB, {len(json.loads(text)['avatars'])} characters, written {time.time() - os.path.getmtime(db):.0f} s ago", flush=True)
                del lines[:max(0, len(lines) - int(3 * a.say * a.parts))]  # a run of hours
            if time.time() - (whole or began + a.patience) > a.seconds or server.poll() is not None or a.until and os.path.exists(a.until) or any(task.done() for task in hears):
                break
        if whole is None:
            print("NOT ALL OF THEM CAME IN")
        good = report(folder, lines, whole or began, a) and whole and server.poll() is None
    finally:
        for one in parts:
            if one.returncode is None:
                one.kill()
        server.kill()
        server.wait()
        out.close()
    with open(os.path.join(folder, "server.out"), encoding="utf-8", errors="replace") as f:
        errors = [line.strip()[:200] for line in f if line.startswith("Traceback") or "Error" in line and " door: " not in line]
    with open(db, encoding="utf-8") as f:
        kept = len(json.load(f)["avatars"])
    print(f"errors: {len(errors)}", *errors[:4], sep="\n  " if errors else " ")
    print(f"the save can be read, {kept} characters of {a.count + a.accounts}")
    if good and not errors and kept == a.count + a.accounts:
        shutil.rmtree(folder, ignore_errors=True)
        return 0
    print("NOT GOOD:", folder)
    return 1


def report(folder, lines, since, a, short=False):
    those = [one for one in lines if one["at"] >= since]
    with open(os.path.join(folder, "watch.txt"), encoding="ascii") as f:
        rows = [row for row in (list(map(float, line.split())) for line in f if line.count(" ") == 6 and line.endswith("\n")) if row[0] >= since]
    pings, logins = [ping for one in those for ping in one["pings"]], [one for line in lines for one in line["logins"]]
    told, notes = collections.Counter(), collections.defaultdict(collections.Counter)
    for one in those:
        told.update(one["told"])
        for what in ("out", "not in"):
            notes[what].update(one["notes"].get(what, ()))
    waited = [one for line in lines for one in line["notes"].get("waited", ())]
    if not rows or not pings:
        print("nothing measured")
        return False
    print(f"{time.strftime('%X')} in {rows[-1][4]:.0f}, line {rows[-1][5]:.0f} | processor {middle([row[2] for row in rows]) * 100:.0f} %, at most {max(row[2] for row in rows) * 100:.0f} | "
          f"late {middle([row[1] for row in rows]) * 1000:.0f} ms, at worst {max(row[1] for row in rows) * 1000:.0f} | memory {rows[0][3]:.0f} -> {rows[-1][3]:.0f} MB, {rows[-1][6]:.0f} sessions | "
          f"ping {middle(pings):.0f} ms, one in twenty {middle(pings, 0.95):.0f}, worst {max(pings):.0f} | {dict(told) or 'nobody lost'}", flush=True)
    if a.missions:
        with open(os.path.join(folder, "missions.txt"), encoding="ascii") as f:
            print("  missions:", f.read(), flush=True)
    if short:
        return True
    before = [ping for one in lines if one["at"] < since for ping in one["pings"]]
    if before:
        print(f"ping while they came: {middle(before):.0f} ms, one in twenty {middle(before, 0.95):.0f}, worst {max(before):.0f}")
    last = {one["part"]: one for one in those}
    first = {}
    for one in those:
        first.setdefault(one["part"], one)
    took = max(0.1, those[-1]["at"] - since)
    if not a.churn:
        print(f"to all of them {sum(last[n]['got'] - first[n]['got'] for n in last) * 8 / took / 1e6:.1f} Mbit/s; the guests sent again {sum(last[n]['resent'] - first[n]['resent'] for n in last)}")
    print(f"logins {len(logins)}: {middle(logins):.1f} s, the slowest {max(logins, default=0):.1f} s" + (f"; waited in the line {len(waited)}: {middle(waited):.0f} s, the longest {max(waited):.0f} s" if waited else ""))
    for what, those in notes.items():
        if those:
            print(f"{what}:", those.most_common(4))
    return not told["silent"] and not told["out"] and not told["not in"]


def main():
    if sys.argv[1:2] == ["--server"]:
        folder, fights = sys.argv[2], int(sys.argv[3])
        del sys.argv[1:4]
        return asyncio.run(serve(folder, fights))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--count", type=int, default=20)
    ap.add_argument("--seconds", type=float, default=30, help="how long after all are in")
    ap.add_argument("--most", type=int, default=100, help="places of the server (100 at most)")
    ap.add_argument("--every", type=float, default=0.3, help="seconds between two who come")
    ap.add_argument("--patience", type=float, default=60, help="seconds until all have to be in")
    ap.add_argument("--accounts", type=int, default=0, help="others who have characters in the save")
    ap.add_argument("--size", type=int, default=12, help="KB that each character has in the save")
    ap.add_argument("--churn", type=float, default=0, help="so many leave in ten seconds, and come back")
    ap.add_argument("--missions", type=int, default=0, help="so many of them play strikes all the time")
    ap.add_argument("--body", type=int, default=120, help="bytes of animation with each step, as the client sends them")
    ap.add_argument("--listen", type=int, default=1, help="how many of twenty read everything that comes, and measure the ping")
    ap.add_argument("--parts", type=int, default=4, help="processes for the guests")
    ap.add_argument("--say", type=float, default=300, help="seconds between two lines in a long run")
    ap.add_argument("--until", metavar="FILE", help="end as soon as this file is there")
    for name in ("--folder", "--print"):
        ap.add_argument(name, help=argparse.SUPPRESS)
    ap.add_argument("--part", type=int, nargs=2, help=argparse.SUPPRESS)
    ap.add_argument("--port", type=int, help=argparse.SUPPRESS)
    a = ap.parse_args()
    a.still, a.spot = False, (-31.0, 5.7, 110.0)
    simplayers.gate = gate
    simplayers.NAMES = {index: name for name, index in gate.CLIENT.items()}
    simplayers.ALLOW, simplayers.ROLES, simplayers.PONG = map(gate.rpc_index, ("AllowLoginNow", "GameDBAvatarsRet", "PlayerSystem.ClientPong"))
    return asyncio.run(part(a) if a.part else run(a))


if __name__ == "__main__":
    sys.exit(main())
