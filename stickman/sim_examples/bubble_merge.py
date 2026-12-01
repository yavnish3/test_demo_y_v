"""Bulbule upar uthte hain, chhoote hi jud ke bade ho jaate hain. Ek giant bulbula -> POP BLAST."""
import math

import numpy as np
import simlib as L

TITLE = "Bubbles merge when they touch"


def setup(rng):
    A = L.pick_arena(rng, (0, 4, 6))
    acc, light = L.pick_theme(rng)
    bg, plain = L.backgrounds(rng, A, acc)
    return {"rng": rng, "A": A, "acc": acc, "light": light, "bg": bg, "plain": plain, "p": np.zeros((0, 2)),
            "v": np.zeros((0, 2)), "r": np.zeros(0), "h": np.zeros(0), "spawn": 0.0, "full_t": None, "blast": None}


def step(s, dt, t):
    ev = []
    if s["blast"]:
        L.step_blast(s, dt)
        return ev
    s["spawn"] += dt * min(10, 3 + t * 0.4)
    while s["spawn"] >= 1 and len(s["r"]) < 160:
        s["spawn"] -= 1
        x = L.CX + s["rng"].uniform(-0.6, 0.6) * s["A"].inner
        s["p"] = np.vstack([s["p"], [x, L.CY + s["A"].inner * 0.8]])
        s["v"] = np.vstack([s["v"], [s["rng"].uniform(-40, 40), -60]])
        s["r"] = np.append(s["r"], s["rng"].uniform(12, 22))
        s["h"] = np.append(s["h"], s["rng"].random())
    p, v, r = s["p"], s["v"], s["r"]
    if len(r):
        v[:, 1] -= 220 * dt
        v *= 0.99
        p += v * dt
        s["A"].collide(p, v, r, e=0.3)
        n = len(r)
        if n > 1:
            dif = p[:, None] - p[None]
            dd = np.sqrt((dif ** 2).sum(-1)) + 1e-9
            iu = np.triu_indices(n, 1)
            hit = np.nonzero(dd[iu] < (r[:, None] + r[None])[iu] * 0.85)[0]
            if len(hit):
                i, j = iu[0][hit[0]], iu[1][hit[0]]
                a1, a2 = r[i] ** 2, r[j] ** 2
                p[i] = (p[i] * a1 + p[j] * a2) / (a1 + a2)
                v[i] = (v[i] * a1 + v[j] * a2) / (a1 + a2)
                r[i] = min(s["A"].inner * 0.9, math.sqrt(a1 + a2))
                keep = np.arange(n) != j
                s["p"], s["v"], s["r"], s["h"] = p[keep], v[keep], r[keep], s["h"][keep]
                ev.append({"pitch": max(0.0, 1 - r[i] / 300), "vol": 0.5, "kind": "pop"})
    if s["full_t"] is None and (progress(s) >= 1 or t > 38):
        L.finale(s, t, ev)
        i = int(s["r"].argmax())
        k = 380
        a = s["rng"].uniform(0, 2 * math.pi, k)
        rr = np.sqrt(s["rng"].uniform(0, 1, k)) * s["r"][i]
        pos = s["p"][i] + np.stack([np.cos(a) * rr, np.sin(a) * rr], 1)
        L.start_blast(s, pos, [L.hsv(u, 0.4) for u in s["rng"].uniform(0, 1, k)], s["rng"].uniform(5, 12, k), s["rng"],
                      center=tuple(s["p"][i]))
    return ev


def progress(s):
    return min(1.0, (s["r"].max() if len(s["r"]) else 0) / (s["A"].inner * 0.6))


def draw(s, img, d, t):
    img.paste(s["plain"] if s["blast"] else s["bg"])
    if s["blast"]:
        L.draw_blast(d, s)
    else:
        s["A"].draw(d, s["light"])
        for (x, y), r, h in zip(s["p"], s["r"], s["h"]):
            c = L.hsv(h, 0.45)
            d.ellipse([x - r, y - r, x + r, y + r], outline=c, width=max(3, int(r * 0.08)))
            d.ellipse([x - r * 0.55, y - r * 0.6, x - r * 0.2, y - r * 0.3], fill=(255, 255, 255))
    L.hud(d, progress(s), s["acc"], s["light"])


def done(s, t):
    return L.is_done(s, t)
