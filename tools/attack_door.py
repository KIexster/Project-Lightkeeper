"""A repeatable attack on a running host, for before every release (docs/online.md). Everything stays on this computer: it starts
`server/drserver.py --open 127.0.0.2:PORT` with a throw-away save and tries to break in as a bad guest, while one honest guest must keep a good
round trip the whole time. At the end it says, in numbers: the server is still alive, its memory has not grown, and the save still reads.

    python -I tools/attack_door.py            # a quick smoke test (small counts)
    python -I tools/attack_door.py --full      # the counts of a real run (slower)

It needs nothing of the real game: a fresh runtime folder is made under the system's temp. No address but 127.0.0.2 is ever used, and nothing is
opened to the outside. This is a test tool; it never runs against anybody's real server."""
import argparse
import asyncio
import json
import os
import secrets
import ssl
import struct
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(HERE, "..", "server")
sys.path.insert(0, SERVER)
import keys      # noqa: E402
import passkey   # noqa: E402
import rules  # noqa: E402
import tunnel    # noqa: E402

ADDR = "127.0.0.2"
GAME = struct.pack(">I", 1 << 24 | 0x22) + b"\x11\x94"  # a six-byte prefix that is not the "offline" one: a plausible inner game packet start


RSS_PS = """
$ids=@({pid}); $all=Get-CimInstance Win32_Process
do {{ $n=$ids.Count; foreach($p in $all){{ if(($ids -contains $p.ParentProcessId) -and -not ($ids -contains $p.ProcessId)){{ $ids+=$p.ProcessId }} }} }} while($ids.Count -ne $n)
$procs=Get-Process -Id $ids -ErrorAction SilentlyContinue | Where-Object {{ $_.ProcessName -eq 'python' }}
'{{0}},{{1}},{{2}}' -f [int64](($procs|Measure-Object WorkingSet64 -Sum).Sum),[int64](($procs|Measure-Object PeakWorkingSet64 -Sum).Sum),[int64](($procs|Measure-Object PrivateMemorySize64 -Sum).Sum)
"""


