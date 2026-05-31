# Motion Lab — video motion tracking for the physics classroom

Turn a phone video of *anything moving* into real physics data — **position & velocity
graphs plus a CSV/Excel table** — using free, open-source tools (ffmpeg + OpenCV) driven by
[Claude Code](https://claude.com/claude-code). It's the open-source equivalent of Tracker,
LoggerPro, or Vernier video analysis: drop a ball, roll a cart down an incline, swing a
pendulum, launch a projectile — and measure it.

No expensive software. No licenses. Often *more* accurate, because a 120/240-fps phone gives
you a precise time stamp on every frame and OpenCV tracks the object with sub-pixel precision.

<p align="center"><img src="examples/example_freefall_strobe.png" width="280" alt="strobe composite of a falling deck with tracking boxes"></p>

> A deck of cards in free fall, caught at nine points by the tracker — the kind of "strobe
> photo" this produces automatically. Fitted acceleration: **R² = 0.9999.**

---

## What you get from one video

For every clip you analyze, Motion Lab writes a folder with:

| file | what it is |
|---|---|
| `track.csv` / `track.xlsx` | the data: frame, time, x, y, vx, vy, speed (pixels — and meters if you include a ruler) |
| `position.png` | x(t) and y(t) with the kinematic fit |
| `velocity.png` | vx(t), vy(t), speed(t) |
| `annotated.mp4` | your video with the tracking box + trail drawn on |
| `strobe.png` | a multi-exposure composite of the whole motion |
| `report.txt` | the fitted acceleration(s), measured **g** (if vertical + calibrated), and R² |

---

## Quick start (teachers)

You need a Mac or Linux machine, [Claude Code](https://claude.com/claude-code), and a video.

```bash
git clone https://github.com/michaellomuscio/motion-lab.git
cd motion-lab
bash setup.sh          # installs ffmpeg (if needed) + an isolated Python env with OpenCV
```

Then either drive it through Claude Code (recommended — see **Skills** below) or run it
directly:

```bash
# 1) look at the video: get fps, frame count, and a contact sheet of frames
.venv/bin/python motiontrack.py inspect my_video.mov

# 2) track the object (read its box X,Y,W,H off a frame) and analyze
.venv/bin/python motiontrack.py track my_video.mov \
    --bbox 305,393,105,130 --fps 120 --motion free \
    --scale-px 160 --scale-len-m 0.30      # optional: a 0.30 m ruler spanning 160 px → meters
```

That's it — open the `*_motion/` folder for your graphs, data, and annotated video.

---

## The two Claude Code skills (the easy way)

This repo ships two skills so you don't have to remember any commands. In Claude Code, just
talk to it:

### `motion-lab-setup`
> *"Set up the motion lab."*

Installs ffmpeg + the Python environment and verifies the tracker. Run once.

### `motion-track`
> *"Track the ball rolling down the ramp in `ramp.mov` and make position and velocity graphs."*

Claude **looks at the first frame, finds your object, and tracks it** — then hands you the
graphs, the CSV/Excel table, and an annotated video. Claude doing the "find the object" step
is exactly what makes this work: paid tools make a *human* click the object in frame one; here
the AI does it.

Works for free-fall, inclines, projectiles, pendulums, carts — anything you can see move.

---

## How it works (the pipeline)

```
 phone video ──ffmpeg──▶ frames ──Claude reads frame 1──▶ object box
                                                              │
                                                       OpenCV CSRT tracker
                                                              │
                                              x,y per frame  (sub-pixel)
                                                              │
                              numpy/scipy: velocities + least-squares kinematic fit
                                                              │
                     ┌────────────┬───────────────┬──────────┴───────────┐
               position.png   velocity.png   track.csv/.xlsx     annotated.mp4 + strobe.png
```

1. **ffmpeg** extracts every frame and reads the true frame rate (your time axis).
2. **You/Claude** read the object's bounding box off the first frame — this is the one piece
   of judgment a paid tool offloads onto a human clicking the screen.
3. **OpenCV's CSRT tracker** follows that exact object frame to frame, ignoring the rest of
   the scene (including a person standing in shot).
4. **numpy/scipy** compute velocity (finite differences) and fit position to
   y = y₀ + v₀t + ½at², recovering acceleration and R².
5. **matplotlib + ffmpeg** render the graphs, the annotated video, and the strobe image;
   **openpyxl** writes the Excel file.

---

## Getting good data (the take matters)

The tool is only as good as the video. For classroom-quality results:

- **Tripod.** A locked camera makes the background static and tracking rock-solid.
- **Keep the subject out of frame** (or only a hand). A person standing in shot the whole
  time is the #1 reason naive tracking fails — initialize on the object and it's fine, but a
  clean shot is better.
- **Put a ruler / meter stick in frame**, in the *same plane* as the motion, for real-world
  scale. Without it you still get perfect-shaped graphs in pixels; with it you get meters and
  a measured **g**.
- **Shoot at 120 or 240 fps.** More time resolution = a cleaner fit.
- **Plain background, good light.**

Even a messy clip (person in frame, no ruler) salvages surprisingly well — the example image
above came from exactly that — but a 5-minute tripod-and-ruler reshoot turns "salvage" into a
lab you can hand to students.

---

## Requirements

- macOS or Linux, Python 3.9+
- **ffmpeg** (`setup.sh` installs it via Homebrew on macOS, or `sudo apt install ffmpeg`)
- Python packages (installed into `.venv/` by `setup.sh`): `opencv-contrib-python-headless`,
  `numpy`, `scipy`, `matplotlib`, `openpyxl`

Everything stays in the repo's `.venv/` — your system Python is untouched.

---

## Example

`examples/` contains real output from a deck-of-cards free-fall clip (120 fps): the strobe
image, position and velocity graphs, and the data table. The fit recovered constant downward
acceleration at **R² = 0.9999** — clean free-fall, straight from a phone.

---

## License

MIT. Built by Michael Lomuscio. Made for teachers and students — use it, remix it, share it.
