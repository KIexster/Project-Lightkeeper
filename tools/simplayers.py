"""Many players at once, without the game: each one speaks to the emulator as the client does (handshake, key, login with a character, Haven,
ten steps a second), over loopback only. For the question how many the server holds, and what breaks first (docs/load.md).

    python -I tools/simplayers.py --count 20 --seconds 60 [--port 48500] [--still] [--body 120] [--apart]

It starts a server of its own on a save of its own, both in a new folder under runtime/load/, and never touches another save. What it prints:
how long the login took, how late the server's loop is (its tick should come every 0.1 s), how long a ping takes, and the server's errors."""
import argparse
import asyncio
import base64
import json
import math
import os
import random
import secrets
import struct
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "server"))
FIRST = 7_000_000_001  # the number of the first of these characters
LATE = 0.05


# ---- the server, in a process of its own ----
async def lag(path):
    """Once a second: how late a sleep of 50 ms comes back at most, and how much of a processor the server uses."""
    with open(path, "w", encoding="ascii") as f:
        while True:
            worst, begin, work = 0.0, time.perf_counter(), time.process_time()
            while time.perf_counter() - begin < 1:
                at = time.perf_counter()
                await asyncio.sleep(LATE)
                worst = max(worst, time.perf_counter() - at - LATE)
            f.write(f"{time.time():.1f} {worst:.4f} {(time.process_time() - work) / (time.perf_counter() - begin):.3f}\n")
            f.flush()


def serve(port, folder):
    import drserver
    sys.argv = ["drserver.py", "--port", str(port), "--log", os.path.join(folder, "server.log")]

    async def both():
        watch = asyncio.create_task(lag(os.path.join(folder, "lag.txt")))
        await drserver.main()
        watch.cancel()
    if not os.environ.get("SIM_PROFILE"):
        return asyncio.run(both())
    import cProfile
    import pstats
    watch = cProfile.Profile()

    async def some():  # from the time when all are in until shortly before the end
        async def middle_of_it():
            logins = os.environ["SIM_PROFILE"] == "logins"
            while not logins and not os.path.exists(os.path.join(folder, "all_in")):
                await asyncio.sleep(0.2)
            await asyncio.sleep(4 if logins else 0)
            watch.enable()
            await asyncio.sleep(8)
            watch.disable()
            with open(os.path.join(folder, "profile.txt"), "w", encoding="utf-8") as f:
                pstats.Stats(watch, stream=f).sort_stats("tottime").print_stats(45)
                pstats.Stats(watch, stream=f).sort_stats("cumtime").print_stats(70)
        task = asyncio.create_task(middle_of_it())
        await both_of_them(task)

    async def both_of_them(task):
        await both()
        task.cancel()
    asyncio.run(some())


