"""The voice node: passes the sound of the players on to the others in their channel.

The game brings its own voice engine (NetEase's CCMini, libAudioEngine.so), which the loader starts with --voice.
It gets the address of a node, the number of a channel and a ticket from the game server, and talks to the node over
TCP: u32 length with these four bytes, u16 kind, fields. Numbers are little endian, a text is u16 length and bytes.
The layouts are those of the engine's own classes AudioEvt::Msg* (their marshal and unmarshal, docs/voice.md).

The node never looks into the sound and keeps none of it. It listens on 127.0.0.1 only.
"""
import asyncio
import json
import secrets
import struct
import time
import urllib.parse

LOGIN, LOGIN_ACK, HEARTBEAT, AUDIO = 0x8010, 0x8011, 0x800c, 0x6699
AUDIO_END = 0x801c
OK, NO_SIGN = 0, 1       # answers to a login (the engine writes "sign error" for 1)
LONGEST = 64 * 1024      # of one message: the engine sends 20 to 60 ms of Opus
BACKLOG = 256 * 1024     # bytes that may wait for a player who does not read: later sound is left out
FRESH = 0.5              # seconds that "he may hear him" holds before it is looked up again


def text(value):
    value = value.encode() if isinstance(value, str) else value
    return struct.pack("<H", len(value)) + value


def message(kind, *fields):
    """Numbers become u32, texts u16 length and bytes. The last byte is one that the engine reads and ignores."""
    body = struct.pack("<H", kind) + b"".join(struct.pack("<I", f) if isinstance(f, int) else text(f) for f in fields) + b"\0"
    return struct.pack("<I", len(body) + 4) + body


class Reader:
    def __init__(self, data):
        self.data, self.at = data, 0

    def number(self, form):
        value, = struct.unpack_from(form, self.data, self.at)
        self.at += struct.calcsize(form)
        return value

    def text(self):
        size = self.number("<H")
        if self.at + size > len(self.data):
            raise ValueError("text runs past the message")
        self.at += size
        return self.data[self.at - size:self.at]


class Node:
    def __init__(self):
        self.numbers = {}   # what the engine wants a number for, players and channels: the number
        self.tickets = {}   # (channel, player): the ticket
        self.hears = {}     # channel: who may hear whom there, hears(speaker, listener) with the ids of the players
        self.known = {}     # (channel, speaker, listener): (until when, yes or no)
        self.rooms = {}     # channel: {player: writer}
        self.address = None
        self.server = None

    async def start(self, port):
        self.server = await asyncio.start_server(self.serve, "127.0.0.1", port)
        self.address = "127.0.0.1:%d" % self.server.sockets[0].getsockname()[1]

    def number(self, name):
        return self.numbers.setdefault(name, len(self.numbers) + 1)

    def admit(self, name, aid, hears, address=None):
        """What the engine needs for its login ("login-session"), or None without a node.
        `address`: where a guest finds us (door.py), his own computer passes it on. `hears(speaker, listener)` is asked again and again while they talk: who has left the room is cut off."""
        if not self.address:
            return None
        address = address or self.address
        channel, player = self.number(("channel", name)), self.number(("player", aid))
        self.hears[channel] = lambda one, other: hears(self.name(one), self.name(other))
        ticket = self.tickets.setdefault((channel, player), secrets.token_hex(16))
        # info is a text with JSON of its own; query_url is where the engine asks who somebody is (who())
        more = {"uid": aid, "game": 0, "query_url": dict.fromkeys(("http", "https"), f"http://{address}/{ticket}")}
        # ts, sign, eid, stream (a number), nodes and scores must all be there, or the engine refuses (-7)
        return {"ts": "0", "sign": ticket, "eid": player, "stream": channel, "nodes": [address], "scores": [1],
                "servertype": "", "ccid": 0, "cid": 0, "info": json.dumps(more)}

    def name(self, player):
        return next(name for (kind, name), number in self.numbers.items() if number == player)

    def who(self, request):
        """The engine asks which player a number is: GET <query_url>?eids=2,3&appid=... It wants {"data": {"2": {"uid": the id}}};
        the game marks by it who is speaking, and mutes by it. Told only about those who are in a room with him."""
        parts = urllib.parse.urlsplit(request.split(" ")[1])
        ticket = parts.path.strip("/")
        me = next((player for (_, player), one in self.tickets.items() if one == ticket), None)
        # the engine keeps only the last address: after a match that is the one for his side, and he asks about his fireteam with it
        near = {player for room in self.rooms.values() if me in room for player in room}
        asked = urllib.parse.parse_qs(parts.query).get("eids", [""])[0].split(",")
        return {"data": {one: {"uid": self.name(int(one))} for one in asked if one.isdigit() and int(one) in near}}

    def may(self, channel, speaker, listener):
        until, yes = self.known.get((channel, speaker, listener), (0, False))
        if time.monotonic() >= until:
            yes = bool(self.hears[channel](speaker, listener))
            self.known[channel, speaker, listener] = time.monotonic() + FRESH, yes
        return yes

    async def serve(self, reader, writer):
        channel = player = None
        try:
            while True:
                first = await reader.readexactly(4)
                if channel is None and first == b"GET ":
                    head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 5)
                    body = json.dumps(self.who("GET " + head.decode("latin-1"))).encode()
                    writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\nContent-Length: %d\r\n\r\n" % len(body) + body)
                    await writer.drain()
                    break
                size, = struct.unpack("<I", first)
                if not 6 <= size <= LONGEST:
                    break
                data = await reader.readexactly(size - 4)
                kind = struct.unpack_from("<H", data)[0]
                if channel is None:
                    if kind != LOGIN:
                        break
                    fields = Reader(data[2:])
                    stream, eid, _info, _ts, sign = fields.text(), fields.number("<I"), fields.text(), fields.text(), fields.text()
                    wanted = self.tickets.get((int(stream), eid))
                    good = wanted is not None and secrets.compare_digest(wanted.encode(), sign)
                    writer.write(message(LOGIN_ACK, stream, eid, "", OK if good else NO_SIGN, "", "", ""))
                    if not good:
                        await writer.drain()
                        break
                    channel, player = int(stream), eid
                    room = self.rooms.setdefault(channel, {})
                    if player in room:      # the engine connects again after a break
                        room[player].close()
                    room[player] = writer
                elif kind == HEARTBEAT:
                    writer.write(struct.pack("<I", size) + data)
                elif kind == AUDIO and struct.unpack_from("<I", data, 2)[0] == player:  # nobody may speak as somebody else
                    self.pass_on(channel, player, struct.pack("<I", size) + data)
                elif kind == AUDIO_END:  # it has a list of those who have ended: here only ever the one who sends it
                    self.pass_on(channel, player, struct.pack("<IHHIB", 13, AUDIO_END, 1, player, 0))
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError, asyncio.TimeoutError, ConnectionError, IndexError, ValueError, struct.error):
            pass
        finally:
            room = self.rooms.get(channel, {})
            if room.get(player) is writer:
                del room[player]
                if not room:
                    del self.rooms[channel]
                    self.known = {key: one for key, one in self.known.items() if key[0] != channel}
            writer.close()

    def pass_on(self, channel, player, packet):
        for other, writer in self.rooms.get(channel, {}).items():
            if other != player and writer.transport.get_write_buffer_size() < BACKLOG and self.may(channel, player, other):
                writer.write(packet)


NODE = Node()  # drserver.py starts it; with --no-voice nobody is told of any voice
