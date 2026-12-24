#!/usr/bin/env bash
# Baut Quellpaket und RPM. Kein root, nichts wird installiert. Ergebnis: bau/rpm
# Mit --quelle nur das Quellpaket (für COPR).
set -euo pipefail
[ "$(id -u)" -ne 0 ] || { echo "Bitte nicht als root starten."; exit 1; }
B="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"; T="$B/bau/rpm"
V=$(sed -n 's/^VERSION = "\(.*\)"/\1/p' "$B/regeln.py"); C=0.7.75
# Fester Stand von computer-use-linux 0.7.75
CUL_REPO=https://github.com/agent-sh/computer-use-linux; CUL_COMMIT=5979d6c7664b6ceefc29964c867e53149600fa76
grep -q "^Version: *$V$" "$B/packaging/desktop-waechter.spec" || { echo "Version in regeln.py und .spec verschieden"; exit 1; }
export CARGO_HOME="$B/bau/cargo"; mkdir -p "$T"/{SOURCES,SPECS} "$CARGO_HOME"
W=$(mktemp -d "$B/bau/pack.XXXXXX"); trap 'rm -rf -- "$W"' EXIT
packen() { tar -C "$W" --sort=name --owner=0 --group=0 --numeric-owner --mtime=@"${SOURCE_DATE_EPOCH:-$(date +%s)}" "$@"; }
# Nur eingecheckte Dateien kommen ins Paket.
mkdir "$W/desktop-waechter-$V"; git -C "$B" archive HEAD | tar -x -C "$W/desktop-waechter-$V"
packen -czf "$T/SOURCES/desktop-waechter-$V.tar.gz" "desktop-waechter-$V"
if [ ! -e "$T/SOURCES/computer-use-linux-$C-vendored.tar.xz" ]; then
  Q="$W/computer-use-linux-$C"; git init -q "$W/cul"
  git -C "$W/cul" fetch -q --depth 1 "$CUL_REPO" "$CUL_COMMIT"; mkdir "$Q"; git -C "$W/cul" archive FETCH_HEAD | tar -x -C "$Q"
  (cd "$Q"; mkdir -p .cargo; cargo vendor --locked vendor >> .cargo/config.toml; "$B/packaging/lizenzen.sh" > LICENSES.crates)
  packen -cJf "$T/SOURCES/computer-use-linux-$C-vendored.tar.xz" "computer-use-linux-$C"
fi
cp "$B/packaging/desktop-waechter.spec" "$T/SPECS/"
art=-ba; [ "${1:-}" = --quelle ] && art=-bs
rpmbuild --define "_topdir $T" --define "_buildhost localhost" $art "$T/SPECS/desktop-waechter.spec"
[ $art = -bs ] || { mkdir -p "$B/bau/cul"; cp "$T"/BUILD/*/desktop-waechter-"$V"/computer-use-linux-"$C"/target/release/computer-use-linux "$B/bau/cul/" 2>/dev/null || true; }
ls -la "$T"/RPMS/*/*.rpm "$T"/SRPMS/*.rpm 2>/dev/null
