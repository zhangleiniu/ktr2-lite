# Prepares a copy of the current init_boot_a with only /init replaced, by the one that
# tools/build/compile.sh built and tested. It reads the partition and never writes it.
# usage: tools/build/compile.sh init && ktr2.py run build-init.sh --upload out/bin/init --timeout 180
# Result: /run/media/steam/lite/init-boot-<time>/ with both images and flash.sh, which needs a separate decision.
P=$(basename "$(dirname "$(grep -lx PARTNAME=init_boot_a /sys/class/block/*/uevent)")"); [ -b "/dev/$P" ] || { echo 'init_boot_a not found'; exit 1; }
L=/run/media/steam/lite; R=$L/rootfs; W=$L/ktr2-build; O=$L/init-boot-$(date +%Y%m%d-%H%M%S)
[ -d $R ] || R=/ # no trial root
rm -rf $W; mkdir -p $W/out $O
cp /run/ktr2/tools/init $W/out/init
$W/out/init --self-test > /dev/null || { echo 'self-test failed, no image made'; exit 1; }
dd if=/dev/$P of=$W/cur.img bs=1M 2>/dev/null
python3 - $W <<'P'
import struct,sys
W=sys.argv[1]; b=open(W+'/cur.img','rb').read(); ks,rs=struct.unpack('<2I',b[8:16]); print('kernel',ks,'ramdisk',rs,'hdr',struct.unpack('<I',b[40:44])[0])
open(W+'/rd.lz4','wb').write(b[4096:4096+rs])
P
chroot $R sh -c 'cd /run/media/steam/lite/ktr2-build && lz4 -dc rd.lz4 > rd.cpio && ls -la rd.cpio out/init'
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
chroot $R sh -c 'cd /run/media/steam/lite/ktr2-build && lz4 -l -12 --favor-decSpeed -f new.cpio a.lz4 2>/dev/null; lz4 -l -12 -f new.cpio b.lz4 2>/dev/null; ls -la a.lz4 b.lz4 rd.lz4; lz4 -dc b.lz4 | cmp - new.cpio && echo roundtrip-ok' || { echo 'repacking failed'; exit 1; }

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
