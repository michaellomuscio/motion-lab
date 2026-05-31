---
name: motion-track
description: Track a moving object in a video and produce physics data — position & velocity graphs plus a CSV/Excel table and an annotated video. Works for free-fall, a ball rolling down an incline, a projectile arc, a pendulum, a cart — anything visibly moving. Use when a teacher says "track the motion of X in this video", "measure the acceleration / velocity of this", "make position and velocity graphs from this clip", or "do the physics lab on this video".
---

# Motion Track

Turn a phone video of a moving object into a real physics dataset, the way Tracker /
LoggerPro do — but free, in the terminal, often more accurate. You are the part that a paid
tool makes the human do: **you look at the first frame, find the object, and hand its box to
the tracker.** OpenCV's CSRT tracker follows it from there; ffmpeg + numpy do the rest.

Requires the **motion-lab-setup** skill to have run (there must be a `.venv/`). If `import cv2`
fails, run setup first.

## The workflow

1. **Get the video + the question.** Ask the user (if not given): what's the moving object,
   what motion is it (free-fall / incline / projectile / pendulum / generic), and the capture
   **fps** (very important — 120 or 240 on most phones; they may need to check). If they want
   real-world units (meters, m/s²), ask whether there's a **ruler or known length visible in
   the video** in the same plane as the motion.

2. **Inspect:**
   ```
   .venv/bin/python motiontrack.py inspect "<video>"
   ```
   This prints size/fps/frame-count and writes `<video>_motion/contact_sheet.png`. It also
   extracts every frame to `<video>_motion/frames/`.

3. **Find the object's box — this is the key judgment step.** READ frames from
   `<video>_motion/frames/` (open `f_00001.png`, or whichever is the start of the motion).
   - Identify the moving object and read its bounding box in **full-resolution pixels**:
     `X,Y` = top-left corner, `W,H` = width,height. Crop/zoom frames as needed to read exact
     pixels. Pick a frame where the object is clearly separated and about to start moving;
     pass that as `--start-frame`.
   - If the user wants meters: also find the **ruler's** box and note its real length.
   - Sanity-check by looking at 2–3 frames that the object actually moves and stays in view.

4. **Track + analyze:**
   ```
   .venv/bin/python motiontrack.py track "<video>" \
     --bbox X,Y,W,H --fps <FPS> --motion <free|incline|projectile|generic> \
     [--start-frame N --end-frame M] \
     [--scale-px N --scale-len-m M  |  --scale-bbox X,Y,W,H --scale-len-m M] \
     --out "<outdir>"
   ```

5. **Verify the track is real, then report.** Open `<outdir>/annotated.mp4` (or `strobe.png`)
   and confirm the box is on the object the whole time, not on a person/background. Check the
   report's **R²** — for clean kinematics it should be ≥ ~0.99. Then summarize:
   - the fitted acceleration(s) (and **g** if vertical + calibrated),
   - point them to `track.csv` / `track.xlsx` (the data), `position.png`, `velocity.png`,
     `annotated.mp4`, `strobe.png`.

## Outputs (in `<outdir>`)
`track.csv` & `track.xlsx` (frame, t, x, y, vx, vy, speed — px and meters if calibrated) ·
`position.png` · `velocity.png` · `annotated.mp4` · `strobe.png` · `report.txt`

## Hard-won tips (read these)
- **A person in the frame is the #1 failure mode.** If the subject stays on screen, naive
  motion-detection locks onto them, not the object. CSRT with an explicit `--bbox` on the
  object avoids this — always initialize on the object, never auto-detect.
- **Best results = a tracking-friendly take:** camera on a tripod, object is the main moving
  thing, plain background, a ruler/meter-stick in the plane of motion for scale, 120/240 fps.
  Tell the teacher this for next time — it's the difference between "salvage" and "publishable".
- **Verify fps.** ffprobe's container fps can differ from true capture fps; if the fitted g is
  off by a constant factor, the fps is usually wrong.
- **No ruler? Still useful.** You get pixel-accurate kinematics and perfect-shaped graphs;
  you just can't state meters. (You can calibrate later if any known length is visible.)
- **Re-pick the window.** If the object is occluded at the start or bounces at the end, set
  `--start-frame`/`--end-frame` to the clean free-motion span.
