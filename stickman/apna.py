"""Documentary ki apni drawing (koi emoji ya photo nahi): har cheez code se bani, submarine/drill wale andaaz mein.
art(c, t, naam, x, y, size, ...) — naam ART mein; by/anchor fmtkit.icon jaise."""
import math
import os
import random
import sys

import skia

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fmtkit as K                                   # noqa: E402
from docu import glow                              # noqa: E402
from fmtkit import clamp, fill, lerp, stroke         # noqa: E402

ART = {}
BASE = dict.fromkeys(("bhediya", "lomdi", "hiran", "suar", "ghoda"), 212) | dict.fromkeys(("gauraiya", "kabootar"), 198)   # pair kahan tikte hain
WHT = (255, 255, 255)
Z = (0, 0, 0)


def lin(p, q, *cols):
    return skia.GradientShader.MakeLinear([skia.Point(*p), skia.Point(*q)], [K.col(x) for x in cols])


def grad(p, q, *cols, a=1.0):
    return fill(Z, a, shader=lin(p, q, *cols))


def ball(cx, cy, r, *cols):
    n = len(cols) - 1
    return fill(Z, shader=K.rgrad(cx, cy, r, [(i / n, k) for i, k in enumerate(cols)]))


def reg(name, w, h):
    def d(f):
        ART[name] = (w, h, f)
        return f
    return d


def art(c, t, name, cx, cy, size, a=1.0, rot=0, flip=False, anchor="m", by="max"):
    w, h, f = ART[name]
    k = size / (h if by == "h" else max(w, h))
    if a <= .004 or k <= 0:
        return
    c.save()
    c.translate(cx, cy)
    if rot:
        c.rotate(rot)
    c.scale(-k if flip else k, k)
    if anchor == "b":
        c.translate(0, -BASE.get(name, h / 2))
    if a < .996:
        c.saveLayerAlpha(None, int(255 * clamp(a)))
        f(c, t)
        c.restore()
    else:
        f(c, t)
    c.restore()


# ───────────── auzaar
def spline(P, closed=False, n=10):
    """points se guzarti chikni line (Catmull-Rom)"""
    m, out = len(P), []
    for i in range(m if closed else m - 1):
        g = (lambda j: P[j % m]) if closed else (lambda j: P[min(max(j, 0), m - 1)])
        a, b, d, e = g(i - 1), g(i), g(i + 1), g(i + 2)
        for s in range(n):
            q = s / n
            out.append(tuple(.5 * (2 * b[k] + (d[k] - a[k]) * q + (2 * a[k] - 5 * b[k] + 4 * d[k] - e[k]) * q * q + (3 * b[k] - a[k] - 3 * d[k] + e[k]) * q ** 3) for k in range(len(b))))
    if not closed:
        out.append(tuple(P[-1]))
    return out


def blob(*P):
    return K.poly(spline(P, True))


def line(*P):
    return K.poly(spline(P), False)


def tube(*P):
    """(x, y, aadhi motaai) ke points se mota-patla ang"""
    S = spline(P, n=12)
    L, R = [], []
    for i, (x, y, w) in enumerate(S):
        (x0, y0, _), (x1, y1, _) = S[max(i - 1, 0)], S[min(i + 1, len(S) - 1)]
        d = math.hypot(x1 - x0, y1 - y0) or 1
        nx, ny = -(y1 - y0) / d, (x1 - x0) / d
        w = max(w, .5)
        L.append((x + nx * w, y + ny * w))
        R.append((x - nx * w, y - ny * w))
    ends = []
    for x, y, w in (S[0], S[-1]):
        q = skia.PathBuilder()
        q.addCircle(x, y, max(w, .5))
        ends.append(q.detach())
    return join(K.poly(L + R[::-1]), *ends)


def join(*ps):
    out = ps[0]
    for p in ps[1:]:
        out = skia.Op(out, p, skia.PathOp.kUnion_PathOp) or out
    return out


def eye(c, x, y, r, cl=(30, 24, 24)):
    c.drawCircle(x, y, r, fill(cl))
    c.drawCircle(x + r * .3, y - r * .35, r * .34, fill(WHT))


def tufts(c, path, n, seed, cl, L=26, w=4, a=.5, g0=1.3):
    """baal/par ki dhaariyan, sirf shape ke andar"""
    r = random.Random(seed)
    b = path.getBounds()
    c.save()
    c.clipPath(path, True)
    for _ in range(n):
        x, y, g = r.uniform(b.left(), b.right()), r.uniform(b.top(), b.bottom()), g0 + r.uniform(-.3, .3)
        c.drawLine(x, y, x + L * math.cos(g), y + L * math.sin(g), stroke(cl, w, a))
    c.restore()


# ───────────── log
def person(top, low, skin=(176, 118, 80), hair=(38, 26, 24), long=False, kind=""):
    def f(c, t):
        s = 3 * math.sin(t * 1.8)
        dk = K.mixc(skin, Z, .22)
        if long:
            c.drawPath(blob((-58, -350), (0, -404), (58, -350), (66, -250), (44, -212), (-44, -212), (-66, -250)), fill(hair))
        for d in (-1, 1):                                                    # taang
            c.drawPath(tube((d * 34, 20, 40), (d * 40, 190, 32), (d * 42, 350, 23)), grad((d * 40 - 40, 0), (d * 40 + 40, 0), low, K.mixc(low, Z, .35)))
            K.rrect(c, d * 50 - 40 + 4 * d, 346, 80, 40, 18, fill((46, 40, 48) if kind != "cave" else dk))
        for d in (-1, 1):                                                    # baanh
            c.drawPath(tube((d * 82, -196, 26), (d * 106, -90, 22), (d * (106 + s), 6, 17)), fill(skin))
            c.drawCircle(d * (106 + s), 18, 21, fill(skin))
            if kind != "cave":
                c.drawPath(tube((d * 78, -200, 32), (d * 100, -106, 29)), fill(K.mixc(top, Z, .16)))
        K.rrect(c, -24, -266, 48, 60, 18, fill(dk))
        body = blob((-88, -208), (0, -232), (88, -208), (84, -80), (74, 40), (0, 60), (-74, 40), (-84, -80))
        if long or kind == "cave":
            body = blob((-80, -208), (0, -230), (80, -208), (66, -70), (112, 130), (0, 156), (-112, 130), (-66, -70))
        c.drawPath(body, grad((-90, 0), (90, 0), K.mixc(top, WHT, .16), K.mixc(top, Z, .2)))
        if kind == "cave":
            tufts(c, body, 90, 3, (74, 44, 24), 30, 6, .5)
            c.drawPath(line((-84, -200), (0, -110), (70, -20)), stroke((60, 36, 22), 10))
        else:
            c.drawPath(line((-24, -226), (0, -204), (24, -226)), stroke(K.mixc(top, Z, .35), 7))
        c.drawCircle(0, -318, 58, ball(-18, -336, 96, K.mixc(skin, WHT, .16), skin, dk))
        for d in (-1, 1):
            c.drawCircle(d * 57, -314, 12, fill(skin))
            eye(c, d * 21, -316, 7)
        c.drawPath(line((-14, -288), (0, -282), (14, -288)), stroke((120, 56, 48), 5))
        if long:
            c.drawPath(blob((-60, -322), (-50, -376), (0, -392), (50, -376), (60, -322), (28, -356), (-14, -354)), fill(hair))
        else:
            c.drawPath(blob((-61, -326), (-54, -372), (0, -390), (54, -372), (61, -326), (40, -350), (-36, -352)), fill(hair))
        if kind == "cave" and not long:
            c.drawPath(blob((-46, -292), (0, -300), (46, -292), (30, -254), (0, -244), (-30, -254)), fill(hair))
            c.drawPath(line((-12, -284), (0, -280), (12, -284)), stroke((150, 80, 66), 5))
    return f


ART["aadmi"] = (260, 800, person((52, 120, 214), (48, 58, 92)))
ART["aurat"] = (260, 800, person((222, 74, 96), (176, 118, 80), long=True))
ART["gufa1"] = (260, 800, person((142, 92, 52), (150, 98, 64), (150, 98, 64), kind="cave"))
ART["gufa2"] = (260, 800, person((166, 112, 66), (150, 98, 64), (150, 98, 64), long=True, kind="cave"))


