# Read-only: records what the hand-built lite root contains, so that it can be rebuilt.
# usage: run.ps1 -Script export-state.sh -OutDir <dir> -TimeoutSec 300
# Network profiles, accounts, keys and caches are left out; file names there can be private.
L=/run/media/steam/lite; R=$L/rootfs; O=$(mktemp -d /run/ktr2/state.XXXX)
skip='^/(etc/(NetworkManager/system-connections|netplan|ssh|shadow|gshadow|passwd|group|subuid|subgid|machine-id|resolv.conf|hostname|hosts)|var|tmp|run|root|home|dev|proc|sys)'

packages() { dpkg-query --admindir="$1/var/lib/dpkg" -W -f '${Package}:${Architecture} ${Version} ${db:Status-Abbrev}\n' | LC_ALL=C sort; }
# Files that no package owns. Edited package files are not detected.
unpackaged() {
    cat "$1"/var/lib/dpkg/info/*.list | sed -E 's#^/(bin|sbin|lib)/#/usr/\1/#' | LC_ALL=C sort -u > $O/.owned
    find "$1/" -xdev \( -type f -o -type l \) -printf '/%P\n' | grep -vE "$skip" | LC_ALL=C sort > $O/.all
    LC_ALL=C comm -13 $O/.owned $O/.all | while IFS= read -r f; do
        if [ -L "$1$f" ]; then echo "link $(readlink "$1$f") $f"; else echo "$(sha256sum < "$1$f" | cut -d' ' -f1) $(stat -c %a "$1$f") $f"; fi
    done
}
packages / > $O/packages-base.txt
packages $R > $O/packages-lite.txt
chroot $R apt-mark showmanual | LC_ALL=C sort > $O/packages-manual-lite.txt
cat $R/etc/apt/sources.list $R/etc/apt/sources.list.d/* 2>/dev/null > $O/apt-sources.txt
unpackaged / > $O/unpackaged-base.txt
unpackaged $R > $O/unpackaged-lite.txt
(cd $L/dl && find . -type f -not -path './x/*' | LC_ALL=C sort | xargs -d '\n' sha256sum) > $O/downloads.sha256
{ sha256sum /run/media/steam/.ktr2/modules/*.ko /lib/modules/$(uname -r)/extra/*.ko; } 2>/dev/null > $O/modules.sha256
{
    uname -r
    . $R/etc/os-release; echo "$PRETTY_NAME"
    ls -ld $R/usr/local/bin/retroarch $R/usr/bin/retroarch 2>/dev/null
    df -h / $L | cat
    du -xsm $R $L/dl
    ls -l $L $L/init-boot
} > $O/summary.txt 2>&1
for f in $O/*; do n=${f##*/}; wc -l "$f" | sed "s#$O/##"; echo "FILE:$n.gz:$(gzip -9nc "$f" | base64 -w0):END"; done
rm -r $O
