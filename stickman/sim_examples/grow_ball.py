"""Backup concept: ek gend har deewar-takkar pe badi hoti hai (aur rang badalti hai) jab tak arena bhar na jaye -> BLAST."""
import math

import numpy as np
import simlib as L
from PIL import Image, ImageDraw, ImageFilter

TITLE = "This ball grows every time it hits the wall"
W, H = 1080, 1920
CX, CY = 540.0, 1010.0
PALS = [((255, 70, 120), (255, 210, 120)), ((40, 220, 255), (180, 120, 255)), ((120, 255, 140), (255, 240, 90)),
        ((255, 140, 40), (255, 60, 60)), ((240, 240, 255), (120, 180, 255))]


def setup(rng):
    n = int(rng.choice([0, 4, 5, 6, 8]))
    R = 450.0 if n in (0, 5, 6, 8) else 470.0
    rot = -math.pi / 2 if n % 2 else (math.pi / n if n else 0)
    c1, c2 = PALS[int(rng.integers(len(PALS)))]
    s = {"rng": rng, "n": n, "R": R, "rot0": rot, "c1": c1, "c2": c2, "r": 20.0,
         "p": np.array([CX - 80.0, CY - 120.0]), "v": np.array([620.0, 380.0]), "trail": [], "hits": 0,
         "full_t": None, "flash": 0.0, "parts": None}
    if n:
        ang = rot + np.arange(n) * 2 * np.pi / n
        s["verts"] = [(CX + math.cos(a) * R, CY + math.sin(a) * R) for a in ang]
        mids = ang + np.pi / n
        s["nrm"] = np.stack([np.cos(mids), np.sin(mids)], 1)
        s["apo"] = R * math.cos(math.pi / n)
        s["inner"] = s["apo"]
    else:
        s["inner"] = R
    a = np.zeros((H, W, 3), np.uint8)
    yy = np.linspace(0, 1, H)[:, None]
    a[..., 0] = (8 + 14 * yy).astype(np.uint8)
    a[..., 1] = (8 + 10 * yy).astype(np.uint8)
    a[..., 2] = (18 + 26 * yy).astype(np.uint8)
    s["bg_plain"] = Image.fromarray(a)
    glow = Image.new("RGB", (W, H))
    arena(ImageDraw.Draw(glow), s, c1, 24)
    glow = glow.filter(ImageFilter.GaussianBlur(20))
    s["bg"] = Image.fromarray(np.clip(np.asarray(s["bg_plain"], np.int16) + np.asarray(glow, np.int16), 0, 255).astype(np.uint8))
    return s


def arena(d, s, col, w):
    if s["n"] == 0:
        R = s["R"]
        d.ellipse([CX - R, CY - R, CX + R, CY + R], outline=col, width=w)
    else:
        d.line(s["verts"] + [s["verts"][0]], fill=col, width=w, joint="curve")


def mix(a, b, u):
    return tuple(int(a[i] + (b[i] - a[i]) * u) for i in range(3))


