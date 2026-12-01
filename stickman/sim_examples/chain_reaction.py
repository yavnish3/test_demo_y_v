"""Chain reaction: ek chalti gend jis bhi ruki gend ko chhoo le, wo bhi chal padti hai. Sab chal padi -> BLAST."""
import numpy as np
import simlib as L

TITLE = "One ball wakes up every ball it touches"


def setup(rng):
    A = L.pick_arena(rng, (0, 4, 6, 8))
    acc, light = L.pick_theme(rng)
    bg, plain = L.backgrounds(rng, A, acc)
    pts = []
    step_ = 44
    for x in np.arange(A.cx - A.inner, A.cx + A.inner, step_):
        for y in np.arange(A.cy - A.inner, A.cy + A.inner, step_):
            q = np.array([[x + rng.uniform(-6, 6), y + rng.uniform(-6, 6)]])
            v0 = np.zeros_like(q)
            hit, _ = A.collide(q.copy(), v0, np.array([26.0]))
            if not hit.any() and ((A.n and True) or np.hypot(x - A.cx, y - A.cy) < A.R - 30):
                if np.all((q[0] - [A.cx, A.cy]) @ (A.nrm.T if A.n else np.zeros((2, 1))) < (A.apo - 26 if A.n else 1e9)):
                    pts.append(q[0])
    p = np.array(pts)
    awake = np.zeros(len(p), bool)
    awake[0] = True
    v = np.zeros_like(p)
    v[0] = [260, 180]
    return {"rng": rng, "A": A, "acc": acc, "light": light, "bg": bg, "plain": plain, "p": p, "v": v, "aw": awake,
            "hue": rng.random(), "full_t": None, "blast": None}


def step(s, dt, t):
    ev = []
    if s["blast"]:
        L.step_blast(s, dt)
        return ev
    p, v, aw = s["p"], s["v"], s["aw"]
    p[aw] += v[aw] * dt
    r = np.full(len(p), 13.0)
    pa, va = p[aw], v[aw]
    s["A"].collide(pa, va, r[aw], e=1.0)
    p[aw], v[aw] = pa, va
    idx_a = np.nonzero(aw)[0]
    sl = np.nonzero(~aw)[0]
    s["cd"] = s.get("cd", 0.0) - dt
    if len(sl) and s["cd"] <= 0:
        d = np.linalg.norm(p[sl][:, None] - p[idx_a][None], axis=2)
        touch = sl[(d < 28).any(1)]
        if len(touch):
            s["cd"] = max(0.02, 0.16 - t * 0.006)          # dheere-dheere tez chain
        for i in touch[:1]:
            aw[i] = True
            a = s["rng"].uniform(0, 2 * np.pi)
            v[i] = [np.cos(a) * 260, np.sin(a) * 260]
            ev.append({"pitch": min(1.0, aw.mean()), "vol": 0.5, "kind": "pop"})
    L.collide_balls(p[aw], v[aw], r[aw], e=1.0)
    if s["full_t"] is None and (aw.all() or t > 38):
        L.finale(s, t, ev)
        L.start_blast(s, p.copy(), [L.hsv((s["hue"] + i * 0.002) % 1) for i in range(len(p))], r, s["rng"])
    return ev


def progress(s):
    return float(s["aw"].mean())


def draw(s, img, d, t):
    img.paste(s["plain"] if s["blast"] else s["bg"])
    if s["blast"]:
        L.draw_blast(d, s)
    else:
        s["A"].draw(d, s["light"])
        for i, ((x, y), a) in enumerate(zip(s["p"], s["aw"])):
            c = L.hsv((s["hue"] + i * 0.002) % 1) if a else (70, 70, 90)
            d.ellipse([x - 13, y - 13, x + 13, y + 13], fill=c, outline=L.dark(c), width=2)
    L.hud(d, progress(s), s["acc"], s["light"], f"Awake: {s['aw'].sum()} / {len(s['aw'])}")


def done(s, t):
    return L.is_done(s, t)
