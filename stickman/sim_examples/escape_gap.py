"""Ghoomte ring mein ek darwaza: jo gend bahar nikle, uski jagah 2 nayi gendein. 120 escape -> BLAST."""
import math

import numpy as np
import simlib as L

TITLE = "Each ball that escapes spawns 2 more"
R = 430.0


def setup(rng):
    acc, light = L.pick_theme(rng)
    bg, plain = L.backgrounds(rng, L.Arena(0, R), acc)
    return {"rng": rng, "acc": acc, "light": light, "bg": bg, "plain": plain, "ang": 0.0, "gap": 1.15,
            "p": L.CX + rng.uniform(-80, 80, (6, 2)) * [1, 1] + [0, L.CY - L.CX], "v": rng.uniform(-300, 300, (6, 2)), "fall": np.zeros((0, 4)), "esc": 0,
            "hue": rng.random(), "full_t": None, "blast": None}


def step(s, dt, t):
    ev = []
    if s["blast"]:
        L.step_blast(s, dt)
        return ev
    s["ang"] = (s["ang"] + (0.7 + t * 0.02) * dt) % (2 * math.pi)
    p, v = s["p"], s["v"]
    v[:, 1] += 380 * dt
    p += v * dt
    rel = p - [L.CX, L.CY]
    dist = np.linalg.norm(rel, axis=1) + 1e-9
    th = np.arctan2(rel[:, 1], rel[:, 0]) % (2 * math.pi)
    dth = np.abs((th - s["ang"] + math.pi) % (2 * math.pi) - math.pi)
    in_gap = dth < s["gap"] / 2
    out = dist + 14 > R
    esc = out & in_gap
    bounce = out & ~in_gap
    if bounce.any():
        nn = rel[bounce] / dist[bounce, None]
        p[bounce] = [L.CX, L.CY] + nn * (R - 14)
        vn = (v[bounce] * nn).sum(1)
        v[bounce] -= (1.95 * np.maximum(vn, 0))[:, None] * nn
    L.collide_balls(p, v, np.full(len(p), 14.0))
    L.speed_cap(v, 600)
    k = int(esc.sum())
    if k:
        s["fall"] = np.vstack([s["fall"], np.hstack([p[esc], v[esc]])])[-200:]
        keep = ~esc
        s["p"], s["v"] = p[keep], v[keep]
        s["esc"] += k
        for _ in range(k):
            if len(s["p"]) < 300:
                for _j in range(2):
                    a = s["rng"].uniform(0, 2 * math.pi)
                    s["p"] = np.vstack([s["p"], [L.CX + math.cos(a) * 20, L.CY + math.sin(a) * 20]])
                    s["v"] = np.vstack([s["v"], [math.cos(a) * 350, math.sin(a) * 350]])
            ev.append({"pitch": (s["esc"] % 15) / 14, "vol": 0.6, "kind": "pop"})
    f = s["fall"]
    f[:, 3] += 900 * dt
    f[:, 0:2] += f[:, 2:4] * dt
    if s["full_t"] is None and (s["esc"] >= 70 or t > 38):
        L.finale(s, t, ev)
        L.start_blast(s, s["p"].copy(), [L.hsv((s["hue"] + i * 0.004) % 1) for i in range(len(s["p"]))],
                      np.full(len(s["p"]), 12.0), s["rng"])
    return ev


def progress(s):
    return min(1.0, s["esc"] / 70)


def draw(s, img, d, t):
    img.paste(s["plain"] if s["blast"] else s["bg"])
    if s["blast"]:
        L.draw_blast(d, s)
    else:
        a0 = math.degrees(s["ang"] + s["gap"] / 2)
        d.arc([L.CX - R, L.CY - R, L.CX + R, L.CY + R], a0, a0 + 360 - math.degrees(s["gap"]), fill=s["light"], width=10)
        for i, (x, y) in enumerate(s["p"]):
            c = L.hsv((s["hue"] + i * 0.004) % 1)
            d.ellipse([x - 14, y - 14, x + 14, y + 14], fill=c, outline=L.dark(c), width=3)
    for x, y, _, _ in s["fall"]:
        d.ellipse([x - 10, y - 10, x + 10, y + 10], fill=s["acc"])
    L.hud(d, progress(s), s["acc"], s["light"], f"Escaped: {s['esc']}")


def done(s, t):
    return L.is_done(s, t)
