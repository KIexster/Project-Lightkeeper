# Playing between computers

One computer runs the server and the others join it. Off by default: without `drserver.py --open` nothing here runs, and the server can be reached from its own
computer only. Klex allowed it on 2026-12-31. Everything on this page is **ours**: the live game had NetEase's servers, and this is no copy of their network.

```
game  ->  127.0.0.1  ->  server/guest.py   ==== internet ====>   server/door.py  ->  the server (gate, chat, voice, name cards)
          (the guest's computer)            TLS 1.3 + signed UDP                      (the host's computer)
```

- **The game itself still speaks to 127.0.0.1 only**, on both sides, and the loader is unchanged. `guest.py` takes the place of `drserver.py` on the guest's computer
  and goes to one address: the one in the invite. It refuses the official domains.
- **Game files never go through.** Each guest needs a copy of the game, prepared as always.
- Who a guest is, accounts, roles and bans: [players.md](players.md). Voice: [voice.md](voice.md).

## For players

**Join:** Online > *Sign up*, paste the invite, choose a name and a password. Write down the recovery code that is shown once. After that, *Play* goes there by itself. On
a second computer: Online > *Log in* with the same invite (its code may be used up), name and password; the characters are the same.

**Host:** Online > *Look after it* > *Open*. *Copy an invite* makes one for one friend. *Close* ends it for all. The server ends with the launcher's window.

**Look after somebody else's server:** who has a role there finds *Moderate* beside it in the list: the players and the reports, with what his role allows. The host decides each time
again whether he may; the launcher only shows it.

**Step by step for the day you open:** [opening-day.md](opening-day.md).

**Friends in the same home** can come in at once, if Windows allows it. The first time Windows asks whether Python may accept connections: only the person at the computer
should answer that. Allow *private networks*; never turn the firewall off.

**Friends in other homes** need a way through the router:

1. In the router, give this computer a fixed address (often "DHCP reservation").
2. Forward **one port, 47100, TCP and UDP**, to that address ("port forwarding", "virtual server"). Nothing else, and no "DMZ".
3. In the launcher, put the address that the router has on the internet into *Address for friends in other homes*. The router shows it (often as "WAN" or "internet address").
4. *Can friends reach me?* tries that address. Some routers never answer to their own home, so if there is no answer, ask a friend whether the server shows as online.

