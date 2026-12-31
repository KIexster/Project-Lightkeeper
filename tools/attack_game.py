"""The inside-the-game half of the attack (tools/attack_door.py is the outside). An invited player with a changed client is the most likely attacker,
so this logs a real character in through the door (server/guest.py + tools/simplayers.py) and, from a SECOND account beside an honest one, sends the
things that only arrive once he is in: a small zstd packet that unpacks to something huge, entity calls with false types and very deep lists, and a
storm of blacklist add/remove (the social file). The honest player plays beside him the whole time; his ping goes through the GAME SERVER, not the door.

    python -I tools/attack_game.py --seconds 30

Everything stays on 127.0.0.2 (the door) and 127.0.0.1 (the two guests' local game ports). It makes its own throw-away save and never touches a real one.
The owner trick (claude-2/claude-4): a guest's avatar login is owner-pinned, so we sign the two accounts up first, write owner= their ids onto the
characters simplayers makes, and only then let simplayers log in for real."""
import argparse
import asyncio
import base64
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
sys.path.insert(0, HERE)      # simplayers, attack_door
sys.path.insert(0, SERVER)    # tunnel, gate, ...
import tunnel          # noqa: E402
import attack_door as ad  # noqa: E402  (reuse ADDR, rss, Guest)
import simplayers     # noqa: E402
import gate           # noqa: E402

ADDR = ad.ADDR        # 127.0.0.2
ROLE0 = simplayers.FIRST
GOOD, BAD = 0, 1      # simplayers numbers -> roleids ROLE0+0 (honest), ROLE0+1 (attacker)


def build_invite(crt, port, code="ATTACK"):
    with open(crt, encoding="ascii") as f:
        fp = tunnel.fingerprint(ssl.PEM_cert_to_DER_cert(f.read()))
    return f"{ADDR}:{port}/{code}-{base64.b32encode(fp).decode().rstrip('=')}"


async def open_door(db, runtime):
    """Start drserver --open on a free port; return (proc, port, crt, gate_login.key, err-file)."""
    log = os.path.join(runtime, "server.log")
    err = open(os.path.join(runtime, "server.err"), "ab")
    env = {**os.environ, "DRGATE_DB": db, "PYTHONUTF8": "1"}
    proc = subprocess.Popen([sys.executable, "-I", os.path.join(SERVER, "drserver.py"), "--open", f"{ADDR}:0", "--port", "0", "--log", log],
                            env=env, cwd=os.path.join(HERE, ".."), stdout=err, stderr=err)
    for _ in range(150):
        await asyncio.sleep(0.2)
        text = open(log, encoding="utf-8", errors="replace").read() if os.path.exists(log) else ""
        m = re.search(r"door: open for guests at " + re.escape(ADDR) + r":(\d+)", text)
        find = lambda name: next((os.path.join(r, name) for r, _, fs in os.walk(runtime) if name in fs), None)
        crt, keyf = find("door.crt"), find("gate_login.key")
        if m and crt and keyf and os.path.exists(crt) and os.path.exists(keyf):
            return proc, int(m[1]), crt, keyf, err
    err.close()
    proc.terminate()
    raise SystemExit("the server did not open its door")


def account_id(db, name):
    """The id the server gave an account, read back from the save (players: {id: {name,...}})."""
    data = json.load(open(db, encoding="utf-8"))
    for aid, one in data.get("players", {}).items():
        if one.get("name") == name:
            return aid
    return None


async def sign_up(port, print_, name, password):
    g = ad.Guest(port, print_)
    reader, writer = await g.sign_up(name, password)
    writer.close()


def udp_port():
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


async def start_guest(invite, name, password, port, runtime, tag):
    """The real guest tunnel: signs the account in through the door and serves the game on 127.0.0.1:port."""
    folder = os.path.join(runtime, "guest_" + tag)
    os.makedirs(folder, exist_ok=True)
    log = os.path.join(folder, "guest.log")
    env = {**os.environ, "PYTHONUTF8": "1"}
    proc = await asyncio.create_subprocess_exec(
        sys.executable, "-I", os.path.join(SERVER, "guest.py"), "--join", "-", "--port", str(port), "--log", log,
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT, env=env, cwd=folder)
    proc.stdin.write((json.dumps({"invite": invite, "account": {"do": "log in", "name": name, "password": password}}) + "\n").encode())
    await proc.stdin.drain()
    while True:
        line = await asyncio.wait_for(proc.stdout.readline(), 20)
        if not line:
            raise SystemExit(f"guest {tag} ended before it was ready")
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        if msg.get("ready"):
            return proc
        if "error" in msg:
            raise SystemExit(f"guest {tag} refused: {msg}")