async def rss(pid):
    """Memory of the whole server process tree (drserver runs the real server as a child python.exe), in bytes, through PowerShell."""
    out = await asyncio.create_subprocess_exec(
        "powershell", "-NoProfile", "-Command", RSS_PS.format(pid=pid),
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    data, _ = await out.communicate()
    try:
        ws, peak, priv = (int(x) for x in data.decode().strip().split(","))
        return {"working_set": ws, "peak_working_set": peak, "private": priv}
    except ValueError:
        return {"working_set": -1, "peak_working_set": -1, "private": -1}


class Guest:
    """A client of the door, honest or not, built on the same tunnel the real guest uses."""
    def __init__(self, port, print_):
        self.address, self.port, self.print = ADDR, port, print_
        self.key = tunnel.key_for(secrets.token_bytes(32), print_)  # a new computer each time
        self.tls = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        self.tls.check_hostname, self.tls.verify_mode = False, ssl.CERT_NONE
        self.tls.minimum_version = ssl.TLSVersion.TLSv1_3
        self.seal = self.number = None

    async def connect(self, hello, timeout=10):
        async with asyncio.timeout(timeout):
            reader, writer = await asyncio.open_connection(self.address, self.port, ssl=self.tls, server_hostname="lightkeeper")
            if not secrets.compare_digest(tunnel.fingerprint(writer.get_extra_info("ssl_object").getpeercert(True)), self.print):
                writer.transport.abort()
                raise tunnel.Refused("wrong host")
            writer.write(tunnel.MAGIC + tunnel.pack(hello))
            await writer.drain()
            return reader, writer

    async def sign_up(self, name, password="a-good-one-9"):
        account = {"do": "sign up", "name": name, "pass": passkey.make(name, password, self.print.hex())}
        hello = {"version": tunnel.VERSION, "release": rules.release(), "key": self.key, "invite": None, "account": account, "voice": 7}
        for attempt in range(4):  # loopback shares one rate bucket; a legit sign-up may meet the door's flood guard and wait it out
            try:
                reader, writer = await self.connect(hello)
                break
            except (ConnectionResetError, ConnectionAbortedError, asyncio.IncompleteReadError):
                if attempt == 3:
                    raise
                await asyncio.sleep(2.5)
        answer = await asyncio.wait_for(tunnel.take(reader), 10)
        if "session" not in answer:
            writer.close()
            raise tunnel.Refused(f"{answer.get('error')} ({answer.get('why')})")
        self.session, self.number = answer["session"], bytes.fromhex(answer["number"])
        self.seal = tunnel.Seal(self.number, bytes.fromhex(answer["key"]), tunnel.TO_HOST, tunnel.TO_GUEST)
        return reader, writer


async def healthy(port, print_, stop, pings):
    """One honest guest that holds the "first" connection and times the door's answer the whole time."""
    g = Guest(port, print_)
    reader, writer = await g.sign_up("Honest")
    counter = [0]
    sock = await asyncio.get_running_loop().create_datagram_endpoint(asyncio.DatagramProtocol, remote_addr=(ADDR, port))
    try:
        while not stop.is_set():
            t = time.perf_counter()
            writer.write(tunnel.pack({}))
            await writer.drain()
            await asyncio.wait_for(tunnel.take(reader), 5)
            pings.append((time.perf_counter() - t) * 1000)
            counter[0] += 1
            g.seal.sent = counter[0]
            sock[0].sendto(g.seal.close(1, GAME + b"hello", counter[0]), None)  # a real game datagram, so his session lives
            await asyncio.sleep(0.2)
    finally:
        sock[0].close()
        writer.close()


# ---- the attacks ----
async def junk_before_and_after_tls(port, print_, n):
    """Rubbish and half messages, very long ones, and connections that say nothing."""
    done = {"refused_raw": 0, "silent": 0, "oversize": 0}

    async def one(payload, wait_tls):
        try:
            if wait_tls:
                g = Guest(port, print_)
                reader, writer = await g.connect({"version": tunnel.VERSION, "release": rules.release(), "key": g.key, "invite": None, "account": None, "voice": 7}, timeout=6)
                writer.write(payload)  # junk after a real TLS + hello
                await writer.drain()
                await asyncio.wait_for(reader.read(100), 4)
                writer.close()
            else:
                reader, writer = await asyncio.wait_for(asyncio.open_connection(ADDR, port), 6)
                writer.write(payload)  # plain bytes, never TLS
                await writer.drain()
                await asyncio.wait_for(reader.read(100), 4)
                writer.close()
        except Exception:
            pass
    await asyncio.gather(*[one(b"", False) for _ in range(n)])                       # silent / empty
    done["silent"] = n
    await asyncio.gather(*[one(b"GET / HTTP/1.1\r\n\r\n" + os.urandom(200), False) for _ in range(n)])  # junk, never TLS
    done["refused_raw"] = n
    await asyncio.gather(*[one(struct.pack("<I", 1 << 30) + os.urandom(4096), True) for _ in range(n)])  # a huge length after TLS
    done["oversize"] = n
    return done


async def many_at_once(port, print_, n):
    """Many connections that hang in the handshake at the same time: the door must cap them, not fall over."""
    conns = []
    for _ in range(n):
        try:
            conns.append(await asyncio.wait_for(asyncio.open_connection(ADDR, port), 4))
        except Exception:
            break
    await asyncio.sleep(1.0)
    for reader, writer in conns:
        writer.transport.abort()
    return {"opened_at_once": len(conns)}


async def bad_datagrams(port, print_, n):
    """A real guest, then datagrams that are forged, old, repeated, cut off, or wear another guest's number."""
    a, b = Guest(port, print_), Guest(port, print_)
    ra, wa = await a.sign_up("Vita")
    rb, wb = await b.sign_up("Wolf")
    loop = asyncio.get_running_loop()
    sock, _ = await loop.create_datagram_endpoint(asyncio.DatagramProtocol, remote_addr=(ADDR, port))
    good = a.seal.close(1, GAME + b"mine", 1)
    forged = tunnel.Seal(b.number, a.seal.key, tunnel.TO_HOST, tunnel.TO_GUEST).close(1, GAME + b"not mine", 1)  # b's number, a's key
    packets = ([good]                                               # one real, as a control
               + [good[:i] for i in range(0, len(good), 7)]          # cut off at many places
               + [good] * 5                                          # the very same, again and again (replay)
               + [good[:-1] + bytes([good[-1] ^ 1])] * n             # the mark turned by one bit
               + [bytes(8) + os.urandom(40) for _ in range(n)]       # an unknown session number
               + [a.number + os.urandom(2000)]                       # far too long
               + [forged] * 5)                                       # a's packet in b's name
    for p in packets:
        sock.sendto(p, None)
        await asyncio.sleep(0.001)
    await asyncio.sleep(0.5)
    sock.close()
    for w in (wa, wb):
        w.close()
    return {"datagrams_sent": len(packets)}


async def bad_inner(port, print_, n):
    """A logged-in guest sends inner game packets with false lengths and numbers (KCP cmd 0x51/0x55/0x56/0x52, bad sn/una/ts/len)."""
    g = Guest(port, print_)
    r, w = await g.sign_up("Troll")
    loop = asyncio.get_running_loop()
    sock, _ = await loop.create_datagram_endpoint(asyncio.DatagramProtocol, remote_addr=(ADDR, port))
    sent = 0
    for i in range(1, n + 1):
        cmd = (0x51, 0x55, 0x56, 0x52)[i % 4]
        conv = os.urandom(4)
        # KCP-ish header: conv(4) cmd(1) frg(1) wnd(2) ts(4) sn(4) una(4) len(4) + body
        length = (1 << 31) if i % 3 == 0 else secrets.randbelow(1 << 20)  # often a lie
        body = os.urandom(secrets.randbelow(40))
        seg = conv + bytes([cmd, i % 8]) + os.urandom(2) + os.urandom(4) + struct.pack("<I", secrets.randbelow(1 << 32)) \
            + struct.pack("<I", secrets.randbelow(1 << 32)) + struct.pack("<I", length) + body
        inside = GAME + seg
        sock.sendto(g.seal.close(1, inside, i), None)
        sent += 1
        if i % 50 == 0:
            await asyncio.sleep(0.005)
    await asyncio.sleep(0.5)
    sock.close()
    w.close()
    return {"inner_packets": sent}


async def save_storm(port, print_, seconds, db_path):
    """A logged-in guest logs in again and again: every admit saves the whole file. On an open server saves are meant to wait (GateDb.calm/soon),
    so one big write can happen at most every ~10x its cost, never once per login. We count the real writes and watch the honest guest's ping."""
    g = Guest(port, print_)
    await g.sign_up("Storm", "storm-pass-7")
    writes, stop = [], asyncio.Event()

    async def count():  # a write replaces gate_db.json; its mtime changes once per real write, however many logins asked for one
        last = None
        while not stop.is_set():
            try:
                m = os.stat(db_path).st_mtime_ns
                if m != last:
                    writes.append(time.perf_counter())
                    last = m
            except OSError:
                pass
            await asyncio.sleep(0.03)
    watch = asyncio.create_task(count())
    end, tries = time.perf_counter() + seconds, 0
    while time.perf_counter() < end:
        bad = Guest(port, print_)  # a fresh TLS each time, as a reconnecting client would
        account = {"do": "log in", "name": "Storm", "pass": passkey.make("Storm", "storm-pass-7", bad.print.hex())}
        try:
            reader, writer = await bad.connect({"version": tunnel.VERSION, "release": rules.release(), "key": bad.key, "invite": None, "account": account, "voice": 7}, timeout=6)
            await asyncio.wait_for(tunnel.take(reader), 6)
            writer.close()
            tries += 1
        except Exception:
            await asyncio.sleep(0.25)  # the door's flood guard; wait it out
    await asyncio.sleep(max(1, int(seconds)))  # let a pending due-save land
    stop.set()
    await watch
    gaps = [round(writes[i] - writes[i - 1], 2) for i in range(1, len(writes))]
    return {"storm_logins": tries, "real_writes": len(writes), "write_gaps_s": gaps[:12]}


async def wrong_passwords(port, print_, n):
    """Many wrong passwords in a row from one address: the door must slow down, never lock the real account out."""
    g = Guest(port, print_)
    await g.sign_up("Target", "the-real-one-1")
    waited = 0
    for i in range(n):
        bad = Guest(port, print_)
        account = {"do": "log in", "name": "Target", "pass": passkey.make("Target", f"guess{i}", bad.print.hex())}
        try:
            reader, writer = await bad.connect({"version": tunnel.VERSION, "release": rules.release(), "key": bad.key, "invite": None, "account": account, "voice": 7}, timeout=6)
            answer = await asyncio.wait_for(tunnel.take(reader), 6)
            waited += answer.get("why") == "wait"
            writer.close()
        except Exception:
            pass
    return {"login_tries": n, "told_to_wait": waited}


def seed(db, accounts, artifacts):
    """A throw-away save with `accounts` ballast players, each owning one avatar of `artifacts` entries, so that writing the whole file costs
    something (claude-4 measured 549 ms for 300 accounts x 1,000). everybody=True lets the harness sign up without an invite (the invite path is
    in tools/test_door.py). The ballast is owned by its own ids, never by the attacker, so heavy() does not refuse him."""
    players, avatars = {}, {}
    for i in range(accounts):
        aid = f"ballast{i:06d}"
        players[aid] = {"name": f"Ballast{i:06d}", "salt": "00", "pass": "x", "recovery": "x", "keys": [], "first": 0}
        avatars[f"{i:016d}"] = {"owner": aid, "name": f"Ballast{i:06d}", "region": 0,
                                "artifacts": {str(k): [k, k + 1, k + 2, "seen"] for k in range(artifacts)}}
    with open(db, "w", encoding="utf-8") as f:
        json.dump({"everybody": True, "players": players, "avatars": avatars}, f)


async def run(full, db_accounts, db_artifacts, storm_seconds, repeat):
    counts = dict(junk=40, many=60, datagrams=1, inner=600, logins=30) if full else dict(junk=8, many=20, datagrams=1, inner=120, logins=8)
    folder = tempfile.mkdtemp(prefix="attack_door_")
    runtime = os.path.join(folder, "runtime")
    os.makedirs(runtime)
    db = os.path.join(runtime, "gate_db.json")
    seed(db, db_accounts, db_artifacts)
    env = {**os.environ, "DRGATE_DB": db, "DRGATE_AVATAR": "0", "PYTHONUTF8": "1"}
    log = os.path.join(runtime, "server.log")
    # let the server pick the door port; read it (and the certificate's place) back from the log
    err = open(os.path.join(runtime, "server.err"), "wb")
    proc = subprocess.Popen([sys.executable, "-I", os.path.join(SERVER, "drserver.py"), "--open", f"{ADDR}:0",
                             "--port", "0", "--log", log], env=env, cwd=os.path.join(HERE, ".."), stdout=err, stderr=err)
    try:
        import re
        print_, port = None, None
        for _ in range(100):
            await asyncio.sleep(0.2)
            text = open(log, encoding="utf-8", errors="replace").read() if os.path.exists(log) else ""
            found = re.search(r"door: open for guests at " + re.escape(ADDR) + r":(\d+)", text)
            crt = next((os.path.join(root, "door.crt") for root, _, files in os.walk(runtime) if "door.crt" in files), None)
            if found and crt and os.path.exists(crt):
                port = int(found[1])
                with open(crt, encoding="ascii") as f:
                    print_ = tunnel.fingerprint(ssl.PEM_cert_to_DER_cert(f.read()))
                break
        if print_ is None or port is None:
            raise SystemExit("the server did not open its door")
        before = await rss(proc.pid)
        stop, pings = asyncio.Event(), []
        beat = asyncio.create_task(healthy(port, print_, stop, pings))
        await asyncio.sleep(0.5)
        results = {}
        # Legit sessions and the UDP attacks first: they need to reach the door, so they stay inside one rate window (40 / 10 s / address)
        results.update(await bad_datagrams(port, print_, counts["datagrams"]))
        results.update(await bad_inner(port, print_, counts["inner"]))
        await asyncio.sleep(11)  # let the door's per-address rate window clear before the next set of real connections
        results.update(await wrong_passwords(port, print_, counts["logins"]))
        await asyncio.sleep(11)
        results.update(await save_storm(port, print_, storm_seconds, db))  # try to make it save all the time (claude-4, 3255)
        await asyncio.sleep(11)
        mid = await rss(proc.pid)  # after every real session is made, before the pure connection floods: isolates warm-up from any flood leak
        # The connection floods last, repeated: these are meant to meet the door's guard (crowded/WAITING/RATE). We ask that it survives and that
        # memory does not climb with each round (flat = CPython arenas not returned; climbing by the same step each time = a leak). claude-4, 3261.
        flood_private_MB = []
        for _ in range(repeat):
            results.update(await many_at_once(port, print_, counts["many"]))
            results.update(await junk_before_and_after_tls(port, print_, counts["junk"]))
            await asyncio.sleep(3)  # let transient handshake buffers be freed before the reading
            flood_private_MB.append(round((await rss(proc.pid))["private"] / 1e6, 1))
        results["flood_rounds_private_MB"] = flood_private_MB
        await asyncio.sleep(1.0)
        stop.set()
        await beat
        after = await rss(proc.pid)
        alive = proc.poll() is None
        try:
            with open(db, encoding="utf-8") as f:
                json.load(f)
            whole = True
        except Exception:
            whole = False
        ok = sorted(pings)
        report = {
            "mode": "full" if full else "smoke",
            "server_alive": alive,
            "save_whole": whole,
            "working_set_MB_before": round(before["working_set"] / 1e6, 1), "working_set_MB_after": round(after["working_set"] / 1e6, 1),
            "peak_working_set_MB": round(after["peak_working_set"] / 1e6, 1),
            "private_MB_before": round(before["private"] / 1e6, 1),
            "private_MB_after_sessions": round(mid["private"] / 1e6, 1), "private_MB_after": round(after["private"] / 1e6, 1),
            "private_grew_MB_total": round((after["private"] - before["private"]) / 1e6, 1),
            "private_grew_MB_during_floods": round((after["private"] - mid["private"]) / 1e6, 1),
            "db_size_MB": round(os.path.getsize(db) / 1e6, 1),
            "healthy_pings": len(ok),
            "healthy_ping_ms_min_med_max": [round(ok[0], 1), round(ok[len(ok) // 2], 1), round(ok[-1], 1)] if ok else [],
            "healthy_ping_ms_worst5": [round(x, 1) for x in ok[-5:]],
            "attacks": results,
        }
        print(json.dumps(report, indent=2))
        return 0 if alive and whole else 1
    except BaseException:
        print("RUNTIME FOLDER:", runtime)
        if os.path.exists(log):
            print("--- server.log tail ---\n" + "\n".join(open(log, encoding="utf-8", errors="replace").read().splitlines()[-25:]))
        raise
    finally:
        err.close()
        proc.terminate()
        try:
            proc.wait(5)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", action="store_true", help="the counts of a real run; without it a quick smoke test")
    ap.add_argument("--db-accounts", type=int, default=0, help="ballast accounts to pre-seed, so the whole-file save costs something")
    ap.add_argument("--db-artifacts", type=int, default=1000, help="artifact entries per ballast avatar")
    ap.add_argument("--storm-seconds", type=float, default=8.0, help="how long the save-storm logs in over and over")
    ap.add_argument("--repeat-floods", type=int, default=0, help="send the connection flood this many times, reading memory after each (0 = full:5, smoke:2)")
    a = ap.parse_args()
    repeat = a.repeat_floods or (5 if a.full else 2)
    sys.exit(asyncio.run(run(a.full, a.db_accounts, a.db_artifacts, a.storm_seconds, repeat)))
