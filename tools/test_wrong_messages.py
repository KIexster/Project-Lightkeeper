"""Broken messages from a client: every handler of the real server gets values that no client sends. None of them may stop the server (time, memory), get
into the save of the player, or give him something. A handler may raise: the server writes that down and goes on.
python -I tools/test_wrong_messages.py"""
import copy
import ctypes
import faulthandler
import inspect
import json
import os
import sys
import threading
import time
import unittest

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: tools/dis.py is not the dis of Python
from simfight import gate, session  # noqa: E402
import combat  # noqa: E402
import rewards  # noqa: E402
import weaponry  # noqa: E402

TEXT, BYTES = "zq-text", b"zq-bytes"
VALUES = (None, True, -7654321, 987654321012, TEXT, BYTES, 1.5125, ["zq-list"], {"zq-key": 1}, [None])
MARKS = (-7654321, 987654321012, TEXT, BYTES, 1.5125, "zq-list", "zq-key")
ANY_TEXT = {"cs_Name__Rename", "cs_PersonalInterface__SetSignature", "cs_Guild__CreatePrepareGuild"}  # what the player writes himself
ANY_NUMBER = {"cs_Destination__DestFogUnlock", "cs_GameEvent__NotifyGameEvent", "cs_Guide__RecordGuidanceProgress", "cs_Task__SetTopTask"}
# These keep the number of something that the client has shown. One that does not exist changes nothing for anybody
GIFTS = {"cs_Space__TakeDownloadReward", "cs_TeamLevel__GiveAllReward"}  # these take no values: a player who is new has them to come
SECONDS, MEMORY = 20.0, 1 << 30  # for one call; for all of it


class Watch(threading.Thread):
    """Ends the test when a handler does not come back or takes all memory: nothing else can stop it in the middle of a list."""
    def __init__(self):
        super().__init__(daemon=True)
        self.what = None

    def run(self):
        while True:
            time.sleep(0.05)
            what = self.what
            if what and (time.perf_counter() - what[2] > SECONDS or used() > MEMORY):
                print(f"{what[0]} with {what[1]!r} does not end: {time.perf_counter() - what[2]:.0f} s, {used() >> 20} MB", flush=True)
                faulthandler.dump_traceback(sys.stdout)
                os._exit(1)


def used():
    """Bytes of memory of this process. 0 where Windows cannot be asked."""
    if os.name != "nt":
        return 0
    counters = (ctypes.c_size_t * 10)()  # PROCESS_MEMORY_COUNTERS: two DWORDs, the peak, and then what is in use now
    ctypes.cast(counters, ctypes.POINTER(ctypes.c_uint32))[0] = ctypes.sizeof(ctypes.c_size_t) * 9
    process = ctypes.WinDLL("kernel32").GetCurrentProcess
    process.restype = ctypes.c_void_p
    ctypes.WinDLL("psapi").GetProcessMemoryInfo(ctypes.c_void_p(process()), counters, ctypes.sizeof(ctypes.c_size_t) * 9)
    return counters[2]


def leaves(one):
    if isinstance(one, dict):
        for key, value in one.items():
            yield key
            yield from leaves(value)
    elif isinstance(one, (list, tuple, set)):
        for value in one:
            yield from leaves(value)
    else:
        yield one


