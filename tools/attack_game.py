"""The inside half of the attack (tools/attack_door.py is the outside): an invited player with a changed client. He has a real account and a character, comes
in through the door (server/guest.py) and then sends what a good client never would, one attack after the other, each on a login of its own, because the
server throws him out for most of them. Beside him an honest player is in Haven with an enemy, in a process of his own, and his ping goes through the game server.

    python -I tools/attack_game.py [--only NAME ...] [--accounts 300]

Everything stays on 127.0.0.1 and 127.0.0.2, with a save of its own in the system's temp. What it prints for each attack: whether he was put out, the ping of
the honest one meanwhile (middle, one in twenty, worst), and the memory of the server. At the end the server's errors, and whether the saves can be read."""
import argparse
import asyncio
import base64
import collections
import json
import os
import re
import ssl
import struct
import subprocess
import sys
import tempfile
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(HERE, "..", "server")
sys.path[:0] = [SERVER, HERE]
import gate         # noqa: E402  (first: the others need it whole)
import attack_door as outside  # noqa: E402
import chat         # noqa: E402
import players      # noqa: E402
import simplayers   # noqa: E402
import social       # noqa: E402
import tunnel       # noqa: E402

ADDR = outside.ADDR
simplayers.gate = gate  # it takes it itself only when it is started as a program
GOOD, BAD = 0, 1  # numbers of simplayers' characters
WORDS = {"Good": "good-pass-1", "Bad": "bad-pass-2"}
FULL = players.LONGEST - 1000  # as much as goes into one message
ODD = [None, True, -1, 2 ** 63, 1e308, "", "x" * 300, "../../x", [], [[]] * 50, {}, {"a": {"b": [None]}}, {1: 2}]


def world(key):
    simplayers.NAMES = {index: name for name, index in gate.CLIENT.items()}
    simplayers.ALLOW, simplayers.ROLES, simplayers.PONG = map(gate.rpc_index, ("AllowLoginNow", "GameDBAvatarsRet", "PlayerSystem.ClientPong"))
    return simplayers.World(types.SimpleNamespace(still=False, body=0, listen=2, spot=(-31.0, 5.7, 110.0)), gate.keys.Key.load(key))


async def honest(port, key, path):
    """In a process of its own, so that the work of the attack does not count as ping"""
    _, one = await asyncio.get_running_loop().create_datagram_endpoint(lambda: simplayers.Player(world(key), GOOD), remote_addr=("127.0.0.1", port))
    turn = 0
    with open(path, "a", encoding="ascii") as f:
        while True:
            one.step(turn)
            turn += 1
            if one.inside:  # more often than the client, or a short stop is not seen
                one.entity("System.ClientPing", time.monotonic(), 0.0)
            for ping in one.pings:
                f.write(f"{time.time():.3f} {ping * 1000:.2f}\n")
            one.pings.clear()
            f.flush()
            await asyncio.sleep(0.1)


