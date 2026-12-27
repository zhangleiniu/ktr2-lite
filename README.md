# ktr2-lite

A small Linux system for emulation on the KT-R2 / Q10 handheld (MediaTek MT6878,
Mali-G615). It starts [ES-DE](https://es-de.org) and
[RetroArch](https://www.retroarch.com) directly, without Steam.

**It cannot be installed from this repository yet.** The system runs on one
device. A script builds its root file system, which is installed there next to
Steam, but there is no image for flashing yet. See the [roadmap](docs/ROADMAP.md).

## How it works

ktr2-lite runs on top of
[KTR2-Q10-Steam-Linux](https://github.com/fwz233-RE/KTR2-Q10-Steam-Linux) by
fwz233-RE, which did the port itself: the stock Android kernel (6.1.25) and vendor
modules, an Ubuntu 24.04 root, gamescope on direct KMS, and PanVK on the
`mali_kbase` driver. Fixes from [KTR2-Linux](https://github.com/zhangleiniu/KTR2-Linux)
are included.

1. The base system boots and starts `ktr2-rcS`.
2. If `/run/media/steam/.ktr2/session-lite` exists, `ktr2-rcS` enters a second
   root file system in `/run/media/steam/lite/rootfs` instead of starting Steam.
3. gamescope starts there with ES-DE, which launches RetroArch. OpenGL runs
   through Zink.

After three quick failures, Steam is started instead. To return to Steam by hand,
delete the `session-lite` file and reboot.

## Status

Measured on one device, December 2026:

| | |
|---|---|
| Start-up | 22 s from kernel start to ES-DE. The bootloader adds an estimated 10 s |
| Frame rate | About 59.5 fps in SNES, PSP and Dreamcast homebrew |
| Shows a picture with homebrew | NES, SNES, GBA, PlayStation, PSP, Dreamcast, Nintendo 64 |
| Works | Controls, Wi-Fi with a saved network, reboot and power-off from ES-DE |
| Not tested | Commercial games, sound output, suspend |

Known problems:

- Wi-Fi, brightness and volume have no settings screen.
- The `swanstation` core shows a white screen, possibly because of a missing BIOS.
- `mupen64plus_next` crashes with one homebrew ROM.
- Games are drawn at 1080×720. The full 1620×1080 needs a much higher GPU clock.
- The faster `init.c` has been built and self-tested but never booted.

## Controls

| Buttons | Action |
|---|---|
| Select + Start | Leave the game |
| Guide | RetroArch menu |
| Select + R1 / L1 | Save / load state |

## Repository layout

| Path | Contents |
|---|---|
| `rootfs-overlay/` | Files for the base system |
| `rootfs-lite-overlay/` | Files for the lite root |
| `device/` | Script placed next to the lite root |
| `src/bootstrap/` | Initramfs `init`, its tests, and the device daemons |
| `patches/` | gamescope patch and pinned PanVK sources |
| `downloads.lock.json` | Third-party downloads and their hashes |
| `manifests/` | Packages in the base system and in the lite root |
| `tests/` | Tests for the console tool, without a handheld |
| `tools/` | See [Development](docs/DEVELOPMENT.md) |

## License

GPL-2.0-or-later. See [LICENSE](LICENSE) and [NOTICE](NOTICE). Third-party
components keep their own licenses. Vendor modules, firmware, games and BIOS files
are not included.