class Attacker(simplayers.Player):
    """An invited player with a changed client. Once his character is in, he sends what a good client never would."""
    fired = False

    def arrive(self):
        super().arrive()
        if not self.fired:
            self.fired = True
            asyncio.get_running_loop().call_later(1.0, self.attack)

    def bomb(self):
        """A tiny datagram that the server would have to expand past players.LONGEST to read."""
        if not self.zc:
            return
        body = bytes(50_000_000)
        frame = struct.pack("<IH", 2 + len(body), 0) + body
        comp = self.zc.compress(frame, gate.zstd.ZstdCompressor.FLUSH_BLOCK)
        self.push(self.tx.crypt(comp) if self.tx else comp)

    def deep(self):
        """An entity call whose msgpack is a very deep list, and one with a false, huge type."""
        nest = inner = []
        for _ in range(4000):
            nxt = []
            inner.append(nxt)
            inner = nxt
        self.entity("System.ClientKeepAlive", nest)
        self.entity("System.ClientKeepAlive", {"a": "x" * 2_000_000})

    def attack(self):
        self.world.hits = getattr(self.world, "hits", 0) + 1
        self.bomb()
        self.deep()


async def storm_blacklist(attacker, targets, seconds, social_dir):
    """Add and remove a block over and over: each is a whole-file write of the social store (no calm on c5e2b72d). Counts the real writes by mtime."""
    writes, seen = [], {}
    end = time.perf_counter() + seconds
    i = 0
    while time.perf_counter() < end and attacker.avatar:
        target = targets[i % len(targets)]
        attacker.entity("Friend.AddBlackList", target)
        await asyncio.sleep(0.05)
        attacker.entity("Friend.RemoveBlackList", target)
        await asyncio.sleep(0.05)
        i += 1
        if os.path.isdir(social_dir):
            for fn in os.listdir(social_dir):
                p = os.path.join(social_dir, fn)
                try:
                    m = os.stat(p).st_mtime_ns
                except OSError:
                    continue
                if seen.get(fn) != m:
                    seen[fn] = m
                    writes.append(fn)
    return {"blacklist_ops": i * 2, "social_writes": len(writes)}


