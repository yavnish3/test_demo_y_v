"""Backup simulation concepts ke liye common tools: arena (gola/polygon), takkar, blast, background, HUD."""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 1920
CX, CY = 540.0, 1010.0
THEMES = [((255, 90, 160), (255, 210, 235)), ((60, 220, 255), (205, 245, 255)), ((255, 200, 60), (255, 242, 200)),
          ((120, 255, 120), (225, 255, 225)), ((180, 120, 255), (232, 218, 255)), ((255, 120, 60), (255, 222, 205)),
          ((255, 255, 255), (190, 210, 255)), ((0, 255, 170), (200, 255, 240))]


def hsv(h, sat=0.78, val=1.0):
    i = int(h * 6) % 6
    f = h * 6 - int(h * 6)
    p, q, t = val * (1 - sat), val * (1 - sat * f), val * (1 - sat * (1 - f))
    r, g, b = [(val, t, p), (q, val, p), (p, val, t), (p, q, val), (t, p, val), (val, p, q)][i]
    return int(r * 255), int(g * 255), int(b * 255)


def dark(c, k=0.6):
    return tuple(int(x * k) for x in c)


class Arena:
    def __init__(self, n=0, R=450.0, cx=CX, cy=CY):
        self.n, self.R, self.cx, self.cy = n, R, cx, cy
        self.rot0 = (-math.pi / 2 if n % 2 else math.pi / n) if n else 0.0
        if n:
            ang = self.rot0 + np.arange(n) * 2 * np.pi / n
            self.verts = [(cx + math.cos(a) * R, cy + math.sin(a) * R) for a in ang]
            mids = ang + np.pi / n
            self.nrm = np.stack([np.cos(mids), np.sin(mids)], 1)
            self.apo = R * math.cos(math.pi / n)
        self.inner = self.apo if n else R

    @property
    def area(self):
        return self.R ** 2 * (math.pi if self.n == 0 else self.n * math.sin(2 * math.pi / self.n) / 2)

    def wall_dist(self, th):
        if not self.n:
            return self.R
        rel = (th - self.rot0) % (2 * math.pi / self.n) - math.pi / self.n
        return self.apo / math.cos(rel)

    def collide(self, p, v, r, e=0.95):
        """Return: (hit mask, normal speeds)."""
        hit = np.zeros(len(p), bool)
        spd = np.zeros(len(p))
        c = np.array([self.cx, self.cy])
        if len(p) == 0:
            return hit, spd
        if not self.n:
            d = p - c
            dist = np.linalg.norm(d, axis=1) + 1e-9
            out = dist + r > self.R
            if out.any():
                nn = d[out] / dist[out, None]
                p[out] = c + nn * (self.R - r[out, None])
                vn = (v[out] * nn).sum(1)
                pos = np.maximum(vn, 0)
                v[out] -= ((1 + e) * pos)[:, None] * nn
                hit[out] = vn > 0
                spd[out] = pos
            return hit, spd
        rel = p - c
        for nn in self.nrm:
            pen = rel @ nn + r - self.apo
            m = pen > 0
            if m.any():
                p[m] -= pen[m, None] * nn
                rel[m] -= pen[m, None] * nn
                vn = v[m] @ nn
                pos = np.maximum(vn, 0)
                v[m] -= ((1 + e) * pos)[:, None] * nn
                hit[m] |= vn > 0
                spd[m] = np.maximum(spd[m], pos)
        return hit, spd

    def draw(self, d, col, w=6):
        if not self.n:
            d.ellipse([self.cx - self.R, self.cy - self.R, self.cx + self.R, self.cy + self.R], outline=col, width=w)
        else:
            d.line(self.verts + [self.verts[0]], fill=col, width=w, joint="curve")

    def random_point(self, rng, margin=40):
        """Arena ke ANDAR random point (polygon ke kone ke bahar nahi)."""
        for _ in range(200):
            x, y = rng.uniform(-1, 1, 2) * (self.R - margin)
            if self.n == 0:
                if x * x + y * y < (self.R - margin) ** 2:
                    return np.array([self.cx + x, self.cy + y])
            elif np.all(np.array([x, y]) @ self.nrm.T < self.apo - margin):
                return np.array([self.cx + x, self.cy + y])
        return np.array([self.cx, self.cy])


def collide_balls(p, v, r, e=0.9, push=0.7):
    n = len(r)
    if n < 2:
        return 0
    dif = p[:, None] - p[None]
    dd = np.sqrt((dif ** 2).sum(-1)) + 1e-9
    rr = r[:, None] + r[None]
    iu = np.triu_indices(n, 1)
    m = dd[iu] < rr[iu]
    if not m.any():
        return 0
    I, J = iu[0][m], iu[1][m]
    nrm = dif[I, J] / dd[I, J][:, None]
    ov = (rr[I, J] - dd[I, J])[:, None] * 0.5
    corr = np.zeros_like(p)
    np.add.at(corr, I, nrm * ov)
    np.add.at(corr, J, -nrm * ov)
    p += corr * push
    rel = ((v[I] - v[J]) * nrm).sum(1)
    a = rel < 0
    imp = np.zeros_like(v)
    jv = (-(1 + e) / 2 * rel[a])[:, None] * nrm[a]
    np.add.at(imp, I[a], jv)
    np.add.at(imp, J[a], -jv)
    v += imp
    return int(a.sum())


