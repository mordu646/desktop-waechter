#!/usr/bin/env bash
# Startet eine unsichtbare zweite GNOME-Sitzung mit zwei Bildschirmen und testet dort den ganzen Weg.
# Mit PROBE=flaechen: unbekannte Apps, Arbeitsflächen, verdeckte Fenster und Flatpak.
# 20 Sekunden statt 10 Minuten Freigabe, damit auch das Nachfragen geprüft wird. Berührt den echten Desktop nicht. Aufruf: tests/getrennt.sh [SKALIERUNG_1 SKALIERUNG_2]
set -u
export B="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)" S1="${1:-1.0}" S2="${2:-1.0}"
export D="$(mktemp -d "${TMPDIR:-/tmp}/waechter-test.XXXXXX")"; mkdir -p "$D"/{config,cache,run,state,data/applications,data/gnome-shell/extensions}; chmod 700 "$D/run"
export WAECHTER_CUL="${WAECHTER_CUL:-$([ -x "$B/bau/cul/computer-use-linux" ] && echo "$B/bau/cul" || echo /usr/libexec/desktop-waechter)/computer-use-linux}"
EXT="$HOME/.local/share/gnome-shell/extensions/computer-use-linux@avifenesh.dev"; [ -d "$EXT" ] || EXT=/usr/share/gnome-shell/extensions/computer-use-linux@avifenesh.dev
cp -r "$EXT" "$D/data/gnome-shell/extensions/"; cp -r "$B/erweiterung/waechter@mordulab.bid" "$D/data/gnome-shell/extensions/"
sed -i "s|@NOTAUS@|$B/notaus.sh|" "$D/data/gnome-shell/extensions/waechter@mordulab.bid/extension.js"
printf '[Desktop Entry]\nType=Application\nName=Desktop-Wächter\nExec=true\n' > "$D/data/applications/bid.mordulab.DesktopWaechter.desktop"
# Ohne eigenes systemd in der Testsitzung: Ersatz, der den Befehl direkt startet.
mkdir "$D/bin"; printf '#!/bin/sh\nwhile [ "$1" != gtk-launch ]; do shift; done\nexec "$@"\n' > "$D/bin/systemd-run"; chmod +x "$D/bin/systemd-run"
cat > "$D/lauf.sh" <<'L'
export PATH="$D/bin:$PATH"
export ATSPI_DBUS_IMPLEMENTATION=dbus-daemon
/usr/libexec/at-spi-bus-launcher --launch-immediately >/dev/null 2>&1 & A=$!
sleep .7; /usr/libexec/at-spi2-registryd >/dev/null 2>&1 & R=$!
pipewire >/dev/null 2>&1 & P=$!; sleep .4; wireplumber >/dev/null 2>&1 & W=$!
gsettings set org.gnome.shell enabled-extensions "['computer-use-linux@avifenesh.dev','waechter@mordulab.bid']"
gsettings set org.gnome.shell welcome-dialog-last-shown-version 999
# Der unsichtbare Mauszeiger startet links oben und würde dort die Übersicht öffnen.
gsettings set org.gnome.desktop.interface enable-hot-corners false
gsettings set org.gnome.desktop.input-sources sources "[('xkb','de')]"
gnome-shell --headless --wayland --no-x11 --virtual-monitor 1920x1200 --virtual-monitor 1280x800 --wayland-display wayland-probe --unsafe-mode > "$D/shell.log" 2>&1 & G=$!
sleep 5; gdctl set -L -M Meta-0 --primary --scale "$S1" -x 0 -y 0 -L -M Meta-1 --scale "$S2" --right-of Meta-0 || echo "gdctl fehlgeschlagen"
export WAYLAND_DISPLAY=wayland-probe GDK_BACKEND=wayland GSK_RENDERER=cairo GTK_A11Y=atspi
python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); import regeln, waechter; regeln.Freigaben.__init__.__defaults__ = (20, *regeln.Freigaben.__init__.__defaults__[1:]); waechter.App().run([])' "$B" > "$D/waechter.log" 2>&1 & V=$!
sleep 1.5; timeout 150 python3 "$B/tests/${PROBE:-getrennt}.py"; E=$?
kill -0 $G 2>/dev/null && echo "ok     GNOME Shell läuft noch" || { echo "FEHLER GNOME Shell ist weg"; E=1; }
grep -E 'Traceback|Error' "$D/waechter.log" | head -5
kill $V $G; wait $G 2>/dev/null; kill $W $P $R $A 2>/dev/null; exit $E
L
env -u WAYLAND_DISPLAY -u DISPLAY -u AT_SPI_BUS_ADDRESS XDG_CURRENT_DESKTOP=GNOME XDG_SESSION_TYPE=wayland XDG_DATA_HOME="$D/data" XDG_CONFIG_HOME="$D/config" \
  XDG_CACHE_HOME="$D/cache" XDG_STATE_HOME="$D/state" XDG_RUNTIME_DIR="$D/run" timeout -k 5 175 dbus-run-session bash "$D/lauf.sh" 2>"$D/fehler.log"; E=$?
fusermount3 -u "$D/run/doc" 2>/dev/null
[ -n "${BEHALTEN:-}" ] && echo "Protokolle: $D" || rm -rf -- "$D"
exit $E