async def run(seconds, ballast):
    folder = tempfile.mkdtemp(prefix="attack_game_")
    runtime = os.path.join(folder, "runtime")
    os.makedirs(runtime)
    db = os.path.join(runtime, "gate_db.json")
    # a save the two accounts' characters live in, plus ballast accounts to block
    json.dump({"everybody": True, "avatars": {},
               "players": {f"t{i:05d}": {"name": f"Tgt{i:05d}", "salt": "00", "pass": "x", "recovery": "x", "keys": [], "first": 0} for i in range(ballast)}},
              open(db, "w", encoding="utf-8"))
    simplayers.save(db, 2)  # characters ROLE0 (honest) and ROLE0+1 (attacker)

    proc, port, crt, keyf, err = await open_door(db, runtime)
    print_ = tunnel.fingerprint(ssl.PEM_cert_to_DER_cert(open(crt, encoding="ascii").read()))
    await sign_up(port, print_, "Good", "good-pass-1")
    await sign_up(port, print_, "Bad", "bad-pass-2")
    for _ in range(40):  # the open server saves with a short pause (calm); wait for both ids to be on disk
        await asyncio.sleep(0.25)
        good, bad = account_id(db, "Good"), account_id(db, "Bad")
        if good and bad:
            break
    proc.terminate()
    try:
        proc.wait(5)
    except Exception:
        proc.kill()
    if not (good and bad):
        raise SystemExit("the two accounts were not saved")
    # the owner trick: the characters belong to the two accounts now
    data = json.load(open(db, encoding="utf-8"))
    data["avatars"][str(ROLE0)]["owner"] = good
    data["avatars"][str(ROLE0 + 1)]["owner"] = bad
    json.dump(data, open(db, "w", encoding="utf-8"))

    proc, port, crt, keyf, err = await open_door(db, runtime)  # new port, same certificate and key
    try:
        invite = build_invite(crt, port)
        pg, pb = udp_port(), udp_port()
        good_guest = await start_guest(invite, "Good", "good-pass-1", pg, runtime, "good")
        bad_guest = await start_guest(invite, "Bad", "bad-pass-2", pb, runtime, "bad")

        # drive simplayers in-process, each through its own guest tunnel
        simplayers.gate = gate
        simplayers.NAMES = {index: name for name, index in gate.CLIENT.items()}
        simplayers.ALLOW, simplayers.ROLES, simplayers.PONG = map(gate.rpc_index, ("AllowLoginNow", "GameDBAvatarsRet", "PlayerSystem.ClientPong"))
        a = types.SimpleNamespace(still=True, body=0, listen=2, spot=(-31.0, 5.7, 110.0))
        world = simplayers.World(a, gate.keys.Key.load(keyf))
        loop = asyncio.get_running_loop()
        _, honest = await loop.create_datagram_endpoint(lambda: simplayers.Player(world, GOOD), remote_addr=("127.0.0.1", pg))
        _, attacker = await loop.create_datagram_endpoint(lambda: Attacker(world, BAD), remote_addr=("127.0.0.1", pb))

        before = await ad.rss(proc.pid)
        social_dir = os.path.join(runtime, "social")
        targets = [f"t{i:05d}" for i in range(ballast)] or ["t00000"]
        turn, began, storm = 0, time.monotonic(), None
        while time.monotonic() - began < seconds:
            honest.step(turn)
            attacker.step(turn)
            turn += 1
            if storm is None and attacker.avatar and attacker.fired:
                storm = loop.create_task(storm_blacklist(attacker, targets, max(5, seconds / 3), social_dir))
            await asyncio.sleep(0.1)
        storm_result = (await storm) if storm else {"blacklist_ops": 0, "social_writes": 0}
        after = await ad.rss(proc.pid)
        pings = sorted(honest.pings)
        alive = proc.returncode is None
        try:
            json.load(open(db, encoding="utf-8"))
            whole = True
        except Exception:
            whole = False
        errors = [ln.strip() for ln in open(os.path.join(runtime, "server.log"), encoding="utf-8", errors="replace")
                  if "traceback" in ln.lower() or " error " in ln.lower()]
        report = {
            "server_alive": alive,
            "save_whole": whole,
            "honest_got_in": bool(honest.inside),
            "attacker_got_in": bool(attacker.inside),
            "attacker_put_out": time.monotonic() - honest.last < 5 and not (proc.returncode is None and attacker.inside and time.monotonic() - attacker.last < 5),
            "gate_pings": len(pings),
            "gate_ping_ms_min_med_max": [round(pings[0] * 1000, 1), round(pings[len(pings) // 2] * 1000, 1), round(pings[-1] * 1000, 1)] if pings else [],
            "private_MB_before": round(before["private"] / 1e6, 1), "private_MB_after": round(after["private"] / 1e6, 1),
            "social_dir_MB": round(sum(os.path.getsize(os.path.join(social_dir, f)) for f in os.listdir(social_dir)) / 1e6, 2) if os.path.isdir(social_dir) else 0,
            "attacks": storm_result,
            "server_errors": len(errors),
            "first_errors": errors[:3],
        }
        print(json.dumps(report, indent=2))
        return 0 if alive and whole else 1
    finally:
        for p in ("bad_guest", "good_guest"):
            g = locals().get(p)
            if g and g.returncode is None:
                g.terminate()
        err.close()
        proc.terminate()
        try:
            proc.wait(5)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=30)
    ap.add_argument("--ballast", type=int, default=50, help="accounts to block in the social storm")
    a = ap.parse_args()
    sys.exit(asyncio.run(run(a.seconds, a.ballast)))
