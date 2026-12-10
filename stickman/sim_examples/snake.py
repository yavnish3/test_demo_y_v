"""Rang-birangi saanp dane khaata hai aur lamba hota hai. Arena bhar gaya -> BLAST."""
import math

import numpy as np
import simlib as L

TITLE = "The snake grows with every dot it eats"


def setup(rng):
    A = L.pick_arena(rng, (0, 4, 6, 8))
    acc, light = L.pick_theme(rng)
    bg, plain = L.backgrounds(rng, A, acc)
    return {"rng": rng, "A": A, "acc": acc, "light": light, "bg": bg, "plain": plain, "head": np.array([L.CX, L.CY]),
            "ang": 0.0, "trail": [], "len": 8, "food": A.random_point(rng, 60), "eaten": 0, "hue": rng.random(),
            "full_t": None, "blast": None}


def step(s, dt, t):
    ev = []
    if s["blast"]:
        L.step_blast(s, dt)
        return ev
    to = s["food"] - s["head"]
    want = math.atan2(to[1], to[0])
    diff = (want - s["ang"] + math.pi) % (2 * math.pi) - math.pi
    if np.linalg.norm(to) < 160:                      # paas aa gaya: seedha mud (chakkar na kaate)
        s["ang"] = want
    else:
        s["ang"] += max(-7.5 * dt, min(7.5 * dt, diff)) + math.sin(t * 3) * 0.4 * dt
    sp = 470 + s["eaten"] * 6
    s["head"] = s["head"] + np.array([math.cos(s["ang"]), math.sin(s["ang"])]) * sp * dt
    hp, hv = s["head"][None].copy(), np.array([[math.cos(s["ang"]), math.sin(s["ang"])]]) * sp
    hit, _ = s["A"].collide(hp, hv, np.array([16.0]), e=1.0)
    if hit[0]:
        s["ang"] = math.atan2(hv[0, 1], hv[0, 0])
    s["head"] = hp[0]
    s["trail"].append(tuple(s["head"]))
    maxlen = s["len"] * 4
    s["trail"] = s["trail"][-maxlen:]
    if np.linalg.norm(s["food"] - s["head"]) < 40:
        s["eaten"] += 1
        s["len"] += 4
        s["food"] = s["A"].random_point(s["rng"], 60)
        ev.append({"pitch": (s["eaten"] % 12) / 11, "vol": 0.6, "kind": "pop"})
    if s["full_t"] is None and (progress(s) >= 1 or t > 38):
        L.finale(s, t, ev)
        pts = s["trail"][::4]
        L.start_blast(s, pts, [L.hsv((s["hue"] + i * 0.01) % 1) for i in range(len(pts))], np.full(len(pts), 15.0),
                      s["rng"])
    return ev


def progress(s):
    return min(1.0, s["eaten"] / 18)


def draw(s, img, d, t):
    img.paste(s["plain"] if s["blast"] else s["bg"])
    if s["blast"]:
        L.draw_blast(d, s)
    else:
        s["A"].draw(d, s["light"])
        fx, fy = s["food"]
        d.ellipse([fx - 13, fy - 13, fx + 13, fy + 13], fill=(255, 255, 255), outline=s["acc"], width=4)
        pts = s["trail"][::4]
        for i, (x, y) in enumerate(pts):
            c = L.hsv((s["hue"] + (len(pts) - i) * 0.01) % 1)
            d.ellipse([x - 16, y - 16, x + 16, y + 16], fill=c, outline=L.dark(c), width=3)
        hx, hy = s["head"]
        d.ellipse([hx - 20, hy - 20, hx + 20, hy + 20], fill=(255, 255, 255), outline=(30, 30, 30), width=4)
        ex, ey = math.cos(s["ang"]) * 8, math.sin(s["ang"]) * 8
        d.ellipse([hx + ex - 5, hy + ey - 5, hx + ex + 5, hy + ey + 5], fill=(20, 20, 20))
    L.hud(d, progress(s), s["acc"], s["light"], f"Length: {s['len']}")


def done(s, t):
    return L.is_done(s, t)