@reg("climber", 300, 420)
def climber(c, t):
    """barf wala jacket, bag, hood, kulhadi"""
    w = math.sin(t * 4)
    for d in (-1, 1):
        c.drawPath(tube((d * 24, 40, 32), (d * 32 + 12 * w * d, 110, 27), (d * 34 + 16 * w * d, 176, 21)), fill((36, 48, 84) if d > 0 else (26, 36, 66)))
        K.rrect(c, d * 34 + 16 * w * d - 28, 172, 66, 34, 13, fill((255, 176, 40)))
    K.rrect(c, -112, -92, 72, 140, 26, grad((0, -92), (0, 48), (60, 170, 130), (20, 92, 80)))
    c.drawPath(blob((-62, -96), (0, -112), (62, -96), (70, 0), (56, 60), (-56, 60), (-70, 0)), grad((-70, 0), (70, 0), (255, 92, 62), (190, 30, 34)))
    for yy in (-52, -6, 34):
        c.drawLine(-64, yy, 64, yy, stroke((150, 22, 30), 5, .7))
    c.drawLine(106, -176, 106, 64, stroke((150, 104, 62), 11))
    c.drawPath(line((60, -160), (106, -184), (148, -160)), stroke((226, 234, 244), 13))
    c.drawPath(tube((56, -78, 26), (96, -40, 23), (106, -72, 19)), fill((220, 50, 42)))
    c.drawCircle(106, -76, 21, fill((36, 48, 84)))
    c.drawCircle(0, -146, 58, grad((0, -204), (0, -90), (255, 104, 70), (190, 30, 34)))
    c.drawCircle(4, -142, 40, fill((196, 138, 98)))
    K.rrect(c, -36, -166, 82, 34, 16, grad((0, -166), (0, -132), (120, 220, 255), (22, 76, 160)))
    K.rrect(c, -36, -166, 82, 34, 16, stroke((30, 34, 50), 6))
    c.drawLine(-16, -156, 0, -156, stroke(WHT, 6, .85))


@reg("shareer", 420, 900)
def shareer(c, t):
    """sheeshe jaisa shareer, andar ang"""
    b = [tube((0, -436, 6), (0, -420, 46), (0, -376, 62), (0, -330, 48), (0, -292, 28), (0, -262, 30)),
         blob((-120, -248), (-40, -276), (40, -276), (120, -248), (112, -130), (86, -20), (98, 70), (0, 100), (-98, 70), (-86, -20), (-112, -130))]
    for d in (-1, 1):
        b += [tube((d * 116, -216, 36), (d * 150, -80, 27), (d * 168, 46, 20), (d * 174, 96, 24)), tube((d * 50, 40, 52), (d * 54, 200, 40), (d * 56, 320, 30), (d * 58, 420, 20), (d * 72, 438, 18))]
    p = join(*b)
    c.drawPath(p, grad((0, -440), (0, 440), (150, 214, 255), (70, 130, 220), a=.45))
    c.drawPath(p, stroke((190, 232, 255), 6, .8))
    q = 1 + .1 * math.exp(-(((t * 1.2) % 1 - .15) / .08) ** 2)
    art(c, t, "dimaag", 0, -384, 96)
    art(c, t, "phephde", 0, -168, 196)
    art(c, t, "dil", 8, -140, 92 * q)
    art(c, t, "pet", 6, -46, 104)
    art(c, t, "aant", 0, 34, 138)


# ───────────── jaanwar
def legs(c, L, cl, hoof=None, sway=0, t=0):
    for i, (x, y0, y1, w0, w1, bend) in enumerate(L):
        s = sway * math.sin(t * 3 + i * 1.7)
        c.drawPath(tube((x, y0, w0), (x + bend, lerp(y0, y1, .52), lerp(w0, w1, .84)), (x + s, y1 - w1, w1)), cl if isinstance(cl, skia.Paint) else fill(cl))
        if hoof:
            K.rrect(c, x + s - w1 * 1.05, y1 - w1 * 1.5, w1 * 2.5, w1 * 1.5, w1 * .5, fill(hoof))


def quad(top, bot, belly, far, kind):
    """bhediya, lomdi, hiran, suar, kaanse ka ghoda — daayin taraf dekhte"""
    def f(c, t):
        P = grad((0, -170), (0, 130), top, bot)
        hf = {"hiran": (50, 36, 30), "suar": (40, 32, 30), "ghoda": K.mixc(bot, Z, .3)}.get(kind)
        y1, w = 210, {"suar": 17, "hiran": 11, "ghoda": 16}.get(kind, 14)
        yb = {"suar": 10, "hiran": -20, "ghoda": -20}.get(kind, 0)
        legs(c, [(-86, yb, y1 - 10, 36, w, -12), (112, yb, y1 - 10, 28, w, 5)], far, hf, 4 * (kind != "ghoda"), t)
        wag = 10 * math.sin(t * 4) * (kind != "ghoda")
        if kind == "lomdi":
            tl = tube((-150, -10, 16), (-220, 20 + wag, 40), (-300, 40 + wag, 36), (-352, 14 + wag, 6))
            c.drawPath(tl, P)
            c.save(); c.clipPath(tl, True); c.drawCircle(-350, 20 + wag, 62, fill((255, 246, 234))); c.restore()
        elif kind == "bhediya":
            c.drawPath(tube((-150, -20, 18), (-214, 30 + wag, 30), (-256, 100 + wag, 8)), P)
        elif kind == "hiran":
            c.drawPath(tube((-150, -50, 16), (-182, -34, 18), (-190, -10, 6)), fill((250, 240, 226)))
        elif kind == "suar":
            c.drawPath(line((-160, -20), (-196, 0), (-186, 30), (-206, 50)), stroke(bot, 9))
        else:
            c.drawPath(tube((-150, -60, 16), (-206, -20, 28), (-214, 60, 24), (-196, 120, 6)), fill(far))
        if kind == "suar":
            b = join(tube((-140, -10, 62), (-40, -30, 88), (70, -26, 92), (120, -12, 72)), tube((110, -14, 70), (180, 18, 48), (246, 44, 26)))
        elif kind == "hiran":
            b = join(tube((-128, -30, 48), (-30, -20, 56), (80, -26, 58)), tube((96, -36, 48), (140, -110, 30), (166, -178, 25)), tube((160, -188, 32), (206, -174, 24), (246, -158, 14)))
        elif kind == "ghoda":
            b = join(tube((-120, -46, 56), (-20, -28, 58), (86, -34, 62)), tube((92, -52, 58), (150, -130, 38), (184, -190, 30)), tube((176, -198, 36), (222, -166, 28), (262, -130, 20)))
        else:
            b = join(tube((-128, -14, 48), (-30, -10, 54), (80, -14, 62)), tube((86, -26, 58), (142, -84, 46), (168, -112, 40)), tube((168, -116, 46), (214, -100, 28), (258, -86, 15)))
        c.drawPath(b, P)
        c.save(); c.clipPath(b, True)
        if belly:
            c.drawPath(tube((-90, 52, 10), (0, 56, 20), (100, 40, 26), (150, -40, 18)), fill(belly, .9, 5))
            if kind in ("bhediya", "lomdi"):
                c.drawPath(tube((180, -78, 18), (262, -66, 14)), fill(belly, 1, 3))
        c.restore()
        tufts(c, b, {"suar": 150, "bhediya": 120, "lomdi": 60}.get(kind, 0), 5, K.mixc(bot, Z, .4), 17, 4, .32, 2.7)
        if kind == "hiran":
            for i in range(9):
                c.drawCircle(-120 + 24 * i, -44 + 16 * (i % 2), 7, fill((255, 244, 224), .85))
            for d in (0, 1):
                X = 156 + 14 * d
                cl = (134, 98, 62) if d else (100, 72, 48)
                c.drawPath(line((X, -212), (X - 34, -262), (X - 16 + 20 * d, -330)), stroke(cl, 12))
                c.drawPath(line((X - 30, -254), (X - 66, -290)), stroke(cl, 9))
                c.drawPath(line((X - 27, -282), (X + 20, -312)), stroke(cl, 9))
            c.drawPath(blob((150, -206), (108, -226), (92, -214), (116, -194)), fill(K.mixc(bot, Z, .1)))
        elif kind == "suar":
            for i in range(15):
                x = -120 + 17 * i
                c.drawLine(x, -78 - 26 * math.sin((i + 2) / 5.4), x - 16, -118 - 26 * math.sin((i + 2) / 5.4), stroke((40, 30, 28), 8))
            c.drawPath(blob((118, -72), (104, -128), (152, -92)), fill(far))
            c.drawPath(line((214, 62), (236, 54), (240, 30)), stroke((255, 250, 232), 9))
            c.drawOval(skia.Rect.MakeXYWH(250, 26, 26, 42), fill((196, 130, 116)))
        elif kind == "ghoda":
            c.drawPath(tube((176, -240, 10), (128, -186, 20), (92, -118, 20), (62, -78, 6)), fill(far))
            c.drawPath(K.poly([(166, -222), (170, -268), (194, -226)]), fill(top))
        else:
            for dx, cl in ((0, far), (26, top)):
                c.drawPath(K.poly([(134 + dx, -142), (138 + dx, -212), (176 + dx, -154)]), fill(cl))
        ex, ey = {"hiran": (178, -196), "suar": (172, -10), "ghoda": (196, -196)}.get(kind, (192, -122))
        eye(c, ex, ey, 9)
        nx, ny = {"hiran": (254, -160), "ghoda": (270, -128), "suar": (0, 0)}.get(kind, (268, -92))
        if nx:
            c.drawCircle(nx, ny, 10, fill(K.mixc(bot, Z, .75)))
        legs(c, [(-124, yb, y1, 46, w, -20), (72, yb, y1, 34, w, 4)], P, hf, 4 * (kind != "ghoda"), t + 1)
    return f


