#!/bin/bash
# End-to-end smoke test on synthetic videos (macOS: needs ffmpeg, say, and setup.sh run once).
# Builds a folder with an exact copy, a re-encode, a hook variant, a second scenario, a silent square video and a
# corrupt file; runs every step; checks duplicates, the moved layout, the rerun guards and that _undo.sh restores it.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SK="$ROOT/skills/competitor-ads-sort/scripts"
PY="${PY:-${ADS_SORT_HOME:-$HOME/.cache/ads-sort}/venv/bin/python}"
[ -x "$PY" ] || { echo "run skills/competitor-ads-sort/setup.sh first"; exit 1; }
W="$(mktemp -d)"; D="$W/Test Brand"; mkdir -p "$D" "$W/src"
export ADS_SORT_HOME="$W/home"; mkdir -p "$ADS_SORT_HOME"
[ -n "${KEEP:-}" ] && echo "keeping $W" || trap 'rm -rf "$W"' EXIT
ok() { echo "ok   $*"; }
die() { echo "FAIL $*"; exit 1; }

say -o "$W/src/h1.aiff" "My husband said I looked tired. So I tried this nine minute walking routine every morning, and after four weeks my jeans fit again."
say -o "$W/src/h2.aiff" "Nobody tells you this about walking after forty. I tried this nine minute walking routine every morning, and after four weeks my jeans fit again."
say -o "$W/src/h3.aiff" "Stop doing crunches. Your back hates them. Do this chair workout instead, three moves, ten minutes, no equipment needed at all."
mk() { # $1 video source, $2 audio file, $3 output
  ffmpeg -v error -y -f lavfi -i "$1" -i "$2" -filter_complex "[1:a]apad[a]" -map 0:v -map "[a]" -t 35 \
    -c:v libx264 -pix_fmt yuv420p -c:a aac -shortest "$3"
}
N="Ad Library - - 2026-10-01"
mk "testsrc2=size=360x640:rate=25:duration=35" "$W/src/h1.aiff" "$D/$N 17-26-13_1.mp4"
cp "$D/$N 17-26-13_1.mp4" "$D/$N 17-26-13_2.mp4"
ffmpeg -v error -y -i "$D/$N 17-26-13_1.mp4" -c:v libx264 -crf 32 -c:a aac "$D/$N 17-26-13_3.mp4"
mk "testsrc2=size=360x640:rate=25:duration=35" "$W/src/h2.aiff" "$D/$N 18-00-00_1.mp4"
mk "mandelbrot=size=360x640:rate=25" "$W/src/h3.aiff" "$D/$N 19-10-10_1.mp4"
ffmpeg -v error -y -f lavfi -i "smptebars=size=360x360:rate=25:duration=10" -c:v libx264 -pix_fmt yuv420p "$D/$N 20-00-00_1.mp4"
echo "not a video" > "$D/broken.mp4"
(cd "$D" && ls -R) > "$W/before.txt"

cd "$SK"
"$PY" extract.py "$D" 2> "$W/extract.err"
grep -q "skipped 1 unreadable" "$W/extract.err" && ok "corrupt file skipped" || die "corrupt file not reported"
"$PY" sim.py "$D" > /dev/null
"$PY" asr.py "$D"
"$PY" report.py "$D"
S="$("$PY" -c "import sys; sys.argv=['x', sys.argv[1]]; from common import cache_dir, folder; print(cache_dir(folder()))" "$D")"
ls "$S/sheet/s000.jpg" > /dev/null && ok "contact sheet written"
grep -qi "husband" "$S/report.txt" && ok "speech transcribed" || die "no transcript in report"

"$PY" - "$S" <<'EOF'
import json, sys
S = sys.argv[1]
idx = {x["file"].split(" ")[-1]: x["i"] for x in json.load(open(f"{S}/meta.json"))}
fam = [idx["17-26-13_1.mp4"], idx["17-26-13_2.mp4"], idx["17-26-13_3.mp4"], idx["18-00-00_1.mp4"]]
json.dump({"formats": {
    "1_demo": {"families": {"husband-said-tired": fam}, "singles": [idx["19-10-10_1.mp4"]]},
    "2_text-card": {"families": {}, "singles": [idx["20-00-00_1.mp4"]]}},
  "style": {"test-pattern": fam}, "slug": {str(idx["20-00-00_1.mp4"]): "color-bars"}},
  open(f"{S}/families.json", "w"))
EOF
"$PY" plan.py "$D"
grep -q "exact-dup" "$S/plan.txt" && ok "exact copy found" || die "exact copy missed"
grep -q "reencode-dup" "$S/plan.txt" && ok "re-encode found" || die "re-encode missed"
grep -q "1_demo/husband-said-tired/.*_H2" "$S/plan.txt" && ok "hook variant got its own H" || die "hook variant not split"
grep -q "2_text-card/_singles/color-bars__" "$S/plan.txt" && ok "manual slug used" || die "slug missing"

"$PY" apply.py "$D"
[ "$(ls "$D"/*.mp4 | wc -l | tr -d ' ')" = "1" ] && ok "only the corrupt file left in the root" || die "root not clean"
[ "$(find "$D/_by-style" -type l | wc -l | tr -d ' ')" = "2" ] && ok "2 style links written" || die "style links"
[ "$(($(wc -l < "$D/_INDEX.csv") - 1))" = "6" ] && ok "_INDEX.csv has 6 rows" || die "_INDEX.csv row count"
"$PY" apply.py "$D" 2>/dev/null && die "apply ran twice" || ok "second apply refused"
"$PY" extract.py "$D" 2>/dev/null && die "extract ran on a sorted folder" || ok "extract on sorted folder refused"

bash "$D/_undo.sh"
(cd "$D" && ls -R) > "$W/after.txt"
diff "$W/before.txt" "$W/after.txt" && ok "_undo.sh restored the folder exactly" || die "undo left differences"
echo "all checks passed"
