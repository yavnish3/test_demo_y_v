"""Ghoomta magnet gendon ko kheench ke chipka leta hai, gola bada hota hai -> BLAST."""
import math

import numpy as np
import simlib as L

TITLE = "The magnet grabs every ball it touches"


def setup(rng):
    A = L.pick_arena(rng, (0, 4, 6, 8))
    acc, light = L.pick_theme(rng)
    bg, plain = L.backgrounds(rng, A, acc)
    n = 170
    p = np.array([A.random_point(rng, 50) for _ in range(n)])
    return {"rng": rng, "A": A, "acc": acc, "light": light, "bg": bg, "plain": plain, "p": p,
            "v": rng.uniform(-120, 120, (n, 2)), "stuck": np.zeros(n, bool), "off": np.zeros((n, 2)),
            "mag": np.array([L.CX, L.CY]), "hue": rng.random(), "full_t": None, "blast": None}


def step(s, dt, t):
    ev = []
    if s["blast"]:
        L.step_blast(s, dt)
        return ev
    k = 0.5 + t * 0.01
    s["mag"] = np.array([L.CX + 150 * math.sin(t * k * 1.3), L.CY + 150 * math.sin(t * k * 0.9 + 1)])
    p, v, st = s["p"], s["v"], s["stuck"]
    free = ~st
    rel = s["mag"] - p[free]
    dist = np.linalg.norm(rel, axis=1) + 1e-6
    v[free] += rel / dist[:, None] * (1.0e6 / np.maximum(dist, 80) ** 2)[:, None] * dt
    v[free] *= 0.995
    p[free] += v[free] * dt
    r = np.full(len(p), 15.0)
    fp, fv = p[free], v[free]
    s["A"].collide(fp, fv, r[free], e=0.8)
    p[free], v[free] = fp, fv
    L.speed_cap(v, 600)
    p[st] = s["mag"] + s["off"][st]
    if st.any() and free.any():
        d = np.linalg.norm(p[free][:, None] - p[st][None], axis=2).min(1)
        grab = np.nonzero(free)[0][d < 30]
    else:
        grab = np.nonzero(free)[0][np.linalg.norm(p[free] - s["mag"], axis=1) < 36]
    s["cd"] = s.get("cd", 0.0) - dt
    for i in (grab[:1] if s["cd"] <= 0 else []):
        s["cd"] = 0.11
        st[i] = True
        s["off"][i] = p[i] - s["mag"]
        ev.append({"pitch": min(1.0, st.sum() / 170), "vol": 0.5, "kind": "pop"})
    if s["full_t"] is None and (progress(s) >= 1 or t > 38):
        L.finale(s, t, ev)
        L.start_blast(s, p.copy(), [L.hsv((s["hue"] + i * 0.003) % 1) for i in range(len(p))], r, s["rng"],
                      center=tuple(s["mag"]))
    return ev


def progress(s):
    return min(1.0, s["stuck"].sum() / 150)


def draw(s, img, d, t):
    img.paste(s["plain"] if s["blast"] else s["bg"])
    if s["blast"]:
        L.draw_blast(d, s)
        return L.hud(d, 1, s["acc"], s["light"])
    s["A"].draw(d, s["light"])
    for i, ((x, y), st) in enumerate(zip(s["p"], s["stuck"])):
        c = L.hsv((s["hue"] + i * 0.003) % 1, 0.8 if st else 0.35)
        d.ellipse([x - 15, y - 15, x + 15, y + 15], fill=c, outline=L.dark(c), width=3)
    mx, my = s["mag"]
    d.pieslice([mx - 34, my - 34, mx + 34, my + 34], 180, 360, fill=(230, 50, 50))
    d.pieslice([mx - 34, my - 34, mx + 34, my + 34], 0, 180, fill=(60, 110, 240))
    L.hud(d, progress(s), s["acc"], s["light"], f"Stuck: {s['stuck'].sum()}")


def done(s, t):
    return L.is_done(s, t)
