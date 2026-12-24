#!/usr/bin/env bash
# Im Quellordner von computer-use-linux: Lizenztexte aller einkompilierten Rust-Pakete auf die Standardausgabe.
set -euo pipefail
export LC_ALL=C; L=$(mktemp); trap 'rm -f "$L"' EXIT
for t in x86_64 aarch64; do cargo tree --offline --locked -e normal --prefix none --no-dedupe --target $t-unknown-linux-gnu -f '{p}|{l}'; done |
  sed 's/ (proc-macro)//; s/ (\/[^)]*)//' | grep -v '^computer-use-linux ' | sort -u > "$L"
echo "Rust packages compiled into computer-use-linux, with their licenses."; echo; sed 's/|/  /' "$L"
apache=""
while IFS='|' read -r p l; do
  n=${p% v*}; v=${p##* v}; d=vendor/$n; [ -d "vendor/$n-$v" ] && d=vendor/$n-$v
  [ -z "$apache" ] && [ -f "$d/LICENSE-APACHE" ] && apache="$d/LICENSE-APACHE"
  f=$(find "$d" -maxdepth 1 -type f | grep -iE '/(licen|copying|unlicense|notice|copyright)' | sort || true)
  echo; echo "================ $p ($l)"
  if [ -n "$f" ]; then while read -r x; do echo "---- ${x##*/}"; cat "$x"; echo; done <<< "$f"
  else echo "The package ships no license file. It is used here under Apache-2.0, see the full text at the end."
    sed -n '/^authors = \[/{:a;/\]/!{N;ba};p;q}' "$d/Cargo.toml"; grep '^repository' "$d/Cargo.toml" || true; fi
done < "$L"
echo; echo "================ Apache License 2.0"; cat "$apache"
