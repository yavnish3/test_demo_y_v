"""Gravity har 3 second mein disha badalti hai, gendein badhti jaati hain -> bhar -> BLAST."""
import math

import numpy as np
import simlib as L

TITLE = "Gravity changes direction every 3 seconds"


def setup(rng):
    A = L.pick_arena(rng, (0, 4, 6, 8))
    acc, light = L.pick_theme(rng)
    bg, plain = L.backgrounds(rng, A, acc)
    return {"rng": rng, "A": A, "acc": acc, "light": light, "bg": bg, "plain": plain, "p": np.zeros((0, 2)),
            "v": np.zeros((0, 2)), "gdir": math.pi / 2, "gtarget": math.pi / 2, "next": 3.0, "spawn": 0.0,
            "hue": rng.random(), "full_t": None, "blast": None}


def step(s, dt, t):
    ev = []
    if s["blast"]:
        L.step_blast(s, dt)
        return ev
    if t >= s["next"]:
        s["next"] += 3.0
        s["gtarget"] += math.pi / 2 * (1 if s["rng"].random() < 0.7 else -1)
        ev.append({"pitch": 0.1, "vol": 0.8, "kind": "hit"})
    s["gdir"] += (s["gtarget"] - s["gdir"]) * min(1, dt * 6)
    s["spawn"] += dt * min(16, 3 + t * 0.6)
    while s["spawn"] >= 1 and len(s["p"]) < 420:
        s["spawn"] -= 1
        s["p"] = np.vstack([s["p"], [L.CX + s["rng"].uniform(-30, 30), L.CY + s["rng"].uniform(-30, 30)]])
        s["v"] = np.vstack([s["v"], s["rng"].uniform(-150, 150, 2)])
    p, v = s["p"], s["v"]
    if len(p):
        v += np.array([math.cos(s["gdir"]), math.sin(s["gdir"])]) * 900 * dt
        p += v * dt
        r = np.full(len(p), 15.0)
        hit, spd = s["A"].collide(p, v, r, e=0.4)
        L.collide_balls(p, v, r, e=0.3)
        L.speed_cap(v, 700)
        for i in np.nonzero(hit & (spd > 300))[0][:2]:
            ev.append({"pitch": (i % 15) / 14, "vol": 0.4, "kind": "hit"})
    if s["full_t"] is None and (progress(s) >= 1 or t > 38):
        L.finale(s, t, ev)
        L.start_blast(s, p.copy(), [L.hsv((s["hue"] + i * 0.002) % 1) for i in range(len(p))], np.full(len(p), 12.0), s["rng"])
    return ev


def progress(s):
    return min(1.0, len(s["p"]) * np.pi * 15 ** 2 / (0.42 * s["A"].area))


def draw(s, img, d, t):
    img.paste(s["plain"] if s["blast"] else s["bg"])
    if s["blast"]:
        L.draw_blast(d, s)
    else:
        s["A"].draw(d, s["light"])
        for i, (x, y) in enumerate(s["p"]):
            c = L.hsv((s["hue"] + i * 0.002) % 1)
            d.ellipse([x - 15, y - 15, x + 15, y + 15], fill=c, outline=L.dark(c), width=3)
        gx, gy = math.cos(s["gdir"]), math.sin(s["gdir"])
        ax, ay = L.CX, 1560
        d.line([(ax - gx * 50, ay - gy * 50), (ax + gx * 50, ay + gy * 50)], fill=s["acc"], width=12)
        d.polygon([(ax + gx * 75, ay + gy * 75), (ax + gx * 40 - gy * 25, ay + gy * 40 + gx * 25),
                   (ax + gx * 40 + gy * 25, ay + gy * 40 - gx * 25)], fill=s["acc"])
    L.hud(d, progress(s), s["acc"], s["light"])


def done(s, t):
    return L.is_done(s, t)
