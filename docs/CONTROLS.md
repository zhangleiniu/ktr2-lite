# Controls

![The buttons and their shortcuts](images/controls.svg)

Every emulator is a RetroArch core, so SDL's mapping and RetroArch are enough; no mapping tool such as
AntiMicroX is needed. Key codes were measured on the device; the owner reported the positions
and found Fn on the left by trying it (December 27); Select at the top left follows from that.

L1 and R1 are the long outer shoulder buttons, L2 and R2 the small ones next to them, closer to the screen.

## Function buttons

| Button | Key code, SDL name | ES-DE | In a game |
|---|---|---|---|
| Top right | `BTN_START`, start | Main menu, with the handheld settings | Start |
| Right | `KEY_HOMEPAGE`, guide | - | RetroArch menu |
| Top left | `BTN_SELECT`, back | List options | Select |
| Left | `KEY_MENU`, misc1 | - | **Fn**, held with another button |

| Fn with | Action |
|---|---|
| Start | Leave the game, or `ktr2-settings` |
| R1, L1 | Save state, load state |
| R2 | Fast forward while held |
| Y | Frame rate on or off |
| X | Show what the buttons do; the game pauses meanwhile |
| Volume up, volume down | Brightness, 5 to 100 % |

The volume keys and their use with Fn work everywhere, also in PC games, and a bar at the top shows the new value for 1.5 s.

Fn is not Select, because RetroArch hides all other buttons from the game while its hotkey button is held.

## Games

Buttons follow their position: A (bottom), B (right), X (left), Y (top) are cross, circle, square and
triangle, and B, A, Y and X of a SNES. So "press A" in a SNES game means the button marked B.
In menus of ES-DE, RetroArch and `ktr2-settings`, A confirms. RetroArch's help line shows its own
names there, with A and B the other way round.

Exceptions are remap files in `rootfs-lite-overlay/etc/ktr2-lite/remaps/<core>/`, named after the core or the
game folder:

- `mGBA.rmp`, `Gambatte.rmp`, `FCEUmm.rmp`: on GBA, Game Boy and NES, A and B are the buttons with those letters, so A
  confirms. The owner chose this over the original positions. SNES keeps them, because its games use all four.
- `gc.rmp`: on GameCube, A, B, X and Y are the buttons with those letters. L2 and R2 are L and R, R1 is Z.
- `PCSX-ReARMed.rmp`: PlayStation games see a DualShock (517). Mode 3 also makes the left stick the
  D-pad, because games without stick support would otherwise ignore it. If an old game does not accept the
  DualShock, change it in RetroArch's menu under Controls and save a game remap file.

- `wii.rmp`: Wii games see a remote with Nunchuk. A and B are the buttons with those letters, X is C, Y is Z, L1 and R1
  are - and +, Start and Select are 1 and 2. The left stick is the Nunchuk's, the right stick points, R2 shakes the remote and L2 the Nunchuk.
- Some Wii games get a remap file of their own from `game_names.py`, by their product code: a remote held sideways
  (A is 2, B and X are 1, R2 shakes) or a Classic Controller. See `WII` there for the list. Only Kirby's Epic Yarn and Muramasa were tried.

## What the buttons do in a game

`ktr2-keys` draws the buttons with what they do in this game. **Fn + X** shows it at any time, over the paused game; A, B or X
closes it, and Fn + Start leaves the game. DOS games and games with a file of their own also show it when they start: the first
time until A is pressed, later only while the game loads, where X keeps it. A changed text counts as new.

The text comes from the first of these that exists:

1. `~/.config/ktr2-lite/keys/<system>/<file name of the game without its ending>.txt`, see below
2. the labels in `DOS.YML` inside the zip of a DOS game (`input_pad_b: enter Confirm`)
3. the names of the original controller's buttons, moved as RetroArch's remap file for the game, folder or core says

```
# buttons: a b x y l1 r1 l2 r2 l3 r3 select start dpad ls rs, and "fn+..." for shortcuts of the game's own program
a: Confirm
dpad: Move
note: Save in the inn.
```

The file only describes; it does not change a button. If the text contains Chinese, the rest of the picture is Chinese too.
Mappings changed in DOSBox Pure's own menu are not read. A program that takes the controller for itself, such as the launcher of
a PC game, puts `shortcuts: own` in the file and runs `ktr2-keys show <system>/<game>` on Fn + X. Its script in `ROMs/` must not close its
output before the game ends (no `exec ... > log`), or ES-DE takes the game as ended at once and goes on behind it.

## Changing discs

A game on several discs is one entry in the menu, and its discs share the memory card.

1. Save in the game.
2. Press the right function button, open **Disc Control > Current Disc Index** and choose the disc. The game goes on with it.
3. If the game did not ask for the disc, as Resident Evil 2 after its first story, leave it with Fn + Start, open it again and load the save.

The disc chosen last is used at the next start. To begin again from disc 1, choose it in the same way. Tested with one PlayStation game.

## Changing defaults

`ktr2-lite-config` runs at each start of the session. It writes a setting, a remap file (`remaps/`) or settings for one core
(`overrides/`) to the user's files once when our version changed, so changes made on the device stay.