If the router's internet address begins with 10., 172.16. to 172.31. or 192.168., there is a second router before it (often the box of the provider), and the port has to be
forwarded there too. If it begins with 100.64. to 100.127., the provider most likely shares one address among several homes ([CGNAT](https://whatismyip.io/learn/what-is-cgnat)).
Then forwarding cannot work, and one has to ask the provider for an address of one's own.

**To close it for good:** *Close* in the launcher, delete the forwarding in the router, and remove Python from the apps that Windows Firewall allows.

An invite contains the host's internet address, and whoever joins sees it. Give invites to people you know.

## The rules

On an open server the game is as close to live as we can make it, and the same for everybody, the host too. Klex proposed this on 2027-01-01. On one's own computer
nothing of it counts: custom things, unfinished characters and switches are fine there. The server decides it once, at the start (`server/rules.py`; tests: `tools/test_rules.py`).

| What | On an open server |
|---|---|
| Saves | of its own. Nothing comes in from offline. A guest may take a copy of his character home |
| Versions | host and guest need the very same files in `server/`, whatever the version is called. Who has others hears it before his name or password is looked at |
| Switches for work on the server (`DRGATE_...`) | taken away, and named in the log. Left are `DRGATE_DB`, `DRGATE_LIMITS`, `DRGATE_DRAWS`, `DRGATE_ZONE` and `DRGATE_LOG_ARG` |
| Osiris | not there, also not for the host. He comes when he is finished |
| Mods | nothing to do: a mod is only data, there is none but that of Osiris, and the server never takes files from a guest |
| Draws | only with what one has earned in the game. There is nothing to buy for money. The chances are those of live (below) |
| Telesto | out of exotic engrams, a quarter as often as Jotunn (ours), never by choice. It does nothing to other players, and says so once in a match |
| Gifts | only from the host and admins, each written down ([players.md](players.md)) |

**The chances of the draws** are in the game's own tables. Legendary 11.288 % and mythic 2.520 % of all draws, the 60th at the latest, as in the
[guide of TopUplist](https://topuplist.com/blogs/detail/destiny-rising-raucous-fire-banner-guide) to the live game; `GachaSSRWeightData` gives 2.52 % (39.66 draws in the middle).

**What is still different from live**

- **Everybody has all characters from the start.** On live one begins with Wolf and gets the others from a draw, or for 40 Elemental Condensate of that character or of the
  universal kind, and new ones for free in an event of their season ([The Game Post](https://thegamepost.com/destiny-rising-season-4-removes-pinnacle-energy-gacha-character-unlocks/),
  [Inkl](https://www.inkl.com/news/destiny-rising-elemental-condensate-guide-how-to-get-any-character-for-free)). Not changed, because it is for Klex to decide: a draw of a
  character is worth less here, but nobody has to wait for the one he likes, and no quest is stuck for want of one.
- In one quest the player has to draw a card. Who cannot pay for it gets what it costs, or he would be stuck. Searched the web for how live did it, found nothing.
- `DRGATE_LIMITS` (levels and conditions of the activities, `server/locks.py`) is off as long as the host does not turn it on: a mission that does not work would lock the rest.
- A changed client can show its player what it likes. The server only decides what counts.

The rest is in [issue #347](https://github.com/KIexster/Project-Lightkeeper/issues/347).

## What must never be given away

In `runtime/`: `door.key` (who the server is), `host.key` and `guest.key` (what programs on this computer show to do what the host, or this guest, may; new at each start), `player.key` (who this computer is on all servers), and the save.
Never into git, a chat or a bug report. `door.key` and `door.crt` belong into the copies of the save: without them no guest knows the server any more, and every password is void. The hourly copies and those of the launcher have
the key in them (players.md), so they are just as secret.

## The host's options

```
python -I server/drserver.py --open ADDRESS[:PORT] [--public ADDRESS[:PORT]] [--name NAME] [--most N]
python -I tools/players.py invite | list | ban NAME --hours 24 --why "..." | role NAME moderator     # while it runs
python -I server/guest.py --join INVITE        # or --join - : one line of JSON on standard input
```

`--open` wants one address of this computer; 0.0.0.0 is refused. `--public` only changes the text of the invites. The launcher runs the server below normal priority, brings it
back when it stops (five times in ten minutes at most), and lets it say goodbye before it ends.

## The protocol

Written down so that another program can speak it. Version 1. JSON is UTF-8; numbers are little-endian.

**Invite:** `ADDRESS[:PORT]/CODE-FINGERPRINT`, port 47100 if none is named, IPv6 in brackets. FINGERPRINT: the first 16 bytes of the SHA-256 of the host's public key
(`SubjectPublicKeyInfo`, DER), as 26 characters of base32. CODE: let in once, for signing up.

**TLS 1.3 over TCP.** The guest checks no name and no authority, only this fingerprint, *before* he sends anything. It is of the key and not of the certificate, which may be renewed.

**A message** is a `u32` length (4,096 at most) and a JSON object. The guest begins each connection with the four bytes `LKD1` and one message.

First connection:

| | |
|---|---|
| guest | `{"version": 1, "release": HEX16, "key": HEX64, "voice": PORT, "invite": CODE, "account": {"do": "sign up" / "log in", "name", "pass", ...}}`; without `account` when the server knows the key. `voice`: where the guest's own voice node listens |
| host | `{"session": TOKEN, "number": HEX16, "key": HEX64, "login key": PEM, "voice": bool, "welcome": {...}, "server": NAME, "role": ROLE}` or `{"error": TEXT, "why": WORD}` |
| then | the guest says `{}` every few seconds and the host answers `{}`; `{"end": TEXT}` from the host: it is over; `{"bye": true}` from the guest: his place is free at once |

`key`: HMAC-SHA256 of `"lightkeeper player key" + fingerprint` with a random secret of this computer, so no server learns what is valid on another one. `pass`: see players.md.
`why`: login, wrong, wait, invite, taken, name, banned, full, no more (it takes no new accounts), heavy (his characters are too big, players.md), end, version.

**When the server is full** the host says `{"wait": PLACE, "welcome": {...}}` in place of the answer. The guest answers `{}` to stay in the line, and gets the next one two seconds later,
until the usual answer comes on the same connection. 1 is the next one to come in. His account is made or known by then, so `welcome` has the recovery code of a new one. `{"bye": true}` or the end
of the connection: he does not wait; but for 30 seconds his number is kept, for who has lost his line. 100 can wait, moderators and admins come in at once. The launcher shows the place in a small window
with *Cancel*, and starts the game when it is his turn.

Further connections begin with `{"session": TOKEN, "kind": KIND}`: `social` (the chat's own protocol), `voice` (that of the voice node), `web` (one question and one answer,
each a `u32` length and JSON), `command` (one wish of a moderator or admin, one answer). When the first connection breaks, the guest has 30 seconds to come back with `kind` "first".

**UDP, same port:** `number (8) | counter u64 | socket u16 | datagram | mark (16)`. The datagram is what the loader sends, with its own six bytes first. The mark is a keyed BLAKE2b
over everything before it, with `key` from above and the person `lk to host` or `lk to guest`. A counter is accepted once, and not when it is 1,024 behind the highest. The host sends to
where the newest valid packet came from, so a guest may change his address. The game encrypts its own session inside; the mark is against others who speak in his name.

## Limits

32 connections that have not said who they are, 10 seconds for that, 40 new ones of one address in ten seconds, 12 connections and 6 sockets for one guest, 1,500 datagrams a
second (3,000 at once), 4 MB that wait for somebody who does not read, 60 players (the launcher: 20, and the host chooses). All numbers are ours.

## What was tried

December 31, 2026, all on one PC (guest at 127.0.0.1, host at 127.0.0.2), with real games and `tools/lagline.py` in between:

| | |
|---|---|
| no delay | sign up, Haven, chat |
| 100 ms ping, 2 % of the packets lost | Haven, a strike, Haven, a PvP match with bots, Haven; 106 of 5,454 packets lost, nothing missing |
| voice, two guests in one fireteam | 313 of 313 packets; with the same delay and loss 324 of 324; muted and out of the fireteam: silence |
| a full server, 400 ms and 1 % loss | the second guest waits in the line and comes in by himself when the first one leaves |
| the launcher, a newcomer with an empty folder | Prepare (80 s), invite, name and password, Play: the intro with his own character on the server of the host |
| the server killed while both play | it is back after 3 s, the connection of the guest after 4 s; the game asks, RETRY once, and both are in again. The last second is lost, or ten times as long as one save takes ([load.md](load.md)): for everybody alike, and never half a reward (`GateDb.whole`, `saving.py`). Friends and whispers are a second file, written right after the first: killed exactly between the two, the characters are a moment newer than the friends, so an invitation just accepted may have to be accepted again. Items are never in that file After a power cut the newest save may be damaged (it is not forced onto the disk); then there are the hourly copies |
| put out and banned while he plays | the game ends and the launcher says why; let in again without a new login |
| a new moderator | MODERATE is there after he has played once; the page works on the server of somebody else |

`tools/test_door.py` tries the rest without a game: wrong fingerprint, wrong key, replayed and changed packets, floods, coming back.

**Not tried yet:** two real computers, a real router, Wi-Fi, real microphones, more than two real games as guests.
