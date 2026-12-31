"""Player card wear, signature, and title behavior: server/playercard.py."""
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

combat = types.ModuleType("combat")
combat.table = lambda name: {}
gate = types.ModuleType("gate")
gate.SEASON = 1
gate.DB = types.SimpleNamespace(save=lambda: None)
rankings = types.ModuleType("rankings")
rankings.props = lambda session: {"curRankTitle": {"titleID": 0}}
rewards = types.ModuleType("rewards")
rewards.items = lambda: {}
rewards.entry = lambda table, item: {}
shops = types.ModuleType("shops")
shops.MONTH = 2
shops.period = lambda span: 5
wardrobe = types.ModuleType("wardrobe")
wardrobe.plain = lambda role: {}
wardrobe.DRESS, wardrobe.RELIC, wardrobe.GHOST = "dress", "relic", "ghost"
wardrobe.VEHICLE, wardrobe.HELMET = "vehicle", "helmet"
for name, module in (("combat", combat), ("gate", gate), ("rankings", rankings), ("rewards", rewards),
                     ("shops", shops), ("wardrobe", wardrobe)):
    sys.modules[name] = module

path = Path(__file__).resolve().parent.parent / "server" / "playercard.py"
spec = importlib.util.spec_from_file_location("playercard", path)
playercard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(playercard)


class PlayerCardTest(unittest.TestCase):
    def setUp(self):
        self.attrs = {}
        self.props = {}
        self.session = types.SimpleNamespace(
            avatar={"card": {
                "plaque": {"47010": 1},
                "impression": {"48001": 1},
                "themeSkin": {"100101": 1},
                "title": {"123": {"seen": 0, "since": 1, "times": 1}},
                "new": [],
                "emblem": 47010,
                "motif": 48001,
                "theme": 100101,
                "worn": 0,
                "shown": {},
            }},
            avatar_id=b"avatar",
            set_attr=lambda eid, path, value, *args: self.attrs.setdefault(tuple(path), value),
            set_props=lambda eid, props: self.props.update(props),
            entity_call=lambda *args, **kwargs: None,
        )
        self.card = playercard.PlayerCard(self.session)

    def test_wear_rejects_unowned_theme(self):
        self.card.wear("themeSkin", 999)
        self.assertEqual(self.card.state()["theme"], 100101)

    def test_wear_owned_theme_updates_and_clears_red_dot(self):
        self.card.state()["themeSkin"]["999"] = 2
        self.card.wear("themeSkin", 999)
        self.assertEqual(self.card.state()["theme"], 999)

    def test_title_zero_removes_worn_title(self):
        self.card.state()["worn"] = 123
        self.card.title(0)
        self.assertEqual(self.card.state()["worn"], 0)

    def test_signature_is_truncated_and_counted(self):
        self.card.sign("x" * 100)
        self.assertEqual(self.card.state()["shown"]["signature"], "x" * 60)
        self.assertEqual(self.card.state()["signed"][0], 1)

    def test_rename_starts_with_free_change(self):
        self.session.rewards = types.SimpleNamespace(pay=lambda *args: True, tell=lambda: None)
        self.session.avatar["pub_info"] = {}
        self.card.rename("New Name")
        self.assertEqual(self.session.avatar["name"], "New Name")
        self.assertEqual(self.card.state()["renamed"], 1)

    def test_a_name_is_one_line(self):
        """It is written into the log, where another line would look like one of the server's."""
        self.session.rewards = types.SimpleNamespace(pay=lambda *args: True, tell=lambda: None)
        for name, wanted in (("A\ncrew: forged", "A crew: forged"), ("  Zoë\t\x1b[2J  Müller\u2028", "Zoë [2J Müller"), ("狼" * 90, "狼" * 40), ("Fena", "Fena"), ("\n", "Fena")):
            self.card.rename(name)
            self.assertEqual(self.session.avatar["name"], wanted)


if __name__ == "__main__":
    unittest.main()
