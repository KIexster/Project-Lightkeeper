"""Prepare without the game: python -I tools/test_prepare.py. A made-up copy of the game, and a client that only writes the files."""
import contextlib
import json
import os
import shutil
import socket
import struct
import sys
import tempfile
import zipfile
from types import SimpleNamespace

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import gamedata  # noqa: E402
import generation  # noqa: E402
import prepare  # noqa: E402
import rpcnames  # noqa: E402
import tables  # noqa: E402
from generation import FIRST, SECOND  # noqa: E402
from steady import steady  # noqa: E402

ROOT = tempfile.mkdtemp(prefix='prepare-')
RUNTIME, WORK, DUMP = (os.path.join(ROOT, *name.split('/')) for name in ('runtime', 'runtime/prepare', 'dump'))
SAVE = b'{"avatars": {"1000000001": {"name": "Mine", "teamLevel": 42}}}'
real_tool = gamedata.tool
plays, said, read = [], [], []  # the times that the game ran; the lines for the launcher; the times that the packs were read
LATE = 'DestinyCardGroupData', 'MutatedShieldSkillItemData'  # only when the player has opened a page


def put(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f: f.write(text)


def get(path):
    with open(path, 'rb') as f: return f.read()


def make_dump(version):
    put(os.path.join(DUMP, 'apk', 'lib', 'x86_64', 'libGame.so'), f'library {version}')
    put(os.path.join(DUMP, 'data', generation.PACKAGE, 'files', 'LocalData', 'Patch', 'Patch.mpk'), 'x' * version)
    put(os.path.join(DUMP, 'data', generation.PACKAGE, 'files', 'LocalData', 'Patch', 'orbit.txt'), f'Global/big3_20261222225{version}/s_0,-1')
    with zipfile.ZipFile(os.path.join(DUMP, 'apk', 'base.apk'), 'w') as z: z.writestr('AndroidManifest.xml', f'1.{version}.61482375'.encode('utf-16-le'))


def client(first, args, lacks=()):
    """What the game brings in each of the two times. Its version is in the files."""
    plays.append(first)
    assert os.path.exists(os.path.join(prepare.NEXT, 'server', 'drserver.py'))
    prepare.step(first, 'start')
    of, there = json.dumps({'1': {'of': get(os.path.join(DUMP, 'apk', 'lib', 'x86_64', 'libGame.so')).decode()}}), prepare.MAKING
    for path in generation.wanted():
        if generation.time_of(path) == FIRST and not path.endswith(tuple(name + '.json' for name in LATE)): put(os.path.join(there, path), of)
    if first == SECOND:
        assert os.path.exists(os.path.join(there, 'tables', 'SpaceData.json')), 'the server of the second time reads the tables of the first'
        prepare.step(4, 'load')
        for path in generation.wanted():
            if generation.time_of(path) == SECOND: put(os.path.join(there, path), of)
        for n in range(120): put(os.path.join(there, 'levels', f'level_{args.version}_{n}.json'), of)
        for n in range(60): put(os.path.join(there, 'tables', f'taskData_{n}.json'), of)


def check(what, right):
    print(f'{"ok   " if right else "WRONG"} {what}')
    if not right: sys.exit(1)


def packs(args):
    """What staticdata.py brings: all that the game does, and more."""
    read.append(1)
    of, there = json.dumps({'1': {'of': get(os.path.join(DUMP, 'apk', 'lib', 'x86_64', 'libGame.so')).decode()}}), prepare.MAKING
    for path in generation.wanted(): put(os.path.join(there, path), of)
    for n in range(130): put(os.path.join(there, 'levels', f'level_{args.version}_{n}.json'), of)
    for n in range(70): put(os.path.join(there, 'tables', f'taskData_{n}.json'), of)


def run(version=1, play=client, fresh=False, packs=lambda args: 'packed in another way', from_game=False):
    """(the last line, the kind, which times the game ran)"""
    plays.clear(), said.clear(), read.clear()
    prepare.play, prepare.read_packs = play, packs
    try:
        with prepare.alone(): end = prepare.prepare(SimpleNamespace(dump=DUMP, fresh=fresh, version=version, from_game=from_game))
    except (prepare.Failed, OSError) as e: end = f'failed {e}'
    return end, next((line for line in said if ' ' not in line), ''), [*plays]


def stopped(at, how):
    """A client that goes on until the middle of a time."""
    def play(first, args, lacks=()):
        client(first, args)
        if first == at:
            put(os.path.join(prepare.MAKING, 'tables', 'SpaceData.json'), '{"half')  # a file that was being written
            raise how
    return play


def in_use(): return {path: get(os.path.join(RUNTIME, path)) for path in generation.files(RUNTIME)}
def whole(): return not generation.problems(RUNTIME) and not generation.missing(RUNTIME, generation.current(RUNTIME))


prepare.ROOT, prepare.RUNTIME, prepare.WORK, prepare.NEXT = ROOT, RUNTIME, WORK, os.path.join(WORK, 'next')
prepare.MAKING, prepare.GOOD = os.path.join(prepare.NEXT, 'runtime'), os.path.join(prepare.NEXT, 'good')
prepare.print = lambda *text, **_: said.append(' '.join(map(str, text)))
try:
    put(os.path.join(ROOT, 'server', 'drserver.py'), '')
    make_dump(1)
    put(os.path.join(RUNTIME, 'gate_db.json'), SAVE.decode())
    put(os.path.join(RUNTIME, 'saves', 'Second.json'), SAVE.decode())

    check('the first time, from nothing', run() == ('done', '', [1, 3]) and whole())
    made = generation.current(RUNTIME)
    check('the record names the game and its data', (made['game']['client'], made['game']['data']) == ('1.1.61482375', '202612222251'))
    check('the record names the groups', made['groups']['shops'] == 'complete' and 'DestinyCardGroupData' in made['groups']['Shadowshaper Duels'])
    check('nothing is left behind', not os.path.exists(prepare.NEXT) and not os.path.exists(os.path.join(WORK, 'previous')))

    before = in_use()
    check('once more: the game does not start', run() == ('reused', '', []) and in_use() == before)
    for at, _, names in os.walk(DUMP):
        for name in names: os.utime(os.path.join(at, name), (1, 1))
    check('the same copy with other times of its files', run() == ('reused', '', []))

    # what is missing decides which time the game runs
    os.remove(os.path.join(RUNTIME, 'tables', 'SpaceData.json'))
    check('a table is gone: only the first time', run() == ('done', 'repaired', [1]) and in_use() == before)
    shutil.rmtree(os.path.join(RUNTIME, 'levels'))
    check('the level scripts are gone: only the second time', run() == ('done', 'repaired', [3]) and in_use() == before)
    put(os.path.join(RUNTIME, 'opmap.json'), '{"half')
    os.remove(os.path.join(RUNTIME, 'tables', 'taskData_7.json'))
    check('a file is half and a script of a quest is gone: both', run() == ('done', 'repaired', [1, 3]) and in_use() == before)
    gamedata.TABLES['something new'] = 'BrandNewData'
    check('the tools want a table that they did not know', run() == ('done', 'repaired', [1]) and 'tables/BrandNewData.json' in in_use())
    del gamedata.TABLES['something new']

    # all tables of the game are kept in one file: what the tools want later comes from there
    library = os.path.join(RUNTIME, gamedata.LIBRARY)
    def bindict(number):
        """{number: {}} as the game writes it: a dict whose keys are integers and whose values are at an offset."""
        return struct.pack('<II', 0, 0) + struct.pack('<I', 6) + b'\x06\x00' + b'\x36\x01\x0b\x01' + struct.pack('<II', 0, 18) + bytes([number, 21]) + b'\x00' + b'\x06\x00'
    check('a made-up table can be read', tables.decode(bindict(7)) == {7: {}})
    check('a library of three tables, one of them not whole', tables.write_library(library, {'Later': bindict(7), 'Ets2Data/Deep': bindict(8), 'Bad': b'x' * 20}) == 2)
    tables.write_library(library, {'Later': b'x' * 20, 'More': bindict(9)})
    check('a changed table does not take the place of a good one', tables.read_library(library).keys() == {'Later', 'More', 'Ets2Data/Deep'} and tables.read_library(library)['Later'] == bindict(7))
    generation.refresh(RUNTIME, DUMP)
    gamedata.TABLES['something new'] = 'Later Ets2Data/Deep NotInTheGame'
    check('new tables come from the library: the game does not start', run() == ('done', 'repaired', []) and json.loads(get(os.path.join(RUNTIME, 'tables', 'Later.json'))) == {'7': {}}
          and os.path.exists(os.path.join(RUNTIME, 'tables', 'Ets2Data', 'Deep.json')))
    check('what the game does not have is absent, and nobody looks again', 'tables/NotInTheGame.json' in generation.current(RUNTIME)['absent'] and run() == ('reused', '', []))
    gamedata.LIVE['OnlyLive'] = 'Data.OnlyLive'
    gamedata.TABLES['something new'] += ' OnlyLive'
    check('one that only the running game has still needs it', run() == ('done', 'repaired', [1]) and os.path.exists(library))
    del gamedata.LIVE['OnlyLive'], gamedata.TABLES['something new']
    put(library, 'half')
    check('a damaged library alone does not start the game', run() == ('reused', '', []))
    os.remove(os.path.join(RUNTIME, 'tables', 'SpaceData.json'))
    check('a table that was there and is not in the library needs the game', run() == ('done', 'repaired', [1]))
    check('and the library comes back from the generation before', tables.read_library(library).keys() == {'Later', 'More', 'Ets2Data/Deep'})
    for name in ('Later', 'Ets2Data/Deep', 'OnlyLive', 'NotInTheGame'):
        with contextlib.suppress(FileNotFoundError): os.remove(os.path.join(RUNTIME, 'tables', name + '.json'))
    for folder in (RUNTIME, os.path.join(WORK, 'previous')):  # the client here does not make one
        with contextlib.suppress(FileNotFoundError): os.remove(os.path.join(folder, gamedata.LIBRARY))
    generation.refresh(RUNTIME, DUMP)

    # another checkout with the same copy of the game
    ours, theirs = prepare.RUNTIME, os.path.join(ROOT, 'other', 'runtime')
    before = in_use()
    put(os.path.join(ROOT, 'other', '.git'), f'gitdir: {ROOT}/.git/worktrees/other')
    check('a worktree finds the checkout that it belongs to', os.path.normpath(ours) in generation.elsewhere(os.path.join(ROOT, 'other'), os.path.join(ROOT, 'x', 'dump'), WORK))
    shutil.copytree(os.path.join(ROOT, 'server'), os.path.join(ROOT, 'other', 'server'))

    def there(root):
        prepare.ROOT, prepare.RUNTIME, prepare.WORK = root, os.path.join(root, 'runtime'), os.path.join(root, 'runtime', 'prepare')
        prepare.NEXT = os.path.join(prepare.WORK, 'next')
        prepare.MAKING, prepare.GOOD = os.path.join(prepare.NEXT, 'runtime'), os.path.join(prepare.NEXT, 'good')
    there(os.path.join(ROOT, 'other'))
    try:
        check('its files are taken over: the game does not start', run() == ('done', 'repaired', []) and {path: get(os.path.join(theirs, path)) for path in generation.files(theirs)} == before)
        check('and the first one is as it was', in_use() == before and run() == ('reused', '', []))
        shutil.rmtree(theirs)
        check('--fresh takes nothing over', run(fresh=True) == ('done', '', [1, 3]))
        shutil.rmtree(theirs)
        os.remove(os.path.join(ours, 'levels', 'JSS2.json'))
        check('what the other one lacks is made', run() == ('done', 'repaired', [3]) and not os.path.exists(os.path.join(ours, 'levels', 'JSS2.json')))
        shutil.copyfile(os.path.join(theirs, 'levels', 'JSS2.json'), os.path.join(ours, 'levels', 'JSS2.json'))
    finally: there(ROOT)
    check('nothing has changed here', in_use() == before and run() == ('reused', '', []))

    # until 2026-12-30 the server changed a row of a table in the client before it was read (hotfix.rows)
    rules, record = os.path.join(RUNTIME, 'tables', 'ActivityRuleData.json'), os.path.join(RUNTIME, generation.RECORD)
    before = in_use()
    put(rules, '{"3000202": {"gameplayType": 7}, "78": [301102]}')
    old = generation.record(RUNTIME, generation.current(RUNTIME)['game'])
    generation.write(record, old)  # the record says that this is how it was made
    for text in ('[]', '{}', 'null', '{"1": [2]}'):
        put(os.path.join(ROOT, 'odd.json'), text)
        check(f'{text} is no table', not generation.is_whole(os.path.join(ROOT, 'odd.json')))
    check('a changed table is noticed', any('ActivityRuleData' in one for one in generation.problems(RUNTIME)))
    check('and made again', run() == ('done', 'repaired', [1]) and in_use() == before)
    del old['unchanged']
    old['files'] = generation.measure(RUNTIME)
    generation.write(record, old)
    check('what was absent in a record of that time is looked for once more', run() == ('done', 'repaired', [1]) and run() == ('reused', '', []))

    # gamedata.py by hand, after the player has opened a page
    late = os.path.join(RUNTIME, 'tables', 'DestinyCardGroupData.json')
    put(late, '{"deck": 1}')
    generation.refresh(RUNTIME, DUMP)
    check('gamedata.py by hand is written down', run() == ('reused', '', []) and 'tables/DestinyCardGroupData.json' in generation.current(RUNTIME)['files'])
    check('--fresh makes all again and keeps the late table', run(fresh=True) == ('done', '', [1, 3]) and get(late) == b'{"deck": 1}')

    # the names of the calls: the client has more of them when somebody has opened more pages
    names, left = os.path.join(RUNTIME, generation.NAMES), os.path.join(WORK, prepare.LEFT)
    page, wrong = str(rpcnames.index('Trove.GetAllTaskReward')), str(rpcnames.index('Trove.GetAllTaskReward') + 1)
    put(names, json.dumps({'1': 'an old one', page: 'Trove.GetAllTaskReward', wrong: 'Trove.GetAllTaskReward'}))
    generation.refresh(RUNTIME, DUMP)
    fresh = json.loads(before['rpc_names.json'])
    check('the names of a page that nobody has opened this time stay', run(fresh=True)[0] == 'done' and json.loads(get(names)).get(page) == 'Trove.GetAllTaskReward')
    check('an old name does not take the place of a new one', json.loads(get(names))['1'] == fresh['1'])
    check('nor does one come that does not belong to its number', json.loads(get(names)).keys() == {'1', page} and run() == ('reused', '', []))
    os.remove(os.path.join(RUNTIME, 'tables', 'SpaceData.json'))
    check('they also stay when only a part is made again', run() == ('done', 'repaired', [1]) and page in json.loads(get(names)))
    check('and there is nothing to say', not os.path.exists(left) and not any(line.startswith('left') for line in said))
    mine = os.path.join(RUNTIME, 'tables', 'MontageData.json')
    put(mine, '{"mine": {}}')
    check('a file that is not in the record is not mixed in', run(fresh=True)[0] == 'done' and not os.path.exists(mine))
    check('but it is named, and it is still there', 'tables/MontageData.json' in get(left).decode() and any(line.startswith('left 1 files and 0 names') for line in said)
          and os.path.exists(os.path.join(WORK, 'previous', 'tables', 'MontageData.json')))
    os.remove(os.path.join(WORK, 'previous', 'tables', 'MontageData.json'))

    # another version of the game: it is stopped in the first time, then in the second one, then it goes on
    before = in_use()
    make_dump(2)
    check('it is stopped in the first time', run(2, stopped(1, OSError('no disk')))[0] == 'failed no disk' and in_use() == before and whole())
    check('it is stopped in the second time', run(2, stopped(3, prepare.Failed('no Haven'))) == ('failed no Haven', '', [1, 3]) and in_use() == before)
    try: run(2, stopped(3, KeyboardInterrupt()))
    except KeyboardInterrupt: pass
    check('it is cancelled in the second time, which begins again', plays == [3] and in_use() == before)
    check('it goes on in the second time', run(2) == ('done', 'resumed', [3]) and whole())
    after = in_use()
    check('no name of the other version is left, and that is not worth a word', page not in json.loads(get(names)) and not os.path.exists(left))
    check('nothing of the other version is left', all(b'library 2' in text for text in after.values()) and not any('level_1_' in path for path in after))
    previous = os.path.join(WORK, 'previous')
    check('the one before is still there', {path: get(os.path.join(previous, path)) for path in generation.files(previous)} == before)

    # one time that brings too little
    def poor(first, args, lacks=()):
        client(first, args)
        if first == SECOND: shutil.rmtree(os.path.join(prepare.MAKING, 'levels'))
    make_dump(3)
    check('too few level scripts are not put to use', run(3, poor)[0].startswith('failed level scripts: only 0') and in_use() == after)
    check('and only the second time is done again', run(3) == ('done', 'resumed', [3]))
    make_dump(4)
    run(4, stopped(3, prepare.Failed('no Haven')))
    make_dump(5)
    check('what was begun with another version is not used', run(5) == ('done', '', [1, 3]))

    # it is stopped between any two moves while the new ones take their place
    before, real, version, number = in_use(), generation.move, 5, 0

    class Off(BaseException): pass
    while True:
        number, version, moves = number + 1, version + 1, 0

        def move(old, new):
            global moves
            if new.startswith(RUNTIME) and prepare.NEXT not in new:
                moves += 1
                if moves == number: raise Off
            real(old, new)
        make_dump(version)
        generation.move = move
        try: ended = run(version)[0]
        except Off: ended = None
        generation.move = real
        if ended: break
        journal = os.path.exists(os.path.join(WORK, generation.JOURNAL))
        if not journal or run(version) != ('reused', '', []) or not whole() or f'library {version}'.encode() not in in_use()['tables/SpaceData.json']:
            check(f'the power is off before move {number}', False)
    check(f'the power is off before each of the {number - 1} moves: the next try ends it', number > 9)

    # the files are in use: all goes back
    before, moves = in_use(), 0

    def busy(old, new):
        if old == os.path.join(RUNTIME, 'levels'): raise PermissionError('in use')
        real(old, new)
    make_dump(version + 1)
    generation.move = busy
    check('a file is in use: the old ones go back', run(version + 1)[0].startswith('failed the new files are ready') and in_use() == before and generation.current(RUNTIME))
    generation.move = real
    check('and the game does not start again for that', run(version + 1) == ('done', 'resumed', []) and whole())

    # files of somebody else in the folders that are exchanged
    put(os.path.join(RUNTIME, 'tables', 'mine.txt'), 'notes')
    make_dump(version + 2), run(version + 2)
    make_dump(version + 3), run(version + 3)
    kept = [os.path.join(at, name) for at, _, names in os.walk(WORK) for name in names if name == 'mine.txt']
    check('a file of the player in tables/ is set aside, not deleted', len(kept) == 1 and '.old1' in kept[0])

    # Windows can reserve hundreds of ports in a row for UDP only
    class Socket(socket.socket):
        def bind(self, address):
            if self.type == socket.SOCK_DGRAM and address[1] < prepare.PORTS[600]: raise PermissionError(10013, 'reserved')
            super().bind(address)
    prepare.socket = SimpleNamespace(socket=Socket, SOCK_DGRAM=socket.SOCK_DGRAM)
    try: check('600 ports in a row that are free for TCP but not for UDP are passed over', prepare.free_port() >= prepare.PORTS[600])
    finally: prepare.socket = socket

    # files from before there were records
    os.remove(os.path.join(RUNTIME, generation.RECORD))
    put(mine, '{"mine": {}}')
    put(names, json.dumps({page: 'Trove.GetAllTaskReward'}))
    check('files without a record are made again', run(version + 3) == ('done', '', [1, 3]))
    check('nobody can tell which game they are of: they are not mixed in', not os.path.exists(mine) and page not in json.loads(get(names)))
    check('what the new ones lack is named', any(line.startswith('left 1 files and 1 names') for line in said) and 'tables/MontageData.json' in get(left).decode())
    check('and is in previous', os.path.exists(os.path.join(WORK, 'previous', 'tables', 'MontageData.json')) and page in json.loads(get(os.path.join(WORK, 'previous', 'rpc_names.json'))))
    with prepare.alone(): check('only one at a time', run()[0] == 'failed it is being prepared already')
    os.remove(os.path.join(DUMP, 'apk', 'base.apk'))
    before = in_use()
    check('no copy of the game', run()[0].startswith('failed the copy of the game cannot be read') and in_use() == before)
    check('the saves are as they were', get(os.path.join(RUNTIME, 'gate_db.json')) == get(os.path.join(RUNTIME, 'saves', 'Second.json')) == SAVE)

    # the packs of the game (staticdata.py): with them the game does not start
    shutil.rmtree(RUNTIME)
    make_dump(1)
    check('from nothing, with the packs', run(packs=packs) == ('done', '', []) and read and whole() and generation.current(RUNTIME)['packs'] is True)
    check('once more: nothing is read', run(packs=packs) == ('reused', '', []) and not read)
    before = in_use()
    os.remove(os.path.join(RUNTIME, 'levels', 'JSS2.json'))
    check('a level script is gone: the packs bring it', run(packs=packs) == ('done', 'repaired', []) and in_use() == before)
    os.remove(os.path.join(RUNTIME, 'levels', 'JSS2.json'))
    check('they cannot be read: the game brings it', run() == ('done', 'repaired', [3]) and whole() and not generation.current(RUNTIME)['packs'])
    check('they can be read again: the rest comes from them', run(packs=packs) == ('done', 'repaired', []) and generation.current(RUNTIME)['packs'])
    generation.refresh(RUNTIME, DUMP)
    check('gamedata.py by hand does not change that', generation.current(RUNTIME)['packs'] and run(packs=packs) == ('reused', '', []) and not read)

    def little(args):
        packs(args)
        shutil.rmtree(os.path.join(prepare.MAKING, 'levels'))
    make_dump(2)
    check('too little comes from the packs: all of it from the game', run(2, packs=little) == ('done', '', [1, 3]) and whole() and not generation.current(RUNTIME)['packs'])
    before = in_use()
    check('files that the game made stay, if the packs cannot be read', run(2) == ('reused', '', []) and in_use() == before and not os.path.exists(prepare.NEXT))
    check('and they do if the packs bring too little', run(2, packs=little) == ('reused', '', []) and in_use() == before)
    check('--from-game does not look at them', run(2, packs=packs, from_game=True) == ('reused', '', []) and not read)
    check('else they are used once', run(2, packs=packs) == ('done', 'repaired', []) and run(2, packs=packs) == ('reused', '', []))
    make_dump(3)

    def off(args):
        packs(args)
        raise KeyboardInterrupt
    before = in_use()
    with contextlib.suppress(KeyboardInterrupt): run(3, packs=off)
    check('it is cancelled while the packs are read', in_use() == before and run(3, packs=packs) == ('done', '', []) and whole())
    make_dump(4)

    def update(args):
        packs(args)
        make_dump(5)
    before = in_use()
    check('the game is updated meanwhile', run(4, packs=update)[0] == 'failed the copy of the game has changed meanwhile' and in_use() == before)
    generation.move = busy
    check('a file is in use', run(5, packs=packs)[0].startswith('failed the new files are ready') and in_use() == before)
    generation.move = real
    check('the packs are not read again for that', run(5, packs=packs) == ('done', 'resumed', []) and not read and whole() and generation.current(RUNTIME)['packs'])

    # the game goes on while it is read
    reads = iter([None, None, 'whole', 'not read any more'])
    check('a read that gives nothing is done again', steady(lambda: next(reads), bool, pause=0) == 'whole')
    count = []
    check('but not for ever', steady(lambda: count.append(1), bool, tries=4, pause=0) is None and len(count) == 4)
    code = {'consts': [{'str': 'ServerCall'}], 'names': ['other', None], 'name': None}
    put(os.path.join(ROOT, 'dump.json'), json.dumps([{**code, 'qualname': None}, {**code, 'qualname': 'PlayerWeaponComponent.ServerSetWeapon'}]))
    out, sys.stderr = sys.stderr, open(os.devnull, 'w')
    try: rpcnames.main(os.path.join(ROOT, 'dump.json'), os.path.join(ROOT, 'names.json'))
    finally:
        sys.stderr.close()
        sys.stderr = out
    found = json.loads(get(os.path.join(ROOT, 'names.json')))
    check('a script whose name could not be read does not end the names', {'ServerCall', 'Weapon.ServerSetWeapon'} <= {*found.values()})

    def tools(bad):
        """Which tools ran, if those in `bad` do not go well: (the name, how often)."""
        ran = []
        def tool(what, name, *args):
            ran.append(name)
            return ran.count(name) > bad.get(name, 0)
        gamedata.tool, gamedata.print = tool, lambda *text, **_: None
        gamedata.scripts(1, os.path.join(ROOT, 'dump.json'), 'libGame.so')
        return ran
    try:
        check('one dump is enough', tools({}) == ['pydump.py', 'rpcnames.py', 'opmap.py'])
        check('no names: once more with a new dump', tools({'rpcnames.py': 1}) == ['pydump.py', 'rpcnames.py', 'opmap.py'] * 2)
        check('no dump: once more', tools({'pydump.py': 1}) == ['pydump.py', 'pydump.py', 'rpcnames.py', 'opmap.py'])
        check('two dumps at most', tools({'opmap.py': 9}).count('pydump.py') == 2)
    finally: gamedata.tool = real_tool
finally: shutil.rmtree(ROOT)
print('all right')
