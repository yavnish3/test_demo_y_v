"""Satisfying physics Short: har deewar-takkar pe gend clone hoti hai, gola bharta hai (0→100%),
100% pe shockwave emoji ki asli mosaic tasveer dikha deta hai. Har bounce ek musical note.
Apna NumPy physics engine (ball-ball + wall collisions), PIL render, NumPy audio.

    .venv/bin/python satisfying.py                 # random emoji -> out/satisfying_<emoji>.mp4
    .venv/bin/python satisfying.py --emoji "crystal ball" --seed 3
"""
import argparse
import math
import random
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import engine as E
import props as PR

W, H, FPS = 1080, 1920, 30
SS = 2                                   # supersampling
C = np.array([540.0, 1010.0])            # container centre
R = 440.0                                # container radius
BR = 17.0                                # ball radius
SUB = 4                                  # physics substeps / frame
SR = 44100

EMOJIS = ["crystal ball", "grinning face", "globe showing asia-australia", "soccer ball", "basketball",
          "full moon", "doughnut", "cookie", "smiling face with heart-eyes", "face with tears of joy",
          "smiling face with sunglasses", "cherry blossom", "orange", "watermelon", "pizza", "baseball",
          "red apple", "sun", "8-ball pool", "hamburger"]


def emoji_image(name, size):
    info = PR.find(name)
    if not info or info[0] != "openmoji":
        info = PR.find("crystal ball")
    im = Image.open(PR.OM_DIR / f"{info[1]}.png").convert("RGBA")
    bb = im.getbbox()
    im = im.crop(bb) if bb else im
    side = max(im.size)
    sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    sq.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
    return sq.resize((size, size), Image.LANCZOS), info


class Sim:
    def __init__(self, seed, cap, max_spawn_per_frame=1):
        self.rng = np.random.default_rng(seed)
        self.cap = cap
        self.pos = np.zeros((cap, 2))
        self.vel = np.zeros((cap, 2))
        self.n = 1
        self.pos[0] = C + [0, -R * 0.45]
        ang = self.rng.uniform(-0.6, 0.6)
        self.vel[0] = [math.sin(ang) * 950, math.cos(ang) * 600]
        self.spawn_left = max_spawn_per_frame
        self.max_spawn = max_spawn_per_frame
        self.spawning = True
        self.g = 1100.0

    def step(self, dt):
        """Ek substep. Return: bounce events [(ball_index, speed)]."""
        n = self.n
        p, v = self.pos[:n], self.vel[:n]
        v[:, 1] += self.g * dt
        p += v * dt
        # ── deewar (gola)
        d = p - C
        dist = np.linalg.norm(d, axis=1) + 1e-9
        hit = dist + BR > R
        events = []
        if hit.any():
            nrm = d[hit] / dist[hit, None]
            p[hit] = C + nrm * (R - BR)
            vn = (v[hit] * nrm).sum(1)
            out = vn > 0
            v_hit = v[hit]
            v_hit[out] -= (1.0 + 0.97) * vn[out, None] * nrm[out]
            v[hit] = v_hit
            idx = np.nonzero(hit)[0]
            for i, s in zip(idx[out], vn[out]):
                if s > 220:
                    events.append((int(i), float(s)))
        # ── gend-gend takkar (vectorized pairs)
        if n > 1:
            dif = p[:, None, :] - p[None, :, :]
            dd = np.einsum("ijk,ijk->ij", dif, dif)
            iu = np.triu_indices(n, 1)
            close = dd[iu] < (2 * BR) ** 2
            if close.any():
                I, J = iu[0][close], iu[1][close]
                delta = p[I] - p[J]
                dl = np.sqrt((delta ** 2).sum(1)) + 1e-9
                nrm = delta / dl[:, None]
                overlap = (2 * BR - dl)[:, None] * 0.5
                corr = np.zeros_like(p)
                np.add.at(corr, I, nrm * overlap)
                np.add.at(corr, J, -nrm * overlap)
                p += corr * 0.6
                rel = ((v[I] - v[J]) * nrm).sum(1)
                appr = rel < 0
                imp = np.zeros_like(v)
                jv = (-(1 + 0.85) * rel[appr] / 2)[:, None] * nrm[appr]
                np.add.at(imp, I[appr], jv)
                np.add.at(imp, J[appr], -jv)
                v += imp
        v *= 0.998
        sp = np.sqrt((v ** 2).sum(1))                     # speed limit (energy na bhadke)
        fast = sp > 1500
        if fast.any():
            v[fast] *= (1500 / sp[fast])[:, None]
        return events

    def clone(self, i):
        if not self.spawning or self.n >= self.cap or self.spawn_left <= 0:
            return False
        k = self.n
        a = self.rng.uniform(-0.5, 0.5)
        c, s = math.cos(a), math.sin(a)
        vx, vy = self.vel[i]
        self.vel[k] = [vx * c - vy * s, vx * s + vy * c]
        self.vel[k] *= self.rng.uniform(0.8, 0.9)            # energy baant do (clone se energy na badhe)
        self.vel[i] *= 0.9
        nrm = (C - self.pos[i])
        nrm /= (np.linalg.norm(nrm) + 1e-9)
        self.pos[k] = self.pos[i] + nrm * BR * 2.05
        self.n += 1
        self.spawn_left -= 1
        return True


