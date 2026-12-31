"""python -I test_staticdata.py: what staticdata.py does with packs that are damaged, incomplete or built in another way. Needs neither the game nor
its data: the packs here are made up. It has to end in Unreadable each time, never in data that may be wrong."""
import hashlib, json, marshal, os, random, struct, sys, tempfile, zlib
from compression import zstd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)
import gamefiles as g  # noqa: E402
import staticdata as s  # noqa: E402
import mpack  # noqa: E402
from gamefiles import Unreadable  # noqa: E402
random.seed(1)
HEAD, TAIL, SCRIPT = 0x21, 0x47, 0x5a  # not those of the game
KEY = bytes(random.randrange(256) for _ in range(32))
bad = 0


def check(what, got, want=True):
    global bad
    if got != want: bad += 1; print(f'WRONG {what}: {got!r}, not {want!r}')


def fails(what, do):
    global bad
    try: got = do()
    except Unreadable: return
    except Exception as e: got = repr(e)
    bad += 1; print(f'WRONG {what}: no Unreadable but {str(got)[:100]}')


def name(text):
    n = len(text) % 7
    return bytes(c ^ HEAD for c in text[:n].encode()) + bytes(c ^ TAIL for c in text[n:].encode())


def packed(value, n=100):
    z = zlib.compress(g.MAGIC + bytes(4) + marshal.dumps(value) + bytes(132))
    return bytes(c ^ SCRIPT for c in z[:n]) + z[n:] + b'12345678'


def sealed(data, key=KEY):
    z = zstd.compress(data)
    return b'108D' + struct.pack('<I', len(data)) + bytes(~(c ^ key[i % 32]) & 255 for i, c in enumerate(z[:256])) + z[256:]


def entry(called, id, blob, place, pack=0, kind=0):
    called = called if isinstance(called, bytes) else name(called)
    return struct.pack('<I', len(called)) + called + struct.pack('<QQH32sHQ', id, len(blob), pack, hashlib.md5(blob).hexdigest().encode(), kind, place)


def dump_of(folder, files, gone=()):
    """A Patch folder: files = [(name, id, bytes)]"""
    at = os.path.join(folder, 'data', g.PACKAGE, 'files', 'LocalData', 'Patch')
    os.makedirs(at, exist_ok=True)
    index = pack = b''
    for called, id, blob in files: index += entry(called, id, blob, len(pack)); pack += blob
    for path, blob in (('Patch.mpkinfo', index), ('Patch.mpk', pack), ('Patch.delete_mpkinfo', b''.join(struct.pack('<I', len(name(n))) + name(n) + struct.pack('<Q', i) for n, i in gone))):
        with open(os.path.join(at, path), 'wb') as f: f.write(blob)
    return at


code = compile('Data = {1: "a"}\ndef f(x):\n    return x\n', 'Client/Data/Try.py', 'exec')
MODULE = packed(code)
HASH = b'ab/' + b'ab' * 16
LEVEL = sealed(mpack.pack({'Entities': {'a': {'Type': 'x' * 400}}}))
E1 = 'Prefab/Client/Ets_bin/One.etsb'

with tempfile.TemporaryDirectory() as t:
    at = dump_of(t, [(HASH, 1, MODULE), (E1, 2, b'old'), (E1, 9, LEVEL), (E1, 5, b'middle'), ('Prefab/Client/Ets_bin/Gone.etsb', 3, LEVEL),
                     ('Prefab/Client/Ets_bin/Back.etsb', 8, LEVEL)], [('Prefab/Client/Ets_bin/Gone.etsb', 7), ('Prefab/Client/Ets_bin/Back.etsb', 7)])
    p = g.Patches(t)
    check('levels: the newest, without the deleted one, with the one that came back', sorted(p.levels), ['Back', 'One'])
    check('the newest one', p.levels['One'].id, 9)
    check('it is read', [blob for _, blob in p.read([p.levels['One']])], [LEVEL])
    whole = {n: open(os.path.join(at, n), 'rb').read() for n in ('Patch.mpkinfo', 'Patch.mpk')}

    def broken(path, blob):
        with open(os.path.join(at, path), 'wb') as f: f.write(blob)
        try: q = g.Patches(t); return [*q.read([*q.scripts, *q.levels.values()])]
        finally:
            with open(os.path.join(at, path), 'wb') as f: f.write(whole[path])
    fails('a pack that is cut off', lambda: broken('Patch.mpk', whole['Patch.mpk'][:-1]))
    fails('a changed byte in a pack', lambda: broken('Patch.mpk', bytes([whole['Patch.mpk'][0] ^ 1]) + whole['Patch.mpk'][1:]))
    fails('an empty list', lambda: broken('Patch.mpkinfo', b''))
    for cut in range(1, 65): fails(f'a list cut off by {cut}', lambda: broken('Patch.mpkinfo', whole['Patch.mpkinfo'][:-cut]))
    same = entry(E1, 9, b'other', 0)
    fails('two files with one number', lambda: broken('Patch.mpkinfo', whole['Patch.mpkinfo'] + same))
