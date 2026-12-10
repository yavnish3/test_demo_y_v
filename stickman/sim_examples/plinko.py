"""Plinko: gendein khoonton se takra ke 7 dabbon mein girti hain. Pehla dabba bhara -> BLAST."""
import numpy as np
import simlib as L

TITLE = "Which bucket fills first?"
TOP, BOT = 620, 1330
NB = 7


def setup(rng):
    acc, light = L.pick_theme(rng)
    bg, plain = L.backgrounds(rng, None, acc)
    pegs = []
    for row, y in enumerate(range(TOP + 40, BOT - 40, 70)):
        off = 35 if row % 2 else 0
        for x in range(140 + off, 960, 70):
            pegs.append((x, y))
    return {"rng": rng, "acc": acc, "light": light, "bg": bg, "plain": plain, "pegs": np.array(pegs, float),
            "p": np.zeros((0, 2)), "v": np.zeros((0, 2)), "cnt": np.zeros(NB, int), "spawn": 0.0,
            "landed": [], "full_t": None, "blast": None, "hue": rng.random()}


def step(s, dt, t):
    ev = []
    if s["blast"]:
        L.step_blast(s, dt)
        return ev
    s["spawn"] += dt * min(9, 2 + t * 0.35)
    while s["spawn"] >= 1:
        s["spawn"] -= 1
        s["p"] = np.vstack([s["p"], [540 + s["rng"].uniform(-40, 40), TOP - 30]])
        s["v"] = np.vstack([s["v"], [s["rng"].uniform(-40, 40), 0]])
    p, v = s["p"], s["v"]
    if len(p):
        v[:, 1] += 900 * dt
        p += v * dt
        d = p[:, None] - s["pegs"][None]
        dist = np.sqrt((d ** 2).sum(-1)) + 1e-9
        bi, pj = np.nonzero(dist < 11 + 7)
        for i, j in zip(bi, pj):
            nn = d[i, j] / dist[i, j]
            p[i] = s["pegs"][j] + nn * 18.5
            vn = v[i] @ nn
            if vn < 0:
                v[i] -= 1.5 * vn * nn
                v[i, 0] += s["rng"].normal(0, 25)
                if s["rng"].random() < 0.15:
                    ev.append({"pitch": 1 - (p[i, 1] - TOP) / (BOT - TOP), "vol": 0.3, "kind": "hit"})
        p[:, 0] = np.clip(p[:, 0], 120, 960)
        L.collide_balls(p, v, np.full(len(p), 11.0), e=0.5)
        L.speed_cap(v, 800)
        done_m = p[:, 1] > BOT + 20
        for x in p[done_m, 0]:
            b = int(np.clip((x - 120) / (840 / NB), 0, NB - 1))
            s["cnt"][b] += 1
            ev.append({"pitch": b / (NB - 1), "vol": 0.6, "kind": "pop"})
        s["p"], s["v"] = p[~done_m], v[~done_m]
    if s["full_t"] is None and (s["cnt"].max() >= 28 or t > 38):
        L.finale(s, t, ev)
        b = int(s["cnt"].argmax())
        bx = 120 + (b + 0.5) * 840 / NB
        pos = [(bx + s["rng"].uniform(-50, 50), 1460 - s["rng"].uniform(0, 140)) for _ in range(160)]
        L.start_blast(s, pos, [L.hsv((s["hue"] + b / NB) % 1)] * 160, np.full(160, 11.0), s["rng"], center=(bx, 1500))
    return ev


def progress(s):
    return min(1.0, s["cnt"].max() / 28)


def draw(s, img, d, t):
    img.paste(s["plain"])
    for x, y in s["pegs"]:
        d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=s["light"])
    w = 840 / NB
    for b in range(NB):
        x0 = 120 + b * w
        c = L.hsv((s["hue"] + b / NB) % 1)
        h = min(140, s["cnt"][b] * 5)
        d.rectangle([x0 + 6, 1480 - h, x0 + w - 6, 1480], fill=c)
        d.line([(x0, 1340), (x0, 1480)], fill=s["light"], width=4)
        d.text((x0 + w / 2, 1505), str(s["cnt"][b]), fill=s["light"], anchor="mm", font=L.font(36), stroke_width=4, stroke_fill=(0, 0, 0))
    d.line([(120 + 840, 1340), (120 + 840, 1480)], fill=s["light"], width=4)
    if s["blast"]:
        L.draw_blast(d, s)
    else:
        for i, (x, y) in enumerate(s["p"]):
            c = L.hsv((s["hue"] + i * 0.01) % 1)
            d.ellipse([x - 11, y - 11, x + 11, y + 11], fill=c, outline=L.dark(c), width=2)
    L.hud(d, progress(s), s["acc"], s["light"])


def done(s, t):
    return L.is_done(s, t)
