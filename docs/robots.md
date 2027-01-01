# Robots that play whole courses

`tools/robots.py` lets simulated players play missions, strikes and raids from the first step to the last, against the real server code: the sessions have
logged in, the ticker of the gate is the real one, and only the clock is simulated, so waiting costs nothing. There is no game and no network, and nothing is saved.

```
python -I tools/robots.py                       one minute, seed 1
python -I tools/robots.py --seed 7 --part 0/20  one of twenty parts of all courses, about a minute each; each takes 0.7 GB of memory, so four side by side at most
python -I tools/robots.py --only 1050101 --steps --tail
```

On one day the same seed is the same run. The exit code is 1 if the server had an error. Good for before a release: another seed each time, all parts.

**What a robot does.** It goes where the step wants it, sees the films and conversations to their end, uses things, shoots with two chance weapons with chance
perks and casts the abilities of its character (all 23), through the same messages as the client. It dies and gets up again. In groups of two and three somebody
comes late, leaves by the door, or loses the connection and mostly comes back.

**What it cannot see:** what the game looks like, whether a number is right, whether one gets somewhere on foot (it jumps from place to place). Its hits are helped
along, so it says nothing about how hard a fight is. It plays the raids by their own rules: Chalice, runes, totems, relic swords with the clash, the song, the weak spots of Issakis, and the gun of the train.
Where nothing goes on for 90 seconds it skips the step; `--steps` lists these places. Not in it: player fights, Front Lines and the games with rules of their own (Shifting Gates, hunts
and others), which have their own tests.

## The Front Lines

`tools/robots_front.py` does the same for the 36 small fights of the Front Lines, a minute for about 1,100 fights. One to four players come late, leave in the
middle, go far away and come back, die, hold the places, destroy crystals and beacons, use the terminals, get into lasers, shoot mines, carry batteries to a barrier, throw bombs at generators and take Scorch Cannons. It looks at two things: whether whoever is left can always win in the
end, and whether the screen of each shows what the server knows (what is left to destroy, which lasers are on, which mines are there, where the battery is and who has it, whether the barrier is shut, whether a Captain who flees keeps his health, who holds the place, one task at most, nothing that stays when the
fight is over). Tried with faults put in on purpose, one of them that of #741 (somebody who comes late gets an empty list of those who hold the place): it found all four, and three more with terminals and lasers.
It cannot see what the client makes of it. The bosses of the Front Lines are not in it.

## What it has found (2026-12-31)

About 1,900 courses in all. With simple hits there was no error. With real weapons there were three, all repaired and in `tools/test_robots.py`:

| Where | What happened |
|---|---|
| every weapon that one picks up in a mission (cannons, turrets; since cf654194) | each shot was an error on the server before the bullet was counted: it never ran empty, and the mission did not learn of the shot |
| the Goliath tank of M7, both stages | `MonsterWeakSpotData` has no `activeBoneList` for `GoliathFrontGunM7`: each hit at anything but a weak spot was lost and did no damage |
| Crota's End, the altar with the runes | who left while the runes were lit did not get home: the server stopped in the middle of the way |

Checked the other way round: on the version before be4178a9 it finds an error when somebody leaves (`max()` of nothing) that was repaired since.
