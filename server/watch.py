"""What a changed game does and a real one does not: noted for the moderators of an open server, who decide (docs/players.md). Nobody is banned by it, and nothing
on his computer is looked at: only what his game says to the server. A good aim cannot be told from a player who aims well.

Each kind is one line for each account, with how often and when last, in the list of the reports. Ours, all of it: live had an anti-cheat in the client."""
import math
import time

import combat
import gate
import players

FLOOD, FIRE, CLAIMS = "flood", "fire", "claims"
EMPTY, FAR, NOWHERE = "empty", "far", "nowhere"
KINDS = {FLOOD: "was put out, because the game has sent what no game sends", FIRE: "fires faster than the weapon can, shots in a minute", CLAIMS: "claims more hits than one shot can have",
         EMPTY: "fires on with an empty magazine", FAR: "hits from farther away than the weapon reaches, meters",
         NOWHERE: "says that he is in a place that cannot be"}
# A weapon may fire so much faster than its table says, and so many seconds at that rate may come at once: after a break in the line all shots of it arrive together
SLACK, BANK = 1.5, 10.0
FASTEST = 1000 / 60  # shots in a second of a weapon that has no number for it: the fastest in the tables
SPARE = 10  # shots with an empty magazine that are nothing: what the client and the server count may differ by a few
REACH, MORE, FAR_HITS = 200.0, 50.0, 5  # meters of a weapon without a number; what may be added for movement on both sides; so many such hits in a row
RATE = "incFireSpeed@"  # handling.RATE, as the client is told
WORLD = 1e6  # meters: no place of the game is so far out, and nan and the infinite numbers are not below it
AGAIN = 10.0  # seconds: the place comes ten times in one, which is one offence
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


def pace(weapon):
    """How many shots a second this weapon fires, by FixPerkData: bursts of semiNumber shots semiTime apart, and intervalTime until the next one. For Furies III that is
    the 390 in a minute that https://www.destinypedia.com/Furies_III/Rising has. A bow is as fast as he can draw it at all."""
    gun = combat.weapon(weapon)[0]
    burst, wait = max(1, gun.get("semiNumber") or 1), gun.get("intervalTime") or gun.get("minPrepareTime")
    return burst / (wait + (burst - 1) * (gun.get("semiTime") or 0.0)) if wait else FASTEST


class Watch:
    """Of one session"""
    def __init__(self, session):
        self.session = session
        self.fires = {}  # uid of a weapon -> [how many shots he may still fire, when that was, how many he has fired, since when]
        self.lied = -AGAIN
        self.dry, self.far = {}, 0  # uid of a weapon -> shots since its magazine was empty; hits from too far away in a row

    def shot(self, slot):
        """He has fired. As a bucket that fills up again at the rate of the weapon (token bucket): who stays below the rate never empties it, however the line
        bunches his shots. A Super has weapons of its own, which the tables of his do not know."""
        session, now = self.session, time.monotonic()
        if not session.guest or session.guest is players.HOST or session.abilities.form:
            return
        uid, weapon, *_ = session.ammo[slot]
        faster = sum(value for key, value in session.handling.sent.items() if key.startswith(RATE) and key.endswith("@" + slot))
        rate = pace(weapon) * (1 + max(0.0, faster)) * SLACK
        most = rate * BANK
        left, when, shots, since = self.fires.get(uid, (most, now, 0, now))
        left += (now - when) * rate
        if left >= most:
            left, shots, since = most, 0, now
        left, shots = left - 1, shots + 1
        if left < 0:
            seen(session.guest, FIRE, round(shots * 60 / max(now - since, 1.0)))
            left, shots, since = most, 0, now
        self.fires[uid] = left, now, shots, since

    def spends(self, slot):
        """A shot that costs a bullet, before it is taken off. Who fires a whole magazine more than he had has not reloaded."""
        session = self.session
        uid, _, loaded, *_ = session.ammo[slot]
        if loaded > 0 or session.abilities.form:
            self.dry[uid] = 0
            return
        self.dry[uid] = self.dry.get(uid, 0) + 1
        if self.dry[uid] > session.magazine(slot) + SPARE:
            seen(session.guest, EMPTY)
            self.dry[uid] = 0

    def reaches(self, weapon, place):
        """A bullet has hit an enemy, which is at this place as the server knows it: what the client says about the place of the hit does not count."""
        if not self.session.position or not self.session.arrived:  # on the way: these bullets are still from the old place
            return
        away = math.dist(self.session.position, place)
        if away <= (combat.weapon(weapon)[1].get("fireRange") or REACH) * SLACK + MORE:
            self.far = 0
            return
        self.far += 1
        if self.far >= FAR_HITS:
            seen(self.session.guest, FAR, round(away))
            self.far = 0

    def nowhere(self):
        """A place that is no number or outside of every world. It is not taken over (Prologue.on_game_update_pos_info)."""
        now = time.monotonic()
        if now - self.lied >= AGAIN:
            self.lied = now
            seen(self.session.guest, NOWHERE)

    def hits(self, pellets, bursts, most_pellets, most_bursts):
        """What a CMD_HIT says about the bullets of a shotgun and the splinters of a sword (prologue.pellets, bursts)"""
        many = max([len(landed) for landed in pellets.values() if isinstance(landed, (list, tuple))] if isinstance(pellets, dict) else [], default=0)
        burst = sum(one[0][1] for one in bursts if type(one[0][1]) is int) if isinstance(bursts, (list, tuple)) else 0
        if many > most_pellets or burst > most_bursts:
            seen(self.session.guest, CLAIMS, max(many, burst))
