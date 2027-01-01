"""The door for players on other computers: drserver.py --open ADDRESS[:PORT]. Without that option none of this runs, and the server can be reached
from this computer only (docs/online.md).

A guest comes through TLS, shows his key and the invite, and players.py says who he is. Only then he reaches a part of the server, and only these: the
game server, the chat, the voice node, and the web questions about name cards and rankings. Files of the game are never given out: a guest has his own."""
import asyncio
import collections
import itertools
import json
import os
import random
import secrets
import ssl
import struct
import time

import gate
import keys
import players
import rules
import social
import tunnel
import voice

HELLO = 10       # seconds for TLS and the first message
WAITING = 32     # connections that have not said yet who they are, all together
RATE = 40        # new connections of one address in ten seconds
BACK = 30        # seconds that a guest may be away before his place is given up
QUIET = 20       # seconds without a sign of life on the first connection
STREAMS = 12     # connections of one guest at a time
FLOWS = 6        # of his game's sockets, those of the last minutes
FLOW_ENDS = 150  # seconds: longer than the game server keeps a session that says nothing
DATAGRAM = 1500  # bytes at most
BURST, STEADY = 3000, 1500  # datagrams of one guest: at once, and a second
BEHIND = 4 << 20  # bytes that may wait for somebody who does not read
LINE = 100       # who can wait for a place
LOOK = 2         # seconds between two looks whether there is one
WEB = 64 << 10   # bytes of a web question

DOOR = None      # the one that is open


def drop(who, text):
    """Everything of this player ends now: players.py, when he is kicked, banned or has come a second time."""
    if DOOR:
        for guest in [one for one in DOOR.guests.values() if one.who is who]:
            DOOR.leave(guest, text)


class Flow:
    """One socket of a guest's game. The game server takes it for his address."""

    def __init__(self, guest, number):
        self.guest, self.number, self.used = guest, number, time.monotonic()

    def __repr__(self):
        return f"guest {self.guest.who.id}, {self.number}"

    def packet(self, data):
        return self.guest.seal.close(self.number, data, next(self.guest.counter))

    def send(self, data):
        if DOOR and self.guest.where:
            DOOR.datagrams.transport.sendto(self.packet(data), self.guest.where)

    def send_beside(self, data):
        """From another thread, which must not use the transport (gate.Heart)"""
        if DOOR and self.guest.where and DOOR.datagrams.sock:
            DOOR.datagrams.sock.sendto(self.packet(data), self.guest.where)


class Guest:
    def __init__(self, who, voice_port):
        self.who, self.token, self.number, self.key = who, secrets.token_hex(32), secrets.token_bytes(8), secrets.token_bytes(32)
        self.seal = tunnel.Seal(self.number, self.key, tunnel.TO_GUEST, tunnel.TO_HOST)
        self.counter = itertools.count(1)  # gate.Heart sends from another thread
        self.voice = f"127.0.0.1:{voice_port}"  # where his own game finds the voice node
        self.where = None    # his address for datagrams: that of the newest one with his mark
        self.flows, self.writers = {}, set()
        self.first = None    # the connection that says that he is there
        self.away = None     # since when it is gone
        self.may, self.since = BURST, time.monotonic()

    def flow(self, number):
        now = time.monotonic()
        if number not in self.flows:
            self.flows = {n: one for n, one in self.flows.items() if now - one.used < FLOW_ENDS}
            if len(self.flows) >= FLOWS:
                return None
            self.flows[number] = Flow(self, number)
        self.flows[number].used = now
        return self.flows[number]

    def too_many(self):
        now = time.monotonic()
        self.may, self.since = min(BURST, self.may + (now - self.since) * STEADY), now
        if self.may < 1:
            return True
        self.may -= 1
        return False


class Datagrams(asyncio.DatagramProtocol):
    def __init__(self, door):
        self.door = door

    def connection_made(self, transport):
        self.transport = transport
        self.sock = getattr(transport.get_extra_info("socket"), "_sock", None)  # for gate.Heart

    def datagram_received(self, data, addr):
        guest = self.door.guests.get(data[:8])
        if not guest or len(data) > DATAGRAM or guest.too_many():
            return
        opened = guest.seal.open(data)
        if not opened:
            return
        number, inside, newest = opened
        if newest:
            guest.where = addr
        if len(inside) < 6 or inside[:4] == OFFLINE:
            return
        flow = guest.flow(number)
        if flow:
            gate.GateUdp.here.datagram_received(inside, flow)

    def error_received(self, exc):
        pass


OFFLINE = bytes(int(one) for one in gate.OFFLINE.split("."))


