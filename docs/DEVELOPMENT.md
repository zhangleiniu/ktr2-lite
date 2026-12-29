# Development

Development happens on macOS or Linux. Windows is only needed for flashing.

- `tools/device/ktr2.py` needs Python 3.9 or later, and a handheld that already runs the base
  system with the USB console login enabled.
- `tools/build/` and `tests/` need Docker on an ARM64 machine. OrbStack on an Apple silicon Mac
  works.
- The `.mjs` tools need Node.js 18 or later.

Read the [safety rules](#safety-rules) before using a tool that changes the device.
Findings are in [NOTES.md](NOTES.md).

## Safety rules

- Write only `boot_a`, `init_boot_a` and `userdata`. Never write `preloader`, the GPT, `nvram`, `nvdata`, `nvcfg`,
  `proinfo`, `protect1`, `protect2`, `seccfg`, `super`, `vbmeta*` or any B slot. Damage there can be permanent.
- In SP Flash Tool use `Download Only`, never `Format All` or `Firmware Upgrade`, even if a tool suggests it.
- Before writing a partition, check its name and size on the device and the image's hash, and have a
  working image on the computer. Read it back afterwards. A failed boot can only be repaired with SP Flash Tool on Windows.
- Judge whether an image fits by the partition table, not by names such as "6+128" or "8+256".
- Never delete `/run/media/steam/lite/rootfs` while the running system's directories are bound into it
  (see `device/lite-mount.sh`).
- Do not install all of `rootfs-overlay/`: its `etc/ktr2-local-login` disables the USB console login.
- Never publish backups of `nvram`, `proinfo` and similar partitions: they identify the device.

## Building the system

Put these files in `downloads/` (ignored by git), or name another folder in `KTR2_DOWNLOADS`:

- the files and cores in `downloads.lock.json`; see [below](#third-party-downloads)
- `base/userdata_q10_6g128_linux_20261206.simg`, from `spflash/` in upstream's release
  archive of December 6, 2026
- `modules/mmqos-mt6878.ko` and `modules/sec-rng.ko`, see [Factory modules](#factory-modules).
  Without them the build prints a warning and the device starts about 10 s later.

```sh
tools/build/build-lite-root.sh    # the root file system
tools/build/build-image.sh        # the image to flash, from that root
```

Each takes about half a minute, and the first run of the first one two or three. The first writes to
`out/lite-root/`:

| File | Contents |
|---|---|
| `lite-rootfs.tar.gz` | `rootfs/`, the whole system; as trial root for `/run/media/steam/lite/` |
| `lite-mount.sh` | Goes next to it |
| `packages.txt`, `unpackaged.txt` | What the root contains |

The script unpacks the base image, installs Ubuntu packages from a fixed
[snapshot](https://snapshot.ubuntu.com), adds ES-DE, RetroArch and the cores, and copies
`rootfs-overlay/` and `rootfs-lite-overlay/` over it. It leaves out Steam's installation archive,
libraries and helpers, Weston, the SSH server, unused firmware, manuals, translations, and fonts for
rare scripts. The root has no compiler or debugger; see
[Compiling](#compiling-for-the-handheld). The build fails if a
download has the wrong hash, the packages differ from `manifests/packages-lite.txt`, a library is
missing, or RetroArch does not start. Repeated builds give identical archives.

`build-image.sh` writes `out/image/userdata.simg`. It takes the root password for the USB console
from the file described under [USB console](#usb-console) and stores its hash in the image, so do not
share the image. To replace the installed system over Wi-Fi, with a trial root running (see below):

```sh
tools/device/ktr2.py flash-userdata            # copies the image and checks, about three minutes
tools/device/ktr2.py flash-userdata --write    # ERASES the installed system, writes and restarts
```

The writer runs from the data area, writes only the first 4 GiB of `userdata`, and compares the result
with the storage before it restarts. If the device does not start afterwards, it can only be repaired
with fastboot or SP Flash Tool; see [NOTES.md](NOTES.md#flashing-notes).

### Making a release

```sh
tools/build/build-release.sh
```

It builds everything and writes the files to publish to `out/release/`: `userdata.simg` without a password and with the
USB console disabled, `init_boot_a.img`, `flash.ps1` and `SHA256SUMS`. The factory modules are left out;
`ktr2-factory-modules` copies them from the device's own `vendor_boot_a` at the first start.
[INSTALL.md](INSTALL.md) describes the installation. Do not publish anything from `out/image/`.

### Layout on the device

| Part of `userdata` | Contents |
|---|---|
| First 4 GiB | The system, always mounted read-only |
| The rest | The data area with the label `KTR2-DATA`, on `/run/media/steam` |

The data area holds `lite/home/` (games, saves, settings) and `.ktr2/` (Wi-Fi, Bluetooth, time zone).
`ktr2-storage` formats it at start-up if it does not have that label. So the first image flashed over
the Steam system erases everything, and later images keep the data. The mount point keeps its old
name because upstream's compiled programs contain it.

### Trying a build without flashing

To try a new session, connect the handheld by USB and to the same Wi-Fi as the computer:

```sh
tools/device/ktr2.py install-root      # about two minutes
tools/device/ktr2.py reboot-report
```

This puts the root into the data area as trial root, and the session runs in it instead of in the
flashed system. Kernel modules, the start script and the services still come from the flashed system.
Settings, saves and games are kept. `ktr2.py rollback-root` and a reboot return to the previous trial
root, or to the flashed system if there is none. The flashed system also takes over after three quick
failures.

To change packages, edit the lists in `tools/build/lite-root.sh`, build, and copy
`out/lite-root/packages.txt` to `manifests/packages-lite.txt`. To compare with a device, export
its state with `export-state.sh` and pass the list of files:

```sh
gunzip out/state/*.gz
tools/build/build-lite-root.sh --compare out/state/unpackaged-lite.txt
```

The unpacked base system and the packages are cached in the Docker volume `ktr2-lite-build`,
which can be deleted.

## Compiling for the handheld

```sh
tools/build/compile.sh boostd          # done by ktr2.py deploy-boostd
tools/build/compile.sh inputd          # done by ktr2.py deploy-inputd
tools/build/compile.sh powerbuttond    # done by ktr2.py deploy-powerbuttond
tools/build/compile.sh es-idle         # done by build-lite-root.sh; preloaded into ES-DE
tools/build/build-es-de.sh             # done by build-lite-root.sh and ktr2.py deploy-es-de; ES-DE with patches/es-de-*.patch
tools/build/compile.sh init            # also runs the tests of init.c
```

The programs are written to `out/bin/`. To prepare an `init_boot_a` image file on the device with the
new `init`, without writing the partition:

```sh
tools/device/ktr2.py run tools/on-device/build-init.sh --upload out/bin/init --timeout 180
```

For debugging on the device, install a package such as `gdb` or `strace` in the lite root with `apt-get`.
The next `install-root` removes it.

## USB console

`tools/device/ktr2.py` logs in as root over USB. It reads the password from the file named by
`KTR2_PASSWORD_FILE`, or from `private/root-password.txt`, which git ignores. It exits with the
status of the remote command. Only one command can use the console at a time.

```sh
tools/device/ktr2.py exec 'uname -r'
```

`run` uploads and runs a script from `tools/on-device/`:

```sh
cd tools/on-device
../device/ktr2.py run shot.sh --upload scanout.py --out ../../out
```

## Playing a game for a test

`ktr2.py play` starts a game directly and plays it step by step. Use it instead of scripts with a fixed list of keys: those
go on when a dialog looks different than expected or the game has ended, and then open the wrong menus.

```sh
tools/device/ktr2.py play start gba/golden        # part of the name; several matches are listed, none is started
tools/device/ktr2.py play do start change10       # press Start, then wait for another picture, at most 10 s
tools/device/ktr2.py play do left                 # select "yes", look at the picture, and only then:
tools/device/ktr2.py play do b wait2
tools/device/ktr2.py play save field              # keep this place; later: play start "gba/Golden Sun.gba" load=field
tools/device/ktr2.py play fps 10
tools/device/ktr2.py play stop
```

- **Look at the picture of each step before the next one.** Its path is printed; do not open it in parallel with the command.
  The game is paused in between, so there is no hurry.
- In a dialog, move the cursor in one step and confirm in the next. The default is often "no".
- `NOTHING CHANGED`, `SAME SCREEN` and `THE SCREEN IS EMPTY` are printed when a key had no effect, the game goes in circles, or it
  is loading. On `SAME SCREEN`, compare the wording of the dialogs: two of them can differ in one line only.
- `play start GAME env=PANVK_KBASE_TILER_IR=1` sets environment variables for one test, several separated by commas.
  `cfg=video_vsync=false` does the same for settings of RetroArch.
- Which button confirms depends on the game: Japanese PlayStation games use `b` (circle). See [CONTROLS.md](CONTROLS.md).
- Save a place as soon as a game is where the test begins, and start from there the next time.
- Keys are only sent while the test game runs. `play menu KEY...` is for ES-DE and the handheld settings. Both refuse while
  the owner plays. A test game ends after 15 minutes without a command.
- Saves, states and memory cards of tests are in `~/.cache/ktr2-play/`, apart from the owner's. The caches and settings of the cores are shared.
- After a test, ES-DE is restarted, not resumed: it would act on all the keys that were pressed in the game.

## Tools

| Command | Purpose | Changes the device |
|---|---|---|
| `ktr2.py install-root` | Install the built root over Wi-Fi as trial root, keep the current one as `rootfs.prev` | Data area, after a reboot |
| `ktr2.py rollback-root` | Swap the trial root with `rootfs.prev`, or stop using it | Data area, after a reboot |
| `ktr2.py flash-userdata` | Check an image on the device; with `--write`, replace the system by it | With `--write`: the whole system, at once |
| `ktr2.py deploy-lite` | Install `rootfs-lite-overlay/`, without backup | Trial root, or the system if there is none |
| `ktr2.py deploy-es-de` | Compile ES-DE with our patches, install it over Wi-Fi and restart the menu; `--official` goes back | Trial root |
| `ktr2.py deploy-graphics` | Install gamescope and PanVK from `out/bin/` over Wi-Fi and restart the menu; `--official` goes back | Trial root, `lite/session.conf` |
| `ktr2.py deploy-base` | Install named files from `rootfs-overlay/`, with backup | Base system |
| `ktr2.py deploy-boostd`, `deploy-inputd`, `deploy-powerbuttond` | Compile the daemon on the computer and install it, with backup | Base system |
| `ktr2.py play` | Start a game and play it step by step, see [above](#playing-a-game-for-a-test) | Restarts ES-DE; own saves |
| `ktr2.py boot-watch` | Read the console during a boot | No |
| `ktr2.py reboot-report` | Reboot and print the boot timeline | Reboots |
| `on-device/export-state.sh` | List packages, unpackaged files and hashes | No |
| `on-device/shot.sh` | Capture the panel | No |
| `on-device/power.py` | Compare frame rate, battery power, GPU load and temperature at fixed GPU clocks, see [below](#measuring-power) | Charger and GPU clock, restored at the end |
| `on-device/steady.sh` | Sample the frame rate in test games | Changes the RetroArch settings, then restores them |
| `on-device/fetch-test-roms.sh` | Download homebrew for testing | ROM folders |
| `on-device/game-names.sh` | Give new games a Chinese and an English name and a cover, as "Names and covers" in `ktr2-settings` does | With `MODE=write`: the covers and game lists of ES-DE, which it restarts |
| `on-device/build-init.sh` | Prepare an `init_boot_a` image file with a compiled `init` | No partition is written |
| `build/build-lite-root.sh` | Build the root file system | Runs on the computer |
| `build/build-image.sh` | Make the image to flash | Runs on the computer |
| `build/build-init-boot.sh` | Make the `init_boot_a` image with the faster `init` | Runs on the computer |
| `build/build-gamescope.sh`, `build/build-panvk.sh` | Compile gamescope and PanVK 27.0.0 with our patches into `out/bin/` | Runs on the computer |
| `build/build-release.sh` | Make the files of a release | Runs on the computer |
| `flash/flash.ps1` | Install a release from Windows | `boot_a`, `init_boot_a` and `userdata` |
| `build/compile.sh` | Compile `ktr2-boostd`, `ktr2-inputd`, `ktr2-powerbuttond`, or `init` with its tests | Runs on the computer |
| `extract-vendor-modules.mjs` | Extract factory modules from a `vendor_boot` image | Runs on the computer |
| `fetch-downloads.mjs` | Download and check third-party files | Runs on the computer |
| `build_gamescope_noble_*.sh` | Upstream's gamescope build, used by `build/build-gamescope.sh` | Runs in its container |

`ktr2.py exec`, `run`, `install-root`, `rollback-root`, `deploy-lite`, `deploy-base`, `deploy-boostd`,
`deploy-inputd`, `deploy-powerbuttond` and `reboot-report`, with `export-state.sh`, `shot.sh` and `steady.sh`, have been run on the device from
macOS. The other
`on-device/` scripts have not been run since they were rearranged.

```sh
tests/run.sh    # ktr2.py against a simulated handheld, the writer, ktr2-storage, ktr2-lite-config, and ktr2-settings
```

### Measuring power

`power.py` needs no unplugging: it switches the charger off (`/proc/mtk_battery_cmd/en_power_path`), so the battery supplies everything while
the console stays connected, and switches it on again. Start a game with `play start GAME load=PLACE env=PANVK_FPS_LOG=1`, then run this as a script:

```sh
cat > /tmp/power.sh <<< 'python3 -B /run/ktr2/tools/power.py 775,910,1047,auto load=PLACE settle=4 csv=/run/ktr2/power.csv'
tools/device/ktr2.py run /tmp/power.sh --upload tools/on-device/play.py --upload tools/on-device/power.py --timeout 90
```

Without a game it measures the menu. For long runs start it on the device with `setsid nohup` and read the file later.

### Going back to the previous daemon

`deploy-boostd` keeps the daemon it replaced first in `/run/media/steam/.ktr2/debug/before-boostd/`. This installs it again:

```sh
(echo 'NAME=boostd ARGS='; echo 'cp /run/media/steam/.ktr2/debug/before-boostd/ktr2-boostd /run/ktr2/tools/'
 cat tools/on-device/install-daemon.sh) > /tmp/back.sh
tools/device/ktr2.py exec 'mkdir -p /run/ktr2/tools' && tools/device/ktr2.py run /tmp/back.sh
```

The four swapchain images of the `dolphin` core go away when `video_max_swapchain_images` in the user's
`.config/retroarch/config/dolphin-emu/dolphin-emu.cfg` is set to 3.

**Games on several discs:** `game_names.py` turns `Game (Disc 1).cue`, `Game (Disc 2).cue` and so on into one entry. The discs go
into a folder with an empty `noload.txt`, which hides it in ES-DE, next to an `.m3u` with one path per disc. Games with saves
are not moved, because saves are found by file name. PlayStation and Dreamcast discs with other names are joined by the code
inside them. A `.cue` that lists all discs as tracks of one disc does not work.

`ktr2.py deploy-lite` is enough after a change to `ktr2-settings`; it does not install packages.

## Factory modules

The display driver waits 10 seconds for an interconnect driver that the base image
lacks, and the random generator is seeded late without its hardware source. Both
modules are in the `vendor_boot` partition of your own device or stock firmware:

```sh
node tools/extract-vendor-modules.mjs vendor_boot_a.img downloads/modules
```

`ktr2-rcS` looks for `mmqos-mt6878.ko` in `/lib/modules/<kernel>/extra/` and then in
`/run/media/steam/.ktr2/modules/`, and for `sec-rng.ko` in the first location only.
It loads `mmqos` only if `/run/media/steam/.ktr2/mmqos-state` contains `new` or `ok`.
Write `new` for the first attempt. If that boot does not finish, the module is
skipped from then on. A new data area starts with `new`.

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