class Guest:
    """guest.py, as the launcher starts it"""
    def __init__(self, name, runtime, invite, port):
        self.name, self.invite, self.port, self.said, self.task = name, invite, port, [], None
        self.log = os.path.join(runtime, "guest_" + name, "logs", "guest.log")  # the key of this computer lies beside the folder of the log
        os.makedirs(os.path.dirname(self.log), exist_ok=True)

    async def start(self):
        self.said.clear()
        self.process = await asyncio.create_subprocess_exec(sys.executable, "-I", os.path.join(SERVER, "guest.py"), "--join", "-", "--port", str(self.port), "--log", self.log,
                                                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.process.stdin.write((json.dumps({"invite": self.invite, "account": {"do": "log in", "name": self.name, "password": WORDS[self.name]}}) + "\n").encode())
        self.process.stdin.close()
        self.task = asyncio.create_task(self.listen())
        for _ in range(200):
            await asyncio.sleep(0.1)
            if any('"ready"' in line for line in self.said):
                return self
            if self.gone():
                break
        raise SystemExit(f"{self.name} does not come in: {self.said[-3:]}")

    async def listen(self):
        while line := await self.process.stdout.readline():
            if line.startswith(b"{"):
                self.said.append(line.decode(errors="replace").strip())

    def gone(self):
        return self.process.returncode is not None


class Attacker(simplayers.Player):
    deaf, weight, since = None, 0, 0

    def games(self, body):
        self.weight += 1 + len(body) // players.WEIGHT
        self.bare(struct.pack("<IH", 2 + len(body), gate.TO_GAME) + body)

    async def under(self, share=0.8):
        """Waits until he has not sent more than that share of what he may, so that he is not put out for the number"""
        self.since = self.since or time.monotonic()
        await asyncio.sleep(max(0, self.since + self.weight / (players.CALLS / players.WINDOW * share) - time.monotonic()))

    def message(self, message):
        try:
            super().message(message)
        except Exception:  # what he has broken himself
            self.inbuf = b""

    def segment(self, cmd, frg, ts, sn, data=b""):
        there = self.next
        if self.deaf is not None:
            self.next, sn = self.deaf, sn if cmd != gate.ACK else 0xFFFFFFFF
        try:
            return super().segment(cmd, frg, ts, sn, data)
        finally:
            self.next = there

    def answer(self, name, body):
        try:
            super().answer(name, body)
        except (TypeError, ValueError, IndexError):  # his own nonsense, sent back
            pass

    def bare(self, frame):
        """A message as it would leave the client, before its zstd and RC4"""
        self.push(self.tx.crypt(self.zc.compress(frame, gate.zstd.ZstdCompressor.FLUSH_BLOCK)) if self.zc else self.tx.crypt(frame))

    def called(self, name, packed):
        """The bytes of an entity call with arguments that are packed already"""
        field = gate.pb_field
        body = field(1, self.avatar) + field(3, field(2, gate.zigzag(gate.rpc_index(name)))) + field(11, packed)
        return struct.pack("<IH", 2 + len(body), gate.GAME_SERVICE.index("entity_method")) + body

    async def web(self, port):
        """A connection to friends and chat, as the game makes it"""
        reader, writer = await asyncio.open_connection("127.0.0.1", port)
        writer.write(f"DRLOADER {social.HOST} 443\n".encode())
        await asyncio.wait_for(reader.readexactly(12), 5)
        writer.write(bytes([10, 0, 0, 0, 0, 0, 0, 0, 0, 0]))
        return reader, writer


def asked(module, command, payload, aid):
    return social.frame(social.MODULES[module], 1, {"header": {"rpcid": "7", "aid": aid}, "body": {
        "cmd": command, "payload": base64.b64encode(json.dumps(payload).encode()).decode()}})


# ---- the attacks: each gets the one who is in, and his guest.py ----
async def nothing(a, guest):
    await asyncio.sleep(8)


async def bomb(a, guest):
    """50 MB of zeros in some KB"""
    a.bare(struct.pack("<IH", 50_000_002, 0) + bytes(50_000_000))


async def lies(a, guest):
    """A length that never comes, and just under the limit, again and again"""
    for _ in range(30):
        a.bare(struct.pack("<IH", players.LONGEST - 10, gate.TO_GAME) + bytes(5000))
        await asyncio.sleep(0.1)


async def deep(a, guest):
    for depth in 100, 900, 5000, FULL:
        a.games(a.called("System.ClientPing", b"\x91" * depth + b"\x90"))
        await asyncio.sleep(1)


async def wide(a, guest):
    """One argument as long as a message can be, and a list with as many things"""
    for _ in range(10):
        a.games(a.called("System.ClientPing", b"\x91\xdb" + struct.pack(">I", FULL) + b"x" * FULL))
        a.games(a.called("System.ClientPing", b"\x91\xdd" + struct.pack(">I", FULL) + b"\x90" * FULL))
        await asyncio.sleep(0.3)


async def pings(a, guest):
    """Thousands of messages in one packet of some hundred bytes, of a kind that is no entity call"""
    field = gate.pb_field
    body = field(1, a.avatar) + field(2, a.avatar) + field(3, 1)
    one = struct.pack("<IH", 2 + len(body), gate.GAME_SERVICE.index("ping")) + body
    for _ in range(20):
        a.games(one * (FULL // len(one)))
        await asyncio.sleep(0.5)


async def places(a, guest):
    field = gate.pb_field
    spot = b"".join(bytes([i << 3 | 5]) + struct.pack("<f", v) for i, v in enumerate((-31.0, 5.7, 110.0), 1))
    for odd in (b"", field(4, spot), field(4, spot.replace(struct.pack("<f", 5.7), struct.pack("<f", float("nan")))), field(4, b"\xff" * 30), field(8, b"b" * 5000)):
        body = field(1, a.avatar) + field(2, odd)
        one = struct.pack("<IH", 2 + len(body), gate.GAME_SERVICE.index("update_pos_info")) + body
        a.games(one * (FULL // len(one)))
        await asyncio.sleep(1)


async def calls(a, guest):
    """More calls than a player may make, in one packet"""
    one = a.called("System.ClientKeepAlive", b"\x90")
    a.games(one * (FULL // len(one)))


async def odd(a, guest):
    """Each call that the server knows, with arguments that no client sends, slowly enough not to be put out for the number"""
    sent = 0
    for name in sorted(n[3:].replace("__", ".") for n in dir(gate.GateSession) if n.startswith("cs_")):
        for args in [()] + [(one,) * 4 for one in ODD]:
            a.games(a.called(name, gate.mpack.pack(list(args))))
            sent += 1
            await a.under()
            if guest.gone():
                return f"{sent} calls, put out at {name} {str(args)[:60]}"
    return f"{sent} calls"


async def numbers(a, guest):
    """Each message of the outer and the game's service with rubbish"""
    for body in (b"", os.urandom(40), b"\x0a\xff\xff\xff\xff\x7f", b"\x08" * 300):
        for index in list(range(len(gate.SERVICE) + 3)) + [65535]:
            if index != gate.TO_GAME:
                a.bare(struct.pack("<IH", 2 + len(body), index) + body)
        for index in list(range(len(gate.GAME_SERVICE) + 3)) + [65535]:
            a.games(struct.pack("<IH", 2 + len(body), index) + body)
        await asyncio.sleep(1)


async def deaf(a, guest):
    """He never says that something has come, and asks for more all the time: the server would keep all of it for him"""
    a.deaf, n, end = a.next, 0, time.monotonic() + 45
    while time.monotonic() < end and not guest.gone():
        a.games(a.called("System.ClientPing", gate.mpack.pack(["x" * 200, n])))
        n += 1
        await a.under()
    return f"{n} calls"


async def busy(a, guest):
    """Just as much as is allowed, for as long as he likes"""
    end, n = time.monotonic() + 25, 0
    while time.monotonic() < end and not guest.gone():
        a.games(a.called("Friend.AddBlackList" if n % 2 else "System.ClientPing", gate.mpack.pack([f"{8_000_000_000 + n % 200}"])))
        n += 1
        await a.under()
    return f"{n} calls"


async def costly(a, guest):
    """What takes longest in the server, as often as calls are allowed: to arrive, and to come in again"""
    for n in range(3000):
        name = ("Space.OnTeleportDone", "ReqAvatarLogin")[n % 2]
        a.games(a.called(name, gate.mpack.pack([int(a.roleid)] if n % 2 else [])))
        await a.under()
        if guest.gone():
            return f"{n} calls"
    return "3000 calls"


async def blacklist(a, guest):
    """Friend.AddBlackList copies the whole table each time (friends.Store.change)"""
    end, n = time.monotonic() + 10, 0
    while time.monotonic() < end and not guest.gone():
        a.games(a.called("Friend.AddBlackList" if n // 50 % 2 == 0 else "Friend.RemoveBlackList", gate.mpack.pack([f"{8_000_000_000 + n % 50}"])))
        n += 1
        await a.under()
    return f"{n} calls"


async def whispers(a, guest):
    """Long messages into channels that are full, as fast as they are taken (friends.Store.put)"""
    me = a.roleid
    links = [await a.web(guest.port) for _ in range(4)]
    sent, end = 0, time.monotonic() + 10
    reads = [asyncio.create_task(drain(reader)) for reader, _ in links]
    try:
        while time.monotonic() < end:
            for _, writer in links:
                writer.write(asked("igc", chat.SAY, {"channelId": f"Ufull{sent % 20}", "message": chr(0x1F600) * 1000, "extra": {}}, me))
                sent += 1
                await asyncio.wait_for(writer.drain(), 10)
            await asyncio.sleep(0.005)
    except (OSError, asyncio.TimeoutError) as error:
        return f"{sent} messages, then {type(error).__name__}"
    finally:
        for one in reads:
            one.cancel()
        for _, writer in links:
            writer.close()
    return f"{sent} messages, {sum(one.bytes for one in reads if hasattr(one, 'bytes'))} answered bytes"


async def drain(reader):
    while await reader.read(65536):
        pass


async def rubbish(a, guest):
    """claude-3's list for friends and chat: false base64, no JSON, commands that are none, very long, lengths that lie, somebody else's id, many at once"""
    me, other = a.roleid, str(simplayers.FIRST + GOOD)
    head = social.HEAD
    igc = social.MODULES["igc"]
    frame = lambda body, part=igc: head.pack(head.size + len(body), part, 1) + body
    ask = lambda payload, command=chat.SAY, header=None: json.dumps({"header": header or {"aid": me}, "body": {"cmd": command, "payload": payload}}).encode()
    good = base64.b64encode(b"{}").decode()
    bad = [frame(b"no json"), frame(b"[" * 100_000), frame(ask("!!!")), frame(ask(good, 999_999)), frame(ask(good, "x")), frame(ask(good, None)),
           frame(json.dumps({"header": "x", "body": {}}).encode()), frame(json.dumps([1]).encode()), frame(ask(good), 200), frame(ask(base64.b64encode(b"[" * 90_000).decode())),
           frame(ask(base64.b64encode(json.dumps({"channelId": "Ufull1", "message": "Z" * 3_000_000}).encode()).decode())),
           head.pack(0, igc, 1), head.pack(2 ** 31 - 1, igc, 1) + b"x" * 1000, os.urandom(5000)]
    for command in range(1, 120):  # each command with things of the wrong kind
        for payload in ([], "x", 5, None, {"channelId": [], "targets": 5, "message": {}, "aid": {}, "ts": "x", "limit": -1, "members": "x"}):
            bad.append(frame(ask(base64.b64encode(json.dumps(payload).encode()).decode(), command)))
    answered = 0

    async def one(data):
        try:
            reader, writer = await a.web(guest.port)
            writer.write(data)
            await writer.drain()
            found = await asyncio.wait_for(reader.read(200), 2)
            writer.close()
            return bool(found)
        except (OSError, EOFError, asyncio.TimeoutError):
            return False
    for at in range(0, len(bad), 25):
        answered += sum(await asyncio.gather(*[one(data) for data in bad[at:at + 25]]))
    # as somebody else: the message must have the sender whose connection it is, or not exist
    word = "whose is this"
    await one(asked("igc", chat.SAY, {"channelId": "Ufull1", "message": word, "extra": {}}, other))
    return f"{len(bad)} requests, {answered} answered"


ATTACKS = [nothing, bomb, lies, deep, wide, pings, places, calls, numbers, deaf, busy, costly, blacklist, whispers, rubbish, odd]  # odd at the end: it breaks his own character


def saves(db, accounts):
    """Two characters, and a server that has been there for a while: friends for everybody, and channels that are full"""
    ballast = [str(8_000_000_000 + n) for n in range(accounts)]
    with open(db, "w", encoding="utf-8") as f:
        json.dump({"everybody": True, "avatars": {one: {"roleid": one, "name": "B" + one[-4:], "login_step": gate.LOGIN_STEP_DONE, "owner": "b" + one} for one in ballast},
                   "players": {"b" + one: {"name": "B" + one[-4:], "salt": "00", "pass": "x", "recovery": "x", "keys": [], "first": 0} for one in ballast}}, f)
    simplayers.save(db, 2)
    os.makedirs(os.path.join(os.path.dirname(db), "social"))
    me, other = str(simplayers.FIRST + BAD), str(simplayers.FIRST + GOOD)
    text = [{"messageId": f"{n:024}", "message": "x" * 850, "poster": other, "ts": n + 1, "messageType": 0, "at_all": False, "at_aids": [], "extra": {}} for n in range(200)]
    channels = {f"Ufull{n}": {"type": chat.GROUP, "name": f"G{n}", "owner": other, "by": ballast[n % len(ballast)], "extra": {}, "made": 1,
                              "members": {one: {"joined": 1, "read": 0} for one in (me, other)}, "messages": [{**one, "channelId": f"Ufull{n}"} for one in text]} for n in range(40)}
    friends = {one: {two: {"ts": 1, "note": "", "group": ""} for two in ballast[:50] if two != one} for one in ballast}
    with open(os.path.join(os.path.dirname(db), "social", os.path.basename(db)), "w", encoding="utf-8") as f:
        json.dump({"channels": channels, "friends": friends}, f)


async def server(db, runtime):
    log = os.path.join(runtime, "server.log")
    if os.path.exists(log):
        os.remove(log)
    out = open(os.path.join(runtime, "server.out"), "ab")
    process = subprocess.Popen([sys.executable, "-I", os.path.abspath(__file__), "--server", "--open", f"{ADDR}:0", "--port", "0", "--log", log],
                               env={**os.environ, "DRGATE_DB": db, "PYTHONUTF8": "1"}, stdout=out, stderr=out)
    for _ in range(200):
        await asyncio.sleep(0.2)
        if os.path.exists(log):
            with open(log, encoding="utf-8", errors="replace") as f:
                if found := re.search(re.escape(f"open for guests at {ADDR}:") + r"(\d+)", f.read()):
                    return process, int(found[1]), log
        if process.poll() is not None:
            break
    process.kill()
    raise SystemExit("the server did not open its door: " + os.path.join(runtime, "server.out"))


def port():
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def run(a):
    runtime = tempfile.mkdtemp(prefix="attack_game_")
    db = os.path.join(runtime, "gate_db.json")
    saves(db, a.accounts)
    process, at, log = await server(db, runtime)
    pki = os.path.join(runtime, "server_pki")
    if not os.path.exists(os.path.join(pki, "door.crt")):
        pki = next(folder for folder, _, files in os.walk(runtime) if "door.crt" in files)
    with open(os.path.join(pki, "door.crt"), encoding="ascii") as f:
        print_ = tunnel.fingerprint(ssl.PEM_cert_to_DER_cert(f.read()))
    for name, word in WORDS.items():
        (await outside.Guest(at, print_).sign_up(name, word))[1].close()
    await asyncio.sleep(4)  # an open server saves a moment later
    process.terminate()
    process.wait(10)
    with open(db, encoding="utf-8") as f:
        whole = json.load(f)
    ids = {one["name"]: who for who, one in whole["players"].items()}
    for number, name in (GOOD, "Good"), (BAD, "Bad"):
        whole["avatars"][str(simplayers.FIRST + number)]["owner"] = ids[name]
    with open(db, "w", encoding="utf-8") as f:
        json.dump(whole, f)
    process, at, log = await server(db, runtime)
    key = os.path.join(pki, "gate_login.key")
    invite = f"{ADDR}:{at}/ATTACK-{base64.b32encode(print_).decode().rstrip('=')}"
    good, bad = [await Guest(name, runtime, invite, port()).start() for name in WORDS]
    heard = os.path.join(runtime, "pings.txt")
    player = subprocess.Popen([sys.executable, "-I", os.path.abspath(__file__), "--honest", str(good.port), key, heard])
    there, loop, results = world(key), asyncio.get_running_loop(), []

    def pinged(since, until):
        with open(heard, encoding="ascii") as f:
            return sorted(ms for when, ms in (map(float, line.split()) for line in f if line.count(" ") == 1 and line.endswith("\n")) if since <= when <= until)
    try:
        await asyncio.sleep(12)
        for attack in [one for one in ATTACKS if not a.only or one.__name__ in a.only] * a.again:
            if bad.gone():
                await bad.start()
            link, one = await loop.create_datagram_endpoint(lambda: Attacker(there, BAD), remote_addr=("127.0.0.1", bad.port))

            async def walk():
                turn = 0
                while True:
                    one.step(turn)
                    turn += 1
                    await asyncio.sleep(0.1)
            steps = asyncio.create_task(walk())
            for _ in range(200):
                await asyncio.sleep(0.1)
                if one.inside:
                    break
            row = {"attack": attack.__name__, "was in": bool(one.inside)}
            begin = time.time()
            if one.inside:
                try:
                    row["note"] = await asyncio.wait_for(attack(one, bad), 400)
                except Exception as error:
                    row["note"] = f"{type(error).__name__}: {error}"
            await asyncio.sleep(5)
            found = pinged(begin, time.time())
            row["put out"] = json.loads(bad.said[-1]).get("error", "") if bad.gone() else ""
            row["ping"] = [round(found[int((len(found) - 1) * part)], 1) for part in (0.5, 0.95, 1)] if found else None
            row["answers"], row["seconds"] = len(found), round(time.time() - begin, 1)
            row["MB"] = round((await outside.rss(process.pid))["private"] / 1e6)
            row["log MB"] = round(os.path.getsize(log) / 1e6, 1)
            row["alive"] = process.poll() is None
            print(json.dumps(row), flush=True)
            results.append(row)
            steps.cancel()
            link.close()
            await asyncio.sleep(12 if not bad.gone() else 1)  # until the server has let his character go
        player.terminate()  # does somebody who comes in now still get in, whatever the other one has left behind?
        await asyncio.sleep(20)
        again = time.time()
        player = subprocess.Popen([sys.executable, "-I", os.path.abspath(__file__), "--honest", str(good.port), key, heard])
        await asyncio.sleep(15)
        back = bool(pinged(again, time.time()))
        with open(db, encoding="utf-8") as f:
            whole = json.load(f)
        with open(os.path.join(runtime, "social", os.path.basename(db)), encoding="utf-8") as f:
            channels = json.load(f)["channels"]
        false = [one for row in channels.values() for one in row["messages"] if one["message"] == "whose is this" and one["poster"] != str(simplayers.FIRST + BAD)]
        with open(log, encoding="utf-8", errors="replace") as f:
            text = f.read()
        errors = collections.Counter(re.findall(r"^(?:[\d:.]+ )?(?:.*?)((?:\w+\.)*\w*(?:Error|Exception|Interrupt))\b", text, re.M))
        print(json.dumps({"server alive": process.poll() is None, "the honest one comes in again": back, "characters in the save": len(whole["avatars"]),
                          "spoke as somebody else": len(false), "tracebacks": text.count("Traceback"), "errors": errors.most_common(12), "log": log}, indent=1))
        return 0 if process.poll() is None and back and not false else 1
    finally:
        for one in (good, bad):
            if not one.gone():
                one.process.terminate()
        player.terminate()
        process.terminate()


if __name__ == "__main__":
    if sys.argv[1:2] == ["--server"]:  # drserver.py, but he may come back at once after he was put out, or the next attack would have to wait
        import drserver
        del sys.argv[1]
        players.PAUSES = (0,)
        arrives = gate.GateSession.cs_Space__OnTeleportDone

        def with_an_enemy(session, eid, *rest):
            arrives(session, eid, *rest)
            if not session.monsters:  # the server once went silent for whoever had one (docs/attack.md), and nobody here noticed
                session.create_monster(gate.prologue.DREG, tuple(one + 5.0 for one in session.position or (0.0, 0.0, 0.0)))
        gate.GateSession.cs_Space__OnTeleportDone = with_an_enemy
        sys.exit(asyncio.run(drserver.main()))
    if sys.argv[1:2] == ["--honest"]:
        asyncio.run(honest(int(sys.argv[2]), sys.argv[3], sys.argv[4]))
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", nargs="*", help="only these: " + ", ".join(one.__name__ for one in ATTACKS))
    parser.add_argument("--again", type=int, default=1, help="so many times: does the memory stay the same?")
    parser.add_argument("--accounts", type=int, default=300)
    sys.exit(asyncio.run(run(parser.parse_args())))
