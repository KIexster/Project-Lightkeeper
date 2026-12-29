# Graphics settings on Android

For the Android app only. The page **Settings** of the app and the page **Graphics** of the menu in the game are the same list, `android/app/server/settings.json`.
Everything is on *Auto* at first: then nothing is changed.

## Why there is more to choose than in the game

The client asks for the phone's memory (`getTotalMemory`) and takes the number for kilobytes, but it is in megabytes. So every phone has "less than 2 GB" for it
(`Config.IsMemoryBound2G`), and `RenderOption.GetDefaultDeviceLevel` puts it on the lowest class, D0. A Pixel 10 is B1 in the game's own list. On D0 the
world is drawn with 540 lines, without shadows of the sun and with coarse shading.

*Quality level* gives the client another class (`RenderOption.dDeviceLevel`, `GameConfig.SetDeviceLevel`). A class has four presets of `RenderOptionData`, and the choice in the
game's own settings picks one of them, as always:

| In the app | Class | Its presets, from the lowest to the highest choice in the game |
|---|---|---|
| Auto | D0 | 3009, 3009, 3008, 3007 |
| Low | C0 | 3009, 3008, 3007, 3006 |
| Medium | B1 | 3007, 3006, 3005, 3004 |
| High | A0 | 3006, 3005, 3004, 3003 |
| Very high | S1 | 3004, 3003, 3002, 3001 |
| Highest | S3 | 3002, 3001, 3000, 3000 |

## The other settings

Each choice is a set of the engine's render options, set with `MRender.SetRenderOptionByTag` (priority 40, tag 252) and taken back with `ResetRenderOptionByTag`. That is above the
presets and the game's settings (0 to 25) and below what photo mode, films and abilities set for a while (50 to 100), so those still work. The values are those of the presets or of the
game's settings for PC players. Only *Ultra* for the shadows (a shadow map of 2048) is not from the game.

- *Resolution* is `ScreenScale`, made even by the client's own `CheckScreenSizeOdd`. The menu in the game shows the size that comes out.
- *Frame rate* is `GameConfig.debugFPS`. From 120 on the client draws at most 640 lines on a phone, unless a resolution is chosen here.
- *Sharper upscaling* is the engine's SGSR (`upscaling.md`). It does nothing at 100%.
- The number of frames per second counts `vkQueuePresentKHR` (`android/app/native/vk_bc.c`).

## Files

| | |
|---|---|
| `runtime/graphics.json`, `runtime/mod_menu.json` (in the app's own folder) | what is chosen. The app writes them (`Pages.java`), and the server when something is changed in the game (`pages.py`) |
| `android/app/server/graphics.py` | the half inside the client. After a change: `py -3.11 android/app/server/client.py` |
| `/sdcard/lightkeeper_graphics.json`, `.log` | the size and level now, and errors. Both are in *Send the log* |

## Checked

2026-12-29, with the real client on the stand-in for a phone (`android/README.md`), taken for a Pixel 10: all 84 choices arrive in the engine, and *Auto* gives all 683 options
the values that they had before. That driver draws nothing, so **how each choice looks, and what it costs on a real phone, has not been seen yet**. `android/app/server/test_pages.py`
checks the list and the files.