ART["bhediya"] = (620, 440, quad((150, 158, 172), (96, 104, 122), (226, 228, 232), (74, 80, 98), "bhediya"))
ART["lomdi"] = (720, 440, quad((250, 146, 62), (214, 92, 28), (255, 244, 230), (150, 60, 26), "lomdi"))
ART["hiran"] = (500, 680, quad((206, 142, 84), (164, 100, 54), (250, 232, 206), (122, 74, 42), "hiran"))
ART["suar"] = (560, 440, quad((122, 96, 80), (78, 60, 54), None, (56, 44, 42), "suar"))
ART["ghoda"] = (560, 560, quad((150, 190, 160), (70, 118, 98), None, (52, 90, 78), "ghoda"))


@reg("mammoth", 900, 720)
def mammoth(c, t):
    P = grad((0, -330), (0, 260), (164, 104, 62), (88, 52, 36))
    dk = (66, 40, 32)
    legs(c, [(-216, 60, 340, 70, 44, -8), (130, 60, 340, 64, 44, 6)], dk)
    c.drawPath(tube((-330, -80, 16), (-372, 0, 13), (-366, 90, 8)), fill(dk))
    s = 14 * math.sin(t * 1.5)
    tr = tube((292, -90, 62), (350, 60, 44), (356 + s, 200, 31), (392 + s, 268, 23), (430 + s, 236, 16))
    c.drawPath(line((276, 20), (356, 190), (300, 0)), stroke(dk, 4))
    c.drawPath(tube((250, 40, 20), (300, 170, 17), (400, 190, 12), (446, 90, 4)), fill((214, 200, 170)))
    b = join(tube((-270, -20, 110), (-120, -80, 170), (60, -120, 190), (180, -120, 150)), tube((230, -200, 104), (270, -110, 104), (288, -30, 70)), tr)
    c.drawPath(b, P)
    skirt = K.poly([(-350, 20)] + [(-350 + 24 * i, (150 if i % 2 else 226) - 40 * abs(i - 12) / 12) for i in range(26)] + [(250, 20)])
    c.drawPath(skirt, P)
    tufts(c, join(b, skirt), 420, 7, (62, 34, 24), 46, 6, .45, 1.5)
    tufts(c, join(b, skirt), 160, 9, (220, 156, 98), 38, 5, .35, 1.5)
    legs(c, [(-256, 90, 350, 76, 50, -6), (72, 90, 350, 72, 50, 4)], P)
    for x in (-256, 72):
        for i in (-1, 0, 1):
            c.drawCircle(x + 26 * i, 340, 12, fill((224, 204, 176)))
    c.drawPath(blob((180, -190), (110, -150), (116, -40), (164, -10), (206, -80)), fill((104, 62, 42)))
    c.drawPath(tube((226, 30, 26), (270, 190, 22), (392, 236, 15), (470, 120, 4)), grad((230, 0), (460, 200), (255, 250, 232), (218, 196, 150)))
    c.drawPath(blob((170, -290), (230, -346), (290, -300), (270, -250), (200, -250)), fill((84, 48, 34)))
    eye(c, 292, -140, 12)


@reg("lambi", 1000, 760)
def lambi(c, t):
    """lambi gardan wala dinosaur"""
    P = grad((0, -340), (0, 260), (130, 196, 120), (54, 118, 88))
    dk = (38, 88, 72)
    s, h = 16 * math.sin(t * 1.2), 10 * math.sin(t * .9)
    legs(c, [(-130, 110, 356, 58, 34, -10), (130, 110, 356, 52, 34, 8)], dk)
    b = join(tube((-490, 40 + s, 3), (-380, 90 + s * .5, 22), (-250, 80, 62), (-90, 50, 118), (60, 44, 124), (170, 0, 84), (262, -120, 46), (330, -250, 32), (380 + h, -326, 28)),
             tube((376 + h, -330, 36), (420 + h, -322, 30), (464 + h, -306, 20)))
    c.drawPath(b, P)
    c.save(); c.clipPath(b, True)
    c.drawPath(tube((-300, 150, 14), (-60, 180, 44), (120, 160, 46), (270, -50, 24), (380, -270, 8)), fill((214, 232, 170), .7, 10))
    r = random.Random(3)
    for _ in range(46):
        c.drawCircle(r.uniform(-360, 300), r.uniform(-90, 60), r.uniform(8, 22), fill((34, 92, 74), .35))
    c.restore()
    legs(c, [(-90, 120, 370, 66, 40, -12), (80, 120, 370, 60, 40, 8)], P)
    for x in (-90, 80):
        for i in (-1, 0, 1):
            c.drawCircle(x + 22 * i, 362, 10, fill((232, 226, 196)))
    eye(c, 398 + h, -338, 11)
    c.drawPath(line((420 + h, -302), (446 + h, -300), (474 + h, -308)), stroke((26, 66, 56), 5))
    c.drawCircle(470 + h, -318, 4, fill((26, 66, 56)))


