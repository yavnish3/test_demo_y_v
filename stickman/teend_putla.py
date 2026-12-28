"""Cartoon models (LIST.csv, bina haddi) ko bulwana: chehre par khulne wala muh, palak, aur poore sharir ki harkat.

PUTLE = {naam: list ka naam, h unchai (billi ~.75), muh (x, y, chaudai), aankh [(x, y, aadha-chauda, aadha-uncha)], awaaz, caption ka rang}
x, y: model ki unchai = 1, zameen y=0, beech x=0 (saamne se dekhne par daayan +).  Naya jodna ho: chehra.py jaisi grid photo se naap lo.
"""
import math
from functools import lru_cache

import numpy as np

import teend as D
import teend_list as L

PUTLE = {
    "kisan": dict(palak=(238, 190, 162), m="cartoon-indian-farmer", h=1.15, muh=(-.012, .607, .075), aankh=[(-.085, .728, .034, .036), (.057, .728, .034, .036)], voice="old_m|Yash", hi=(255, 214, 120)),
    "chhotu": dict(m="cartoon-indian-boy-character", h=.95, muh=(.055, .655, .105), aankh=[(-.012, .755, .04, .042), (.13, .755, .04, .042)], voice="kid_m|Sanjay", hi=(255, 220, 60)),
    "munni": dict(m="cartoon-indian-girl-character", h=.95, muh=(0, .686, .095), aankh=[(-.072, .775, .038, .042), (.072, .775, .038, .042)], voice="kid_f|Sunita", hi=(255, 130, 200)),
    "chacha": dict(m="cartoon-indian-man-character", h=1.15, muh=(0, .684, .07), aankh=[(-.055, .803, .033, .034), (.052, .803, .033, .034)], voice="m|Suresh", hi=(255, 110, 120)),
    "chachi": dict(m="cartoon-woman-in-sari", h=1.1, muh=(0, .717, .066), aankh=[(-.066, .796, .036, .034), (.062, .796, .036, .034)], voice="f|Isha", hi=(255, 160, 70)),
    "dadaji": dict(palak=(246, 206, 188), m="cartoon-grandpa-character", h=1.05, muh=(0, .69, .06), aankh=[(-.062, .815, .024, .03), (.062, .815, .024, .03)], voice="old_m|Nikhil", hi=(255, 190, 130)),
    "daroga": dict(m="cartoon-police-officer", h=1.15, muh=(0, .713, .085), aankh=[(-.048, .79, .022, .026), (.05, .79, .022, .026)], voice="m|Aman", hi=(130, 180, 255)),
    "chor": dict(m="cartoon-thief-character", h=1.0, muh=(0, .617, .08), aankh=[(-.098, .703, .034, .036), (.098, .703, .034, .036)], voice="m|Varun", hi=(200, 200, 210)),
    "gaay": dict(m="cartoon-cow", h=.95, muh=(0, .528, .15), khul=.55, aankh=[(-.098, .765, .042, .05), (.11, .765, .042, .05)], voice="f|Radha", hi=(255, 170, 200)),
    "kutta": dict(m="cartoon-dog", h=.8, muh=(0, .535, .13), aankh=[(-.158, .685, .055, .06), (.16, .685, .055, .06)], voice="kid_m|Bhanu", hi=(240, 200, 140)),
    "sher": dict(m="cartoon-lion", h=.95, muh=(0, .535, .11), aankh=[(-.16, .612, .042, .046), (.16, .612, .042, .046)], voice="m|Suresh", hi=(255, 176, 70)),
    "haathi": dict(m="cartoon-elephant", h=1.05, muh=(-.008, .537, .085), khul=.6, aankh=[(-.138, .722, .036, .042), (.136, .722, .036, .042)], voice="old_m|Suresh", hi=(190, 210, 235)),
    "panda": dict(m="cartoon-panda", h=.85, muh=(0, .638, .085), aankh=[(-.13, .752, .042, .046), (.13, .752, .042, .046)], voice="kid_m|Karan", hi=(235, 235, 235)),
}
LEVELS = 9
DUR = {"idle": 1.0, "walk": .5, "run": .34, "jump": .7, "hit": .5, "death": 1.0, "sit": 1.0, "call": .8, "attack": .6, "sleep": 1.0, "eat": .5, "fly": .5}


