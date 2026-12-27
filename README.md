# ktr2-lite

A small Linux system for emulation on the KT-R2 / Q10 handheld (MediaTek MT6878,
Mali-G615). It starts [ES-DE](https://es-de.org) and
[RetroArch](https://www.retroarch.com) directly, without Steam.

**There is no ready-made image.** Scripts build one from upstream's release and other
downloads; it has been installed on one device. See [Development](docs/DEVELOPMENT.md) and the
[roadmap](docs/ROADMAP.md).

## How it works

ktr2-lite is built from
[KTR2-Q10-Steam-Linux](https://github.com/fwz233-RE/KTR2-Q10-Steam-Linux) by
fwz233-RE, which did the port itself: the stock Android kernel (6.1.25) and vendor
modules, an Ubuntu 24.04 root, gamescope on direct KMS, and PanVK on the
`mali_kbase` driver. Fixes from [KTR2-Linux](https://github.com/zhangleiniu/KTR2-Linux)
are included.

1. The first 4 GiB of `userdata` hold the system, which is always mounted read-only. The rest
   holds games, saves and settings.
2. `ktr2-rcS` starts the drivers and services, then gamescope with ES-DE, which launches
   RetroArch. OpenGL runs through Zink.
3. For development, a newer root can be tried from the data area without flashing.

## Status

Measured on one device, December 2026:

| | |
|---|---|
| Start-up | About 7.4 s from kernel start to ES-DE. The bootloader adds an estimated 10 s |
| Frame rate | About 59.5 fps in SNES, PSP and Dreamcast homebrew |
| Shows a picture with homebrew | NES, SNES, GBA, PlayStation, PSP, Dreamcast, Nintendo 64 |
| Commercial games | PlayStation, GBA and PSP at 58 to 60 fps, measured in menus and intros. GameCube and PlayStation 2 are partly slower; see the roadmap |
| Works | Controls, sound, Wi-Fi, suspend, reboot and power-off from ES-DE |
| Not tested | Long play, Wii games, battery drain in suspend |

Known problems:

- The `swanstation` core shows a white screen without a PlayStation BIOS.
- `mupen64plus_next` crashes with one homebrew ROM.
- Games are drawn at 1080×720. The full 1620×1080 needs a much higher GPU clock.

## Controls

| Buttons | Action |
|---|---|
| Right function button | RetroArch menu; "Close Content" there also leaves the game |
| Fn (left function button) + Start (top right) | Leave the game |
| Fn + R1 / L1 | Save / load state |
| Fn + R2 | Fast forward while held |
| Fn + Y | Show or hide the frame rate |

The buttons in each system's games are in [Controls](docs/CONTROLS.md).

## Repository layout

| Path | Contents |
|---|---|
| `rootfs-overlay/` | Start script, services and their settings |
| `rootfs-lite-overlay/` | The session: ES-DE, RetroArch and the settings program |
| `device/` | Script for the trial root |
| `src/bootstrap/` | Initramfs `init`, its tests, and the device daemons |
| `patches/` | gamescope patch and pinned PanVK sources |
| `downloads.lock.json` | Third-party downloads and their hashes |
| `manifests/` | Packages in the base system and in this system |
| `tests/` | Tests without a handheld |
| `tools/` | See [Development](docs/DEVELOPMENT.md) |

## License

GPL-2.0-or-later. See [LICENSE](LICENSE) and [NOTICE](NOTICE). Third-party
components keep their own licenses. Vendor modules, firmware, games and BIOS files
are not included.
