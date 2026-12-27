#!/bin/busybox sh
# Bind runtime filesystems into the trial root. Idempotent.
# Never delete rootfs/ while these are mounted.
R=${1:-/run/media/steam/lite/rootfs}
for d in dev proc sys run tmp; do
    grep -q " $R/$d " /proc/mounts && continue
    mkdir -p "$R/$d"
    mount --rbind "/$d" "$R/$d" && mount --make-rslave "$R/$d" || exit 1
done
