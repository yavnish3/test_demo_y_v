"""Example concept: ek talwar gole ke andar ghoomti hai. Jo gend talwar se deewar pe kuchli jaati hai,
wo do mein toot jaati hai... jab tak jagah khatam na ho jaye. (AI ke liye contract ka namoona)"""
import math

import numpy as np
from PIL import Image, ImageFilter

TITLE = "The sword splits every ball it crushes"
W, H = 1080, 1920
CX, CY, R = 540.0, 1000.0, 430.0


def setup(rng):
    s = {"rng": rng, "ang": 0.0, "sp": 1.6, "r": np.array([46.0]), "p": np.array([[CX, CY - 200.0]]),
         "v": np.array([[260.0, 0.0]]), "hue": np.array([rng.random()]), "full_t": None, "flash": 0.0}
    bg = Image.new("RGB", (W, H))
    a = np.zeros((H, W, 3), np.uint8)
    yy = np.linspace(0, 1, H)[:, None]
    a[..., 0] = (14 + 20 * yy).astype(np.uint8)
    a[..., 1] = (8 + 6 * yy).astype(np.uint8)
    a[..., 2] = (26 + 34 * yy).astype(np.uint8)
    bg = Image.fromarray(a)
    glow = Image.new("RGB", (W, H))
    from PIL import ImageDraw
    ImageDraw.Draw(glow).ellipse([CX - R - 12, CY - R - 12, CX + R + 12, CY + R + 12], outline=(255, 90, 160), width=24)
    glow = glow.filter(ImageFilter.GaussianBlur(22))
    s["bg"] = Image.fromarray(np.clip(np.asarray(bg, np.int16) + np.asarray(glow, np.int16), 0, 255).astype(np.uint8))
    return s


def hsv(h, sat=0.75, val=1.0):
    i = int(h * 6) % 6
    f = h * 6 - int(h * 6)
    p, q, t = val * (1 - sat), val * (1 - sat * f), val * (1 - sat * (1 - f))
    r, g, b = [(val, t, p), (q, val, p), (p, val, t), (p, q, val), (t, p, val), (val, p, q)][i]
    return int(r * 255), int(g * 255), int(b * 255)


def step(s, dt, t):
    ev = []
    s["ang"] += s["sp"] * dt
    s["sp"] = min(4.0, 1.6 + t * 0.06)
    p, v, r = s["p"], s["v"], s["r"]
    v[:, 1] += 300 * dt
    p += v * dt
    d = p - [CX, CY]
    dist = np.linalg.norm(d, axis=1) + 1e-9
    out = dist + r > R
    if out.any():
        n = d[out] / dist[out, None]
        p[out] = [CX, CY] + n * (R - r[out, None])
        vn = (v[out] * n).sum(1)
        v[out] -= (1.9 * np.maximum(vn, 0))[:, None] * n
    # talwar: centre se deewar tak line; jo gend line ko chhoo ke deewar ke paas ho -> split
    sx, sy = math.cos(s["ang"]), math.sin(s["ang"])
    rel = p - [CX, CY]
    along = rel[:, 0] * sx + rel[:, 1] * sy
    perp = np.abs(-rel[:, 0] * sy + rel[:, 1] * sx)
    hitmask = (perp < r + 8) & (along > 0)
    crushed = hitmask & (along + r > R - 6) & (r > 9)
    if hitmask.any():
        tang = np.array([-sy, sx])
        v[hitmask] += tang * 420
    idx = np.nonzero(crushed)[0]
    area = float((np.pi * r * r).sum())
    if len(idx) and area < 0.45 * np.pi * R * R and len(r) < 700:
        i = int(idx[0])
        nr = r[i] / math.sqrt(2) * 1.22
        off = np.array([sy, -sx]) * nr
        newp = np.array([p[i] - off * 1.05, p[i] + off * 1.05])
        newv = np.array([v[i] + off * 6, v[i] - off * 6])
        s["p"] = np.vstack([np.delete(p, i, 0), newp])
        s["v"] = np.vstack([np.delete(v, i, 0), newv])
        s["r"] = np.concatenate([np.delete(r, i), [nr, nr]])
        h = s["hue"][i]
        s["hue"] = np.concatenate([np.delete(s["hue"], i), [(h + 0.07) % 1, (h - 0.07) % 1]])
        ev.append({"pitch": min(1.0, 1.2 - nr / 46), "vol": 0.7, "kind": "split"})
        p, v, r = s["p"], s["v"], s["r"]
    # gend-gend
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
    v *= 0.999
    if s["full_t"] is None and progress(s) >= 1.0:
        s["full_t"] = t
        s["flash"] = 1.0
        ev.append({"pitch": 0.0, "vol": 1.0, "kind": "finale"})
    s["flash"] = max(0.0, s["flash"] - dt * 1.5)
    return ev


def progress(s):
    return min(1.0, float((np.pi * s["r"] ** 2).sum()) / (0.30 * np.pi * R * R))


def draw(s, img, d, t):
    img.paste(s["bg"])
    d.ellipse([CX - R, CY - R, CX + R, CY + R], outline=(255, 200, 230), width=6)
    for (x, y), rr, h in zip(s["p"], s["r"], s["hue"]):
        c = hsv(h)
        d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=c, outline=tuple(int(k * 0.6) for k in c), width=3)
    sx, sy = math.cos(s["ang"]), math.sin(s["ang"])
    tip = (CX + sx * (R - 4), CY + sy * (R - 4))
    base = (CX + sx * 60, CY + sy * 60)
    px, py = -sy * 14, sx * 14
    d.polygon([(base[0] + px, base[1] + py), (tip[0], tip[1]), (base[0] - px, base[1] - py)], fill=(225, 235, 245),
              outline=(120, 130, 150))
    d.line([(CX - px * 2.5, CY - py * 2.5), (CX + px * 2.5, CY + py * 2.5)], fill=(200, 160, 60), width=14)
    d.ellipse([CX - 16, CY - 16, CX + 16, CY + 16], fill=(200, 160, 60))
    pr = progress(s)
    d.rounded_rectangle([190, 380, 890, 420], 20, outline=(255, 200, 230), width=4)
    d.rounded_rectangle([196, 386, 196 + 688 * pr, 414], 16, fill=(255, 90, 160))
    if s["flash"] > 0:
        a = int(200 * s["flash"])
        d.ellipse([CX - R * (2 - s["flash"]), CY - R * (2 - s["flash"]), CX + R * (2 - s["flash"]), CY + R * (2 - s["flash"])],
                  outline=(255, 255, 255), width=max(2, a // 20))


def done(s, t):
    return s["full_t"] is not None and t > s["full_t"] + 3.5
