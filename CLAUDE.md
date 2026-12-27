# ktr2-lite working rules

A lightweight emulation system for the KT-R2 / Q10 handheld. Read
[docs/ROADMAP.md](docs/ROADMAP.md) for the current state and next steps, and
[docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) for the tools. Update the roadmap before
ending a session.

## Device safety

The project is in development and the device holds no data worth keeping. The owner sets
the direction; technical decisions are made without asking and reported afterwards.

- **Allowed without asking:** everything on the running system, including installing files,
  changing settings, erasing games and saves, and rebooting; and writing `boot_a`,
  `init_boot_a` and `userdata`.
- **Never write anything else:** `preloader`, the GPT, `nvram`, `nvdata`, `nvcfg`,
  `proinfo`, `protect1`, `protect2`, `seccfg`, `super`, `vbmeta*` or any B slot. Damage
  there can be permanent. Never use `Format All` or `Firmware Upgrade` in SP Flash Tool,
  even if a tool suggests it; use `Download Only`.
- Before writing a partition, check its name and size on the device and the image's hash,
  and make sure a working image is available on the computer. Read it back afterwards.
- A failed boot can only be repaired by the owner, with SP Flash Tool on Windows. Before a
  write that could cause one, tell the owner and make sure they are at hand.
- Prefer changing the running system to reflashing. Keep a way back to the last working
  state.
- Judge whether an image fits by the partition table, not by names such as "6+128" or
  "8+256".
- Never delete `/run/media/steam/lite/rootfs` while the running system's directories are
  bound into it (see `device/lite-mount.sh`).
- Do not install all of `rootfs-overlay/`: its `etc/ktr2-local-login` disables the USB
  console login. Do not install `ktr2-rcS` from KTR2-Linux: it does not start the lite
  session.

## Repository

- Commit to the local default branch when a piece of work is finished and tested; the owner
  has agreed to this. Never push, publish, open an issue or pull request, or
  make the repository public without explicit permission.
- No `Co-Authored-By` or other AI attribution in commit messages.
- Never commit or upload images, firmware, `.ko` files, partition backups, passwords or
  third-party downloads. Backups of `nvram`, `proinfo` and similar partitions identify
  the device.
- No personal information in the repository: no serial numbers, MAC addresses, Wi-Fi
  names, locations, account details or local user paths.
- Do not hard-code paths of one computer; use parameters or environment variables.
- State the basis of each finding: measured, estimated, or claimed by upstream.
- Documentation is in English and short.
- `downloads/` holds tested files that are partly no longer available online. Do not
  delete them.
