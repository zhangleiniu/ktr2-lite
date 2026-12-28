# Installs the voice assistant into the trial root's session. Needs assistant/bin/claude, signed in, and the speech
# model in lite/asr-test. usage: ktr2.py run src/voice/install.sh --upload src/voice/ktr2-voice --upload src/voice/guide.md
#   --upload src/voice/guide-retromega-revisited-es-de.md
# Restarts the menu.
set -e
L=/run/media/steam/lite; A=$L/assistant; V=$A/voice; T=$L/asr-test; E=$L/home/ES-DE; G=$L/rootfs/usr/sbin/ktr2-game-session
! pgrep -x retroarch >/dev/null || { echo 'a game is running'; exit 1; }
mkdir -p $V; install -m 755 /run/ktr2/tools/ktr2-voice $V/ktr2-voice
install -m 644 /run/ktr2/tools/guide*.md $V/; rm -f $A/work/CLAUDE.md
[ -d $V/py ] || cp -r $T/py $V/py
if [ ! -d $V/model ]; then
  mkdir $V/model.new; for f in encoder decoder joiner; do cp $T/models/*x-asr*/$f*.onnx $V/model.new/; done
  cp $T/models/*x-asr*/tokens.txt $T/models/*x-asr*/README.md $V/model.new/; mv $V/model.new $V/model
fi
chmod -R a+rX $V; chown -R root:root $V
if ! grep -q ktr2-voice $G; then
  cp -p $G $A/ktr2-game-session.before
  python3 - $G <<'P'
import os, sys
p = sys.argv[1]; s = open(p).read()
def once(a, b):
    global s
    assert s.count(a) == 1, a
    s = s.replace(a, b)
once('tuner_pid=""\n', 'tuner_pid=""\nvoice_pid=""\n')
once('    if [ -n "$tuner_pid" ]; then\n', '    [ -z "$voice_pid" ] || kill -TERM "$voice_pid" 2>/dev/null || true\n    if [ -n "$tuner_pid" ]; then\n')
once('tuner_pid=$!\n', '''tuner_pid=$!
# The voice assistant, if it is installed.
voice=/run/media/steam/lite/assistant/voice/ktr2-voice
if [ -x "$voice" ]; then
    (
        [ ! -r /run/ktr2/voice-test.env ] || . /run/ktr2/voice-test.env
        exec python3 -B "$voice" >/run/ktr2/voice.log 2>&1 </dev/null
    ) &
    voice_pid=$!
fi
''')
open(p + '.new', 'w').write(s); os.chmod(p + '.new', os.stat(p).st_mode & 0o777); os.replace(p + '.new', p)
P
fi
/bin/busybox sh -n $G
P=$(pgrep -x es-de); kill -TERM $P; for i in $(seq 100); do [ -d /proc/$P ] || break; sleep 0.05; done; [ ! -d /proc/$P ] || kill -KILL $P
sed -i 's/name="DebugMode" value="false"/name="DebugMode" value="true"/' $E/settings/es_settings.xml; sync
for i in $(seq 20); do sleep 1; N=$(pgrep -x es-de) && [ "$N" != "$P" ] && break; done; sleep 8
echo "es-de $(pgrep -x es-de)"; pgrep -af ktr2-voice; cat /run/ktr2/voice.log; grep -E 'DebugMode|"Theme"' $E/settings/es_settings.xml
