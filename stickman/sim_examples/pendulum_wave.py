"""Pendulum wave: 18 latkan alag speed se jhoolte hain, patterns bante hain... sab ek line mein -> BLAST."""
import math

import numpy as np
import simlib as L

TITLE = "18 pendulums... wait for them to line up"
N = 18
T_SYNC = 26.0


def setup(rng):
    acc, light = L.pick_theme(rng)
    bg, plain = L.backgrounds(rng, None, acc)
    cyc = 20 + np.arange(N)                                     # T_SYNC mein itne chakkar -> sab wapas ek line
    return {"rng": rng, "acc": acc, "light": light, "bg": bg, "plain": plain, "w": 2 * math.pi * cyc / T_SYNC,
            "prev": np.zeros(N), "hue": rng.random(), "full_t": None, "blast": None}


def pos(s, t):
    th = 0.55 * np.cos(s["w"] * t)
    L_ = 300 + np.arange(N) * 38
    x = L.CX + np.sin(th) * L_
    y = 560 + np.cos(th) * L_
    return x, y, th


def step(s, dt, t):
    ev = []
    if s["blast"]:
        L.step_blast(s, dt)
        return ev
    _, _, th = pos(s, t)
    cross = np.nonzero(np.sign(th) != np.sign(s["prev"]))[0]
    for i in cross[:3]:
        ev.append({"pitch": i / (N - 1), "vol": 0.35, "kind": "hit"})
    s["prev"] = th
    if s["full_t"] is None and t >= T_SYNC:
        L.finale(s, t, ev)
        x, y, _ = pos(s, t)
        L.start_blast(s, np.stack([x, y], 1), [L.hsv((s["hue"] + i / N) % 1) for i in range(N)], np.full(N, 22.0),
                      s["rng"], center=(L.CX, 560))
    return ev


def progress(s):
    return 0.0


def draw(s, img, d, t):
    img.paste(s["plain"])
    d.line([(L.CX - 60, 560), (L.CX + 60, 560)], fill=s["light"], width=10)
    if s["blast"]:
        L.draw_blast(d, s)
    else:
        x, y, _ = pos(s, t)
        for i in range(N):
            c = L.hsv((s["hue"] + i / N) % 1)
            d.line([(L.CX, 560), (x[i], y[i])], fill=L.dark(c, 0.7), width=2)
        for i in range(N - 1, -1, -1):
            c = L.hsv((s["hue"] + i / N) % 1)
            d.ellipse([x[i] - 20, y[i] - 20, x[i] + 20, y[i] + 20], fill=c, outline=L.dark(c), width=3)
    L.hud(d, min(1.0, t / T_SYNC), s["acc"], s["light"])


def done(s, t):
    return L.is_done(s, t)
