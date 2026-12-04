"""AI ke likhe simulation code ko chalata hai (alag process, bina secrets ke).

    python sim_runner.py <code.py> <out_video.mp4> <events.json> [--seconds N] [--test]

AI code ka contract (sim_ai.py prompt mein bhi likha hai):
    TITLE = "screen ke upar hook text"
    def setup(rng) -> state                      # rng = numpy Generator
    def step(state, dt, t) -> list[dict]          # physics; events jaise {"pitch": 0..1, "vol": 0..1, "kind": "hit"}
    def draw(state, img, d, t)                    # img: PIL RGB 1080x1920, d: ImageDraw — poora frame banao
    def done(state, t) -> bool                    # True = khatam (finale ke baad)
    def progress(state) -> float (optional)      # 0..1, bar dikhane ke liye
"""
import importlib.util
import json
import os
import subprocess
import sys
import time

import numpy as np
from PIL import Image, ImageDraw

W, H, FPS = 1080, 1920, 30


def load(path):
    spec = importlib.util.spec_from_file_location("aisim", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for fn in ("setup", "step", "draw", "done"):
        if not callable(getattr(mod, fn, None)):
            raise RuntimeError(f"code mein '{fn}' function nahi hai")
    return mod


def _font(size):
    from PIL import ImageFont
    import glob
    import os
    for pat in ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                "/usr/share/fonts/**/DejaVuSans-Bold.ttf", "/usr/share/fonts/**/NotoSans-Bold.ttf"):
        hits = glob.glob(pat, recursive=True) if "*" in pat else ([pat] if os.path.exists(pat) else [])
        if hits:
            return ImageFont.truetype(hits[0], size)
    return ImageFont.load_default()


_F = {}


def overlay(img, title, t, fin):
    """Hook title (upar), 'Watch till the end' (shuru), CTA (ant) — har video mein."""
    d = ImageDraw.Draw(img)
    if "t" not in _F:
        _F["t"], _F["s"] = _font(58), _font(46)
    if title:
        words, lines, cur = title.split(), [], ""
        for w in words:
            if d.textlength((cur + " " + w).strip(), font=_F["t"]) > 980 and cur:
                lines.append(cur); cur = w
            else:
                cur = (cur + " " + w).strip()
        lines.append(cur)
        for i, ln in enumerate(lines[:2]):
            d.text((W / 2, 170 + i * 70), ln, font=_F["t"], fill=(255, 255, 255), anchor="mm", stroke_width=6,
                   stroke_fill=(0, 0, 0))
    if t < 3.0:
        d.text((W / 2, 1640), "Watch till the end!", font=_F["s"], fill=(255, 230, 80), anchor="mm", stroke_width=5,
               stroke_fill=(0, 0, 0))
    if fin is not None and t > fin + 0.8:
        d.text((W / 2, 1640), "What should I simulate next?", font=_F["s"], fill=(255, 230, 80), anchor="mm",
               stroke_width=5, stroke_fill=(0, 0, 0))


def check(code, ev_path):
    """Pura simulation (48s tak) bina video ke: finale kab aaya, cheezein hil rahi hain, draw kitna tez hai."""
    mod = load(code)
    state = mod.setup(np.random.default_rng(int(os.environ.get("SIM_SEED", time.time())) % 100000))
    events, finished, finale_t, std, diffs, slow = [], None, None, [], [], 0.0
    prev = None
    t0 = time.time()
    for f in range(int(48 * FPS)):
        t = f / FPS
        for sub in range(4):
            for e in (mod.step(state, 1 / FPS / 4, t + sub / FPS / 4) or [])[:20]:
                if isinstance(e, dict):
                    events.append(str(e.get("kind", "hit")))
                    if e.get("kind") == "finale" and finale_t is None:
                        finale_t = t
        if f % 45 == 0 or (finale_t is not None and f % 10 == 0):
            img = Image.new("RGB", (W, H))
            d0 = time.time()
            mod.draw(state, img, ImageDraw.Draw(img), t)
            slow = max(slow, time.time() - d0)
            a = np.asarray(img.convert("RGB").resize((54, 96)), dtype=np.float32)
            std.append(float(a.std()))
            if prev is not None:
                diffs.append(float(np.abs(a - prev).mean()))
            prev = a
        if finished is None and mod.done(state, t):
            finished = t
            break
        if time.time() - t0 > 240:
            break
    json.dump({"finished": finished, "finale_t": finale_t, "n_events": len(events), "visual_std": std,
               "motion": float(np.mean(diffs)) if diffs else 0.0, "max_draw": slow, "secs": time.time() - t0},
              open(ev_path, "w"))


def main():
    if "--check" in sys.argv:
        return check(sys.argv[1], sys.argv[3])
    code, out, ev_path = sys.argv[1:4]
    seconds = 48.0
    test = "--test" in sys.argv
    if "--seconds" in sys.argv:
        seconds = float(sys.argv[sys.argv.index("--seconds") + 1])
    mod = load(code)
    rng = np.random.default_rng(int(os.environ.get("SIM_SEED", time.time())) % 100000)
    state = mod.setup(rng)
    events, n_frames, t0 = [], 0, time.time()
    ff = None
    if not test:
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                               "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                               "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    max_frames = int(seconds * FPS)
    finished_at = None
    stats = []
    for f in range(max_frames):
        t = f / FPS
        for sub in range(4):
            evs = mod.step(state, 1 / FPS / 4, t + sub / FPS / 4) or []
            for e in evs[:20]:
                if isinstance(e, dict):
                    events.append({"t": t, "pitch": float(e.get("pitch", 0.5)), "vol": float(e.get("vol", 0.5)),
                                   "kind": str(e.get("kind", "hit"))[:12]})
        img = Image.new("RGB", (W, H), (0, 0, 0))
        mod.draw(state, img, ImageDraw.Draw(img), t)
        if img.size != (W, H) or img.mode != "RGB":
            img = img.convert("RGB").resize((W, H))
        overlay(img, str(getattr(mod, "TITLE", ""))[:60], t, finished_at)
        n_frames += 1
        if f % 15 == 0:
            a = np.asarray(img.resize((54, 96)))
            stats.append(float(a.std()))
        if ff:
            ff.stdin.write(img.tobytes())
        if finished_at is None and mod.done(state, t):
            finished_at = t
        if finished_at is not None and t >= finished_at:
            break
        if test and t > 6.0:
            break
        if time.time() - t0 > 1500:
            break
    if ff:
        ff.stdin.close()
        ff.wait()
    prog = None
    if callable(getattr(mod, "progress", None)):
        try:
            prog = float(mod.progress(state))
        except Exception:  # noqa: BLE001
            prog = None
    json.dump({"events": events, "frames": n_frames, "finished": finished_at, "title": str(getattr(mod, "TITLE", ""))[:60],
               "visual_std": stats, "progress": prog, "secs": time.time() - t0}, open(ev_path, "w"))


if __name__ == "__main__":
    main()
