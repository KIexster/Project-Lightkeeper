# How many players the server holds

`tools/simplayers.py` lets many players in without the game. Each one does what the client does over the same UDP link: handshake, key, login with a
character, Haven, ten steps a second, the pings. It starts a server and a save of its own and only speaks to loopback.

```
python -I tools/simplayers.py --count 60 --seconds 30 --every 0.5
python -I tools/simplayers.py --count 30 --profile play      # where the server's time goes: profile.txt in the folder that it names
```

With `--fill SAVE` and `--join FOLDER` they come into a server that real games play on as well.

## What it showed (December 31, 2026, on one PC, the players on the same one)

Everybody stands in Haven and walks. A copy of Haven has 60 places (`SpaceData.maxAvtCnt`).

| Players | Before | Now |
|---|---|---|
| 12 | 99 % of a processor, a ping takes 4.4 s | 26 %, 0.03 s |
| 20 | 99 %, 5.5 s | |
| 40 | only 30 come in | 41 %, 0.04 s |
| 60 | | 56 %, 0.03 s; in after 0.3 s |
| 100 (in two copies) | | 86 %, 0.17 s; in after 1.5 s, the last one after 12 s |

What it was:

- **The save.** At every small progress the save of all players is written. `json.dump` goes piece by piece, `json.dumps` gives the same text in a ninth of
  the time (7.2 ms and 0.8 ms with twelve new characters). It still grows with the number of characters.
- **The steps.** Each step of everybody went to everybody as a message of its own: with 20 players, 3,800 a second. If more than `others.CROWD` (8) see
  somebody, his steps wait for the next tick now (0.1 s at most) and go together with those of all the others. With fewer nothing has changed.
- **The tables of the game.** `gate.game_table` read the file each time, a hundred times at a login. It keeps them now, until the file changes.

A login still stops the server for about 0.2 s, because the first arrival in Haven goes through all quests, Triumphs and diaries. When 60 come within six
seconds, as after a restart of the server, the last one waits for 13 seconds. So 100 is the end for this server, and 60 is comfortable.

## With the game of the host on the same PC (December 31, 2026)

One real game in Haven, the server with real animation data in the steps (`--body 120`, which the table above does not have), below normal priority.

| Players besides him | his game | server | upload, all together |
|---|---|---|---|
| 0 | 60 fps, 99 % of the frames under 19 ms | 1 % of a processor | |
| 10 | the same, one frame of 233 ms in 45 s | 8 % | 1 Mbit/s |
| 30 | 60 fps, for five seconds up to 39 ms a frame | 39 %, some pings over 2 s | 7 Mbit/s |
| 60 | 60 fps, one frame of 183 ms | **96 %, a ping takes 0.9 s** | 28 Mbit/s |

His game does not suffer (it was limited to 60 fps; how much room was left is not known). The server did: the same at normal priority without a game, 96 % and 0.83 s. So it is **not the low
priority**, but the work. After the changes below, without a game and with nothing else running (e2027a6b, 20 s each; "before" is one run only):

| Players | processor | middle ping | one ping in twenty is over | sent again by the players | upload |
|---|---|---|---|---|---|
| 60, before | 96 % | 830 ms | 3.2 s | 30,508 | 22 Mbit/s |
| 60, three runs | 69 to 72 % | 46 to 93 ms | **1.8 to 4.4 s** | 3,813 to 17,525 | 10 to 13 Mbit/s |
| 30, two runs | 28 to 33 % | 8 ms | 39 to 55 ms | 11 and 809 | 5 Mbit/s |
| 20, two runs | 17 to 20 % | 5 to 20 ms | 26 to 32 ms | 12 and 21 | 3 Mbit/s |

So 20 and 30 in one place are fine. **60 are not**: most pings are good, but some take seconds, and in one of the three runs the server stood still for 0.9 s. Beside suites and other games (runs of
67116ab2) it broke down altogether, with pings of 5 and 12 s. Not measured with these changes: a real game beside it; missions; 60 players spread over several places.

