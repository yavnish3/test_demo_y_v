"""Backup concept: rang-birangi gendein barasti hain, beech ka black hole unhe kheenchta aur nigalta hai —
har nigalne pe bada hota hai... jab arena tak pahunche -> BLAST (sab gendein wapas bahar)."""
import math

import numpy as np
import simlib as L
from PIL import Image, ImageDraw, ImageFilter

TITLE = "The black hole grows with every ball it eats"
W, H = 1080, 1920
CX, CY = 540.0, 1010.0
R = 450.0


def hsv(h, sat=0.8, val=1.0):
    i = int(h * 6) % 6
    f = h * 6 - int(h * 6)
    p, q, t = val * (1 - sat), val * (1 - sat * f), val * (1 - sat * (1 - f))
    r, g, b = [(val, t, p), (q, val, p), (p, val, t), (p, q, val), (t, p, val), (val, p, q)][i]
    return int(r * 255), int(g * 255), int(b * 255)


def setup(rng):
    s = {"rng": rng, "hole": 26.0, "eaten": 0, "p": np.zeros((0, 2)), "v": np.zeros((0, 2)), "h": np.zeros(0),
         "spawn": 0.0, "full_t": None, "flash": 0.0, "parts": None, "hue0": rng.random()}
    a = np.zeros((H, W, 3), np.uint8)
    yy = np.linspace(0, 1, H)[:, None]
    a[..., 0] = (6 + 10 * yy).astype(np.uint8)
    a[..., 1] = (4 + 6 * yy).astype(np.uint8)
    a[..., 2] = (14 + 24 * yy).astype(np.uint8)
    star = rng.integers(0, W * H, 260)
    a.reshape(-1, 3)[star] = 200
    s["bg_plain"] = Image.fromarray(a)
    glow = Image.new("RGB", (W, H))
    ImageDraw.Draw(glow).ellipse([CX - R - 10, CY - R - 10, CX + R + 10, CY + R + 10], outline=(120, 90, 255), width=22)
    glow = glow.filter(ImageFilter.GaussianBlur(20))
    s["bg"] = Image.fromarray(np.clip(np.asarray(s["bg_plain"], np.int16) + np.asarray(glow, np.int16), 0, 255).astype(np.uint8))
    return s


def step(s, dt, t):
    ev = []
    rng = s["rng"]
    if s["parts"] is not None:
        P = s["parts"]
        P["v"][:, 1] += 700 * dt
        P["p"] += P["v"] * dt
        s["flash"] = max(0.0, s["flash"] - dt * 1.2)
        return ev
    s["spawn"] += dt * min(14, 3 + t * 0.5)                  # dheere-dheere zyada gendein
    while s["spawn"] >= 1 and len(s["h"]) < 260:
        s["spawn"] -= 1
        a = rng.uniform(0, 2 * np.pi)
        pos = np.array([CX + math.cos(a) * (R - 30), CY + math.sin(a) * (R - 30)])
        tang = np.array([-math.sin(a), math.cos(a)]) * rng.uniform(140, 260)
        s["p"] = np.vstack([s["p"], pos])
        s["v"] = np.vstack([s["v"], tang])
        s["h"] = np.append(s["h"], (s["hue0"] + rng.uniform(0, 0.35)) % 1)
    if len(s["h"]):
        rel = np.array([CX, CY]) - s["p"]
        dist = np.linalg.norm(rel, axis=1) + 1e-6
        acc = rel / dist[:, None] * (60000 * (s["hole"] / 26) / np.maximum(dist, 60))[:, None]
        s["v"] += acc * dt
        s["v"] *= (1 - 0.9 * dt)                        # orbit ki energy ghatti hai -> andar spiral
        sp = np.linalg.norm(s["v"], axis=1)
        f = sp > 650
        s["v"][f] *= (650 / sp[f])[:, None]
        s["p"] += s["v"] * dt
        d2 = np.linalg.norm(s["p"] - [CX, CY], axis=1)
        out = d2 > R - 12
        if out.any():
            nn = (s["p"][out] - [CX, CY]) / d2[out, None]
            s["p"][out] = [CX, CY] + nn * (R - 12)
            s["v"][out] *= -0.6
        eat = d2 < s["hole"]
        k = int(eat.sum())
        if k:
            s["p"], s["v"], s["h"] = s["p"][~eat], s["v"][~eat], s["h"][~eat]
            s["eaten"] += k
            s["hole"] = min(R, s["hole"] + 2.2 * k)
            for j in range(min(k, 3)):
                ev.append({"pitch": min(1.0, (s["eaten"] % 20) / 19), "vol": 0.55, "kind": "pop"})
    if s["full_t"] is None and (progress(s) >= 1.0 or t > 38):
        s["full_t"] = t
        s["flash"] = 1.0
        n = 500
        a = rng.uniform(0, 2 * np.pi, n)
        sp = rng.uniform(300, 1500, n)
        s["parts"] = {"p": np.tile([CX, CY], (n, 1)) + np.stack([np.cos(a), np.sin(a)], 1) * rng.uniform(0, 60, (n, 1)),
                      "v": np.stack([np.cos(a) * sp, np.sin(a) * sp - 250], 1),
                      "c": [hsv((s["hue0"] + u) % 1) for u in rng.uniform(0, 0.5, n)], "z": rng.uniform(6, 16, n)}
        ev.append({"pitch": 0.0, "vol": 1.0, "kind": "finale"})
    return ev


def progress(s):
    return min(1.0, (s["hole"] - 26) / (R * 0.82 - 26))


def draw(s, img, d, t):
    img.paste(s["bg_plain"] if s["parts"] is not None else s["bg"])
    if s["parts"] is None:
        d.ellipse([CX - R, CY - R, CX + R, CY + R], outline=(170, 150, 255), width=5)
        hr = s["hole"]
        for j in range(5, 0, -1):                              # accretion glow
            rr = hr + j * 10
            c = hsv((s["hue0"] + j * 0.04) % 1, 0.7, 0.35 + 0.1 * (5 - j))
            d.ellipse([CX - rr, CY - rr, CX + rr, CY + rr], fill=c)
        d.ellipse([CX - hr, CY - hr, CX + hr, CY + hr], fill=(0, 0, 0), outline=(255, 255, 255), width=3)
        for (x, y), h in zip(s["p"], s["h"]):
            c = hsv(h)
            d.ellipse([x - 13, y - 13, x + 13, y + 13], fill=c, outline=tuple(int(k * 0.6) for k in c), width=3)
        d.text((CX, CY), str(s["eaten"]), fill=(255, 255, 255), anchor="mm", font=L.font(36), stroke_width=4, stroke_fill=(0, 0, 0))
    else:
        P = s["parts"]
        for (x, y), c, z in zip(P["p"], P["c"], P["z"]):
            d.ellipse([x - z, y - z, x + z, y + z], fill=c)
    pr = progress(s)
    d.rounded_rectangle([190, 380, 890, 420], 20, outline=(170, 150, 255), width=4)
    d.rounded_rectangle([196, 386, 196 + 688 * pr, 414], 16, fill=(140, 110, 255))
    if s["flash"] > 0.85:
        d.rectangle([0, 0, W, H], fill=(255, 250, 240))
    if 0 < s["flash"] <= 0.85:
        f = s["flash"]
        for j in range(3):
            rr = 500 * (2 - f) + j * 40
            d.ellipse([CX - rr, CY - rr, CX + rr, CY + rr], outline=(255, 255, 255), width=max(2, int(12 * f)))


def done(s, t):
    return s["full_t"] is not None and t > s["full_t"] + 3.2
