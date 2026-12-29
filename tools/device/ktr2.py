#!/usr/bin/env python3
"""Controls the handheld through its USB serial console, as root. macOS and Linux.

The root password is read from the file named by KTR2_PASSWORD_FILE, or from
private/root-password.txt in this repository (ignored by git). It is never printed.
Needs Python 3.9 or later and no other packages.
"""
import argparse
import base64
import contextlib
import fcntl
import hashlib
import http.server
import io
import os
import plistlib
import re
import select
import shlex
import socket
import struct
import subprocess
import sys
import tarfile
import tempfile
import termios
import threading
import time
import tty
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ON_DEVICE = REPO / 'tools/on-device'
USB_ID = (0x1d6b, 0x0102)
PROMPT = r'[#$] \s*$'
NAME = r'[\w.-]+'
DAEMONS = {'boostd': '', 'inputd': '', 'powerbuttond': '--enable-poweroff'}  # and the arguments they start with


class ConsoleError(Exception):
    """The console could not be used. `status` becomes the exit status."""

    def __init__(self, message, status):
        super().__init__(message)
        self.status = status


def find_port():
    """Returns the serial port of the handheld, or None."""
    if sys.platform == 'darwin':
        # ioreg fails now and then while a device is being removed; callers look again.
        result = subprocess.run(['ioreg', '-a', '-l', '-r', '-c', 'IOUSBHostDevice'], stdout=subprocess.PIPE)
        listing = result.stdout if result.returncode == 0 else b''

        def ports(node, owner=None):
            if 'idVendor' in node:
                owner = (node['idVendor'], node.get('idProduct'))
            if owner == USB_ID and 'IOCalloutDevice' in node:
                yield node['IOCalloutDevice']
            for child in node.get('IORegistryEntryChildren', []):
                yield from ports(child, owner)
        return next((p for n in (plistlib.loads(listing) if listing else []) for p in ports(n)), None)
    for port in sorted(Path('/sys/class/tty').glob('ttyACM*')):
        usb = (port / 'device').resolve().parent
        try:
            found = tuple(int((usb / f).read_text(), 16) for f in ('idVendor', 'idProduct'))
        except OSError:
            continue
        if found == USB_ID:
            return f'/dev/{port.name}'
    return None


class Port:
    def __init__(self, path):
        self.fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        try:
            tty.setraw(self.fd, termios.TCSANOW)  # keeps input that has already arrived
            mode = termios.tcgetattr(self.fd)
            mode[2] |= termios.CLOCAL | termios.CREAD
            mode[4] = mode[5] = termios.B115200
            termios.tcsetattr(self.fd, termios.TCSANOW, mode)
            try:
                fcntl.ioctl(self.fd, termios.TIOCMBIS, struct.pack('i', termios.TIOCM_DTR | termios.TIOCM_RTS))
            except OSError:
                pass  # a pseudo-terminal, in the tests
        except BaseException:
            os.close(self.fd)
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        os.close(self.fd)

    def read(self, seconds):
        """Returns what arrives within the time; b'' if nothing does."""
        if not select.select([self.fd], [], [], seconds)[0]:
            return b''
        data = os.read(self.fd, 1 << 16)
        if not data:
            raise ConsoleError('the console was disconnected', 5)
        return data

    def write(self, text):
        data = text.encode()
        while data:
            if not select.select([], [self.fd], [], 3)[1]:
                raise ConsoleError('the console does not accept input', 5)
            data = data[os.write(self.fd, data):]

    def wait(self, pattern, seconds):
        """Reads until the end of the output matches. Returns all of it, matching or not."""
        data, end = bytearray(), time.monotonic() + seconds
        while (left := end - time.monotonic()) > 0:
            if new := self.read(left):
                data += new
                # Every pattern is expected at the end, so large outputs are not searched repeatedly.
                if re.search(pattern, data[-2000:].decode(errors='replace')):
                    break
        return data.decode(errors='replace')


def password():
    path = Path(os.environ.get('KTR2_PASSWORD_FILE') or REPO / 'private/root-password.txt')
    try:
        return path.read_text().strip()
    except OSError as error:
        raise ConsoleError(f'cannot read the root password: {path}: {error.strerror}', 4) from None