- A packet without an answer was sent again after 300 ms, whatever the line needs. When somebody was late, he got everything twice. Now it goes by the measured time, and waits longer
  each time, [as KCP does](https://github.com/skywind3000/kcp); a lost one goes at once when three later ones have come.
  The real client confirms one by one (0x56, with the time that stood in our packet), in lists (0x55, u32 numbers, with such a time too), or only says up to where it has everything (`una`).
  All three count. The greeting gives the first time: otherwise, on a line of more than 300 ms, all goes twice before the first answer, and nobody knows which one an answer means. A packet that later
  ones have overtaken gets a quarter more than the usual time ([RACK, RFC 8985](https://www.rfc-editor.org/rfc/rfc8985)). With a real game on a line of 400 ms, 1 % loss: before, seven of ten went twice or more.
- Every datagram made the server look through all packets on their way. Now only when one can be due.
- Each step was put together anew for each of the 59 who see it. Now once.
- From the 16th nearest player on, the steps go out with every third tick. Ours.

The launcher let 20 in then, as long as the host did not choose otherwise (40 now, see below). One player in a full Haven is about 0.2 Mbit/s of the host's upload; in a mission it is far less (not measured).

## Through the real door (2027-01-01, `online-night`)

`tools/simguests.py` is the same with everything that lies between: each simulated guest has an account, an address of his own, TLS, the encrypted datagrams and the signs of life. Some of them
play strikes in threes (enemies, shots, rewards), some come and go, and who finds no place waits in the line. Ryzen 5 5600X, one thread of it is 100 %, the guests on the same PC, no game beside it.

| Guests | processor | middle ping | one ping in twenty is over | to all of them | memory |
|---|---|---|---|---|---|
| 20 in Haven | 14 % | 3 ms | 24 ms | 2.9 Mbit/s | 360 MB |
| 40 in Haven | 38 % | 6 ms | 62 ms | 6.7 Mbit/s | 505 MB |
| 40, 30 of them in strikes (before the pauses) | 48 % | 20 ms | | 4.4 Mbit/s | 555 MB |
| 60 in Haven | 71 % | 69 ms | 512 ms | 11 Mbit/s | 657 MB |
| 60, 45 of them in strikes (before the pauses) | 64 % | 37 ms | | 4.8 Mbit/s | 706 MB |
| **100**, 60 of them in strikes | **95 %** | **1.6 s** | 45 s | | 1,000 MB |

**So 40 are comfortable, 60 the limit, and 100 too many.** So 40 is what the server takes if the host does not choose (`--most`, the launcher's *Players at most*); he can go up to 60 there. Who comes after that waits in the line.
Tried with 52 for 40 places: 40 in, 12 in the line, nobody lost. With 48 of whom six left every ten seconds: 20 waited 18 s in the middle, 39 s at most, and all of them got in.

**These are simulated players, one run for each row.** A real game sends more than they do; their shots are put in at the server, so the way of those through the door is not in it; and how much the upload of a
home takes is not measured, only what the server sends (the column above, at least that much).

Two things came out of it:

- **Many at once.** A login costs some 0.3 s in which nobody else gets an answer. When 40 came within six seconds, those who were in waited 370 ms for each answer, and up to 3 s. Now there is half a
  second from one to the next (`gate.Turns`; the half second is ours): 30 ms, 224 at worst. The last of 40 waits 17 s instead of 3. The host's own game never waits. **The game has a panel for this**, with how
  many are before him: `AccountQueueComponent.Wait(pos, tps)`, before `Account.OnLogin`. It is needed: after 15 s without an answer a real game gives up and goes back to the title
  (`LoginManager.AddServerCBTimeOutTimer`), which the simulated ones never do and two real games showed. Each `Wait` starts the 15 s again, so it is sent every five.
- **Who had left stayed in memory** until the birds of Haven flew by again (up to two minutes), 7 MB each. With people who come and go that was 560 MB after a minute with eight; now it stays level
  (355 to 368 MB over 75 logins of twenty who come and go).

## The save

All accounts are in one file, which is written whole, and while that happens nobody gets an answer. Measured with copies of a real character (12 KB) and made-up artifacts:

| Accounts, whether they play or not | the file | one save |
|---|---|---|
| 20 | 0.3 MB | 3 ms |
| 300 | 4.8 MB | 43 ms |
| 20 with 1,000 artifacts each | 4.2 MB | 35 ms |
| 20 with 4,000 each | 16 MB | 145 ms |
| 300 with 1,000 each | 63 MB | **549 ms** |

Solo, each reward is saved at once. An open server collects for a second, or for ten times as long as the last save took, so a tenth of its time at most goes there. It is always the state of
one moment: a server that is killed loses that long, for everybody alike, and never half a reward. The simulated players above have almost nothing in their saves, so this does not show there.

**It gets worse with every account, not only with those who play.** With some hundreds of full ones each account needs a file of its own, so that only who has changed is written. Not built.

### Does hosting make his own game slower? (139a1a1f, 2026-12-31)

Measured twice in one real game each, with nothing else running: Ryzen 5 5600X, RTX 5060 Ti, 1280x720, hidden, `--perf --no-vsync`; the server below normal priority, as the launcher
starts it, and 30 simulated players with `--body 120`. They run on the same PC, which real guests do not. Where two numbers stand, they are of the two runs.

| | his game | its frames, 99 % under | single frames over 40 ms | his game, server (share of one of 12 threads) | whole PC |
|---|---|---|---|---|---|
| alone on the Practice Range, 25 s | 60 fps | 19 ms (20 in one part) | 341 ms; 172 ms | 55 %, 1 % | 14 % |
| there, while 30 come within 14 s | 60 fps | 19 ms | 104 ms; none | 61 and 70 %, **62 %** | 22 % |
| there, the 30 in Haven, 25 s | 60 fps | 19 ms | 84 ms; 49 and 113 ms | 56 and 62 %, 31 % | 20 % |
| in Haven among the 30, 30 s | 60 fps | 19 ms (29 in the first 5 s) | 47 ms; none | 92 %, 30 % | 21 % |
| in Haven, after they have gone | 60 fps | 19 ms | none | 59 and 64 %, 4 % | 16 % |

So no: 30 guests cost a third of one thread and no frames. The single long frames are not theirs, the two longest came while he was alone. His own ping stayed at 17 ms (34 and 50 ms while
all of them came, 167 ms at worst), that of the simulated ones was 9 ms, one in twenty over 43 ms; nothing had to be sent again, nobody was lost.

**Not known:** how many frames would be possible, since his game holds itself at 60 here; missions with 30 guests; real guests, whose packets also go through the door's encryption
(the simulated ones come in without it); and his internet line, which needs some 5 Mbit/s of upload for 30.

## When the server stands still

Everything in the gate runs in one thread. While it reads tables from a slow disk (the first time after a start, or when games read from the same disk) it
answers nobody. On 2026-12-31 it stood still for about ten seconds in two runs, and both times the client hung up: it says nothing any more and stays on its
loading screen. The server closed those sessions 120 seconds later, which looked like the cause and was not. Tried with a server that was blocked on purpose
and a real game in Haven: after 3 and 8 seconds the client is still there, after 15 it is not. ([port.md](port.md), link keepalive, says about five.)

`gate.Heart` is a second thread. If the ticker has had no turn for 1.5 seconds, it sends every client the same keepalive (the last ack again) each half
second, until the ticker is back. It changes nothing in the sessions. The player still waits as long as the server needs. The numbers are **ours**.

It helps, and it does not cure: with it a real game survives 12 seconds (twice in Haven, once at the beginning of a mission; without it the game is gone),
but not 15. The first limit fits `connected_timeout` 10 in the client's settings. What the second one is, somewhere between 12 and 15 seconds, is open. The
cure would be a server that does not stand still: tables read before anybody needs them.

An open server does that now (`server/warm.py`): before the door opens it reads all files of `runtime/tables` and `runtime/levels` once, 210 MB, so that Windows has them at hand. In the
first two arrivals the server opens some 520 files of the one and 96 of the other, one after the other. Measured on 2026-12-31 with two real games through the door and everything on a hard
disk, the time of the first arrival (`Space.OnTeleportDone`, "SLOW CALL" in the log):

| | first arrival |
|---|---|
| right after a build, all tests and an offline run, without it | **15.3 s** (0.7 s of work), the guest lost the connection |
| tables, levels and the 22 GB of game packages thrown out of Windows' memory, without it | 2.0 s |
| the same, with it (reading took 6.5 s before the door opened) | 0.56 s |

The 15 s did not come back in the second run, so what else kept the disk busy then is not known. If Windows drops the files hours later, the first use of one can wait for the disk again;
for that there is still `gate.Heart`.

## Several groups at the same time

```
python -I tools/simgroups.py missions
python -I tools/simgroups.py world
```

Simulated players again, and the script moves them and does the damage. It asks whether anybody lands in the wrong group, or sees, hits or rewards somebody of
another one. On December 31, 2026 all of it was right:

- **missions**: two fireteams of six in the same raid (Eclipse Monolith), two of three in the same strike, six players in Haven. Nobody saw a stranger, some
  280 hits on the enemies of the other group did nothing, everybody got one reward, that of his own mission, and all fireteams were still there at home.
- **world**: 70 come into two Havens (60 and 10). Going to a friend in a full one does not work, the other way it does. 40 in the zone of a public event are in
  three copies (16, 16, 8). Two of them play it at different times and win; each of the 32 has a chest of his own, one of the other copy does not open, and the
  third copy gets nothing.
- The two raids once more with two real games, one in each group, among 18 simulated players: in each game only its own fireteam and enemies, both home with their
  reward, no error reports.

A fireteam whose members travel one after the other is split if the copy of the first one is full in between. What live did then is not known.

## What it does not say

- In the table they only stand in Haven and walk. `simgroups.py` has missions and a public event, but does not measure the load, and no matches.
- Loopback loses nothing and has no delay. Real connections do.
- Their characters are new. A player with thousands of artifacts has a much larger save (70 ms for each time it is written, before this change).
- The server is one process on one processor, whatever the PC has.

## Found by attacking it (2026-12-31, [attack.md](attack.md))

- Sessions stayed in memory for ever, 6.6 MB with each login. Now they end with the player.
- Who has left goes from memory only when Python cleans up, and with a lot in memory it does that rarely: after 85 s with 20 who came and went, 25 were still there, and a full clean-up (0.17 s) freed all but the one that the test itself was looking at. So memory goes up by a part of itself and down again. That is no leak. Until then `tools/simguests.py` itself held everybody it had ever seen: its first long run looked like a leak (41 sessions, then 343).
- A mission's next wave came for a player who had already left, and made an error in the log. Now the story ends with him (`Prologue.later`).
- The titles of the rankings were counted anew over all characters with every look and every login: 40 ms with 300 accounts. On an open server they are kept for 10 s.
- `DB.avatars()` completes each character once, not with every call (0.8 ms with 300).
- A call that takes longer than 50 ms says so in the log (`SLOW CALL`).
- A message into a full channel (`friends.Store.put`, measured by claude-2 with 300 accounts with 50 friends each): 0.44 ms with 40, 200 and 600 full channels, at worst 1.3 ms.
  Only the save grows with the file: 26 ms with 9.6 MB, 127 ms with 44 MB. With 131 MB it was 7.7 s in one series, which nobody has looked into; 20 players are far from it.
