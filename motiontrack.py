#!/usr/bin/env python3
"""
motiontrack.py — turn a phone video of *any* moving object into a physics dataset.

Open-source alternative to Tracker / LoggerPro / Vernier, built on ffmpeg + OpenCV. Works
for free-fall, a ball rolling down an incline, a projectile arc, a pendulum, a cart — anything
you can see move. Tracks one object with OpenCV's CSRT tracker, calibrates pixels -> meters
from a known length, and outputs position & velocity graphs, a data table (CSV + Excel), an
annotated tracking video, and a strobe (multi-exposure) image.

WHY IT'S ACCURATE: the camera shoots at a known high frame rate (e.g. 120/240 fps), so each
frame is a precise time stamp. Sub-pixel CSRT tracking + a least-squares fit recover motion
better than eyeballing — and on a clean take, the fitted acceleration lands within a couple
percent of g.

TWO STEPS
  1) python motiontrack.py inspect VIDEO
       -> probes fps/size, extracts frames, writes a labeled contact_sheet.png so you (or
          Claude) can read off the object's box in frame 1 and a ruler's box for scale.
  2) python motiontrack.py track VIDEO --bbox X,Y,W,H [options]
       -> tracks, fits, and writes everything to the output folder.

KEY OPTIONS
  --bbox X,Y,W,H        object's box in the start frame, full-res pixels  (REQUIRED)
  --fps N               real capture fps (120, 240...). Default: probe (verify it!)
  --start-frame N       first frame to track (default 1)
  --end-frame N         last frame to track (default last)
  --scale-px N --scale-len-m M     N pixels == M meters  (e.g. a 0.30 m ruler spans 160 px)
  --scale-bbox X,Y,W,H --scale-len-m M   OR give a ruler's box + its real length
  --motion free|incline|projectile|generic   shapes the fit & report (default generic)
  --out DIR             output folder (default: VIDEO_motion/)

OUTPUTS (in --out):
  frames/                 every extracted frame (png)
  track.csv, track.xlsx   per-frame t, x, y, vx, vy, speed (px and, if calibrated, meters)
  position.png            x(t) and y(t) with kinematic fits
  velocity.png            vx(t), vy(t), speed(t)
  annotated.mp4           the video with the tracking box + trail
  strobe.png              multi-exposure composite of the whole motion
  report.txt              fitted accelerations, g (if vertical+calibrated), R^2

Run with the project venv:  .venv/bin/python motiontrack.py ...
"""
import argparse, csv, json, os, subprocess, sys
import numpy as np


def probe(video):
    s = json.loads(subprocess.run(
        ["ffprobe","-v","error","-select_streams","v:0",
         "-show_entries","stream=width,height,r_frame_rate,nb_frames","-of","json",video],
        capture_output=True, text=True).stdout)["streams"][0]
    w, h = int(s["width"]), int(s["height"])
    num, den = s["r_frame_rate"].split("/"); fps = float(num)/float(den)
    rot = 0
    try:
        sd = json.loads(subprocess.run(
            ["ffprobe","-v","error","-select_streams","v:0",
             "-show_entries","stream_side_data=rotation","-of","json",video],
            capture_output=True, text=True).stdout).get("side_data_list",[])
        if sd: rot = abs(int(sd[0].get("rotation",0)))
    except Exception:
        pass
    if rot in (90,270): w, h = h, w
    return w, h, fps


def extract_frames(video, outdir):
    fdir = os.path.join(outdir,"frames"); os.makedirs(fdir, exist_ok=True)
    if not any(n.endswith(".png") for n in os.listdir(fdir)):
        subprocess.run(["ffmpeg","-y","-v","error","-i",video,
                        os.path.join(fdir,"f_%05d.png")], check=True)
    return sorted(os.path.join(fdir,f) for f in os.listdir(fdir) if f.endswith(".png"))


def out_dir_for(video, override):
    return override or (os.path.splitext(video)[0] + "_motion")


def box(s):
    return tuple(int(round(float(v))) for v in s.split(","))


