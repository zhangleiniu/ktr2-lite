# Roadmap

Updated December 27, 2026. Results are from one device and measured unless marked otherwise.
Usage of the tools is in [DEVELOPMENT.md](DEVELOPMENT.md), findings are in [NOTES.md](NOTES.md), open problems in
[KNOWN-ISSUES.md](KNOWN-ISSUES.md), and the rules are in [CLAUDE.md](../CLAUDE.md).

## Goal

A clean, light handheld Linux in the style of ROCKNIX, without SteamOS or Steam, that starts
in about 30 seconds. ROCKNIX itself does not support MediaTek chips, and upstream states that
the mainline kernel lacks display, GPU, Wi-Fi and charging drivers for the MT6878. So the kernel,
drivers and system services of KTR2-Q10-Steam-Linux stay, and ES-DE and RetroArch replace Steam.

## Current state

- **One system without Steam** is installed on the test device since December 27, written from the
  running system with `ktr2.py flash-userdata`, without Windows. It takes 1.6 GB instead of 4.3 GB for
  the two roots before, and 220 GB are free for games. The bootloader and kernel are
  still those of base release 2026-12-06; `init_boot_a` has our faster `init`.
- **Start-up:** about 7.4 s from kernel start to ES-DE since the faster `init_boot_a` (December 27, four
  restarts), 17.1 s before it in the same measurement, and 82 s to a usable Steam screen originally. The
  bootloader adds an estimated 10 s. Wi-Fi is ready at 13 s.
- **Graphics:** OpenGL 4.6 through Zink on PanVK. Homebrew for NES, SNES, GBA, PlayStation, PSP,
  Dreamcast and Nintendo 64 shows a picture. SNES, PSP and Dreamcast hold about 59.5 fps.
- **Build:** `build-lite-root.sh` and `build-image.sh` make the system and the image from the base
  image and locked downloads. Repeated builds of the root are identical. 497 packages.
- **Tools:** `tools/device/ktr2.py` replaces the PowerShell scripts. See DEVELOPMENT.md for what
  has been run on the device.
- **Settings:** the last entry in ES-DE's system list, one step left of the first, opens
  `ktr2-settings` for Wi-Fi, brightness and volume. Tested with injected gamepad events: a wrong and
  a right password, disconnecting and reconnecting, and all three settings after a reboot. ES-DE's
  launch screen takes 2.7 s, the program itself 0.5 s.
- **Sound is no longer muted:** the system volume is 40 % and RetroArch's mute is off.

- **Commercial games** (December 27, measured with RetroArch's counter, menus and intros rather than
  long play): PlayStation, GBA and PSP show a correct picture at 58 to 60 fps, with single readings
  of 55 to 56 while a PSP game loads.
- **ES-DE only starts the first emulator it knows for a system.** For PlayStation, NES and 17 others
  that core is not installed, so games did not start from the menu. `tools/build/es_systems.py` now
  writes entries with installed cores. Installed on the device; Symphony of the Night starts from the
  menu and returns to it.
- **"Close Content" returns to ES-DE** (December 27) instead of stopping in RetroArch's menu:
  `quit_on_close_content = "2"`. Tested on the device with a PlayStation game started from ES-DE.
- **Put games directly in the system's folder:** ES-DE shows a folder per game as a folder.

- **GameCube, Wii and PlayStation 2** (December 27): the `dolphin` and `armsx2` cores are installed and
  in the build. Measured at native resolution: The Wind Waker holds its 30 fps through menus and
  intro; Metroid Prime mostly reaches 32 to 47 of 60 fps in its title and menu, once 21; Genji reaches 49 to 60 of
  60 fps in a cutscene drawn by the game, 33 to 60 elsewhere. No play sections were measured, and
  no Wii game was run: the one tried was a truncated file.
  `pcee2` gave 40 to 45 fps in the same Genji cutscene, so it is not installed. Holding the big cores
  at 2.5 GHz did not help Metroid Prime.

- **Controls** (December 27): shortcuts use a button of their own, Fn, instead of Select. GameCube, GBA, Game Boy
  and NES buttons are as printed, and PlayStation games see a DualShock. See [CONTROLS.md](CONTROLS.md).
  `ktr2-inputd` no longer types Steam's Ctrl+1 and Ctrl+2. Tested with injected events: the shortcuts in mGBA,
  leaving a game or `ktr2-settings`, A and B on GBA, A on GameCube, and the left stick on PlayStation. On Game Boy
  and NES only the loading of the remap file was checked. The owner then tried the layout by hand, with a cold start without
  USB and suspend, and reported no faults (December 27).

- **The image in `out/image/`** was built on December 27 with everything above and the fixes of step 3a. It
  has not been flashed; the device has the same changes, installed one by one. It lacks the later
  changes to sleep (sound after waking, pausing emulators) and to the controls; build it again before flashing.
- **Sound and suspend work,** reported by the owner on December 27. Battery drain in suspend has not been
  measured.

- **Package updates and timed saves** (December 27), in the trial root on the device, not in an image: the build now
  installs all Ubuntu updates of its snapshot (Mesa 24.0.5 to 25.2.8 among them) and leaves out the Vulkan drivers of other GPUs.
  RetroArch writes in-game saves every 30 s instead of only when a game ends; a new save of Golden Sun was on the storage before leaving
  the game. PlayStation, PSP and GBA ran at 59.6 fps and The Wind Waker at 29.6 of 30, in menus and intros. The
  owner then tried a cold start without USB, the controls, sound and suspend, and reported no faults.
