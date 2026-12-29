# The mod menu

For playing alone, against the server on your own computer or phone.

**Windows:** F1 or Insert opens and closes it. Use the mouse, or Tab, the arrows and Enter. **Android:** the button with the gold star.

| Page | What is there |
|---|---|
| Move | Fly, noclip, sword skating, no *Turn Back* areas, the whole map always loaded, your position |
| View | Your size, field of view, speed of the world |
| Cheats | God mode, infinite ammo, a free store ([`store.md`](store.md)), swords |
| Teleport | Saved spots, the next goal of a mission, the places of the map you are on |
| Places | All maps, with a search |
| Activities | Missions, strikes, raids and the rest, with a search |

While it is closed (Windows): **F2** fly, **F3** noclip, **F4** God mode, **F5** save this spot, **F6** go to the last saved spot, **F7** slow motion,
**F8** own field of view, **F9** everything back to normal. Flying: WASD, Space up, Ctrl down, Shift faster.

Trips, activities and swords do not work in the first story mission. Finish it, or press *Skip the first mission* on the page Teleport. Saved spots, the
sliders, the whole map and the free store stay after a restart (`runtime/mod_menu.json`). Everything else is off again.

## How it works

- `server/mods.py` has the pages, as lines of text, and does what the server can do: trips, activities, damage, ammo, items.
- `server/client/mods.py` is the half inside the client: flight, camera, clock, borders, the map, the prices of the store. The server sends it when the player is in a place. The client
  does not compile text, so `py -3.11 tools/clientmods.py` makes `mods.json` of it, and `server/clientcode.py` changes that into the game's own numbers for the instructions
  with `runtime/opmap.json`, which the player's own copy of the game gives. Nothing of the game is changed on the disk.
- `loader/src/menu.c` draws it on Windows (a layered window over that of the game), and `Overlay.java` and `MenuView.java` on Android. Both ask `GET http://drloader.local/mods`.

### The whole map

The client leaves out what cannot be seen from where a player may be, and every part of the map whose box he is not in. Out of bounds the ground is gone, then.
With the switch on, all parts are asked for one after the other and kept, except those that belong to quests, events, weather or the steps of a mission.

On Windows it stops while less than 3 GB of memory are free. On a phone that is often so from the start. There it goes on until 800 MB are left; then it keeps the
nearest parts and changes them as the player moves, and below 500 MB it lets the farthest go (`fit` in `client/mods.py`). `tools/test_map.py` tries both with a made-up map.
