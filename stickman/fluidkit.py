"""Fluid Magic — taichi MPM (paani / jelly / ret) wali satisfying sims, CPU pe chalti hain.

Physics: taichi ke official "mpm128" example jaisa MLS-MPM (Apache-2.0, taichi-dev/taichi) — 3 padarth:
  0 = paani (fluid), 1 = jelly (elastic), 2 = ret/snow (plastic, clump hota hai).
sim_runner contract: setup(rng) / step(s, dt, t) -> events / draw(s, img, d, t, hud=True) / done / progress.

MODES:
  glass      dhaar se paani glass mein — kya chhalkega? (fill %)
  jelly      jelly ke cube ek-ek kar ke kaanton/dhalaan pe girte, thirakte, dher banate
  hourglass  ret ki ghadi — saari ret neeche kab aayegi?
"""
import math

import numpy as np

import simlib as L

W, H = L.W, L.H
MODES = ["glass", "jelly", "hourglass"]
FINALE_T = 20.0
N_GRID = 128
SPS = 1500                     # MPM substeps per video-second (dt=1e-4 -> sim 0.15x real time, thoda slow-mo)
BOX = (100, 590, 980, 1470)    # screen pe domain [0,1]^2 ka square (x0, y0, x1, y1)

PALETTES = {
    "ocean": {"water": (60, 170, 255), "light": (215, 240, 255), "accent": (90, 200, 255), "hot": (255, 120, 170),
              "sand": (255, 205, 120), "bg": ((5, 10, 22), (12, 22, 44))},
    "lagoon": {"water": (40, 230, 200), "light": (210, 255, 245), "accent": (60, 240, 200), "hot": (255, 170, 80),
               "sand": (255, 220, 150), "bg": ((4, 16, 18), (8, 30, 36))},
    "berry": {"water": (190, 90, 255), "light": (240, 225, 255), "accent": (200, 120, 255), "hot": (255, 200, 80),
              "sand": (255, 180, 200), "bg": ((14, 6, 24), (30, 12, 46))},
}
HOOKS = {
    "glass": ["Will the glass overflow?", "Can it fill the glass to the top?", "Pouring {n} drops... stop at the line?"],
    "jelly": ["Jelly cubes vs gravity", "{n} jelly cubes... how high will they stack?", "The wobbliest pile ever"],
    "hourglass": ["When will the last grain fall?", "A sand timer, simulated grain by grain", "Watch {n} grains pass through"],
}
EXPLAIN = {
    "glass": "Thousands of water particles simulated with the Material Point Method (MPM) — the same family of "
             "methods used for water and snow in animated films.",
    "jelly": "Each jelly cube is an elastic solid made of hundreds of particles. They squash, wobble and stack using "
             "the Material Point Method (MPM).",
    "hourglass": "Every grain is a particle; the sand is simulated as a plastic material, so it piles up and flows "
                 "through the neck like the real thing. Material Point Method (MPM).",
}
TAGS = {
    "glass": ["water simulation", "fluid simulation", "pouring water", "will it overflow", "liquid simulation"],
    "jelly": ["jelly simulation", "soft body simulation", "jiggly", "jelly cubes", "satisfying jelly"],
    "hourglass": ["sand simulation", "hourglass", "sand timer", "falling sand", "granular physics"],
}
COMMON_TAGS = ["satisfying", "oddly satisfying", "physics simulation", "simulation", "satisfying video", "asmr",
               "mpm", "fluid", "taichi"]

_TI = {}


