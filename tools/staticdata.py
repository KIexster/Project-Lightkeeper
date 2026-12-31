"""staticdata.py --dump DIR --out DIR: makes the files that gamedata.py takes from the running game, from the packs of the player's copy and without the
game (gamefiles.py says how those are built): tables/, levels/, rpc_names.json, opmap.json and tables.zip. All of them or an error: what cannot
be read for sure is not written in another way. Exit code 1 and one line "unreadable TEXT" then, and Prepare can ask the running game as before."""
import argparse, json, multiprocessing, os, re, struct, subprocess, sys, time
from concurrent.futures import ProcessPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)
import gamefiles  # noqa: E402
from gamefiles import Code, Unreadable  # noqa: E402
import gamedata, rpcnames, tables  # noqa: E402,E401

sys.path.append(os.path.join(HERE, '..', 'server'))
import mpack  # noqa: E402

DATA, QUEST = 'Client/Data/', re.compile(r'Universal/UData/TaskFlowData/(taskData_\d+)\.py')
LIVE = {('Client/' if module.startswith('Data.') else '') + module.replace('.', '/') + '.py': name for name, module in gamedata.LIVE.items()}
ONLY_DATA = DATA, 'Universal/UData/', 'Client/DataHandCommit/', 'Client/BeforeCullData/'  # full of ids: their names count after those of the code
TEXTS = 'ZH_STR', 'EDT_STR'
WORKERS = max(1, min(6, (os.cpu_count() or 2) - 1))


# ---- the variables of a module that is nothing but data ----
class Name(str): pass  # something that the module takes from another one


class Text:
    def __init__(self, args): self.args = args


class Module:
    """Follows the instructions of a data module, which only put values together. Nothing of the game is run: whatever is not in here ends in Unreadable."""
    def __init__(self, code, opnames): self.code, self.opnames = code, opnames

    def call(self, function, args):
        last = str(function).rsplit('.', 1)[-1]
        if not isinstance(function, Name): raise Unreadable('it calls something that is no name')
        if function == 'bindict.bindict' and len(args) == 1: return tables.Table(args[0]).root()
        if last in ('TD', 'taggeddict') and len(args) < 2: return args[0] if args else {}
        if last in TEXTS + ('LangConvertDirect',): return Text(args) if len(args) > 1 else args[0]
        if last == 'Vector3': return '<Vector3>'  # as livetable.py writes it
        if last in ('set_adaptive_cache_strategy', 'reg_confdata'): return None
        raise Unreadable(f'it calls {function}')

    def variables(self):
        code, names, consts, stack, found, at, arg = self.code['code'], self.code['names'], self.code['consts'], [], {}, 0, 0

        def pop(n):
            if n > len(stack): raise Unreadable('its instructions do not fit together')
            taken = stack[len(stack) - n:]
            del stack[len(stack) - n:]
            return taken
        while at + 1 < len(code):
            op, arg, at = self.opnames.get(code[at]), arg << 8 | code[at + 1], at + 2
            if op == 'EXTENDED_ARG': continue
            if op in ('CACHE', 'RESUME', 'PRECALL', 'NOP'): pass
            elif op == 'LOAD_CONST': stack.append(consts[arg])
            elif op == 'BUILD_MAP': v = pop(2 * arg); stack.append(dict(zip(v[::2], v[1::2])))
            elif op == 'BUILD_CONST_KEY_MAP': keys, = pop(1); stack.append(dict(zip(keys, pop(arg), strict=True)))
            elif op == 'MAP_ADD': key, v = pop(2); stack[-arg][key] = v
            elif op == 'DICT_UPDATE': v, = pop(1); stack[-arg].update(v)
            elif op == 'BUILD_TUPLE': stack.append(tuple(pop(arg)))
            elif op in ('BUILD_LIST', 'BUILD_SET'): stack.append(pop(arg))
            elif op in ('LIST_EXTEND', 'SET_UPDATE'): v, = pop(1); stack[-arg].extend(v)
            elif op == 'LIST_APPEND': v, = pop(1); stack[-arg].append(v)
            elif op == 'LIST_TO_TUPLE': stack.append(tuple(*pop(1)))
            elif op == 'PUSH_NULL': stack.append(None)
            elif op == 'LOAD_NAME': stack.append(found.get(names[arg], Name(names[arg])))
            elif op == 'LOAD_ATTR': v, = pop(1); stack.append(Name(f'{v if isinstance(v, Name) else ""}.{names[arg]}'))
            elif op == 'LOAD_METHOD': v, = pop(1); stack += [None, Name(f'{v if isinstance(v, Name) else ""}.{names[arg]}')]
            elif op == 'CALL': args = pop(arg); _, function = pop(2); stack.append(self.call(function, args))
            elif op == 'STORE_NAME': found[names[arg]], = pop(1)
            elif op == 'IMPORT_NAME': pop(2); stack.append(Name(names[arg]))
            elif op == 'IMPORT_FROM': stack.append(Name(names[arg]))
            elif op in ('IMPORT_STAR', 'POP_TOP'): pop(1)
            elif op == 'MAKE_FUNCTION' and not arg: pop(1); stack.append(Name('function'))
            elif op == 'JUMP_FORWARD': at += 2 * arg
            elif op == 'RETURN_VALUE': return {name: v for name, v in found.items() if not isinstance(v, Name) and not name.startswith('__')}
            else: raise Unreadable(f'it has the instruction {op}')
            arg = 0
        raise Unreadable('its instructions have no end')


