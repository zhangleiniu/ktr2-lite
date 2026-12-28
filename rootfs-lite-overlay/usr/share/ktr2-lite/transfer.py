"""A web page to copy games and BIOS files to the handheld. ktr2-settings runs it only while its
"Copy games" screen is open. A browser needs the code shown there, which changes every time."""
import hmac
import http.server
import json
import os
import secrets
import shutil
import socket
import threading
import urllib.parse
from pathlib import Path

PORT = 8080
MAX_WRONG_CODES = 20
RESERVE = 200 << 20  # stays free for saves
ROMS, SYSTEM = 'ROMs/', '.config/retroarch/system'
SYSTEMS = [('nes', 'NES'), ('snes', 'SNES'), ('gb', 'Game Boy'), ('gbc', 'Game Boy Color'), ('gba', 'Game Boy Advance'),
           ('n64', 'Nintendo 64'), ('nds', 'Nintendo DS'), ('gc', 'GameCube'), ('wii', 'Wii'), ('psx', 'PlayStation'),
           ('ps2', 'PlayStation 2'), ('psp', 'PSP'), ('dreamcast', 'Dreamcast'), ('genesis', 'Mega Drive / Genesis'),
           ('mastersystem', 'Master System'), ('gamegear', 'Game Gear'), ('segacd', 'Mega-CD / Sega CD'),
           ('pcengine', 'PC Engine'), ('neogeo', 'Neo Geo'), ('ngp', 'Neo Geo Pocket'), ('ngpc', 'Neo Geo Pocket Color'),
           ('wonderswan', 'WonderSwan'), ('wonderswancolor', 'WonderSwan Color'), ('arcade', 'Arcade (MAME 2003-Plus)'),
           ('fbneo', 'Arcade (FinalBurn Neo)')]
NEW = '.cache/ktr2-new'  # game_names.py sorts these files into the folders of their systems
TARGETS = {'auto': ('Find out by itself', NEW)} | {name: (label, ROMS + name) for name, label in SYSTEMS} | {
    'bios': ('BIOS files', SYSTEM), 'bios-ps2': ('BIOS files for PlayStation 2', SYSTEM + '/pcsx2/bios')}

