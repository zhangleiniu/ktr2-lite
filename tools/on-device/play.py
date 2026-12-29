"""Starts a game for testing and plays it step by step. Used through "ktr2.py play"; see docs/DEVELOPMENT.md.

start SYSTEM/GAME [core=NAME] [load=NAME] [env=A=1,B=0] [cfg=A=1,B=0]   start a game directly, without the menu of
                ES-DE; "env" sets environment variables for it, "cfg" settings of RetroArch, both for this test only
do KEY...       press keys as in pad.py, at most 4; "wait5" lets the game run for 5 seconds,
                "change20" until the picture changes, at most 20 seconds
fps [SECONDS]   count the pictures per second on the panel
save NAME, load NAME   keep a place in the game and return to it
status, stop
menu KEY...     press keys in ES-DE or the handheld settings; refused while a game runs

The game is paused between the commands. Its saves and states are kept apart from the owner's.
"""
import base64, fcntl, glob, json, os, re, shutil, signal, socket, struct, subprocess, sys, time

TOOLS, RUN = os.path.dirname(os.path.abspath(__file__)), '/run/ktr2/play'
HOME = '/run/media/steam/lite/home'
OWN = f'{HOME}/.cache/ktr2-play'  # saves and states of tests
CORES = dict(gba='mgba', gb='gambatte', gbc='gambatte', nes='fceumm', snes='snes9x', psx='pcsx_rearmed', ps2='armsx2', psp='ppsspp',
             gc='dolphin', wii='dolphin', dreamcast='flycast', n64='mupen64plus_next', nds='melonds', megadrive='genesis_plus_gx',
             dos='dosbox_pure')
MAX_KEYS, IDLE = 4, 900
CELLS_X, CELLS_Y = 90, 60


class Refused(Exception):
    pass


def check_keys(tokens):
    keys = [t for t in tokens if not re.fullmatch(r'(wait|change)[\d.]+', t)]
    if len(keys) > MAX_KEYS:
        raise Refused(f'{len(keys)} keys at once. Press at most {MAX_KEYS}, look at the picture, then decide on the next ones.')
    return tokens


