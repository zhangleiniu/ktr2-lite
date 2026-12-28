# Shows games in ES-DE with a Chinese and an English name; see game_names.py. Needs Wi-Fi.
# usage: ktr2.py run game-names.sh --upload game_names.py --upload game_names.csv [--var MODE=write]
# Without MODE=write it only prints the names. Writing restarts ES-DE and keeps a backup.
set -e
H=/run/media/steam/lite/home; E=$H/ES-DE; C=/run/ktr2/names; mkdir -p $C
names() { python3 -B /run/ktr2/tools/game_names.py $H/ROMs $E/gamelists $C "$@"; }
names
[ "${MODE:-check}" = write ] || exit 0
! pgrep -x retroarch >/dev/null || { echo 'a game is running'; exit 1; }
B=$E/gamelists-before-$(date +%Y%m%d-%H%M%S); cp -a $E/gamelists $B; echo "backup: $B"
# ES-DE holds the lists in memory and would write the old names back, so change them after it has ended.
# The session starts it again by itself.
P=$(pgrep -x es-de); kill -TERM $P
for i in $(seq 100); do [ -d /proc/$P ] || break; sleep 0.05; done
[ ! -d /proc/$P ] || kill -KILL $P
names --write >/dev/null
sed -i 's/name="ScrapeGameNames" value="true"/name="ScrapeGameNames" value="false"/' $E/settings/es_settings.xml
sync
for i in $(seq 30); do sleep 1; N=$(pgrep -x es-de) && [ "$N" != "$P" ] && break; done
sleep 6; pgrep -x es-de >/dev/null && echo 'ES-DE is running again'
