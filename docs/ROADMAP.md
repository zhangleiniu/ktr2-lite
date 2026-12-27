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

- The lite session is the default on the test device. It is a second root in
  `/run/media/steam/lite/rootfs` next to Steam, on base release 2026-12-06 with the fixes from
  KTR2-Linux.
- **Start-up:** 21.9 s from kernel start to ES-DE, down from 82 s to a usable Steam screen. The
  bootloader adds an estimated 10 s. About 13 s of the rest is polling in the initramfs.
- **Graphics:** OpenGL 4.6 through Zink on PanVK. Homebrew for NES, SNES, GBA, PlayStation, PSP,
  Dreamcast and Nintendo 64 shows a picture. SNES, PSP and Dreamcast hold about 59.5 fps.
- **Build:** `tools/build/build-lite-root.sh` rebuilds the lite root from the base image and
  locked downloads. The first build matched the hand-made root in all 583 package versions, without unexplained file
  differences. It is installed on the device since December 27. The root set up by hand is kept as
  `rootfs.handmade`; `install-root` does not touch it.
- **Size:** the lite root takes 1.8 GB instead of 2.8 GB, its archive 705 MB instead of 1.5 GB, with
  518 packages. Removed: compilers, debuggers and test programs, `/opt/ktr2/steam-deps`,
  `linux-firmware` and fonts for rare scripts. Installed on December 27: start-up to ES-DE 21.0 s,
  Wi-Fi connects, `ktr2-settings` opens, and SNES, PSP and Dreamcast hold 59.6 to 59.9 fps. The base
  system still contains Steam and its libraries.
- **Tools:** `tools/device/ktr2.py` replaces the PowerShell scripts. See DEVELOPMENT.md for what
  has been run on the device.
- **Settings:** the last entry in ES-DE's system list, one step left of the first, opens
  `ktr2-settings` for Wi-Fi, brightness and volume. Tested with injected gamepad events: a wrong and
  a right password, disconnecting and reconnecting, and all three settings after a reboot. ES-DE's
  launch screen takes 2.7 s, the program itself 0.5 s.
- **Sound is no longer muted:** the system volume is 40 % and RetroArch's mute is off.

Not tested: commercial games, sound output and suspend.

## Next steps

1. [x] Repeatable build of the lite root in an ARM64 Ubuntu 24.04 container.
2. [x] Python instead of PowerShell.
3. [ ] When the owner is at hand: write the faster `init_boot_a`. It is built and self-tested but has
   never booted; expected to save about 10 s. The image and `flash.sh` are on the device in
   `/run/media/steam/lite/init-boot/`. If it does not start, the released `init_boot` must be
   flashed back with SP Flash Tool.
4. [ ] **Test by the owner:** controls, and power-off from the menu without USB followed by a start,
   work (December 27). Still open: start-up by stopwatch, sound, suspend,
   and the settings by hand.
5. [x] Install a built root on the device over Wi-Fi, next to the current one. Swapping the two
   directories back was tested, but not a boot from the old one afterwards.
6. [x] Settings, usable with the gamepad and opened from ES-DE like a game. Not supported: hidden
   networks and networks with user accounts (802.1X).
7. [x] Slimming of the lite root. Programs for the device are now compiled in the build container.
   Possible later: Ubuntu's own RetroArch package with Qt, about 70 MB, estimated.
   - [ ] Look into the GPU memory use of ES-DE.
8. [ ] **Next:** an image without Steam, with one root instead of two. Built on December 27, not yet
   flashed: 1.6 GB instead of 4.3 GB for both roots, 1.5 GiB to flash,      497 packages. Checked on the
   computer: all libraries are found, RetroArch starts, the start script runs to the end in a
   container, and `ktr2-storage` formats and keeps data as intended. Remaining steps:
   - [x] Run the new root as trial root on the current system: ES-DE after 20.7 s, SNES, PSP and
     Dreamcast at 59.6 to 59.7 fps, Wi-Fi connects, `ktr2-settings` opens. This does not test the new
     start script and storage layout.
   - [ ] With the owner at hand, `ktr2.py flash-userdata --write`. No Windows needed, unless the device
     does not start afterwards. The writer was tested on a loop device, and its check mode on the device;
     it has never written the real partition. The image is already on the device. This erases all data,
     including the `init_boot_a` of step 3, which `build-init.sh` can make again.
   - [ ] Check start-up, Wi-Fi, sound, power-off and the USB console, then write the new `init_boot_a`.
   The new `ktr2-rcS` and `ktr2-storage` expect a 4 GiB root. Do not install them with `deploy-base`
   on the current Steam-based system: it would format its data area.
9. [ ] Later: game transfer over Wi-Fi, backup of saves, 1620x1080 internally.

## Known problems

| Problem | State |
|---|---|
| `swanstation` shows a white screen | Possibly a missing BIOS |
| `mupen64plus_next` crashes with the Flappy Bird homebrew | Open |
| Black screen after unplugging USB, needed a forced restart | Seen once, under Steam; cause unknown. If it happens again, plug USB back in and collect logs first |
| Powering off with USB attached starts the device again | Bootloader behaviour. `ktr2-rcS` then restarts once, because Wi-Fi does not work in that boot mode |
| Closing the USB log blocks for up to 15 s if USB is attached and nothing reads it | Fixed in the new `init.c`, not yet on the device |

## Findings to keep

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
- **A console login does not mean the system has started.** ES-DE appears later.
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