def speed_cap(v, m=700):
    sp = np.sqrt((v ** 2).sum(1))
    f = sp > m
    if f.any():
        v[f] *= (m / sp[f])[:, None]


def backgrounds(rng, arena, accent, stars=False):
    a = np.zeros((H, W, 3), np.uint8)
    yy = np.linspace(0, 1, H)[:, None]
    tint = np.array(accent) * 0.07
    a[..., 0] = (tint[0] + 8 + 16 * yy).astype(np.uint8)
    a[..., 1] = (tint[1] + 6 + 8 * yy).astype(np.uint8)
    a[..., 2] = (tint[2] + 18 + 28 * yy).astype(np.uint8)
    if stars:
        idx = rng.integers(0, W * H, 240)
        a.reshape(-1, 3)[idx] = 190
    plain = Image.fromarray(a)
    glow = Image.new("RGB", (W, H))
    if arena is not None:
        arena.draw(ImageDraw.Draw(glow), accent, 26)
    glow = glow.filter(ImageFilter.GaussianBlur(22))
    lit = Image.fromarray(np.clip(np.asarray(plain, np.int16) + np.asarray(glow, np.int16), 0, 255).astype(np.uint8))
    return lit, plain


def pick_theme(rng):
    return THEMES[int(rng.integers(len(THEMES)))]


def pick_arena(rng, allow=(0, 3, 4, 5, 6, 8)):
    n = int(rng.choice(list(allow)))
    return Arena(n, {3: 520.0, 4: 470.0}.get(n, 450.0))


def start_blast(s, pos, cols, sizes, rng, center=(CX, CY), power=(500, 1400)):
    pos = np.asarray(pos, float).reshape(-1, 2)
    rel = pos - center
    dist = np.linalg.norm(rel, axis=1) + 1e-6
    sp = rng.uniform(*power, len(pos))
    v = rel / dist[:, None] * sp[:, None] + np.array([0, -280.0])
    rnd = dist < 5
    if rnd.any():
        a = rng.uniform(0, 2 * np.pi, int(rnd.sum()))
        v[rnd] = np.stack([np.cos(a), np.sin(a)], 1) * sp[rnd, None]
    s["blast"] = {"p": pos, "v": v, "c": list(cols), "z": np.asarray(sizes, float), "flash": 1.0}


def step_blast(s, dt):
    b = s["blast"]
    b["v"][:, 1] += 800 * dt
    b["p"] += b["v"] * dt
    b["flash"] = max(0.0, b["flash"] - dt * 1.2)


def draw_blast(d, s, squares=False):
    b = s["blast"]
    for (x, y), c, z in zip(b["p"], b["c"], b["z"]):
        if squares:
            d.rectangle([x - z, y - z, x + z, y + z], fill=c)
        else:
            d.ellipse([x - z, y - z, x + z, y + z], fill=c)
    f = b["flash"]
    if f > 0.85:
        d.rectangle([0, 0, W, H], fill=(255, 250, 240))
    elif f > 0:
        for j in range(3):
            rr = 480 * (2 - f) + j * 40
            d.ellipse([CX - rr, CY - rr, CX + rr, CY + rr], outline=(255, 255, 255), width=max(2, int(12 * f)))


_FONTS = {}


def font(size):
    """Bold font (Linux: DejaVu, mac: Arial) — counters/labels bade aur saaf."""
    if size not in _FONTS:
        from PIL import ImageFont
        import glob
        import os
        f = None
        for pat in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/**/DejaVuSans-Bold.ttf",
                    "/System/Library/Fonts/Supplemental/Arial Bold.ttf"):
            hits = glob.glob(pat, recursive=True) if "*" in pat else ([pat] if os.path.exists(pat) else [])
            if hits:
                f = ImageFont.truetype(hits[0], size)
                break
        _FONTS[size] = f or ImageFont.load_default()
    return _FONTS[size]


def hud(d, pr, accent, light, label=None):
    pr = max(0.0, min(1.0, pr))
    d.rounded_rectangle([150, 372, 930, 428], 28, fill=(15, 15, 25), outline=light, width=4)
    if pr > 0.01:
        d.rounded_rectangle([158, 380, 158 + 764 * pr, 420], 22, fill=accent)
    d.text((CX, 400), f"{int(pr * 100)}%", font=font(34), fill=(255, 255, 255), anchor="mm",
           stroke_width=4, stroke_fill=(0, 0, 0))
    if label:
        d.text((CX, 478), label, font=font(50), fill=light, anchor="mm", stroke_width=5, stroke_fill=(0, 0, 0))


def finale(s, t, ev):
    s["full_t"] = t
    ev.append({"pitch": 0.0, "vol": 1.0, "kind": "finale"})


def is_done(s, t, extra=3.2):
    return s.get("full_t") is not None and t > s["full_t"] + extra
