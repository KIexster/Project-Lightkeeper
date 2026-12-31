"""The game's own packs, read from the player's copy without starting the game. Only reads; nothing of the game is run.

Every step checks itself, and what does not fit ends in Unreadable, never in data that may be wrong: the index has to be used to its last byte,
each file has the MD5 that the index gives, a script has zlib's checksum, a level script has the size that it says.

  Patch*.mpkinfo  u32 length, name, u64 id, u64 size, u16 pack, 32 hex MD5, u16 kind (1: folder), u64 place. A file that an update has replaced
                  stays in the lists: the highest id is the one in use. Patch.delete_mpkinfo (u32 length, name, u64 id) takes files away.
                  Names are scrambled: the first (length % 7) bytes with one value, the rest with another one, but not those of the form xx/...
  xx/32 hex       a script: zlib, of which some 90 to 130 bytes at the start are scrambled with one value. In it is a .pyc of CPython 3.11 (8 bytes,
                  then marshal, then 132 more) with NetEase's numbers for the instructions
  108D            u32 size, zstd, the first 256 bytes scrambled with 32 bytes of libGame.so. The level scripts (*.etsb) are such files, with msgpack
  Resources.mpk   in the APK, with the standard library. Its list: 8 bytes, then 20 for each file: u32 size, u32, length and end of the name, u32 hash, u32 place
None of the values is written down here: they follow from the player's own files."""
import collections, hashlib, os, re, struct, zipfile, zlib
from compression import zstd

PACKAGE = 'com.netease.g108na'
HASHED, SCRIPT, FOLDER = re.compile(rb'[0-9a-f]{2}/[0-9a-f]{8}'), re.compile(rb'[0-9a-f]{2}/[0-9a-f]{32}'), 1
LEVEL = b'.etsb'
MAGIC = b'\xa7\r\r\n'  # of CPython 3.11
LONGEST = 256  # more than this is never scrambled
Entry = collections.namedtuple('Entry', 'name id size pack md5 kind place')


class Unreadable(Exception): pass


def swap(value): return bytes(i ^ value for i in range(256))


# ---- the lists ----
def entries(blob, what):
    at, end = 0, len(blob)
    while at < end:
        if at + 4 > end: raise Unreadable(f'{what} ends in the middle')
        n, = struct.unpack_from('<I', blob, at)
        if not 0 < n < 4096 or at + 64 + n > end: raise Unreadable(f'{what} is damaged at {at}')
        entry = Entry(blob[at + 4:at + 4 + n], *struct.unpack_from('<QQH32sHQ', blob, at + 4 + n))
        if not re.fullmatch(rb'[0-9a-f]{32}', entry.md5): raise Unreadable(f'{what} is damaged at {at}')
        yield entry
        at += 64 + n


def deleted(blob, what):
    at, gone = 0, {}
    while at < len(blob):
        n = struct.unpack_from('<I', blob, at)[0] if at + 4 <= len(blob) else 0
        if not 0 < n < 4096 or at + 12 + n > len(blob): raise Unreadable(f'{what} is damaged at {at}')
        name = blob[at + 4:at + 4 + n]
        gone[name] = max(gone.get(name, 0), struct.unpack_from('<Q', blob, at + 4 + n)[0])
        at += 12 + n
    return gone


def in_use(lists, gone):
    """{name: its newest entry}"""
    newest = {}
    for entry in lists:
        if entry.kind & FOLDER: continue
        old = newest.get(entry.name)
        if old and old.id == entry.id and old.md5 != entry.md5: raise Unreadable('two files have the same name and number')
        if not old or entry.id > old.id: newest[entry.name] = entry
    return {name: entry for name, entry in newest.items() if gone.get(name, -1) < entry.id}


def find_tail(names):
    """The value for the end of the names: the one that makes the most of them end in .etsb."""
    ends = collections.Counter(name[-5:] for name in names if len(name) >= 11 and not HASHED.match(name))
    found = collections.Counter({value: ends[LEVEL.translate(swap(value))] for value in range(256)}).most_common(2)
    if not found[0][1] or found[1][1]: raise Unreadable('the names of the level scripts cannot be read')
    return found[0][0]