@reg("trex", 900, 800)
def trex(c, t):
    P = grad((0, -380), (0, 300), (186, 132, 70), (104, 62, 42))
    dk, s = (74, 46, 38), 14 * math.sin(t * 1.4)
    m = 26 + 18 * math.sin(t * 2.4)                                            # muh khulna
    c.drawPath(tube((20, 60, 74), (92, 190, 46), (40, 290, 28), (62, 366, 24)), fill(dk))
    K.rrect(c, 34, 354, 126, 36, 16, fill(dk))
    jaw = blob((176, -196), (270, -170 + m), (376, -168 + m * 1.7), (412, -190 + m * 1.8), (380, -140 + m * 1.8), (270, -124 + m), (180, -140))
    c.drawPath(blob((190, -220), (390, -210), (384, -160 + m), (200, -150)), fill((120, 24, 34)))
    c.drawPath(tube((220, -168, 14), (330, -160 + m, 15), (372, -170 + m, 8)), fill((226, 104, 110)))
    for i in range(9):
        x = 252 + 17 * i
        c.drawPath(K.poly([(x - 8, -160 + m * (1 + .08 * i)), (x + 8, -160 + m * (1 + .08 * i)), (x, -192 + m * (1 + .08 * i))]), fill((255, 250, 228)))
    c.drawPath(jaw, P)
    b = join(tube((-440, 30 + s, 3), (-330, 60 + s * .5, 30), (-190, 40, 72), (-40, 10, 116), (70, -60, 112), (140, -170, 82)),
             blob((90, -240), (130, -330), (210, -362), (300, -340), (400, -290), (432, -244), (416, -206), (320, -200), (220, -186), (130, -160)))
    for i in range(9):
        x = 238 + 21 * i
        c.drawPath(K.poly([(x - 10, -212), (x + 10, -212), (x + 1, -168 - 6 * (i % 2))]), fill((255, 250, 228)))
    c.drawPath(b, P)
    c.save(); c.clipPath(b, True)
    c.drawPath(tube((-260, 110, 16), (-40, 130, 40), (110, 40, 40), (170, -90, 22)), fill((236, 206, 150), .7, 10))
    for i in range(13):
        x = -330 + 40 * i
        c.drawPath(tube((x, -130 - 6 * i, 14), (x + 12, -20 - 8 * i, 9), (x + 6, 40 - 8 * i, 1)), fill((78, 42, 32), .5))
    c.restore()
    c.drawPath(line((150, -190), (250, -196), (416, -212)), stroke((72, 40, 32), 7))
    c.drawPath(tube((150, -40, 20), (190, 10, 15), (232, -8, 10)), grad((0, -60), (0, 20), (186, 132, 70), (124, 78, 48)))
    for d in (-7, 7):
        c.drawLine(232, -8, 252, -8 + d, stroke((250, 240, 214), 6))
    c.drawPath(tube((-50, 60, 98), (40, 180, 56), (-34, 290, 32), (-10, 372, 26)), P)
    K.rrect(c, -40, 362, 146, 38, 17, P)
    for i in range(3):
        c.drawPath(K.poly([(56 + 22 * i, 370), (84 + 22 * i, 392), (56 + 22 * i, 396)]), fill((250, 240, 214)))
    c.drawPath(blob((226, -318), (266, -338), (300, -312), (262, -300)), fill((96, 52, 36)))
    c.drawCircle(262, -296, 17, fill((255, 206, 60)))
    c.drawOval(skia.Rect.MakeXYWH(258, -310, 9, 28), fill((24, 16, 16)))
    c.drawCircle(410, -266, 7, fill((60, 32, 28)))


def bird(top, bot, belly, wing, beak, cap=None, neck=None):
    def f(c, t):
        b = 5 * math.sin(t * 5)
        for x in (-6, 34):
            c.drawLine(x, 100, x + 6, 184, stroke((226, 120, 90), 10))
            for d in (-26, 0, 28):
                c.drawLine(x + 6, 182, x + 6 + d, 194, stroke((226, 120, 90), 9))
        c.drawPath(K.poly([(-110, 0), (-300, 74), (-306, 116), (-90, 90)]), fill(K.mixc(wing, Z, .25)))
        p = join(tube((-130, 40, 40), (-40, 26, 88), (60, -6, 92), (110, -70, 62)), blob((70, -130 + b), (120, -186 + b), (184, -170 + b), (204, -118 + b), (170, -70 + b), (100, -66 + b)))
        c.drawPath(p, grad((0, -190), (0, 120), top, bot))
        c.save(); c.clipPath(p, True)
        c.drawPath(tube((-90, 110, 20), (40, 90, 50), (150, 10, 46), (186, -60, 20)), fill(belly, .95, 8))
        if neck:
            c.drawPath(tube((90, -50, 46), (180, -30, 40)), fill(Z, .85, 6, shader=lin((80, -90), (200, 0), *neck)))
        if cap:
            c.drawPath(blob((76, -150 + b), (120, -196 + b), (190, -180 + b), (196, -146 + b), (130, -142 + b), (96, -110 + b)), fill(cap))
        c.restore()
        w = blob((70, -40), (20, -72), (-80, -30), (-220, 66), (-120, 84), (20, 60))
        c.drawPath(w, grad((0, -70), (0, 90), K.mixc(wing, WHT, .18), wing))
        c.save(); c.clipPath(w, True)
        for i in range(6):
            c.drawPath(line((40 - 34 * i, -50 + 8 * i), (0 - 40 * i, 20 + 8 * i), (-110 - 30 * i, 80)), stroke(K.mixc(wing, Z, .5), 7, .6))
        c.restore()
        c.drawPath(K.poly([(194, -138 + b), (252, -116 + b), (196, -102 + b)]), fill(beak))
        eye(c, 160, -132 + b, 12)
    return f


ART["gauraiya"] = (570, 400, bird((168, 112, 72), (196, 160, 124), (240, 230, 214), (126, 78, 48), (74, 66, 66), (124, 116, 118)))
ART["kabootar"] = (570, 400, bird((130, 142, 168), (164, 174, 196), (190, 198, 216), (104, 116, 146), (70, 66, 80), None, ((40, 170, 130), (150, 80, 180))))


@reg("baaz", 900, 360)
def baaz(c, t):
    """udta baaz, pankh phailaye"""
    q = 34 * math.sin(t * 3)
    for d in (-1, 1):
        c.save(); c.scale(d, 1)
        for i in range(7):
            g = -.5 + .27 * i
            x, y = 336 - 16 * i, -56 - q
            c.drawPath(tube((x, y, 18), (x + 62 * math.cos(g), y + 62 * math.sin(g), 15), (x + (124 - 5 * i) * math.cos(g + .08), y + (124 - 5 * i) * math.sin(g + .08), 4)), fill((62, 40, 32)))
        c.drawPath(blob((10, -30), (150, -80 - q * .6), (330, -100 - q), (400, -60 - q), (330, 10 - q * .6), (190, 60 - q * .3), (30, 60)), grad((0, -110), (0, 70), (142, 94, 58), (76, 48, 36)))
        for i in range(8):
            c.drawPath(line((60 + 36 * i, -34 - q * .1 * i), (56 + 36 * i, 44 - q * .1 * i)), stroke((52, 32, 26), 6, .5))
        c.restore()
    c.drawPath(K.poly([(-30, 70), (30, 70), (70, 170), (0, 184), (-70, 170)]), fill((246, 240, 230)))
    c.drawPath(tube((0, -40, 38), (0, 40, 50), (0, 110, 24)), grad((0, -40), (0, 120), (120, 78, 50), (74, 46, 34)))
    c.drawCircle(0, -64, 42, ball(-12, -78, 60, WHT, (246, 240, 230), (206, 196, 184)))
    c.drawPath(K.poly([(-15, -62), (15, -62), (0, -22)]), fill((255, 190, 40)))
    for d in (-1, 1):
        eye(c, d * 19, -76, 7)


# ───────────── shareer ke ang
@reg("dil", 560, 680)
def dil(c, t):
    red, blue = (222, 58, 62), (66, 116, 214)
    c.drawPath(tube((-120, -40, 40), (-126, -180, 38), (-122, -310, 36)), grad((-160, 0), (-84, 0), (120, 166, 246), (36, 74, 168)))
    c.drawPath(tube((40, -80, 46), (20, -210, 46), (76, -286, 44), (150, -236, 40), (164, -150, 34)), grad((0, -330), (0, -80), (246, 96, 88), (170, 26, 40)))
    for x in (30, 82, 132):
        c.drawPath(tube((x, -270, 17), (x + 8, -334, 15)), fill((232, 76, 74)))
    c.drawPath(tube((-10, -60, 40), (60, -150, 38), (190, -178, 30), (232, -170, 26)), grad((0, -190), (0, -60), (110, 158, 244), (44, 86, 184)))
    b = blob((-150, -110), (-30, -130), (110, -120), (214, -40), (220, 90), (140, 230), (40, 326), (-70, 250), (-180, 110), (-206, -20))
    c.drawPath(b, ball(-60, -70, 430, (255, 138, 120), red, (134, 18, 36)))
    c.save(); c.clipPath(b, True)
    c.drawPath(blob((-190, -120), (-90, -140), (-60, -40), (-120, 40), (-210, 20)), fill((176, 34, 52), .3, 14))
    for P, w in ((((-20, -110), (30, 20), (20, 150), (50, 300)), 16), (((28, 30), (110, 80), (150, 170)), 11), (((22, 90), (-60, 150), (-90, 220)), 11), (((130, -100), (170, 10), (160, 90)), 11)):
        c.drawPath(line(*P), stroke((255, 202, 96), w + 7, .5))
        c.drawPath(line(*P), stroke((196, 30, 46), w))
    c.drawPath(line((-50, -90), (-10, 40), (-24, 170), (10, 280)), stroke(blue, 11))
    c.drawPath(line((-14, 60), (70, 130), (100, 220)), stroke(blue, 8))
    c.drawOval(skia.Rect.MakeXYWH(-150, -80, 96, 60), fill(WHT, .4, 14))
    c.restore()


