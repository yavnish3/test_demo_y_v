"""TEMPLATE — sirf code ka DHAANCHA dikhane ke liye (koi concept nahi). AI ko apna concept khud banana hai."""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

TITLE = "One clear rule the viewer gets in 2 seconds"
W, H = 1080, 1920
CX, CY = 540.0, 1010.0


def setup(rng):
    s = {"rng": rng, "p": np.array([[CX, CY]]), "v": np.array([[300.0, -200.0]]), "full_t": None, "flash": 0.0}
    # static background ek baar banao (fast): gradient + glow
    a = np.zeros((H, W, 3), np.uint8)
    yy = np.linspace(0, 1, H)[:, None]
    a[..., 2] = (30 + 40 * yy).astype(np.uint8)
    s["bg"] = Image.fromarray(a)
    return s


def step(s, dt, t):
    events = []
    s["p"] += s["v"] * dt
    # ... apni physics: collisions, growth, spawning, forces ...
    # har takkar pe: events.append({"pitch": 0..1, "vol": 0..1, "kind": "hit"})
    # arena bhar jaaye -> BLAST: s["full_t"] = t; events.append({"pitch": 0, "vol": 1, "kind": "finale"})
    return events


def progress(s):
    return 0.0          # 0..1


def draw(s, img, d, t):
    img.paste(s["bg"])
    for x, y in s["p"]:
        d.ellipse([x - 20, y - 20, x + 20, y + 20], fill=(255, 255, 255))
    # progress bar, arena, effects, blast shards, flash...


def done(s, t):
    return s["full_t"] is not None and t > s["full_t"] + 3.0
