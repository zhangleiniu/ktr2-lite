# Third-party software

This repository contains no third-party binaries. A released image does; this page says where they come from.
Exact versions and hashes are in [downloads.lock.json](../downloads.lock.json) and
[packages-lite.txt](../manifests/packages-lite.txt).

| Component | Licence | Source |
|---|---|---|
| Ubuntu 24.04 packages | Various, in `/usr/share/doc/*/copyright` of the image | `deb-src` of [snapshot.ubuntu.com](https://snapshot.ubuntu.com), at the time in `tools/build/lite-root.sh` |
| Base system, `init_boot` contents and hardware services | GPL-2.0-or-later | [KTR2-Q10-Steam-Linux](https://github.com/fwz233-RE/KTR2-Q10-Steam-Linux); changes are in this repository |
| Mesa's OpenGL driver, from Ubuntu | MIT | As above; `tools/build/lite-root.sh` hides one Vulkan extension from it |
| gamescope | BSD-2-Clause | [ValveSoftware/gamescope](https://github.com/ValveSoftware/gamescope), with the patches in `patches/`; `gamescope-kbase-headers.patch` holds four files from [armada-os/armada](https://github.com/armada-os/armada) |
| Mesa PanVK | MIT | Sources pinned in `patches/panvk-kbase-sources.lock`; the 27.0.0 on trial in `tools/build/build-panvk.sh` |
| ES-DE 3.5.0 | MIT | [es-de/emulationstation-de](https://gitlab.com/es-de/emulationstation-de), the program compiled with the patch in `patches/`, the rest from the official AppImage |
| RetroArch | GPL-3.0 | [libretro/RetroArch](https://github.com/libretro/RetroArch) |
| Kernel modules and amplifier firmware from the factory system | Modules marked GPL or GPL/BSD; firmware by its maker | Taken from the base system. Their exact sources are not published by the maker |

The kernel itself (`boot_a`) is not part of a release; it comes from the project above. Two more factory
modules are copied from the handheld's own `vendor_boot_a` at the first start, by `ktr2-factory-modules`.

## Emulators

Built by the [libretro build server](https://buildbot.libretro.com). Licences as stated in libretro's core information,
except for ARMSX2.

| Core | Licence | Source |
|---|---|---|
| armsx2 | GPL-3.0 | [ARMSX2/ARMSX2](https://github.com/ARMSX2/ARMSX2) |
| dolphin | GPL-2.0-or-later | [libretro/dolphin](https://github.com/libretro/dolphin) |
| dosbox_pure | GPL-2.0-or-later | [libretro/dosbox-pure](https://github.com/libretro/dosbox-pure) |
| fbneo | **Non-commercial** | [libretro/FBNeo](https://github.com/libretro/FBNeo) |
| fceumm | GPL-2.0 | [libretro/libretro-fceumm](https://github.com/libretro/libretro-fceumm) |
| flycast | GPL-2.0 | [flyinghead/flycast](https://github.com/flyinghead/flycast) |
| gambatte | GPL-2.0 | [libretro/gambatte-libretro](https://github.com/libretro/gambatte-libretro) |
| genesis_plus_gx | **Non-commercial** | [libretro/Genesis-Plus-GX](https://github.com/libretro/Genesis-Plus-GX) |
| mame2003_plus | **Non-commercial** | [libretro/mame2003-plus-libretro](https://github.com/libretro/mame2003-plus-libretro) |
| mednafen_ngp | GPL-2.0 | [libretro/beetle-ngp-libretro](https://github.com/libretro/beetle-ngp-libretro) |
| mednafen_pce_fast | GPL-2.0 | [libretro/beetle-pce-fast-libretro](https://github.com/libretro/beetle-pce-fast-libretro) |
| mednafen_wswan | GPL-2.0 | [libretro/beetle-wswan-libretro](https://github.com/libretro/beetle-wswan-libretro) |
| melonds | GPL-3.0 | [libretro/melonDS](https://github.com/libretro/melonDS) |
| mgba | MPL-2.0 | [libretro/mgba](https://github.com/libretro/mgba) |
| mupen64plus_next | GPL-2.0 | [libretro/mupen64plus-libretro-nx](https://github.com/libretro/mupen64plus-libretro-nx) |
| parallel_n64 | GPL-2.0 | [libretro/parallel-n64](https://github.com/libretro/parallel-n64) |
| pcsx_rearmed | GPL-2.0 | [libretro/pcsx_rearmed](https://github.com/libretro/pcsx_rearmed) |
| ppsspp | GPL-2.0-or-later | [hrydgard/ppsspp](https://github.com/hrydgard/ppsspp) |
| snes9x | **Non-commercial** | [libretro/snes9x](https://github.com/libretro/snes9x) |
| swanstation | GPL-3.0 | [libretro/swanstation](https://github.com/libretro/swanstation) |
