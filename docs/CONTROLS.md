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

## Changing defaults

`ktr2-lite-config` runs at each start of the session. It writes a setting or remap file to the user's files
once when our version changed, so changes made on the device stay.
