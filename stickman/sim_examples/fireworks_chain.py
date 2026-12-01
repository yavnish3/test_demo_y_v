"""Rocket upar jaate hain, phat ke chingariyan; chingari doosre rocket ko chhoo le toh wo bhi phate. 40 dhamake -> MEGA FINALE."""
import math

import numpy as np
import simlib as L

TITLE = "Each firework can set off the next one"


def setup(rng):
    acc, light = L.pick_theme(rng)
    bg, plain = L.backgrounds(rng, None, acc, stars=True)
    return {"rng": rng, "acc": acc, "light": light, "bg": bg, "plain": plain, "rk": [], "sp": np.zeros((0, 5)),
            "spawn": 0.0, "booms": 0, "full_t": None, "blast": None}


def boom(s, x, y, ev):
    rng = s["rng"]
    k = 46
    a = rng.uniform(0, 2 * math.pi, k)
    sp = rng.uniform(150, 420, k)
    h = rng.random()
    new = np.stack([np.full(k, x), np.full(k, y), np.cos(a) * sp, np.sin(a) * sp, np.full(k, h)], 1)
    s["sp"] = np.vstack([s["sp"], new])[-900:]
    s["booms"] += 1
    ev.append({"pitch": min(1.0, 1 - y / 1500), "vol": 0.8, "kind": "pop"})


def step(s, dt, t):
    ev = []
    if s["blast"]:
        L.step_blast(s, dt)
        return ev
    s["spawn"] += dt * min(4, 0.8 + t * 0.12)
    while s["spawn"] >= 1:
        s["spawn"] -= 1
        s["rk"].append([s["rng"].uniform(180, 900), 1550.0, s["rng"].uniform(-60, 60), -s["rng"].uniform(780, 980)])
    keep = []
    for rk in s["rk"]:
        rk[3] += 600 * dt
        rk[0] += rk[2] * dt
        rk[1] += rk[3] * dt
        near = len(s["sp"]) and (np.hypot(s["sp"][:, 0] - rk[0], s["sp"][:, 1] - rk[1]) < 26).any()
        if rk[3] > -80 or near:
            boom(s, rk[0], rk[1], ev)
        else:
            keep.append(rk)
    s["rk"] = keep
    sp = s["sp"]
    if len(sp):
        sp[:, 3] += 220 * dt
        sp[:, 2:4] *= 0.985
        sp[:, 0:2] += sp[:, 2:4] * dt
        s["sp"] = sp[(sp[:, 1] < 1900)]
    if s["full_t"] is None and (s["booms"] >= 40 or t > 38):
        L.finale(s, t, ev)
        k = 600
        pos = [L.CX, L.CY - 150] + s["rng"].normal(0, 20, (k, 2))
        L.start_blast(s, pos, [L.hsv(u) for u in s["rng"].uniform(0, 1, k)], s["rng"].uniform(4, 11, k), s["rng"],
                      center=(L.CX, L.CY - 150), power=(300, 1300))
    return ev


def progress(s):
    return min(1.0, s["booms"] / 40)


def draw(s, img, d, t):
    img.paste(s["plain"])
    for x, y, _, _, h in s["sp"]:
        c = L.hsv(h, 0.6)
        d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=c)
    for x, y, vx, vy in s["rk"]:
        d.line([(x, y), (x - vx * 0.05, y - vy * 0.05)], fill=(255, 220, 150), width=6)
        d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=(255, 255, 255))
    if s["blast"]:
        L.draw_blast(d, s)
    L.hud(d, progress(s), s["acc"], s["light"], f"Booms: {s['booms']}")


def done(s, t):
    return L.is_done(s, t)