@reg("phephde", 700, 700)
def phephde(c, t):
    q = 1 + .03 * math.sin(t * 2.4)
    for d in (-1, 1):
        c.save(); c.scale(d * q, q)
        b = blob((60, -120), (110, -220), (170, -262), (250, -190), (310, -20), (330, 190), (290, 286), (190, 240), (90, 210), (64, 60)) if d < 0 else blob((60, -120), (110, -220), (170, -262), (250, -190), (310, -20), (330, 190), (290, 286), (190, 240), (120, 210), (130, 110), (70, 40))
        c.drawPath(b, ball(150, -90, 440, (255, 186, 180), (238, 116, 124), (170, 50, 84)))
        c.save(); c.clipPath(b, True)
        c.drawPath(line((60, 20), (190, -10), (330, -70)) if d > 0 else line((60, 10), (190, 60), (330, 130)), stroke((150, 40, 74), 7, .6))
        for P, w in ((((0, -150), (80, -90), (150, 20), (220, 160)), 20), (((90, -84), (170, -120), (190, -200)), 13), (((130, -20), (220, -40), (280, -10)), 12), (((160, 40), (150, 130), (130, 200)), 12), (((196, 100), (260, 110), (290, 180)), 9), (((180, -124), (240, -110)), 8)):
            c.drawPath(line(*P), stroke((255, 232, 224), w, .85))
        c.drawOval(skia.Rect.MakeXYWH(130, -210, 80, 120), fill(WHT, .28, 16))
        c.restore(); c.restore()
    c.drawPath(tube((0, -330, 34), (0, -240, 32), (0, -150, 32)), grad((-34, 0), (34, 0), (255, 240, 232), (214, 160, 160)))
    for d in (-1, 1):
        c.drawPath(tube((0, -160, 27), (d * 44, -120, 24), (d * 84, -84, 19)), grad((0, -170), (0, -80), (244, 214, 208), (222, 170, 168)))
    for i in range(7):
        c.drawPath(line((-30, -318 + 26 * i), (0, -310 + 26 * i), (30, -318 + 26 * i)), stroke((190, 120, 126), 7, .8))


@reg("pet", 620, 600)
def pet(c, t):
    b = join(tube((40, -300, 30), (44, -200, 34), (60, -120, 60)), blob((20, -130), (110, -220), (230, -190), (278, -40), (236, 110), (110, 214), (-60, 230), (-170, 190), (-190, 130), (-90, 110), (10, 50), (40, -40)), tube((-160, 160, 34), (-240, 170, 30), (-262, 250, 28)))
    c.drawPath(b, ball(120, -70, 470, (255, 190, 176), (236, 112, 116), (160, 44, 70)))
    c.save(); c.clipPath(b, True)
    lv = 60 + 8 * math.sin(t * 2)
    c.drawPath(K.poly([(-300, 300)] + [(-300 + 40 * i, lv + 12 * math.sin(i * .9 + t * 4)) for i in range(16)] + [(320, 300)]), fill((190, 226, 60), .62))
    for i in range(9):
        q = (t * .5 + i / 9) % 1
        c.drawCircle(-60 + 34 * i, 190 - 130 * q, 7 + 9 * (i % 3), fill((236, 255, 150), .8 * (1 - q)))
    for i in range(4):
        c.drawPath(line((90 + 34 * i, -170 + 12 * i), (110 + 34 * i, -60), (84 + 34 * i, 30)), stroke((180, 60, 80), 7, .4))
    c.drawOval(skia.Rect.MakeXYWH(90, -180, 70, 110), fill(WHT, .35, 14))
    c.restore()
    c.drawPath(b, stroke((150, 40, 66), 7, .8))


@reg("aant", 640, 680)
def aant(c, t):
    s = 5 * math.sin(t * 2)
    big = [(-230, 230), (-238, 60), (-226, -130), (-110, -176), (0, -140), (120, -176), (228, -150), (240, 20), (232, 180), (130, 240), (30, 226), (0, 310)]
    for w, cl in ((104, (150, 46, 70)), (92, (232, 120, 124))):
        c.drawPath(line(*big), stroke(cl, w))
    c.drawPath(line(*big), stroke((255, 184, 176), 34, .6))
    S = spline(big, n=6)
    for i in range(3, len(S) - 2, 3):
        (x, y), (x1, y1) = S[i], S[i + 1]
        d = math.hypot(x1 - x, y1 - y) or 1
        nx, ny = -(y1 - y) / d * 45, (x1 - x) / d * 45
        c.drawPath(line((x - nx, y - ny), (x + (x1 - x) / d * 9, y + (y1 - y) / d * 9), (x + nx, y + ny)), stroke((176, 62, 84), 7, .8))
    P = []
    for r in range(5):
        xs = (-150, -60, 40, 146)
        P += [(x + s * (r % 2 * 2 - 1), -74 + 58 * r + 14 * math.sin(x + r)) for x in (xs if r % 2 == 0 else xs[::-1])]
    for w, cl in ((56, (160, 50, 66)), (46, (250, 160, 142))):
        c.drawPath(line(*P), stroke(cl, w))
    c.drawPath(line(*P), stroke((255, 214, 196), 13, .75, dash=(60, 34)))


@reg("haddi", 260, 900)
def haddi(c, t):
    b = join(tube((-6, -340, 44), (0, -200, 36), (4, 0, 30), (0, 200, 38), (0, 340, 60)), tube((-6, -330, 40), (50, -372, 34), (76, -392, 44)), blob((-70, -380), (-30, -400), (0, -350), (-20, -300), (-62, -320)), blob((-104, 372), (-90, 322), (-30, 320), (0, 352), (30, 320), (92, 322), (104, 374), (80, 424), (24, 424), (0, 400), (-24, 424), (-80, 424)))
    c.drawPath(b, grad((-100, 0), (100, 0), (255, 252, 238), (226, 208, 170)))
    c.save(); c.clipPath(b, True)
    c.drawPath(tube((30, -260, 6), (22, 0, 10), (36, 260, 10)), fill((168, 140, 100), .45, 8))
    c.drawPath(tube((0, -230, 6), (2, -100, 17), (4, 60, 18), (0, 200, 6)), grad((0, -230), (0, 200), (255, 170, 150), (214, 44, 56)))
    r = random.Random(4)
    for _ in range(60):
        y = r.choice([-1, 1]) * r.uniform(270, 410)
        c.drawCircle(r.uniform(-90, 100), y, r.uniform(3, 9), fill((206, 176, 130), .6))
    c.restore()
    c.drawPath(b, stroke((170, 140, 100), 6, .7))


