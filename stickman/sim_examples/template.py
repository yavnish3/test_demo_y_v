"""TEMPLATE (simlib ke saath) — sirf DHAANCHA. Concept tumhara apna hoga."""
import math

import numpy as np
import simlib as L

TITLE = "One clear rule the viewer gets in 2 seconds"


def setup(rng):
    A = L.Arena(6, 450.0)                       # 0 = gola, 3..8 = polygon
    acc, light = (0, 255, 170), (200, 255, 240)
    bg, plain = L.backgrounds(rng, A, acc)       # glow wala background + saada (blast ke baad)
    return {"rng": rng, "A": A, "acc": acc, "light": light, "bg": bg, "plain": plain,
            "p": np.array([[L.CX, L.CY]]), "v": np.array([[300.0, 200.0]]), "r": np.array([20.0]),
            "full_t": None, "blast": None}


def step(s, dt, t):
    ev = []
    if s["blast"]:                               # finale ke baad sirf blast animate
        L.step_blast(s, dt)
        return ev
    p, v, r = s["p"], s["v"], s["r"]
    p += v * dt
    hit, spd = s["A"].collide(p, v, r)           # deewar
    L.collide_balls(p, v, r)                     # aapas mein
    for i in np.nonzero(hit)[0][:3]:
        ev.append({"pitch": 0.5, "vol": 0.5, "kind": "hit"})
    # ... TUMHARA RULE: spawn / grow / convert / pull / ... ...
    if s["full_t"] is None and (progress(s) >= 1 or t > 38):     # 38s tak na bhare toh bhi finale
        L.finale(s, t, ev)
        cols = [L.hsv(i * 0.01) for i in range(len(r))]
        L.start_blast(s, p.copy(), cols, r, s["rng"])
    return ev


def progress(s):
    return 0.0                                   # 0..1


def draw(s, img, d, t):
    img.paste(s["plain"] if s["blast"] else s["bg"])
    if s["blast"]:
        L.draw_blast(d, s)
    else:
        s["A"].draw(d, s["light"])
        for (x, y), r in zip(s["p"], s["r"]):
            c = L.hsv(0.5)
            d.ellipse([x - r, y - r, x + r, y + r], fill=c, outline=L.dark(c), width=3)
    L.hud(d, progress(s), s["acc"], s["light"])


def done(s, t):
    return L.is_done(s, t)