def step(s, dt, t):
    ev = []
    if s["parts"] is not None:
        P = s["parts"]
        P["v"][:, 1] += 800 * dt
        P["p"] += P["v"] * dt
        s["flash"] = max(0.0, s["flash"] - dt * 1.2)
        return ev
    s["p"] = s["p"] + s["v"] * dt
    hit = False
    rel = s["p"] - [CX, CY]
    if s["n"] == 0:
        dist = math.hypot(*rel)
        if dist + s["r"] > s["R"]:
            nn = rel / dist
            s["p"] = np.array([CX, CY]) + nn * (s["R"] - s["r"])
            vn = s["v"] @ nn
            if vn > 0:
                s["v"] = s["v"] - 2 * vn * nn
                hit = True
    else:
        for nn in s["nrm"]:
            pen = rel @ nn + s["r"] - s["apo"]
            if pen > 0:
                s["p"] = s["p"] - pen * nn
                rel = s["p"] - [CX, CY]
                vn = s["v"] @ nn
                if vn > 0:
                    s["v"] = s["v"] - 2 * vn * nn
                    hit = True
    if hit:
        s["hits"] += 1
        s["r"] = min(s["inner"] * 0.97, s["r"] * 1.062 + 1.5)
        s["v"] = s["v"] * 1.004
        rot = s["rng"].uniform(-0.25, 0.25)
        c, sn = math.cos(rot), math.sin(rot)
        s["v"] = np.array([s["v"][0] * c - s["v"][1] * sn, s["v"][0] * sn + s["v"][1] * c])
        ev.append({"pitch": min(1.0, s["hits"] % 15 / 14), "vol": 0.6, "kind": "hit"})
    s["trail"].append((float(s["p"][0]), float(s["p"][1]), s["r"]))
    s["trail"] = s["trail"][-14:]
    if s["full_t"] is None and (progress(s) >= 1.0 or t > 38):
        s["full_t"] = t
        s["flash"] = 1.0
        rng = s["rng"]
        k = 420
        ang = rng.uniform(0, 2 * np.pi, k)
        rad = np.sqrt(rng.uniform(0, 1, k)) * s["r"]
        pos = s["p"] + np.stack([np.cos(ang) * rad, np.sin(ang) * rad], 1)
        sp = rng.uniform(300, 1400, k)
        s["parts"] = {"p": pos, "v": np.stack([np.cos(ang) * sp, np.sin(ang) * sp - 300], 1),
                      "c": [mix(s["c1"], s["c2"], u) for u in rng.uniform(0, 1, k)], "sz": rng.uniform(5, 14, k)}
        ev.append({"pitch": 0.0, "vol": 1.0, "kind": "finale"})
    return ev


def progress(s):
    return min(1.0, (s["r"] / (s["inner"] * 0.9)) ** 2)


def draw(s, img, d, t):
    img.paste(s["bg_plain"] if s["parts"] is not None else s["bg"])
    if s["parts"] is None:
        arena(d, s, s["c1"], 6)
        u = progress(s)
        col = mix(s["c1"], s["c2"], u)
        for i, (x, y, r) in enumerate(s["trail"][:-1]):
            k = (i + 1) / len(s["trail"])
            tc = tuple(int(c * k * 0.5) for c in col)
            d.ellipse([x - r * k, y - r * k, x + r * k, y + r * k], fill=tc)
        x, y = s["p"]
        r = s["r"]
        d.ellipse([x - r, y - r, x + r, y + r], fill=col, outline=(255, 255, 255), width=5)
        d.ellipse([x - r * 0.55, y - r * 0.6, x - r * 0.15, y - r * 0.25], fill=mix(col, (255, 255, 255), 0.6))
        d.text((x, y), str(s["hits"]), fill=(20, 20, 30), anchor="mm", font=L.font(36), stroke_width=4, stroke_fill=(0, 0, 0))
    else:
        P = s["parts"]
        for (x, y), c, z in zip(P["p"], P["c"], P["sz"]):
            d.ellipse([x - z, y - z, x + z, y + z], fill=c)
    pr = progress(s)
    d.rounded_rectangle([190, 380, 890, 420], 20, outline=s["c2"], width=4)
    d.rounded_rectangle([196, 386, 196 + 688 * pr, 414], 16, fill=s["c1"])
    if s["flash"] > 0.85:
        d.rectangle([0, 0, W, H], fill=(255, 250, 240))
    if 0 < s["flash"] <= 0.85:
        f = s["flash"]
        for j in range(3):
            rr = 500 * (2 - f) + j * 40
            d.ellipse([CX - rr, CY - rr, CX + rr, CY + rr], outline=(255, 255, 255), width=max(2, int(12 * f)))


def done(s, t):
    return s["full_t"] is not None and t > s["full_t"] + 3.2