@reg("dimaag", 760, 640)
def dimaag(c, t):
    c.drawPath(tube((60, 150, 52), (76, 240, 40), (60, 310, 32)), grad((20, 0), (120, 0), (250, 176, 170), (184, 86, 110)))
    cb = blob((90, 130), (200, 96), (300, 130), (300, 210), (210, 256), (110, 220))
    c.drawPath(cb, grad((0, 100), (0, 256), (240, 142, 156), (160, 60, 100)))
    c.save(); c.clipPath(cb, True)
    for i in range(7):
        c.drawPath(line((80, 130 + 20 * i), (200, 118 + 22 * i), (320, 130 + 18 * i)), stroke((130, 40, 84), 6, .6))
    c.restore()
    b = blob((-340, 20), (-310, -140), (-190, -260), (0, -300), (190, -262), (320, -140), (346, 10), (280, 112), (150, 120), (60, 150), (-40, 180), (-130, 214), (-230, 176), (-250, 116), (-316, 100))
    c.drawPath(b, ball(-90, -160, 560, (255, 214, 206), (246, 152, 160), (190, 80, 116)))
    c.save(); c.clipPath(b, True)
    G = [((-330, -20), (-250, -60), (-270, -130), (-180, -160), (-200, -240)), ((-240, 60), (-170, 20), (-190, -60), (-100, -90), (-120, -170), (-40, -200), (-60, -280)), ((-120, 110), (-60, 50), (-90, -20), (0, -50), (-10, -130), (60, -170), (40, -280)),
         ((0, 130), (60, 70), (30, 0), (110, -40), (90, -120), (160, -150), (140, -240)), ((130, 90), (170, 40), (140, -20), (210, -60), (190, -130), (260, -160)), ((240, 90), (270, 30), (240, -20), (310, -60)), ((-250, 130), (-160, 130), (-90, 160), (0, 130), (60, 150))]
    for g in G:
        c.drawPath(line(*g), stroke((168, 58, 100), 17, .75))
        c.drawPath(line(*[(x + 9, y - 9) for x, y in g]), stroke((255, 232, 224), 6, .6))
    c.drawPath(line((-330, 90), (-200, 70), (-60, 90), (60, 40), (180, -10)), stroke((140, 40, 84), 15, .8))
    c.restore()
    c.drawPath(b, stroke((150, 50, 90), 7, .8))


# ───────────── ped-paudhe
def leaf(c, x, y, L, g, w, cl):
    ex, ey = x + L * math.cos(g), y + L * math.sin(g)
    nx, ny = -math.sin(g) * w, math.cos(g) * w
    mx, my = (x + ex) / 2, (y + ey) / 2
    b = skia.PathBuilder()
    b.moveTo(x, y); b.quadTo(mx + nx, my + ny, ex, ey); b.quadTo(mx - nx, my - ny, x, y)
    c.drawPath(b.detach(), fill(cl))
    c.drawLine(x, y, lerp(x, ex, .8), lerp(y, ey, .8), stroke(K.mixc(cl, WHT, .35), max(1.5, w * .1), .7))


@reg("fern", 560, 480)
def fern(c, t):
    for i in range(9):
        g = -math.pi / 2 + (i - 4) * .33 + .03 * math.sin(t * 1.7 + i)
        L = 330 - 24 * abs(i - 4)
        P = spline([(0, 240), (L * .5 * math.cos(g), 240 + L * .62 * math.sin(g)), (L * .95 * math.cos(g), 240 + L * math.sin(g) + 46 * abs(i - 4) / 2)], n=9)
        c.drawPath(K.poly(P, False), stroke((40, 104, 52), 7))
        for j, (x, y) in enumerate(P[2:]):
            q = (1 - j / len(P)) * 62
            for d in (-1, 1):
                leaf(c, x, y, q, g + d * 1.0, q * .3, ((70, 168, 74), (96, 192, 84), (52, 146, 70))[i % 3])


@reg("ankur", 300, 340)
def ankur(c, t):
    s = 8 * math.sin(t * 1.8)
    c.drawPath(line((0, 170), (6, 60), (s, -30)), stroke((86, 160, 62), 15))
    leaf(c, s, -26, 170, -2.5, 60, (112, 204, 84))
    leaf(c, s, -26, 180, -.62, 64, (84, 180, 74))


@reg("phool", 360, 420)
def phool(c, t):
    for i, (x, h) in enumerate(((0, 300), (-90, 210), (96, 230))):
        s = x + 8 * math.sin(t * 1.6 + i)
        c.drawPath(line((x * .2, 210), (x * .7, 210 - h * .5), (s, 210 - h)), stroke((70, 146, 60), 10))
        leaf(c, x * .5, 210 - h * .3, 90, -.5 - 2.1 * (i % 2), 26, (92, 176, 74))
        for k in range(16):
            g = k * math.pi / 8
            c.drawPath(tube((s, 210 - h, 4), (s + 54 * math.cos(g), 210 - h + 54 * math.sin(g), 11)), fill((255, 206, 40) if k % 2 else (255, 226, 90)))
        c.drawCircle(s, 210 - h, 20, fill((236, 150, 20)))


@reg("ped", 560, 720)
def ped(c, t):
    c.drawPath(tube((0, 350, 44), (0, 200, 30), (6, 40, 24)), grad((-44, 0), (44, 0), (150, 100, 62), (84, 52, 36)))
    for d in (-1, 1):
        c.drawPath(tube((0, 170, 17), (d * 76, 70, 13), (d * 110, -10, 8)), fill((104, 66, 44)))
    r = random.Random(6)
    B = [(-130, 10, 120), (130, 0, 126), (0, 30, 120), (-160, -110, 116), (160, -120, 118), (0, -110, 150), (-76, -220, 116), (84, -226, 112), (0, -262, 90)]
    for x, y, q in B:
        c.drawCircle(x, y, q, ball(x - 30, y - 50, q * 1.5, (128, 200, 88), (72, 156, 70), (34, 100, 58)))
    for _ in range(70):
        x, y, q = r.choice(B)
        g, d = r.uniform(0, 6.28), q * .85 * r.random()
        leaf(c, x + d * math.cos(g), y + d * math.sin(g), 28, r.uniform(0, 6.28), 11, r.choice([(150, 216, 100), (48, 120, 60), (104, 184, 80)]))


@reg("devdar", 460, 760)
def devdar(c, t):
    K.rrect(c, -26, 260, 52, 120, 8, grad((-26, 0), (26, 0), (134, 88, 56), (78, 48, 34)))
    for i in range(5):
        w, y = 226 - 40 * i, 300 - 128 * i
        P = [(0, y - 200 + 14 * i)] + [(w * k / 4, y - 200 + 14 * i + (200 - 14 * i) * k / 4 + (18 if k % 2 else 0)) for k in range(1, 5)]
        P = P + [(w * (1 - k / 4), y + (20 if k % 2 else 0)) for k in range(1, 8)] + [(-x, yy) for x, yy in P[:0:-1]]
        c.drawPath(K.poly(P), grad((-w, 0), (w, 0), (74, 158, 92), (24, 84, 62)))
        for k in range(-3, 4):
            c.drawLine(k * w * .1, y - 130 + abs(k) * 20, k * w * .24, y - 14, stroke((20, 70, 54), 5, .45))


@reg("taad", 640, 760)
def taad(c, t):
    P = [(40, 380, 34), (10, 200, 26), (-4, 20, 22), (20, -160, 19)]
    p = tube(*P)
    c.drawPath(p, grad((-30, 0), (60, 0), (190, 144, 92), (112, 74, 46)))
    for i, (x, y, w) in enumerate(spline(P, n=5)):
        c.drawPath(line((x - w, y), (x, y + 8), (x + w, y)), stroke((92, 58, 38), 6, .6))
    for i in range(9):
        g = -math.pi / 2 + (i - 4) * .5 + .05 * math.sin(t * 1.5 + i)
        x1, y1 = 20 + 190 * math.cos(g), -170 + 150 * math.sin(g)
        x2, y2 = 20 + 300 * math.cos(g), -170 + 190 * math.sin(g) + 110
        S = spline([(20, -170), (x1, y1), (x2, y2)], n=11)
        cl = ((76, 172, 74), (50, 138, 66), (108, 196, 84))[i % 3]
        for j, (x, y) in enumerate(S[1:-1]):
            (x3, y3) = S[j + 2]
            h = math.atan2(y3 - y, x3 - x)
            q = 88 * math.sin(math.pi * (.18 + .78 * j / len(S)))
            for d in (-1, 1):
                leaf(c, x, y, q, h + d * .85, 11, cl)
        c.drawPath(K.poly(S, False), stroke((36, 96, 50), 7))
    for x, y in ((0, -140), (42, -136), (20, -116)):
        c.drawCircle(x, y, 24, ball(x - 8, y - 10, 34, (176, 122, 72), (96, 60, 38)))


