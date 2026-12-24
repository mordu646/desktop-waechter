#!/bin/sh
# Not-Aus. Läuft direkt aus GNOME (Tastenkürzel), braucht weder Claude noch einen funktionierenden Wächter.
# 1x: Steuerung aus und gesperrt. Nach 0,7 bis 4 Sekunden noch einmal: auch Claude Desktop beenden.
S="${XDG_STATE_HOME:-$HOME/.local/state}/desktop-waechter"; M="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/desktop-waechter.notaus"
R="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/desktop-waechter"; jetzt=$(date +%s%3N)
mkdir -p -m 700 "$S/protokoll"; : > "$S/AUS"; rm -f "$R.zu"
# Der Wächter trennt die Steuerung selbst und quittiert. Tut er das nicht in etwa einer halben Sekunde, wird er hart beendet.
if [ -S "$R.sock" ]; then
  n=0; while [ ! -e "$R.zu" ] && [ $n -lt 25 ]; do sleep .02; n=$((n + 1)); done
fi
art=getrennt; [ -e "$R.zu" ] || { art=hart; systemctl --user kill --signal=KILL desktop-waechter.service 2>/dev/null; }
vorher=$(cat "$M" 2>/dev/null || echo 0); echo "$jetzt" > "$M"; d=$((jetzt - vorher))
stufe=1; [ "$d" -ge 700 ] && [ "$d" -le 4000 ] && stufe=2
umask 077; echo "{\"zeit\": \"$(date '+%F %T')\", \"was\": \"NOT-AUS Stufe $stufe\", \"art\": \"$art\"}" >> "$S/protokoll/$(date +%F).jsonl"
if [ $stufe = 2 ]; then
  for u in $(systemctl --user list-units --plain --no-legend --state=running 'app-*com.anthropic.Claude*' | cut -d' ' -f1); do
    [ -n "$WAECHTER_PROBE" ] && { echo "würde beenden: $u"; continue; }
    systemctl --user kill --signal=TERM "$u"
  done
  text="Steuerung aus, Claude Desktop beendet."
else text="Steuerung aus. Noch einmal drücken beendet auch Claude Desktop."; fi
notify-send -u critical -a "Desktop-Wächter" "NOT-AUS" "$text" 2>/dev/null
exit 0