class Patches:
    """LocalData/Patch of a copy of the game."""
    def __init__(self, dump):
        self.folder, self.open = os.path.join(dump, 'data', PACKAGE, 'files', 'LocalData', 'Patch'), {}
        lists = sorted(name for name in os.listdir(self.folder) if re.fullmatch(r'Patch\d*\.mpkinfo', name))
        if not lists: raise Unreadable('there are no lists of files (Patch*.mpkinfo)')
        everything = [entry for name in lists for entry in entries(self.whole(name), name)]
        gone = deleted(self.whole('Patch.delete_mpkinfo'), 'Patch.delete_mpkinfo') if os.path.exists(os.path.join(self.folder, 'Patch.delete_mpkinfo')) else {}
        self.files = in_use(everything, gone)
        tail = find_tail(self.files)
        self.scripts = [entry for name, entry in self.files.items() if SCRIPT.fullmatch(name)]
        self.levels = {}
        for name, entry in self.files.items():
            if HASHED.match(name) or not name.endswith(LEVEL.translate(swap(tail))): continue
            level = name[len(name) % 7:].translate(swap(tail)).rsplit(b'/', 1)[-1][:-len(LEVEL)].decode('utf-8')
            if level in self.levels: raise Unreadable(f'there are two level scripts {level}')
            self.levels[level] = entry
        if not self.scripts: raise Unreadable('there are no scripts in the lists of files')

    def whole(self, name):
        with open(os.path.join(self.folder, name), 'rb') as f: return f.read()

    def read(self, chosen):
        """(entry, bytes) in the order of the disk."""
        try:
            for entry in sorted(chosen, key=lambda entry: (entry.pack, entry.place)):
                if entry.pack not in self.open: self.open[entry.pack] = open(os.path.join(self.folder, f'Patch{entry.pack or ""}.mpk'), 'rb')
                f = self.open[entry.pack]
                f.seek(entry.place)
                blob = f.read(entry.size)
                if hashlib.md5(blob, usedforsecurity=False).hexdigest().encode() != entry.md5:
                    raise Unreadable(f'a file in Patch{entry.pack or ""}.mpk is damaged or missing (at {entry.place})')
                yield entry, blob
        finally:
            for f in self.open.values(): f.close()
            self.open = {}


def apk_scripts(apk):
    """The code of the scripts in the APK. They have no MD5, but zlib's checksum."""
    with zipfile.ZipFile(apk) as z: index, pack = z.read('assets/Resources.mpkinfo'), z.read('assets/Resources.mpk')
    count = struct.unpack_from('<I', index, 4)[0] if len(index) > 8 else 0
    if not count or 8 + 20 * count > len(index): raise Unreadable('the list in the APK is damaged')
    for i in range(count):
        size, _, _, _, place = struct.unpack_from('<II4sII', index, 8 + 20 * i)
        if place + size > len(pack): raise Unreadable('the list in the APK does not fit its pack')
        blob = pack[place:place + size]
        if len(blob) > 8 and (blob[0] ^ 0x78 ^ blob[1]) in (0x9c, 0xda, 0x01, 0x5e) and (pyc := unscramble(blob)): yield module(pyc)


# ---- scripts ----
def unscramble(blob):
    """The .pyc in it, or None. Only the right length gives data that fits the checksum."""
    if len(blob) < 8: return None
    start, table = blob[:LONGEST], swap(blob[0] ^ 0x78)
    plain = start.translate(table)
    for n in sorted(range(1, len(start) + 1), key=lambda n: (not 90 <= n <= 130, n)):
        d = zlib.decompressobj()
        try: out = d.decompress(plain[:n] + blob[n:])
        except zlib.error: continue
        if d.eof and out.startswith(MAGIC): return out  # 8 more bytes come after it
    return None


class Code(dict): pass


