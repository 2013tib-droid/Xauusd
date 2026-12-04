#!/usr/bin/env bash
# QA probe: compile the candidate JForex strategy against a minimal API stub (not the vendor API)
# and drive it with a deterministic fake IHistory. Synthetic only. Run from the repository root.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
javac -nowarn --release 8 -d "$work/cls" "$here"/stub/com/dukascopy/api/*.java scripts/JForexHistoryExport.java "$here/Driver.java"
R() { java -cp "$work/cls" Driver "$@"; }
S=2026-11-30T10:00:00Z; E=2026-11-30T13:00:00Z
mkdir -p "$work/clean" "$work/res" "$work/emp" "$work/oob"
echo "== clean";                     R "$work/clean" $S $E
echo "== injected JFException, resume"; R "$work/res" $S $E fail@2; R "$work/res" $S $E
(cd "$work/clean/qa" && sha256sum ./*.csv ./*.receipt) > "$work/c"; (cd "$work/res/qa" && sha256sum ./*.csv ./*.receipt) > "$work/r"
diff "$work/c" "$work/r" && echo "RESUME BYTE-IDENTICAL TO CLEAN RUN"
echo "== changed request (expect IOException)"; R "$work/res" $S 2026-11-30T12:00:00Z
echo "== empty hour then resume";    R "$work/emp" $S $E empty2; cut -d, -f3 "$work"/emp/qa/*.receipt | tr '\n' ' '; echo; R "$work/emp" $S $E; cut -d, -f3 "$work"/emp/qa/*.receipt | tr '\n' ' '; echo
echo "== out-of-window tick (silently dropped, no counter)"; R "$work/oob" $S $E oob; cut -d, -f3 "$work"/oob/qa/*.receipt | tr '\n' ' '; echo
echo "== tamper raw (expect IOException)"; echo x >> "$(ls "$work"/res/qa/*.csv | head -1)"; R "$work/res" $S $E
python -m scripts.mt5_history_export validate --source jforex --input "$work/clean/qa" --output "$work/out" > "$work/v.json" || true
python -c "import json,sys; r=json.load(open(sys.argv[1])); print('validator raw_rows', r['ticks']['raw_rows'], 'regressions', r['ticks']['timestamp_regressions'], 'ok', r['diagnostic_checks_ok'])" "$work/v.json"
