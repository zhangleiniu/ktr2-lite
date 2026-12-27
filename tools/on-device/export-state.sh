# Read-only: records what the hand-built lite root contains, so that it can be rebuilt.
# usage: ktr2.py run export-state.sh --out <dir>
# tools/build/lite-root.sh also uses the unpackaged() function.
# Network profiles, accounts, keys and caches are left out; file names there can be private.
L=/run/media/steam/lite; R=$L/rootfs; O=$(mktemp -d /run/ktr2/state.XXXX)

packages() { dpkg-query --admindir="$1/var/lib/dpkg" -W -f '${Package}:${Architecture} ${Version} ${db:Status-Abbrev}\n' | LC_ALL=C sort; }
# Files that no package owns, as "hash mode path" or "link target path".
# Edited package files are not detected.
unpackaged() {
    python3 - "$1" <<'P'
import concurrent.futures, glob, hashlib, os, re, sys
root = sys.argv[1].rstrip('/')
skip = re.compile(r'/(etc/(NetworkManager/system-connections|netplan|ssh|shadow|gshadow|passwd|group|subuid|subgid'
                  r'|machine-id|resolv.conf|hostname|hosts)|var|tmp|run|root|home|dev|proc|sys)')
owned = set()
for name in glob.glob(root + '/var/lib/dpkg/info/*.list'):
    with open(name, errors='surrogateescape') as f:
        owned.update(re.sub(r'^/(bin|sbin|lib)/', r'/usr/\1/', line.rstrip('\n')) for line in f)
device = os.lstat(root + '/').st_dev
paths = []
for folder, dirs, files in os.walk(root + '/'):
    dirs[:] = [d for d in dirs if not skip.match(os.path.join(folder, d)[len(root):])]
    links = [d for d in dirs if os.path.islink(os.path.join(folder, d))]
    dirs[:] = [d for d in dirs if d not in links and os.lstat(os.path.join(folder, d)).st_dev == device]
    for name in files + links:
        path = os.path.join(folder, name)[len(root):]
        if path not in owned and not skip.match(path): paths.append(path)
def describe(path):
    full = root + path
    if os.path.islink(full): return f'link {os.readlink(full)} {path}'
    if not os.path.isfile(full): return None
    with open(full, 'rb') as f: digest = hashlib.file_digest(f, 'sha256').hexdigest()
    return f'{digest} {os.stat(full).st_mode & 0o7777:o} {path}'
with concurrent.futures.ThreadPoolExecutor(4) as pool:
    for line in sorted(filter(None, pool.map(describe, paths))): print(line)
P
}
packages / > $O/packages-base.txt
packages $R > $O/packages-lite.txt
chroot $R apt-mark showmanual | LC_ALL=C sort > $O/packages-manual-lite.txt
cat $R/etc/apt/sources.list $R/etc/apt/sources.list.d/* 2>/dev/null > $O/apt-sources.txt
unpackaged / > $O/unpackaged-base.txt &
unpackaged $R > $O/unpackaged-lite.txt &
wait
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