# ───────────── saamaan
@reg("tambu", 520, 380)
def tambu(c, t):
    c.drawPath(K.poly([(-60, -170), (120, -170), (250, 180), (90, 180)]), grad((0, -170), (0, 180), (244, 150, 30), (180, 84, 14)))
    c.drawPath(K.poly([(-60, -170), (90, 180), (-240, 180)]), grad((0, -170), (0, 180), (255, 206, 70), (240, 140, 30)))
    c.drawPath(K.poly([(-62, -90), (4, 180), (-150, 180)]), fill((70, 34, 24)))
    c.drawPath(K.poly([(-62, -90), (-150, 180), (-184, 180)]), fill((255, 232, 150)))
    for a, b in (((-240, 180), (-60, -170)), ((-60, -170), (120, -170)), ((-60, -170), (90, 180)), ((120, -170), (250, 180))):
        c.drawLine(*a, *b, stroke((255, 240, 190), 8))
    for a, b in (((-60, -170), (-256, 60)), ((120, -170), (258, 40))):
        c.drawLine(*a, *b, stroke(WHT, 4, .6))


@reg("aag", 420, 460)
def aag(c, t):
    for g in (-.32, .32, 0):
        c.save(); c.translate(0, 196); c.rotate(math.degrees(g))
        K.rrect(c, -170, -22, 340, 44, 20, grad((0, -22), (0, 22), (150, 96, 58), (74, 44, 32)))
        c.drawCircle(166, 0, 20, fill((214, 166, 112)))
        c.restore()
    for q, cl in ((1, (240, 74, 26)), (.76, (255, 140, 34)), (.52, (255, 208, 70)), (.28, (255, 250, 214))):
        P = [(-140 * q, 170), (-150 * q, 60)]
        for i, (x, h) in enumerate(((-96, 200), (-52, 120), (-6, 380), (46, 170), (92, 260))):
            P.append((x * q + 14 * q * math.sin(t * 9 + i * 2), 190 - h * q * (1 + .1 * math.sin(t * 13 + i * 1.7))))
        c.drawPath(blob(*P, (150 * q, 60), (140 * q, 170), (0, 200)), fill(cl, .95))
    for i in range(8):
        q = (t * .9 + i / 8) % 1
        c.drawCircle(120 * math.sin(i * 2.6 + t), 60 - 270 * q, 6 * (1 - q) + 2, fill((255, 210, 110), 1 - q))


@reg("ketli", 560, 480)
def ketli(c, t):
    c.drawPath(line((-160, -60), (-150, -220), (0, -236), (150, -220), (160, -60)), stroke((50, 54, 70), 30))
    c.drawPath(line((-90, -224), (0, -236), (90, -224)), stroke((214, 72, 58), 34))
    c.drawPath(tube((150, 90, 44), (220, 20, 30), (262, -70, 20)), grad((150, 0), (270, 0), (190, 202, 220), (112, 126, 150)))
    b = blob((-190, 200), (-206, 90), (-160, -30), (-70, -86), (70, -86), (160, -30), (206, 90), (190, 200), (0, 214))
    c.drawPath(b, grad((-200, 0), (200, 0), (176, 188, 208), (250, 252, 255), (128, 142, 166)))
    c.save(); c.clipPath(b, True)
    c.drawRect(skia.Rect.MakeXYWH(-230, 172, 460, 60), fill((92, 104, 128)))
    c.drawPath(tube((-130, 120, 12), (-120, 30, 16), (-70, -36, 9)), fill(WHT, .8, 6))
    c.restore()
    c.drawOval(skia.Rect.MakeXYWH(-84, -108, 168, 46), fill((150, 164, 188)))
    c.drawCircle(0, -114 - 5 * abs(math.sin(t * 15)), 20, fill((214, 72, 58)))


@reg("jhanda", 340, 480)
def jhanda(c, t):
    c.drawLine(-140, 236, -140, -226, stroke((224, 230, 240), 16))
    c.drawCircle(-140, -230, 15, fill((255, 206, 70)))
    up = [(-132 + 20 * k, -210 + 16 * math.sin(k * .55 - t * 7) * k / 15) for k in range(16)]
    c.drawPath(K.poly(up + [(x - 3, y + 190) for x, y in up[::-1]]), grad((-132, 0), (170, 0), (255, 92, 70), (222, 40, 44), (255, 104, 80), (186, 24, 34)))


@reg("jwalamukhi", 420, 460)
def jwalamukhi(c, t):
    glow(c, 0, -90, 180, (255, 120, 40), .8)
    for k in range(9):
        q = (t * .8 + k / 9) % 1
        c.drawCircle(120 * q * math.sin(k * 2.4), -70 - 210 * q + 90 * q * q, 20 * (1 - q) + 4, fill((255, 210 - int(120 * q), 60), 1 - q))
    c.drawPath(blob((-210, 226), (-120, 90), (-62, -70), (62, -70), (120, 90), (210, 226), (0, 230)), grad((0, -70), (0, 230), (156, 84, 66), (58, 34, 44)))
    c.drawOval(skia.Rect.MakeXYWH(-62, -92, 124, 40), fill((255, 170, 50)))
    for P, w in ((((0, -70), (20, 40), (-10, 120), (16, 216)), 30), (((-36, -66), (-60, 40), (-110, 120)), 20), (((38, -66), (70, 50), (110, 140)), 20)):
        c.drawPath(line(*P), stroke((255, 126, 30), w))
        c.drawPath(line(*P), stroke((255, 214, 90), w * .36))


@reg("bulb", 340, 520)
def bulb(c, t):
    b = join(blob((-150, -90), (-106, -206), (0, -250), (106, -206), (150, -90), (96, 20), (62, 96), (-62, 96), (-96, 20)))
    c.drawPath(b, ball(-20, -100, 260, (255, 252, 214), (255, 222, 96), (236, 160, 30)))
    c.drawPath(line((-40, 90), (-46, -40), (-20, -84), (0, -40), (20, -84), (46, -40), (40, 90)), stroke((214, 104, 20), 9))
    c.drawPath(tube((-104, -100, 10), (-80, -172, 14), (-34, -206, 8)), fill(WHT, .85, 3))
    for i in range(4):
        K.rrect(c, -66 + 4 * i, 98 + 32 * i, 132 - 8 * i, 26, 12, grad((-66, 0), (66, 0), (170, 180, 200), (240, 244, 250), (110, 120, 144)))
    c.drawPath(blob((-34, 224), (34, 224), (20, 252), (-20, 252)), fill((50, 54, 68)))


@reg("metro", 620, 620)
def metro(c, t):
    K.rrect(c, -230, -290, 460, 520, 84, grad((-230, 0), (230, 0), (196, 208, 226), (250, 252, 255), (150, 166, 192)))
    K.rrect(c, -190, -200, 380, 216, 40, grad((0, -200), (0, 16), (60, 96, 150), (18, 30, 62)))
    c.drawPath(K.poly([(-150, -190), (-70, -190), (-130, 6), (-186, 6)]), fill(WHT, .16))
    c.drawLine(0, -200, 0, 16, stroke((150, 166, 192), 12))
    K.rrect(c, -110, -268, 220, 46, 16, fill((24, 28, 44)))
    for i in range(5):
        c.drawCircle(-72 + 36 * i, -245, 8, fill((255, 190, 60)))
    c.drawRect(skia.Rect.MakeXYWH(-230, 50, 460, 44), fill((232, 66, 58)))
    c.drawRect(skia.Rect.MakeXYWH(-230, 100, 460, 14), fill((255, 200, 60)))
    for d in (-1, 1):
        glow(c, d * 156, 160, 110, (255, 246, 190), .8)
        c.drawCircle(d * 156, 160, 32, ball(d * 156, 156, 36, WHT, (255, 236, 150), (240, 180, 60)))
        c.drawLine(d * 90, 244, d * 190, 306, stroke((150, 156, 172), 16))
    K.rrect(c, -170, 214, 340, 48, 16, fill((52, 58, 80)))
    for i in range(3):
        c.drawLine(-120 - 26 * i, 262 + 20 * i, 120 + 26 * i, 262 + 20 * i, stroke((96, 72, 58), 11))


