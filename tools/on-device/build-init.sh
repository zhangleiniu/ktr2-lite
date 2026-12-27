# Builds init.c in the lite root, runs its tests, and prepares a copy of the current init_boot_a
# with only /init replaced. It reads the partition and never writes it.
# usage: run.ps1 -Script build-init.sh -Upload src/bootstrap -TimeoutSec 180
# Result: /run/media/steam/lite/init-boot-<time>/ with both images and flash.sh, which needs a separate decision.
P=$(basename "$(dirname "$(grep -lx PARTNAME=init_boot_a /sys/class/block/*/uevent)")"); [ -b "/dev/$P" ] || { echo 'init_boot_a not found'; exit 1; }
L=/run/media/steam/lite; R=$L/rootfs; W=$R/var/cache/ktr2-build; O=$L/init-boot-$(date +%Y%m%d-%H%M%S)
rm -rf $W; mkdir -p $W/src $W/out $O
for f in /run/ktr2/tools/bootstrap/*.c; do sed 's/\r$//' "$f" > $W/src/${f##*/}; done
dd if=/dev/$P of=$W/cur.img bs=1M 2>/dev/null
cat > $W/build.sh <<'B'
set -e
cd /var/cache/ktr2-build/src; export SOURCE_DATE_EPOCH=1791547200
id=$(sha256sum init.c | cut -d' ' -f1)
F="-std=c11 -O2 -Wall -Wextra -Werror -Wformat=2 -fno-ident -static -Wl,--build-id=sha1"
b() { gcc $F "-DKTR2_BUILD_ID=\"$id\"" $1.c -o ../out/$1; }
for t in init test-init test-startup test-internal-root test-display-hold test-usb test-configfs test-module-supervision test-rootfs-bootlog; do b $t & done; wait
cd ../out; ls | wc -l; strip -s init
B
chroot $R bash /var/cache/ktr2-build/build.sh || { echo 'build failed'; exit 1; }
chown -R 1000:1000 $W/out
cat > $W/test.sh <<'T'
cd /var/cache/ktr2-build/out
./init --self-test > self.txt 2>&1 || { echo 'self-test failed'; exit 1; }
./init >/dev/null 2>&1; [ $? -eq 2 ] || { echo 'PID 1 guard failed'; exit 1; }
for t in test-*; do case $t in *.txt) continue;; esac; (timeout 40 ./$t > $t.txt 2>&1; rc=$?; echo "$t rc=$rc $(tail -1 $t.txt | cut -c1-90)"; [ $rc -eq 0 ] || touch failed) & done; wait
[ ! -e failed ]
T
chroot $R setpriv --reuid=1000 --regid=1000 --clear-groups bash /var/cache/ktr2-build/test.sh || { echo 'tests failed, no image made'; exit 1; }
python3 - $W <<'P'
import struct,sys
W=sys.argv[1]; b=open(W+'/cur.img','rb').read(); ks,rs=struct.unpack('<2I',b[8:16]); print('kernel',ks,'ramdisk',rs,'hdr',struct.unpack('<I',b[40:44])[0])
open(W+'/rd.lz4','wb').write(b[4096:4096+rs])
P
chroot $R sh -c 'cd /var/cache/ktr2-build && lz4 -dc rd.lz4 > rd.cpio && ls -la rd.cpio out/init'
python3 - $W <<'P'
import sys
W=sys.argv[1]; d=open(W+'/rd.cpio','rb').read(); new=open(W+'/out/init','rb').read(); o=0; out=bytearray(); n=0; names=[]
al=lambda x:(x+3)&~3
while d[o:o+6]==b'070701':
    h=[int(d[o+6+8*i:o+14+8*i],16) for i in range(13)]; ns=h[11]; fs=h[6]
    name=d[o+110:o+110+ns-1].decode(); ds=al(o+110+ns); end=al(ds+fs); names.append(name)
    if name in('init','./init'):
        old=d[ds:ds+fs]; print('old init',len(old),old[:4],'new',len(new)); h[6]=len(new)
        e=b'070701'+b''.join(b'%08X'%x for x in h)+d[o+110:o+110+ns]; e+=b'\0'*(-len(e)%4); e+=new+b'\0'*(-len(new)%4); out+=e; n+=1
        open(W+'/old-init','wb').write(old)
    else: out+=d[o:end]
    o=end
    if name=='TRAILER!!!': break
out+=d[o:] if any(d[o:]) else b'\0'*(-len(out)%512)
print('entries',len(names),'replaced',n,'tail',len(d)-o); assert n==1
open(W+'/new.cpio','wb').write(out)
P
chroot $R sh -c 'cd /var/cache/ktr2-build && lz4 -l -12 --favor-decSpeed -f new.cpio a.lz4 2>/dev/null; lz4 -l -12 -f new.cpio b.lz4 2>/dev/null; ls -la a.lz4 b.lz4 rd.lz4; lz4 -dc b.lz4 | cmp - new.cpio && echo roundtrip-ok' || { echo 'repacking failed'; exit 1; }

# Assemble the image as a file.
python3 - $W $O <<'P'
import struct,sys,hashlib
W,O=sys.argv[1:]; b=bytearray(open(W+'/cur.img','rb').read()); r=open(W+'/b.lz4','rb').read()
orig=struct.unpack('>Q',b[-64+12:-64+20])[0]; assert len(b)==8388608 and 4096+len(r)<=orig
new=bytearray(b); new[4096:orig]=b'\0'*(orig-4096); new[4096:4096+len(r)]=r; new[12:16]=struct.pack('<I',len(r))
open(O+'/init_boot_a.current.img','wb').write(b); open(O+'/init_boot_a.fast.img','wb').write(new)
h=lambda x:hashlib.sha256(x).hexdigest(); print('current',h(b)); print('fast   ',h(new))
diff=[i for i in range(4096) if b[i]!=new[i]]; print('header bytes changed',diff,'tail same',b[orig:]==new[orig:])
open(O+'/flash.sh','w').write(f'''#!/bin/sh
# usage: flash.sh fast|current   Writes only init_boot_a, verifies before and after.
set -e
cd {O}; case "$1" in fast|current) ;; *) echo "usage: $0 fast|current"; exit 2;; esac
D=/dev/$(basename "$(dirname "$(grep -lx PARTNAME=init_boot_a /sys/class/block/*/uevent)")")
[ -b "$D" ] && [ "$(blockdev --getsize64 $D)" = 8388608 ]
echo "{h(b)}  init_boot_a.current.img
{h(new)}  init_boot_a.fast.img" | sha256sum -c
dd if=init_boot_a.$1.img of=$D bs=1M conv=fsync
echo 3 > /proc/sys/vm/drop_caches
cmp init_boot_a.$1.img $D && echo WRITTEN-AND-VERIFIED $1
''')
P
chmod 700 $O/flash.sh; sh -n $O/flash.sh && ls -la $O
