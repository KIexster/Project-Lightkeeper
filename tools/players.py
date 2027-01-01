"""What the host of a server can do from this computer while the server runs (docs/players.md): make invites, see who plays, put out, ban.

    python -I tools/players.py list
    python -I tools/players.py invite [--many]
    python -I tools/players.py invites | "no invite" CODE | everybody on|off | reports | acts
    python -I tools/players.py kick|unmute|unban|reset NAME [--why TEXT]
    python -I tools/players.py ban|mute NAME [--hours N] [--why TEXT]
    python -I tools/players.py role NAME player|moderator|admin

It asks the server on 127.0.0.1 with the key that the server has written beside its log (runtime/host.key). An invite lets somebody in: give it only to
whom it is for."""
import argparse
import http.client
import json
import os
import sys


class Local(http.client.HTTPConnection):
    """As the loader connects: a line with the name that is meant, then what would go there"""

    def connect(self):
        super().connect()
        self.sock.sendall(b"DRLOADER drloader.local 80\n")


def ask(port, folder, wish):
    with open(os.path.join(folder, "host.key"), encoding="ascii") as f:
        key = f.read().strip()
    there = Local("127.0.0.1", port, timeout=10)
    there.request("POST", "/host", json.dumps(wish), {"Host": "drloader.local", "X-Host-Key": key})
    answer = there.getresponse()
    if answer.status != 200:
        return {"error": "The server does not take the key: is it another server's?"}
    return json.loads(answer.read())


def wish_of(a):
    wish = {"do": a.do}
    if a.do == "invite":
        wish["many"] = a.many
    elif a.do == "no invite":
        wish["code"] = a.who
    elif a.do == "everybody":
        wish["on"] = a.who == "on"
    elif a.do == "reports":
        wish["all"] = True
    elif a.do not in ("list", "invites", "acts"):
        wish.update(who=a.who, why=a.why)
        if a.do == "role":
            wish["role"] = a.role
        if a.hours is not None:
            wish["hours"] = a.hours
    return wish


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("do")
    ap.add_argument("who", nargs="?", default="")
    ap.add_argument("role", nargs="?", default="")
    ap.add_argument("--why", default="")
    ap.add_argument("--hours", type=float)
    ap.add_argument("--many", action="store_true", help="an invite that more than one can use")
    ap.add_argument("--port", type=int, default=47000)
    ap.add_argument("--runtime", default=os.path.join(root, "runtime"))
    a = ap.parse_args()
    try:
        answer = ask(a.port, a.runtime, wish_of(a))
    except (OSError, http.client.HTTPException, ValueError) as e:
        sys.exit(f"The server does not answer: {e}")
    if "error" in answer:
        sys.exit(answer["error"])
    if a.do == "invite":
        print(answer.get("invite text") or "This server is not open for others: start it with --open.")
    elif a.do == "list":
        for one in answer["players"]:
            marks = [one["role"]] + [m for m in ("online", "banned", "muted") if one[m]]
            print(f"{one['name']}: {', '.join(marks)}; {', '.join(map(str, one['characters'])) or 'no character'}")
    else:
        print(json.dumps(answer, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
