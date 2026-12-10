"""Gend jahan jaati hai wahan rang bharti hai. Poora arena rang gaya -> BLAST."""
import numpy as np
import simlib as L

TITLE = "The ball paints everything it touches"
G = 34


def setup(rng):
    A = L.pick_arena(rng, (0, 4, 6))
    acc, light = L.pick_theme(rng)
    bg, plain = L.backgrounds(rng, A, acc)
    cs = 2 * A.R / G
    xs = A.cx - A.R + (np.arange(G) + 0.5) * cs
    ys = A.cy - A.R + (np.arange(G) + 0.5) * cs
    gx, gy = np.meshgrid(xs, ys)
    pts = np.stack([gx.ravel(), gy.ravel()], 1)
    if A.n == 0:
        inside = np.linalg.norm(pts - [A.cx, A.cy], axis=1) < A.R - cs * 0.5
    else:
        inside = np.all((pts - [A.cx, A.cy]) @ A.nrm.T < A.apo - cs * 0.5, axis=1)
    return {"rng": rng, "A": A, "acc": acc, "light": light, "bg": bg, "plain": plain, "cells": pts, "inside": inside,
            "paint": np.full(len(pts), -1.0), "cs": cs, "p": np.array([[A.cx, A.cy]]), "v": np.array([[430.0, 280.0]]),
            "hue": rng.random(), "full_t": None, "blast": None, "lastpct": 0}


def step(s, dt, t):
    ev = []
    if s["blast"]:
        L.step_blast(s, dt)
        return ev
    p, v = s["p"], s["v"]
    p += v * dt
    r = np.full(len(p), 20.0)
    hit, _ = s["A"].collide(p, v, r, e=1.0)
    L.collide_balls(p, v, r, e=1.0)
    for i in np.nonzero(hit)[0]:
        a_ = s["rng"].uniform(-0.35, 0.35)                 # thoda tircha — har baar same raasta nahi
        c_, s_ = np.cos(a_), np.sin(a_)
        v[i] = [v[i, 0] * c_ - v[i, 1] * s_, v[i, 0] * s_ + v[i, 1] * c_]
        ev.append({"pitch": (len(ev) + i) % 10 / 9, "vol": 0.45, "kind": "hit"})
    for i, (x, y) in enumerate(p):
        dd = np.abs(s["cells"] - [x, y]).max(1)
        m = (dd < 12 + s["cs"] * 0.5) & (s["paint"] < 0) & s["inside"]
        s["paint"][m] = (s["hue"] + i * 0.15 + t * 0.01) % 1
    pct = progress(s)
    if int(pct * 5) > s["lastpct"] and len(p) < 5:
        s["lastpct"] = int(pct * 5)
        s["p"] = np.vstack([p, p[0]])
        s["v"] = np.vstack([v, [-v[0, 1], v[0, 0]]])
        ev.append({"pitch": 0.9, "vol": 0.7, "kind": "pop"})
    if s["full_t"] is None and (pct >= 1.0 or t > 38):
        L.finale(s, t, ev)
        m = s["paint"] >= 0
        L.start_blast(s, s["cells"][m], [L.hsv(h) for h in s["paint"][m]], np.full(int(m.sum()), s["cs"] * 0.45),
                      s["rng"])
    return ev


def progress(s):
    return min(1.0, float((s["paint"][s["inside"]] >= 0).mean()) / 0.85)


def draw(s, img, d, t):
    img.paste(s["plain"] if s["blast"] else s["bg"])
    if s["blast"]:
        L.draw_blast(d, s, squares=True)
    else:
        h = s["cs"] / 2
        for (x, y), c in zip(s["cells"][s["paint"] >= 0], s["paint"][s["paint"] >= 0]):
            d.rectangle([x - h, y - h, x + h, y + h], fill=L.hsv(c, 0.6, 0.9))
        s["A"].draw(d, s["light"])
        for x, y in s["p"]:
            d.ellipse([x - 20, y - 20, x + 20, y + 20], fill=(255, 255, 255), outline=(30, 30, 30), width=4)
    L.hud(d, progress(s), s["acc"], s["light"], f"{int(progress(s) * 100)}% painted")


def done(s, t):
    return L.is_done(s, t)