def fill_pct(n):
    packing = 0.78
    return min(1.0, n * BR * BR / (R * R) / packing)


def render(emoji, seed, out_mp4, preview=None):
    rnd = random.Random(seed)
    cap = int(R * R * 0.78 / (BR * BR)) + 4
    sim = Sim(seed, cap)
    em, info = emoji_image(emoji, int(2 * R))
    em_np = np.array(em)
    icon = em.resize((96, 96), Image.LANCZOS)
    hue0 = rnd.random()
    # pehle: gendein safed->neela gradient (index se), baad mein: emoji ke rang
    def emoji_col(x, y):
        u, v_ = int(x - (C[0] - R)), int(y - (C[1] - R))
        if 0 <= u < em_np.shape[1] and 0 <= v_ < em_np.shape[0]:
            r_, g_, b_, a_ = em_np[v_, u]
            if a_ > 40:
                return (int(r_), int(g_), int(b_))
        return (40, 30, 70)

    frames, events_t, shock_t = [], [], None
    t, f = 0.0, 0
    full_at = None
    total = None
    states = []
    while True:
        sim.spawn_left = sim.max_spawn
        for _ in range(SUB):
            for i, s in sim.step(1 / FPS / SUB):
                if sim.clone(i):
                    events_t.append((t, s, len(events_t)))
                elif len(events_t) == 0 or t - events_t[-1][0] > 0.05:
                    events_t.append((t, s, len(events_t)))
        pct = fill_pct(sim.n)
        if pct >= 1.0 and full_at is None:
            full_at = t
            sim.spawning = False
            shock_t = t + 0.6
            total = shock_t + 5.0
        states.append((sim.pos[:sim.n].copy(), sim.n, pct))
        t += 1 / FPS
        f += 1
        if total and t >= total:
            break
        if t > 55:                      # safety
            shock_t = shock_t or t
            total = t + 4
    dur = len(states) / FPS
    print(f"🎱 {emoji}: {sim.n} gendein, full @ {full_at:.1f}s, video {dur:.1f}s")

    # ── frames
    bg = Image.new("RGB", (W * SS, H * SS), (10, 12, 24))
    dbg = ImageDraw.Draw(bg)
    for yy in range(0, H * SS, 8):
        k = yy / (H * SS)
        dbg.rectangle([0, yy, W * SS, yy + 8], fill=(int(12 + 18 * k), int(10 + 8 * k), int(30 + 22 * k)))
    glow = Image.new("RGB", (W * SS, H * SS), (0, 0, 0))
    dg = ImageDraw.Draw(glow)
    cx, cy, rr = C[0] * SS, C[1] * SS, (R + 8) * SS
    dg.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=(120, 150, 255), width=26 * SS)
    glow = glow.filter(ImageFilter.GaussianBlur(28))
    bg = Image.fromarray(np.clip(np.array(bg, dtype=np.int16) + np.array(glow, dtype=np.int16), 0, 255).astype(np.uint8))
    dbg = ImageDraw.Draw(bg)
    dbg.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=(200, 215, 255), width=6 * SS)
    title_font, pct_font, small = E.font(64), E.font(84), E.font(46)

    def frame(fi):
        pos, n, pct = states[fi]
        tt = fi / FPS
        img = bg.copy()
        d = ImageDraw.Draw(img)
        wave_r = (tt - shock_t) * 1400 if shock_t and tt >= shock_t else -1
        for k in range(n):
            x, y = pos[k]
            revealed = wave_r >= 0 and math.hypot(x - C[0], y - C[1]) <= wave_r
            if revealed:
                col = emoji_col(x, y)
            else:
                h = (hue0 + k * 0.0009) % 1
                b = 200 + int(55 * math.sin(k * 0.37))
                col = (int(b * 0.85), int(b * 0.92), 255) if h < 2 else (b, b, b)
            r = BR * SS
            d.ellipse([x * SS - r, y * SS - r, x * SS + r, y * SS + r], fill=col,
                      outline=tuple(max(0, c - 45) for c in col), width=2 * SS)
        if 0 <= wave_r <= R * 1.6:
            a_ = max(0.0, 1 - wave_r / (R * 1.6))
            for j in range(3):
                rr_ = (wave_r - j * 18) * SS
                if rr_ > 0:
                    d.ellipse([cx - rr_, cy - rr_, cx + rr_, cy + rr_], outline=(255, 255, int(200 * a_)),
                              width=int((10 - j * 3) * SS))
        out = img.resize((W, H), Image.LANCZOS)
        do = ImageDraw.Draw(out)
        do.text((W / 2, 205), "Every bounce = +1 ball", font=title_font, fill=(255, 255, 255), anchor="mm",
                stroke_width=5, stroke_fill=(0, 0, 0))
        # progress bar
        bx0, bx1, by = 170, 910, 400
        do.rounded_rectangle([bx0, by - 26, bx1, by + 26], 26, fill=(30, 32, 55), outline=(160, 170, 230), width=4)
        do.rounded_rectangle([bx0 + 6, by - 20, bx0 + 6 + (bx1 - bx0 - 12) * pct, by + 20], 20,
                             fill=(255, 210, 60) if pct >= 1 else (120, 200, 255))
        out.paste(icon, (W // 2 - 48 - 120, 470), icon)
        do.text((W / 2 + 40, 518), f"{int(round(pct * 100))}%", font=pct_font, fill=(255, 255, 255), anchor="mm",
                stroke_width=5, stroke_fill=(0, 0, 0))
        do.text((W / 2, 1560), f"Balls: {n}", font=small, fill=(200, 210, 255), anchor="mm")
        if shock_t and tt > shock_t + 2.2:
            do.text((W / 2, 1700), "Which emoji next? Comment!", font=E.font(58), fill=(255, 225, 60), anchor="mm",
                    stroke_width=5, stroke_fill=(0, 0, 0))
        return out

    if preview:
        Path(preview).mkdir(parents=True, exist_ok=True)
        for tt in (0.5, dur * 0.25, dur * 0.5, (full_at or 0) + 0.3, (shock_t or 0) + 0.35, dur - 0.5):
            frame(min(len(states) - 1, int(tt * FPS))).save(Path(preview) / f"s_{tt:05.1f}.png")
        return dur

    # ── audio: har bounce ek note (pentatonic, upar chadhta hua), shockwave boom
    n_s = int(dur * SR) + SR
    mix = np.zeros(n_s)
    scale = [0, 2, 4, 7, 9]
    base = rnd.choice([261.6, 293.7, 329.6, 392.0])
    per_frame = {}
    for (te, s, idx) in events_t:
        fr = int(te * FPS)
        per_frame[fr] = per_frame.get(fr, 0) + 1
        if per_frame[fr] > 2:
            continue
        step = idx % 15
        fq = base * 2 ** ((scale[step % 5] + 12 * (step // 5)) / 12)
        note = E.tone(fq, 0.35, harm=(1, 0.35, 0.12), decay=9) * min(0.5, 0.15 + s / 3000)
        i0 = int(te * SR)
        mix[i0:i0 + len(note)] += note[: len(mix) - i0]
    if shock_t:
        for name, g in (("vineboom", 0.9), ("sparkle", 0.6)):
            sg = E.sfx(name)
            i0 = int(shock_t * SR)
            mix[i0:i0 + len(sg)] += sg[: len(mix) - i0] * g
        # reveal chord
        for k_, semi in enumerate((0, 4, 7, 12)):
            sg = E.tone(base * 2 ** (semi / 12), 2.5, harm=(1, 0.4), decay=1.3) * 0.25
            i0 = int((shock_t + 0.05 * k_) * SR)
            mix[i0:i0 + len(sg)] += sg[: len(mix) - i0]
    mix = mix[: int(dur * SR)]
    mix = mix / max(1e-6, np.abs(mix).max()) * 0.9
    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    wav = out_mp4.with_suffix(".wav")
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
                           str(out_mp4)], stdin=subprocess.PIPE)
    for fi in range(len(states)):
        ff.stdin.write(frame(fi).tobytes())
        if fi % 150 == 0:
            print(f"   {fi / FPS:4.1f}s / {dur:.0f}s", flush=True)
    ff.stdin.close()
    if ff.wait() != 0:
        raise RuntimeError("ffmpeg fail")
    wav.unlink(missing_ok=True)
    print("✅", out_mp4)
    return dur


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--emoji")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--preview", action="store_true")
    a = ap.parse_args()
    seed = a.seed if a.seed is not None else random.randrange(10 ** 6)
    emoji = a.emoji or random.Random(seed).choice(EMOJIS)
    name = emoji.replace(" ", "_")
    out = E.OUT / f"satisfying_{name}.mp4"
    render(emoji, seed, out, preview=E.OUT / "prev_sat" if a.preview else None)


if __name__ == "__main__":
    main()
