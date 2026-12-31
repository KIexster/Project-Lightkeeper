"""What others can choose: the files that the server gives out over HTTP (drserver.cdn_file), only those of its two folders, and names. python -I tools/test_content.py"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
import drserver  # noqa: E402

CDN = "g108na.update.easebar.com"


class Content(unittest.TestCase):
    def setUp(self):
        there = tempfile.TemporaryDirectory()
        self.addCleanup(there.cleanup)
        self.base = os.path.realpath(there.name)
        for name in "content/host.com/a/own.txt", "patch/list.txt", "patch/more/part.txt", "private/secret.txt", "patches/secret.txt":
            path = os.path.join(self.base, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f:
                f.write(name)
        for name, folder in (("CONTENT_DIR", "content"), ("DUMP_PATCH_DIR", "patch")):
            self.addCleanup(setattr, drserver, name, getattr(drserver, name))
            setattr(drserver, name, os.path.join(self.base, folder))

    def found(self, host, path):
        f = drserver.cdn_file(host, path)
        return f and os.path.relpath(f, self.base).replace(os.sep, "/")

    def test_its_own(self):
        self.assertEqual(self.found("host.com", "/a/own.txt"), "content/host.com/a/own.txt")
        self.assertEqual(self.found(CDN, "/pl/Global_list.txt"), "patch/list.txt")
        self.assertEqual(self.found(CDN, "/pl/Global_more/part.txt"), "patch/more/part.txt")
        self.assertIsNone(self.found("host.com", "/pl/Global_list.txt"))
        self.assertIsNone(self.found(CDN, "/pl/Global_none.txt"))
        self.assertIsNone(self.found("host.com", "/a"))

    def test_nothing_else(self):
        secret, private = os.path.join(self.base, "private", "secret.txt"), os.path.join(self.base, "private")
        for host, path in ((CDN, "/pl/Global_" + secret), (CDN, "/pl/Global_" + secret.replace(os.sep, "/")), (CDN, "/pl/Global_../private/secret.txt"),
                           (CDN, "/pl/Global_..\\private\\secret.txt"), (CDN, "/pl/Global_../patches/secret.txt"), (private, "/secret.txt"),
                           ("../private", "/secret.txt"), ("..", "/private/secret.txt"), ("host.com", "/../../private/secret.txt"),
                           ("host.com", "/" + secret), ("host.com", "//" + secret), ("", "/../private/secret.txt")):
            with self.subTest(host=host, path=path):
                self.assertIsNone(self.found(host, path))

    def test_a_name_is_one_line(self):
        """It is written into the log, where another line would look like one of the server's."""
        for name, wanted in (("A\ncrew: forged", "A crew: forged"), ("  Zoë\t\x1b[2J  Müller\u2028", "Zoë [2J Müller"), ("狼" * 90, "狼" * 40), ("Fena", "Fena"),
                             ("\n", ""), (7, "7")):
            self.assertEqual(drserver.gate.plain(name), wanted)


if __name__ == "__main__":
    unittest.main()
