# Players from other computers: accounts, roles, bans

Server: `server/players.py`; what the player's own computer does with his password: `server/passkey.py`; tests: `tools/test_players.py`. The way in (the door, TLS, UDP)
is in [online.md](online.md). Klex allowed playing between computers on 2026-12-31: off by default, a key for each player, never to NetEase.

## Who is who

Each connection has a *guest* (`GateSession.guest`, `social.Connection.guest`), set by who has accepted it and never by what the game says:

| guest | who | what he gets |
|---|---|---|
| `players.HOST` | the host's own games, from the listener on 127.0.0.1 | the characters without an owner: all old saves |
| a `players.Player` | an account from outside, let in by `players.admit` | the characters with `avatar["owner"]` = his id |
| `None` | nobody | nothing: no login, no call, no chat |

The client itself logs in as always (`LoginSAuth`); it does not know about any of this. It is refused a character that is not its guest's (`cs_ReqAvatarLogin`,
`cs_ReqCreateAvatar`), and the chat takes questions only in the name of one's own characters (`Connection.enter`). A guest without a character may call only the login
(`gate.BEFORE`). From the screen for a new character only the looks are taken.

## Accounts

A name (3 to 16 letters, digits, - and _) and a password (10 characters at least). No e-mail.

- **The password never leaves the player's computer.** `passkey.make` puts it through scrypt with [OWASP's values](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
  (N = 2^17, r = 8, p = 1), salted with the name and the fingerprint of the host's public key, which that computer has just checked itself in TLS. Nothing that the server
  *says* goes into it: a bad host could else say another one's number and get what is valid there.
- The server keeps a hash of that with a random salt for each account. A fast one: what comes in is 256 bits that nobody can guess, and who has stolen the save still
  pays for scrypt with each password that he tries. A slow one here would let logins stop the game for all.
- **Each computer has a random key of its own.** After signing up or logging in it belongs to the account (8 at most), and from then on it is enough. The same account on
  another computer has the same characters. One plays at a time: who comes last has the connection.
- Another password, a recovery or a reset logs out everywhere. The recovery code is shown once, and counts once.
- Wrong tries: 5 in ten minutes for a name from one address, 20 for an address. The account itself is never locked, or anybody could lock out anybody. The answer for a
  name that nobody has is the same as for a wrong password.
- **Signing up needs an invite**: for one person and seven days, or for many. A ban ends the invite that he has used. The host can let everybody sign up ("everybody").

How the live game stored accounts is not known, and does not matter here: it used NetEase's own. The names, numbers and limits are ours.

## What the server keeps

All in the save (`gate_db.json`), so that a copy of it always has the characters with their owners: `players` (id: name, salt, hashes, times, role, ban, mute), `invites`,
`acts`, `reports`. No password, no key and no address of anybody. An old server ignores these, but it would show all characters to the host.

## Roles

`players.command(wish, by)` is the only way, for the host (`HOST`) and through the door (the connection's own `Player`). The role is looked up each time.

| | may |
|---|---|
| moderator | see the list and the reports, kick, mute, ban for up to 24 hours |
| admin | also: ban for ever, unban, reset the login of somebody who has forgotten it, read what has been done (`acts`) |
| host | also: give roles, invites, who may sign up |

Nobody can do anything to somebody of his own rank or above. The player reads why and for how long. After a reset he reads at the next login who did it, because an admin
could get into the account with the code. A muted player still sees his own message, with the reason under it; the others see and hear nothing.

### From the chat

Whoever plays need not leave the game for it: a moderator, an admin or the host writes one of these in any chat. Nobody else sees the line or the answer under it, and neither is kept
or written into the log. For everybody else the answer is always "You may not do that."

| | |
|---|---|
| `/kick NAME why` | |
| `/mute NAME 30m why` | without a time: 1 hour |
| `/ban NAME 2h why` | without a time: 24 hours. `3d` and `forever` only for admins and the host |
| `/unmute NAME`, `/unban NAME` | |
| `/reports` | the last five |

The answer stands under the line as if from "admin", and so does the reason for somebody who is muted. It has no sender, because the client drops every message that has himself as the
sender (`ChatComponent.on_channel_message_received`: it has shown his text already). In a whisper it needs a sender, so for a whisper the answer comes in Nearby.

NAME is that of the character or of the account, `@NAME` only that of the account. If two players are called the same, nothing happens and the answer names both accounts: so nobody can bring
a ban on somebody by calling his character like him. Ours; of moderators' commands in the live game we found nothing (searched 2026-12-31). The order name, time, reason is the
[usual one on servers that players run](https://modrinth.com/plugin/bans).

## Limits for guests

4 characters; 4,000 calls in ten seconds; a message of 1 MB, also unpacked; no numbers that are not numbers (nan), which pass every comparison. Who goes over one of the
first is put out. A number in a message has ten bytes at most, for everybody: a very long one would have stopped the server for minutes.

## Not there yet

- Reports: `players.report` keeps them, but the game's own button is not connected.
- "Take my character home": `players.home` gives the copy, the launcher does not ask for it yet. The other way, from solo to online, is not built.
- A muted player can still write names and texts of his fireteam search and his Pack.

## What one guest can use

A guest chooses the six bytes by which `GateUdp` tells sessions apart, and each session is worth 60 KB and a turn of the ticker ten times a second.
So `GateUdp.room` gives one guest 8 sessions at a time and 10 new ones in 30 seconds, counted over all his sockets. If he has 8, the oldest in which nobody
plays yet makes room, so that a player with a bad line always gets back in; a session with a player is never thrown out by this. All guests
together have 200; above that only who has none gets one. A guest's session that has said nothing for 20 seconds and has no character yet ends (otherwise 120). In the log he has 400
lines at once, 20 a second after that, and 4000 characters each. The host's own games on 127.0.0.1 have no such limits. Whatever breaks a question at
the door only ends that one connection.

All players share one save, which is written whole. The characters of one account may have 16 MB in it together (`players.HEAVY`). A character with 4,204 artifacts, all
weapons, 1,000 mods and one of every item has 1.9 MB (measured by making one). It is looked at each minute; who is above is put out, comes in no more, and is told to talk to the host.
Nothing of his is taken away.

## The report button of the game

`CommonReportUI` sends `Accuse.AccuseOther(uid, reason, part of it, his own text, channel, its name, the message, name, profile, kind of channel, …)`, and `AccuseComment`,
`ReportChannelName` and `ReportRecruitName` for other places. The game then says that the report was sent, without an answer. Who, why and the text go to the moderators' reports. The
message that the game sends along is not used, because a changed game could put words into somebody's mouth: the last ten lines come from the chat that the server has, and only
those that the reporter could read. `ReportClan` and `ReportClanBuilding` do nothing yet.

## Copies

With `--open`, `server/keep.py` makes a copy of the save each hour if something has changed, into the launcher's list of backups, as `TIME (hourly).json`, with the key of the
server beside it as `.key` and the friends, groups and whispers as `.social` (`runtime/social/`, a file of its own). The last 24 stay, and the last one of each of the seven days before that. Those that the player has made stay always. Restoring one in the launcher
brings its key back too (the certificate is made again from it), so the guests' computers still know the server, and the friends of then. A backup from before December 31, 2026 has no `.social`: then the friends of now stay. **A copy is as secret as the key.**

## Suspicious events (`server/watch.py`)

Ours; live had an anti-cheat in the client, which the loader does not load. On an open server the host's emulator notes what a changed game does and a real one does not, one
line for each account and kind, with how often, when last and how bad. The moderators see up to five of them in the list of the reports, as from "the server". Nobody is banned
by it, and nothing on a player's computer is looked at. The host's own games are left out.

| What | When |
|---|---|
| put out for flooding | `players.too_much` ([attack.md](attack.md)) |
| fires faster than the weapon can | each weapon has its rate in `FixPerkData` (`intervalTime`, and `semiNumber` shots `semiTime` apart in a burst): for Furies III the 390 in a minute that [Destinypedia](https://www.destinypedia.com/Furies_III/Rising) has too. Times what his perks add, and half as much again (ours, for what the client adds by itself). Ten seconds of it may come at once, because after a break in the line all shots arrive together ([token bucket](https://miragenet.github.io/Mirage/docs/guides/remote-actions/rate-limiting)). Not in a Super |
| fires on with an empty magazine | a whole magazine and ten shots more without a reload. Shots that cost nothing do not count, nor those in a Super |
| hits from farther away than the weapon reaches | five hits in a row from more than `fireRange` (`FixPerkData`) times 1.5 and 50 m. Measured to where the server has the enemy, not to where the client says it hit. Not for explosions, and not while he is being carried to another place: with 250 ms on the way, 22 honest hits came in during five such journeys |
| says that he is in a place that cannot be | a place, direction or speed that is no number, infinite or beyond a million meters. The server keeps the last good one (found by claude-4) |
| claims more hits than one shot can have | more than 13 bullets of a shotgun or 10 splinters of a sword; they do not count anyway |

Measured on 2026-12-31 with two honest guests through the door (100 and 250 ms, 1 % loss), who shot with the game's own fire button: 13 weapons, 1,712 shots and 363
hits, weapons changed in the middle of the fire, journeys of 600 m, a death and the way back. Nobody was on the list. Of what a weapon may fire, 97 % was
always still left. Not tried: a sniper rifle that really hits from far away, and a whole strike by hand.

Not seen by it: good aim that is not his own, hits without a shot, and who is at a place that he cannot have reached.

## The admin page (`tools/admin.py`)

`python -I tools/admin.py` opens a page in the browser: players, suspicious events, reports, invites, bans, gifts and what was done by whom. It listens on 127.0.0.1 only and
works on the host's computer, and on that of an admin or a moderator whose launcher is logged in at the host: then the questions go the way of the game, and the host looks at the
role each time (`MAY` in `server/players.py`). So the login is that of the account, and no further port is open. The page shows only what the role allows.

Admins and the host can give items (`give`): a letter in the game to each character of the account, also when the player is away. Every gift is in the list of what was done, where only newer gifts push it out. 200 unopened gifts for one character are the most.
Of what is made one by one (weapons, artifacts, engrams ...) 20 fit into a letter, of what is only a number 100,000 (`rewards.most_in_a_letter`): 2,000 weapons at once had
stopped the server for 4.9 s. The characters need no gift: everybody has all of them (`server/characters.py`).

Tried in Edge against a real server with invented accounts: list, ban, unban, reset, invite, gifts and their limits, HTML in names and chat lines stays text, and a server that stops.
Once a reset showed nothing; 19 later ones all worked within 0.1 s, so the cause is not known. In the game (2026-12-31): two gifts and a letter of `mail.json` in the mailbox, emptied with "Claim all": 507 Lumia Leaves and two weapons, only once, no report of the client. Not tried: an admin on another computer.

## The Discord bot (`tools/discord_bot.py`)

Ours. It runs beside the server, connects out to Discord and posts new reports and suspicious events into one private channel. Commands: `/online`, `/reports`, `/kick`, `/mute`,
`/unmute`, `/ban`, `/unban`. They come over the connection that the bot has opened itself
([Discord's documentation](https://docs.discord.com/developers/interactions/receiving-and-responding)), so nothing has to be reachable from outside. It has the rights of an admin, never
of the host, and answers only the Discord ids in its list, in its channel. Discord gets names and the reason of a report, not the lines of the chat.

The host sets it up once:

1. On <https://discord.com/developers/applications>: *New Application*, then *Bot*, *Reset Token*, and copy the token. It needs none of the *Privileged Gateway Intents*.
2. *OAuth2*, *URL Generator*: `bot` and `applications.commands`, with the permissions *View Channels* and *Send Messages*. Open the address and choose the server.
3. Make a private channel and let the bot in.
4. In Discord's settings, *Advanced*, switch on *Developer Mode*. A right click then copies the id of the server, the channel and each admin.
5. Write them into `runtime/discord.json` (see the head of `tools/discord_bot.py`). Whoever has this token is the bot: never into git, a chat or a bug report.

Tested without Discord only (`tools/test_discord.py`).
