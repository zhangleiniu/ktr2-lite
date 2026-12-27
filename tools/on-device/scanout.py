# Reads the framebuffer currently on screen (plane 37) and writes a PPM. Read-only.
import fcntl, struct, os, mmap, sys
fd = os.open('/dev/dri/card0', os.O_RDWR | os.O_CLOEXEC)
def io(n, b):
    b = bytearray(b); fcntl.ioctl(fd, n, b); return b
fb = struct.unpack('6IQ', io(0xC02064B6, struct.pack('6IQ', 37, 0, 0, 0, 0, 0, 0)))[2]
_, w, h, pitch, bpp, depth, handle = struct.unpack('7I', io(0xC01C64AD, struct.pack('7I', fb, 0, 0, 0, 0, 0, 0)))
p = struct.unpack('IIi', io(0xC00C642D, struct.pack('IIi', handle, os.O_CLOEXEC, -1)))[2]
m = mmap.mmap(p, pitch * h, mmap.MAP_SHARED, mmap.PROT_READ)
try: fcntl.ioctl(p, 0x40086200, struct.pack('Q', 1))
except OSError: pass
d = m[:]
try: fcntl.ioctl(p, 0x40086200, struct.pack('Q', 5))
except OSError: pass
out = bytearray(w * h * 3)
px = b''.join(d[y * pitch:y * pitch + w * 4] for y in range(h))
out[0::3], out[1::3], out[2::3] = px[2::4], px[1::4], px[0::4]
open(sys.argv[1], 'wb').write(b'P6 %d %d 255\n' % (w, h) + out)
print('fb', fb, w, h, pitch, bpp)
