# The wardrobe and the emotes

The pages of a character for his looks. `server/wardrobe.py`, tested by `tools/test_wardrobe.py`. **Not tried in the game yet.**

Read from the scripts of the client (`DressComponent`, `EmoteComponent`, `ExteriorUitls`; `UConst.DressSlot` has the slots).

| Property | What |
|---|---|
| `Role_roleData[role].dresses` | {slot: item}: `roleDress`, `ghost`, `vehicle`, `reliquary`, `teleportEffect`, `helmet` |
| `… .dressSuit1` to `dressSuit4`, `dressSuitIndex` | his saved outfits, and the one that he wears; -1: none |
| `… .roleEmoteSlots`, `roleSettleEmoteSlots`, `roleBadgeEmoteSlots`, `roleBubbleEmoteSlots` | {place: item}: emotes, those after an activity, badges, and those of the chat. The client has its own for an empty place |
| `Dress_dressData` | what one sees now: {slot: item} |

| Call | Answer |
|---|---|
| `Dress.ChangeMultiPartsDress(role, {slot: item})`: a whole set | `Dress.OnEquipMultPartsSuccess(role)`; until then the screen is locked |
| `DressSuit.SwitchSuit(role, number)`: a saved outfit | `Dress.OnSwitchSchemeSuccess(role, number)`; the same |
| `Vehicle.PutOnRoleVehicle(item, role, everybody)` | `Vehicle.OnRoleVehicleChanged(item, role)` (`docs/sparrow.md`) |
| `Dress.ChangeDressRedDotState(item)`, `Dress.ChangeDressSuitRedDotState(suit)`: he has looked at it | the sets of bits `dressItemRedDotState` (by `bitSetIndex`) and `dressSuitRedDotState` |

## One thing at a time

From `CharacterExteriorMainNewUI` and `CharacterExteriorEmoteUI`. The screen is locked until the answer comes, so there is always one.

| Call | Answer |
|---|---|
| `Dress.PutOnRoleDress(item, role)`, `Dress.PutOffRoleDress(role)` | `Dress.OnChangeRoleDressResult(item, role)` |
| `Ghost.SetRoleGhost(item, role, everybody)` | `Ghost.OnRoleGhostChanged(item, role)` |
| `Reliquary.ChangeSkin(role, item)` | `Dress.OnReliquarySkinChange(item, role)` |
| `Dress.BindTeleportEffect(role, item, everybody)`, `Dress.UnbindTeleportEffect(role, everybody)` | `Dress.OnRoleTeleportEffectChanged(item, role)` |
| `Dress.PutOnHelmet(item, role, everybody)`, `Dress.PutOffHelmet(role, everybody)` | `Dress.OnChangeHelmetResult(item, role)` |
| `DressSuit.ChangeSuit(role, number, …)`: he saves what he wears | `Dress.OnSaveSchemeSuccess(role, number)` |
| `Emote.ChangeEmoteSlot`, `ChangeSettleEmoteSlot`, `ChangeBadgeSlotEmote`, `ChangeBubbleSlotEmote` `(role, place, emote)` | `Emote.OnChange…SlotResult(role, place, emote)` |
| `Emote.Apply…ToAllRole(role)` | `Emote.OnApply…ToAllRoleResult(role)` |

## What is ours

- What a character cannot wear, or the player does not have, is left out. An emote only has to be one of its kind: we do not know which ones everybody
  has from the beginning.
- When he changes something by himself, or a saved outfit does not fit as a whole, he wears none of his outfits any more.
- Emotes for all characters: they get the same ones in the same places, and lose their own in the others.

## Not there yet

- Colours (`Dress.SaveChromatic` and others), stickers, plumes of the Sparrow, looks of weapons, and the emotes that one makes oneself (`AIEmote`).
- The greeting (`defaultSayHiEmote`), and names for the outfits.
