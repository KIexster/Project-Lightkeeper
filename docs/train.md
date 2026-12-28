# The operation on the train (210901)

Level script `GauntletPrimary_Dream_train`. The server runs it as a list of fights (`missions.plan`). This is what is known of the last part, for
whoever builds it. Nothing of it is in the server yet. We found no recording or guide.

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

## Not solved: the hit
The client should send `OnHitGP2SpaceShip` for the cannon when its bullet (597) touches a ship that is open. It never came: not with shots at a heater, nor
from the second cannon (18 shots, half of them too low), nor from the third at the ship at D (9 shots), and there was no script error. From the code of
`GPChargeCannonEntity` and `GP2SpaceShip`:
- The bullet leaves along the barrel (bone `b_fire`), at the height of the point that the player aims at. It was never seen in a picture, so it is
  not certain that there is one. Look at that first.
- `s5718` gets two boxes to be hit, at the bones `b_r_doorupper` and `b_r_fan_root`, so perhaps only these count. They were not aimed at.
- `OnHitGP2SpaceShip` needs `carryOwnerID` and `startFireCarryOwnerID` to be the player.

## Not tried
- Form `10048` for a carried shell, and what the loader sends (`Interact.OnInteractEnd`, probably).
- Buff `3400`, by its name the screen effect of the heat.