PAGE = '''<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>KT-R2: copy games</title><style>
body{font:16px/1.5 system-ui,sans-serif;max-width:44rem;margin:2rem auto;padding:0 1rem;color:#222}
select,input,button{font:inherit;padding:.4rem .6rem}#drop{border:2px dashed #888;border-radius:8px;padding:2rem;margin:1rem 0;
text-align:center}#drop.on{background:#e8efff}li{margin:.2rem 0}.e{color:#b00020}small{color:#666}</style>
<h1>Copy games to the KT-R2</h1>BODY</html>'''
LOGIN = '''<form method="post" action="/login"><p>Code shown on the handheld:
<input name="code" inputmode="numeric" autocomplete="off" autofocus size="8"> <button>Continue</button></p>
<p class="e">ERROR</p></form>'''
MAIN = '''<p><label>System: <select id="target">OPTIONS</select></label> <small id="free"></small></p>
<div id="drop">Drop files or whole folders here, or <input type="file" id="files" multiple></div><ul id="queue"></ul>
<h2>On the handheld</h2><ul id="list"></ul>
<p><small>Keep the "Copy games" screen open until all files are finished. When you leave it, the handheld looks up names and
covers, and puts games on several discs together. With "Find out by itself", it also finds the system. That is not possible for
.chd, .zip, .7z and .pbp files: choose their system first, or move them here in the list.</small></p><script>
const $=i=>document.getElementById(i),size=n=>n>1e9?(n/1e9).toFixed(2)+' GB':(n/1e6).toFixed(1)+' MB';
const url=n=>'/files/'+$('target').value+(n?'/'+encodeURIComponent(n):'');let work=Promise.resolve();
function item(list,text){const e=document.createElement('li');e.textContent=text;$(list).append(e);return e}
async function load(){const r=await fetch(url());if(!r.ok)return location.reload();const d=await r.json();
$('free').textContent=size(d.free)+' free';$('list').replaceChildren();if(!d.files.length)item('list','No files yet');
for(const [n,s] of d.files){const b=document.createElement('button');b.textContent='Delete';
b.onclick=async()=>{if(confirm('Delete '+n+'?')){await fetch(url(n),{method:'DELETE'});load()}};
const e=item('list',n+' ('+size(s)+') ');e.append(b);if($('target').value=='auto'){const m=document.createElement('select');
m.append(new Option('Move to ...',''),...[...$('target').options].filter(o=>!/^(auto|bios)/.test(o.value)).map(o=>new Option(o.text,o.value)));
m.onchange=async()=>{const r=await fetch(url(n)+'?to='+m.value,{method:'POST'});if(!r.ok)alert(await r.text());load()};e.append(' ',m)}}}
const skip=/^[.]|[.](txt|nfo|url|html?|pdf|jpe?g|png|sfv|md5)$/i;
async function drop(entries){for(const e of entries){if(e.isFile){if(!skip.test(e.name))send(await new Promise((a,b)=>e.file(a,b)))}
else{const r=e.createReader();for(let l;(l=await new Promise((a,b)=>r.readEntries(a,b))).length;)await drop(l)}}}
function send(f){const to=url(f.name),e=item('queue',f.name+': waiting');work=work.then(()=>new Promise(done=>{
const x=new XMLHttpRequest();x.open('PUT',to);x.upload.onprogress=p=>e.textContent=f.name+': '+Math.floor(100*p.loaded/p.total)+' %';
const end=t=>{e.textContent=f.name+': '+t;e.className=t=='done'?'':'e';load();done()};
x.onload=()=>end(x.status==201?'done':x.responseText||'failed');x.onerror=()=>end('connection lost');x.send(f)}))}
$('files').onchange=e=>{[...e.target.files].forEach(send);e.target.value=''};$('target').onchange=load;
$('drop').ondragover=e=>{e.preventDefault();$('drop').className='on'};$('drop').ondragleave=()=>$('drop').className='';
$('drop').ondrop=e=>{e.preventDefault();$('drop').className='';
const l=[...e.dataTransfer.items].map(i=>i.webkitGetAsEntry()).filter(Boolean);
l.some(i=>i.isDirectory)?drop(l):[...e.dataTransfer.files].forEach(send)};load()</script>'''


class Refused(Exception):
    def __init__(self, status, text):
        super().__init__(text)
        self.status = status


