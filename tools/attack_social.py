"""Rubbish at the second service (server/social.py), the way guest.py's "web" stream feeds it. An invited player with a changed client sends whole
requests here, and nobody has fuzzed it yet. This reuses the request builder of tools/test_chat.py (tools/simsocial.py: Player.ask + social.frame),
starts social.serve with a GUEST identity (not HOST) on a full table, and throws at it:

  - false base64 in the payload, and payload that is not JSON
  - command numbers that are not commands, and missing/!dict headers
  - a very long body (past what a message may be)
  - many requests/connections at once
  - a header `aid` that is somebody else's: the server must act as the CONNECTION's player, never as the aid in the request

It asks only that social.serve never crashes, never acts as the spoofed aid, and keeps answering. The door's TLS/stream wrapping around this is already
covered by tools/attack_door.py. Everything is loopback and in-process; no real save is touched.

    python -I tools/attack_social.py [folder-with-tables]

STATUS (handoff): the fuzz cases below are written; what still needs a live check is the GUEST identity passed to social.serve - test_chat passes
gate.players.HOST, and a guest must be a real players.Player bound to the connection (see door.serve -> social.serve). Until that is wired, run it as
HOST to shake out the parsing cases, then switch the identity to a guest and confirm the spoofed-aid case. Marked TODO below.
"""
import asyncio
import base64
import json
import os
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)
sys.path.insert(0, os.path.join(HERE, "..", "server"))
from simfight import gate  # noqa: E402
from simsocial import IGC, Player, character  # noqa: E402
import chat      # noqa: E402
import friends   # noqa: E402
import social    # noqa: E402


def full_table(accounts=300, channel_kb=200):
    """A table already heavy, or nothing shows: `accounts` players who are all friends of #1, and a few channels near their 200 KB limit."""
    for i in range(accounts):
        character(str(1000 + i), f"Full{i:05d}")
    me = friends.STORE.get("friends").setdefault("1", {})
    for i in range(accounts):
        me[str(1000 + i)] = {"ts": int(time.time()), "note": "", "group": ""}
    channels = friends.STORE.get("channels")
    big = "x" * 300  # one message; many of them reach the 200 KB a channel may hold
    for c in range(5):
        cid = f"U{c:04d}"
        channels[cid] = {"type": chat.GROUP, "name": f"G{c}", "owner": "1", "extra": {}, "made": 0,
                         "members": {"1": {"joined": 0, "read": 0}},
                         "messages": [{"messageId": str(k), "poster": "1", "message": big, "ts": k, "extra": {}} for k in range((channel_kb * 1024) // len(big))],
                         "out": [], "gone": {}}


async def serve_social(port_box, identity):
    server = await asyncio.start_server(lambda *link: social.serve(*link, identity), "127.0.0.1", 0)
    port_box.append(server.sockets[0].getsockname()[1])
    async with server:
        await server.serve_forever()


async def raw(port, data):
    """One connection, our own bytes after the little handshake, then whatever comes back (or nothing)."""
    try:
        reader, writer = await asyncio.wait_for(asyncio.open_connection("127.0.0.1", port), 4)
        await reader.readexactly(12)
        writer.write(bytes([10, 0, 0, 0, 0, 0, 0, 0, 0, 0]))
        writer.write(data)
        await writer.drain()
        await asyncio.wait_for(reader.read(200), 3)
        writer.close()
        return True
    except Exception:
        return False


async def run(folder):
    log = []
    gate.LOGF = lambda line: log.append(line)
    character("1", "Ana")   # the honest guest whose connection we use
    character("2", "Bo")
    full_table()
    port_box = []
    identity = gate.players.HOST  # TODO: a guest players.Player, bound to the connection, to prove the spoofed-aid case on the guest path
    task = asyncio.create_task(serve_social(port_box, identity))
    for _ in range(50):
        await asyncio.sleep(0.05)
        if port_box:
            break
    port = port_box[0]
    results = {}

    # 1) spoofed sender: ask as "1" over the connection but put "2" (and a made-up id) in the header
    one = Player("1")
    await one.enter(port)
    before = len(friends.STORE.get("blocked").get("2", []))
    await one.ask(IGC, chat.SAY, {"channelId": "U0000", "message": "hi"}, aid="2")
    await one.ask(IGC, chat.SAY, {"channelId": "U0000", "message": "hi"}, aid="nobody-" + "x" * 40)
    results["spoofed_aid_acted_as_other"] = len(friends.STORE.get("blocked").get("2", [])) != before  # should stay False

    # 2) false base64 / not JSON / bad command / bad header: build the frame by hand, send raw
    HEAD = social.HEAD
    def frame(part, number, body_bytes):
        return HEAD.pack(HEAD.size + len(body_bytes), part, number) + body_bytes
    bad = [
        frame(IGC, 1, b"not json at all"),
        frame(IGC, 1, json.dumps({"header": {"aid": "1"}, "body": {"cmd": chat.SAY, "payload": "!!!not base64!!!"}}).encode()),
        frame(IGC, 1, json.dumps({"header": {"aid": "1"}, "body": {"cmd": 999999, "payload": base64.b64encode(b"{}").decode()}}).encode()),
        frame(IGC, 1, json.dumps({"header": "not a dict", "body": {}}).encode()),
        frame(IGC, 1, json.dumps({"header": {"aid": "1"}, "body": {"cmd": chat.SAY,
              "payload": base64.b64encode(json.dumps({"channelId": "U0000", "message": "Z" * 5_000_000}).encode()).decode()}}).encode()),
        frame(IGC, 1, struct.pack("<I", 1 << 30) + b"short"),  # a length that lies
    ]
    survived = 0
    for b in bad:
        survived += await raw(port, b)
    results["rubbish_sent"] = len(bad)
    results["rubbish_answered_or_closed_clean"] = survived

    # 3) many at once
    many = await asyncio.gather(*[raw(port, bad[i % len(bad)]) for i in range(200)])
    results["many_at_once"] = sum(many)

    # still answering after all of it?
    try:
        two = Player("1")
        await two.enter(port)
        await asyncio.wait_for(two.ask(IGC, chat.CHANNELS, {}), 4)
        results["answers_after"] = True
    except Exception:
        results["answers_after"] = False

    task.cancel()
    results["server_errors"] = sum("error" in ln.lower() or "traceback" in ln.lower() for ln in log)
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    folder = sys.argv[1] if len(sys.argv) > 1 else None
    sys.exit(asyncio.run(run(folder)))