def execute(command, timeout=30, port=None):
    """Runs a shell script on the handheld. Returns its output and exit status."""
    path = port or find_port()
    if not path:
        raise ConsoleError('no console: the handheld is not connected', 3)
    with Port(path) as p:
        while p.read(0.05):
            pass
        p.write('\r')
        text = p.wait(r'(login:|Password:|[#$] )\s*$', 8)
        if re.search(r'login:\s*$', text):
            p.write('root\r')
            text = p.wait(r'Password:\s*$', 6)
        if re.search(r'Password:\s*$', text):
            p.write(password() + '\r')
            text = p.wait(r'(incorrect|login:|[#$] )\s*$', 10)
            if re.search(r'(incorrect|login:)\s*$', text):
                raise ConsoleError('login failed', 4)
        if not re.search(PROMPT, text):
            raise ConsoleError(f'no prompt: {text[-300:]!r}', 5)
        # Base64 avoids quoting and echo problems; the markers are split so the echo cannot match.
        script = base64.b64encode(command.encode()).decode()
        p.write('stty -echo cols 400\r')
        p.wait(PROMPT, 4)
        p.write("echo KTR2'_BEGIN'; echo '")
        for i in range(0, len(script), 200):
            p.write(script[i:i + 200])
            time.sleep(0.015)
        p.write("' | base64 -d | bash 2>&1; echo KTR2'_END' $?\r")
        text = p.wait(r'KTR2_END \d+\r?\n', timeout)
    match = re.search(r'KTR2_BEGIN\r?\n(.*)KTR2_END (\d+)\r?\n', text, re.S)
    if not match:
        raise ConsoleError(f'timeout or partial output:\n{text}', 6)
    return match[1].replace('\r', ''), int(match[2])


def archive(items):
    """Returns shell-ready base64 of a .tar.gz with (path, name) items, without owner or macOS metadata."""
    def clean(info):
        info.uid = info.gid = 0
        info.uname = info.gname = ''
        return None if os.path.basename(info.name) in ('.DS_Store', '__pycache__') else info
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode='w:gz', format=tarfile.GNU_FORMAT) as tar:
        for path, name in items:
            tar.add(path, name, filter=clean)
    return base64.b64encode(buffer.getvalue()).decode()


def run_script(script, uploads=(), variables=None, out_dir=None, timeout=60, port=None):
    """Runs a local script with files uploaded to /run/ktr2/tools. Returns its output and exit status."""
    command = 'mkdir -p /run/ktr2/tools\n'
    for item in uploads:
        item = Path(item).resolve()
        command += f'echo {archive([(item, item.name)])} | base64 -d | tar -xzf - -C /run/ktr2/tools || exit 1\n'
    for name, value in (variables or {}).items():
        command += f'{name}={shlex.quote(value)}\n'
    command += Path(script).read_text().replace('\r', '')
    output, status = execute(command, timeout, port)
    if out_dir:
        Path(out_dir).mkdir(parents=True, exist_ok=True)
        for name, data in re.findall(rf'FILE:({NAME}):(.*?):END', output, re.S):
            if name not in ('.', '..'):
                (Path(out_dir) / name).write_bytes(base64.b64decode(data))
    return re.sub(rf'FILE:({NAME}):.*?:END', r'[\1]', output, flags=re.S), status


DEPLOY_LITE = r'''set -e
L=/run/media/steam/lite; R=$L/rootfs; T=$(mktemp -d /run/ktr2/lite.XXXX)
if [ ! -d $R ]; then # no trial root: change the system itself
  R=; trap "sync; mount -o remount,ro /" EXIT; mount -o remount,rw /
fi
echo __ARCHIVE__ | base64 -d | tar -xzf - -C $T
cd $T
find . -type f > /run/ktr2/lite.files
while read f; do
  sed -i 's/\r$//' $f; m=644
  case "$(head -n1 $f | tr -d '\0')" in
    '#!'*python3) python3 -c 'import ast, sys; ast.parse(open(sys.argv[1]).read())' $f; m=755 ;;
    '#!'*) /bin/busybox sh -n $f; m=755 ;;
  esac
  case $f in ./lite-mount.sh) d=$L/lite-mount.sh; mkdir -p $L ;; *) d=$R/$f ;; esac
  mkdir -p $(dirname $d); cp $f $d.new; chown 0:0 $d.new; chmod $m $d.new; mv -f $d.new $d; echo "$m $f"
done < /run/ktr2/lite.files
cd /; rm -r $T /run/ktr2/lite.files
H=$L/home; mkdir -p $H; chown 1000:1000 $H; chmod 755 $H
'''

