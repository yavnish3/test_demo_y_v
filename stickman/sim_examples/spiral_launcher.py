"""Beech ka ghoomta launcher gendein phenkta hai, wo deewar se chipak ke parat banati hain. Bhar -> BLAST."""
import math

import numpy as np
import simlib as L

TITLE = "The spinning launcher fills the arena layer by layer"


def setup(rng):
    A = L.pick_arena(rng, (0, 5, 6, 8))
    acc, light = L.pick_theme(rng)
    bg, plain = L.backgrounds(rng, A, acc)
    return {"rng": rng, "A": A, "acc": acc, "light": light, "bg": bg, "plain": plain, "ang": 0.0, "cool": 0.0,
            "p": np.zeros((0, 2)), "v": np.zeros((0, 2)), "st": np.zeros(0, bool), "h": np.zeros(0),
            "hue": rng.random(), "full_t": None, "blast": None}


def step(s, dt, t):
    ev = []
    if s["blast"]:
        L.step_blast(s, dt)
        return ev
    s["ang"] += (1.0 + t * 0.03) * dt
    s["cool"] -= dt
    if s["cool"] <= 0 and len(s["st"]) < 420:
        s["cool"] = max(0.05, 0.22 - t * 0.005)
        a = s["ang"]
        s["p"] = np.vstack([s["p"], [L.CX + math.cos(a) * 50, L.CY + math.sin(a) * 50]])
        s["v"] = np.vstack([s["v"], [math.cos(a) * 520, math.sin(a) * 520]])
        s["st"] = np.append(s["st"], False)
        s["h"] = np.append(s["h"], (s["hue"] + len(s["h"]) * 0.004) % 1)
    p, v, st = s["p"], s["v"], s["st"]
    fr = ~st
    if fr.any():
        p[fr] += v[fr] * dt
        r = np.full(int(fr.sum()), 14.0)
        fp, fv = p[fr], v[fr]
        hit, _ = s["A"].collide(fp, fv, r, e=0.0)
        p[fr] = fp
        idx = np.nonzero(fr)[0]
        stick = hit.copy()
        if st.any():
            dmin = np.linalg.norm(p[idx][:, None] - p[st][None], axis=2).min(1)
            stick |= dmin < 28
        for i in idx[stick][:4]:
            st[i] = True
            v[i] = 0
            ev.append({"pitch": min(1.0, st.sum() / 420), "vol": 0.4, "kind": "hit"})
    if s["full_t"] is None and (progress(s) >= 1 or t > 38):
        L.finale(s, t, ev)
        L.start_blast(s, p.copy(), [L.hsv(h) for h in s["h"]], np.full(len(p), 13.0), s["rng"])
    return ev


def progress(s):
    return min(1.0, s["st"].sum() * math.pi * 14 ** 2 / (0.25 * s["A"].area))


def draw(s, img, d, t):
    img.paste(s["plain"] if s["blast"] else s["bg"])
    if s["blast"]:
        L.draw_blast(d, s)
    else:
        s["A"].draw(d, s["light"])
        for (x, y), h in zip(s["p"], s["h"]):
            c = L.hsv(h)
            d.ellipse([x - 14, y - 14, x + 14, y + 14], fill=c, outline=L.dark(c), width=3)
        a = s["ang"]
        for k in range(3):
            aa = a + k * 2 * math.pi / 3
            d.line([(L.CX, L.CY), (L.CX + math.cos(aa) * 70, L.CY + math.sin(aa) * 70)], fill=s["acc"], width=14)
        d.ellipse([L.CX - 26, L.CY - 26, L.CX + 26, L.CY + 26], fill=s["light"])
    L.hud(d, progress(s), s["acc"], s["light"])


def done(s, t):
    return L.is_done(s, t)