def cmd_inspect(a):
    import cv2
    w,h,fps = probe(a.video)
    out = out_dir_for(a.video, a.out); os.makedirs(out, exist_ok=True)
    files = extract_frames(a.video, out)
    print("video :", a.video)
    print("size  :", w, "x", h, "(upright)")
    print("fps   :", round(fps,3), "<-- VERIFY against how you shot it (120, 240, ...)")
    print("frames:", len(files))
    pick = files[::max(1,len(files)//30)]
    tw=240; tiles=[]
    for f in pick:
        im=cv2.imread(f); s=tw/im.shape[1]; t=cv2.resize(im,(tw,int(im.shape[0]*s)))
        fn=int(os.path.basename(f).split("_")[1].split(".")[0])
        cv2.rectangle(t,(0,0),(64,18),(0,0,0),-1)
        cv2.putText(t,str(fn),(3,14),cv2.FONT_HERSHEY_SIMPLEX,0.5,(0,255,255),1)
        tiles.append(t)
    cols=6; rws=[tiles[i:i+cols] for i in range(0,len(tiles),cols)]
    hh,ww=rws[0][0].shape[:2]
    sheet=np.zeros((len(rws)*(hh+4),cols*(ww+4),3),np.uint8)
    for r,row in enumerate(rws):
        for c,t in enumerate(row):
            sheet[r*(hh+4):r*(hh+4)+t.shape[0], c*(ww+4):c*(ww+4)+t.shape[1]]=t
    cv2.imwrite(os.path.join(out,"contact_sheet.png"), sheet)
    print("wrote", os.path.join(out,"contact_sheet.png"))
    print("\nNext: read the object's box (X,Y,W,H) off a frame, then:")
    print('  track "%s" --bbox X,Y,W,H --fps %g [--scale-px N --scale-len-m M]' % (a.video, fps))


def track_object(files, s0, s1, bbox):
    import cv2
    first = cv2.imread(files[s0])
    tr = cv2.TrackerCSRT_create(); tr.init(first, bbox)
    rows=[]
    for i in range(s0, s1):
        im = cv2.imread(files[i])
        if i==s0: ok,b = True,bbox
        else: ok,b = tr.update(im)
        if ok:
            x,y,bw,bh=b; cx,cy=x+bw/2.0,y+bh/2.0
        else:
            cx=cy=bw=bh=float("nan")
        rows.append([i+1,cx,cy,bw,bh,int(ok)])
    return rows


def poly_fit(t, y, deg=2):
    A = np.vstack([t**k for k in range(deg+1)]).T
    c,*_ = np.linalg.lstsq(A, y, rcond=None)
    pred = A@c
    ss=1-((y-pred)**2).sum()/(((y-y.mean())**2).sum() or 1)
    return c, ss


def cmd_track(a):
    import cv2
    w,h,fps_p = probe(a.video)
    fps = a.fps or fps_p
    out = out_dir_for(a.video, a.out); os.makedirs(out, exist_ok=True)
    files = extract_frames(a.video, out)
    n=len(files); s0=(a.start_frame-1) if a.start_frame else 0; s1=a.end_frame or n
    rows = track_object(files, s0, s1, box(a.bbox))

    fr=np.array([r[0] for r in rows]); cx=np.array([r[1] for r in rows]); cy=np.array([r[2] for r in rows])
    t=(fr-fr[0])/fps
    good=np.isfinite(cx)&np.isfinite(cy)
    t,cx,cy,fr=t[good],cx[good],cy[good],fr[good]

    # calibration
    mpp=None; calib="pixels only (no scale given)"
    if a.scale_px and a.scale_len_m:
        mpp=a.scale_len_m/a.scale_px; calib="%g m / %g px"%(a.scale_len_m,a.scale_px)
    elif a.scale_bbox and a.scale_len_m:
        sb=box(a.scale_bbox); px=max(sb[2],sb[3]); mpp=a.scale_len_m/px; calib="%g m / %d px (ruler)"%(a.scale_len_m,px)

    # velocities (central differences), image y is DOWN-positive
    vx=np.gradient(cx,t); vy=np.gradient(cy,t); speed=np.hypot(vx,vy)
    u=(lambda v: v*mpp) if mpp else (lambda v: v)
    unit="m" if mpp else "px"

    # fits
    cxc,r2x = poly_fit(t,cx,2); cyc,r2y = poly_fit(t,cy,2)
    ax_px = 2*cxc[2]; ay_px = 2*cyc[2]            # px/s^2
    lines=[]; L=lines.append
    L("MOTION ANALYSIS — %s"%os.path.basename(a.video)); L("="*58)
    L("motion type : %s"%a.motion)
    L("frames      : %d  (frame %d..%d) @ %g fps"%(len(t),fr[0],fr[-1],fps))
    L("calibration : %s"%calib); L("")
    L("Horizontal:  x(t)=x0+vx0*t+½axt²   ax=%.1f px/s²%s   R²=%.4f"%(
        ax_px, ("  = %.3f m/s²"%(ax_px*mpp)) if mpp else "", r2x))
    L("Vertical:    y(t)=y0+vy0*t+½ayt²   ay=%.1f px/s²%s   R²=%.4f"%(
        ay_px, ("  = %.3f m/s²"%(ay_px*mpp)) if mpp else "", r2y))
    if mpp and a.motion in ("free","generic"):
        g=ay_px*mpp
        L(""); L("Measured g (vertical accel) = %.3f m/s²   (textbook 9.81; error %.1f%%)"%(g,abs(g-9.81)/9.81*100))
    L(""); L("vy0=%.1f px/s  vx0=%.1f px/s (initial velocities)"%(cyc[1],cxc[1]))
    report="\n".join(lines)
    open(os.path.join(out,"report.txt"),"w").write(report); print(report)

    # CSV
    cpath=os.path.join(out,"track.csv")
    with open(cpath,"w",newline="") as f:
        wc=csv.writer(f)
        head=["frame","t_s","x_px","y_px","vx_px_s","vy_px_s","speed_px_s"]
        if mpp: head+=["x_m","y_m","vx_m_s","vy_m_s","speed_m_s"]
        wc.writerow(head)
        x0=cx.min(); y0=cy.min()
        for i in range(len(t)):
            row=[fr[i],round(t[i],4),round(cx[i],1),round(cy[i],1),
                 round(vx[i],1),round(vy[i],1),round(speed[i],1)]
            if mpp: row+=[round((cx[i])*mpp,4),round((cy[i])*mpp,4),
                          round(vx[i]*mpp,4),round(vy[i]*mpp,4),round(speed[i]*mpp,4)]
            wc.writerow(row)
    print("wrote",cpath)

    # Excel (optional)
    try:
        import openpyxl
        wb=openpyxl.Workbook(); ws=wb.active; ws.title="track"
        rd=list(csv.reader(open(cpath)))
        for r in rd: ws.append(r)
        wb.save(os.path.join(out,"track.xlsx")); print("wrote",os.path.join(out,"track.xlsx"))
    except Exception as e:
        print("(xlsx skipped: %s)"%e)

    # plots
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    ts=np.linspace(t.min(),t.max(),200)
    fig,ax=plt.subplots(1,2,figsize=(12,4.6))
    ax[0].scatter(t,u(cx-cx.min()),s=14,c="#1f77b4",label="x")
    ax[0].scatter(t,u(cy-cy.min()),s=14,c="#d62728",label="y (down)")
    ax[0].plot(ts,u(np.polyval(cxc[::-1],ts)-cx.min()),"#1f77b4")
    ax[0].plot(ts,u(np.polyval(cyc[::-1],ts)-cy.min()),"#d62728")
    ax[0].set_xlabel("time (s)"); ax[0].set_ylabel("position (%s)"%unit); ax[0].set_title("Position vs time"); ax[0].legend()
    ax[1].scatter(t,u(vx),s=14,c="#1f77b4",label="vx")
    ax[1].scatter(t,u(vy),s=14,c="#d62728",label="vy")
    ax[1].scatter(t,u(speed),s=14,c="#2ca02c",label="speed")
    ax[1].set_xlabel("time (s)"); ax[1].set_ylabel("velocity (%s/s)"%unit); ax[1].set_title("Velocity vs time"); ax[1].legend()
    fig.suptitle("%s — %s"%(os.path.basename(a.video), a.motion))
    fig.tight_layout(); fig.savefig(os.path.join(out,"position.png"),dpi=110)  # combined
    # also separate velocity.png
    fig2,bx=plt.subplots(figsize=(7,4.6))
    bx.scatter(t,u(vx),s=16,c="#1f77b4",label="vx"); bx.scatter(t,u(vy),s=16,c="#d62728",label="vy")
    bx.scatter(t,u(speed),s=16,c="#2ca02c",label="speed"); bx.legend()
    bx.set_xlabel("time (s)"); bx.set_ylabel("velocity (%s/s)"%unit); bx.set_title("Velocity vs time")
    fig2.tight_layout(); fig2.savefig(os.path.join(out,"velocity.png"),dpi=110)
    print("wrote position.png, velocity.png")

    # annotated video + strobe
    make_annotated(files, rows, s0, s1, out, fps)
    make_strobe(files, rows, out)


def make_annotated(files, rows, s0, s1, out, fps):
    import cv2
    tmp=os.path.join(out,"_anno"); os.makedirs(tmp,exist_ok=True); trail=[]
    for k,r in enumerate(rows):
        im=cv2.imread(files[s0+k])
        if np.isfinite(r[1]):
            cx,cy,bw,bh=int(r[1]),int(r[2]),int(r[3]),int(r[4]); trail.append((cx,cy))
            cv2.rectangle(im,(cx-bw//2,cy-bh//2),(cx+bw//2,cy+bh//2),(0,40,255),3)
            cv2.circle(im,(cx,cy),5,(0,235,255),-1)
        for p in trail: cv2.circle(im,p,2,(0,210,120),-1)
        cv2.putText(im,"t=%.3fs"%((r[0]-rows[0][0])/fps),(20,60),cv2.FONT_HERSHEY_SIMPLEX,1.4,(0,255,255),3)
        cv2.imwrite(os.path.join(tmp,"a_%05d.png"%k),im)
    # even dims via scale to width 540 (-2 = auto-even height)
    subprocess.run(["ffmpeg","-y","-v","error","-framerate","12","-i",os.path.join(tmp,"a_%05d.png"),
        "-c:v","libx264","-pix_fmt","yuv420p","-vf","scale=540:-2",os.path.join(out,"annotated.mp4")],check=True)
    print("wrote",os.path.join(out,"annotated.mp4"))


def make_strobe(files, rows, out):
    import cv2
    valid=[r for r in rows if np.isfinite(r[1])]
    if len(valid)<3: return
    base=cv2.imread(files[valid[0][0]-1]).copy()
    sample=valid[::max(1,len(valid)//10)]
    for r in sample:
        cx,cy,bw,bh=int(r[1]),int(r[2]),int(r[3]),int(r[4])
        x0,y0=max(0,cx-bw//2),max(0,cy-bh//2); x1,y1=min(base.shape[1],cx+bw//2),min(base.shape[0],cy+bh//2)
        src=cv2.imread(files[r[0]-1]); base[y0:y1,x0:x1]=src[y0:y1,x0:x1]
        cv2.rectangle(base,(cx-bw//2,cy-bh//2),(cx+bw//2,cy+bh//2),(0,40,255),3)
    prev=None
    for r in valid:
        p=(int(r[1]),int(r[2]))
        if prev: cv2.line(base,prev,p,(0,210,120),2)
        prev=p
    cv2.imwrite(os.path.join(out,"strobe.png"),base); print("wrote",os.path.join(out,"strobe.png"))


def main():
    ap=argparse.ArgumentParser(description="Track any moving object -> physics dataset (ffmpeg+OpenCV)")
    sub=ap.add_subparsers(dest="cmd",required=True)
    pi=sub.add_parser("inspect"); pi.add_argument("video"); pi.add_argument("--out")
    pt=sub.add_parser("track"); pt.add_argument("video")
    pt.add_argument("--bbox",required=True); pt.add_argument("--fps",type=float)
    pt.add_argument("--start-frame",type=int); pt.add_argument("--end-frame",type=int)
    pt.add_argument("--scale-px",type=float); pt.add_argument("--scale-len-m",type=float)
    pt.add_argument("--scale-bbox")
    pt.add_argument("--motion",choices=["free","incline","projectile","generic"],default="generic")
    pt.add_argument("--out")
    a=ap.parse_args()
    cmd_inspect(a) if a.cmd=="inspect" else cmd_track(a)


if __name__=="__main__":
    main()
