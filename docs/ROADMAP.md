# Roadmap

Updated December 27, 2026. Results are from one device and measured unless marked otherwise.
Usage of the tools is in [DEVELOPMENT.md](DEVELOPMENT.md), the rules are in
[CLAUDE.md](../CLAUDE.md).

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
     directly; see the findings.
4. [ ] **Test by the owner:** controls, and power-off from the menu without USB followed by a start,
   work (December 27), as do sound and suspend. The new button layout works too. Still open: start-up by
   stopwatch and the settings by hand.
5. [x] Install a built root on the device over Wi-Fi, next to the current one. Swapping the two
   directories back was tested, but not a boot from the old one afterwards.
6. [x] Settings, usable with the gamepad and opened from ES-DE like a game. Not supported: hidden
   networks and networks with user accounts (802.1X).
7. [x] Slimming of the lite root. Programs for the device are now compiled in the build container.
   - [ ] Look into the GPU memory use of ES-DE.
8. [x] An image without Steam, with one root instead of two. Checked after flashing: picture, all
   services, Wi-Fi scan, a restart, and that the data area is kept. Games and `ktr2-settings` were
   checked in the same root before flashing.
9. [ ] Later: game transfer over Wi-Fi, backup of saves, 1620x1080 internally.

## Known problems

| Problem | State |
|---|---|
| `swanstation` shows a white screen without a PlayStation BIOS | Works with one. The default, `pcsx_rearmed`, has a built-in substitute (upstream's claim, not tested here) |
| `mupen64plus_next` crashes with the Flappy Bird homebrew | Open |
| The Wind Waker lost the GPU once within a minute (`CSF group 0 fatal error`) | Open. RetroArch recovered by itself and showed "KT Controller disconnected"; not seen in three further runs |
| Black screen after unplugging USB, needed a forced restart | Seen once, under Steam; cause unknown. If it happens again, plug USB back in and collect logs first |
| Powering off with USB attached starts the device again | Bootloader behaviour. `ktr2-rcS` then restarts once, because Wi-Fi does not work in that boot mode |
| Closing the USB log blocks for up to 15 s if USB is attached and nothing reads it | Fixed in the new `init.c`, on the device since December 27; not tested separately |
| USB does not come back after `ktr2-suspend --deep` | Only this test mode detaches USB. Unplug the cable and plug it in again |
| Shutting down for a restart took 6 to 11 s twice, but 29 s and an estimated 40 s in two others | Open; start-up was not affected |

## Findings to keep

- **Each wake-up switched the speaker amplifiers on, off and on again within 0.5 to 0.8 s** (measured with the
  kernel's `asoc` trace events). `ktr2-powerbuttond` restored a route of its own, which `ktr2-volumed`
  then replaced. Now only `ktr2-volumed` restores the sound, with the amplifiers last: one switch-on per
  wake-up, about 55 ms after the DAC. Traced in the light sleep used with USB; the owner then heard no
  pops. The fault came with the base release. With headphones the route, gain and amplifier state are the
  same before and after a light sleep.
- **Sleep paused only Steam and Wine programs,** so ES-DE and emulators ran on in the light sleep used with USB.
  `ktr2-powerbuttond` now stops them too. Measured there with a GBA game: no CPU time while asleep, then
  on from the same place at 60 fps. The owner then tested sleep in use and reported no faults (December 27).
- **Clocks, governors, fan, Wi-Fi power saving and brightness are also set by several programs,** but were the
  same before and after a light sleep with ES-DE (December 27). Only `Xwayland` differed:
  `ktr2-powerbuttond` moved it to cores 4-5 and `ktr2-game-session` back to 4-7. Now both use 4-7.
- **The sticks report false positions until 9 to 12 s after power-on.** The left one jumps between centre
  and far left/up every 4 ms, the right one stays far left/up. ES-DE used to start later than that. Now
  `ktr2-stick-guard` holds the gamepad until about 12.5 s, so the menu does not react before that.
- **`clk-disable-unused.ko` and `mtk-pm-domain-disable-unused.ko` blocked the clock lock for a minute,**
  from 20 to 84 s. `ktr2-rcS` of the base release loads them 15 s after start-up to save power in suspend. For
  camera and video parts the kernel asks the video coprocessor (VCP), which has firmware but is not
  running, and waits 1 s per request. Drivers that need a clock, such as the battery's, wait too. Skipping 28 devices
  avoids it, but leaves the domains `cam-vcore`, `cam-ccu` and `cam-ccu-ao` on. The suspend counters are the
  same with and without the skipping; the power use is not measured.
- **Never write `mem` to `/sys/power/state` directly; test with `ktr2-suspend --deep --rtc 20`.** The direct
  write hung the device once. `ktr2-powerbuttond` first turns the display off, stops games and emulators, detaches USB
  in this mode, and keeps the INFRA power domain on, without which the chip hangs in suspend according to upstream's
  comment. Which of these was missing is not known: the hang was not repeated on purpose.
- **Two traps when examining suspend:** reading `/sys/power/wakeup_count` blocks the console while a wake-up
  source is active, for example USB. `/proc/aed/reboot-reason` showed the same `WDT status: 2` after a clean
  power-off, so it does not explain a hang.
- **A test over USB is not a test of use.** Check a cold start without USB, the gamepad in the first two
  minutes, and suspend before calling a start-up change finished.
- **Reading `clk_summary` in debugfs probably caused a kernel panic** (seen once, during such a test).
- **The bootloader's fastboot works from macOS** (December 27). Writing the released `init_boot_a` with
  it was tested by reading it back and starting. `fastboot getvar` reports the device as unlocked and finds `init_boot_a`. To enter it from the
  running system, load `reboot-mode.ko` and `syscon-reboot-mode.ko` from `vendor_boot`, which the base
  image lacks, and restart with the argument `bootloader`. Without them the argument is ignored. When the
  system does not start: with USB unplugged and the device off, hold volume up and power for a menu
  with recovery, fastboot and normal (found by the owner). With USB attached it enters power-off
  charging instead.
- **Test keys sent while no game runs reach ES-DE,** also while it is stopped: it replays them when
  resumed and starts games or opens the settings. Check that the game runs before each key, start only
  when ES-DE has been up for 10 s, and restart ES-DE afterwards instead of resuming it.
- **In western PlayStation 2 games cross confirms,** the button marked A, and circle (B) cancels. Japanese games
  often use circle to confirm.
- **PPSSPP renames RetroArch's process to `Main`.** `pgrep -x retroarch` does not find it, which looks
  like a crash. Use `pgrep -f`.
- **A game started with the environment of an earlier session runs unthrottled** (180 to 380 fps
  instead of 60). Read ES-DE's environment again after every restart of the session.
- **Frame rate drop to 20 fps after 8 s:** `ktr2-boostd` only knew Steam and Wine games, so the GPU
  fell to about 300 MHz after the input boost. It now recognises emulators and holds 775 MHz. At
  686 MHz SNES is fine but 3D cores drop frames. 1620x1080 needs 865 MHz or more, so the internal
  resolution is 1080x720; `/run/media/steam/lite/session.conf` can override it.
- **ES-DE's menu fell to 15 fps 8 s after the last input,** when the GPU dropped to 265 MHz.
  `ktr2-boostd` now holds 775 MHz and the highest memory clock there: 59 to 60 fps, with single
  seconds at 55. Memory matters more than the GPU: 53 fps without it, 55 at 910 MHz. The effect on
  battery life has not been measured.
- **Ten seconds without a display:** the base image lacks `mmqos-mt6878.ko`, which the display
  driver waits for. It is taken from `vendor_boot`, as is `sec-rng.ko`.
- **`upowerd` must not start before the battery driver.** It then reads a charge of -1 and powers
  the device off, in a loop.
- **The kernel loads firmware from `/run/ktr2/firmware`,** which the base system fills, and never from
  the lite root. The failed loads of `BT_FW.cfg` in the kernel log are not caused by the slimming: no
  copy of the system had that file, and `hci0` still appears.
- **Stop a daemon before replacing its file.** Otherwise the root cannot be remounted read-only.
- **Measure frame rates from games started in ES-DE,** or pause ES-DE. It keeps drawing otherwise.
- **WirePlumber keeps the volume of the sink itself,** in `home/.local/state/wireplumber/`. The
  brightness is not kept by anything, so `ktr2-game-mode` restores it from
  `home/.config/ktr2-lite/brightness`.
- **After a forced restart (sysrq), Wi-Fi did not start:** the chip answered with an I/O error, and a
  regular restart cured it. `flash-userdata.py` now restarts regularly; that has not been run yet.
- **`/usr/sbin/shutdown` belongs to systemd and fails here.** Ours is in `/usr/local/bin`, which comes
  first in `PATH`; the build checks it.
- **A console login does not mean the system has started.** ES-DE appears later.
- **Do not run `test_storage.py` in parallel with the other tests.** It failed once that way and passed alone,
  probably because the containers share the loop devices.
- **Do not use `gamescopectl screenshot`.** The session restarted after it once; use
  `tools/on-device/shot.sh`.

## Flashing notes

From flashing the base system on Windows. See the rules in CLAUDE.md first.

- Upstream's one-click tool fails with `GPT layout change` because it passes `flash.xml` where the
  scatter file belongs. Do not follow its advice to format. Run `SPFlashToolV6.exe -i <config.xml>`
  with a configuration that names the scatter file.
- Start the tool, wait for `scan device START` in its log, attach USB, and hold the power button to
  force a restart. The tool takes over during the restart.
- It then reports a timeout after 120 s although the images are written. Keep the device connected
  for about 10 minutes before starting it.
- The released image lacks the fixes in `rootfs-overlay/`. Reinstall them afterwards, except
  `etc/ktr2-local-login`.
- Returning to Android needs the factory `boot`, `init_boot` and `userdata` images, which are not
  available here.
