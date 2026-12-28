# Installing

> **The first release has not been installed as described here yet.** The system itself runs on one KT-R2, but this
> image and `flash.ps1` were only checked on a computer. If you do not want to be the first to try, wait for a later release.

> **This erases everything on the handheld and replaces KOS, its Android system.** Copy your files off first. Returning to
> Android needs the factory `boot`, `init_boot` and `userdata` images for your firmware. This project does not
> have them, so get them before you start if you may want to go back.

## Supported handhelds

The KT-R2 with the partition table of the 6+128 Wi-Fi firmware (73 partitions). ktr2-lite was tested on
one handheld: 8 GB of memory and 256 GB of storage, running that firmware. The numbers on the box do not
decide. If the partition table differs, SP Flash Tool reports `GPT layout change`; then stop and do not format.

The tested handheld was sold with an unlocked bootloader. It is not known whether one with a locked bootloader starts
the system.

## What you need

- a Windows 10 or 11 computer and a USB-C data cable
- from this project's [releases](https://github.com/zhangleiniu/ktr2-lite/releases): `userdata.simg`, `init_boot_a.img`, `SHA256SUMS` and `flash.ps1`
- `KTR2-Q10-Steam-Linux-20261206-OneClick.7z` from
  [the project that ktr2-lite builds on](https://github.com/fwz233-RE/KTR2-Q10-Steam-Linux/releases/tag/v2026.12.06).
  It contains SP Flash Tool and the kernel image.

Unpack the archive with 7-Zip to a short path with English letters only, such as `D:\ktr2`. Put the files of this
project into a folder of their own, such as `D:\ktr2-lite`.

## Steps

1. Charge the handheld to at least half.
2. Open PowerShell in `D:\ktr2-lite` and check the files. This writes nothing to the handheld:

   ```powershell
   powershell -ExecutionPolicy Bypass -File flash.ps1 -Upstream D:\ktr2\KTR2-Q10-Steam-Linux-20261206 -CheckOnly
   ```

3. Run the same command without `-CheckOnly` and follow the instructions.
4. The tool may report a timeout after 120 seconds although everything was written. Leave the handheld
   connected for 10 minutes before you go on.
5. Unplug the handheld and hold the power button until it starts.

The first start takes longer: it prepares the storage and copies two drivers from your handheld's own firmware,
which make later starts faster. Leave it on for a minute before you switch it off.

Do not use the one-click program of the other project: it would install that project's system. Never use
`Format All` or `Firmware Upgrade` in SP Flash Tool. They can destroy the handheld's calibration data for good.

## If it does not start

Only `boot_a`, `init_boot_a` and `userdata` are written, so SP Flash Tool can still reach the handheld.
Hold the power button for a forced restart, then repeat the installation. A menu with fastboot appears if you
hold volume up and power while the handheld is off and unplugged.

## Updating

Install the new version in the same way. Games, saves and settings are kept, because the system occupies only the
first 4 GiB of the storage. Make a copy of important saves anyway. The first installation over Android or over
the other project's system erases everything.