def _ti():
    """taichi ek hi baar init + fields + kernels (process mein)."""
    if _TI:
        return _TI
    import taichi as ti
    ti.init(arch=ti.cpu, default_fp=ti.f32, offline_cache=True, log_level=ti.ERROR)
    n_max = 14000
    dx, inv_dx = 1 / N_GRID, float(N_GRID)
    dt, p_vol, p_rho = 1e-4, (1 / N_GRID * 0.5) ** 2, 1.0
    p_mass = p_vol * p_rho
    E, nu = 5e3, 0.2
    mu_0, lambda_0 = E / (2 * (1 + nu)), E * nu / ((1 + nu) * (1 - 2 * nu))
    x = ti.Vector.field(2, float, n_max)
    v = ti.Vector.field(2, float, n_max)
    C = ti.Matrix.field(2, 2, float, n_max)
    F = ti.Matrix.field(2, 2, float, n_max)
    Jp = ti.field(float, n_max)
    mat = ti.field(int, n_max)
    act = ti.field(int, n_max)
    gv = ti.Vector.field(2, float, (N_GRID, N_GRID))
    gm = ti.field(float, (N_GRID, N_GRID))
    solid = ti.field(int, (N_GRID, N_GRID))
    nrm = ti.Vector.field(2, float, (N_GRID, N_GRID))          # deewar ki normal (bahar ki taraf) -> phisalan
    grav = ti.field(float, ())

    @ti.kernel
    def substep():
        for i, j in gm:
            gv[i, j] = [0, 0]
            gm[i, j] = 0
        for p in x:
            if act[p] == 1:
                base = (x[p] * inv_dx - 0.5).cast(int)
                fx = x[p] * inv_dx - base.cast(float)
                w = [0.5 * (1.5 - fx) ** 2, 0.75 - (fx - 1) ** 2, 0.5 * (fx - 0.5) ** 2]
                F[p] = (ti.Matrix.identity(float, 2) + dt * C[p]) @ F[p]
                h = ti.max(0.1, ti.min(5.0, ti.exp(10 * (1.0 - Jp[p]))))
                if mat[p] == 1:
                    h = 0.3
                if mat[p] == 3:
                    h = 1.0
                mu, la = mu_0 * h, lambda_0 * h
                if mat[p] == 0:
                    mu = 0.0
                U, sig, V = ti.svd(F[p])
                J = 1.0
                if mat[p] == 3:                                  # ret: Drucker-Prager (sukhi, bina chipke)
                    e0 = ti.log(ti.max(sig[0, 0], 1e-4))
                    e1 = ti.log(ti.max(sig[1, 1], 1e-4))
                    tr = e0 + e1
                    if tr >= 0:                                  # khinchav: daane alag, koi taakat nahi
                        e0, e1 = 0.0, 0.0
                    else:
                        h0, h1 = e0 - tr / 2, e1 - tr / 2
                        hn = ti.sqrt(h0 * h0 + h1 * h1)
                        dg = hn + (lambda_0 + mu_0) / mu_0 * tr * 0.45      # 0.45 ~ gharshan kon ~35 deg
                        if dg > 0 and hn > 1e-8:
                            e0 -= dg * h0 / hn
                            e1 -= dg * h1 / hn
                    sig[0, 0] = ti.exp(e0)
                    sig[1, 1] = ti.exp(e1)
                    F[p] = U @ sig @ V.transpose()
                for d in ti.static(range(2)):
                    new_sig = sig[d, d]
                    if mat[p] == 2:
                        new_sig = ti.min(ti.max(sig[d, d], 1 - 2.5e-2), 1 + 4.5e-3)
                    if mat[p] == 3:
                        new_sig = sig[d, d]
                    Jp[p] *= sig[d, d] / new_sig
                    sig[d, d] = new_sig
                    J *= new_sig
                if mat[p] == 0:
                    F[p] = ti.Matrix.identity(float, 2) * ti.sqrt(J)
                elif mat[p] == 2:
                    F[p] = U @ sig @ V.transpose()
                stress = 2 * mu * (F[p] - U @ V.transpose()) @ F[p].transpose() + \
                    ti.Matrix.identity(float, 2) * la * J * (J - 1)
                stress = (-dt * p_vol * 4 * inv_dx * inv_dx) * stress
                affine = stress + p_mass * C[p]
                for i, j in ti.static(ti.ndrange(3, 3)):
                    off = ti.Vector([i, j])
                    dpos = (off.cast(float) - fx) * dx
                    wt = w[i][0] * w[j][1]
                    gv[base + off] += wt * (p_mass * v[p] + affine @ dpos)
                    gm[base + off] += wt * p_mass
        for i, j in gm:
            if gm[i, j] > 0:
                gv[i, j] = gv[i, j] / gm[i, j]
                gv[i, j][1] -= dt * grav[None]
                if solid[i, j] == 1:
                    nn = nrm[i, j]
                    if nn.norm() < 0.5:                          # deewar ke andar: ruk jao
                        gv[i, j] = [0, 0]
                    else:                                        # sateh pe: andar ki raftaar hatao, phisalne do
                        vn = gv[i, j].dot(nn)
                        if vn < 0:
                            gv[i, j] = (gv[i, j] - vn * nn) * 0.92
                if i < 3 and gv[i, j][0] < 0:
                    gv[i, j][0] = 0
                if i > N_GRID - 3 and gv[i, j][0] > 0:
                    gv[i, j][0] = 0
                if j < 3 and gv[i, j][1] < 0:
                    gv[i, j][1] = 0
                if j > N_GRID - 3 and gv[i, j][1] > 0:
                    gv[i, j][1] = 0
        for p in x:
            if act[p] == 1:
                base = (x[p] * inv_dx - 0.5).cast(int)
                fx = x[p] * inv_dx - base.cast(float)
                w = [0.5 * (1.5 - fx) ** 2, 0.75 - (fx - 1.0) ** 2, 0.5 * (fx - 0.5) ** 2]
                new_v = ti.Vector.zero(float, 2)
                new_C = ti.Matrix.zero(float, 2, 2)
                for i, j in ti.static(ti.ndrange(3, 3)):
                    dpos = ti.Vector([i, j]).cast(float) - fx
                    g_v = gv[base + ti.Vector([i, j])]
                    wt = w[i][0] * w[j][1]
                    new_v += wt * g_v
                    new_C += 4 * inv_dx * wt * g_v.outer_product(dpos)
                v[p], C[p] = new_v, new_C
                x[p] += dt * v[p]

    _TI.update(ti=ti, substep=substep, x=x, v=v, C=C, F=F, Jp=Jp, mat=mat, act=act, solid=solid, grav=grav, nrm=nrm,
               n_max=n_max)
    return _TI