def cells(ppm):
    """A coarse grey copy of the screen, to compare screens."""
    head, data = ppm.split(b'\n', 1)  # as scanout.py writes it: P6 width height 255
    w, h = map(int, head.split()[1:3])
    out = bytearray()
    for y in range(CELLS_Y):
        for x in range(CELLS_X):
            total = 0
            for dy, dx in ((1, 1), (1, 3), (3, 1), (3, 3)):
                i = ((y * 4 + dy) * h // (CELLS_Y * 4) * w + (x * 4 + dx) * w // (CELLS_X * 4)) * 3
                total += data[i] + data[i + 1] + data[i + 2]
            out.append(total // 12)
    return bytes(out)


def changed(a, b):
    return sum(abs(p - q) > 16 for p, q in zip(a, b))


def advice(steps, keys, screen):
    """What the picture alone does not tell: nothing happened, or the game is going in circles."""
    if max(screen) - min(screen) <= 16:
        return ['THE SCREEN IS EMPTY, probably loading. Use "do wait5" before pressing anything.']
    lines, before = [], steps[-1] if steps else None
    if before and keys and changed(before['screen'], screen) <= 3:
        lines.append(f'NOTHING CHANGED after {" ".join(keys)}. Wait longer, or the key does nothing here.')
    seen = [s for s in steps[:-1] if changed(s['screen'], screen) <= 3]
    if seen and not lines:
        tried = [' '.join(b['keys']) for a, b in zip(steps, steps[1:]) if changed(a['screen'], screen) <= 3 and b['keys']]
        lines.append(f'SAME SCREEN as after step {", ".join(str(s["n"]) for s in seen[-3:])}: going in circles. '
                     f'Already tried here: {"; ".join(dict.fromkeys(tried))}. Choose something else.')
    return lines


# --- The running system -----------------------------------------------------------------------

def out(*command):
    return subprocess.run(command, capture_output=True, text=True).stdout.strip()


def alive(pid):
    try:
        return open(f'/proc/{pid}/stat').read().rsplit(')', 1)[1].split()[0] != 'Z'
    except OSError:
        return False


def session():
    try:
        s = json.load(open(f'{RUN}/session.json'))
    except (OSError, ValueError):
        return None
    return s if alive(s['watcher']) and not os.path.exists(f'{RUN}/ended') else None


def others():
    """Games that were not started by this tool: children of ES-DE, or any RetroArch."""
    if session():
        return ''
    es = out('pgrep', '-x', 'es-de').split()
    children = out('ps', '-o', 'args=', '--ppid', es[0]) if es else ''
    found = [c for c in children.splitlines() if 'ktr2-settings' not in c and '<defunct>' not in c]
    return '\n'.join(found) or out('pgrep', '-af', 'retroarch .*-L ')


def ask(command, answer=True):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.settimeout(1)
        s.sendto(command.encode(), ('127.0.0.1', 55355))
        try:
            return s.recv(4096).decode(errors='replace') if answer else ''
        except OSError:
            return ''


def pause(on):
    for _ in range(5):
        state = ask('GET_STATUS')
        if ('PAUSED' in state) == on or not state:
            return bool(state)
        ask('PAUSE_TOGGLE', False)
        time.sleep(0.25)
    return False


def screen():
    subprocess.run([sys.executable, f'{TOOLS}/scanout.py', f'{RUN}/s.ppm'], stdout=subprocess.DEVNULL, check=True)
    return cells(open(f'{RUN}/s.ppm', 'rb').read())


def settle(seconds=2.5):
    """Waits until the picture stands still, but not for long: many never do."""
    end, last = time.monotonic() + seconds, screen()
    while time.monotonic() < end:
        time.sleep(0.2)
        now = screen()
        if changed(last, now) <= 3:
            return now
        last = now
    return last


def picture(name):
    root = '/run/media/steam/lite/rootfs'
    root = root if os.path.isdir(root) else '/'
    shutil.copy(f'{RUN}/s.ppm', f'{root}/tmp/play.ppm')
    subprocess.run(['chroot', root, 'convert', '/tmp/play.ppm', '-rotate', '270', '-resize', '810x', '-quality', '70', '/tmp/play.jpg'], check=True)
    print(f'FILE:{name}.jpg:{base64.b64encode(open(f"{root}/tmp/play.jpg", "rb").read()).decode()}:END')
    for e in ('ppm', 'jpg'):
        os.remove(f'{root}/tmp/play.{e}')


def report(keys):
    """Pictures the screen, pauses, compares with earlier steps and remembers this one."""
    now = settle()
    s = session()
    if s:
        pause(True)
    path = f'{RUN}/steps.json'
    steps = json.load(open(path)) if os.path.exists(path) else []
    for step in steps:
        step['screen'] = bytes.fromhex(step['screen'])
    n = steps[-1]['n'] + 1 if steps else 1
    for line in advice(steps, keys, now):
        print(line)
    steps = [*steps, dict(n=n, keys=keys, screen=now)][-40:]
    json.dump([{**step, 'screen': step['screen'].hex()} for step in steps], open(path, 'w'))
    print(f'step {n}, {s["game"] + ", paused" if s else "in the menu, not in a game"}')
    picture(f'step-{n:03}')


def press(tokens, still_there):
    for t in check_keys(tokens):
        if not still_there():
            raise Refused(f'the target ended before "{t}"; the remaining keys were not pressed. Use "status".')
        if t.startswith('wait') and '+' not in t:
            time.sleep(float(t[4:]))
        elif t.startswith('change'):
            end, first = time.monotonic() + float(t[6:]), screen()
            while time.monotonic() < end and changed(first, screen()) <= 3:
                time.sleep(0.2)
        else:
            subprocess.run([sys.executable, f'{TOOLS}/pad.py', t], check=True)


def own_system(source, target):
    """The BIOS files and settings as links, but without the memory cards that some cores keep there."""
    os.makedirs(target, exist_ok=True)
    os.chown(target, 1000, 1000)
    for entry in os.scandir(source):
        to = f'{target}/{entry.name}'
        if entry.is_dir(follow_symlinks=False) and target.endswith('/system'):
            own_system(entry.path, to)
        elif not re.match('memcards|sstates|vmu_save', entry.name) and not os.path.lexists(to):
            os.symlink(entry.path, to)


# --- Commands ---------------------------------------------------------------------------------

def start(game, *options):
    opt = dict(o.split('=', 1) for o in options)
    if session():
        raise Refused('a test game is running already; "stop" it first')
    if busy := others():
        raise Refused(f'the owner is playing, nothing was done:\n{busy}')
    system, _, name = game.partition('/')
    rom = f'{HOME}/ROMs/{game}'
    if not name or not os.path.isfile(rom):
        found = [p[len(HOME) + 6:] for p in glob.glob(f'{HOME}/ROMs/{glob.escape(system)}/*')
                 if name.lower() in p.lower() and os.path.isfile(p) and not p.endswith('.bin')]
        if len(found) != 1:
            raise Refused(f'no such game. Games that fit: {"; ".join(sorted(found)) or "none"}')
        game, rom = found[0], f'{HOME}/ROMs/{found[0]}'
    core = opt.get('core') or CORES.get(system)
    if not core:
        raise Refused(f'no core known for {system}; add core=NAME')
    es = out('pgrep', '-x', 'es-de')
    if not es:
        raise Refused('ES-DE is not running; the session is still starting?')
    shutil.rmtree(RUN, ignore_errors=True)
    os.makedirs(RUN)
    for folder in (OWN, f'{OWN}/saves', f'{OWN}/states', f'{OWN}/places'):
        os.makedirs(folder, exist_ok=True)
        os.chown(folder, 1000, 1000)
    own_system(f'{HOME}/.config/retroarch/system', f'{OWN}/system')
    with open(f'{OWN}/test.cfg', 'w') as f:
        f.write(f'network_cmd_enable = "true"\nnetwork_cmd_bind_address = "127.0.0.1"\nconfig_save_on_exit = "false"\n'
                f'savefile_directory = "{OWN}/saves"\nsavestate_directory = "{OWN}/states"\n'
                f'system_directory = "{OWN}/system"\n')
        for name, value in (c.split('=', 1) for c in opt.get('cfg', '').split(',') if c):
            f.write(f'{name} = "{value}"\n')
    os.chmod(f'{OWN}/test.cfg', 0o644)
    env = dict(e.split('=', 1) for e in opt.get('env', '').split(',') if e)
    json.dump(dict(game=game, rom=rom, core=core, es=int(es.split()[0]), env=env), open(f'{RUN}/request.json', 'w'))
    subprocess.Popen([sys.executable, os.path.abspath(__file__), 'watch'], start_new_session=True, stdin=subprocess.DEVNULL,
                     stdout=open(f'{RUN}/watch.log', 'w'), stderr=subprocess.STDOUT)
    for _ in range(60):
        time.sleep(0.5)
        if os.path.exists(f'{RUN}/ended'):
            raise Refused('the game ended at once:\n' + ''.join(open(f'{RUN}/game.log', errors='replace').readlines()[-12:]))
        if ask('GET_STATUS').startswith('GET_STATUS P'):
            break
    else:
        raise Refused('RetroArch does not answer after 30 s; see /run/ktr2/play/game.log, then "stop"')
    if 'load' in opt:
        time.sleep(1)
        return load(opt['load'])
    time.sleep(4)
    if system in ('psx', 'ps2', 'psp'):
        print('Japanese games usually confirm with b (circle), others with a (cross).')
    report([])


def watch():
    """Owns the game, so that ES-DE comes back however the game ends."""
    r = json.load(open(f'{RUN}/request.json'))
    env = dict(e.split('=', 1) for e in open(f'/proc/{r["es"]}/environ').read().split('\0') if '=' in e)
    env.pop('LD_PRELOAD', None)
    env.update(r['env'])
    root = os.readlink(f'/proc/{r["es"]}/root')
    os.kill(r['es'], signal.SIGSTOP)
    try:
        def user():
            os.chroot(root)
            os.chdir('/')
            os.setgroups([])
            os.setgid(1000)
            os.setuid(1000)
        game = subprocess.Popen(['/bin/sh', '-c', 'exec retroarch -v -L "$1" --appendconfig "$2" "$3"', 'sh',
                                 f'/opt/ktr2-lite/cores/{r["core"]}_libretro.so', f'{OWN}/test.cfg', r['rom']],
                                env=env, preexec_fn=user, stdin=subprocess.DEVNULL, stdout=open(f'{RUN}/game.log', 'w'),
                                stderr=subprocess.STDOUT, start_new_session=True)
        json.dump(dict(r, watcher=os.getpid(), pid=game.pid), open(f'{RUN}/session.json', 'w'))
        open(f'{RUN}/used', 'w').close()
        asked = None
        while game.poll() is None:
            time.sleep(0.25)
            if asked is None and (os.path.exists(f'{RUN}/stop') or time.time() - os.path.getmtime(f'{RUN}/used') > IDLE):
                asked = time.monotonic()
                os.killpg(game.pid, signal.SIGTERM)
            elif asked and time.monotonic() - asked > 8:
                os.killpg(game.pid, signal.SIGKILL)
        print('ended with', game.returncode, flush=True)
    finally:
        open(f'{RUN}/ended', 'w').close()
        # Not SIGCONT: ES-DE would then act on all the keys pressed in the game. The session starts it again.
        os.kill(r['es'], signal.SIGKILL)


def in_game():
    s = session()
    if not s:
        busy = others()
        raise Refused(f'the owner is playing, nothing was done:\n{busy}' if busy else
                      'no test game is running, no key was pressed. Use "start SYSTEM/GAME", or "menu KEY..." for ES-DE.')
    os.utime(f'{RUN}/used')
    return s


def do(*tokens):
    in_game()
    check_keys(tokens)
    pause(False)
    press(tokens, session)
    if not session():
        raise Refused('the game has ended')
    report(list(tokens))


def menu(*tokens):
    if session():
        raise Refused('a test game is running; use "do", or "stop" it first')
    if busy := others():
        raise Refused(f'the owner is playing, nothing was done:\n{busy}')
    os.makedirs(RUN, exist_ok=True)
    press(tokens, lambda: not others())
    report(list(tokens))


def fps(seconds='10'):
    in_game()
    pause(False)
    time.sleep(1)
    fd = os.open('/dev/dri/card0', os.O_RDWR | os.O_CLOEXEC)

    def shown():
        b = bytearray(struct.pack('6IQ', 37, 0, 0, 0, 0, 0, 0))
        fcntl.ioctl(fd, 0xC02064B6, b)
        return struct.unpack('6IQ', b)[2]
    counts = []
    for _ in range(int(seconds)):
        n, last, begin = 0, shown(), time.monotonic()
        while time.monotonic() - begin < 1:
            now = shown()
            n, last = n + (now != last), now
            time.sleep(0.002)
        counts.append(n)
    os.close(fd)
    os.utime(f'{RUN}/used')
    print(f'pictures per second: average {sum(counts) / len(counts):.1f}, lowest {min(counts)}; {counts}')
    report(['fps'])


def state_files(s):
    folders = glob.glob(f'{OWN}/states/*/')
    name = os.path.splitext(os.path.basename(s['rom']))[0] + '.state'
    return [f + name for f in folders]


def place(s, name):
    if not re.fullmatch(r'[\w-]+', name):
        raise Refused('use letters, digits, _ and - in names')
    return f'{OWN}/places/{s["core"]}-{os.path.basename(s["rom"])}-{name}'


def save(name):
    s = in_game()
    target, begin = place(s, name), time.time()
    pause(False)
    ask('SAVE_STATE', False)
    size = -1
    for _ in range(40):
        time.sleep(0.5)
        new = [f for f in state_files(s) if os.path.exists(f) and os.path.getmtime(f) >= begin - 1]
        if new and os.path.getsize(new[0]) == size > 0:
            shutil.copy(new[0], target)
            json.dump(new[0], open(target + '.path', 'w'))
            print(f'saved as {name}; return with "load {name}" or "start {s["game"]} load={name}"')
            break
        size = os.path.getsize(new[0]) if new else -1
    else:
        print('NOT SAVED: this core wrote no state')
    report(['save'])


def load(name):
    s = in_game()
    target = place(s, name)
    if not os.path.exists(target):
        have = [os.path.basename(p)[:-5] for p in glob.glob(f'{OWN}/places/*.path')]
        raise Refused(f'no such place. Saved: {"; ".join(have) or "none"}')
    file = json.load(open(target + '.path'))
    shutil.copy(target, file)
    os.chown(file, 1000, 1000)
    pause(False)
    ask('LOAD_STATE', False)
    time.sleep(1.5)
    report(['load'])


def status():
    s = session()
    if s:
        os.utime(f'{RUN}/used')
        print(ask('GET_STATUS').strip() or 'RetroArch does not answer')
    elif busy := others():
        print(f'the owner is playing:\n{busy}')
    os.makedirs(RUN, exist_ok=True)
    report([])


def stop():
    if not session():
        print('no test game is running')
        return
    pause(False)
    old = session()['es']
    open(f'{RUN}/stop', 'w').close()
    for _ in range(60):
        time.sleep(0.5)
        new = out('pgrep', '-x', 'es-de').split()
        if os.path.exists(f'{RUN}/ended') and new and int(new[0]) != old:
            print('stopped; ES-DE is back')
            return
    raise Refused('ES-DE did not come back within 30 s')


if __name__ == '__main__':
    COMMANDS = dict(start=start, do=do, menu=menu, fps=fps, save=save, load=load, status=status, stop=stop, watch=watch)
    try:
        COMMANDS[sys.argv[1]](*sys.argv[2:])
    except (Refused, KeyError, TypeError, ValueError) as error:
        print(f'REFUSED: {error}' if isinstance(error, Refused) else f'wrong usage: {error!r}\n{__doc__}')
        sys.exit(1)
