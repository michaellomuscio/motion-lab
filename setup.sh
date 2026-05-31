#!/usr/bin/env bash
# motion-lab setup — installs everything the motion tracker needs, in an isolated venv.
# Safe to re-run. Requires: macOS or Linux, Python 3.9+, and ffmpeg.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"

echo "▸ Checking ffmpeg / ffprobe…"
if ! command -v ffmpeg >/dev/null || ! command -v ffprobe >/dev/null; then
  echo "  ffmpeg not found."
  if command -v brew >/dev/null; then
    echo "  Installing with Homebrew…"; brew install ffmpeg
  else
    echo "  Please install ffmpeg first:"
    echo "    macOS:  brew install ffmpeg   (get brew at https://brew.sh)"
    echo "    Linux:  sudo apt install ffmpeg"
    exit 1
  fi
fi
echo "  ffmpeg: $(ffmpeg -version | head -1)"

echo "▸ Creating Python venv (.venv)…"
python3 -m venv .venv
./.venv/bin/python -m pip install --quiet --upgrade pip

echo "▸ Installing Python packages (OpenCV, numpy, scipy, matplotlib, openpyxl)…"
./.venv/bin/pip install --quiet \
  opencv-contrib-python-headless numpy scipy matplotlib openpyxl

echo "▸ Verifying…"
./.venv/bin/python - <<'PY'
import cv2, numpy, scipy, matplotlib, openpyxl
assert hasattr(cv2,"TrackerCSRT_create"), "CSRT tracker missing"
print("  OpenCV", cv2.__version__, "| CSRT tracker OK")
print("  numpy", numpy.__version__, "| scipy", scipy.__version__)
PY

echo ""
echo "✓ motion-lab is ready."
echo "  Try:  ./.venv/bin/python motiontrack.py inspect path/to/your_video.mov"
