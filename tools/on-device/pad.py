# Injects KT Controller events. usage: pad.py right a wait2 select+start ...
import struct, sys, time, glob
K = dict(a=0x130, b=0x131, x=0x133, y=0x134, l1=0x136, r1=0x137, l2b=0x138, r2b=0x139, select=0x13a, start=0x13b, l3=0x13d, r3=0x13e, home=172, menu=139)
H = dict(left=(16, -1), right=(16, 1), up=(17, -1), down=(17, 1))
for n in glob.glob('/sys/class/input/event*/device/name'):
    if open(n).read().strip() == 'KT Controller': dev = '/dev/input/' + n.split('/')[4]
f = open(dev, 'wb', buffering=0)
def ev(t, c, v): f.write(struct.pack('llHHi', 0, 0, t, c, v) + struct.pack('llHHi', 0, 0, 0, 0, 0))
for tok in sys.argv[1:]:
    if tok.startswith('wait'): time.sleep(float(tok[4:])); continue
    ks = tok.split('+')
    for k in ks: ev(3, *H[k]) if k in H else ev(1, K[k], 1); time.sleep(0.05)
    time.sleep(0.08)
    for k in reversed(ks): ev(3, H[k][0], 0) if k in H else ev(1, K[k], 0)
    time.sleep(0.25)