def normalize(r, rng):
    r = dict(r or {})
    mode = r.get("mode") if r.get("mode") in MODES else MODES[int(rng.integers(len(MODES)))]
    pal = r.get("palette") if r.get("palette") in PALETTES else list(PALETTES)[int(rng.integers(len(PALETTES)))]
    out = {"kit": "fluid", "mode": mode, "palette": pal}
    out["n"] = {"glass": 11000, "jelly": 9, "hourglass": 7000}[mode]
    hook = str(r.get("hook") or "").strip()
    if not hook or len(hook) > 60:
        hook = HOOKS[mode][int(rng.integers(len(HOOKS[mode])))]
    try:
        hook = hook.format(n=f"{out['n']:,}")
    except (KeyError, IndexError, ValueError):
        hook = HOOKS[mode][0]
    out["hook"], out["explain"] = hook, EXPLAIN[mode]
    return out


def _bg(pal):
    from PIL import Image
    a, b = np.array(pal["bg"][0], np.float32), np.array(pal["bg"][1], np.float32)
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    img = (a * (1 - y) + b * y) * np.ones((1, W, 1), np.float32)
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))


def _to_px(p):
    x0, y0, x1, y1 = BOX
    return x0 + p[..., 0] * (x1 - x0), y1 - p[..., 1] * (y1 - y0)