def plain(v):
    """As livetable.py writes it."""
    if isinstance(v, Text): return f'ZH_STR({", ".join(map(str, v.args))})'
    if isinstance(v, dict): return {str(k): plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple, frozenset)): return [plain(x) for x in v]
    if v is None or isinstance(v, (str, int, float)): return v
    raise Unreadable(f'it has a {type(v).__name__} in it')


# ---- one script, one level ----
def strings(v):
    if isinstance(v, str): yield v
    elif isinstance(v, (tuple, frozenset)):
        for x in v: yield from strings(x)


def names_of(code):
    names, methods = set(), set()
    for c in gamefiles.walk(code):
        if re.fullmatch(r'\w+\.\w+', c['qualname']):
            owner, method = c['qualname'].split('.')
            methods.update(f'{n}.{method}' for n in rpcnames.components(owner))
        for const in c['consts']: names.update(s for s in strings(const) if rpcnames.IDENT.match(s))
        names.update(n for n in (*c['names'], c['name']) if rpcnames.IDENT.match(n))
    return names, methods


def save(out, path, data):
    path = os.path.join(out, *path.split('/'))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f: json.dump(data, f, indent=1, ensure_ascii=False, allow_nan=True)


def one_script(blob, opnames, out, wanted):
    """(file name, names, methods, (name, bytes) if it is a table)"""
    code = gamefiles.script(blob)
    path, table = code['filename'], None
    try:
        if quest := QUEST.fullmatch(path): save(out, f'tables/{quest[1]}.json', plain(Module(code, opnames).variables()))
        elif path in LIVE: save(out, f'tables/{LIVE[path]}.json', plain(Module(code, opnames).variables()))
        elif path.startswith(DATA):
            name = path[len(DATA):-3]
            blobs = [const for const in code['consts'] if isinstance(const, bytes) and len(const) > 8]
            skill = name.startswith(gamedata.SKILLS + '/') and not name.endswith('/__init__')
            if name in wanted or skill:
                if not blobs: raise Unreadable('it has no table in it')
                if (rows := tables.Table(blobs[0]).root()) is None or not tables.whole(rows) and not skill: raise Unreadable('its table is not whole')
                tables.save(rows, os.path.join(out, 'tables'), name)
            if blobs and not name.startswith(gamedata.SKILLS + '/') and tables.decode(blobs[0]) is not None: table = name, blobs[0]
    except Unreadable as e: raise Unreadable(f'{path}: {e}') from e
    except (ValueError, IndexError, KeyError, TypeError, AttributeError, struct.error, RecursionError) as e: raise Unreadable(f'{path}: {type(e).__name__} {e}') from e
    return path, *names_of(code), table


def some_scripts(blobs, *rest): return [one_script(blob, *rest) for blob in blobs]


def one_level(name, blob, key, out):
    try:
        script, end = mpack._unpack(data := gamefiles.unpack(blob, key), 0)
        if end != len(data) or not isinstance(script.get('Entities'), dict): raise Unreadable('it has no entities')
        save(out, f'levels/{name}.json', {'Entities': plain(script['Entities'])})  # the client keeps no more of it, either
    except (ValueError, IndexError, TypeError, AttributeError, struct.error, RecursionError, Unreadable) as e: raise Unreadable(f'level script {name}: {e}') from e


def some_levels(levels, *rest):
    for name, blob in levels: one_level(name, blob, *rest)


