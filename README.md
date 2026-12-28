# ktr2-lite

The **KT-R2** handheld by KT Pocket ships with KOS, a customized Android. ktr2-lite replaces it with a system based on
Ubuntu 24.04, with a slightly modified [ES-DE](https://es-de.org) as the front end and
[RetroArch](https://www.retroarch.com) for the games.

The main advantage over KOS is that you can customize it. ktr2-lite is open source and based on Ubuntu, so apart from some
hardware drivers and firmware you can change whatever you like, yourself or with AI. It can even change itself: with the
experimental [voice assistant](docs/NOTES.md#voice-assistant), connected to your Claude account, you hold a button and say how
the menu should look. The assistant is not part of the release yet.

![A KT-R2 with ES-DE on its screen](docs/images/kt-r2.jpg)

The system is ready for everyday use on the KT-R2 it is developed on. The built-in controls, sound, Wi-Fi, suspend and
wake-up, and the brightness and volume settings all work. Not there yet: Bluetooth pairing. SD cards are untested.

> **Before you install:** the image of the first release has not been started on a handheld yet.
> Installing it erases everything on the handheld, and going back to Android needs factory images that this project does not have.

## Install

You need a KT-R2, a Windows computer and the files from the
[releases](https://github.com/zhangleiniu/ktr2-lite/releases). Read [Installing](docs/INSTALL.md) first: it explains which
handhelds are supported, how to install, and what to do if something goes wrong.

## Adding games

ktr2-lite comes without games and BIOS files. Use copies of games that you own.

> These steps are for the current source. In release v0.1.0, open **Tools > Settings** in ES-DE instead of the handheld settings.
> After copying, leave Settings, press Start and choose **Utilities > Rescan ROM directory**. That version does not look up names and covers.

1. Press Start, open **Handheld settings > Wi-Fi** and connect to your network. While there are no games, **Settings** is also in the list.
2. Go back and open **Copy games**. The screen shows an address and a code.
3. Open the address on a computer or phone in the same network, enter the code and drop the files or whole folders. The
   handheld finds the system by itself, except for `.chd`, `.zip`, `.7z` and `.pbp` files: choose their system first.
4. Go back when all files are copied. The handheld then sorts the files, joins the discs of a game, looks up a Chinese and an English name and a cover for each new game,
   which needs internet, and shows the games when you leave the settings.

Files may have any name: games for GBA, GameCube, Wii, Dreamcast, PlayStation, PlayStation 2 and PSP are recognized by the code inside them, others by a Chinese or English file name.
**Names and covers** in the handheld settings does the same for games copied in another way.

## Buttons

![The buttons and their shortcuts](docs/images/controls.svg)

**Fn + Start** leaves a game. More, including the layout for each system, is in [Controls](docs/CONTROLS.md).

## What runs

| Systems | State |
|---|---|
| SNES, Game Boy Advance, PlayStation, PSP, Dreamcast | Full speed in what was tested |
| DOS | One game tested, at full speed |
| NES, Nintendo 64, Wii | Starts games; speed not measured |
| GameCube, PlayStation 2 | Some games run at full speed, demanding ones do not |
| Game Boy, Nintendo DS, Mega Drive, Master System, Game Gear, Mega-CD, PC Engine, Neo Geo, Neo Geo Pocket, WonderSwan, arcade | Emulator included, not tested yet |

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