class Marshal:
    """What marshal has written, without Python's own reader: that one would make code objects with foreign instructions."""
    DEEPEST = 200

    def __init__(self, blob, at): self.b, self.o, self.refs, self.depth = blob, at, [], 0

    def take(self, n):
        if n < 0 or self.o + n > len(self.b): raise Unreadable('a script ends in the middle')
        self.o += n
        return self.b[self.o - n:self.o]

    def number(self, form='<i', n=4): return struct.unpack(form, self.take(n))[0]

    def many(self, n):
        if not 0 <= n <= len(self.b): raise Unreadable('a script is damaged')
        return tuple([self.value() for _ in range(n)])

    def value(self):
        self.depth += 1
        if self.depth > self.DEEPEST: raise Unreadable('a script is damaged')
        tag, = self.take(1)
        kind, keep = chr(tag & 0x7f), tag & 0x80
        if kind == 'r':
            i = self.number()
            if not 0 <= i < len(self.refs) or self.refs[i] is self: raise Unreadable('a script is damaged')
            self.depth -= 1
            return self.refs[i]
        if keep: place = len(self.refs); self.refs.append(self)  # its place is counted before what is in it
        if kind in 'NFT.S': v = {'N': None, 'F': False, 'T': True, '.': ..., 'S': StopIteration}[kind]
        elif kind == 'i': v = self.number()
        elif kind == 'l':
            n = self.number()
            v = sum(self.number('<H', 2) << 15 * k for k in range(min(abs(n), len(self.b)))) * (1 if n >= 0 else -1)
        elif kind == 'g': v = self.number('<d', 8)
        elif kind == 'y': v = complex(self.number('<d', 8), self.number('<d', 8))
        elif kind == 's': v = self.take(self.number())
        elif kind in 'aA': v = self.take(self.number()).decode('latin-1')
        elif kind in 'zZ': v = self.take(self.take(1)[0]).decode('latin-1')
        elif kind in 'tu': v = self.take(self.number()).decode('utf-8', 'surrogatepass')
        elif kind == ')': v = self.many(self.take(1)[0])
        elif kind == '(': v = self.many(self.number())
        elif kind in '<>': v = frozenset(self.many(self.number()))
        elif kind == 'c':
            v = Code(zip(('argcount', 'posonly', 'kwonly', 'stacksize', 'flags'), struct.unpack('<5i', self.take(20))))
            for key in 'code', 'consts', 'names', 'localsplusnames', 'localspluskinds', 'filename', 'name', 'qualname': v[key] = self.value()
            v['firstlineno'] = self.number()
            v['linetable'], v['exceptiontable'] = self.value(), self.value()
            if not (isinstance(v['code'], bytes) and isinstance(v['consts'], tuple) and isinstance(v['names'], tuple) and isinstance(v['filename'], str)
                    and isinstance(v['qualname'], str)): raise Unreadable('a script is damaged')
        else: raise Unreadable(f'a script has something unknown in it ({kind!r})')
        if keep: self.refs[place] = v
        self.depth -= 1
        return v

    __hash__ = object.__hash__


def script(blob):
    """The code of the module in it."""
    pyc = unscramble(blob)
    if pyc is None: raise Unreadable('a script is packed in another way')
    return module(pyc)


def module(pyc):
    try:
        reader = Marshal(pyc, 8)
        code = reader.value()
    except (struct.error, UnicodeDecodeError, TypeError) as e: raise Unreadable(f'a script is damaged ({e})') from e
    if not isinstance(code, Code): raise Unreadable('a script has no code')
    return code  # 132 more bytes come after it in every script: a signature, it seems


def walk(code):
    yield code
    for const in code['consts']:
        if isinstance(const, Code): yield from walk(const)


# ---- 108D ----
def find_key(library, sample):
    """The 32 bytes are near a piece of code that looks for 108D. All addresses that such code names are tried on a file of the player."""
    mark = b'108D'
    if len(sample) < 16 or sample[:4] != mark: raise Unreadable('the level scripts are packed in another way')
    tried = set()
    for found in re.finditer(re.escape(mark), library):
        start = max(0, found.start() - 1024)
        for lea in re.finditer(rb'[\x48\x4c]\x8d[\x05\x0d\x15\x1d\x25\x2d\x35\x3d]', library[start:found.start() + 1024]):
            at = start + lea.end()
            if at + 4 > len(library): continue
            there = at + 4 + struct.unpack_from('<i', library, at)[0]  # in the first segment, address = place in the file
            if there in tried or not 0 <= there <= len(library) - 32: continue
            tried.add(there)
            key = library[there:there + 32]
            if bytes(~(a ^ b) & 255 for a, b in zip(sample[8:12], key)) != b'\x28\xb5\x2f\xfd': continue  # zstd
            try: unpack(sample, key)
            except Unreadable: continue
            return key
    raise Unreadable('libGame.so has no key that opens the level scripts')


def unpack(blob, key):
    if blob[:4] != b'108D' or len(blob) < 9: raise Unreadable('a level script is packed in another way')
    size, = struct.unpack_from('<I', blob, 4)
    start = bytes(~(c ^ key[i % 32]) & 255 for i, c in enumerate(blob[8:264]))
    try: out = zstd.decompress(start + blob[264:])
    except (zstd.ZstdError, ValueError, EOFError) as e: raise Unreadable(f'a level script cannot be unpacked ({e})') from e
    if len(out) != size: raise Unreadable('a level script has another size than it says')
    return out