class WrongMessages(unittest.TestCase):
    maxDiff = None

    def test_all_handlers(self):
        watch, wallet, saved, paid = Watch(), {str(item): 10 ** 6 for item in list(rewards.items())[:4000]}, {}, {}
        watch.start()
        names = sorted(name for name in dir(gate.GateSession) if name.startswith("cs_"))
        self.assertGreater(len(names), 300)
        for name in names:
            handler = getattr(gate.GateSession, name)
            takes = [one for one in list(inspect.signature(handler).parameters.values())[2:] if one.kind == one.POSITIONAL_OR_KEYWORD]
            for value in VALUES if takes else VALUES[:1]:
                player = session()
                player.log = lambda text: None
                player.avatar["items"] = dict(wallet)
                watch.what = name, value, time.perf_counter()
                try:
                    handler(player, player.avatar_id, *[copy.deepcopy(value) for _ in takes])
                except Exception:
                    pass  # GateUdp.datagram_received logs it
                watch.what = None
                kept = {key: one for key, one in player.avatar.items() if key != "items"}
                wrong = [one for one in leaves(kept) if any(type(one) is type(mark) and one == mark for mark in MARKS)]
                if wrong and not (name in ANY_TEXT and value == TEXT) and not (name in ANY_NUMBER and value == 987654321012):
                    saved.setdefault(name, []).append(value)
                if name not in GIFTS and any(count > wallet.get(item, 0) or count < 0 for item, count in player.avatar["items"].items()):
                    paid.setdefault(name, []).append(value)
        self.assertEqual({name: values for name, values in paid.items()}, {}, "gives something")
        self.assertEqual({name: values for name, values in saved.items()}, {}, "gets into the save")

    def test_empty_places_in_a_list_are_no_broken_message(self):
        """What the real client sends (docs/social.md): four places, and some of them are empty."""
        player = session()
        player.characters.equips = {"h312": {}, "h303": {}}
        player.weapons["w1"] = {}
        player.cs_PersonalInterface__SetRoleDisplay(player.avatar_id, ["h312", "h303", "", ""])
        player.cs_PersonalInterface__SetWeaponDisplay(player.avatar_id, ["w1", ""])
        shown = player.playercard.state()["shown"]
        self.assertEqual((shown["roleDisplayList"], shown["weaponDisplayList"]), (["h312", "h303", "", ""], ["w1", ""]))
        player.cs_PersonalInterface__SetRoleDisplay(player.avatar_id, ["h999", "h303"])
        self.assertEqual(shown["roleDisplayList"], ["", "h303"])
        player.weapons["w3"] = player.weapons.pop("w1")  # dismantled, and a new one comes
        player.cs_PersonalInterface__SetWeaponDisplay(player.avatar_id, ["w1", "w3"])
        self.assertEqual(shown["weaponDisplayList"], ["", "w3"])
        player.cs_PersonalInterface__SetBadgeDisplay(player.avatar_id, [4, ""])
        self.assertEqual(shown["badgeDisplayList"], [4, ""])

    def test_refining_goes_one_level_up_and_costs(self):
        player = session()
        mods = combat.table("WeaponModuleData")
        number = next(int(key) for key in mods if str(weaponry.kind({"id": int(key)}).get("quality")) in combat.table("WeaponModuleRefiningCostData"))
        player.conditions.unlocked = lambda condition: True
        player.weaponry.mods["m1"] = {"id": number}
        paid = []
        player.rewards.spend = lambda price: paid.append(dict(price)) or True
        for wrong in (99, 10 ** 12, "2", None):
            player.weaponry.refine(number, wrong, [])
        self.assertNotIn(str(number), player.weaponry.levels)
        player.weaponry.refine(number, 2, [])
        self.assertEqual((player.weaponry.levels[str(number)], player.weaponry.mods["m1"]["refining"]), (2, 2))
        self.assertTrue(len(paid) == 1 and paid[0] and min(paid[0].values()) > 0)

    def test_one_broken_value_does_not_stop_the_saving(self):
        told, before = [], gate.LOGF
        gate.LOGF = told.append
        try:
            text = gate.saved({"fine": 1, "broken": BYTES, "all": {3: [BYTES]}, "keys": {(1, 2): 5, "x": 6}})
        finally:
            gate.LOGF = before
        self.assertEqual(json.loads(text), {"fine": 1, "broken": None, "all": {"3": [None]}, "keys": {"x": 6}})
        self.assertEqual(len(told), 2)


if __name__ == "__main__":
    unittest.main()
