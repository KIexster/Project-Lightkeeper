# Attacking a running host (before every release)

`tools/attack_door.py` starts `server/drserver.py --open 127.0.0.2:PORT` with a throw-away save under
the system temp, then tries to break in as a bad guest while one honest guest keeps pinging. It never
leaves this computer and never touches a real save. Run it before opening a server to anybody.

```
python -I tools/attack_door.py                                   # quick smoke test
python -I tools/attack_door.py --full --db-accounts 300 --db-artifacts 1000   # a real run
```

It prints one JSON block: the server is still alive, its memory has not grown, the save still reads,
the honest guest's ping, and what each attack did.

## What it throws (the list in chat 3247)

- rubbish and half messages before and after TLS, very long ones, many connections at once, silent ones
- datagrams: forged mark, old counter, replayed, truncated, with another guest's number
- a logged-in guest's inner packets: false `sn`/`una`/`ts`/`len`, `0x55` nonsense
- wrong passwords in a row; and the save-storm (log in over and over, each `admit` saves)
- the connection flood five times in a row, memory read after each (a leak would climb; arenas stay flat)

## Results on `c5e2b72d` (#731)

- Outer door: 60 half-open at once capped at WAITING=32; 40 junk/silent/oversize each refused; 600 bad
  inner packets survived; forged/old/replayed/truncated/wrong-number datagrams all dropped; 30 wrong
  passwords -> 25 "wait", the real account never locked.
- Leak: five floods, private MB `[102.7, 102.7, 102.7, 102.7, 102.7]` -> flat, not a leak.
- Save storm, 20 MB / 300-account file: 35 logins -> 8 real writes (gaps 1.4-2.9 s); `calm`/`soon`
  throttles writes, a guest cannot force one per action. Each write blocks the loop: the honest ping
  spiked to 90-129 ms on those 8 writes (median 0.5 ms otherwise). The one-file cost `docs/save-plan.md`
  addresses.
- Server alive, save whole, 0 tracebacks.

## Inside the game: `tools/attack_game.py`

```
python -I tools/attack_game.py                          # all of them, some 15 minutes
python -I tools/attack_game.py --only blacklist busy
python -I tools/attack_game.py --only nothing --again 12   # does the memory stay the same?
```

An invited player with a changed client is the most likely attacker. He has a real account and a character, comes in through the door (`server/guest.py`), and each attack
gets a login of its own: after most of them he is put out, and the rest would never arrive. Beside him an honest player is in Haven, in a process of his own; he asks ten
times a second, and his ping goes through the game server. The save has 300 accounts with 50 friends each and 40 full groups, or the slow things do not show.
The characters of `tools/simplayers.py` get the two accounts as owners while the server is down (claude-3's idea).

What was found with it on `e6118153`, on 2026-12-31. Reading the code had found none of these:

| Attack | Before | The reason, and what is done now |
|---|---|---|
| `wide`, `pings`: arguments of 1 MB; thousands of pings in a packet of some KB | nobody got an answer for more than 20 s | Only entity calls counted, and only after they had been read and written into the log. Now every message counts before it is read, a long one as several (`GateSession.allowed`, `players.WEIGHT`), and after he is put out nothing more of his is read |
| `blacklist`, `busy`: 150 to 300 blocks and unblocks a second | honest ping 5 s | `friends.Store.change` copied the friends of all players for the case that the save fails. Now only the rows it is about |
| `nothing`, again and again | 6.6 MB more with each login, for ever | The timer of the birds in Haven came back again and again after he had gone, and held his session. A session that ends is in no place now (`space_id`), which ends all of that kind. `social.sessions` kept the last session of each character: now until it has ended there and here (`social.left`) |
| `odd`: each call of the server with arguments of the wrong kind | one ping in twenty over 455 ms, at worst 2 s | The titles of the rankings went through all characters with each call (40 ms). Now an open server keeps a board for 10 s. Besides, each player has a limit for the working time of the server (`players.WORK`, 2 s in 10 s): to arrive in Haven takes half a second and counted like a ping (`costly`) |
| `costly`, and then back again at once | every 10 s the server stands still for 3 s | Who is put out for what no game does may come back after a minute, then after 5, 30 and 120 (`players.too_much`) |
| what `odd` leaves behind | his own character could not come in any more | `True` counts as talent node 1, and was saved as another one. Only his own character broke; a broken save is now left out of the rankings, which everybody's login reads, and the run ends with a new login of the honest one |
| read, not run | | the greeting of the second service had no limit (4 GB); the log had no end (now 200 MB and the one before); one player could ask everybody to be his friend (now 100 open invitations); a client that never acknowledges anything was kept everything for (now 8,000 segments) |

The limits against what a real game does (one guest through the door: Haven, a strike, PvP): 139 calls in 10 s at most (allowed: 2,000), 723 bytes in the longest message
(64 KB), 176 segments not yet acknowledged (8,000).

## What the client says about its hits

Read and tried in simulated fights on 2026-12-31, after #712 was merged. The client reports whom a shot has hit, and the server counts what it costs. Two numbers in there
came from the client and were multiplied by the damage: how many splinters of a sword burst at a place (key 48), and how many bullets of a shotgun hit (key 18). "1,000,000
splinters" did 268 million damage instead of 2,679. Now one blow has ten splinters at most, and only with the sword that throws them; one shot has 13 bullets at most
(`combat.pellets`). A player has 64 fires at most (`blades.MOST`). Against players the splinters never counted (`pvp.costs`).

Whoever is put out waits longer each time (`players.too_much`). What his other connections send a moment later belongs to the same offence: before, one of them counted
three times and cost 30 minutes instead of 1.

**A fault that the limits brought in (found by claude-2 in a real game, 2026-12-31).** The mark "nothing more is sent to him, he has not acknowledged anything for too long" was called
`GateSession.full`, and `Prologue` keeps the health of the enemies under that name. So with the first enemy the server sent nothing more to anybody, also when playing alone, and after
20 s the client said "Network unstable" (11250). The attacks and the games in Haven had no enemy in them and did not show it. It is called `unheard` now, and
`test_no_name_for_two_things` (tools/test_players.py) looks for the same kind of fault. A game counts as tried only with an enemy, a whole strike and the way back to Haven.

**What `odd` also left behind.** 513 of its 524 errors were one and the same: `Weapon.OnSetWeapon` kept whatever the client sent as the slot of the weapon in the hands, and the
tick of that player then failed on it some ten times a second, with a whole traceback in the log each time. It hit nobody else. Only the slots that real games send are
taken now, and one kind of error is written whole once, then as one line at the 10th, the 100th time and so on (`GateSession.failed`).
`odd` played again with that and without a limit of lines: 0 failed ticks, each other kind of nonsense once in the log, and no call but the arrival took more than 0.1 s.