# ---- a player ----
class Player(asyncio.DatagramProtocol):
    def __init__(self, world, number):
        self.world, self.number, self.roleid = world, number, str(FIRST + number)
        self.sn = self.next = self.una = 0
        self.unsent, self.buffer, self.frags, self.inbuf = {}, {}, b"", b""
        self.rx = self.tx = self.zc = self.zd = None
        self.account = self.avatar = None
        self.began = self.inside = self.last = 0.0
        self.pings, self.others, self.seen, self.got = [], set(), 0, 0
        self.position = [0.0, 0.0, 0.0]

    # -- the link --
    def connection_made(self, transport):
        self.transport, self.began = transport, time.monotonic()
        self.prefix = bytes([127, 0, 0, 1]) + struct.pack(">H", 4502)
        self.hello(b"\xff\x00")

    def hello(self, step):
        self.greeting = step, time.monotonic()
        self.raw(gate.make_conv(True) + step + secrets.token_bytes(24))

    def raw(self, b):
        self.transport.sendto(self.prefix + b)

    def segment(self, cmd, frg, ts, sn, data=b""):
        return gate.make_conv(False) + struct.pack("<BBHIIII", cmd, frg, 128, ts, sn, self.next, len(data)) + data

    def push(self, message):
        parts = [message[i:i + 600] for i in range(0, len(message), 600)] or [b""]  # below 730 the client sends them whole
        for i, part in enumerate(parts):
            b = self.segment(gate.PUSH, len(parts) - 1 - i, gate.now_ms(), self.sn, part)
            self.unsent[self.sn] = b, time.monotonic(), 0.5
            self.sn += 1
            self.raw(b)

    def again(self):
        now = time.monotonic()
        if self.greeting and now - self.greeting[1] > 1:
            self.hello(self.greeting[0])
        for sn, (b, at, wait) in list(self.unsent.items()):
            if now - at > wait:  # each time it waits longer, or a slow server would drown in what it has already
                self.unsent[sn] = b, now, wait * 1.5
                self.world.resent += 1
                self.raw(b)

    def datagram_received(self, data, addr):
        b = data[6:]
        self.last = time.monotonic()
        self.got += len(b)
        if len(b) == 30 and b[0] & 1:
            if b[4:6] == b"\xff\x00":
                self.hello(b"\x00\x01")
            elif b[4:6] == b"\x00\x02":
                self.hello(b"\x00\x03")
            elif b[4:6] == b"\x00\x04":
                if self.greeting:
                    self.call("seed_request")
                self.greeting = None
            return
        at, news = 0, False
        while at + 24 <= len(b):
            cmd, frg, _, ts, sn, una, size = struct.unpack_from("<BBHIIII", b, at + 4)
            part, at = b[at + 24:at + 24 + size], at + 24 + size
            for old in [old for old in self.unsent if old < una or old == sn and cmd == gate.ACK]:
                del self.unsent[old]
            if cmd == gate.PUSH:
                news = True
                if sn >= self.next:
                    self.buffer[sn] = frg, part
        while self.next in self.buffer:
            frg, part = self.buffer.pop(self.next)
            self.next += 1
            self.frags += part
            if not frg:
                message, self.frags = self.frags, b""
                self.message(message)
        if news:
            self.raw(self.segment(gate.ACK, 0, gate.now_ms(), 0xFFFFFFFF))  # its una says all

    # -- what goes over it --
    def call(self, method, body=b""):
        self.send(gate.SERVICE.index(method), body)

    def game(self, method, body):
        self.send(gate.TO_GAME, struct.pack("<IH", 2 + len(body), gate.GAME_SERVICE.index(method)) + body)

    def send(self, index, body):
        frame = struct.pack("<IH", 2 + len(body), index) + body
        if self.zc:
            frame = self.zc.compress(frame, gate.zstd.ZstdCompressor.FLUSH_BLOCK)
        self.push(self.tx.crypt(frame) if self.tx else frame)

    def entity(self, name, *args, account=False):
        field = gate.pb_field
        self.game("entity_method", field(1, self.account if account else self.avatar) + field(3, field(2, gate.zigzag(gate.rpc_index(name))))
                  + field(11, gate.mpack.pack(list(args))))

    def message(self, b):
        if self.avatar and self.inside and self.number >= self.world.listen:
            return  # the others only count: to read all of it would cost more here than in the server
        b = self.rx.crypt(b) if self.rx else b
        self.inbuf += self.zd.decompress(b) if self.zd else b
        while len(self.inbuf) >= 6:
            size, index = struct.unpack_from("<IH", self.inbuf)
            if len(self.inbuf) < 4 + size:
                return
            body, self.inbuf = self.inbuf[6:4 + size], self.inbuf[4 + size:]
            self.answer(NAMES[index], body)

    def answer(self, name, body):
        f = gate.pb_parse(body)
        if name == "seed_reply":
            key = secrets.token_bytes(16)
            plain = gate.pb_field(2, key) + gate.pb_field(3, f[1][0])
            pad = bytes(random.randrange(1, 256) for _ in range(self.world.key.size - 3 - len(plain)))
            blob = pow(int.from_bytes(b"\0\2" + pad + b"\0" + plain, "big"), gate.keys.E, self.world.key.n).to_bytes(self.world.key.size, "big")
            self.call("session_key", gate.pb_field(1, blob))
            self.rx, self.tx = gate.Rc4(key), gate.Rc4(key)
        elif name == "session_key_ok":
            self.call("connect_server", gate.pb_field(2, 1) + gate.pb_field(3, base64.b64encode(gate.object_id())))
            if gate.SESSION_FLAGS_WORD & 0x20:
                self.zc, self.zd = gate.zstd.ZstdCompressor(), gate.zstd.ZstdDecompressor()
        elif name == "area_create_entity":
            what, eid = f[1][0], f[2][0]
            if what == b"Account":
                self.account = eid
            elif what == b"PlayerAvatar":
                self.avatar = eid
                asyncio.get_running_loop().call_later(2, self.arrive)  # a real one loads its place for about as long
            elif what == b"Avatar":
                self.others.add(eid)
        elif name == "entity_method":
            method = gate.unzigzag(gate.pb_parse(f[3][0])[2][0])
            if method == ALLOW:
                self.entity("LoginSAuth", "", "local", "", {}, account=True)
            elif method == ROLES:
                self.entity("ReqAvatarLogin", int(self.roleid), account=True)
            elif method == PONG:
                self.pings.append(time.monotonic() - gate.mpack.unpack(f[11][0])[0])
        elif name == "update_aoi_info":
            self.seen += len(f.get(1, ()))

    def arrive(self):
        for name, *args in (("State.LeaveState", "Loading"), ("SetSpaceChangeFinished", True), ("Space.OnTeleportDone", False),
                            ("State.LeaveState", "Teleport"), ("Space.OnTeleportDoneSec", False), ("AvatarLogin.OnLoginProcessComplete",)):
            self.entity(name, *args)
        self.inside = time.monotonic()

    def step(self, turn):
        """Ten times a second."""
        self.again()
        if not self.inside:
            return
        if not self.world.still:
            way, (x, y, z) = turn / 10 + self.number, self.world.spot
            at = x + 6 * math.cos(way / 4), y, z + 6 * math.sin(way / 4)
            floats = lambda *those: b"".join(bytes([i << 3 | 5]) + struct.pack("<f", one) for i, one in enumerate(those, 1))
            info = gate.pb_field(4, floats(*at)) + gate.pb_field(5, floats(way % 6)) + b"\x35" + struct.pack("<f", 1.5)
            if self.world.body:
                info += gate.pb_field(8, secrets.token_bytes(self.world.body))
            self.game("update_pos_info", gate.pb_field(1, self.avatar) + gate.pb_field(2, info))
        if turn % 10 == self.number % 10:
            self.entity("System.ClientKeepAlive")
        if turn % 20 == self.number % 20:
            self.entity("System.ClientPing", time.monotonic(), 0.0)


