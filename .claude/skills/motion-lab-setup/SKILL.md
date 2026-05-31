---
name: motion-lab-setup
description: One-time setup for the video motion-tracking lab. Installs ffmpeg + an isolated Python venv with OpenCV, numpy, scipy, matplotlib, and openpyxl, then verifies the CSRT tracker works. Use this once before motion-track, or whenever a teacher says "set up the motion lab", "install the video physics tools", or hits a missing-package error.
---

# Motion Lab — Setup

Your job: get this machine ready to turn a phone video of a moving object into physics data
(position/velocity graphs + a CSV/Excel table). You install two things: **ffmpeg** (extracts
frames, reads frame rate) and a **Python virtual environment** with **OpenCV** (the object
tracker), plus numpy/scipy/matplotlib/openpyxl. Everything lives in `.venv/` inside this
repo so it never touches the system Python.

## Steps

1. **Check ffmpeg.** Run `ffmpeg -version` and `ffprobe -version`.
   - If missing on macOS: `brew install ffmpeg` (if Homebrew isn't installed, point the user to
     https://brew.sh). On Linux: `sudo apt install ffmpeg`.

2. **Run the setup script** from the repo root: `bash setup.sh`
   - It creates `.venv/`, upgrades pip, installs
     `opencv-contrib-python-headless numpy scipy matplotlib openpyxl`, and verifies the
     CSRT tracker instantiates.
   - If `setup.sh` isn't present (skill used standalone), do it manually:
     ```
     python3 -m venv .venv
     .venv/bin/pip install --upgrade pip
     .venv/bin/pip install opencv-contrib-python-headless numpy scipy matplotlib openpyxl
     ```

3. **Verify** and report the versions:
   ```
   .venv/bin/python -c "import cv2,numpy,scipy,matplotlib,openpyxl; \
     assert hasattr(cv2,'TrackerCSRT_create'); print('OpenCV',cv2.__version__,'ready')"
   ```

4. **Tell the user it's ready** and that the next step is the **motion-track** skill (or
   `.venv/bin/python motiontrack.py inspect <video>`).

## Notes / gotchas
- Use `opencv-contrib-python-headless` (not plain `opencv-python`) — the CSRT/KCF trackers
  live in the contrib build, and headless avoids GUI-dependency issues on servers.
- Always invoke Python as `.venv/bin/python` so you use the isolated environment.
- Python 3.9+ is fine. This is a one-time step; once `.venv/` exists you can skip straight to
  tracking.
