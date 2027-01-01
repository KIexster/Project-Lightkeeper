"""The host's page for his server, in the browser: players, suspicious events, reports, invites, bans (docs/players.md).

    python -I tools/admin.py [--port 47000] [--folder runtime] [--no-browser]

Only for this computer. It listens on 127.0.0.1, asks the running server there as tools/players.py does, and ends with Ctrl+C. Other web pages in the same
browser cannot use it: every question needs a key that is new at each start and only in the address that is opened here, and the name in the address has to
be 127.0.0.1. Never make it reachable from elsewhere: it may do everything that the host may.

An admin or a moderator elsewhere starts the same on his own computer, while his launcher is logged in at the host: his questions go the way of his game,
and the host looks at his role each time (server/guest.py, door.py). The page shows what he may do."""
import argparse
import http.server
import json
import os
import secrets
import webbrowser

import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("players_tool", os.path.join(HERE, "players.py"))  # server/players.py has the same name
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)
MAY = {"list", "reports", "acts", "invites", "invite", "no invite", "kick", "ban", "unban", "mute", "unmute", "reset", "role", "give"}  # not "close"
LONGEST = 4096
RULES = "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"


class Page(http.server.BaseHTTPRequestHandler):
    key = port = folder = None

    timeout = 10  # seconds for what he sends

    def answer(self, status, kind, body):
        self.send_response(status)
        for name, value in (("Content-Type", kind + "; charset=utf-8"), ("Content-Length", str(len(body))), ("Content-Security-Policy", RULES), ("Cache-Control", "no-store"),
                            ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer")):
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def ours(self):
        """A page from elsewhere whose name leads to 127.0.0.1 has another name here"""
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def do_GET(self):
        if not self.ours() or self.path != "/":
            return self.answer(404, "text/plain", b"")
        with open(os.path.join(HERE, "admin.html"), "rb") as f:
            self.answer(200, "text/html", f.read())

    def do_POST(self):
        size = self.headers.get("Content-Length", "")
        size = int(size) if size.isdecimal() and len(size) < 10 else -1
        asked = self.rfile.read(min(size, 2 * LONGEST)) if size > 0 else b""  # also for a "no": Windows cuts the answer off when something is left unread
        if not self.ours() or self.path != "/host" or not secrets.compare_digest(self.headers.get("X-Page-Key", "").encode(), self.key.encode()):
            return self.answer(403, "text/plain", b"This address is from an earlier start. Close the page and start it again.")
        if not 0 <= size <= LONGEST:
            return self.answer(400, "text/plain", b"")
        try:
            wish = json.loads(asked)
        except (ValueError, RecursionError):
            wish = None
        if not isinstance(wish, dict) or not isinstance(wish.get("do"), str) or wish["do"] not in MAY:
            return self.answer(400, "text/plain", b"This page cannot do that.")
        try:
            found = tool.ask(self.port, self.folder, wish)
        except (OSError, ValueError):
            return self.answer(503, "text/plain", b"Your server is not running.")
        self.answer(200, "application/json", json.dumps(found).encode())

    def log_message(self, *args):  # nothing about players on the screen or in a file
        pass


def serve(port, folder, at=0):
    page = type("Ours", (Page,), {"key": secrets.token_urlsafe(32), "port": port, "folder": folder})
    there = http.server.ThreadingHTTPServer(("127.0.0.1", at), page)
    return there, f"http://127.0.0.1:{there.server_port}/#{page.key}"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=47000, help="of the server on this computer")
    parser.add_argument("--folder", default=os.path.join(HERE, "..", "runtime"), help="where the server has written host.key")
    parser.add_argument("--no-browser", action="store_true", help="only print the address")
    a = parser.parse_args()
    there, address = serve(a.port, a.folder)
    if a.no_browser or not webbrowser.open(address):
        print(address, flush=True)
    print("The page is open as long as this runs. Ctrl+C ends it.", flush=True)
    try:
        there.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
