"""Example concept: ek talwar arena (gola / dabba / hexagon / triangle...) ke andar ghoomti hai. Jo gend talwar se
deewar pe kuchli jaati hai wo do mein toot jaati hai... arena bharte hi BLAST. (AI ke liye contract ka namoona +
backup; har run mein arena ka aakaar, rang aur gendon ka shape alag.)"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

TITLE = "Every ball the sword crushes splits... until it BLASTS"
W, H = 1080, 1920
CX, CY = 540.0, 1010.0
THEMES = [((255, 90, 160), (255, 200, 230)), ((60, 220, 255), (200, 245, 255)), ((255, 200, 60), (255, 240, 200)),
          ((120, 255, 120), (220, 255, 220)), ((180, 120, 255), (230, 215, 255)), ((255, 120, 60), (255, 220, 200))]
SHAPES = {"circle": 0, "triangle": 3, "square": 4, "pentagon": 5, "hexagon": 6, "octagon": 8}


def setup(rng):
    shape = list(SHAPES)[int(rng.integers(len(SHAPES)))]
    n = SHAPES[shape]
    R = 440.0 if n == 0 else {3: 520.0, 4: 470.0}.get(n, 450.0)
    rot = -math.pi / 2 if n % 2 else math.pi / n
    accent, light = THEMES[int(rng.integers(len(THEMES)))]
    s = {"rng": rng, "shape": shape, "n": n, "R": R, "rot0": rot, "accent": accent, "light": light,
         "square_balls": bool(rng.random() < 0.35), "blast": False, "shards": None, "ang": 0.0, "sp": 0.9,
         "r": np.array([52.0]), "p": np.array([[CX, CY - 150.0]]), "v": np.array([[200.0, 0.0]]),
         "hue": np.array([rng.random()]), "full_t": None, "flash": 0.0}
    if n:                                          # polygon: kinare (outward normal, apothem)
        ang = rot + np.arange(n) * 2 * np.pi / n
        s["verts"] = np.stack([CX + np.cos(ang) * R, CY + np.sin(ang) * R], 1)
        mids = ang + np.pi / n
        s["nrm"] = np.stack([np.cos(mids), np.sin(mids)], 1)
        s["apo"] = R * math.cos(math.pi / n)
    a = np.zeros((H, W, 3), np.uint8)
    yy = np.linspace(0, 1, H)[:, None]
    base = np.array(accent) * 0.08
    a[..., 0] = (base[0] + 10 + 18 * yy).astype(np.uint8)
    a[..., 1] = (base[1] + 8 + 6 * yy).astype(np.uint8)
    a[..., 2] = (base[2] + 22 + 30 * yy).astype(np.uint8)
    bg = Image.fromarray(a)
    s["bg_plain"] = bg.copy()
    glow = Image.new("RGB", (W, H))
    outline(ImageDraw.Draw(glow), s, accent, 26)
    glow = glow.filter(ImageFilter.GaussianBlur(22))
    s["bg"] = Image.fromarray(np.clip(np.asarray(bg, np.int16) + np.asarray(glow, np.int16), 0, 255).astype(np.uint8))
    return s


def outline(d, s, col, width):
    if s["n"] == 0:
        R = s["R"]
        d.ellipse([CX - R, CY - R, CX + R, CY + R], outline=col, width=width)
    else:
        pts = [tuple(v) for v in s["verts"]]
        d.line(pts + [pts[0]], fill=col, width=width, joint="curve")


def wall_dist(s, theta):
    """Centre se is disha mein deewar kitni door."""
    if s["n"] == 0:
        return s["R"]
    n = s["n"]
    rel = (theta - s["rot0"]) % (2 * math.pi / n) - math.pi / n
    return s["apo"] / math.cos(rel)


def hsv(h, sat=0.75, val=1.0):
    i = int(h * 6) % 6
    f = h * 6 - int(h * 6)
    p, q, t = val * (1 - sat), val * (1 - sat * f), val * (1 - sat * (1 - f))
    r, g, b = [(val, t, p), (q, val, p), (p, val, t), (p, q, val), (t, p, val), (val, p, q)][i]
    return int(r * 255), int(g * 255), int(b * 255)


def collide_walls(s, p, v, r):
    if s["n"] == 0:
        d = p - [CX, CY]
        dist = np.linalg.norm(d, axis=1) + 1e-9
        out = dist + r > s["R"]
        if out.any():
            nn = d[out] / dist[out, None]
            p[out] = [CX, CY] + nn * (s["R"] - r[out, None])
            vn = (v[out] * nn).sum(1)
            v[out] -= (1.85 * np.maximum(vn, 0))[:, None] * nn
        return
    rel = p - [CX, CY]
    for nn in s["nrm"]:
        pen = rel @ nn + r - s["apo"]
        m = pen > 0
        if m.any():
            p[m] -= pen[m, None] * nn
            rel[m] -= pen[m, None] * nn
            vn = v[m] @ nn
            v[m] -= (1.85 * np.maximum(vn, 0))[:, None] * nn


def step(s, dt, t):
    ev = []
    p, v, r = s["p"], s["v"], s["r"]
    if s["blast"]:
        v[:, 1] += 900 * dt
        p += v * dt
        sh = s["shards"]
        sh["off"] += sh["vel"] * dt
        sh["vel"] *= 0.985
        sh["vel"][:, 1] += 500 * dt
        sh["rot"] += sh["spin"] * dt
        s["flash"] = max(0.0, s["flash"] - dt * 1.2)
        return ev
    s["sp"] = min(2.1, 0.9 + t * 0.035)                     # dheere-dheere tez (dikhe)
    s["ang"] += s["sp"] * dt
    v[:, 1] += 260 * dt
    p += v * dt
    collide_walls(s, p, v, r)
    sx, sy = math.cos(s["ang"]), math.sin(s["ang"])
    wd = wall_dist(s, s["ang"])
    rel = p - [CX, CY]
    along = rel[:, 0] * sx + rel[:, 1] * sy
    perp = np.abs(-rel[:, 0] * sy + rel[:, 1] * sx)
    hitmask = (perp < r + 10) & (along > 0)
    crushed = hitmask & (along + r > wd - 8)
    if hitmask.any():
        v[hitmask] += np.array([-sy, sx]) * 240
    idx = np.nonzero(crushed)[0]
    if len(idx) and len(r) < 560:
        i = int(idx[0])
        nr = max(12.0, r[i] / math.sqrt(2) * 1.18)
        off = np.array([sy, -sx]) * nr
        newp = np.array([p[i] - off * 1.05, p[i] + off * 1.05])
        newv = np.array([v[i] + off * 5, v[i] - off * 5])
        s["p"] = np.vstack([np.delete(p, i, 0), newp])
        s["v"] = np.vstack([np.delete(v, i, 0), newv])
        s["r"] = np.concatenate([np.delete(r, i), [nr, nr]])
        h = s["hue"][i]
        s["hue"] = np.concatenate([np.delete(s["hue"], i), [(h + 0.06) % 1, (h - 0.06) % 1]])
        ev.append({"pitch": min(1.0, 1.25 - nr / 52), "vol": 0.7, "kind": "split"})
        p, v, r = s["p"], s["v"], s["r"]
    n = len(r)
    if n > 1:
        dif = p[:, None] - p[None]
        dd = np.sqrt((dif ** 2).sum(-1)) + 1e-9
        rr = r[:, None] + r[None]
        iu = np.triu_indices(n, 1)
        m = dd[iu] < rr[iu]
        if m.any():
            I, J = iu[0][m], iu[1][m]
            nrm = dif[I, J] / dd[I, J][:, None]
            ov = (rr[I, J] - dd[I, J])[:, None] * 0.5
            corr = np.zeros_like(p)
            np.add.at(corr, I, nrm * ov)
            np.add.at(corr, J, -nrm * ov)
            p += corr * 0.7
            relv = ((v[I] - v[J]) * nrm).sum(1)
            a = relv < 0
            imp = np.zeros_like(v)
            jv = (-0.9 * relv[a])[:, None] * nrm[a]
            np.add.at(imp, I[a], jv)
            np.add.at(imp, J[a], -jv)
            v += imp
    sp = np.sqrt((v ** 2).sum(1))
    fast = sp > 700                                           # speed limit: aankh se dikhe
    if fast.any():
        v[fast] *= (700 / sp[fast])[:, None]
    v *= 0.999
    if s["full_t"] is None and (progress(s) >= 1.0 or t > 38):      # 38s tak na bhare toh bhi blast
        s["full_t"] = t
        s["flash"] = 1.0
        s["blast"] = True
        rng = s["rng"]
        rel = p - [CX, CY]
        dist = np.linalg.norm(rel, axis=1) + 1e-9
        v[:] = rel / dist[:, None] * rng.uniform(600, 1300, (len(r), 1)) + [0, -300]
        k = 24
        th = np.arange(k) * 2 * np.pi / k
        s["shards"] = {"th": th, "off": np.zeros((k, 2)),
                       "vel": np.stack([np.cos(th + np.pi / k), np.sin(th + np.pi / k)], 1) * rng.uniform(450, 950, (k, 1)),
                       "rot": np.zeros(k), "spin": rng.uniform(-5, 5, k)}
        ev.append({"pitch": 0.0, "vol": 1.0, "kind": "finale"})
    return ev


def progress(s):
    area = s["R"] ** 2 * (math.pi if s["n"] == 0 else s["n"] * math.sin(2 * math.pi / s["n"]) / 2)
    return min(1.0, float((np.pi * s["r"] ** 2).sum()) / (0.30 * area))


def draw(s, img, d, t):
    img.paste(s["bg_plain"] if s["blast"] else s["bg"])
    accent, light = s["accent"], s["light"]
    if s["blast"]:
        sh = s["shards"]
        k = len(sh["th"])
        for th, off, rot in zip(sh["th"], sh["off"], sh["rot"]):
            pts = []
            for a in np.linspace(th, th + 2 * np.pi / k, 4):
                for rr_ in (-10, 10):
                    wd = wall_dist(s, a) + rr_
                    pts.append((CX + math.cos(a) * wd, CY + math.sin(a) * wd))
            pts = pts[0::2] + pts[1::2][::-1]
            cx_, cy_ = np.mean(pts, 0)
            cr, sr = math.cos(rot * 0.3), math.sin(rot * 0.3)
            pts = [(cx_ + (x - cx_) * cr - (y - cy_) * sr + off[0], cy_ + (x - cx_) * sr + (y - cy_) * cr + off[1]) for x, y in pts]
            d.polygon(pts, fill=light, outline=accent)
    else:
        outline(d, s, light, 6)
    for (x, y), rr, h in zip(s["p"], s["r"], s["hue"]):
        c = hsv(h)
        oc = tuple(int(k_ * 0.6) for k_ in c)
        if s["square_balls"]:
            d.rounded_rectangle([x - rr, y - rr, x + rr, y + rr], radius=rr * 0.35, fill=c, outline=oc, width=3)
        else:
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=c, outline=oc, width=3)
    if not s["blast"]:
        sx, sy = math.cos(s["ang"]), math.sin(s["ang"])
        wd = wall_dist(s, s["ang"])
        tip = (CX + sx * (wd - 4), CY + sy * (wd - 4))
        base = (CX + sx * 60, CY + sy * 60)
        px, py = -sy * 16, sx * 16
        d.polygon([(base[0] + px, base[1] + py), tip, (base[0] - px, base[1] - py)], fill=(230, 238, 248),
                  outline=(120, 130, 150))
        d.line([(CX - px * 2.5, CY - py * 2.5), (CX + px * 2.5, CY + py * 2.5)], fill=(200, 160, 60), width=14)
        d.ellipse([CX - 16, CY - 16, CX + 16, CY + 16], fill=(200, 160, 60))
    pr = progress(s)
    d.rounded_rectangle([190, 380, 890, 420], 20, outline=light, width=4)
    d.rounded_rectangle([196, 386, 196 + 688 * pr, 414], 16, fill=accent)
    if s["flash"] > 0.85:
        d.rectangle([0, 0, W, H], fill=(255, 245, 230))
    if s["flash"] > 0:
        f = s["flash"]
        for j in range(3):
            rr_ = 450 * (2 - f) + j * 40
            d.ellipse([CX - rr_, CY - rr_, CX + rr_, CY + rr_], outline=(255, 255, 255), width=max(2, int(12 * f)))


def done(s, t):
    return s["full_t"] is not None and t > s["full_t"] + 3.5
