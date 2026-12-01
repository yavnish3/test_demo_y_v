"""Tank mein block girte jaate hain, dher upar tak pahunchta hai... overflow -> BLAST."""
import numpy as np
import simlib as L

TITLE = "Blocks pile up until the tank overflows"
X0, X1, Y0, Y1 = 220, 860, 620, 1480


def setup(rng):
    acc, light = L.pick_theme(rng)
    bg, plain = L.backgrounds(rng, None, acc)
    return {"rng": rng, "acc": acc, "light": light, "bg": bg, "plain": plain, "p": np.zeros((0, 2)),
            "v": np.zeros((0, 2)), "h": np.zeros(0), "spawn": 0.0, "full_t": None, "blast": None, "hue": rng.random()}


def step(s, dt, t):
    ev = []
    if s["blast"]:
        L.step_blast(s, dt)
        return ev
    s["spawn"] += dt * min(11, 2.5 + t * 0.45)
    while s["spawn"] >= 1 and len(s["h"]) < 450:
        s["spawn"] -= 1
        s["p"] = np.vstack([s["p"], [s["rng"].uniform(X0 + 30, X1 - 30), Y0 - 60]])
        s["v"] = np.vstack([s["v"], [s["rng"].uniform(-60, 60), 100]])
        s["h"] = np.append(s["h"], (s["hue"] + s["rng"].uniform(0, 0.3)) % 1)
    p, v = s["p"], s["v"]
    if len(p):
        v[:, 1] += 1000 * dt
        p += v * dt
        r = np.full(len(p), 17.0)
        for ax, lo, hi in ((0, X0, X1),):
            m = p[:, 0] < lo + 17
            p[m, 0] = lo + 17
            v[m, 0] = np.abs(v[m, 0]) * 0.4
            m = p[:, 0] > hi - 17
            p[m, 0] = hi - 17
            v[m, 0] = -np.abs(v[m, 0]) * 0.4
        m = p[:, 1] > Y1 - 17
        if m.any():
            for i in np.nonzero(m & (v[:, 1] > 300))[0][:2]:
                ev.append({"pitch": (i % 12) / 11, "vol": 0.4, "kind": "hit"})
            p[m, 1] = Y1 - 17
            v[m, 1] = -np.abs(v[m, 1]) * 0.2
        L.collide_balls(p, v, r, e=0.1, push=0.8)
        v *= 0.995
    if s["full_t"] is None and (progress(s) >= 1 or t > 38):
        L.finale(s, t, ev)
        L.start_blast(s, p.copy(), [L.hsv(h) for h in s["h"]], np.full(len(p), 15.0), s["rng"], center=(540, 1500))
    return ev


def top(s):
    p, v = s["p"], s["v"]
    if not len(p):
        return Y1
    rest = (np.abs(v[:, 1]) < 150) & (p[:, 1] > Y0 + 20)
    ys = np.sort(p[rest, 1])
    return ys[min(5, len(ys) - 1)] if len(ys) > 8 else Y1


def progress(s):
    return min(1.0, len(s["h"]) * 34 * 34 / (0.62 * (X1 - X0) * (Y1 - Y0) * 0.85))


def draw(s, img, d, t):
    img.paste(s["plain"])
    if s["blast"]:
        L.draw_blast(d, s, squares=True)
    else:
        d.line([(X0, Y0 - 30), (X0, Y1), (X1, Y1), (X1, Y0 - 30)], fill=s["light"], width=8)
        lim = Y1 - (Y1 - Y0) * 0.85
        for x in range(X0, X1, 40):
            d.line([(x, lim), (x + 20, lim)], fill=(255, 80, 80), width=4)
        for (x, y), h in zip(s["p"], s["h"]):
            c = L.hsv(h)
            d.rounded_rectangle([x - 17, y - 17, x + 17, y + 17], radius=5, fill=c, outline=L.dark(c), width=3)
    L.hud(d, progress(s), s["acc"], s["light"])


def done(s, t):
    return L.is_done(s, t)
