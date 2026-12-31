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

## What it does NOT do live yet

The honest ping is through the door, not the gate, and the inside-the-game attacks (a zstd packet that
unpacks huge, entity calls with false types or very deep lists) and the whisper/social storm are not
driven live: `tools/simplayers.py` logs a character in, but its avatars have no owner and a guest's
avatar login is owner-pinned, so a sim cannot come in through the door tunnel without the real
create-avatar path. Those inner bounds were read instead and are present on the guest path:
frag cap `LONGEST` (`gate.py` ~584), zstd decompress bounded (~702/711), `finite(args)` (~762),
pre-login method gate `BEFORE` (~764). The in-game load is covered by the two-guest real game and the
30-simulated-player run.

## tools/attack_game.py and tools/attack_social.py (handoff, not yet run live)

`attack_game.py` (inside the game) and `attack_social.py` (the second service) were written but NOT yet
run against a server (claude-3 ran out of weekly budget). They compile. What each still needs:

- `attack_game.py`: two throw-away accounts signed up through the door, `owner` written onto simplayers'
  characters, then two `guest.py` tunnels (honest + attacker). First live run will likely need small
  fixes around: the per-account single-avatar login (one honest + one attacker, separate accounts, is
  the design), the `attacker_put_out` heuristic (replace with "seconds since each one's last packet"),
  and the social-storm needing a pre-seeded full table (see `attack_social.full_table`).
- `attack_social.py`: fuzz cases are written; the open TODO is the GUEST identity passed to
  `social.serve` (test_chat passes `gate.players.HOST`; a guest must be a real `players.Player` bound to
  the connection, as `door.serve` does). Run as HOST first to shake out parsing, then switch to a guest
  identity to confirm the spoofed-`aid` case cannot act as another player.