class Door:
    def __init__(self, folder, log, name="Lightkeeper"):
        self.name = name  # as the guests see it in their list
        self.public = None  # (address, port) where guests find us, if that is not where we listen
        self.log, self.guests = log, {}  # number of the session: the guest
        self.line, self.numbers, self.next = {}, {}, itertools.count()  # who waits because the server is full: (his number, his connection)
        self.waiting, self.came = 0, collections.defaultdict(collections.deque)
        key, crt = os.path.join(folder, "door.key"), os.path.join(folder, "door.crt")
        if not os.path.exists(key):  # who the host is. It goes with the copies of the save: without it no player is known any more
            keys.Key.new().save(key + ".tmp")
            os.replace(key + ".tmp", key)
        if not os.path.exists(crt):
            mine = keys.Key.load(key)
            text = keys.certificate("Lightkeeper host", mine, 3650, "Lightkeeper host", mine)
            with open(crt + ".tmp", "w", encoding="ascii", newline="\n") as f:
                f.write(text)
            os.replace(crt + ".tmp", crt)
        with open(crt, encoding="ascii") as f:
            self.print = tunnel.fingerprint(ssl.PEM_cert_to_DER_cert(f.read()))
        self.tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.tls.minimum_version = ssl.TLSVersion.TLSv1_3
        self.tls.load_cert_chain(crt, key)

    async def open(self, address, port):
        global DOOR
        if address in ("", "0.0.0.0", "::", "*"):
            raise SystemExit("--open needs one address of this computer, not all of them")
        loop = asyncio.get_running_loop()
        for last in range(9, -1, -1):
            self.server = None
            try:
                self.server = await asyncio.start_server(self.knock, address, port or random.randrange(20000, 49000), limit=1 << 17)
                self.address, self.port = self.server.sockets[0].getsockname()[:2]
                sock = gate.udp_socket(self.address, self.port)
                break
            except OSError:  # somebody uses it, or Windows keeps it for itself: whole blocks, others for TCP than for UDP
                if self.server:
                    self.server.close()
                if port or not last:
                    raise
        _, self.datagrams = await loop.create_datagram_endpoint(lambda: Datagrams(self), sock=sock)
        DOOR = self
        self.task = loop.create_task(self.look_after())
        self.log(f"door: open for guests at {self.address}:{self.port}")

    def invite(self, code):
        """The text that the host gives to a friend"""
        address, port = self.public or (self.address, self.port)
        return tunnel.invite(address, port, code, self.print)

    def close(self):
        global DOOR
        for guest in list(self.guests.values()):
            self.leave(guest, "The host has closed the server.")
        for _, writer in self.line.values():
            writer.write(tunnel.pack({"error": "The host has closed the server.", "why": "end"}))
            writer.close()
        self.task.cancel()
        self.server.close()
        self.datagrams.transport.close()
        DOOR = None

    async def look_after(self):
        while True:
            await asyncio.sleep(1)
            now = time.monotonic()
            for guest in list(self.guests.values()):
                if guest.away and now - guest.away > BACK:
                    self.leave(guest, "")
                elif any(one.transport.get_write_buffer_size() > BEHIND for one in guest.writers):
                    self.leave(guest, "The connection is too slow.")
                else:
                    players.weigh(guest.who)
            for address, times in list(self.came.items()):
                if now - times[-1] > 10:
                    del self.came[address]

    def leave(self, guest, text):
        if self.guests.pop(guest.number, None) is None:
            return
        self.log(f"door: guest {guest.who.id} is gone{': ' + text if text else ''}")
        if text and guest.first:
            guest.first.write(tunnel.pack({"end": text}))
        for writer in list(guest.writers):
            writer.close()
        for session in list(gate.GateUdp.here.sessions.values()) if gate.GateUdp.here else []:
            if getattr(session.addr, "guest", None) is guest:
                session.last_seen = min(session.last_seen, time.monotonic() - 110)  # the ticker lets him go in ten seconds, as if his game had ended
        players.gone(guest.who)

    # ---- connections ----
    def crowded(self, address):
        now, times = time.monotonic(), self.came[address]
        while times and now - times[0] > 10:
            times.popleft()
        times.append(now)
        if len(times) > RATE:
            times.popleft()
            return True
        return self.waiting >= WAITING

    async def knock(self, reader, writer):
        address = writer.get_extra_info("peername")[0]
        if self.crowded(address):
            writer.transport.abort()
            return
        self.waiting += 1
        guest = None
        try:
            try:
                async with asyncio.timeout(HELLO):
                    await writer.start_tls(self.tls, ssl_handshake_timeout=HELLO)
                    if await reader.readexactly(4) != tunnel.MAGIC:
                        return
                    hello = await tunnel.take(reader)
            finally:
                self.waiting -= 1
            if "session" not in hello:
                guest = await self.enter(hello, address, reader, writer)
            else:
                guest = next((one for one in self.guests.values() if secrets.compare_digest(one.token.encode(), str(hello["session"]).encode())), None)
            if not guest or len(guest.writers) >= STREAMS or guest.number not in self.guests:
                if "session" in hello:
                    writer.write(tunnel.pack({"error": "The host does not know this connection any more."}))
                    await writer.drain()
                return
            guest.writers.add(writer)
            await self.serve(guest, hello.get("kind", "first"), reader, writer)
        except Exception as error:  # a guest can send anything
            self.log(f"door: {address}: closed ({type(error).__name__})")
        finally:
            if guest:
                guest.writers.discard(writer)
                if guest.first is writer:
                    guest.first, guest.away = None, time.monotonic()
            writer.close()

    async def enter(self, hello, address, reader, writer):
        welcome = {}
        try:
            if hello.get("version") != tunnel.VERSION:
                raise players.Refused("version", "You and the host have different versions of Lightkeeper.")
            if hello.get("release") != rules.release():
                raise players.Refused("version", "You and the host have different versions of Lightkeeper. Both need the same one, best the newest.")
            port = hello.get("voice")
            if not isinstance(port, int) or not 0 < port < 65536:
                raise players.Refused("version", "Your Lightkeeper did not say where its voice chat is.")
            asks = {name: hello.get(name) for name in ("version", "key", "invite", "account")}
            try:
                who = await players.admit(asks, address, len(self.line))
            except players.Refused as refused:
                if refused.why != "full" or len(self.line) >= LINE:
                    raise
                welcome = refused.welcome
                who = await self.wait({**asks, "invite": None, "account": None}, refused.who, welcome, address, reader, writer)
            if who is None or who is players.HOST:
                raise players.Refused("login", "The host did not recognise you.")
        except players.Refused as refused:
            self.log(f"door: {address} was refused: {refused}")
            writer.write(tunnel.pack({"error": str(refused), "why": getattr(refused, "why", "")}))
            await writer.drain()
            return None
        guest = Guest(who, port)
        self.guests[guest.number] = guest
        self.log(f"door: guest {who.id} is here")
        writer.write(tunnel.pack({"session": guest.token, "number": guest.number.hex(), "key": guest.key.hex(), "login key": gate.LOGIN_KEY.pem.decode(),
                                  "voice": bool(voice.NODE.address), "welcome": {**welcome, **getattr(who, "welcome", {})}, "server": self.name,
                                  "role": players.known().get(who.id, {}).get("role", "player")}))
        await writer.drain()
        return guest

    async def wait(self, asks, who, welcome, address, reader, writer):
        """The server is full: he waits for a place on this connection and hears how many are before him. Who loses it for a moment keeps his number."""
        now = time.monotonic()
        self.numbers = {one: (number, until) for one, (number, until) in self.numbers.items() if until > now}
        number = self.numbers[who][0] if who in self.numbers else next(self.next)
        if who in self.line:  # he waits already, at another computer or on a connection that is gone
            self.line.pop(who)[1].close()
        self.line[who] = mine = (number, writer)
        self.log(f"door: {who} waits, {len(self.line)} in the line")
        try:
            while True:
                ahead = sum(one[0] < number for one in self.line.values())
                writer.write(tunnel.pack({"wait": ahead + 1, "welcome": {**welcome, "server": self.name}}))
                await writer.drain()
                async with asyncio.timeout(QUIET):
                    if (await tunnel.take(reader)).get("bye"):
                        raise ConnectionError("he does not wait")
                await asyncio.sleep(LOOK)
                if self.line.get(who) is not mine:
                    raise players.Refused("login", "You wait at another computer now.")
                try:  # also behind others: he may have a role by now, or be banned
                    return await players.admit(asks, address, sum(one[0] < number for one in self.line.values()))
                except players.Refused as refused:
                    if refused.why != "full":
                        raise
        finally:
            if self.line.get(who) is mine:
                del self.line[who]
                self.numbers[who] = number, time.monotonic() + BACK

    async def serve(self, guest, kind, reader, writer):
        if kind == "first":  # says every few seconds that he is there; also when he is back after a break
            if guest.first:
                guest.first.close()
            guest.first, guest.away = writer, None
            while True:
                async with asyncio.timeout(QUIET):
                    told = await tunnel.take(reader)
                if told.get("bye"):  # he does not want his place kept
                    self.leave(guest, "")
                    return
                writer.write(tunnel.pack({}))
                await writer.drain()
        elif kind == "social":
            await social.serve(reader, writer, guest.who)
        elif kind == "voice":
            await voice.NODE.serve(reader, writer)
        elif kind == "web":
            await self.web(guest, reader, writer)
        elif kind == "command":  # of an admin or a moderator: players.py looks at his role each time
            async with asyncio.timeout(HELLO):
                asked = await tunnel.take(reader)
            answer = json.dumps(players.command(asked, guest.who)).encode()
            writer.write(struct.pack("<I", len(answer)) + answer)
            await writer.drain()

    async def web(self, guest, reader, writer):
        """A question about a name card or a ranking, the only web pages that come from the host"""
        async with asyncio.timeout(HELLO):
            size, = struct.unpack("<I", await reader.readexactly(4))
            if size > WEB:
                return
            asked = json.loads(await reader.readexactly(size))
        if not guest.who.spend(1 + size // players.WEIGHT):
            return
        service, path = str(asked["service"]), str(asked["path"])
        answer = social.web(service, path, asked["body"], guest.who)
        writer.write(struct.pack("<I", len(answer)) + answer)
        await writer.drain()
