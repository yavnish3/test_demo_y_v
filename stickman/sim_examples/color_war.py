"""Do rang ki teams: takkar pe tez wali gend doosri ko apne rang mein badal deti hai. Ek team jeete -> BLAST."""
import numpy as np
import simlib as L

TITLE = "Red vs Blue: every hit converts a ball"
TEAMS = [((255, 70, 90), (70, 140, 255)), ((255, 200, 40), (160, 80, 255)), ((40, 230, 140), (255, 90, 200))]


def setup(rng):
    A = L.pick_arena(rng)
    acc, light = L.pick_theme(rng)
    ca, cb = TEAMS[int(rng.integers(len(TEAMS)))]
    bg, plain = L.backgrounds(rng, A, acc)
    n = 90
    p = np.array([A.random_point(rng, 60) for _ in range(n)])
    team = np.array([0] * (n // 2) + [1] * (n - n // 2))
    v = rng.uniform(-260, 260, (n, 2))
    return {"rng": rng, "A": A, "acc": acc, "light": light, "ca": ca, "cb": cb, "bg": bg, "plain": plain, "p": p,
            "v": v, "team": team, "full_t": None, "blast": None, "lead": 0}


def step(s, dt, t):
    ev = []
    if s["blast"]:
        L.step_blast(s, dt)
        return ev
    p, v, team = s["p"], s["v"], s["team"]
    p += v * dt
    r = np.full(len(p), 18.0)
    s["A"].collide(p, v, r, e=1.0)
    n = len(r)
    dif = p[:, None] - p[None]
    dd = np.sqrt((dif ** 2).sum(-1)) + 1e-9
    iu = np.triu_indices(n, 1)
    m = (dd[iu] < 36) & (team[iu[0]] != team[iu[1]])
    if m.any():
        I, J = iu[0][m], iu[1][m]
        sp = np.linalg.norm(v, axis=1)
        bias = 0.04 * (1 if (team == 0).sum() >= (team == 1).sum() else -1)
        for i, j in list(zip(I, J))[:1]:
            win = i if sp[i] + s["rng"].normal(0, 40) > sp[j] else j
            lose = j if win == i else i
            if s["rng"].random() < 0.3 + (bias if team[win] == 0 else -bias):
                team[lose] = team[win]
                ev.append({"pitch": 0.8 if team[win] == 0 else 0.3, "vol": 0.5, "kind": "hit"})
    L.collide_balls(p, v, r, e=1.0)
    L.speed_cap(v, 500)
    sp = np.linalg.norm(v, axis=1) + 1e-6
    v *= (np.maximum(sp, 200) / sp)[:, None]
    a = (team == 0).sum()
    if s["full_t"] is None and (a in (0, len(team)) or t > 38):
        L.finale(s, t, ev)
        win = 0 if a >= len(team) / 2 else 1
        team[:] = win
        col = s["ca"] if win == 0 else s["cb"]
        L.start_blast(s, p.copy(), [col] * len(p), r, s["rng"])
    return ev


def progress(s):
    a = (s["team"] == 0).mean()
    return abs(a - 0.5) * 2


def draw(s, img, d, t):
    img.paste(s["plain"] if s["blast"] else s["bg"])
    if s["blast"]:
        L.draw_blast(d, s)
    else:
        s["A"].draw(d, s["light"])
        for (x, y), tm in zip(s["p"], s["team"]):
            c = s["ca"] if tm == 0 else s["cb"]
            d.ellipse([x - 18, y - 18, x + 18, y + 18], fill=c, outline=L.dark(c), width=3)
    a = (s["team"] == 0).mean()
    d.rounded_rectangle([190, 380, 890, 420], 20, fill=s["cb"])
    d.rounded_rectangle([190, 380, 190 + 700 * a, 420], 20, fill=s["ca"])
    d.text((L.CX, 470), f"{(s['team'] == 0).sum()}  vs  {(s['team'] == 1).sum()}", fill=s["light"], anchor="mm", font=L.font(36), stroke_width=4, stroke_fill=(0, 0, 0))


def done(s, t):
    return L.is_done(s, t)