class World:
    def __init__(self, a, key):
        self.key, self.still, self.body, self.listen, self.resent, self.spot = key, a.still, a.body, a.listen, 0, a.spot


def save(path, count):
    """Characters who have the prologue behind them, with nothing. In a save that is there already, they come in addition."""
    whole = {"avatars": {}}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            whole = json.load(f)
    those = whole["avatars"]
    for number in range(count):
        one = str(FIRST + number)
        those[one] = {"roleid": one, "name": f"Sim{number + 1}", "prefabID": gate.DEFAULT_PREFAB, "login_step": gate.LOGIN_STEP_DONE, "tutorial_complete": True,
                      "first_game": False, "createTime": int(time.time()), "teamLevel": 60, "role": "h308"}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(whole, f)


def middle(those, part=0.5):
    those = sorted(those)
    return those[min(len(those) - 1, int(len(those) * part))] if those else float("nan")


async def play(a, folder):
    key_at = os.path.join(folder, "server_pki", "gate_login.key")
    for _ in range(100):
        await asyncio.sleep(0.2)
        if os.path.exists(key_at) and os.path.exists(os.path.join(folder, "server_pki", "gate_login.pub")):
            break
    await asyncio.sleep(1.5)
    world, loop, players = World(a, gate.keys.Key.load(key_at)), asyncio.get_running_loop(), []
    turn = 0
    for number in range(a.count):
        _, one = await loop.create_datagram_endpoint(lambda number=number: Player(world, number), remote_addr=("127.0.0.1", a.port))
        players.append(one)
        for _ in range(max(1, int(a.every * 10))):
            for other in players:
                other.step(turn)
            turn += 1
            await asyncio.sleep(0.1)
    begin, whole = time.monotonic(), None
    while time.monotonic() - begin < a.seconds + (whole or a.patience):
        at = time.monotonic()
        for one in players:
            one.step(turn)
        turn += 1
        if whole is None and all(one.inside for one in players):
            whole = at - begin
            mark, bytes_then = time.time(), sum(one.got for one in players)
            for one in players:
                one.pings.clear()
                one.seen = 0
            if a.profile:
                open(os.path.join(folder, "all_in"), "w").close()
            print(f"all {a.count} in, {whole:.1f} s after the last one came")
        await asyncio.sleep(max(0.0, 0.1 - (time.monotonic() - at)))
    inside = [one for one in players if one.inside]
    print(f"in the game: {len(inside)} of {a.count}; login {middle([one.inside - one.began - 2 for one in inside]):.2f} s, "
          f"the slowest {max([one.inside - one.began - 2 for one in inside], default=0):.2f} s")
    if whole is None:
        return print("NOT ALL OF THEM CAME IN")
    lost = [one.number for one in players if time.monotonic() - one.last > 5]
    rows = [] if a.join else [list(map(float, line.split())) for line in open(os.path.join(folder, "lag.txt")) if line.count(" ") == 2]
    late, work = [row[1] for row in rows if row[0] > mark + 1], [row[2] for row in rows if row[0] > mark + 1]
    pings = [ping for one in players for ping in one.pings]
    took = time.time() - mark
    if rows:
        print(f"the server's loop late by {middle(late) * 1000:.0f} ms, at worst {max(late, default=0) * 1000:.0f} ms; {middle(work) * 100:.0f} % of a processor")
    print(f"ping {middle(pings) * 1000:.0f} ms, one in twenty over {middle(pings, 0.95) * 1000:.0f} ms ({len(pings)}); silent for 5 s: {lost or 'nobody'}; "
          f"sent again {world.resent}; {(sum(one.got for one in players) - bytes_then) / took / 1000 / a.count:.1f} KB/s for each")
    ears = players[:a.listen]
    print("the first ones see:", [len(one.others) for one in ears], "others, and", [round(one.seen / took) for one in ears], "steps a second")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--count", type=int, default=20)
    ap.add_argument("--seconds", type=float, default=30)
    ap.add_argument("--every", type=float, default=0.3, help="seconds between two logins")
    ap.add_argument("--patience", type=float, default=60, help="seconds until all have to be in")
    ap.add_argument("--port", type=int, default=48500)
    ap.add_argument("--still", action="store_true", help="nobody moves")
    ap.add_argument("--body", type=int, default=0, help="bytes of animation with each step, as the client sends them")
    ap.add_argument("--listen", type=int, default=2, help="how many of them read everything that comes")
    ap.add_argument("--fill", metavar="SAVE", help="only put their characters into this copy of a save, for a server that starts later")
    ap.add_argument("--join", metavar="FOLDER", help="go to the server that runs already, with real games on it: the folder of its log")
    ap.add_argument("--spot", type=float, nargs=3, default=(-31.0, 5.7, 110.0))
    ap.add_argument("--profile", choices=("logins", "play"), help="where the server's time goes at that: profile.txt (it is slower with it)")
    ap.add_argument("--serve", help=argparse.SUPPRESS)
    a = ap.parse_args()
    folder = a.serve or a.join or os.path.join(ROOT, "runtime", "load", time.strftime("%m%d-%H%M%S"))
    if not (a.serve or a.join or a.fill):
        os.makedirs(folder)
    os.environ["DRGATE_DB"] = os.path.join(folder, "gate_db.json")
    if a.profile:
        os.environ["SIM_PROFILE"] = a.profile
    global gate, NAMES, ALLOW, ROLES, PONG
    import gate
    if a.serve:
        return serve(a.port, folder)
    NAMES = {index: name for name, index in gate.CLIENT.items()}
    ALLOW, ROLES, PONG = map(gate.rpc_index, ("AllowLoginNow", "GameDBAvatarsRet", "PlayerSystem.ClientPong"))
    if a.fill:
        return save(a.fill, a.count)
    if a.join:
        return asyncio.run(play(a, folder))
    save(os.environ["DRGATE_DB"], a.count)
    with open(os.path.join(folder, "server.out"), "w", encoding="utf-8") as out:
        server = subprocess.Popen([sys.executable, "-I", os.path.abspath(__file__), "--serve", folder, "--port", str(a.port)], stdout=out, stderr=out,
                                  env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        try:
            asyncio.run(play(a, folder))
        finally:
            server.kill()
            server.wait()
    with open(os.path.join(folder, "server.out"), encoding="utf-8", errors="replace") as f:
        errors = [line.strip() for line in f if " error " in line.lower() or line.startswith("Traceback")]
    print("errors of the server:", len(errors), *errors[:3], sep="\n  " if errors else " ")
    print(folder)


if __name__ == "__main__":
    main()