with tempfile.TemporaryDirectory() as t: fails('no scripts', lambda: (dump_of(t, [(E1, 1, LEVEL)]), g.Patches(t)))
with tempfile.TemporaryDirectory() as t: fails('no levels', lambda: (dump_of(t, [(HASH, 1, MODULE)]), g.Patches(t)))

# scripts
for n in (0, 1, 60, 90, 130, 200, 256): check(f'{n} scrambled bytes', g.script(packed(code, n) if n else bytes(c ^ SCRIPT for c in packed(code, 0)[:2]) + packed(code, 0)[2:])['filename'] if n > 1 else 'Client/Data/Try.py', 'Client/Data/Try.py')
c = g.script(MODULE)
check('code', (c['code'], c['names'], [k['name'] for k in c['consts'] if isinstance(k, g.Code)]), (code.co_code, code.co_names, ['f']))
fails('no script', lambda: g.script(b'hello, this is no script at all'))
fails('nothing', lambda: g.script(b''))
plain = g.unscramble(MODULE)
for i in range(3000):  # the checksum is right, but what is in it is damaged: an error or some value, but nothing else and no endless loop
    b = bytearray(plain); b[random.randrange(8, len(b) - 132)] = random.randrange(256)
    try: g.module(bytes(b))
    except Unreadable: pass
    except Exception as e: check(f'damaged script {i}', repr(e), 'Unreadable'); break
for i in range(300):
    b = bytearray(MODULE); b[random.randrange(len(b) - 8)] ^= 1 + random.randrange(255)
    try: got = g.script(bytes(b))
    except Unreadable: continue
    check('a damaged pack gives the same or nothing', got == c); break

# level scripts
library = random.randbytes(5000) + KEY + random.randbytes(3000)
library += b'\x48\x8d\x05' + struct.pack('<i', 5000 - len(library) - 7) + b'\x81\x3810' + b'8D' + random.randbytes(500)
check('the key', g.find_key(library, LEVEL), KEY)
fails('another library', lambda: g.find_key(library.replace(KEY, bytes(32)), LEVEL))
fails('a library without the mark', lambda: g.find_key(library.replace(b'108D', b'109D'), LEVEL))
check('unpacked', mpack.unpack(g.unpack(LEVEL, KEY)), {'Entities': {'a': {'Type': 'x' * 400}}})
fails('the wrong key', lambda: g.unpack(LEVEL, bytes(32)))
fails('the wrong size', lambda: g.unpack(LEVEL[:4] + struct.pack('<I', 7) + LEVEL[8:], KEY))
fails('cut off', lambda: g.unpack(LEVEL[:-3], KEY))
with tempfile.TemporaryDirectory() as t:
    fails('a level without entities', lambda: s.one_level('x', sealed(mpack.pack({'Other': 1})), KEY, t))
    fails('a level that goes on', lambda: s.one_level('x', sealed(mpack.pack({'Entities': {}}) + b'\1'), KEY, t))
    s.one_level('x', LEVEL, KEY, t)
    with open(os.path.join(t, 'levels', 'x.json'), encoding='utf-8') as f: check('a level', json.load(f), {'Entities': {'a': {'Type': 'x' * 400}}})

# modules of data. The numbers of the instructions are those of a made-up 3.11, so the code is put together by hand
OPS = {i: n for i, n in enumerate('CACHE RESUME LOAD_CONST BUILD_MAP MAP_ADD STORE_NAME RETURN_VALUE EXTENDED_ARG LOAD_NAME CALL PUSH_NULL FOR_ITER BUILD_LIST LIST_EXTEND'.split())}
N = {n: i for i, n in OPS.items()}
def module(consts, names, *ops): return {'code': bytes(x for op, arg in ops for x in (N[op], arg)), 'consts': consts, 'names': names}
run = lambda *a: s.Module(module(*a), OPS).variables()
end = ('LOAD_CONST', 0), ('RETURN_VALUE', 0)
check('a dict', run((None, 'k', 5), ('Data',), ('BUILD_MAP', 0), ('LOAD_CONST', 1), ('LOAD_CONST', 2), ('MAP_ADD', 1), ('STORE_NAME', 0), *end), {'Data': {'k': 5}})
many = tuple(range(400))
check('a long number', run(many, ('Data',), ('EXTENDED_ARG', 1), ('LOAD_CONST', 44), ('STORE_NAME', 0), *end), {'Data': 300})
check('a text', s.plain(run((None, 'a', 'T'), ('ZH_STR', 'Data'), ('PUSH_NULL', 0), ('LOAD_NAME', 0), ('LOAD_CONST', 1), ('LOAD_CONST', 2), ('CALL', 2), ('STORE_NAME', 1), *end)), {'Data': 'ZH_STR(a, T)'})
fails('an unknown instruction', lambda: run((None,), (), ('FOR_ITER', 1), *end))
fails('an unknown function', lambda: run((None,), ('system',), ('PUSH_NULL', 0), ('LOAD_NAME', 0), ('CALL', 0), *end))
fails('no end', lambda: run((None,), (), ('LOAD_CONST', 0)))
fails('an empty stack', lambda: run((None,), ('x',), ('STORE_NAME', 0), *end))
print('wrong' if bad else 'all as it should be')
sys.exit(bool(bad))