# ---- all of it ----
def opcodes(codes, library, out):
    """opmap.json, made by opmap.py from the standard library in the APK."""
    dump = os.path.join(out, 'library.json')
    with open(dump, 'w', encoding='utf-8') as f:
        json.dump([{'filename': c['filename'], 'qualname': c['qualname'], 'firstlineno': c['firstlineno'], 'warmup': -1, 'code': c['code'].hex()}
                   for code in codes for c in gamefiles.walk(code)], f)
    done = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'opmap.py'), dump, library, os.path.join(out, 'opmap.json')], capture_output=True, text=True)
    os.remove(dump)
    if done.returncode: raise Unreadable(f'the numbers of the instructions: {" ".join(done.stderr.split())[-200:]}')
    with open(os.path.join(out, 'opmap.json'), encoding='utf-8') as f: made = json.load(f)
    unnamed = made['base'].keys() - made['opnames'].keys()
    if unnamed: raise Unreadable(f'{len(unnamed)} instructions have no name')
    return {int(number, 16): name for number, name in made['opnames'].items()}


def numbered(groups):
    """{number: name}. The first name of a number counts, as in rpcnames.py. So those of the code go before the ids in the data."""
    found = {}
    for names, methods in groups:
        for name in (*sorted(names), *sorted(methods - names)): found.setdefault(rpcnames.index(name), name)
    return {str(number): name for number, name in sorted(found.items())}


def pieces(things, n):
    for i in range(0, len(things), n): yield things[i:i + n]


def make(dump, out, say=print):
    """Writes everything below out, a folder that is empty. Unreadable: it could not, and what is there must not be used."""
    library = os.path.join(dump, 'apk', 'lib', 'x86_64', 'libGame.so')
    os.makedirs(out, exist_ok=True)
    patches = gamefiles.Patches(dump)
    wanted = {name for group in gamedata.TABLES.values() for name in group.split()} | {'ActivityRuleData', 'FlashEventData'} - {*gamedata.LIVE}
    say(f'{len(patches.scripts)} scripts and {len(patches.levels)} level scripts in the packs')
    in_apk = [*gamefiles.apk_scripts(os.path.join(dump, 'apk', 'base.apk'))]
    opnames = opcodes([code for code in in_apk if code['filename'].startswith('Lib/')], library, out)
    say('the numbers of the instructions')
    levels = {entry: name for name, entry in patches.levels.items()}
    scripts, places = [], []
    for entry, blob in patches.read([*patches.scripts, *levels]):
        if entry in levels: places.append((levels[entry], blob))
        else: scripts.append(blob)
    with open(library, 'rb') as f: key = gamefiles.find_key(f.read(), min((blob for _, blob in places), key=len)) if places else None
    say('read')
    code, data, seen, blobs = (set(), set()), (set(), set()), set(), {}
    with ProcessPoolExecutor(WORKERS, mp_context=multiprocessing.get_context('spawn')) as pool:
        jobs = [pool.submit(some_levels, piece, key, out) for piece in pieces(places, 40)]
        texts = [pool.submit(some_scripts, piece, opnames, out, wanted) for piece in pieces(scripts, 200)]
        try:
            for job in texts:
                for path, names, methods, table in job.result():
                    if path in seen: raise Unreadable(f'there are two scripts {path}')
                    seen.add(path)
                    group = data if path.startswith(ONLY_DATA) else code
                    group[0].update(names), group[1].update(methods)
                    if table: blobs[table[0]] = table[1]
            for job in jobs: job.result()
        except BaseException:
            pool.shutdown(cancel_futures=True)
            raise
    for c in in_apk:
        if c['filename'] not in seen:
            names, methods = names_of(c)
            code[0].update(names), code[1].update(methods)
    with open(os.path.join(out, 'rpc_names.json'), 'w', encoding='utf-8', newline='\n') as f: json.dump(numbered([code, data]), f)
    tables.write_library(os.path.join(out, gamedata.LIBRARY), blobs)
    missing = [name for name in {*wanted, *gamedata.LIVE} if not os.path.exists(os.path.join(out, 'tables', *name.split('/')) + '.json')]
    if missing: say(f'not in this copy: {" ".join(sorted(missing))}')
    say(f'{len(seen)} scripts, {len(blobs)} tables, {len(places)} level scripts')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dump', required=True)
    ap.add_argument('--out', required=True)
    args = ap.parse_args()
    if os.path.isdir(args.out) and os.listdir(args.out): sys.exit(f'{args.out} is not empty')
    start = time.monotonic()
    try: make(args.dump, args.out, lambda text: print(f'{time.monotonic() - start:5.1f} s  {text}', flush=True))
    except (Unreadable, OSError, KeyError, struct.error) as e:  # KeyError: a pack that is not in the APK
        print(f'unreadable {" ".join(str(e).split())}', flush=True)
        sys.exit(1)


if __name__ == '__main__': main()