def make(recipe):
    rc = recipe
    mode, pal = rc["mode"], PALETTES[rc["palette"]]

    def setup(rng):
        T = _TI or _ti()
        n_max = T["n_max"]
        pos = np.zeros((n_max, 2), np.float32)
        vel = np.zeros((n_max, 2), np.float32)
        mat = np.zeros(n_max, np.int32)
        solid = np.zeros((N_GRID, N_GRID), np.int32)
        col = np.zeros((n_max, 3), np.uint8)
        s = {"rng": rng, "t": 0.0, "sub": 0, "prog": 0.0, "full_t": None, "label": "", "n_act": 0, "ev": [],
             "carry": 0.0}
        if mode == "glass":
            gx0, gx1, gy0, gy1 = 0.30, 0.70, 0.06, 0.52            # glass ka andar (deewar 3 cell moti)
            solid[int(gx0 * N_GRID) - 3:int(gx0 * N_GRID), int(gy0 * N_GRID) - 3:int(gy1 * N_GRID)] = 1
            solid[int(gx1 * N_GRID):int(gx1 * N_GRID) + 3, int(gy0 * N_GRID) - 3:int(gy1 * N_GRID)] = 1
            solid[int(gx0 * N_GRID) - 3:int(gx1 * N_GRID) + 3, int(gy0 * N_GRID) - 3:int(gy0 * N_GRID)] = 1
            n = rc["n"]
            k = np.arange(n)
            batch = 80                                              # spout: har 200 substep pe 80 boondein
            pos[:n, 0] = 0.47 + rng.random(n) * 0.06
            pos[:n, 1] = 0.90 + rng.random(n) * 0.035
            vel[:n] = (0.0, -2.0)
            s.update(glass=(gx0, gx1, gy0, gy1), n=n, batch=batch, every=200,
                     cap=4 * (gx1 - gx0) * (gy1 - gy0) * N_GRID * N_GRID * 0.93)
            wc = np.array(pal["water"], np.float32)
            col[:n] = np.clip(wc * (0.85 + 0.3 * rng.random((n, 1))), 0, 255)
            s["spilled"] = 0
        elif mode == "jelly":
            for (cx, cy, hw) in [(0.25, 0.30, 0.05), (0.5, 0.22, 0.06), (0.75, 0.30, 0.05)]:   # 3 khoonte (pegs)
                i0, i1 = int((cx - hw) * N_GRID), int((cx + hw) * N_GRID)
                j1 = int(cy * N_GRID)
                for i in range(i0, i1):
                    hgt = j1 - int(abs(i - (i0 + i1) / 2) * 1.2)
                    solid[i, 0:max(0, hgt)] = 1
            n_cube, side = rc["n"], 0.11
            per = int((side * N_GRID * 2) ** 2)
            for c in range(n_cube):
                a, b = c * per, (c + 1) * per
                cx = 0.18 + rng.random() * 0.64
                pos[a:b, 0] = cx - side / 2 + rng.random(per) * side
                pos[a:b, 1] = 0.82 + rng.random(per) * side
                vel[a:b] = (float(rng.normal(0, 0.4)), -1.0)
                mat[a:b] = 1
                hue = L.hsv((c / n_cube * 0.85 + rng.random() * 0.1) % 1, 0.6, 1.0)
                col[a:b] = np.clip(np.array(hue, np.float32) * (0.8 + 0.25 * rng.random((per, 1))), 0, 255)
            s.update(n=n_cube * per, per=per, every=int(SPS * 2.0), cubes=n_cube, dropped=0)
        else:
            neck = 0.03                                             # gardan ki aadhi chaudai
            for j in range(N_GRID):
                y = j / N_GRID
                half = neck + abs(y - 0.5) * 0.75                   # X jaisi do kone wali ghadi
                for i in range(N_GRID):
                    xx = i / N_GRID
                    if abs(xx - 0.5) > half + 0.0 and abs(xx - 0.5) < half + 0.035 and 0.08 < y < 0.92:
                        solid[i, j] = 1
            solid[:, int(0.08 * N_GRID) - 2:int(0.08 * N_GRID)] = 1
            n = rc["n"]
            got = 0
            while got < n:                                           # upar wale kone mein ret bharo
                p = rng.random((4000, 2)) * [0.8, 0.3] + [0.1, 0.56]
                ok = np.abs(p[:, 0] - 0.5) < neck + (p[:, 1] - 0.5) * 0.75 - 0.012
                p = p[ok][: n - got]
                pos[got:got + len(p)] = p
                got += len(p)
            mat[:n] = 3
            sc = np.array(pal["sand"], np.float32)
            col[:n] = np.clip(sc * (0.75 + 0.35 * rng.random((n, 1))), 0, 255)
            s.update(n=n, neck_y=0.5)
        T["x"].from_numpy(pos)
        T["v"].from_numpy(vel)
        T["mat"].from_numpy(mat)
        T["solid"].from_numpy(solid)
        sf = solid.astype(np.float32)                              # normal = -grad(solid), sirf sateh wale cells pe
        gx = np.zeros_like(sf)
        gy = np.zeros_like(sf)
        gx[1:-1, :] = sf[2:, :] - sf[:-2, :]
        gy[:, 1:-1] = sf[:, 2:] - sf[:, :-2]
        nr = -np.stack([gx, gy], -1)
        ln = np.linalg.norm(nr, axis=-1, keepdims=True)
        nr = np.where(ln > 0, nr / np.maximum(ln, 1e-6), 0).astype(np.float32)
        T["nrm"].from_numpy(nr)
        T["C"].from_numpy(np.zeros((n_max, 2, 2), np.float32))
        T["F"].from_numpy(np.tile(np.eye(2, dtype=np.float32), (n_max, 1, 1)))
        T["Jp"].from_numpy(np.ones(n_max, np.float32))
        act = np.zeros(n_max, np.int32)
        if mode == "hourglass":
            act[:s["n"]] = 1
            s["n_act"] = s["n"]
        T["act"].from_numpy(act)
        T["grav"][None] = 50.0
        s["act"], s["col"] = act, col
        # static walls ki tasveer (ek baar)
        from PIL import Image
        bg = _bg(pal)
        wall = np.zeros((H, W), np.uint8)
        ii, jj = np.nonzero(solid)
        x0, y0, x1, y1 = BOX
        cw = (x1 - x0) / N_GRID
        for i, j in zip(ii, jj):
            px, py = int(x0 + i * cw), int(y1 - (j + 1) * cw)
            wall[py:py + int(cw) + 1, px:px + int(cw) + 1] = 255
        wl = Image.new("RGB", (W, H), pal["light"])
        bg.paste(wl, (0, 0), Image.fromarray((wall * 0.55).astype(np.uint8)))
        s["bg"] = bg
        s["pos"] = pos.copy()
        return s

    def step(s, dt, t):
        T = _TI
        s["t"] = t
        s["carry"] += dt * (SPS / 3 if mode == "hourglass" else SPS)     # ghadi: slow-mo
        k = int(s["carry"])
        s["carry"] -= k
        act_changed = False
        for _ in range(k):
            sub = s["sub"]
            if mode == "glass" and sub % s["every"] == 0 and s["n_act"] < s["n"] and s["full_t"] is None:
                a = s["n_act"]
                s["act"][a:a + s["batch"]] = 1
                s["n_act"] = min(s["n"], a + s["batch"])
                act_changed = True
            if mode == "jelly" and sub % s["every"] == int(SPS * 0.5) and s["dropped"] < s["cubes"]:
                a = s["dropped"] * s["per"]
                s["act"][a:a + s["per"]] = 1
                s["dropped"] += 1
                s["n_act"] = s["dropped"] * s["per"]
                act_changed = True
                s["ev"].append({"pitch": s["dropped"] / s["cubes"], "vol": 0.9, "kind": "hit"})
            if act_changed:
                T["act"].from_numpy(s["act"])
                act_changed = False
            T["substep"]()
            s["sub"] += 1
        if k:
            s["pos"] = T["x"].to_numpy()
        p = s["pos"][: s["n_act"]] if mode != "jelly" else s["pos"][: s["n_act"]]
        if mode == "glass":
            gx0, gx1, gy0, gy1 = s["glass"]
            inside = int(((p[:, 0] > gx0) & (p[:, 0] < gx1) & (p[:, 1] < gy1) & (p[:, 1] > gy0 - 0.01)).sum())
            spilled = int(((p[:, 0] < gx0 - 0.03) | (p[:, 0] > gx1 + 0.03)).sum())
            if inside // 120 > s.get("last_q", 0):
                s["last_q"] = inside // 120
                s["ev"].append({"pitch": min(1.0, inside / s["cap"]), "vol": 0.5, "kind": "hit"})
            s["prog"] = min(1.0, inside / s["cap"])
            s["label"] = f"{int(s['prog'] * 100)}% full"
            if s["full_t"] is None and (spilled > 60 or s["prog"] >= 0.995 or s["n_act"] >= s["n"] or t > 30):
                s["label"] = "OVERFLOW!" if spilled > 60 else "FULL!"
                s["act_stop"] = True
                L.finale(s, t, s["ev"])
        elif mode == "jelly":
            if s["n_act"]:
                spd = 0
                if t > 1 and int(t * 6) != s.get("tick6"):
                    s["tick6"] = int(t * 6)
                    vy = T["v"].to_numpy()[: s["n_act"], 1]
                    spd = float(np.abs(vy).mean())
                    if spd > 0.4:
                        s["ev"].append({"pitch": min(1.0, spd / 3), "vol": 0.35, "kind": "tick"})
            s["prog"] = s["dropped"] / s["cubes"]
            s["label"] = f"{s['dropped']} / {s['cubes']} cubes"
            if s["full_t"] is None and s["dropped"] >= s["cubes"] and t > s.get("last_drop_t", 0) + 2.5:
                top = float(p[:, 1].max()) if len(p) else 0
                s["label"] = f"Pile height: {int(top * 100)} cm"
                L.finale(s, t, s["ev"])
            if s["dropped"] < s["cubes"]:
                s["last_drop_t"] = t
        else:
            below = int((p[:, 1] < s["neck_y"]).sum())
            q = below // 140
            if q > s.get("last_q", 0):
                s["last_q"] = q
                s["ev"].append({"pitch": below / s["n"], "vol": 0.4, "kind": "hit"})
            s["prog"] = min(1.0, below / (0.97 * s["n"]))
            s["label"] = f"{below:,} / {s['n']:,} grains"
            if s["full_t"] is None and (s["prog"] >= 1.0 or t > 30):
                s["label"] = f"Time's up! ({t:.0f} s)"
                L.finale(s, t, s["ev"])
        ev, s["ev"] = s["ev"], []
        return ev

    def progress(s):
        return float(s["prog"])

    def draw(s, img, d, t, hud=True):
        img.paste(s["bg"])
        n = s["n_act"]
        if n:
            arr = np.asarray(img).copy()
            p = s["pos"][:n]
            act = (s["act"][:n] == 1) & np.isfinite(p).all(1)          # phati boond (NaN) mat banao
            px, py = _to_px(p[act])
            px = np.clip(px.astype(np.int32), 0, W - 3)
            py = np.clip(py.astype(np.int32), 0, H - 3)
            c = s["col"][:n][act]
            for ox in (0, 1, 2):
                for oy in (0, 1, 2):
                    if ox == 2 and oy == 2:
                        continue
                    arr[py + oy, px + ox] = c
            img.paste(_from(arr))
        if hud:
            hud_draw(s, d, t)

    def hud_draw(s, d, t):
        L.hud(d, s["prog"], pal["accent"], pal["light"], s["label"])

    def done(s, t):
        return L.is_done(s, t, 3.2)

    draw.hud = hud_draw
    return setup, step, draw, done, progress


def _from(arr):
    from PIL import Image
    return Image.fromarray(arr)


def code_for(recipe):
    import json
    rc = json.dumps(recipe, ensure_ascii=True)
    cta = {"glass": "Did it overflow? Comment your guess!", "jelly": "Which colour is on top? Comment!",
           "hourglass": "How many seconds did you guess? Comment!"}[recipe["mode"]]
    return (f"import json\nimport fluidkit as K\n\nRECIPE = json.loads({rc!r})\nTITLE = RECIPE['hook']\n"
            f"TRAILS = 0.0\nCTA = {cta!r}\nsetup, step, draw, done, progress = K.make(RECIPE)\n")