def _lin(c):
    return tuple((x / 255) ** 2.2 for x in c) + (1.0,)


def _prim(pos, nrm, idx, col):
    n = len(pos)
    return dict(pos=np.asarray(pos, np.float32), nrm=np.asarray(nrm, np.float32), uv=np.zeros((n, 2), np.float32), jn=np.zeros((n, 4), np.float32), wt=np.tile(np.array([1, 0, 0, 0], np.float32), (n, 1)),
                idx=np.asarray(idx, np.int32), skin=False, node=0, tex=None, etex=None, col=col, emi=(0, 0, 0), near=False)


class Satah:
    """model ki saamne wali satah: (x, y) -> z, aur wahan ka rang"""

    def __init__(self, tris, uvs, texs, x0, x1, y0, y1, n=72):
        self.b, self.n = (x0, x1, y0, y1), n
        Z = np.full((n, n), -9.0)
        C = np.zeros((n, n, 3))
        gx, gy = np.linspace(x0, x1, n), np.linspace(y0, y1, n)
        keep = (tris[:, :, 0].max(1) >= x0) & (tris[:, :, 0].min(1) <= x1) & (tris[:, :, 1].max(1) >= y0) & (tris[:, :, 1].min(1) <= y1)
        for k in np.flatnonzero(keep):
            a, b, c = tris[k]
            i0, i1 = np.searchsorted(gx, min(a[0], b[0], c[0])), np.searchsorted(gx, max(a[0], b[0], c[0]), "right")
            j0, j1 = np.searchsorted(gy, min(a[1], b[1], c[1])), np.searchsorted(gy, max(a[1], b[1], c[1]), "right")
            d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if i1 <= i0 or j1 <= j0 or abs(d) < 1e-12:
                continue
            X, Y = np.meshgrid(gx[i0:i1], gy[j0:j1])
            u = ((b[1] - c[1]) * (X - c[0]) + (c[0] - b[0]) * (Y - c[1])) / d
            v = ((c[1] - a[1]) * (X - c[0]) + (a[0] - c[0]) * (Y - c[1])) / d
            w = 1 - u - v
            z = u * a[2] + v * b[2] + w * c[2]
            m = (u >= -1e-6) & (v >= -1e-6) & (w >= -1e-6) & (z > Z[j0:j1, i0:i1])
            if m.any():
                Z[j0:j1, i0:i1][m] = z[m]
                t = texs[k]
                if t is not None:
                    q = u[..., None] * uvs[k][0] + v[..., None] * uvs[k][1] + w[..., None] * uvs[k][2]
                    px = t[(np.clip(q[..., 1] % 1, 0, .9999) * t.shape[0]).astype(int), (np.clip(q[..., 0] % 1, 0, .9999) * t.shape[1]).astype(int)]
                    C[j0:j1, i0:i1][m] = px[m]
        self.Z, self.C = Z, C

    def z(self, x, y):
        x0, x1, y0, y1 = self.b
        fx, fy = np.clip((x - x0) / (x1 - x0) * (self.n - 1), 0, self.n - 1.001), np.clip((y - y0) / (y1 - y0) * (self.n - 1), 0, self.n - 1.001)
        i, j = fx.astype(int), fy.astype(int)
        u, v = fx - i, fy - j
        Z = self.Z
        return (Z[j, i] * (1 - u) + Z[j, i + 1] * u) * (1 - v) + (Z[j + 1, i] * (1 - u) + Z[j + 1, i + 1] * u) * v

    def rang(self, x, y):
        x0, x1, y0, y1 = self.b
        i, j = int((x - x0) / (x1 - x0) * (self.n - 1)), int((y - y0) / (y1 - y0) * (self.n - 1))
        return np.median(self.C[max(0, j - 1):j + 2, max(0, i - 1):i + 2].reshape(-1, 3), 0)