DEPLOY_BASE = r'''set -e
B=/run/media/steam/.ktr2/debug/before-__NAME__; T=/run/ktr2/deploy-__NAME__
mkdir -p $B $T
echo __ARCHIVE__ | base64 -d | tar -xzf - -C $T
for f in __FILES__; do
  sed -i 's/\r$//' $T/$f
  case "$(head -n1 $T/$f | tr -d '\0')" in
    '#!'*python3) python3 -c 'import ast, sys; ast.parse(open(sys.argv[1]).read())' $T/$f ;;
    '#!'*) /bin/busybox sh -n $T/$f ;;
  esac
  if [ -e /$f ] && [ ! -e $B/$f ]; then mkdir -p $B/$(dirname $f); cp -p /$f $B/$f; fi
done
sync; echo backup-ok
trap "sync; mount -o remount,ro /" EXIT
mount -o remount,rw /
for f in __FILES__; do
  m=644; case "$(head -c2 $T/$f)" in '#!') m=755 ;; esac
  cp $T/$f /$f.new; chown 0:0 /$f.new; chmod $m /$f.new; cmp $T/$f /$f.new; mv -f /$f.new /$f
done
sync; mount -o remount,ro /; trap - EXIT
for f in __FILES__; do cmp $T/$f /$f; echo installed /$f; done
grep ' / ' /proc/mounts | cut -c1-60
'''

# The root of ES-DE may have been renamed by install-root, so it is found through /proc.
REBOOT = r'''P=$(pgrep -x es-de) || { echo 'ES-DE is not running'; exit 1; }
tr "\0" "\n" < /proc/$P/environ | grep -E "^[A-Z_0-9]+=" > /run/ktr2/lite.env; chmod 644 /run/ktr2/lite.env
printf "%s\n" "set -a; while IFS= read -r l; do export \"\$l\"; done < /run/ktr2/lite.env" "sleep 1; exec shutdown -r now" > /tmp/rb.sh
(setsid nohup chroot /proc/$P/root setpriv --reuid=1000 --regid=1000 --clear-groups bash /tmp/rb.sh >/dev/null 2>&1 &)
echo queued
'''


def deploy_lite(port=None):
    overlay = REPO / 'rootfs-lite-overlay'
    items = [(p, p.name) for p in sorted(overlay.iterdir()) if p.is_dir()]
    items.append((REPO / 'device/lite-mount.sh', 'lite-mount.sh'))
    return execute(DEPLOY_LITE.replace('__ARCHIVE__', archive(items)), 40, port)


def deploy_base(name, files, port=None):
    overlay = REPO / 'rootfs-overlay'
    if not re.fullmatch(NAME, name) or name in ('.', '..'):
        raise ConsoleError(f'invalid backup name: {name}', 2)
    for file in files:
        if not re.fullmatch(r'[\w./@+-]+', file) or '..' in file.split('/') or not (overlay / file).is_file() \
                or file.startswith('/'):
            raise ConsoleError(f'not a file in rootfs-overlay/: {file}', 2)
        if os.path.normpath(file) == 'etc/ktr2-local-login':
            raise ConsoleError('etc/ktr2-local-login would disable the USB console login', 2)
    command = DEPLOY_BASE.replace('__NAME__', name).replace('__FILES__', ' '.join(files))
    return execute(command.replace('__ARCHIVE__', archive([(overlay / f, f) for f in files])), 40, port)


