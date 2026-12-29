# Technical notes

Findings from the development on one device, measured unless marked otherwise. "Owner" is the owner of
that device. Useful for changing the system or for porting to similar MediaTek handhelds.

- **Each wake-up switched the speaker amplifiers on, off and on again within 0.5 to 0.8 s** (measured with the
  kernel's `asoc` trace events). `ktr2-powerbuttond` restored a route of its own, which `ktr2-volumed`
  then replaced. Now only `ktr2-volumed` restores the sound, with the amplifiers last: one switch-on per
  wake-up, about 55 ms after the DAC. Traced in the light sleep used with USB; the owner then heard no
  pops. The fault came with the base release. With headphones the route, gain and amplifier state are the
  same before and after a light sleep.
- **Sleep paused only Steam and Wine programs,** so ES-DE and emulators ran on in the light sleep used with USB.
  `ktr2-powerbuttond` now stops them too. Measured there with a GBA game: no CPU time while asleep, then
  on from the same place at 60 fps. The owner then tested sleep in use and reported no faults (December 27).
- **Clocks, governors, fan, Wi-Fi power saving and brightness are also set by several programs,** but were the
  same before and after a light sleep with ES-DE (December 27). Only `Xwayland` differed:
  `ktr2-powerbuttond` moved it to cores 4-5 and `ktr2-game-session` back to 4-7. Now both use 4-7.
- **The sticks report false positions until 9 to 12 s after power-on.** The left one jumps between centre
  and far left/up every 4 ms, the right one stays far left/up. ES-DE used to start later than that. Now
  `ktr2-stick-guard` holds the gamepad until about 12.5 s, so the menu does not react before that.
- **`clk-disable-unused.ko` and `mtk-pm-domain-disable-unused.ko` blocked the clock lock for a minute,**
  from 20 to 84 s. `ktr2-rcS` of the base release loads them 15 s after start-up to save power in suspend. For
  camera and video parts the kernel asks the video coprocessor (VCP), which has firmware but is not
  running, and waits 1 s per request. Drivers that need a clock, such as the battery's, wait too. Skipping 28 devices
  avoids it, but leaves the domains `cam-vcore`, `cam-ccu` and `cam-ccu-ao` on. The suspend counters are the
  same with and without the skipping; the power use is not measured.
- **Never write `mem` to `/sys/power/state` directly; test with `ktr2-suspend --deep --rtc 20`.** The direct
  write hung the device once. `ktr2-powerbuttond` first turns the display off, stops games and emulators, detaches USB
  in this mode, and keeps the INFRA power domain on, without which the chip hangs in suspend according to upstream's
  comment. Which of these was missing is not known: the hang was not repeated on purpose.
- **Two traps when examining suspend:** reading `/sys/power/wakeup_count` blocks the console while a wake-up
  source is active, for example USB. `/proc/aed/reboot-reason` showed the same `WDT status: 2` after a clean
  power-off, so it does not explain a hang.
- **A test over USB is not a test of use.** Check a cold start without USB, the gamepad in the first two
  minutes, and suspend before calling a start-up change finished.
- **Reading `clk_summary` in debugfs probably caused a kernel panic** (seen once, during such a test).
- **The bootloader's fastboot works from macOS** (December 27). Writing the released `init_boot_a` with
  it was tested by reading it back and starting. `fastboot getvar` reports the device as unlocked and finds `init_boot_a`. To enter it from the
  running system, load `reboot-mode.ko` and `syscon-reboot-mode.ko` from `vendor_boot`, which the base
  image lacks, and restart with the argument `bootloader`. Without them the argument is ignored. When the
  system does not start: with USB unplugged and the device off, hold volume up and power for a menu
  with recovery, fastboot and normal (found by the owner). With USB attached it enters power-off
  charging instead.
- **Test keys sent while no game runs reach ES-DE,** also while it is stopped: it replays them when
  resumed and starts games or opens the settings. Check that the game runs before each key, start only
  when ES-DE has been up for 10 s, and restart ES-DE afterwards instead of resuming it.
- **In western PlayStation 2 games cross confirms,** the button marked A, and circle (B) cancels. Japanese games
  often use circle to confirm.
- **PPSSPP renames RetroArch's process to `Main`.** `pgrep -x retroarch` does not find it, which looks
  like a crash. Use `pgrep -f`.
- **A game started with the environment of an earlier session runs unthrottled** (180 to 380 fps
  instead of 60). Read ES-DE's environment again after every restart of the session.
- **Frame rate drop to 20 fps after 8 s:** `ktr2-boostd` only knew Steam and Wine games, so the GPU
  fell to about 300 MHz after the input boost. It now recognises emulators and holds 775 MHz. At
  686 MHz SNES is fine but 3D cores drop frames. 1620x1080 needs 865 MHz or more, so the internal
  resolution is 1080x720; `/run/media/steam/lite/session.conf` can override it.
- **ES-DE's menu fell to 15 fps 8 s after the last input,** when the GPU dropped to 265 MHz.
  `ktr2-boostd` now holds 775 MHz and the highest memory clock there: 59 to 60 fps, with single
  seconds at 55. Memory matters more than the GPU: 53 fps without it, 55 at 910 MHz. The effect on
  battery life has not been measured.
- **Metroid Prime (GameCube) crashed RetroArch through two faults.** Measured with a core dump and the kernel log, December 28:
  1. The GPU reads a tiler heap chunk that is not mapped (`Unhandled Page fault` at 0x6000C02000 in all three runs with a kernel log). About 10 s later
     PanVK reports `VK_ERROR_DEVICE_LOST` and RetroArch restarts its video driver. PanVK 26.3.1 keeps one tiler heap for ever and recycles its
     chunks by default. `PANVK_KBASE_TILER_IR=0`, set in `ktr2-lite-client`, makes it renew the heap instead: the scene passed in 5 of 5
     runs, and it is not slower: 26 instead of 24 pictures per second at one place, single readings. `PANVK_KBASE_GPU_SEMAPHORE_WAITS=0` and `PANVK_KBASE_HEAP_RENEW_INTERVAL=0` did not
     help. Why the chunk is not mapped is not known. Upstream's 27.0.0 renews this heap every 2048 passes because Fallout 4 hung the same GPU
     model; it also passed, in one run. The variable may be unnecessary with that version.
  2. The `dolphin` core does not survive the restart: `InitializeShared` returns early when the core is already initialised and leaves out
     `VertexLoaderManager::Init`, so freed vertex loaders are used (found in the core dump and the source, also in upstream's
     master of December 26). Not reported and not fixed here; any other lost device can still end a GameCube or Wii game.
- **PanVK 27.0.0 is not faster in games, but passes the scene that crashed** (December 29; same places, pictures per second over 10 s,
  26.3.1 and 27.0.0, one run each): Metroid Prime 26.2 and 25.9, Genji 52.2 and 51.0, The Wind Waker's title 27.3 and 27.6. With its default tiler
  heap setting (`PANVK_KBASE_TILER_IR=1`) it passed Metroid Prime's landing scene in one run without a GPU fault; that place then gave 24.3.
- **GameCube games are slow because of waits at the display, not for lack of power.** Metroid Prime, one place, December 29, PanVK 27.0.0. At 28 pictures per second
  the GPU was about 65 % busy and the two main threads took 36 and 45 % of a core. Found with call stacks of the waiting thread and the driver's source:
  1. `vkQueuePresentKHR` waits until the GPU has finished the picture. Mesa does this for software devices, and PanVK declares itself one on `mali_kbase`
     (`sw_device` in `panvk_wsi_init`). CPU and GPU then take turns. The picture also goes through shared memory instead of a DMA-BUF.
  2. With that wait skipped, `vkAcquireNextImageKHR` waits for a free picture from gamescope, 47 % of the time.
  3. `ktr2-boostd` raises the GPU clock from 93 % load. The waits keep the load below that, so it stays at 775 MHz.

  | Wait 1 | Vertical sync | GPU | Game, fps | Panel, fps |
  |---|---|---|---|---|
  | yes | on | 775 MHz | 28 | 28 |
  | yes | on | 1047 MHz | not measured | 31 |
  | yes | off | 775 to 1047 MHz | 39 | 22 to 30 |
  | skipped | off | 910 MHz | 54 to 60 | 26 |
  | skipped | off | 1047 MHz | 56 to 60 | 29 |

  "Game" is `PANVK_FPS_LOG`, 60 is full speed. The wait was skipped by changing one instruction in the memory of the test process, which is no solution: gamescope may
  then show unfinished pictures.
- **The waits are gone with DMA-BUF in gamescope and two fixes in PanVK 27.0.0** (December 29, trial). Same place in Metroid Prime and moment,
  same driver file, panel over 6 s: 30.0 with the original gamescope, 44.2 with ours. Later in the scene it holds 59.7. What was in the way:
  1. gamescope offered no `zwp_linux_dmabuf_v1`, because wlroots wants a DRM render node and kbase has none. It now offers version 3, which names no
     device (`gamescope-kbase-dmabuf.patch`). Fences travel in the DMA-BUF: Mesa puts a `sync_file` in, and gamescope waits for it before it uses the picture.
  2. **Why the panel showed only half of the pictures:** gamescope's composition waited on the GPU behind the game's work, 15 to 16 ms on average and up to 36,
     because PanVK gives all its queues the same priority. With `PANVK_KBASE_GROUP_PRIORITY=1`, new in our patch, the game's queues come second: 8 ms, at most 9 to 10.
  3. PanVK leaked one file descriptor per picture with DMA-BUFs, so a game froze after about 17 s at the limit of 1024. Fixed in the same patch;
     none is left after 3500 pictures.

  `ktr2-lite-client` sets `PANVK_KBASE_DRI3=1` and the priority only if gamescope says that it offers DMA-BUFs (`GAMESCOPE_KBASE_DMABUF`) and `session.conf`
  that the driver has the fix (`KTR2_PANVK_DMABUF`). Do not set them with another driver.
  Eight pictures taken from the panel while turning quickly showed no tearing and nothing missing. The landing scene passed once without a GPU fault.
  What is left is the GPU: at the slow place 39 to 45 at 775 MHz and 45 to 52 at 910 MHz, single readings. `ktr2-boostd` stays at 775 MHz there, because the load is
  about 80 to 90 % and it goes up from 93 %. Turning vertical sync off gave 48. `KTR2_KMS_STATS=1` in `session.conf` makes gamescope log the times of its steps.
- **GPU clock, frame rate and power in Metroid Prime** (December 29; the slow place, loaded again for each run of 7 to 8 s, charger switched off,
  whole device on battery at brightness 1330 of 2047, averages; range of the panel's rate in brackets):

  | GPU | 3 swapchain images: panel, fps | Power | 4 images: panel, fps | Power | GPU load |
  |---|---|---|---|---|---|
  | 775 MHz | 40.9 (38.2 to 42.9) | 3.72 W | 45.1 (44.7 to 46.3) | 3.88 W | 85 % |
  | 842 MHz | 44.5 (44.0 to 44.8) | 3.96 W | 46.1 (46.1 to 46.2) | 3.93 W | 83 % |
  | 910 MHz | 45.2 (44.9 to 46.3) | 3.93 W | 53.6 (52.2 to 55.8) | 4.24 W | 92 % |
  | 978 MHz | 46.2 (44.9 to 48.5) | 3.90 W | 59.5 (59.2 to 59.7) | 4.36 W | 97 % |
  | 1047 MHz | 52.3 (44.8 to 59.8) | 4.15 W | 59.6 (59.1 to 59.9) | 4.42 W | 93 % |

  Four runs each with 3 images, three to five with 4. Load is with 4 images. Six minutes each, one after the other: 775 MHz 3.87 W, SoC 52 to 54 °C, battery 33 °C;
  1047 MHz 4.36 W, SoC 55 to 58 °C, battery 33 to 34 °C, steady 59.7 fps and no thermal limit. The other clocks have no steady temperature.
  - With 3 images the game often locks to 3 pictures in 4 refreshes (44.8 fps), even at 1047 MHz and 70 % load. The fourth image gives it slack. It is set for
    the `dolphin` core only (`overrides/`), and can add up to one refresh (17 ms, estimated) of delay to the buttons.
  - `ktr2-boostd` now counts the pictures on the panel from 75 % load on. Below 57 fps it tries 1047 MHz and keeps it if there are at least 5 % more,
    otherwise it goes back and tries again after 5 s, then 10 and so on. A stutter spoiled the trial once, which is why the first wait is short.
  - Light programs stay at 775 MHz. Old and new daemon, three runs of 9 to 10 s each: ES-DE 2.51 and 2.58 W, Golden Sun's title 2.42 and 2.43 W, Tekken 6 practice 2.78 and
    2.82 W; single runs differ by up to 0.26 W. Their GPU load is 25, 43 and 63 %.
- **gamescope's composition took 7 to 8 ms because of a color correction that nobody wanted** (December 29). `--disable-color-management` is only read
  by gamescope's DRM backend, so our KMS backend corrected each pixel with a 1D and a 3D table, which here change nothing: input and output are both
  sRGB. The compute shader also covers the whole panel for every layer. `gamescope-kbase-raster.patch` leaves out the tables and draws each layer as a
  rotated quad; the GPU's fixed functions convert to and from sRGB and blend. Metroid Prime, one place, same program switched at the same moment, two runs of 4 s each:

  | GPU clock | Composition | GPU part | Whole step, average (longest) | Panel, fps | GPU load |
  |---|---|---|---|---|---|
  | 775 MHz | as before | 7.0 ms | 8.2 ms (9.6) | 45 | 87 % |
  | 775 MHz | shader without the tables | 4.0 ms | 4.9 ms (5.6) | 59.7 | 98 % |
  | 775 MHz | quads | 2.0 ms | 3.0 ms (3.6) | 59.6 | 86 % |
  | 1047 MHz | as before | 5.2 ms | 6.1 ms (7.5) | 59.7 | 92 % |
  | 1047 MHz | quads | 2.0 ms | 3.0 ms (4.0) | 59.7 | 78 % |

  In the menu at 775 MHz: 6.8 to 1.9 ms, GPU load 25 to 11 %. At this place `ktr2-boostd` now mostly stays at 775 MHz.
  - Pictures of a paused game and of the button help (Fn + X) differ by at most 1 of 255 per color between the methods.
  - Quads are used for 8-bit SDR layers with linear or nearest scaling. Anything else falls back to the compute shader, without the tables.
  - Quads use PanVK's tiler heap, which crashed Metroid Prime before. So gamescope also sets `PANVK_KBASE_TILER_IR=0`; the times are the same with 1. It works
    with PanVK 26.3.1 too: 4.5 ms in the menu.
  - `gamescopectl composite_raster 0` turns quads off while it runs, and `gamescopectl log_composite_timing debug` logs the GPU's time, both as the session's user.
- **The display hardware cannot scale or rotate for us through standard KMS.** Read from the driver, December 29: no plane has a `rotation` property, and
  the only buffer layout offered is linear. MediaTek's own scaler and rotator (properties `IS_MML`, `MML_SUBMIT`) needs its closed userspace; not tried. Planes
  accept `IN_FENCE_FD`, but it was not used: gamescope waits for the page flip anyway, so it would only move the wait. No frame is lost to it now.
- **ES-DE used 1.2 GB because of one Vulkan extension.** Zink sets the flag of
  `VK_EXT_multisampled_render_to_single_sampled` on every image, and PanVK then reserves memory for all sample
  counts at once: 96.9 instead of 4.9 MB for a picture of 800x800, 87 instead of 3.5 MB for a screen buffer. The build
  renames the extension's name in `libgallium`, so Zink does not find it. ES-DE's GPU memory fell from 997 to 98 MB
  and its resident memory from 1208 to 296 MB, with the same picture. Mesa's version, the theme's pictures, `MaxVRAM`,
  `ZINK_DESCRIPTORS` and our `PANVK_*` settings were not the cause. This should also help OpenGL cores; not measured.
- **ES-DE draws 60 frames per second even when nothing moves.** `libktr2_es_idle.so` halves that after 8 s without
  a button. Idle, measured over 6 s each: ES-DE 35 to 27 % of a core, the whole system 79 to 66 %, GPU active 74 to 50 %.
  In the installed build ES-DE took about 32 % idle and 40 % after a button, GPU active 38 and 72 %.
  The effect on battery life is not measured. Waiting one frame after each swap gave 44 fps, so it goes by the clock.
- **Neither change slows games:** six readings each with and without them gave about 59.6 fps in Patapon and 24 to 29 of 30 in The
  Wind Waker's title. Taking the screenshots for the readings costs some of that, so single readings differ.
- **An ES-DE session of four hours held 1.68 GB,** its private memory having grown from 0.11 to 0.40 GB. That was before
  these changes; whether it still grows is open.
- **Without ES-DE the system is small:** 36 user processes with about 154 MB together, gamescope and Xwayland
  included (December 27).
- **Ten seconds without a display:** the base image lacks `mmqos-mt6878.ko`, which the display
  driver waits for. It is taken from `vendor_boot`, as is `sec-rng.ko`.
- **`upowerd` must not start before the battery driver.** It then reads a charge of -1 and powers
  the device off, in a loop.
- **The kernel loads firmware from `/run/ktr2/firmware`,** which the base system fills, and never from
  the lite root. The failed loads of `BT_FW.cfg` in the kernel log are not caused by the slimming: no
  copy of the system had that file, and `hci0` still appears.
- **Stop a daemon before replacing its file.** Otherwise the root cannot be remounted read-only.
- **Measure frame rates from games started in ES-DE,** or pause ES-DE. It keeps drawing otherwise.
- **WirePlumber keeps the volume of the sink itself,** in `home/.local/state/wireplumber/`. The
  brightness is not kept by anything, so `ktr2-game-mode` restores it from
  `home/.config/ktr2-lite/brightness`.
- **After a forced restart (sysrq), Wi-Fi did not start:** the chip answered with an I/O error, and a
  regular restart cured it. `flash-userdata.py` now restarts regularly; that has not been run yet.
- **`/usr/sbin/shutdown` belongs to systemd and fails here.** Ours is in `/usr/local/bin`, which comes
  first in `PATH`; the build checks it.
- **A console login does not mean the system has started.** ES-DE appears later.
- **Do not run `test_storage.py` in parallel with the other tests.** It failed once that way and passed alone,
  probably because the containers share the loop devices.
- **Do not use `gamescopectl screenshot`.** The session restarted after it once; use
  `tools/on-device/shot.sh`.

## Flashing notes

From flashing the base system on Windows. See the [safety rules](DEVELOPMENT.md#safety-rules) first.

- Upstream's one-click tool fails with `GPT layout change` because it passes `flash.xml` where the
  scatter file belongs. Do not follow its advice to format. Run `SPFlashToolV6.exe -i <config.xml>`
  with a configuration that names the scatter file.
- Start the tool, wait for `scan device START` in its log, attach USB, and hold the power button to
  force a restart. The tool takes over during the restart.
- It then reports a timeout after 120 s although the images are written. Keep the device connected
  for about 10 minutes before starting it.
- The released image lacks the fixes in `rootfs-overlay/`. Reinstall them afterwards, except
  `etc/ktr2-local-login`.
- Returning to Android needs the factory `boot`, `init_boot` and `userdata` images, which are not
  available here.

## Microphones

Measured on December 27, 2026, with one 3 s recording of which only levels were kept. Both analog inputs deliver sound: about
-71 dBFS in quiet and up to -50 dBFS with sound in the room, at 18 dB gain. The route is off
after a start. To record from `hw:0,13` (`Capture_1`, which is `UL9` inside, not `UL1`), at 48 kHz, stereo, S16_LE, set with `amixer -c 0 cset`:

| Control | Value |
|---|---|
| `UL9_CH1 ADDA_UL_CH1`, `UL9_CH2 ADDA_UL_CH2` | 1 |
| `MISO0_MUX`, `MISO1_MUX` | `UL1_CH1`, `UL1_CH2` |
| `PGA_L_Mux`, `PGA_R_Mux` | `AIN0`, `AIN2` |
| `ADC_L_Mux`, `ADC_R_Mux` | `Left Preamplifier`, `Right Preamplifier` |
| `PGA1 Volume`, `PGA2 Volume` | 3 (18 dB) |

The first 0.1 s contains a loud click and should be dropped.

### Speech recognition

Measured on December 27, 2026, on the device with `sherpa-onnx` 2.0.4, int8 models and 4 threads on the big cores. Error rates count
Chinese characters and English words. Real speech is 12 clips per group from the ASCEND corpus (it may have been in the models'
training data); commands are 8 per group, spoken by macOS voices, which pronounce English words in Chinese sentences badly.

| | SenseVoice 2024-07-17 | X-ASR punct 2026-06-03 |
|---|---|---|
| Real speech: Chinese / English / mixed | 9 / 28 / 17 % | 9 / 23 / 10 % |
| Synthetic commands: Chinese / English / mixed | 15 / 10 / 52 % | 18 / 4 / 76 % |
| The same, quiet and with noise | 42 / 16 / 74 % | 18 / 12 / 100 % |
| Average time per command, time to load | 0.11 s, 1.8 s | 0.16 s, 3.0 s |
| Peak memory, model size | 392 MB, 230 MB | 372 MB, 168 MB |

**X-ASR is the choice.** One speaker then read nine commands into the handheld's microphones (24 dB gain; speech about -40 dBFS,
background -65 dBFS), three each in Chinese, English and mixed. X-ASR got all of them right except for writing "retro arch" as two words.
SenseVoice made mistakes in all three mixed ones ("theme" became "sme", "CRT" became "C T"). A list of hotwords improved only the
capitals. Recognition took 0.13 to 0.18 s; one microphone is enough. Not tested: other speakers, distance, and game or fan noise.
The files are in `/run/media/steam/lite/asr-test` on the device.

### Voice assistant

Hold Fn in ES-DE's menus and say, in Chinese or English, which theme to use or what to change in it; then keep or undo the change.
Speech is recognized on the handheld, and Claude Code makes the change, so it needs internet and a Claude account. It can change
only the look of the menu, and it is experimental: there is no simple installation yet, and signing in needs the USB console.

- Installed in the trial root by `src/voice/install.sh`, not part of the build; `install-root` removes the hook in `ktr2-game-session`.
- `ktr2-game-session` starts `ktr2-voice` as root; its part on the screen runs as the session user. Claude Code runs as user 1200, which can
  write only `lite/assistant/home` and `work`. The root part copies changes from there after checking that XML is valid and that there are no links.
- The bar is an X window with the property `GAMESCOPE_EXTERNAL_OVERLAY`, 1620x1080 because gamescope does not scale it. gamescope
  keeps showing the last picture of an overlay that is hidden, so an empty picture is drawn first.
- `ktr2-keys` uses the same kind of window. gamescope mixes light linearly, so a black of 85 % over a white game still looks grey; 94 % is used.
- **A hidden overlay window still slows the game behind it.** After `ktr2-keys` had shown the buttons and hidden its window, a game started from
  ES-DE's menu ran at 20.0 instead of 59.5 fps, and two thirds of its sound were missing. Ending `ktr2-keys` cured it at once, so it now destroys
  the window. `ktr2.py play` does not start `ktr2-keys` and did not show the fault: measure games started from the menu, too. In the first
  seconds after closing Fn + X there were 8 short gaps in 4 s of sound, later none.
- **An overlay costs by its size, each time it changes.** `ktr2-osd` with a window of the panel's size slowed Metroid Prime from 59 to 42 fps while
  the brightness changed 8 times a second; with 1160x150 it stays at 58 to 59. A window smaller than the panel is put at its top left.
- `ktr2-volumed` asks the kernel whether Fn is held (`EVIOCGKEY`), because a program that has grabbed the controller gets all its events alone.
- ES-DE reloads the theme on Ctrl+R if `DebugMode` is on in its settings; `XSendEvent` is enough. This also makes its log longer.
- ES-DE ignores a signal to quit while a program it started holds the program's output open. So `ktr2-settings` starts the helper that
  restarts ES-DE without it; otherwise the restart took 8 instead of 3 s.
- ES-DE reads which theme to use only when it starts. So switching ends ES-DE, changes its settings and lets the session start it again; the
  question whether to keep it follows after that. Claude only names the theme in a file, which is checked against the installed ones.
- Themes are changed in place. The first version of each changed file is kept in `lite/assistant/originals/`.
- While the bar is shown the controller is grabbed (`EVIOCGRAB`), so injected events do not arrive. Tests use a FIFO (`VOICE_PAD`), and a WAV file (`VOICE_FAKE`)
  or a text (`VOICE_SAID`) instead of speech. The owner then used it with the real button and microphone and reported that it works.
- Measured: the model loads in 3 s while the user speaks; changes took 9 to 16 s with Sonnet 5.5. In three requests Sonnet was right each time;
  Haiku cost a tenth or less but made a cover smaller instead of bigger.
