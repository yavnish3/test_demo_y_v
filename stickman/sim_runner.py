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
from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 1920
FPS = int(os.environ.get("SIM_FPS") or 30)        # render 60fps (smooth); physics hamesha 1/120s
SUB = max(1, 120 // FPS)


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
_POST = {}


def polish(img, prev, shake, trails):
    """Viral-sim look: neon bloom, chalti cheezon ke trails, vignette, blast pe shake. Return: (img, arr)."""
    arr = np.asarray(img, dtype=np.float32)
    if prev is not None and trails > 0:
        arr = np.maximum(arr, prev * trails)                          # roshni ki lakeer (static bg pe asar nahi)
    small = Image.fromarray(arr.astype(np.uint8)).resize((W // 4, H // 4), Image.BILINEAR)
    b = np.clip(np.asarray(small, dtype=np.float32) - 120.0, 0, None) * 1.5
    bl = Image.fromarray(np.clip(b, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(7))
    bl = np.asarray(bl.resize((W, H), Image.BILINEAR), dtype=np.float32)
    if "vig" not in _POST:
        yy, xx = np.mgrid[0:H, 0:W]
        r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 * 0.8 + ((yy - H / 2) / (H / 2)) ** 2 * 0.55)
        _POST["vig"] = np.clip(1.08 - np.clip(r - 0.5, 0, 1) * 0.6, 0.6, 1.0)[..., None].astype(np.float32)
    out = (arr + bl * 0.65) * _POST["vig"]
    if shake > 0:
        dx, dy = (np.random.randint(-1, 2, 2) * int(18 * shake))
        out = np.roll(out, (int(dy), int(dx)), axis=(0, 1))
    trail_src = arr
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)), trail_src


def clean_title(title):
    import re
    title = re.sub(r"#\w+", "", title)
    return " ".join("".join(ch for ch in title if ord(ch) < 0x2000).split())


def overlay(img, title, t, fin, song=None, finale_t=None, cta=None):
    """Hook title (upar), 'Watch till the end' (shuru), CTA (ant) — har video mein."""
    d = ImageDraw.Draw(img)
    title = clean_title(title)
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
    if song and (finale_t is None or t < finale_t + 0.3):
        d.text((W / 2, 1585), "Guess the song!", font=_F["s"], fill=(140, 230, 255), anchor="mm", stroke_width=5,
               stroke_fill=(0, 0, 0))
    if song and finale_t is not None and t >= finale_t + 0.3:
        d.text((W / 2, 1585), f"Song: {song}", font=_F["t"], fill=(140, 230, 255), anchor="mm", stroke_width=6,
               stroke_fill=(0, 0, 0))
    if t < 3.0:
        d.text((W / 2, 1660), "Watch till the end!", font=_F["s"], fill=(255, 230, 80), anchor="mm", stroke_width=5,
               stroke_fill=(0, 0, 0))
    if fin is not None and t > fin + 0.8:                       # blast ke baad: comment karne ka sawaal
        d.text((W / 2, 1670), clean_title(cta or "What should I simulate next?")[:44], font=_F["s"], fill=(255, 230, 80),
               anchor="mm", stroke_width=5, stroke_fill=(0, 0, 0))


def check(code, ev_path):
    """Pura simulation (48s tak) bina video ke: finale kab aaya, cheezein hil rahi hain, draw kitna tez hai."""
    mod = load(code)
    state = mod.setup(np.random.default_rng(int(os.environ.get("SIM_SEED", time.time())) % 100000))
    events, finished, finale_t, std, diffs, slow = [], None, None, [], [], 0.0
    out_frac = []
    prev = None
    t0 = time.time()
    for f in range(int(48 * 30)):
        t = f / 30
        for sub in range(4):
            for e in (mod.step(state, 1 / 120, t + sub / 120) or [])[:20]:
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
            if finale_t is None:                              # finale se pehle: kya cheezein arena se bahar hain?
                big = np.asarray(img.convert("L").resize((108, 192)), dtype=np.float32)
                bright = big > 140
                tot = bright[:34].sum() + bright[50:].sum() + 1
                # play area: x 100-980, y 500-1560 (HUD patti y 340-500 chhod ke)
                outside = bright[:34].sum() + bright[156:].sum() + bright[50:156, :10].sum() + bright[50:156, 98:].sum()
                out_frac.append(float(outside / tot))
            if prev is not None:
                diffs.append(float(np.abs(a - prev).mean()))
            prev = a
        if finished is None and mod.done(state, t):
            finished = t
            break
        if time.time() - t0 > 240:
            break
    json.dump({"finished": finished, "finale_t": finale_t, "n_events": len(events), "visual_std": std,
               "motion": float(np.mean(diffs)) if diffs else 0.0, "max_draw": slow, "secs": time.time() - t0,
               "outside": float(np.mean(out_frac)) if out_frac else 0.0},
              open(ev_path, "w"))


def main():
    if "--check" in sys.argv:
        return check(sys.argv[1], sys.argv[3])
    code, out, ev_path = sys.argv[1:4]
    try:
        import qc                                       # QC: screen pe likhe akshar font mein hain? (□ dabba nahi)
        qc.track_text()
    except Exception:  # noqa: BLE001
        qc = None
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
    song = os.environ.get("SIM_SONG") or None
    trails = float(getattr(mod, "TRAILS", 0.55)) ** (30 / FPS)       # 60fps pe bhi utni hi lambi lakeer
    first = None
    prev, finale_t = None, None
    slow_at = getattr(mod, "SLOWMO", None)          # progress >= ye -> blast se pehle slow-motion (max 1.6s video)
    has_prog = callable(getattr(mod, "progress", None))
    sim_t, slow_used = 0.0, 0.0
    for f in range(max_frames):
        t = f / FPS
        scale = 1.0
        if slow_at is not None and has_prog and finale_t is None and slow_used < 1.6:
            try:
                if float(mod.progress(state)) >= float(slow_at):
                    scale = 0.4
                    slow_used += 1 / FPS
            except Exception:  # noqa: BLE001
                pass
        for sub in range(SUB):
            evs = mod.step(state, scale / FPS / SUB, sim_t + sub * scale / FPS / SUB) or []
            for e in evs[:20]:
                if isinstance(e, dict):
                    events.append({"t": t, "pitch": float(e.get("pitch", 0.5)), "vol": float(e.get("vol", 0.5)),
                                   "kind": str(e.get("kind", "hit"))[:12]})
                    if e.get("kind") == "finale" and finale_t is None:
                        finale_t = t
        sim_t += scale / FPS
        img = Image.new("RGB", (W, H), (0, 0, 0))
        hud = getattr(mod.draw, "hud", None)            # HUD alag: trails mein ghaseeta na jaye
        if hud:
            mod.draw(state, img, ImageDraw.Draw(img), sim_t, hud=False)
        else:
            mod.draw(state, img, ImageDraw.Draw(img), sim_t)
        if img.size != (W, H) or img.mode != "RGB":
            img = img.convert("RGB").resize((W, H))
        shake = max(0.0, 1 - (t - finale_t) / 0.6) if finale_t is not None and t >= finale_t else 0.0
        img, prev = polish(img, prev, shake, 0.0 if finale_t is not None and t > finale_t else trails)
        if hud:
            hud(state, ImageDraw.Draw(img), sim_t)
        overlay(img, str(getattr(mod, "TITLE", ""))[:60], t, finale_t, song, finale_t, getattr(mod, "CTA", None))
        if first is None:
            first = img.copy()
        n_frames += 1
        if f % 15 == 0:
            a = np.asarray(img.resize((54, 96)))
            stats.append(float(a.std()))
        if ff:
            ff.stdin.write(img.tobytes())
        if finished_at is None and mod.done(state, sim_t):
            finished_at = t
        if finished_at is not None and t >= finished_at:
            if ff and first is not None and os.environ.get("SIM_LOOP", "1") == "1":   # loop: aakhir pehle frame mein ghul jaye
                k = int(0.4 * FPS)
                for j in range(1, k + 1):
                    ff.stdin.write(Image.blend(img, first, j / k).tobytes())
                n_frames += k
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
    json.dump({"events": events, "frames": n_frames, "fps": FPS, "finished": finished_at, "title": str(getattr(mod, "TITLE", ""))[:60],
               "visual_std": stats, "progress": prog, "secs": time.time() - t0,
               "qc_text": qc.check_text() if qc else []}, open(ev_path, "w"))


if __name__ == "__main__":
    main()