def _smooth(Z, k):
    """muh/palak chehre par saaf baithe: chhoti dhaariyan mitao (mooch, naak ke kinare)"""
    for _ in range(k):
        P = np.pad(Z, 1, mode="edge")
        Z = np.maximum(Z, (P[:-2, 1:-1] + P[2:, 1:-1] + P[1:-1, :-2] + P[1:-1, 2:]) / 4)
    return Z


def _patch(sat, X, Y, off, col, mid=None):
    """bahar ki rekha (X, Y) -> satah se chipki parat"""
    R = np.array([0, .35, .7, 1.0])
    cx, cy = mid or (X.mean(), Y.mean())
    P, I, n = [], [], len(X)
    for r in R:
        x, y = cx + (X - cx) * r, cy + (Y - cy) * r
        P.append(np.c_[x, y, sat.z(x, y) + off * (1 - .55 * r ** 4)])
    for a in range(len(R) - 1):
        for i in range(n):
            j = (i + 1) % n
            p, q = a * n, (a + 1) * n
            I += [p + i, q + i, q + j, p + i, q + j, p + j]
    P = np.concatenate(P)
    return _prim(P, np.tile([0, .15, .99], (len(P), 1)), I, col)


@lru_cache(maxsize=None)
def putla(w):
    """(model ka naam, M0: h=1 par tika, muh[level], palak prims)"""
    ro = PUTLE[w]
    nm = L.lao(ro["m"])
    m = D.model(nm)
    lo, hi, _ = L.naap(nm)
    s = 1 / (hi[1] - lo[1])
    ce = np.array([(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2])
    T, UV, TX = [], [], []
    for p in m.prims:
        i = p["idx"].reshape(-1, 3)
        T.append(((p["pos"] - ce) * s)[i])
        UV.append(p["uv"][i])
        TX += [np.asarray(p["tex"])[:, :, :3] if p["tex"] is not None else None] * len(i)
    T, UV = np.concatenate(T), np.concatenate(UV)
    mx, my, mw = ro["muh"]
    sat = Satah(T, UV, TX, mx - mw, mx + mw, my - mw * 1.5, my + mw * .8)
    sat.Z = _smooth(sat.Z, 14)
    muh = []
    th = np.linspace(0, 2 * math.pi, 36, endpoint=False)
    for k in range(LEVELS):
        o = k / (LEVELS - 1)
        if k == 0:
            muh.append([])
            continue
        hw, up, dn = mw * (.52 - .10 * o), mw * (.10 + .08 * o), mw * (.10 + .74 * o * ro.get("khul", 1))
        c, q = np.cos(th), np.sin(th)
        X, Y = mx + hw * np.sign(c) * np.abs(c) ** .85, my + np.where(q > 0, up * q, dn * q)
        e = mw * .055
        pr = [_patch(sat, mx + (X - mx) * (1 + e / hw), my + (Y - my) + np.sign(q) * e * np.abs(q), mw * .05, _lin((150, 52, 50))),       # hont
              _patch(sat, X, Y, mw * .075, _lin((62, 14, 22)))]                                                                        # andar
        if o > .3:
            tw, ty, tr = hw * .66, my - dn * .74, dn * .30                                                                             # jeebh
            pr.append(_patch(sat, mx + tw * c, np.maximum(ty + tr * q * 1.1, my - dn * np.sqrt(np.clip(1 - (tw * c / hw) ** 2, 0, 1)) * .95), mw * .095, _lin((232, 96, 104))))
        if o > .2:
            tx = mx + hw * .74 * c                                                                                                     # oopar ke daant
            top = my + up * np.sqrt(np.clip(1 - ((tx - mx) / hw) ** 2, 0, 1)) * .9
            pr.append(_patch(sat, tx, np.where(q > 0, top, top - mw * .15), mw * .10, _lin((250, 248, 240))))
        muh.append(pr)
    palak = []
    for x, y, rx, ry in ro.get("aankh", []):
        se = Satah(T, UV, TX, x - rx * 1.6, x + rx * 1.6, y - ry * 1.9, y + ry * 2.2, 48)
        col = ro.get("palak") or se.rang(x, y - ry * 1.55)
        se.Z = _smooth(se.Z, 10)
        c, q = np.cos(th), np.sin(th)
        palak.append(_patch(se, x + rx * 1.12 * c, y + ry * 1.12 * q, .006, _lin(col)))
        lx = np.r_[np.linspace(-1, 1, 18), np.linspace(1, -1, 18)]                                                                    # band aankh ki lakeer
        ly = -.32 * (1 - lx ** 2) - .12
        palak.append(_patch(se, x + rx * .95 * lx, y + ry * (ly + np.r_[np.full(18, .07), np.full(18, -.07)]), .009, _lin((60, 34, 28))))
    return nm, D.trs((0, 0, 0), (0, 0, 0, 1), (s, s, s)) @ D.trs(-ce), muh, palak


def harkat(clip, t, amp, bol, ph):
    """(y, aage jhukna, daayan-baayan jhukna, khinchav, ghoomna)"""
    y = pitch = roll = yaw = 0.0
    sq = 1 + .012 * math.sin(t * 2.3 + ph)
    if clip in ("walk", "run", "fly"):
        f = 2.1 if clip == "walk" else 3.3
        a = t * f * math.pi
        y, roll, pitch = abs(math.sin(a)) * (.055 if clip == "walk" else .10), 7 * math.sin(a), 5 if clip == "walk" else 13
        sq = 1 + .05 * math.sin(2 * a)
    elif clip == "jump":
        u = min(1, t / DUR["jump"])
        y, sq = .34 * 4 * u * (1 - u), 1 + .12 * math.sin(u * math.pi * 2)
    elif clip == "hit":
        k = max(0, 1 - t / .5)
        roll, y = 16 * math.sin(t * 34) * k, .05 * k
    elif clip == "death":
        u = min(1, t / .45)
        pitch = -86 * u * u
        y = .10 * u
    elif clip in ("call", "attack"):
        pitch = 10 * math.sin(min(1, t / .6) * math.pi)
    elif clip == "eat":
        pitch = 9 * abs(math.sin(t * 5))
    if bol and clip not in ("death",):
        roll += math.sin(t * 5.2 + ph) * 2.6 * (.4 + amp)
        pitch += math.sin(t * 7.1 + ph) * 1.6 + 2.5 * amp
        yaw += math.sin(t * 2.2 + ph) * 5
        y += .012 * amp
    return y, pitch, roll, sq + .035 * amp, yaw


def cheezein(w, x, y, z, yaw, clip, ct, t, amp, bol, extra=1.0):
    """teend.Stage.frame() ke liye items + sir ki jagah"""
    ro = PUTLE[w]
    nm, M0, muh, palak = putla(w)
    ph = sum(map(ord, w)) * .7
    dy, pi, ro_, sq, yw = harkat(clip, ct, amp, bol, ph)
    sq *= extra
    h = ro["h"]
    M = D.place(x, y + dy * h, z, yaw + yw, 1.0, pi, ro_) @ D.trs((0, 0, 0), (0, 0, 0, 1), (h / math.sqrt(sq), h * sq, h / math.sqrt(sq)))
    it = [dict(m=D.model(nm), key=nm, M=M @ M0)]
    k = int(round(min(1, amp) * (LEVELS - 1)))
    if muh[k]:
        it.append(dict(m=muh[k], key=("muh", w, k), M=M, shadow=False, flat=.55))
    bl = (t + ph * .37) % 3.3
    if palak and (clip in ("sleep", "death") or bl < .13):
        it.append(dict(m=palak, key=("palak", w), M=M, shadow=False))
    return it, (M @ np.array([0, .88, 0, 1]))[:3]
