"""The host's page (tools/admin.py): python -I tools/test_admin.py"""
import http.client
import json
import os
import sys
import threading
import unittest

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import admin  # noqa: E402


class Page(unittest.TestCase):
    def setUp(self):
        self.asked, before = [], admin.tool.ask
        self.addCleanup(setattr, admin.tool, "ask", before)
        admin.tool.ask = lambda port, folder, wish: self.asked.append((port, folder, wish)) or {"done": True}
        self.there, address = admin.serve(1, "folder")
        threading.Thread(target=self.there.serve_forever, daemon=True).start()
        self.addCleanup(self.there.server_close)
        self.addCleanup(self.there.shutdown)
        self.key = address.partition("#")[2]

    def send(self, method="POST", path="/host", wish=None, body=None, **heads):
        link = http.client.HTTPConnection("127.0.0.1", self.there.server_port, timeout=5)
        link.request(method, path, body if body is not None else json.dumps(wish) if wish is not None else None,
                     {"X-Page-Key": self.key, **{name.replace("_", "-"): value for name, value in heads.items()}})
        answer = link.getresponse()
        found = answer.status, answer.read(), dict(answer.getheaders())
        link.close()
        return found

    def test_only_this_computer(self):
        self.assertEqual(self.there.server_address[0], "127.0.0.1")

    def test_asks_the_server(self):
        self.assertEqual(self.send(wish={"do": "kick", "who": "Ana"})[:2], (200, b'{"done": true}'))
        self.assertEqual(self.asked, [(1, "folder", {"do": "kick", "who": "Ana"})])

    def test_not_without_the_key(self):
        for key in "", "x", self.key + "x":
            self.assertEqual(self.send(wish={"do": "list"}, X_Page_Key=key)[0], 403)
        self.assertEqual(self.send(wish={"do": "list"}, Host="evil.example")[0], 403)
        self.assertEqual(self.send("GET", "/", Host="evil.example")[0], 404)
        self.assertEqual(self.asked, [])

    def test_nonsense(self):
        for body in "", "no", "[]", "[" * 4000, '{"do": []}', '{"do": "close"}', '{"do": "everything"}', "x" * (admin.LONGEST + 1):
            self.assertEqual(self.send(body=body)[0], 400, body[:20])
        for path in "/../players.py", "/host", "/admin.py":
            self.assertEqual(self.send("GET", path)[0], 404)
        self.assertEqual(self.asked, [])

    def test_no_server(self):
        def none(*args):
            raise ConnectionRefusedError
        admin.tool.ask = none
        self.assertEqual(self.send(wish={"do": "list"})[0], 503)

    def test_the_page(self):
        status, page, heads = self.send("GET", "/")
        self.assertEqual(status, 200)
        self.assertNotIn(self.key.encode(), page)
        self.assertIn("default-src 'none'", heads["Content-Security-Policy"])
        for way in b"innerHTML", b"insertAdjacentHTML", b"document.write", b"http://", b"https://":  # what players write never becomes HTML, and nothing comes from elsewhere
            self.assertNotIn(way, page)


if __name__ == "__main__":
    unittest.main()
