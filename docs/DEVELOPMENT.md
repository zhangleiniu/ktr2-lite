# Development

The device scripts need PowerShell 7 on Windows and a handheld that already runs
the base system with the USB console login enabled. The `.mjs` tools need Node.js 18
or later.

## Safety

- The only partitions this project may write are `boot_a`, `init_boot_a` and
  `userdata`. Never write `preloader`, the GPT, `nvram`, `nvdata`, `proinfo`,
  `seccfg`, `super` or `vbmeta`, and never use "Format All" or "Firmware Upgrade".
- Do not install all of `rootfs-overlay/`. Its `etc/ktr2-local-login` disables the
  USB console login.
- Do not install `ktr2-rcS` from KTR2-Linux on a device that uses ktr2-lite. It does
  not start the lite session.
- Never delete `/run/media/steam/lite/rootfs` while the running system's directories
  are bound into it. `device/lite-mount.sh` binds `/dev`, `/proc`, `/sys`, `/run` and
  `/tmp`.

## USB console

`tools/device/serial.ps1` logs in as root over USB and runs one command. It reads the
password from the file named by `$env:KTR2_PASSWORD_FILE`, or from
`private/root-password.txt`, which git ignores.

```powershell
tools/device/serial.ps1 -Command 'uname -r'
```

`tools/device/run.ps1` uploads and runs a script from `tools/on-device/`:

```powershell
$t = 'tools/on-device'
tools/device/run.ps1 -Script $t/shot.sh -Upload $t/scanout.py -OutDir out
```

## Tools

| Script | Purpose | Changes the device |
|---|---|---|
| `device/deploy-lite.ps1` | Install `rootfs-lite-overlay/` | Lite root |
| `device/deploy-base.ps1` | Install named files from `rootfs-overlay/`, with backup | Base system |
| `device/deploy-boostd.ps1` | Compile and install `ktr2_boostd.c`, with backup | Base system |
| `device/reboot-report.ps1` | Reboot and print the boot timeline | Reboots |
| `on-device/export-state.sh` | List packages, unpackaged files and hashes | No |
| `on-device/shot.sh` | Capture the panel | No |
| `on-device/steady.sh` | Sample the frame rate in test games | Changes the RetroArch settings, then restores them |
| `on-device/fetch-test-roms.sh` | Download homebrew for testing | ROM folders |
| `on-device/build-init.sh` | Build and test `init.c`, prepare an `init_boot_a` image file | No partition is written |
| `extract-vendor-modules.mjs` | Extract factory modules from a `vendor_boot` image | Runs on the PC |
| `fetch-downloads.mjs` | Download and check third-party files | Runs on the PC |
| `build_gamescope_noble_*.sh` | Upstream's gamescope build, for an ARM64 Ubuntu 24.04 container | Not run in this project |

The device scripts were rearranged from working ones when this repository was created.
In this form, `serial.ps1`, `run.ps1` and `export-state.sh` have been run on the
device. The others have not.

## Factory modules

The display driver waits 10 seconds for an interconnect driver that the base image
lacks, and the random generator is seeded late without its hardware source. Both
modules are in the `vendor_boot` partition of your own device or stock firmware:

```sh
node tools/extract-vendor-modules.mjs vendor_boot_a.img out/modules
```

`ktr2-rcS` looks for `mmqos-mt6878.ko` in `/lib/modules/<kernel>/extra/` and then in
`/run/media/steam/.ktr2/modules/`, and for `sec-rng.ko` in the first location only.
It loads `mmqos` only if `/run/media/steam/.ktr2/mmqos-state` contains `new` or `ok`.
Write `new` for the first attempt. If that boot does not finish, the module is
skipped from then on.

## Third-party downloads

`downloads.lock.json` holds the hashes of the versions tested on the device. Check or
fetch them with:

```sh
node tools/fetch-downloads.mjs downloads
```

The libretro build server replaces the cores daily and keeps dated RetroArch builds
for about two weeks. On December 27, 2026, four cores had already changed: `fceumm`,
`parallel_n64`, `pcsx_rearmed` and `swanstation`. Copies of the tested files must be
kept, because a fresh download will fail for more of them over time.

## Next steps

1. Write a repeatable build script for the lite root, to run in an ARM64 Ubuntu 24.04
   container.
2. Replace the PowerShell scripts with Python, so that they also run on macOS.
3. Add settings for Wi-Fi, brightness and volume.
4. Build an image without Steam and the compilers.
