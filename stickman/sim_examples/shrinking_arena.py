"""Arena dheere-dheere chhota hota hai, gendein dabti jaati hain... phir BLAST."""
import math

import numpy as np
import simlib as L

TITLE = "The arena shrinks... how long can they survive?"


def setup(rng):
    n = int(rng.choice([0, 4, 6, 8]))
    acc, light = L.pick_theme(rng)
    A = L.Arena(n, 470.0)
    bg, plain = L.backgrounds(rng, None, acc)
    k = 110
    p = np.array([A.random_point(rng, 60) for _ in range(k)])
    return {"rng": rng, "n": n, "A": A, "acc": acc, "light": light, "bg": bg, "plain": plain, "p": p,
            "v": rng.uniform(-300, 300, (k, 2)), "h": rng.uniform(0, 1, k), "full_t": None, "blast": None}


def step(s, dt, t):
    ev = []
    if s["blast"]:
        L.step_blast(s, dt)
        return ev
    R = max(215.0, 470 - t * 9)
    s["A"] = L.Arena(s["n"], R)
    p, v = s["p"], s["v"]
    p += v * dt
    r = np.full(len(p), 16.0)
    hit, spd = s["A"].collide(p, v, r, e=1.0)
    L.collide_balls(p, v, r, e=1.0, push=0.5)
    sp = np.linalg.norm(v, axis=1) + 1e-6
    v *= (np.clip(sp, 220, 520) / sp)[:, None]
    for i in np.nonzero(hit & (spd > 200))[0][:2]:
        ev.append({"pitch": min(1.0, (470 - R) / 255), "vol": 0.35, "kind": "hit"})
    if s["full_t"] is None and (R <= 216 or t > 38):
        L.finale(s, t, ev)
        L.start_blast(s, p.copy(), [L.hsv(h) for h in s["h"]], r, s["rng"])
    return ev


def progress(s):
    return min(1.0, (470 - s["A"].R) / 255)


def draw(s, img, d, t):
    img.paste(s["plain"])
    if s["blast"]:
        L.draw_blast(d, s)
    else:
        s["A"].draw(d, s["acc"], 12)
        s["A"].draw(d, s["light"], 4)
        for (x, y), h in zip(s["p"], s["h"]):
            c = L.hsv(h)
            d.ellipse([x - 16, y - 16, x + 16, y + 16], fill=c, outline=L.dark(c), width=3)
    L.hud(d, progress(s), s["acc"], s["light"])


def done(s, t):
    return L.is_done(s, t)
