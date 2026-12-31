"""What the two ends of the way between two computers have in common (docs/online.md): the invite, the packets of the game, and the messages of the door.

door.py is the end of the host, guest.py that of a guest. The game itself knows nothing of it and speaks to 127.0.0.1 on both computers."""
import base64
import hashlib
import hmac
import ipaddress
import json
import re
import struct

import keys

VERSION = 1
MAGIC = b"LKD1"  # what a guest says first, inside of TLS
LONGEST = 4096   # bytes of one message of the door
PORT = 47100     # of the door, if the invite names none
PRINT = 16       # bytes of the fingerprint in an invite

# Never a place to go to, whatever an invite says: AGENTS.md, rule 2. Nothing there has our fingerprint either, so this only says it sooner
OFFICIAL = ("netease.com", "easebar.com", "neteasegames.com", "163.com", "126.net", "127.net", "playdestinyrising.com")


class Refused(Exception):
    """With a text for the player."""


# ---- the invite: ADDRESS[:PORT]/CODE-FINGERPRINT ----
def short(data):
    return base64.b32encode(data).decode().rstrip("=")


def fingerprint(certificate):
    """Of the public key in a certificate (DER), not of the certificate: that may be made anew, and everybody's key still fits. The other side has it
    really, or TLS would not have come this far. Keys and passwords hang on it, never on a number that the other side only says: it could say that of
    another server, and get what is good there."""
    try:
        body = keys.read(keys.read(certificate)[1])[1]
        key = [one for tag, one in keys.items(body) if tag != 0xA0][5]  # after serial number, algorithm, issuer, validity and subject
        kind, bits = keys.items(key)
        if kind[0] != 0x30 or bits[0] != 3:
            raise ValueError
    except (IndexError, ValueError):
        raise Refused("The certificate of this host cannot be read.") from None
    return hashlib.sha256(keys.der(0x30, key)).digest()[:PRINT]


def invite(address, port, code, print_):
    return f"{'[%s]' % address if ':' in address else address}:{port}/{code}-{short(print_)}"


def place(text):
    """(address, port) of ADDRESS[:PORT], as in an invite"""
    return read_invite(f"{text}/A-{'A' * 26}")[:2]


def read_invite(text):
    """(address, port, code, fingerprint)"""
    found = re.fullmatch(r"(?:\[([0-9A-Fa-f:.]+)\]|([A-Za-z0-9.-]+))(?::(\d{1,5}))?/([A-Za-z0-9]{1,64})-([A-Za-z2-7]{26})", "".join(text.split()))
    if not found:
        raise Refused("This is not an invite. It looks like ADDRESS:PORT/CODE-FINGERPRINT; copy all of it.")
    address, port = (found[1] or found[2]).lower().rstrip("."), int(found[3] or PORT)
    if not 0 < port < 65536:
        raise Refused("The port of this invite does not exist.")
    if any(address == name or address.endswith("." + name) for name in OFFICIAL):
        raise Refused("That is an address of the official servers. Lightkeeper never connects to them.")
    if found[1]:
        try:
            ipaddress.IPv6Address(address)
        except ValueError:
            raise Refused("The address of this invite is not one.") from None
    return address, port, found[4], base64.b32decode(found[5].upper() + "======")


def key_for(secret, print_):
    """The key that a guest shows this host. Every host gets another one, so none of them can go to a second host with it and be him there."""
    return hmac.new(secret, b"lightkeeper player key" + print_, hashlib.sha256).hexdigest()


# ---- the messages of the door: u32 length and JSON ----
def pack(data):
    body = json.dumps(data).encode()
    return struct.pack("<I", len(body)) + body


async def take(reader):
    size, = struct.unpack("<I", await reader.readexactly(4))
    if size > LONGEST:
        raise ConnectionError(f"a message of {size} bytes")
    data = json.loads(await reader.readexactly(size))
    if not isinstance(data, dict):
        raise ConnectionError("a message that is no object")
    return data


async def pour(reader, writer):
    """All that comes from one side goes to the other, until it ends."""
    try:
        while data := await reader.read(65536):
            writer.write(data)
            await writer.drain()
    except (OSError, EOFError):
        pass
    finally:
        writer.close()


# ---- the packets of the game ----
# number of the session (8 bytes), counter (8), which of the guest's sockets (2), the datagram, and a mark over all of it (16). The datagram begins
# with the six bytes of the loader (shim_net.c). The game encrypts its own session; the mark is there so that nobody can send in another one's name
# or say something twice.
HEAD, MARK, WINDOW = struct.Struct("<8sQH"), 16, 1024
TO_HOST, TO_GUEST = b"lk to host", b"lk to guest"


class Seal:
    def __init__(self, number, key, out, in_):
        self.number, self.key, self.out, self.in_ = number, key, out, in_
        self.sent = 0
        self.highest, self.seen = 0, 0  # the highest counter that has come, and one bit for each of the last WINDOW

    def mark(self, way, body):
        return hashlib.blake2b(body, digest_size=MARK, key=self.key, person=way).digest()

    def close(self, flow, data, counter=None):
        if counter is None:
            self.sent = counter = self.sent + 1
        body = HEAD.pack(self.number, counter, flow) + data
        return body + self.mark(self.out, body)

    def open(self, packet):
        """(flow, datagram, whether it is the newest), or None if it is not from him or has come already"""
        if len(packet) < HEAD.size + MARK:
            return None
        body, mark = packet[:-MARK], packet[-MARK:]
        number, counter, flow = HEAD.unpack_from(body)
        ahead = counter - self.highest
        if number != self.number or not counter or ahead <= -WINDOW or ahead <= 0 and self.seen >> -ahead & 1:
            return None
        if not hmac.compare_digest(mark, self.mark(self.in_, body)):
            return None
        if ahead > 0:
            self.highest = counter
            self.seen = (self.seen << ahead | 1) & ((1 << WINDOW) - 1) if ahead < WINDOW else 1
        else:
            self.seen |= 1 << -ahead
        return flow, body[HEAD.size:], ahead > 0