- **Chinese and English game names** (December 27): `tools/on-device/game-names.sh` writes them into ES-DE's game lists, sorted by
  the English name. All 30 games on the device matched; the names stayed after starting and leaving a GBA game. Run it again
  after adding games. The table of names states no licence, so it is downloaded and not in the image.
- **Scope, decided by the owner on December 27:** emulation of classic consoles only. No game streaming; PortMaster and
  syncing saves have a low priority.

## Next steps

1. [x] Repeatable build of the lite root in an ARM64 Ubuntu 24.04 container.
2. [x] Python instead of PowerShell.
3. [x] The faster `init_boot_a` is installed. Modules, sound card, Wi-Fi and picture are the
   same as before. To go back: `lite/init-boot-<time>/flash.sh current` on the device, or fastboot with
   the released image in `downloads/base/`. The owner's cold start showed two
   faults that the restarts over USB had missed; see step 3a.
   - [x] 3a. Both faults are fixed (`ktr2-stick-guard`, and skipped devices in `ktr2-rcS`), and suspend works
     with the fixes and the faster `init` (December 27). Through `ktr2-powerbuttond`, over USB with an RTC
     alarm: 6 of 6 cycles woke with the skipping, 3 of 3 without it, at the same depth. The owner then
     confirmed a cold start without USB, the controls in the first minute, and suspend in a game on
     battery: 349 s without a wake-up in between. In that start the two late modules loaded within a second
     instead of blocking for a minute. The earlier hang came, by elimination, from a test that wrote `mem`
     directly; see [NOTES.md](NOTES.md).
4. [ ] **Test by the owner:** controls, and power-off from the menu without USB followed by a start,
   work (December 27), as do sound and suspend. The new button layout works too. Still open: start-up by
   stopwatch and the settings by hand.
5. [x] Install a built root on the device over Wi-Fi, next to the current one. Swapping the two
   directories back was tested, but not a boot from the old one afterwards.
6. [x] Settings, usable with the gamepad and opened from ES-DE like a game. Not supported: hidden
   networks and networks with user accounts (802.1X).
7. [x] Slimming of the lite root. Programs for the device are now compiled in the build container.
   - [ ] Look into the GPU memory and processor use of ES-DE: a lighter theme, a lower `MaxVRAM`. Newer Mesa did not help.
8. [x] An image without Steam, with one root instead of two. Checked after flashing: picture, all
   services, Wi-Fi scan, a restart, and that the data area is kept. Games and `ktr2-settings` were
   checked in the same root before flashing.
9. [ ] Compare for PlayStation 2 and GameCube: the MaliSX2 driver with ARMSX2, and standalone Dolphin with the core.
   [ ] First read in RetroArch's log which renderer the PSP, Dreamcast, GameCube, PlayStation 2 and Nintendo 64 cores
   really use. RetroArch is set to Vulkan and these cores contain a Vulkan renderer, but no log confirms its use; Nintendo 64
   probably runs on OpenGL through Zink. Compare both renderers there, also for the `mupen64plus_next` crash.
   [ ] Later: SD cards (the kernel has the drivers; no card was tried), backup of saves, 1620x1080 internally.
10. [ ] **First public release.** Prepared on December 27:
    - [x] Copying games over Wi-Fi, in `ktr2-settings`. Tested on the device from a browser: 60 MB in 3.6 s.
    - [x] `build-image.sh --release`: no password, USB console off, none of the factory modules.
    - [x] `ktr2-factory-modules` takes the two modules from the device. Reading them was tested on the device and
      gives the known files; installing them at the first start was not.
    - [x] `build-init-boot.sh` makes the `init_boot_a` that runs on the device, byte for byte.
    - [x] `tools/flash/flash.ps1`. Its checks were tested without SP Flash Tool, not a real installation.
    - [ ] Start the new image on the device. `ktr2-rcS` now also sets a host name and a machine ID of the
      device's own; neither has been started yet.
    - [ ] Install with `flash.ps1` on Windows, as a new user would, and time a cold start with a stopwatch.
    - [x] Shoulder buttons confirmed by the owner: L1 and R1 are the outer ones.
    - [x] Published as a pre-release, v0.1.0, before the two open tests above, by decision of the owner.

After the open tests of step 10, in this order (agreed with the owner on December 27; nothing is started):

11. [ ] **Measure battery drain** in suspend and while playing. There are no figures yet.
12. [ ] **Quick resume:** save a state when leaving a game, before sleep and before power-off, and continue from it when the
    game is opened again. First for light systems (GBA, SNES, PlayStation), tested core by core. Take care that an old state
    does not replace a newer in-game save, and that a state from an older core may not load. Later: start into the last game.
    - [ ] Shorten RetroArch's menu to what players need: continue, save and load, picture (shader, integer scaling),
      controls, core options and leaving the game.
13. [ ] **More in `ktr2-settings`:**
    - [ ] Performance modes: save power, balanced, fast. `ktr2-boostd` has power limits made for Steam; check first that they
      work for emulators, and choose the values after step 11.
    - [ ] Bluetooth pairing for headphones and gamepads.
    - [ ] Sleep after a time without input.
14. [ ] **System updates on the handheld,** without Windows, from `ktr2-settings`. `flash-userdata` already writes and checks
    an image over Wi-Fi. Solve first what happens when power is lost while writing; B slots must not be used.

Considered and not planned: another distribution, Batocera's or Pegasus' interface or one of our own instead of ES-DE,
another frontend instead of RetroArch, and a launcher script that writes emulator settings, because RetroArch keeps them per
core, folder and game.
