#!/bin/bash
# One-time setup for competitor-ads-sort (macOS). Safe to rerun.
# Creates a Python venv in $ADS_SORT_HOME/venv (default ~/.cache/ads-sort/venv), installs the requirements,
# compiles the Vision OCR helper and downloads the whisper model (about 480 MB for "small").
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HOME_DIR="${ADS_SORT_HOME:-$HOME/.cache/ads-sort}"
VENV="$HOME_DIR/venv"
fail() { echo "setup: $*" >&2; exit 1; }

[ "$(uname)" = "Darwin" ] || fail "macOS only (OCR uses Apple Vision)."
command -v ffmpeg >/dev/null && command -v ffprobe >/dev/null || fail "ffmpeg not found. Install it: brew install ffmpeg"
command -v swiftc >/dev/null || fail "swiftc not found. Install the Xcode command line tools: xcode-select --install"
PY=""
for c in python3.13 python3.12 python3.11 python3.10 python3; do
  if command -v "$c" >/dev/null && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then PY="$c"; break; fi
done
[ -n "$PY" ] || fail "Python 3.10+ not found. Install it: brew install python@3.12"

mkdir -p "$HOME_DIR/bin"
[ -x "$VENV/bin/python" ] || "$PY" -m venv "$VENV"
"$VENV/bin/python" -m pip install -q --upgrade pip
"$VENV/bin/python" -m pip install -q -r "$HERE/requirements.txt"
swiftc -O "$HERE/scripts/ocr.swift" -o "$HOME_DIR/bin/ocr"
"$VENV/bin/python" -c "from faster_whisper.utils import download_model; import os; download_model(os.environ.get('ASR_MODEL', 'small'))"
echo "ready: $VENV/bin/python"
