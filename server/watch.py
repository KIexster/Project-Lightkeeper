"""What a changed game does and a real one does not: noted for the moderators of an open server, who decide (docs/players.md). Nobody is banned by it, and nothing
on his computer is looked at: only what his game says to the server. A good aim cannot be told from a player who aims well.

Each kind is one line for each account, with how often and when last, in the list of the reports. Ours, all of it: live had an anti-cheat in the client."""
import time

import gate
import players

FLOOD, FIRE, CLAIMS = "flood", "fire", "claims"
KINDS = {FLOOD: "was put out, because the game has sent what no game sends", FIRE: "fires faster than any weapon", CLAIMS: "claims more hits than one shot can have"}
WINDOW, SHOTS = 10.0, 300  # seconds, and how many shots in them: 1,800 in a minute, twice as many as the fastest automatic weapons of such games
SHOWN = 5  # so many of the list are ours, or they would push what players report out of it


def seen(player, kind, much=0):
    """much: how bad it was this time, if there is a number for it"""
    if not player or player is players.HOST or player.id not in players.known():
        return
    now = int(time.time())
    one = gate.DB.data.setdefault("watch", {}).setdefault(player.id, {}).setdefault(kind, {"times": 0, "first": now, "worst": 0})
    one.update(times=one["times"] + 1, last=now, worst=max(one["worst"], much))
    gate.DB.soon()


def rows(most=SHOWN):
    """As reports, the newest at the end."""
    found = [(one["last"], who, kind, one) for who, kinds in gate.DB.data.get("watch", {}).items() if who in players.known() for kind, one in kinds.items() if kind in KINDS]
    return [{"time": last, "by": "the server", "by id": "", "who": ", ".join(players.characters(who)) or players.known()[who]["name"], "account": players.known()[who]["name"],
             "why": f"{KINDS[kind]}: {one['times']} times" + (f", at worst {one['worst']}" if one["worst"] else ""), "lines": [], "kind": kind, "times": one["times"]}
            for last, who, kind, one in sorted(found, key=lambda each: each[0])[-most:]]


class Watch:
    """Of one session"""
    def __init__(self, session):
        self.session, self.since, self.shots = session, time.monotonic(), 0

    def shot(self):
        now = time.monotonic()
        if now - self.since > WINDOW:
            if self.shots > SHOTS:
                seen(self.session.guest, FIRE, self.shots)
            self.since, self.shots = now, 0
        self.shots += 1

    def hits(self, pellets, bursts, most_pellets, most_bursts):
        """What a CMD_HIT says about the bullets of a shotgun and the splinters of a sword (prologue.pellets, bursts)"""
        many = max([len(landed) for landed in pellets.values() if isinstance(landed, (list, tuple))] if isinstance(pellets, dict) else [], default=0)
        burst = sum(one[0][1] for one in bursts if type(one[0][1]) is int) if isinstance(bursts, (list, tuple)) else 0
        if many > most_pellets or burst > most_bursts:
            seen(self.session.guest, CLAIMS, max(many, burst))
