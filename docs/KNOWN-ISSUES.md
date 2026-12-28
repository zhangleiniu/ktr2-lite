# Known issues

Smaller problems found while testing. None keeps the system from being used.

| Problem | State |
|---|---|
| `swanstation` shows a white screen without a PlayStation BIOS | Works with one. The default, `pcsx_rearmed`, has a built-in substitute (upstream's claim, not tested here) |
| `mupen64plus_next` crashes with the Flappy Bird homebrew | Open |
| The Wind Waker lost the GPU once within a minute (`CSF group 0 fatal error`) | Open. RetroArch recovered by itself and showed "KT Controller disconnected"; not seen in three further runs |
| Black screen after unplugging USB, needed a forced restart | Seen once, under Steam; cause unknown. If it happens again, plug USB back in and collect logs first |
| Powering off with USB attached starts the device again | Bootloader behaviour. `ktr2-rcS` then restarts once, because Wi-Fi does not work in that boot mode |
| Closing the USB log blocks for up to 15 s if USB is attached and nothing reads it | Fixed in the new `init.c`, on the device since December 27; not tested separately |
| USB does not come back after `ktr2-suspend --deep` | Only this test mode detaches USB. Unplug the cable and plug it in again |
| Shutting down for a restart took 6 to 11 s twice, but 29 s and an estimated 40 s in two others | Open; start-up was not affected |

## Not supported yet

- Pairing Bluetooth headphones and gamepads
- Hidden Wi-Fi networks and networks with user accounts (802.1X)
- Sleep after a time without input
- SD cards: the kernel has the drivers, but no card was tried