def ghar_body(c, wall, roof, broken):
    c.drawRect(skia.Rect.MakeXYWH(-230, -40, 460, 290), grad((-230, 0), (230, 0), *wall))
    if broken:
        c.drawPath(K.poly([(-290, -30), (-150, -170), (-120, -120), (-60, -210), (-20, -130), (36, -150), (60, -30)]), fill(roof[0]))
        c.drawPath(K.poly([(150, -30), (190, -110), (290, -20)]), fill(roof[1]))
        for a, b in (((60, -30), (110, -160)), ((120, -30), (150, -120)), ((-60, -30), (130, -100))):
            c.drawLine(*a, *b, stroke((92, 64, 48), 13))
    else:
        c.drawRect(skia.Rect.MakeXYWH(110, -230, 62, 130), fill((172, 84, 66)))
        c.drawPath(K.poly([(-300, -20), (0, -250), (300, -20)]), grad((0, -250), (0, -20), *roof))
        for i in range(1, 5):
            c.drawLine(-300 + 60 * i, -20 - 46 * i + 40, 300 - 60 * i, -20 - 46 * i + 40, stroke(K.mixc(roof[1], Z, .3), 5, .5))


@reg("ghar", 620, 520)
def ghar(c, t):
    ghar_body(c, ((255, 238, 204), (226, 190, 140)), ((236, 96, 74), (170, 44, 44)), False)
    K.rrect(c, -46, 90, 92, 160, 10, grad((0, 90), (0, 250), (160, 98, 58), (104, 60, 38)))
    c.drawCircle(26, 172, 8, fill((255, 214, 90)))
    for x in (-184, 92):
        K.rrect(c, x, 40, 92, 92, 8, grad((0, 40), (0, 132), (170, 226, 255), (74, 146, 214)))
        K.rrect(c, x, 40, 92, 92, 8, stroke(WHT, 10))
        c.drawLine(x + 46, 40, x + 46, 132, stroke(WHT, 7))
        c.drawLine(x, 86, x + 92, 86, stroke(WHT, 7))


@reg("khandhar", 620, 520)
def khandhar(c, t):
    ghar_body(c, ((176, 164, 142), (120, 110, 100)), ((126, 66, 56), (92, 50, 46)), True)
    c.drawPath(K.poly([(-46, 250), (-46, 96), (30, 110), (46, 250)]), fill((36, 30, 34)))
    for x in (-184, 92):
        K.rrect(c, x, 40, 92, 92, 6, fill((40, 38, 46)))
        c.drawLine(x - 8, 58, x + 100, 116, stroke((110, 80, 58), 17))
        c.drawLine(x - 8, 118, x + 100, 60, stroke((92, 66, 50), 17))
    for P in (((-230, 0), (-190, 60), (-204, 120), (-160, 200)), ((60, -40), (76, 20), (56, 70)), ((230, 150), (190, 180), (200, 240))):
        c.drawPath(line(*P), stroke((62, 54, 54), 8))
    r = random.Random(3)
    for i in range(4):
        x = (-226, -70, 70, 214)[i]
        P = [(x + 14 * math.sin(k + i), 250 - 44 * k) for k in range(4 + i % 3)]
        c.drawPath(line(*P), stroke((52, 110, 56), 8))
        for px, py in P:
            for d in (-1, 1):
                leaf(c, px, py, 40, -1.2 + d * 1.1, 15, r.choice([(94, 176, 78), (66, 146, 68)]))
    for i in range(12):
        c.drawCircle(-250 + 46 * i, 250, 12 + 10 * (i % 3), fill((132, 120, 108)))


@reg("botal", 640, 240)
def botal(c, t):
    """leti hui plastic ki botal"""
    b = join(K.poly(spline([(-290, -76), (-300, 0), (-290, 76), (-120, 84), (90, 84), (170, 60), (220, 30), (262, 30), (262, -30), (220, -30), (170, -60), (90, -84), (-120, -84)], True, 6)))
    c.drawPath(b, grad((0, -84), (0, 84), (206, 240, 255), (120, 196, 232), (190, 232, 250), a=.72))
    c.save(); c.clipPath(b, True)
    c.drawRect(skia.Rect.MakeXYWH(-130, -90, 170, 180), grad((0, -84), (0, 84), (80, 190, 130), (28, 120, 92)))
    c.drawPath(tube((-120, 0, 8), (-60, -30, 18), (30, 16, 10)), fill(WHT, .7))
    for x in (-250, -210, -170, 70, 104):
        c.drawPath(line((x, -90), (x + 12, 0), (x, 90)), stroke(WHT, 7, .7))
    c.drawPath(tube((-280, -52, 5), (0, -62, 9), (150, -44, 5)), fill(WHT, .9, 2))
    c.restore()
    c.drawPath(b, stroke((74, 150, 196), 6, .9))
    K.rrect(c, 252, -40, 54, 80, 12, grad((0, -40), (0, 40), (90, 160, 255), (26, 72, 176)))
    for i in range(4):
        c.drawLine(262, -28 + 18 * i, 298, -28 + 18 * i, stroke((180, 212, 255), 4, .7))


@reg("ghosla", 720, 520)
def ghosla(c, t):
    """ande, beech wale mein daraar"""
    r = random.Random(4)
    S = [(r.uniform(0, 6.28), r.uniform(.8, 1.06), r.uniform(-.6, .6), r.choice([(120, 84, 48), (164, 118, 68), (92, 62, 38)])) for _ in range(150)]
    def sticks(front):
        for g, d, h, cl in S:
            if (math.sin(g) > -.1) == front:
                a, b = 300 * math.cos(g) * d, 130 + 92 * math.sin(g) * d
                c.drawLine(a - 58 * math.cos(h), b - 58 * math.sin(h), a + 58 * math.cos(h), b + 58 * math.sin(h), stroke(cl, 11))
    c.drawOval(skia.Rect.MakeXYWH(-310, 40, 620, 190), fill((78, 50, 32)))
    sticks(False)
    for i, (dx, dy, s) in enumerate(((-150, 30, 1), (150, 30, 1), (0, 56, 1.16))):
        c.save(); c.translate(dx, dy); c.rotate((-10, 11, 0)[i] + (3 * math.sin(t * 20) if i == 2 and math.sin(t * 2) > 0 else 0)); c.scale(s, s)
        e = blob((0, -140), (66, -84), (92, 20), (60, 104), (0, 124), (-60, 104), (-92, 20), (-66, -84))
        c.drawPath(e, ball(-26, -40, 230, (255, 250, 232), (226, 208, 166), (150, 120, 84)))
        c.save(); c.clipPath(e, True)
        for _ in range(22):
            c.drawCircle(r.uniform(-86, 86), r.uniform(-126, 116), r.uniform(4, 11), fill((126, 146, 104), .6))
        c.restore()
        if i == 2:
            c.drawPath(K.poly([(-74, -36), (-44, -10), (-20, -42), (8, -8), (34, -40), (74, -18)], False), stroke((70, 44, 30), 8))
        c.restore()
    sticks(True)


@reg("baraf", 200, 220)
def baraf(c, t):
    P = [(100 * math.cos(math.pi / 6 + k * math.pi / 3), 100 * math.sin(math.pi / 6 + k * math.pi / 3)) for k in range(6)]
    for I, cl in (((3, 4, 5), (232, 248, 255)), ((5, 0, 1), (120, 190, 234)), ((1, 2, 3), (174, 222, 248))):
        c.drawPath(K.poly([(0, 0)] + [P[i] for i in I]), fill(cl, .85))
    c.drawPath(K.poly(P), stroke((244, 253, 255), 7))
    c.drawLine(-58, 6, -58, 42, stroke(WHT, 12, .85))


@reg("cross", 200, 200)
def cross(c, t):
    for w, cl in ((54, WHT), (36, (228, 40, 42))):
        for d in (-1, 1):
            c.drawLine(-70 * d, -70, 70 * d, 70, stroke(cl, w))


@reg("kudaal", 420, 440)
def kudaal(c, t):
    c.drawLine(0, -140, 0, 200, stroke((146, 96, 54), 34))
    c.drawLine(-7, -140, -7, 200, stroke((190, 136, 84), 9))
    b = skia.PathBuilder()
    b.moveTo(-200, -76); b.quadTo(0, -272, 200, -76); b.quadTo(0, -176, -200, -76)
    c.drawPath(b.detach(), grad((0, -200), (0, -80), (240, 245, 252), (120, 132, 154)))
    K.rrect(c, -32, -192, 64, 62, 12, fill((92, 102, 124)))