@contextlib.contextmanager
def serve(folder, names, device_ip):
    """Serves the named files over HTTP to the handheld only. Yields the URL."""
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            name = self.path[1:]
            if self.client_address[0] != device_ip or name not in names:
                return self.send_error(404)
            with open(Path(folder) / name, 'rb') as file:
                self.send_response(200)
                self.send_header('Content-Length', str(os.fstat(file.fileno()).st_size))
                self.end_headers()
                while chunk := file.read(1 << 20):
                    self.wfile.write(chunk)

        def log_message(self, *_):
            pass
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.connect((device_ip, 9))  # sends nothing; finds the address facing the handheld
        address = probe.getsockname()[0]
    with http.server.ThreadingHTTPServer((address, 0), Handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            yield f'http://{address}:{server.server_port}'
        finally:
            server.shutdown()


def device_address(port=None):
    output, _ = execute('ip -4 -o addr show wlan0', 20, port)
    match = re.search(r'inet ([\d.]+)/', output)
    if not match:
        raise ConsoleError('the handheld has no Wi-Fi connection', 3)
    return match[1]


def flash_userdata(image, mode, port=None):
    image = Path(image).resolve()
    digest = (image.parent / 'SHA256SUMS').read_text().split()[0]
    with serve(image.parent, (image.name,), device_address(port)) as url:
        return run_script(ON_DEVICE / 'flash-userdata.sh', [ON_DEVICE / 'flash-userdata.py'],
                          {'URL': url, 'SUM': digest, 'MODE': mode}, timeout=1800, port=port)


def install_root(folder, port=None):
    folder = Path(folder)
    names = ('lite-rootfs.tar.gz', 'lite-mount.sh')
    sums = (folder / 'SHA256SUMS').read_text().strip()
    if sorted(line.split()[-1] for line in sums.splitlines()) != sorted(names):
        raise ConsoleError(f'unexpected contents in {folder}/SHA256SUMS', 2)
    with serve(folder, names, device_address(port)) as url:
        return run_script(ON_DEVICE / 'install-root.sh', variables={'MODE': 'install', 'URL': url, 'SUMS': sums},
                          timeout=3600, port=port)


def deploy_es_de(official, port=None):
    script = ON_DEVICE / 'install-es-de.sh'
    if official:
        return run_script(script, variables={'VARIANT': 'official'}, port=port)
    folder = REPO / 'out/bin'
    digest = hashlib.sha256((folder / 'es-de').read_bytes()).hexdigest()
    with serve(folder, ('es-de',), device_address(port)) as url:
        return run_script(script, variables={'URL': url, 'SUM': digest}, port=port)


def deploy_graphics(official, port=None):
    script = ON_DEVICE / 'install-graphics.sh'
    if official:
        return run_script(script, variables={'VARIANT': 'official'}, port=port)
    folder, names = REPO / 'out/bin', ('gamescope', 'libvulkan_panfrost.so')
    sums = '\n'.join(f'{hashlib.sha256((folder / n).read_bytes()).hexdigest()}  {n}' for n in names)
    with serve(folder, names, device_address(port)) as url:
        return run_script(script, variables={'URL': url, 'SUMS': sums}, timeout=90, port=port)


def boot_watch(seconds, find=find_port):
    """Reads the console from the moment it reappears until it offers a login, so early boot never
    blocks on it. Start it before or during a reboot. Returns whether the login appeared."""
    start, left = time.monotonic(), False

    def elapsed():
        return time.monotonic() - start
    while elapsed() < seconds:
        path = find()
        if not path or not left:
            if not path and not left:
                left = True
                print(f'gone +{elapsed():.0f}s', flush=True)
            time.sleep(0.2)
            continue
        try:
            with Port(path) as p:
                print(f'open +{elapsed():.0f}s', flush=True)
                p.wait(r'(Password|login): *$', seconds - elapsed())
                if elapsed() < seconds:
                    print(f'login +{elapsed():.0f}s', flush=True)
                    return True
        except (OSError, termios.error, ConsoleError) as error:
            print(f'port: {error}', flush=True)
            time.sleep(0.3)
    print('no login prompt')
    return False


def show(result):
    output, status = result
    print(output, end='' if output.endswith('\n') else '\n', flush=True)
    if status:
        print(f'[remote exit {status}]', file=sys.stderr)
    return status


def play(words, port=None):
    """Runs tools/on-device/play.py and saves its picture to out/play/."""
    waits = sum(float(w) for word in words for w in re.findall(r'(?:wait|change)([\d.]+)', word))
    waits += float(words[1]) if words[0] == 'fps' and len(words) > 1 else 0
    if words[0] == 'start':  # an old picture must not be taken for a new one
        for old in (REPO / 'out/play').glob('step-*.jpg'):
            old.unlink()
    script = 'python3 -B /run/ktr2/tools/play.py ' + shlex.join(words)
    with tempfile.NamedTemporaryFile('w', suffix='.sh') as file:
        file.write(script)
        file.flush()
        for attempt in range(20):
            try:
                output, status = run_script(file.name, [ON_DEVICE / f for f in ('play.py', 'pad.py', 'scanout.py')],
                                            out_dir=REPO / 'out/play', timeout=75 + waits, port=port)
                break
            except BlockingIOError:  # another command uses the console
                if attempt == 19:
                    raise
                time.sleep(1)
    return re.sub(r'\[(step-\d+\.jpg)\]', lambda m: f'picture: {REPO / "out/play" / m[1]}', output), status


def variable(text):
    name, equals, value = text.partition('=')
    if not equals or not re.fullmatch(r'[A-Za-z_]\w*', name):
        raise argparse.ArgumentTypeError('expected NAME=value')
    return name, value


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--port', help='serial port; default: found by its USB id')
    commands = parser.add_subparsers(dest='action', required=True, metavar='command')

    def add(name, text):
        return commands.add_parser(name, help=text, description=text)
    c = add('exec', 'run one shell command')
    c.add_argument('command')
    c.add_argument('--timeout', type=float, default=30)
    c = add('run', 'run a local shell script, for example from tools/on-device/')
    c.add_argument('script')
    c.add_argument('--upload', action='append', default=[], metavar='PATH',
                   help='file or directory to place in /run/ktr2/tools; repeatable')
    c.add_argument('--var', action='append', default=[], type=variable, metavar='NAME=value',
                   help='shell variable for the script; repeatable')
    c.add_argument('--out', metavar='DIR', help='save the files that the script returns here')
    c.add_argument('--timeout', type=float, default=60)
    c = add('play', 'start a game and play it step by step, with a picture after each step; "play help" lists the commands')
    c.add_argument('words', nargs='+', metavar='command')
    c = add('deploy-es-de', 'compile ES-DE with our patches in the build container and install it over Wi-Fi into the trial root')
    c.add_argument('--official', action='store_true', help='go back to the official program')
    c = add('deploy-graphics', 'install gamescope and PanVK from out/bin over Wi-Fi and restart the session')
    c.add_argument('--official', action='store_true', help='go back to the original program')
    add('deploy-lite', 'install rootfs-lite-overlay/ into the trial root, or into the system if there is none')
    c = add('deploy-base', 'install files from rootfs-overlay/ into the base system, with backup')
    c.add_argument('name', help='name of the backup; an existing backup is not overwritten')
    c.add_argument('files', nargs='+', help='for example etc/init.d/ktr2-rcS')
    for daemon in DAEMONS:
        add(f'deploy-{daemon}', f'compile ktr2_{daemon}.c in the build container and install it, with backup')
    c = add('install-root', 'install a built root over Wi-Fi as trial root for the session and keep the current one; used after a reboot')
    c.add_argument('folder', nargs='?', default=REPO / 'out/lite-root', help='default: out/lite-root')
    add('rollback-root', 'swap the trial root with the previous one, or stop using it; used after a reboot')
    c = add('flash-userdata', 'replace the installed system by an image, from the running trial root; '
                              'without --write it only checks')
    c.add_argument('image', nargs='?', default=REPO / 'out/image/userdata.simg', help='default: out/image/userdata.simg')
    c.add_argument('--write', action='store_true', help='ERASE the installed system, write and restart')
    c = add('boot-watch', 'read the console during a boot until the login appears')
    c.add_argument('--timeout', type=float, default=110)
    add('reboot-report', 'reboot as the ES-DE menu does, then print the boot timeline')
    a = parser.parse_args(arguments)

    try:
        if a.action == 'exec':
            return show(execute(a.command, a.timeout, a.port))
        if a.action == 'run':
            return show(run_script(a.script, a.upload, dict(a.var), a.out, a.timeout, a.port))
        if a.action == 'play':
            return show(play(a.words, a.port))
        if a.action == 'deploy-lite':
            return show(deploy_lite(a.port))
        if a.action == 'deploy-base':
            return show(deploy_base(a.name, a.files, a.port))
        if (daemon := a.action.removeprefix('deploy-')) in DAEMONS:
            if status := subprocess.run([REPO / 'tools/build/compile.sh', daemon]).returncode:
                return status
            return show(run_script(ON_DEVICE / 'install-daemon.sh', [REPO / f'out/bin/ktr2-{daemon}'],
                                   variables={'NAME': daemon, 'ARGS': DAEMONS[daemon]}, timeout=50, port=a.port))
        if a.action == 'deploy-es-de':
            if not a.official and (status := subprocess.run([REPO / 'tools/build/build-es-de.sh']).returncode):
                return status
            return show(deploy_es_de(a.official, a.port))
        if a.action == 'deploy-graphics':
            return show(deploy_graphics(a.official, a.port))
        if a.action == 'install-root':
            return show(install_root(a.folder, a.port))
        if a.action == 'flash-userdata':
            return show(flash_userdata(a.image, 'write' if a.write else 'check', a.port))
        if a.action == 'rollback-root':
            return show(run_script(ON_DEVICE / 'install-root.sh', variables={'MODE': 'rollback'}, port=a.port))
        find = (lambda: a.port if os.path.exists(a.port) else None) if a.port else find_port
        if a.action == 'boot-watch':
            return 0 if boot_watch(a.timeout, find) else 1
        if status := show(execute(REBOOT, 20, a.port)):
            return status
        if not boot_watch(75, find):
            return 1
        return show(run_script(ON_DEVICE / 'boot-report.sh', timeout=40, port=a.port))
    except (ConsoleError, OSError, termios.error) as error:
        print(f'ktr2.py: {error}', file=sys.stderr)
        return getattr(error, 'status', 1)


if __name__ == '__main__':
    sys.exit(main())
