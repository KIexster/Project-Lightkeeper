# The operation "Thundering Rails" on the train (210901)

Level script `GauntletPrimary_Dream_train`. The server runs it as a list of fights (`missions.plan`) with a course of its own (`server/train.py`).
Until 2027-01-01 these notes said that there is no recording. There is a video of the whole run, with chapters:
https://www.youtube.com/watch?v=WiX-lpDrxtE (only its description, its preview pictures, 4.7 seconds apart, and the captions in them were used).

What live does there, and so do we:
- **Heatwaves** on both stretches in the open ("when a heatwave appears, you hide and wait for it to pass before continuing on"), about every 14 seconds,
  and on the deck in the last part, from the three heaters in front, about every 19 seconds (`server/heat.py`). Who is not behind cover is burnt. The
  level script has 22 safe areas (`MovingFireEntity`, buff 2489 "immune to burning"); buff 3400 is what one sees.
- **The commander** goes to his warship with 49 % of his health, and is back with the same 49 %.
- **The warship** has a health bar ("Cabal Warship"). It goes down in three steps, to 27 %, 8 % and 0. "To damage the ship, we kill the mini-bosses
  inside to get cannonballs, load them into the cannons": one carries a ball (form 10048, at 0.3 of the pace) to the loader, and the gun fires (`guns.Shells`).
- The objectives are those of the game.

Ours: that the three steps of the bar are three hits, what a wave costs (60 twice a second for 4 seconds), that a safe place is 4 metres wide, that only the
third gun works, who brings the balls (the two Centurions that the list of the dungeon has for the last part), two at a time for a team, that the ball
stays in the gun until the ship is hit, that a ball drops when its bearer has been silent for 10 seconds, and that it goes on without the ship after 15 minutes.

**Not tried in a game yet.** To look at first: whether the bar of the ship is there and the client says no error (a `Destructible` has never had one here),
whether one sees the ball in his hands and the button "Insert", whether the doors to the front carriage (z 664 to 707) are open, whether the heat is seen,
and whether the cover of the level script is where one would hide. Not done: the areas that explode (`ExplodeArea`), the jump part with its platforms and belts.

## Who and what is there
- The boss (`GP_Train_Cabal_Centurion_BFG_Boss`) twice: "phase 1" and "phase 2". Between them, by the names of the groups, a ship crashes: there are
  reinforcements "before the crash" and "after the crash".
- Three cannons (`GPChargeCannonEntity`), a loader beside each (`InteractSubmitorEntity`), and eight shells in one place (`InteractWeaponEntity`,
  prefab `CabalPEBall`).
- A ship (`GP2SpaceShip`, model `s5718`), three heaters above the deck (the same type, model `s5719`), twelve areas that explode (`ExplodeArea`),
  and walls of fire with safe places.

## Seen in the game, with debug commands
- **A seat at a cannon**: `strikes.arm` with the form `10047`, `entityType` `GPChargeCannonEntity`, `loaded=True`, and one bullet. The player holds the
  wheel, turns with the cannon and has its camera. Without a bullet the skill cannot be used. Only `Interact_carryOwnerID` gives the seat, but no weapon.
- The cannon turns 30 degrees to each side of its own direction (`MIN_YAW`, `MAX_YAW`). All three point over the side of the train, so the heaters
  are no targets. While somebody sits there the client sends `UpdateTargetPos` (in the log `#743812203`) with a point 100 m away.
- **Fire** is skill `2590`. It calls `GPCannonBuffRealFire` of the cannon in the client itself. It is no RPC: called from the server it is a script error.
- **The ship flies** by `Status_state`: `PLACE_HOLDER_2` to `_5` (n * 2^44) are its places A to D, plus `Openning` (80), which opens it. At C and D
  it is beside the train. D is in reach of the third cannon (`tCD2c...`).

## The hit
The client says `OnHitGP2SpaceShip` for the cannon, with the ship as argument, when a shell touches a ship that is there and open. For a long time
it never came, because the ship was open (80), but its status had neither SHOW nor ACTIVE. `Status_state` is made of sections of four bits, and each
is a state of its own, so the values are added:
- the ship: `5 * 2^44` (place D) `+ 80` (Openning) `+ 256` (SHOW) `+ 2` (ACTIVE); the cannon: `256 + 2`.
- From the third cannon the ship is hit with aims from about (112, 8, 703) to (-37, 22, 719). With an aim at (127, 8, 666) or farther back the shell
  misses, and the client says nothing. (Which of SHOW and ACTIVE it needs was not tried.)
- Firing does not take the bullet, so one in the magazine is enough.

## Not tried
- Form `10048` for a carried shell, and what the loader sends (`Interact.OnInteractEnd`, probably): both are in use since 2027-01-01.
