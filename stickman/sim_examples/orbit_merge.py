"""Grah suraj ke chakkar lagate hain, takkar pe jud ke bade hote hain. Ek giant bana -> SUPERNOVA."""
import math

import numpy as np
import simlib as L

TITLE = "Planets merge on every collision"


def setup(rng):
    acc, light = L.pick_theme(rng)
    bg, plain = L.backgrounds(rng, None, acc, stars=True)
    n = 46
    rad = rng.uniform(140, 440, n)
    a = rng.uniform(0, 2 * math.pi, n)
    p = np.stack([L.CX + np.cos(a) * rad, L.CY + np.sin(a) * rad], 1)
    sp = np.sqrt(9e6 / rad) * rng.uniform(0.85, 1.1, n)
    v = np.stack([-np.sin(a) * sp, np.cos(a) * sp], 1)
    return {"rng": rng, "acc": acc, "light": light, "bg": bg, "plain": plain, "p": p, "v": v, "m": np.ones(n),
            "h": rng.uniform(0, 1, n), "full_t": None, "blast": None}


def rad(m):
    return 9 * np.sqrt(m)


def step(s, dt, t):
    ev = []
    if s["blast"]:
        L.step_blast(s, dt)
        return ev
    p, v, m = s["p"], s["v"], s["m"]
    rel = np.array([L.CX, L.CY]) - p
    dist = np.linalg.norm(rel, axis=1) + 1e-6
    v += rel / dist[:, None] * (9e6 / np.maximum(dist, 60) ** 2)[:, None] * dt
    v *= 1 - 0.022 * dt * (1 + t / 20)                       # dheere-dheere andar aate hain
    p += v * dt
    r = rad(m)
    n = len(m)
    dif = p[:, None] - p[None]
    dd = np.sqrt((dif ** 2).sum(-1)) + 1e-9
    iu = np.triu_indices(n, 1)
    hit = np.nonzero(dd[iu] < (r[:, None] + r[None])[iu] * 0.8)[0]
    if len(hit):
        i, j = iu[0][hit[0]], iu[1][hit[0]]
        mt = m[i] + m[j]
        v[i] = (v[i] * m[i] + v[j] * m[j]) / mt
        p[i] = (p[i] * m[i] + p[j] * m[j]) / mt
        m[i] = mt
        keep = np.arange(n) != j
        s["p"], s["v"], s["m"], s["h"] = p[keep], v[keep], m[keep], s["h"][keep]
        ev.append({"pitch": min(1.0, 1 - mt / 40), "vol": 0.6, "kind": "hit"})
    star = 38 + 2 * math.sin(t * 3)
    eat = np.linalg.norm(s["p"] - [L.CX, L.CY], axis=1) < star
    if eat.any() and len(s["m"]) > 3:
        s["p"], s["v"], s["m"], s["h"] = s["p"][~eat], s["v"][~eat], s["m"][~eat], s["h"][~eat]
    if s["full_t"] is None and (progress(s) >= 1 or t > 38 or len(s["m"]) <= 2):
        L.finale(s, t, ev)
        k = 400
        pos = [L.CX, L.CY] + s["rng"].normal(0, 30, (k, 2))
        L.start_blast(s, pos, [L.hsv(u) for u in s["rng"].uniform(0, 0.2, k)], s["rng"].uniform(5, 14, k), s["rng"])
    return ev


def progress(s):
    return min(1.0, s["m"].max() / (0.35 * 46))


def draw(s, img, d, t):
    img.paste(s["plain"])
    if s["blast"]:
        L.draw_blast(d, s)
    else:
        sr = 38 + 2 * math.sin(t * 3)
        for j in range(4, 0, -1):
            rr = sr + j * 9
            d.ellipse([L.CX - rr, L.CY - rr, L.CX + rr, L.CY + rr], fill=L.hsv(0.1, 0.8, 0.3 + 0.12 * (4 - j)))
        d.ellipse([L.CX - sr, L.CY - sr, L.CX + sr, L.CY + sr], fill=(255, 230, 140))
        for (x, y), m, h in zip(s["p"], s["m"], s["h"]):
            r = rad(m)
            c = L.hsv(h)
            d.ellipse([x - r, y - r, x + r, y + r], fill=c, outline=L.dark(c), width=3)
            d.ellipse([x - r * 0.5, y - r * 0.55, x - r * 0.1, y - r * 0.2], fill=L.hsv(h, 0.3, 1.0))
    L.hud(d, progress(s), s["acc"], s["light"], f"Planets: {len(s['m'])}")


def done(s, t):
    return L.is_done(s, t)
