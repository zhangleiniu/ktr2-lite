"""Measures frame rate, battery power, GPU load and temperature at fixed GPU clocks. Runs on the device; see docs/DEVELOPMENT.md.

power.py CLOCKS [seconds=8] [rounds=1] [load=PLACE] [settle=2] [csv=FILE]

CLOCKS are MHz separated by commas, "auto" leaves the clock to ktr2-boostd. With "load", each measurement starts from
that place of the game that "ktr2.py play" runs; without it the screen is measured as it is. The order is reversed in every other
round, so that warming up does not favour one clock. The charger is switched off meanwhile, so the battery supplies
everything although USB is connected; charger and clock setting are restored at the end.
"""
import fcntl, os, re, shutil, signal, struct, subprocess, sys, threading, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play

BATTERY, CHARGER = '/sys/class/power_supply/battery', '/proc/mtk_battery_cmd/en_power_path'
CONF = '/run/ktr2/perf.conf'


def read(path):
    with open(path) as f:
        return f.read()


def write(path, text):
    with open(path, 'w') as f:
        f.write(text)


def boostd(conf):
    write(CONF, conf)
    subprocess.run(['busybox', 'killall', '-USR1', 'ktr2-boostd'], check=True)


def clock(original, mhz):
    if mhz == 'auto':
        return original
    return re.sub(r'(?m)^gpu_mhz=.*', f'gpu_mhz={mhz}', re.sub(r'(?m)^gpu_level=.*', 'gpu_level=manual', original))


def load(name):
    s = play.in_game()
    file = play.json.load(open(play.place(s, name) + '.path'))
    shutil.copy(play.place(s, name), file)
    os.chown(file, 1000, 1000)
    play.pause(False)
    play.ask('LOAD_STATE', False)


def game_frames():
    """Number of pictures the game has drawn, from PANVK_FPS_LOG=1."""
    try:
        with open(f'{play.RUN}/game.log', 'rb') as f:
            f.seek(max(0, os.path.getsize(f.name) - 4000))
            found = re.findall(rb'fps t_ms=(\d+) .*?total=(\d+)', f.read())
        return tuple(map(int, found[-1])) if found else None
    except OSError:
        return None


class Panel(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.count, self.go = 0, True

    def run(self):
        fd, last = os.open('/dev/dri/card0', os.O_RDWR | os.O_CLOEXEC), None
        while self.go:
            b = bytearray(struct.pack('6IQ', 37, 0, 0, 0, 0, 0, 0))
            fcntl.ioctl(fd, 0xC02064B6, b)
            now = struct.unpack('6IQ', b)[2]
            self.count, last = self.count + (now != last), now
            time.sleep(0.003)
        os.close(fd)


def measure(seconds):
    watts, busy, mhz = [], [], []
    panel, begin, first = Panel(), time.monotonic(), game_frames()
    panel.start()
    while time.monotonic() - begin < seconds:
        watts.append(-int(read(f'{BATTERY}/current_now')) * int(read(f'{BATTERY}/voltage_now')) / 1e12)
        util = read('/proc/mtk_mali/gpu_utilization')
        busy.append(int(re.search(r'ACTIVE=(\d+)', util)[1]))
        mhz.append(int(re.search(r'Freq:\s*(\d+)', read('/proc/gpufreqv2/gpufreq_status'))[1]) / 1000)
        time.sleep(0.1)
    took = time.monotonic() - begin
    panel.go = False
    last, n = game_frames(), len(watts)
    game = (last[1] - first[1]) * 1000 / (last[0] - first[0]) if first and last and last[0] > first[0] else 0
    temps = [int(read(f'/sys/class/thermal/thermal_zone{z}/temp')) / 1000 for z in (2, 1)]
    return [sum(mhz) / n, game, panel.count / took, sum(watts) / n, sum(busy) / n, *temps]


def main(clocks, *options):
    opt = dict(o.split('=', 1) for o in options)
    clocks, seconds = clocks.split(','), float(opt.get('seconds', 8))
    original, charger = read(CONF), read(CHARGER).strip()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
    signal.signal(signal.SIGHUP, lambda *_: sys.exit(1))
    results = open(opt['csv'], 'a') if 'csv' in opt else None
    print('clock  MHz game panel watts load% soc C batt C')
    try:
        write(CHARGER, '0')
        for turn in range(int(opt.get('rounds', 1))):
            for mhz in clocks if turn % 2 == 0 else clocks[::-1]:
                boostd(clock(original, mhz))
                if 'load' in opt:
                    load(opt['load'])
                time.sleep(float(opt.get('settle', 2)))
                row = measure(seconds)
                print(f'{mhz:>5} ' + ' '.join(f'{v:5.2f}' if i == 3 else f'{v:5.1f}' for i, v in enumerate(row)), flush=True)
                if results:
                    results.write(','.join([mhz, *(f'{v:.3f}' for v in row)]) + '\n')
                    results.flush()
    finally:
        write(CHARGER, charger or '1')
        boostd(original)


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(*sys.argv[1:])
