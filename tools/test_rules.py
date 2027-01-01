"""What is different on an open server (server/rules.py, docs/online.md "The rules"): python -I tools/test_rules.py"""
import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(HERE, "..", "server")
sys.path.insert(0, SERVER)
import gate     # noqa: E402,F401  (first: the others need it whole)
import door     # noqa: E402
import hotfix   # noqa: E402
import players  # noqa: E402
import rules    # noqa: E402
import telesto  # noqa: E402
import tunnel   # noqa: E402


def switches(*args, **env):
    """(whether it is open, the DRGATE_ that are left, the release) in a server that starts like this"""
    code = "import json, os, sys; sys.path.insert(0, sys.argv.pop(1)); import rules; print(json.dumps([rules.ONLINE, sorted(n for n in os.environ if n.startswith('DRGATE_')), rules.release()]))"
    clean = {name: value for name, value in os.environ.items() if not name.startswith("DRGATE_")}
    return json.loads(subprocess.run([sys.executable, "-I", "-c", code, SERVER, *args], env={**clean, **env}, capture_output=True, check=True).stdout)


class Rules(unittest.TestCase):
    DEV = {"DRGATE_CONSOLE": "x", "DRGATE_OSIRIS": "1", "DRGATE_PROPS": "{}", "DRGATE_DB": "save", "DRGATE_LIMITS": "1"}

    def test_switches_of_an_open_server(self):
        for args in ("--open", "127.0.0.2:0"), ("--open=127.0.0.2",):
            self.assertEqual(switches(*args, **self.DEV)[:2], [True, ["DRGATE_DB", "DRGATE_LIMITS"]])
        self.assertEqual(switches("--port", "0", **self.DEV)[:2], [False, sorted(self.DEV)])

    def test_nobody_reads_a_switch_before(self):
        """drserver.py has rules.py before all others of ours, and no short form of --open"""
        with open(os.path.join(SERVER, "drserver.py"), encoding="utf-8") as f:
            text = f.read()
        ours = {name[:-3] for name in os.listdir(SERVER) if name.endswith(".py")}
        first = next(line.split()[1] for line in text.splitlines() if line.startswith("import ") and line.split()[1] in ours)
        self.assertEqual(first, "rules")
        done = subprocess.run([sys.executable, "-I", os.path.join(SERVER, "drserver.py"), "--ope", "127.0.0.2"], capture_output=True, text=True)
        self.assertEqual(done.returncode, 2, done.stderr)
        self.assertIn("unrecognized arguments", done.stderr)

    def test_not_open_without_its_rules(self):
        code = "import asyncio, sys; sys.path.insert(0, sys.argv.pop(1)); import drserver; sys.argv = ['drserver.py', '--open', '127.0.0.2:0']; asyncio.run(drserver.main())"
        done = subprocess.run([sys.executable, "-I", "-c", code, SERVER], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 2, done.stderr)
        self.assertIn("its rules", done.stderr)

    def test_release(self):
        """The same for other line ends, another one for each other file"""
        with tempfile.TemporaryDirectory() as folder:
            for name in os.listdir(SERVER):
                if name.endswith(".py"):
                    shutil.copy(os.path.join(SERVER, name), folder)
            shutil.copytree(os.path.join(SERVER, "client"), os.path.join(folder, "client"))
            path, real = os.path.join(folder, "tunnel.py"), rules.release()

            def now():
                rules.release.cache_clear()
                with patch.object(rules, "__file__", os.path.join(folder, "rules.py")):
                    return rules.release()
            self.addCleanup(rules.release.cache_clear)
            self.assertEqual(now(), real)
            with open(path, "rb") as f:
                body = f.read().replace(b"\r\n", b"\n")
            for other, same in (body.replace(b"\n", b"\r\n"), True), (body + b"\n", False):
                with open(path, "wb") as f:
                    f.write(other)
                self.assertEqual(now() == real, same)

    def test_another_release_stays_out(self):
        """He hears it before anybody looks at his name and password"""
        said = []

        class Writer:
            write, drain = staticmethod(said.append), AsyncMock()
        one = door.Door.__new__(door.Door)
        one.log = lambda text: None
        for more in {}, {"release": "x"}, {"release": None}, {"release": ["x"]}:
            said.clear()
            with patch.object(players, "admit", AsyncMock()) as admit:
                self.assertIsNone(asyncio.run(one.enter({"version": tunnel.VERSION, "voice": 7, **more}, "127.0.0.3", None, Writer)))
                admit.assert_not_called()
            self.assertEqual(json.loads(said[0][4:])["why"], "version")

    @unittest.skipUnless(hotfix.opnames(), "Prepare makes runtime/opmap.json")
    def test_telesto_is_rare(self):
        picks = {"4": {"itemID": telesto.LIKE_ITEM, "weight": 80.0, "item_count": 1}, "5": {"itemID": 1, "weight": 10.0}}
        for online, weight, choices in (False, 80.0, 3), (True, 20.0, 2):
            with patch.object(rules, "ONLINE", online):
                found = telesto.with_it(picks)
                self.assertEqual(found["6"], {"itemID": telesto.ITEM, "weight": weight, "item_count": 1})
                self.assertEqual(len(telesto.choices(found)), choices)
                self.assertEqual(found["4"]["weight"], 80.0)


if __name__ == "__main__":
    unittest.main()
