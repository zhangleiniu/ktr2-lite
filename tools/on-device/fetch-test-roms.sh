# Downloads freely available homebrew used for testing into the ES-DE ROM folders.
H=/run/media/steam/lite/home
python3 - <<'P'
import urllib.request,concurrent.futures as c,os,urllib.parse as u
B='https://buildbot.libretro.com/assets/cores/'; H='/run/media/steam/lite/home/ROMs/'
J={'gba':'Nintendo - GameBoy Advance/Celeste Classic (v1.0).zip','snes':'Nintendo - Super Nintendo Entertainment System/Super Boss Gaiden (Japan).zip','nes':'Nintendo - Nintendo Entertainment System/LJ65.zip','n64':'Nintendo - Nintendo 64/Flappy Bird.zip','psx':'Sony - PlayStation/240pTestSuitePS1-EMU.zip','psp':'Sony - PlayStation Portable/Cube Test.zip','dreamcast':'Sega - Dreamcast/240pTestSuite-Dreamcast-latest.zip'}
def g(i):
    s,p=i; os.makedirs(H+s,exist_ok=True)
    try:
        b=urllib.request.urlopen(urllib.request.Request(B+u.quote(p),headers={'User-Agent':'curl/8'}),timeout=40).read()
        f=H+s+'/'+p.split('/')[1]; open(f,'wb').write(b)
        if s in('n64','psx','psp','dreamcast'):
            import zipfile; zipfile.ZipFile(f).extractall(H+s); os.remove(f)
        return s,len(b),os.listdir(H+s)
    except Exception as e: return s,'FAIL',e
with c.ThreadPoolExecutor(4) as e:
    for r in e.map(g,J.items()): print(*r)
P
chown -R 1000:1000 $H/ROMs
