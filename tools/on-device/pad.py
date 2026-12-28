# Injects KT Controller events. usage: pad.py right a wait2 menu+start ls_down+wait1 ...
# menu is Fn, home opens RetroArch's menu; see docs/CONTROLS.md.
# If a program has taken the controller for itself, the events go through its file, which must be open for writing.
import ctypes, fcntl, glob, os, struct, sys, time
K = dict(a=0x130, b=0x131, x=0x133, y=0x134, l1=0x136, r1=0x137, l2b=0x138, r2b=0x139, select=0x13a, start=0x13b, l3=0x13d, r3=0x13e, home=172, menu=139)
A = dict(ls_left=(0, 0), ls_right=(0, 255), ls_up=(1, 0), ls_down=(1, 255), r2=(9, 255), l2=(10, 255))
H = dict(left=(16, -1), right=(16, 1), up=(17, -1), down=(17, 1))
for n in glob.glob('/sys/class/input/event*/device/name'):
    if open(n).read().strip() == 'KT Controller': dev = '/dev/input/' + n.split('/')[4]
own = open(dev, 'wb', buffering=0)
def target():
    try:
        fcntl.ioctl(own, 0x40044590, 1); fcntl.ioctl(own, 0x40044590, 0)
        return own
    except OSError: pass  # taken by another program
    for link in glob.glob('/proc/[0-9]*/fd/*'):
        try:
            _, _, pid, _, fd = link.split('/')
            if os.path.basename(os.readlink(link)) != os.path.basename(dev): continue
            n = ctypes.CDLL(None).syscall(438, os.pidfd_open(int(pid)), int(fd), 0)  # pidfd_getfd
            fcntl.ioctl(n, 0x40044590, 0); fcntl.ioctl(n, 0x40044590, 1)  # fails unless this is the file that has it
            return os.fdopen(n, 'wb', buffering=0)
        except OSError: pass
    return own
f = own
def ev(t, c, v): f.write(struct.pack('llHHi', 0, 0, t, c, v) + struct.pack('llHHi', 0, 0, 0, 0, 0))
for tok in sys.argv[1:]:
    if tok.startswith('wait'): time.sleep(float(tok[4:])); continue
    ks, f = tok.split('+'), target()
    hold = sum(float(k[4:]) for k in ks if k.startswith('wait')) or 0.08
    ks = [k for k in ks if not k.startswith('wait')]
    for k in ks: ev(3, *(H | A)[k]) if k in H | A else ev(1, K[k], 1); time.sleep(0.05)
    time.sleep(hold)
    for k in reversed(ks): ev(3, (H | A)[k][0], 128 if k[:3] == 'ls_' else 0) if k in H | A else ev(1, K[k], 0)
    time.sleep(0.25)
