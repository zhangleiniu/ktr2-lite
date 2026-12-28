# Gives new games a name and a cover, as "Names and covers" in ktr2-settings does; see game_names.py. Needs Wi-Fi.
# usage: ktr2.py run game-names.sh --timeout 300 [--var MODE=write]
# Without MODE=write it only prints what it would do. Writing restarts ES-DE.
set -e
H=/run/media/steam/lite/home; P=$(pgrep -x es-de)
user() { chroot /proc/$P/root setpriv --reuid=1000 --regid=1000 --clear-groups env HOME=$H "$@"; }
G=/usr/share/ktr2-lite/game_names.py
[ "${MODE:-list}" = write ] || { user python3 -B $G $H list; exit; }
! pgrep '^retroarch$' >/dev/null || { echo 'a game is running'; exit 1; }
user python3 -B $G $H prepare
kill -TERM $P # the session starts it again and ktr2-lite-client writes the names
for i in $(seq 100); do [ -d /proc/$P ] || break; sleep 0.05; done
[ ! -d /proc/$P ] || kill -KILL $P
for i in $(seq 30); do sleep 1; N=$(pgrep -x es-de) && [ "$N" != "$P" ] && break; done
sleep 6; pgrep -x es-de >/dev/null && echo 'ES-DE is running again'
