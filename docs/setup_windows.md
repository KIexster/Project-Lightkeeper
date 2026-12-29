# Windows: step by step

You need your **own copy of Destiny: Rising**. This project has no game files, does not download them and cannot give them to you.
Please do not ask for them, and do not upload yours: it is NetEase's game, and your folder can hold your login.

> **Do this before 21 February 2027, 23:00 Pacific time.** That is when NetEase closes the servers. After that the game cannot download
> its files any more. New accounts have been off since 20 December 2026 and the game has been taken out of the stores, so this is for people who already have it.

## What you need

- Windows 10 or 11, 64 bit, and a graphics card with an up-to-date driver (the game uses Vulkan)
- About 30 GB of free space, on a disk of the computer. Not in OneDrive and not in *Program Files*. `C:\Lightkeeper` is a good place
- Destiny: Rising in **MuMu Player**, NetEase's own Android player for Windows, with everything downloaded. The version that this was made
  with is **1.3.61482375**

Python, Git or anything else is not needed: the release brings what it uses.

## 1. Let the game download everything

1. Start Destiny: Rising in MuMu and log in.
2. Let it finish all its downloads. In the game's settings, also download the optional packs you want to keep (voices, languages, skins).
3. **Never press "Repair Game"**: it deletes the files.
4. Close MuMu completely.

## 2. Get Lightkeeper

1. On the [releases page](../../../releases), download `Project-Lightkeeper-…-windows-x64.zip`.
2. Extract all of it to its own folder, such as `C:\Lightkeeper`.

Windows may say that it does not know the program, because it is not signed: *More info*, then *Run anyway*. Only do that with the file
from this page. Its SHA-256 is next to it, and `Get-FileHash FILE.zip` in PowerShell shows that of yours.

## 3. Copy your game

Double-click **`Copy game from MuMu.bat`**. It looks for MuMu, reads your copy of the game from it (about 20 GB) and puts it in the folder `dump`.
MuMu is only read, never changed. Your login is left out.

Not in MuMu? Open `lightkeeper.exe` instead. It asks for the **APK** and for the folder **`Android\data\com.netease.g108na`**. The APK must
have the x86_64 part, which the ones of Android players for PCs have and those of phones often lack.

## 4. Prepare, once

Open **`lightkeeper.exe`** and press **Prepare**. The game starts twice by itself, and the program reads from it who stands where and what things
cost. That takes about ten minutes. Leave its window alone until it is done.

## 5. Play

Press **Play**. From now on that is all, and it works without the internet.

- **F1** or **Insert** opens the mod menu: fly, teleport, field of view, a free store and more. See [`mod_menu.md`](mod_menu.md).
- The pages **Graphics** and **Settings** of the launcher have the resolution, upscaling and the controls. **Saves** makes backups.
- For your phone, go on with [`setup_android.md`](setup_android.md).

## If something goes wrong

| What you see | What to do |
|---|---|
| Something is missing | The launcher lists it. Do step 3 again: it copies only what is new |
| "Failed to acquire server info" | The copy was updated and an old index is in the way. Move the files `runtime\external\files\LocalData\Patch\*.mpkinfo` somewhere else |
| Haven is empty, no first mission | Prepare did not finish. **Settings** in the launcher does it again |
| The game closes by itself | Update the graphics driver. On AMD cards, [`driver_guard.md`](driver_guard.md) says what is done about its known fault |
| It is slow on a big map | Mod menu, page *Move*: switch off *Whole map always loaded* |

The logs are `runtime\launcher.log`, `runtime\drloader.log` and `runtime\server.log`. You can show them to somebody who helps you.
**Never share** the folder `dump`, the folder `runtime\server_pki` or a whole `runtime` folder.
