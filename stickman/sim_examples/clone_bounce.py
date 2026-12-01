"""Har deewar-takkar pe gend ki copy banti hai -> arena bhar -> BLAST."""
import numpy as np
import simlib as L

TITLE = "Every wall bounce clones the ball"


def setup(rng):
    A = L.pick_arena(rng)
    acc, light = L.pick_theme(rng)
    bg, plain = L.backgrounds(rng, A, acc)
    return {"rng": rng, "A": A, "acc": acc, "light": light, "bg": bg, "plain": plain, "r": np.array([16.0]),
            "p": np.array([[L.CX, L.CY - 120]]), "v": np.array([[420.0, 260.0]]), "hue": rng.random(), "full_t": None,
            "blast": None, "spawn": 0}


def step(s, dt, t):
    ev = []
    if s["blast"]:
        L.step_blast(s, dt)
        return ev
    p, v, r = s["p"], s["v"], s["r"]
    v[:, 1] += 250 * dt
    p += v * dt
    hit, spd = s["A"].collide(p, v, r)
    L.collide_balls(p, v, r)
    L.speed_cap(v, 650)
    new = []
    for i in np.nonzero(hit & (spd > 110))[0][:3]:
        a = s["rng"].uniform(-0.6, 0.6)
        c, sn = np.cos(a), np.sin(a)
        nv = np.array([v[i, 0] * c - v[i, 1] * sn, v[i, 0] * sn + v[i, 1] * c]) * 0.9
        cen = np.array([L.CX, L.CY]) - p[i]
        new.append((p[i] + cen / (np.linalg.norm(cen) + 1e-9) * 34, nv))
        ev.append({"pitch": (len(r) % 20) / 19, "vol": 0.5, "kind": "pop"})
    if new and len(r) < 600:
        s["p"] = np.vstack([p] + [n[0][None] for n in new])
        s["v"] = np.vstack([v] + [n[1][None] for n in new])
        s["r"] = np.concatenate([r, [16.0] * len(new)])
    if s["full_t"] is None and (progress(s) >= 1 or t > 38):
        L.finale(s, t, ev)
        cols = [L.hsv((s["hue"] + i * 0.002) % 1) for i in range(len(s["r"]))]
        L.start_blast(s, s["p"].copy(), cols, s["r"] * 0.8, s["rng"])
    return ev


def progress(s):
    return min(1.0, float((np.pi * s["r"] ** 2).sum()) / (0.45 * s["A"].area))


def draw(s, img, d, t):
    img.paste(s["plain"] if s["blast"] else s["bg"])
    if s["blast"]:
        L.draw_blast(d, s)
    else:
        s["A"].draw(d, s["light"])
        for i, ((x, y), r) in enumerate(zip(s["p"], s["r"])):
            c = L.hsv((s["hue"] + i * 0.002) % 1)
            d.ellipse([x - r, y - r, x + r, y + r], fill=c, outline=L.dark(c), width=3)
    L.hud(d, progress(s), s["acc"], s["light"], f"Balls: {len(s['r'])}")


def done(s, t):
    return L.is_done(s, t)