def safe_name(name):
    """Returns the name of a file in the folder itself, or refuses it."""
    if not name or name.startswith('.') or any(c in '/\\' or ord(c) < 32 for c in name) or len(name.encode()) > 240:
        raise Refused(400, 'this file name is not possible')
    return name


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version, timeout = 'HTTP/1.1', 60

    def log_message(self, *_):
        pass

    def answer(self, status, body='', kind='text/plain', **headers):
        data = body.encode()
        self.send_response(status)
        for name, value in {'Content-Type': kind + '; charset=utf-8', 'Content-Length': str(len(data)), 'Connection': 'close',
                            'Cache-Control': 'no-store', 'X-Frame-Options': 'DENY', **headers}.items():
            self.send_header(name.replace('_', '-'), value)
        self.end_headers()
        self.wfile.write(data)
        self.close_connection = True

    def known(self):
        cookies = [c.strip() for c in self.headers.get('Cookie', '').split(';')]
        return any(hmac.compare_digest(c.encode(), f'session={self.server.session}'.encode()) for c in cookies)

    def place(self, with_name=True):
        """Returns the folder and the file name of /files/<target>[/<name>]."""
        if not self.known():
            raise Refused(403, 'enter the code again')
        parts = self.path.split('?')[0].split('/')
        if len(parts) != 3 + with_name or parts[1] != 'files' or parts[2] not in TARGETS:
            raise Refused(404, 'not found')
        folder = self.server.home / TARGETS[parts[2]][1]
        return folder, safe_name(urllib.parse.unquote(parts[3])) if with_name else None

    def handle_with(self, action):
        try:
            action()
        except Refused as error:
            self.answer(error.status, str(error))
        except OSError as error:
            self.close_connection = True
            try:
                self.answer(500, error.strerror or 'failed')
            except OSError:
                pass  # the browser is gone

    def do_GET(self):
        self.handle_with(self.get)

    def do_POST(self):
        self.handle_with(self.move if self.path.startswith('/files/auto/') else self.login)

    def do_PUT(self):
        self.handle_with(self.put)

    def do_DELETE(self):
        self.handle_with(self.delete)

    def page(self, body, status=200):
        self.answer(status, PAGE.replace('BODY', body), 'text/html')

    def get(self):
        if self.path.startswith('/files/'):
            folder, _ = self.place(with_name=False)
            files = sorted((f.name, f.stat().st_size) for f in folder.iterdir()
                           if f.is_file() and not f.name.startswith('.')) if folder.is_dir() else []
            return self.answer(200, json.dumps({'files': files, 'free': self.server.free()}), 'application/json')
        if self.path != '/':
            raise Refused(404, 'not found')
        options = ''.join(f'<option value="{k}">{label}</option>' for k, (label, _) in TARGETS.items())
        self.page(MAIN.replace('OPTIONS', options) if self.known() else LOGIN.replace('ERROR', ''))

    def login(self):
        length = int(self.headers.get('Content-Length') or 0)
        if self.path != '/login' or not 0 <= length < 1000:
            raise Refused(404, 'not found')
        code = urllib.parse.parse_qs(self.rfile.read(length).decode(errors='replace')).get('code', [''])[0].strip()
        if self.server.accept(code):
            cookie = f'session={self.server.session}; HttpOnly; SameSite=Strict; Path=/'
            return self.answer(303, Location='/', Set_Cookie=cookie)
        self.page(LOGIN.replace('ERROR', 'The code is wrong. After too many attempts, open the screen again.'), 403)

    def put(self):
        folder, name = self.place()
        left = int(self.headers.get('Content-Length') or -1)
        if left < 0:
            raise Refused(411, 'the size is missing')
        if left > self.server.free():
            raise Refused(507, 'not enough space')
        folder.mkdir(parents=True, exist_ok=True)
        part = folder / f'.{secrets.token_hex(6)}.part'
        self.server.status = f'Receiving {name}'
        try:
            with open(part, 'wb') as file:
                while left:
                    data = self.rfile.read(min(left, 1 << 20))
                    if not data:
                        raise Refused(400, 'incomplete')
                    file.write(data)
                    left -= len(data)
                file.flush()
                os.fsync(file.fileno())
            part.replace(folder / name)
            self.server.status, self.server.changed = f'Received {name}', True
        except BaseException:
            self.server.status = f'Failed: {name}'
            raise
        finally:
            part.unlink(missing_ok=True)
        self.answer(201)

    def move(self):
        """/files/auto/<name>?to=<system>"""
        folder, name = self.place()
        system = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get('to', [''])[0]
        if system not in dict(SYSTEMS) or not (folder / name).is_file():
            raise Refused(404, 'not found')
        target = self.server.home / ROMS / system
        target.mkdir(parents=True, exist_ok=True)
        if (target / name).exists():
            raise Refused(409, 'a file with this name is there already')
        (folder / name).rename(target / name)
        self.server.changed = True
        self.answer(200)

    def delete(self):
        folder, name = self.place()
        (folder / name).unlink(missing_ok=True)
        self.server.changed = True
        self.answer(200)


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, home, port=PORT):
        super().__init__(('', port), Handler)
        self.home, self.status, self.changed = Path(home), 'Waiting for files', False
        self.code, self.session, self.wrong = f'{secrets.randbelow(10 ** 6):06}', secrets.token_hex(16), 0
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def handle_error(self, *_):
        pass  # a browser that closes a connection is not worth a message

    def accept(self, code):
        if self.wrong >= MAX_WRONG_CODES:
            return False
        if hmac.compare_digest(code.encode(), self.code.encode()):
            return True
        self.wrong += 1
        return False

    def free(self):
        return max(0, shutil.disk_usage(self.home).free - RESERVE)

    def stop(self):
        self.shutdown()
        self.server_close()


def address():
    """Returns the handheld's address in the local network, or None."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(('192.0.2.1', 9))  # sends nothing, only finds the interface
            return probe.getsockname()[0]
        except OSError:
            return None
