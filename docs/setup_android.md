# Android: step by step

The app runs **your own** copy of the game on the phone itself, against a server on the same phone. No root, no computer while you play, no internet.
It has no game files in it. This is a first test version: it was made on a Pixel 10, and other phones have not been tried.

## What you need

- A phone with a 64-bit ARM processor and **Android 11 or newer**, with about **23 GB** of free space
- The Windows version, set up and prepared: [`setup_windows.md`](setup_windows.md), steps 1 to 4. The phone gets its files from there
- A USB cable

## 1. Make the folder for the phone

In the Lightkeeper folder on the PC, double-click **`Make phone folder.bat`**. It makes `phone\Lightkeeper` with your game's files. That takes almost no extra space
on the PC. **Keep this folder to yourself**: it holds your copy of the game.

If it says that your copy has *no part for phones (arm64)*: some installs of the game only hold the part for PCs, and there is no way around that yet.

## 2. Copy it to the phone

1. Connect the phone by USB, and choose **File transfer** on it.
2. Copy the whole folder `Lightkeeper` to the phone's **internal storage**, next to folders like `Download`. It is about 20 GB, so it takes a while.

## 3. Install the app

1. On the phone, open the [releases page](../../../releases) and download **`Lightkeeper.apk`**.
2. Open it. Android asks whether the browser may install apps: allow it, then install.
3. Open **Lightkeeper** and allow what it asks for: it needs to read the folder that you copied. It checks the files and says if one is missing.
4. Press the button to play. The first start takes longer than the later ones.

Your save starts as a copy of the one on the PC. After that they are separate.

## Playing

- **Mods** in the app: what is on when the game starts, such as the free store, God mode or your own field of view.
- **Settings** in the app: more graphics settings than the game has. Start with *Quality level*: the game takes every phone for a weak one, so *Auto* is the lowest. *Medium* is
  a good first try, then go up a step at a time. *Show frames per second* tells how well it runs. The menu in the game has the same page, *Graphics*, so you can see the difference at once.
- The button with the **gold star** opens the mod menu. Drag it to put it somewhere else. See [`mod_menu.md`](mod_menu.md).
- *Whole map always loaded* is off at first. It loads as much as fits into the phone's memory, and the page *Move* shows how much that is.

## If something goes wrong

- **A file is missing or too small:** the copy was interrupted. Copy that file again.
- **The game closes by itself:** open the app again and press **Send the log**. Close other big apps first, switch off *Whole map always loaded*, and press
  *All graphics back to Auto* at the end of **Settings**. That works without starting the game.
- **A new version does not install over the old one:** it was signed with another key. The app of the releases page always has the same key; one
  that you have built yourself has your own. Removing the app deletes its save.

How the app works, and how to build it: [`../android/README.md`](../android/README.md).
