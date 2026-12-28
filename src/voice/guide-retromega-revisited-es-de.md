This theme: where things are:
- `theme/colors.xml`: colours; edit the variables inside `<colorScheme name="colorful-dark">`. `backgroundColor` is the game lists' background, `helpBackgroundColor` the bar at the bottom; the main menu's background uses each system's own colour.
- `theme/aspect-ratio-3-2.xml`: sizes and positions as fractions of the screen. The block for the `gamelist-list-cover` variant holds the cover size (`cropSize`, `imageMaxSize`) and the list; `<fontSize name="medium">` holds text sizes (`gamelistFontSize` with `gamelistLineSpacing`, so that row height = size x spacing stays the same).
- `theme/_inc/systems/metadata-global/<system>.xml`: variables of one system (psx, gba, snes ...); `_default.xml` there has their defaults. To change one system only, use a variable with a default and override it there. "Bigger" means larger numbers than now: compare before finishing.
- `theme/theme.xml`: which elements the views have.

