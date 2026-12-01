"""String art: har takkar pe pichhle takkar se dhaaga judta hai. 150 dhaage -> BLAST."""
import math

import numpy as np
import simlib as L

TITLE = "Every bounce draws a line... watch the pattern"


def setup(rng):
    A = L.pick_arena(rng, (0, 3, 5, 6, 8))
    acc, light = L.pick_theme(rng)
    bg, plain = L.backgrounds(rng, A, acc)
    a = rng.uniform(0, 2 * math.pi)
    return {"rng": rng, "A": A, "acc": acc, "light": light, "bg": bg, "plain": plain, "p": np.array([[A.cx, A.cy]]),
            "v": np.array([[math.cos(a) * 900, math.sin(a) * 900]]), "pts": [], "lines": [], "hue": rng.random(),
            "full_t": None, "blast": None}


def step(s, dt, t):
    ev = []
    if s["blast"]:
        L.step_blast(s, dt)
        return ev
    p, v = s["p"], s["v"]
    p += v * dt
    hit, _ = s["A"].collide(p, v, np.array([10.0]), e=1.0)
    if hit[0]:
        a = s["rng"].uniform(-0.08, 0.08)
        c, sn = math.cos(a), math.sin(a)
        v[0] = [v[0, 0] * c - v[0, 1] * sn, v[0, 0] * sn + v[0, 1] * c]
        pt = (float(p[0, 0]), float(p[0, 1]))
        if s["pts"]:
            s["lines"].append((s["pts"][-1], pt, (s["hue"] + len(s["lines"]) * 0.006) % 1))
        s["pts"].append(pt)
        ev.append({"pitch": (len(s["lines"]) % 16) / 15, "vol": 0.5, "kind": "hit"})
    if s["full_t"] is None and (len(s["lines"]) >= 45 or t > 38):
        L.finale(s, t, ev)
        pos, cols = [], []
        for (a, b, h) in s["lines"]:
            for u in (0.25, 0.5, 0.75):
                pos.append((a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u))
                cols.append(L.hsv(h))
        L.start_blast(s, pos, cols, np.full(len(pos), 6.0), s["rng"])
    return ev


def progress(s):
    return min(1.0, len(s["lines"]) / 45)


def draw(s, img, d, t):
    img.paste(s["plain"] if s["blast"] else s["bg"])
    if s["blast"]:
        L.draw_blast(d, s)
    else:
        for a, b, h in s["lines"]:
            d.line([a, b], fill=L.hsv(h), width=3)
        s["A"].draw(d, s["light"])
        x, y = s["p"][0]
        if s["pts"]:
            d.line([s["pts"][-1], (x, y)], fill=(255, 255, 255), width=2)
        d.ellipse([x - 12, y - 12, x + 12, y + 12], fill=(255, 255, 255))
    L.hud(d, progress(s), s["acc"], s["light"], f"Lines: {len(s['lines'])}")


def done(s, t):
    return L.is_done(s, t)
