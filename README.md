# ktr2-lite

A small Linux system that turns the **KT-R2** handheld by KT Pocket into a retro console. It starts
straight into [ES-DE](https://es-de.org), and games run in [RetroArch](https://www.retroarch.com).
No Android, no desktop, no account.

![A KT-R2 with ES-DE on its screen](docs/images/kt-r2.jpg)

- From the power button to a usable menu in about 23 seconds (estimated, see [Performance](docs/PERFORMANCE.md))
- Emulators for 25 systems, already set up for the KT-R2's buttons
- Copy games over Wi-Fi from any browser, with names and covers found automatically
- Suspend with the power button
- Wi-Fi, brightness and volume settings that work with the gamepad
- A read-only system: games, saves and settings are kept in a separate area and survive an update

> **Early version.** The system runs on one KT-R2, but the image of the first release has not been started on a
> handheld yet. Installing it erases everything on the handheld, and
> going back to Android needs factory images that this project does not have.

## Install

You need a KT-R2, a Windows computer and the files from the
[releases](https://github.com/zhangleiniu/ktr2-lite/releases). Read [Installing](docs/INSTALL.md) first: it explains which
handhelds are supported, how to install, and what to do if something goes wrong.

## Adding games

ktr2-lite comes without games and BIOS files. Use copies of games that you own.

1. Press Start, open **Handheld settings > Wi-Fi** and connect to your network. While there are no games, **Settings** is also in the list.
2. Go back and open **Copy games**. The screen shows an address and a code.
3. Open the address on a computer or phone in the same network, enter the code, choose a system and drop the
   files.
4. Go back when all files are copied. The handheld then looks up a Chinese and an English name and a cover for each new game,
   which needs internet, and shows the games when you leave the settings.

Files may have any name: games for GBA, GameCube, Wii, PlayStation, PlayStation 2 and PSP are recognized by the code inside them.
**Names and covers** in the handheld settings does the same for games copied in another way.

## Buttons

![The buttons and their shortcuts](docs/images/controls.svg)

**Fn + Start** leaves a game. More, including the layout for each system, is in [Controls](docs/CONTROLS.md).

## What runs

| Systems | State |
|---|---|
| NES, SNES, Game Boy Advance, PlayStation, PSP, Dreamcast | Full speed in what was tested |
| Nintendo 64 | Starts games; speed not measured |
| GameCube, PlayStation 2 | Some games run at full speed, demanding ones do not |
| Game Boy, Nintendo DS, Wii, Mega Drive, Master System, Game Gear, Mega-CD, PC Engine, Neo Geo, Neo Geo Pocket, WonderSwan, arcade | Emulator included, not tested yet |

Most tests covered menus and intros, not long play. [Performance](docs/PERFORMANCE.md) has the measurements,
[Known issues](docs/KNOWN-ISSUES.md) the open problems. Some systems need a BIOS file; the
[libretro documentation](https://docs.libretro.com/library/bios/) lists them.

## Help and development

Report problems in this repository's issues, with the version, the game's system and what you did.
To build or change the system, see [Development](docs/DEVELOPMENT.md) and the
[technical notes](docs/NOTES.md).

## Credits

- [KTR2-Q10-Steam-Linux](https://github.com/fwz233-RE/KTR2-Q10-Steam-Linux) by fwz233-RE brought Linux to this
  handheld. ktr2-lite builds on its system image, hardware services and graphics work.
- ES-DE, RetroArch, the libretro cores and Ubuntu do most of what you see.
  [Third-party software](docs/THIRD-PARTY.md) lists them with their licences and sources.

ktr2-lite is not connected with KT Pocket or with the makers of the original consoles.

## License

GPL-2.0-or-later for the code in this repository, see [LICENSE](LICENSE) and [NOTICE](NOTICE). Third-party components
keep their own licences, and some emulators may not be used commercially: do not sell the system or devices
with it installed.
