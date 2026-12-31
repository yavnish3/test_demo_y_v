"""Documentary "safar": ek script + ek meter + har line ka ek drishya. Naya topic = TOPICS mein ek nayi entry.

    python stickman/trips.py --stills out.png chand [times]     # sirf tasveerein, bina awaaz
    DOCU_VOICE=gemini python stickman/trips.py out.mp4 chand
Scripts haath se likhi hain, har fact do jagah se mila hua (har topic ka "src"). AI yahan kuch nahi likhta.
"""
import math
import os
import random
import sys
from functools import lru_cache

import numpy as np
import skia

import apna
import docu3d
import engine as E
import fmtkit as K
from docu import BM, DATA, beam, glow, lin, path, sub
from docu3d import teen
from fmtkit import H, W, clamp, col, fill, lerp, mixc, out3, smooth, stroke, text

SR = E.SR
CX, CY = 590, 1000                                              # drishya ka beech (baayi taraf meter hai)
YEL, WHT = (255, 214, 40), (255, 255, 255)
SMP = skia.SamplingOptions(skia.CubicResampler.Mitchell())


def art(c, t, name, cx, cy, size, a=1.0, rot=0, flip=False, anchor="m", by="max"):
    """list ka 3D model (docu3d.CHEEZ); na mile to haath ki drawing"""
    if not teen(c, t, name, cx, cy, size, a, rot, flip, anchor, by):
        apna.art(c, t, name, cx, cy, size, a, rot, flip, anchor, by)


@lru_cache(maxsize=24)
def img(name):
    return skia.Image.open(str(DATA / f"{name}.webp"))


# ───────────── drishya ke tukde: har ek (c, x, y, t, u) -> x,y beech, t = line shuru hone se samay, u = 0..1 line kitni hui
def globe(name, r=330, halo=(120, 180, 255), tilt=0, grow=.05):
    dark = name in ("jupiter", "neptune", "uranus")               # andheri taraf aasmaan mein ghul jaaye

    def f(c, x, y, t, u):
        R = r * (1 + grow * u)
        glow(c, x, y, R * 1.45, halo, .16 if dark else .5)
        c.save()
        c.translate(x, y)
        c.rotate(tilt + 1.2 * t)
        c.drawImageRect(img(name), skia.Rect.MakeXYWH(-R, -R, 2 * R, 2 * R), SMP, skia.Paint(BlendMode=BM.kScreen) if dark else None)
        c.restore()
    return f


def screen(name, w=900, dy=0, rot=0):
    """kaale background wali tasveer: kaala gayab"""
    def f(c, x, y, t, u):
        im = img(name)
        ww = w * (1 + .05 * u)
        h = ww * im.height() / im.width()
        c.save()
        c.translate(x, y + dy + 8 * math.sin(t * 1.3))
        c.rotate(rot)
        c.drawImageRect(im, skia.Rect.MakeXYWH(-ww / 2, -h / 2, ww, h), SMP, skia.Paint(BlendMode=BM.kScreen))
        c.restore()
    return f


def photo(name, w=1240):
    """asli photo, upar-neeche ghulti hui, dheere zoom"""
    def f(c, x, y, t, u):
        im = img(name)
        ww = w * (1 + .07 * u)
        h = ww * im.height() / im.width()
        r = skia.Rect.MakeXYWH(W / 2 - ww / 2, y - h / 2, ww, h)
        c.saveLayer(skia.Rect.MakeLTRB(-10, r.top(), W + 10, r.bottom()))
        c.drawImageRect(im, r, SMP)
        c.drawRect(skia.Rect.MakeLTRB(-10, r.top(), W + 10, r.bottom()), skia.Paint(BlendMode=BM.kDstIn, Shader=lin((0, r.top()), (0, r.bottom()), (0, 0, 0, 0), (0, 0, 0, 1), (0, 0, 0, 1), (0, 0, 0, 0))))
        c.restore()
    return f


def ico(hx, size=520, halo=(255, 220, 150), rot=0, sway=3, flip=False, dy=0):
    def f(c, x, y, t, u):
        glow(c, x, y + dy, size * .95, halo, .45)
        art(c, t, hx, x, y + dy + 10 * math.sin(t * 2), size * (1 + .05 * u), rot=rot + sway * math.sin(t * 1.6), flip=flip)
    return f


def both(*fs):
    def f(c, x, y, t, u):
        for g in fs:
            g(c, x, y, t, u)
    return f


def at(g, dx, dy):
    return lambda c, x, y, t, u: g(c, x + dx, y + dy, t, u)


def dotted(c, x0, y0, x1, y1, n, r, cl, a=1.0, upto=1.0):
    for k in range(n):
        if (k + .5) / n <= upto:
            q = (k + .5) / n
            c.drawCircle(lerp(x0, x1, q), lerp(y0, y1, q), r, fill(cl, a))


def soft(g, a=-470, b=470, f=120):
    """drishya ke upar-neeche ke kinare ghule hue"""
    def h(c, x, y, t, u):
        c.saveLayer(skia.Rect.MakeLTRB(-10, y + a, W + 10, y + b))
        g(c, x, y, t, u)
        q = f / (b - a)
        c.drawRect(skia.Rect.MakeLTRB(-10, y + a, W + 10, y + b), skia.Paint(BlendMode=BM.kDstIn, Shader=skia.GradientShader.MakeLinear([skia.Point(0, y + a), skia.Point(0, y + b)], [skia.Color(0, 0, 0, 0), skia.Color(0, 0, 0, 255), skia.Color(0, 0, 0, 255), skia.Color(0, 0, 0, 0)], [0, q, 1 - q, 1])))
        c.restore()
    return h


# chaand
def thirty(c, x, y, t, u):
    globe("earth", 120, grow=0)(c, 250, 1190, t, u)
    globe("moon", 34, (230, 230, 255), grow=0)(c, 930, 560, t, u)
    n = int(30 * clamp((u - .25) / .6))
    im = img("earth")
    for k in range(n):
        q = (k + .5) / 30
        px, py, r = lerp(345, 895, q), lerp(1105, 590, q), 12.5
        c.drawImageRect(im, skia.Rect.MakeXYWH(px - r, py - r, 2 * r, 2 * r), SMP)
    if n:
        text(c, 760, 1010, str(n), 190, YEL, sw=12)
        text(c, 760, 1130, "धरतियाँ", 66, WHT, sw=8)


def jet(c, x, y, s, rot, t):
    """apna banaya hawai jahaz, naak daayin taraf; s = lambai"""
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(s / 1000, s / 1000)
    W1, W2, BL, DK = (250, 252, 255), (168, 184, 208), (34, 104, 214), (20, 48, 104)
    # door wala pankh aur pichhla pankh
    c.drawPath(path(("m", 40, -60), ("l", -70, -250), ("l", -130, -250), ("l", -110, -60)), fill((0, 0, 0), shader=lin((0, -250), (0, -60), (150, 168, 196), (110, 130, 164))))
    c.drawPath(path(("m", -395, -40), ("l", -470, -120), ("l", -510, -120), ("l", -480, -30)), fill((120, 140, 174)))
    # poonchh
    c.drawPath(path(("m", -300, -70), ("q", -400, -110, -450, -290), ("l", -535, -290), ("q", -520, -150, -490, -40)), fill((0, 0, 0), shader=lin((-540, -290), (-320, -60), (70, 150, 250), DK)))
    c.drawLine(-452, -240, -520, -240, stroke((255, 206, 60), 20))
    # dhad
    body = path(("m", 500, 8), ("q", 470, -74, 340, -84), ("l", -300, -84), ("q", -440, -80, -520, -44), ("q", -528, -30, -510, -18), ("q", -360, 70, -220, 82), ("l", 330, 82), ("q", 480, 74, 500, 8))
    c.drawPath(body, fill((0, 0, 0), shader=skia.GradientShader.MakeLinear([skia.Point(0, -84), skia.Point(0, 82)], [K.col(W1), K.col((236, 241, 250)), K.col(W2)], [0, .55, 1])))
    c.save()
    c.clipPath(body, True)
    c.drawPath(path(("m", 520, 26), ("l", -300, 26), ("q", -420, 10, -540, -40), ("l", -540, -14), ("q", -400, 50, -300, 48), ("l", 520, 48)), fill(BL))
    c.drawPath(path(("m", 395, -90), ("l", 520, -90), ("l", 520, -12), ("l", 420, -22), ("q", 392, -30, 395, -90)), fill(DK))
    c.drawPath(path(("m", 408, -72), ("l", 440, -72), ("l", 470, -30), ("l", 424, -34)), fill((150, 214, 255)))
    c.restore()
    for k in range(13):
        K.rrect(c, -290 + 50 * k, -42, 24, 32, 11, fill((44, 84, 140)))
        K.rrect(c, -286 + 50 * k, -38, 9, 14, 4, fill((190, 226, 255), .9))
    K.rrect(c, 350, -48, 30, 66, 8, stroke((150, 166, 190), 4))
    # engine aur paas wala pankh
    K.rrect(c, -20, 92, 170, 82, 38, fill((0, 0, 0), shader=lin((0, 92), (0, 174), (244, 247, 252), (128, 146, 176))))
    K.rrect(c, 118, 92, 34, 82, 16, fill(DK))
    c.drawPath(path(("m", 130, 30), ("l", -190, 262), ("q", -230, 274, -262, 262), ("l", -120, 34)), fill((0, 0, 0), shader=lin((0, 30), (-60, 262), (226, 234, 246), (120, 140, 174))))
    c.drawPath(path(("m", -190, 262), ("q", -230, 274, -262, 262), ("l", -246, 236), ("l", -156, 236)), fill(BL))
    c.drawPath(path(("m", -350, -10), ("l", -500, 62), ("l", -548, 62), ("l", -470, -14)), fill((0, 0, 0), shader=lin((0, -10), (0, 62), (214, 224, 240), (120, 140, 174))))
    if math.sin(t * 7) > .3:
        glow(c, -230, 262, 60, (255, 70, 60), .9)
    c.restore()


def sat(c, x, y, s, rot, t):
    """apna banaya satellite: sone jaisa dibba, neele panel, dish"""
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(s / 400, s / 400)
    for d in (-1, 1):
        c.drawLine(0, 0, d * 90, 0, stroke((206, 214, 226), 12))
        x0 = 78 if d > 0 else -208
        K.rrect(c, x0, -52, 130, 104, 8, fill((0, 0, 0), shader=lin((x0, -52), (x0 + 130, 52), (74, 150, 255), (18, 46, 130))))
        for k in range(1, 4):
            c.drawLine(x0 + 32.5 * k, -52, x0 + 32.5 * k, 52, stroke((176, 212, 255), 3, .8))
        c.drawLine(x0, 0, x0 + 130, 0, stroke((176, 212, 255), 3, .8))
        K.rrect(c, x0, -52, 130, 104, 8, stroke((226, 234, 246), 6))
        q = (t * .5 + (d > 0) * .4) % 1.6
        if q < 1:
            c.drawLine(x0 + 110 * q, -44, x0 + 20 + 104 * q, 44, stroke(WHT, 9, .5 * math.sin(math.pi * q)))
    K.rrect(c, -46, -62, 92, 124, 14, fill((0, 0, 0), shader=lin((-46, -62), (46, 62), (255, 224, 120), (190, 118, 30))))
    for a, b in ((-46, -20), (-46, 22)):
        c.drawLine(a + 6, b, 40, b + 6, stroke((140, 84, 20), 4, .6))
    K.rrect(c, -46, -62, 92, 124, 14, stroke((255, 240, 190), 5))
    c.drawLine(0, 62, 0, 92, stroke((206, 214, 226), 10))
    c.drawPath(path(("m", -58, 116), ("q", 0, 46, 58, 116)), fill((0, 0, 0), shader=lin((-58, 0), (58, 0), (255, 255, 255), (150, 164, 188))))
    c.drawOval(skia.Rect.MakeXYWH(-58, 104, 116, 26), fill((196, 206, 224)))
    c.drawLine(0, 116, 0, 146, stroke((230, 236, 246), 6))
    c.drawCircle(0, 148, 9, fill((255, 80, 70)))
    c.drawLine(-20, -62, -34, -108, stroke((206, 214, 226), 6))
    c.drawCircle(-34, -110, 9, fill((255, 80, 70)))
    if math.sin(t * 6) > 0:
        glow(c, -34, -110, 44, (255, 80, 70), .9)
    c.restore()


def plane(c, x, y, t, u):
    for k in range(6):
        px = (k * 230 + 60 * t * (1 + k % 3)) % (W + 400) - 200
        c.drawOval(skia.Rect.MakeXYWH(px, y + 190 + 46 * (k % 3), 330, 84), fill(WHT, .5, 20))
    c.drawLine(-20, y + 118, x - 330, y + 78, stroke(WHT, 14, .35))
    jet(c, x + 10 + 40 * (u - .5), y - 40 + 8 * math.sin(t * 2), 800, -7 + math.sin(t * 1.3), t)


def limb(c, x, y, t, u):
    """dharti ka mudta kinara"""
    cy = y + 1330
    for r, a in ((1330, .20), (1290, .3), (1250, .5)):
        c.drawCircle(x - 50, cy, r, fill((90, 180, 255), a, 26))
    c.drawCircle(x - 50, cy, 1225, fill((0, 0, 0), shader=skia.GradientShader.MakeRadial(skia.Point(x - 50, cy), 1225, [col((10, 40, 90)), col((22, 92, 170)), col((120, 200, 250))], [0, .93, 1])))
    r = random.Random(5)
    for _ in range(26):
        g = r.uniform(-.42, .42)
        d = 1225 - r.uniform(20, 220)
        c.save()
        c.translate(x - 50 + d * math.sin(g + t * .004), cy - d * math.cos(g))
        c.rotate(math.degrees(g))
        c.drawOval(skia.Rect.MakeXYWH(-90, -10, r.uniform(90, 240), r.uniform(12, 30)), fill(WHT, .55, 7))
        c.restore()


def orbit(n, r=330, size=170, speed=.35, still=False):
    def f(c, x, y, t, u):
        globe("earth", 150, grow=0)(c, x, y, t, u)
        c.drawOval(skia.Rect.MakeXYWH(x - r, y - r * .86, 2 * r, 1.72 * r), stroke((140, 210, 255), 4, .6, dash=(16, 14)))
        for k in range(n):
            g = (.35 if n == 1 else -1.2) + k * 2 * math.pi / n + (0 if still else t * speed)
            sx, sy = x + r * math.cos(g), y + r * .86 * math.sin(g)
            q = (t * .9 + k * .3) % 1
            c.drawLine(sx, sy, lerp(sx, x, q), lerp(sy, y, q), stroke(YEL, 4, .5 * (1 - q)))
            sat(c, sx, sy, size * 1.25, -18 + 8 * math.sin(t + k), t + k)
    return f


def lonely(c, x, y, t, u):
    globe("earth", 210 - 150 * u, grow=0)(c, x, y + 60 * u, t, u)


def drift(c, x, y, t, u):
    photo("rise", 1300)(c, x, y, t, u)
    k = clamp((u - .3) / .4)
    if k > 0:
        text(c, x, y + 330, "हर साल 3.8 सेंटीमीटर दूर", 58, YEL, sw=9, a=k)


# dharti ke andar
LAY = [(1.0, (104, 82, 60)), (.985, (150, 62, 30)), (.80, (196, 78, 26)), (.55, (240, 140, 36)), (.38, (255, 196, 70)), (.19, (255, 244, 200))]


def cutaway(c, x, y, t, u):
    R = 370
    globe("earth", R, grow=0)(c, x, y, t * .3, u)
    k = 84 * out3(u * 2.2)                                       # tukda khulta hai
    for q, cl in LAY:
        rr = R * q
        c.drawArc(skia.Rect.MakeXYWH(x - rr, y - rr, 2 * rr, 2 * rr), -90 + 46 - k / 2, k, True, fill(cl))
    glow(c, x + 14, y - 14, 170 + 12 * math.sin(t * 4), (255, 220, 120), .9)
    c.drawCircle(x, y, 70 * out3(u * 2), fill((255, 236, 170)))


def rocks(c, y0, y1, seed, base, n=46):
    r = random.Random(seed)
    for _ in range(n):
        x, y, s = r.uniform(-20, W), r.uniform(y0, y1), r.uniform(18, 76)
        g = r.uniform(.72, 1.3)
        pts = [(x + s * r.uniform(.6, 1) * math.cos(a), y + s * .7 * r.uniform(.6, 1) * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 8)[:-1]]
        c.drawPath(K.poly(pts), fill([min(255, int(v * g)) for v in base], .55))


def mine(c, x, y, t, u):
    c.drawRect(skia.Rect.MakeXYWH(-10, y - 480, W + 20, 960), fill((66, 50, 40)))
    rocks(c, y - 460, y + 460, 2, (96, 74, 58))
    c.drawPath(path(("m", -20, y + 210), ("l", -20, y - 60), ("c", 120, y - 210, W - 120, y - 210, W + 20, y - 60), ("l", W + 20, y + 210)), fill((24, 17, 14)))
    for k in range(5):
        px = 60 + k * 240
        c.drawLine(px, y + 210, px, y - 100 - 40 * math.sin(k * .8), stroke((120, 84, 50), 24))
        c.drawCircle(px + 120, y - 104, 13, fill((255, 236, 170)))
        glow(c, px + 120, y - 100, 170, (255, 206, 110), .7)
    c.drawLine(-10, y + 206, W + 10, y + 206, stroke((130, 120, 112), 10))
    r = random.Random(8)
    for k in range(40):
        gx, gy = r.uniform(140, W), y + r.choice([-1, 1]) * r.uniform(225, 320)
        c.drawCircle(gx, gy, r.uniform(4, 10), fill((255, 206, 60), .6 + .4 * math.sin(t * 4 + k)))
    art(c, t, "kudaal", x + 90, y + 70, 240, rot=-14 + 26 * math.sin(t * 6))


def icy(c, x, y, t, u):
    mine(c, x + 3000, y, t, u)
    thermo(c, x - 130, y - 20, t, clamp(u * 2) * .62, "60°C")
    for k in range(9):
        q = (t * .55 + k / 9) % 1
        art(c, t, "baraf", x + 150 + 110 * math.sin(k * 2.4), y - 330 + 560 * q, 104, a=clamp(4 * q) * clamp(5 * (1 - q)), rot=90 * q + 40 * k)


def thermo(c, x, y, t, lv, s, cl=(255, 70, 50), h=430):
    K.rrect(c, x - 38, y - h / 2, 76, h, 38, fill((236, 242, 250)))
    c.drawCircle(x, y + h / 2 + 18, 68, fill((236, 242, 250)))
    c.drawCircle(x, y + h / 2 + 18, 50, fill(cl))
    top = y + h / 2 - (h - 40) * clamp(lv)
    K.rrect(c, x - 18, top, 36, y + h / 2 + 18 - top, 18, fill(cl))
    glow(c, x, y + h / 2 + 18, 170, cl, .5 + .2 * math.sin(t * 6))
    if s:
        text(c, x, y - h / 2 - 66, s, 96, YEL, sw=11)


def bore(c, x, y, t, u):
    c.drawRect(skia.Rect.MakeXYWH(-10, y - 480, W + 20, 960), fill((74, 48, 36)))
    rocks(c, y - 460, y + 460, 4, (112, 74, 54))
    d = y - 360 + 520 * out3(u * 1.4)
    c.drawRect(skia.Rect.MakeLTRB(x - 16, y - 360, x + 16, d), fill((16, 10, 8)))
    c.drawLine(x, y - 360, x, d - 20, stroke((170, 178, 190), 12))
    sh = 5 * math.sin(t * 60) * (u < .7)
    c.drawPath(K.poly([(x - 34 + sh, d - 40), (x + 34 + sh, d - 40), (x + sh, d + 34)]), fill((206, 212, 224)))
    glow(c, x, d + 20, 200, (255, 110, 40), .9)
    thermo(c, x + 300, y - 10, t, .3 + .5 * clamp(u * 1.6), "180°C", h=330)
    if u > .72:
        art(c, t, "cross", x, d - 10, 150 * out3((u - .72) / .12))


def crust(c, x, y, t, u):
    ys = [y - 480, y - 60, y + 480]
    c.drawRect(skia.Rect.MakeLTRB(-10, ys[0], W + 10, ys[1] + 30), fill((0, 0, 0), shader=lin((0, ys[0]), (0, ys[1]), (118, 92, 68), (92, 58, 40))))
    rocks(c, ys[0], ys[1] - 40, 6, (140, 108, 80), 30)
    b = [("m", -10, ys[1])] + [("l", k * 40, ys[1] + 16 * math.sin(k * .7)) for k in range(29)] + [("l", W + 10, ys[2]), ("l", -10, ys[2])]
    c.drawPath(path(*b), fill((0, 0, 0), shader=lin((0, ys[1]), (0, ys[2]), (214, 84, 26), (150, 40, 12))))
    c.drawPath(path(*b[:-2], close=False), stroke((255, 190, 90), 9))
    text(c, x + 40, y - 210, "पपड़ी", 92, WHT, sw=10)
    text(c, x + 40, y + 180, "मैंटल", 104, YEL, sw=11)


def flow(cl=((255, 150, 50), (255, 96, 26)), speed=60, label=None, wavy=46):
    def f(c, x, y, t, u):
        for k in range(9):
            yy = y - 380 + k * 95
            b = skia.PathBuilder()
            b.moveTo(-60, yy)
            for i in range(0, W + 121, 40):
                b.lineTo(i - 60, yy + wavy * math.sin(i * .006 + k * .8 + t * speed / 60))
            p = b.detach()
            c.drawPath(p, stroke(cl[k % 2], 60, .30))
            c.drawPath(p, stroke((255, 226, 150), 5, .55, dash=None))
            for j in range(4):
                i = (j * 300 + t * speed * (2 + k % 3)) % (W + 120)
                glow(c, i - 60, yy + wavy * math.sin(i * .006 + k * .8 + t * speed / 60), 60, (255, 220, 120), .8)
        if label:
            text(c, x, y, label, 100, WHT, sw=12)
    return f


def magnet(c, x, y, t, u):
    for s in (-1, 1):
        for k in range(5):
            w, h = 120 + k * 78, 200 + k * 66
            c.drawOval(skia.Rect.MakeLTRB(min(x, x + s * w), y - h, max(x, x + s * w), y + h), stroke((110, 200, 255), 6, .85 - k * .12, dash=(34, 16)))
    for k in range(12):                                         # suraj ki hawa mud jaati hai
        q = (t * .5 + k / 12) % 1
        px, off = lerp(-40, W + 60, q), (k % 6 - 2.5) * 120
        py = y + off + (1 if off > 0 else -1) * 260 * math.exp(-((px - x) / 260) ** 2)
        c.drawLine(px - 60, py, px, py, stroke((255, 180, 60), 8, .85))
    globe("earth", 170, grow=0)(c, x, y, t, u)


def core(c, x, y, t, u):
    glow(c, x, y, 620 + 20 * math.sin(t * 3), (255, 150, 40), 1)
    c.drawCircle(x, y, 300, fill((0, 0, 0), shader=K.rgrad(x - 90, y - 110, 460, [(0, (255, 252, 224)), (.4, (255, 206, 90)), (1, (206, 84, 10))])))
    r = random.Random(3)
    for _ in range(26):
        g, d = r.uniform(0, 6.28), 290 * math.sqrt(r.random())
        c.drawCircle(x + d * math.cos(g + t * .12), y + d * math.sin(g + t * .12), r.uniform(8, 30), fill((180, 70, 10), .22, 5))


def center(c, x, y, t, u):
    core(c, x, y, t, u)
    for k in range(8):
        g = k * math.pi / 4 + t * .4
        q = 470 - 60 * abs(math.sin(t * 3))
        c.save()
        c.translate(x + q * math.cos(g), y + q * math.sin(g))
        c.rotate(math.degrees(g) + 180)
        c.drawPath(K.poly([(-40, -9), (4, -9), (4, -24), (40, 0), (4, 24), (4, 9), (-40, 9)]), fill(WHT, .9))
        c.restore()


def tiny(c, x, y, t, u):
    x0, y0, y1 = x, y - 330, y + 330
    c.drawLine(x0, y0, x0, y1, stroke((255, 170, 70), 90, .5))
    c.drawLine(x0, y0, x0, y0 + 660 * out3(u * 1.6), stroke((255, 210, 110), 90))
    c.drawLine(x0 - 45, y0 + 2, x0 + 45, y0 + 2, stroke((60, 230, 160), 9))
    text(c, x0 - 195, y0 + 6, "हमारा छेद", 58, (90, 240, 180), sw=9)
    text(c, x0 - 195, y0 + 80, "12 किमी", 58, (90, 240, 180), sw=9)
    text(c, x0 + 230, y1 - 60, "केंद्र", 70, YEL, sw=9)
    text(c, x0 + 230, y1 + 16, "6,371 किमी", 58, YEL, sw=9)


# sharir
def cell(c, x, y, s, rot, a=1.0):
    if teen(c, 0, "khoon", x, y, 2 * s, a, rot, roop=int(s * 7) % 4 if s < 200 else 0):
        return
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(1, .62)
    c.drawCircle(0, 0, s, fill((0, 0, 0), a, shader=K.rgrad(-s * .3, -s * .4, s * 1.5, [(0, (255, 112, 100)), (.6, (210, 30, 40)), (1, (130, 8, 24))])))
    c.drawCircle(0, 0, s * .5, fill((130, 8, 24), .62 * a, s * .12))
    c.restore()


def cells(n=26, big=1.0, seed=1):
    def f(c, x, y, t, u):
        r = random.Random(seed)
        for k in range(n):
            s = r.uniform(34, 96) * big
            px = (r.uniform(0, W + 300) + t * (80 + s * 1.5)) % (W + 300) - 150
            cell(c, px, y + r.uniform(-390, 390) + 14 * math.sin(t * 2 + k), s, 30 * t + 50 * k, .55 + .45 * s / (96 * big))
    return f


def pulse(hx, size, bpm=72, halo=(255, 80, 90)):
    def f(c, x, y, t, u):
        q = (t * bpm / 60) % 1
        k = 1 + .10 * math.exp(-((q - .12) / .07) ** 2) + .05 * math.exp(-((q - .36) / .07) ** 2)
        glow(c, x, y, size * k, halo, .7)
        art(c, t, hx, x, y, size * k)
        pts = [(140 + i * 9, y + 420 - (95 * math.exp(-(((i * 9 / 230 - t * 1.2) % 1 - .5) / .035) ** 2) - 34 * math.exp(-(((i * 9 / 230 - t * 1.2) % 1 - .62) / .04) ** 2))) for i in range(104)]
        c.drawPath(K.poly(pts, False), stroke((255, 120, 120), 8, .9))
    return f


def lungs(c, x, y, t, u):
    b = 1 + .05 * math.sin(t * 2.4)
    glow(c, x, y - 40, 560, (255, 150, 170), .5)
    art(c, t, "phephde", x, y - 40, 620 * b)
    for k in range(16):
        q = (t * .5 + k / 16) % 1
        g = k * 2.4
        px, py = lerp(x, x + 230 * math.cos(g), q), lerp(y - 400, y + 40 + 170 * math.sin(g), q)
        c.drawCircle(px, py, 12, fill((150, 226, 255), .9 * math.sin(math.pi * q)))
    z = out3((u - .42) / .16)                                    # hawa ki thaili, paas se
    if z > 0 and teen(c, t, "hawa", x + 205, y + 235, 330 * z, rot=-24):
        c.drawCircle(x + 190, y + 240, 178 * z, stroke(WHT, 7, .85))


def stomach(c, x, y, t, u):
    glow(c, x, y, 540, (180, 230, 60), .45)
    art(c, t, "pet", x, y - 20, 600, rot=2 * math.sin(t * 3))
    if "pet" in docu3d.BANI:                                     # tezaab ke bulbule
        for k in range(18):
            q = (t * .45 + k * .29) % 1
            c.drawCircle(x + 330 * math.sin(k * 2.4), y + 330 - 620 * q, 9 + 7 * (k % 3), stroke((216, 250, 110), 5, .85 * math.sin(math.pi * q)))


def gut(c, x, y, t, u):
    """aant khul kar lambi: do manzil ka ghar"""
    k = out3(u * 1.5)
    if "makaan" not in docu3d.KHARAB and teen(c, t, "makaan", x + 190, y + 350, 450, anchor="b", by="h"):
        teen(c, t, "aant", x - 40, y - 230, 430)
        for px, w_, cl in ((x - 130, 44, (240, 130, 130)), (x - 136, 10, (255, 180, 176))):
            c.drawLine(px, y + 350, px, y + 350 - 450 * k, stroke(cl, w_))      # aant ki lambai = ghar ki unchai
        text(c, x + 300, y - 220, "6 मीटर", 92, YEL, sw=10, a=clamp((u - .3) * 5))
        return
    art(c, t, "aant", x - 190, y - 10, 400, rot=2 * math.sin(t * 2))
    c.drawLine(x + 110, y + 330, x + 110, y + 330 - 660 * k, stroke((240, 130, 130), 44))
    c.drawLine(x + 104, y + 330, x + 104, y + 330 - 660 * k, stroke((255, 180, 176), 10))
    K.rrect(c, x + 180, y - 330, 250, 660, 10, fill((236, 214, 180)))
    for f in range(2):
        yy = y - 330 + 330 * f
        c.drawRect(skia.Rect.MakeXYWH(x + 168, yy, 274, 22), fill((168, 92, 58)))
        for w in range(2):
            K.rrect(c, x + 212 + w * 106, yy + 100, 76, 100, 8, fill((92, 170, 214)))
    text(c, x - 170, y - 300, "6 मीटर", 84, YEL, sw=10, a=clamp((u - .3) * 5))


def bone(c, x, y, t, u):
    art(c, t, "haddi", x, y - 30, 740, rot=16 if "haddi" in docu3d.BANI else 24)
    glow(c, x, y, 380, (255, 90, 80), .7)
    r = random.Random(2)
    for k in range(20):
        q = (t * .55 + k / 20) % 1
        g = r.uniform(0, 6.28)
        cell(c, x + 470 * q * math.cos(g), y + 400 * q * math.sin(g), 12 + 38 * q, 200 * q + 40 * k, clamp(5 * q) * clamp(4 * (1 - q)))


def nerve(c, x, y, t, u):
    if "nas" not in docu3d.KHARAB:                               # ek asli nas, uske andar daudta sandesh
        for k, (px, py, s, ro) in enumerate(((x + 330, y - 250, 320, 150), (x - 300, y + 330, 300, -40))):
            teen(c, t, "nas", px, py, s, .55, ro)
        if teen(c, t, "nas", x, y - 40, 820):
            for k in range(3):
                q = (t * 1.1 + k / 3) % 1
                yy = y - 110 + 440 * q
                glow(c, x, yy, 120, (255, 236, 120), 1 - q * .4)
                c.drawCircle(x, yy, 14, fill((255, 250, 210)))
            r = random.Random(3)
            for k in range(9):
                g = r.uniform(3.3, 6.1)
                q = (t * 1.3 + k * .31) % 1
                glow(c, x + 330 * (1 - q) * math.cos(g), y - 110 + 330 * (1 - q) * math.sin(g), 60, (255, 236, 120), q)
            return
    r = random.Random(7)
    N = [(150, 700), (560, 820), (930, 690), (330, 1110), (760, 1130), (1010, 1000), (120, 1290), (600, 1330)]
    N = [(a, b - CY + y) for a, b in N]
    for i, (a, b) in enumerate(N):
        for j in range(i + 1, len(N)):
            p, q = N[j]
            if math.hypot(a - p, b - q) > 480:
                continue
            m = ((a + p) / 2 + r.uniform(-60, 60), (b + q) / 2 + r.uniform(-60, 60))
            c.drawPath(path(("m", a, b), ("q", *m, p, q), close=False), stroke((90, 130, 220), 13, .8))
            k = (t * 1.6 + i * .31 + j * .17) % 1
            sx = (1 - k) ** 2 * a + 2 * k * (1 - k) * m[0] + k * k * p
            sy = (1 - k) ** 2 * b + 2 * k * (1 - k) * m[1] + k * k * q
            glow(c, sx, sy, 80, (255, 236, 120), 1)
            c.drawCircle(sx, sy, 11, fill((255, 250, 210)))
    for i, (a, b) in enumerate(N):
        for g in range(7):
            c.drawLine(a, b, a + 78 * math.cos(g * .9 + i), b + 78 * math.sin(g * .9 + i), stroke((120, 160, 240), 11))
        c.drawCircle(a, b, 44, fill((0, 0, 0), shader=K.rgrad(a - 12, b - 14, 62, [(0, (214, 230, 255)), (1, (92, 126, 226))])))
        c.drawCircle(a, b, 15, fill((46, 56, 140)))


def brain(c, x, y, t, u):
    glow(c, x, y - 30, 560, (255, 170, 210), .6 + .2 * math.sin(t * 5))
    art(c, t, "dimaag", x, y - 30, 600)
    r = random.Random(4)
    for k in range(12):
        a = clamp(math.sin(t * 5 + k * 1.9)) ** 3
        glow(c, x + r.uniform(-210, 210), y - 30 + r.uniform(-170, 150), 70, (255, 244, 150), a)


def human(c, x, y, t, u):
    glow(c, x, y, 620, (255, 120, 120), .45)
    art(c, t, "shareer", x, y - 20, 800)


# suraj
def sun(r=420, dx=0, dy=0):
    def f(c, x, y, t, u):
        x, y = x + dx, y + dy
        glow(c, x, y, r * 1.8, (255, 150, 40), .95)
        c.drawCircle(x, y, r, fill((0, 0, 0), shader=K.rgrad(x, y, r, [(0, (255, 246, 190)), (.55, (255, 190, 60)), (.9, (250, 116, 16)), (1, (214, 66, 6))])))
        c.save()
        pb = skia.PathBuilder()
        pb.addCircle(x, y, r)
        c.clipPath(pb.detach(), True)
        q = random.Random(9)
        for k in range(110):                                    # dane-dane sataah
            g, d = q.uniform(0, 6.28), r * math.sqrt(q.random())
            c.drawCircle(x + d * math.cos(g + .05 * t), y + d * math.sin(g + .05 * t), q.uniform(.03, .10) * r, fill(q.choice([(255, 240, 160), (226, 84, 6)]), .16 + .12 * math.sin(t * 2 + k), r * .02))
        c.restore()
        for k in range(5):                                      # lapatein
            g = k * 1.26 + .4
            s = r * (.16 + .05 * math.sin(t * 1.5 + k))
            c.save()
            c.translate(x + r * .97 * math.cos(g), y + r * .97 * math.sin(g))
            c.rotate(math.degrees(g) + 90)
            b = skia.Rect.MakeXYWH(-s * .8, -s * .8, 1.6 * s, 1.6 * s)
            for w_, a_, cl in ((.13, .28, (255, 90, 20)), (.06, .55, (255, 130, 40)), (.02, .9, (255, 214, 130))):
                c.drawArc(b, 180, 180, False, stroke(cl, r * w_, a_))
            c.restore()
    return f


def suncount(c, x, y, t, u):
    sun(400, -10, 0)(c, x, y, t, u)
    globe("earth", 9, grow=0)(c, x + 330, y - 380, t, u)
    text(c, x + 330, y - 440, "धरती", 44, (190, 226, 255), sw=6)
    k = int(1300000 * clamp((u - .3) / .55))
    if k:
        text(c, x - 10, y, f"{k // 100000},{k // 1000 % 100:02d},{k % 1000:03d}" if k >= 100000 else f"{k:,}", 130, WHT, sw=14, sc=(120, 40, 0))


def lightray(c, x, y, t, u):
    sun(210, -230, -330)(c, x, y, t, u)
    globe("earth", 90, grow=0)(c, x + 270, y + 300, t, u)
    q = clamp(u * 1.15)
    x0, y0, x1, y1 = x - 90, y - 190, x + 215, y + 230
    c.drawLine(x0, y0, x1, y1, stroke((255, 236, 160), 5, .3, dash=(12, 18)))
    c.drawLine(x0, y0, lerp(x0, x1, q), lerp(y0, y1, q), stroke((255, 240, 170), 12))
    glow(c, lerp(x0, x1, q), lerp(y0, y1, q), 120, (255, 244, 190), 1)
    m = int(500 * q)
    text(c, x + 220, y - 150, f"{m // 60}:{m % 60:02d}", 150, YEL, sw=12)
    text(c, x + 220, y - 50, "मिनट", 56, WHT, sw=8)


def daynight(c, x, y, t, u):
    globe("mercury", 310, (255, 220, 170))(c, x, y - 40, t, u)
    c.save()
    pb = skia.PathBuilder()
    pb.addCircle(x, y - 40, 330)
    c.clipPath(pb.detach(), True)
    c.drawRect(skia.Rect.MakeXYWH(x - 340, y - 380, 340, 690), fill((255, 120, 30), .32))
    c.drawRect(skia.Rect.MakeXYWH(x, y - 380, 350, 690), fill((8, 24, 80), .72))
    c.restore()
    text(c, x - 170, y - 40, "430°C", 104, (255, 220, 90), sw=12)
    text(c, x + 170, y - 40, "-180°C", 94, (150, 214, 255), sw=12, a=clamp((u - .45) * 6))


def rays(c, x, y, t, u):
    sun(330, 0, -80)(c, x, y, t, u)
    for k in range(22):
        g = k * math.pi / 11 + t * .1
        q = (t * .8 + k * .37) % 1
        a, b = 360 + 420 * q, 430 + 520 * q
        c.drawLine(x + a * math.cos(g), y - 80 + a * math.sin(g), x + b * math.cos(g), y - 80 + b * math.sin(g), stroke((255, 220, 130), 9, .8 * (1 - q)))


def probe(c, x, y, t, s=1.0):
    """suraj wali machine: safed dhaal aage"""
    c.save()
    c.translate(x + 2 * math.sin(t * 40), y + 7 * math.sin(t * 1.9))
    c.scale(s, s)
    for k in (-1, 1):
        K.rrect(c, k * 104 - 44, -10, 88, 40, 6, fill((40, 70, 140)))
        c.drawLine(k * 60, 10, k * 148, 10, stroke((150, 180, 230), 3, .8))
    K.rrect(c, -44, -36, 88, 120, 12, fill((0, 0, 0), shader=lin((-44, 0), (44, 0), (214, 176, 90), (150, 110, 40))))
    c.drawLine(0, 84, 0, 150, stroke((190, 196, 206), 6))
    c.drawOval(skia.Rect.MakeXYWH(-120, -88, 240, 60), fill((236, 240, 246)))
    c.drawOval(skia.Rect.MakeXYWH(-120, -96, 240, 56), fill((255, 214, 150)))
    glow(c, 0, -80, 190, (255, 190, 90), .9)
    c.restore()


def parker(fast=False):
    def f(c, x, y, t, u):
        sun(620, 0, -560)(c, x, y, t, u)
        if fast:
            for k in range(16):
                q = (t * 2.4 + k * .61) % 1
                yy = y - 60 + 30 * k
                c.drawLine(W * (1.1 - 1.3 * q), yy, W * (1.1 - 1.3 * q) + 190, yy, stroke(WHT, 6, .5))
        probe(c, x, y + 230, t, 1.35)
    return f


def corona(c, x, y, t, u):
    for k in range(70):
        g = k * 2 * math.pi / 70 + .02 * math.sin(t + k)
        L = 300 + 190 * (.5 + .5 * math.sin(k * 2.3 + t * 1.4))
        c.drawLine(x + 250 * math.cos(g), y + 250 * math.sin(g), x + (250 + L) * math.cos(g), y + (250 + L) * math.sin(g), stroke((255, 226, 170), 15, .20))
    glow(c, x, y, 720, (255, 220, 170), .8)
    c.drawCircle(x, y, 262, fill((12, 8, 14)))
    c.drawCircle(x, y, 262, stroke((255, 244, 220), 9))


def surface(c, x, y, t, u):
    sun(1500, 0, 1330)(c, x, y, t, u)
    for k in range(3):
        s = 130 + 30 * k + 14 * math.sin(t * 2 + k)
        for w_, a_, cl in ((84, .22, (255, 90, 20)), (44, .5, (255, 130, 40)), (14, .9, (255, 220, 140))):
            c.drawArc(skia.Rect.MakeXYWH(x - 330 + k * 270 - s / 2, y - 200 + 36 * abs(k - 1) - s * .7, s * 1.3, s * 1.9), 180, 180, False, stroke(cl, w_, a_))


def furnace(c, x, y, t, u):
    R = 400
    glow(c, x, y, 760, (255, 150, 40), .9)
    if teen(c, t, "suraj-andar", x, y, 2 * R):
        glow(c, x, y - 20, 330 + 30 * math.sin(t * 8), (255, 250, 214), .9)
        return
    sun(R)(c, x, y, t, u)
    c.drawArc(skia.Rect.MakeXYWH(x - R, y - R, 2 * R, 2 * R), -100, 100, True, fill((150, 30, 0)))
    for q, cl in ((.96, (226, 84, 10)), (.7, (250, 140, 30)), (.42, (255, 206, 90)), (.24, (255, 250, 226))):
        c.drawArc(skia.Rect.MakeXYWH(x - R * q, y - R * q, 2 * R * q, 2 * R * q), -100, 100, True, fill(cl))
    glow(c, x + 20, y - 20, 300 + 30 * math.sin(t * 8), (255, 255, 230), 1)


# everest
def trilo(c, x, y, s, rot, cl=(196, 180, 150), dk=(96, 84, 70)):
    """trilobite: karodon saal purana samudri jeev"""
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(s, s)
    c.drawPath(path(("m", -86, -52), ("c", -84, -128, 84, -128, 86, -52), ("l", 98, 8), ("c", 60, -20, -60, -20, -98, 8)), fill(cl))
    for k in range(9):
        w = 84 - 5.6 * k - (k > 6) * 8
        for d in (-1, 1):
            c.drawPath(path(("m", d * 22, -34 + 17 * k), ("c", d * w * .7, -38 + 17 * k, d * w, -26 + 17 * k, d * (w + 6), -6 + 17 * k), close=False), stroke(cl, 13))
        K.rrect(c, -21, -40 + 17 * k, 42, 15, 7, fill(mixc(cl, dk, .25)))
    c.drawOval(skia.Rect.MakeXYWH(-46, 100, 92, 44), fill(cl))
    c.drawOval(skia.Rect.MakeXYWH(-32, -106, 64, 70), fill(mixc(cl, dk, .25)))
    for d in (-1, 1):
        c.drawOval(skia.Rect.MakeXYWH(d * 54 - 14, -82, 28, 22), fill(dk))
    c.restore()


def lily(c, x, y, h, t, cl=(214, 190, 150)):
    """crinoid: samudri lily"""
    n = 12
    P = [(x + 26 * (k / n) ** 2 * math.sin(t * 1.4 + x), y - h * k / n) for k in range(n + 1)]
    c.drawPath(K.poly(P, False), stroke(mixc(cl, (80, 60, 50), .3), 13))
    for a, b in P:
        c.drawCircle(a, b, 9, fill(cl))
    for k in range(7):
        g = -math.pi / 2 + (k - 3) * .34 + .1 * math.sin(t * 1.8 + k)
        hx, hy = P[-1]
        c.drawPath(path(("m", hx, hy), ("q", hx + 50 * math.cos(g) * 1.6, hy + 40 * math.sin(g), hx + 100 * math.cos(g), hy + 110 * math.sin(g)), close=False), stroke(cl, 9))


def ammonite(c, x, y, t, u):
    glow(c, x, y, 520, (120, 200, 255), .4)
    r = random.Random(6)
    pts = [(x + 350 * (1 + .09 * r.uniform(-1, 1)) * math.copysign(abs(math.cos(g)) ** .7, math.cos(g)), y + 330 * (1 + .09 * r.uniform(-1, 1)) * math.copysign(abs(math.sin(g)) ** .7, math.sin(g))) for g in np.linspace(0, 2 * math.pi, 17)[:-1]]
    c.drawPath(K.poly([(a, b + 22) for a, b in pts]), fill((40, 40, 50), .5, 16))
    c.drawPath(K.poly(pts), fill((0, 0, 0), shader=lin((0, y - 320), (0, y + 320), (164, 158, 150), (96, 90, 88))))
    for _ in range(70):
        c.drawCircle(x + r.uniform(-280, 280), y + r.uniform(-260, 260), r.uniform(2, 8), fill((60, 56, 56), .35))
    trilo(c, x - 96, y - 40, 1.75, -16, (202, 186, 156), (84, 74, 64))
    trilo(c, x + 170, y + 150, .8, 34, (190, 174, 146), (84, 74, 64))
    for k in range(9):
        c.drawOval(skia.Rect.MakeXYWH(x + 150 + 7 * k, y - 236 + 27 * k, 40, 24), fill((214, 202, 178)))
        c.drawOval(skia.Rect.MakeXYWH(x + 164 + 7 * k, y - 230 + 27 * k, 12, 11), fill((110, 100, 90)))


def ridge(c, y, pts, cl0, cl1, snow=True):
    P = [(px, y + py) for px, py in pts]
    c.drawPath(path(("m", *P[0]), *[("l", *p) for p in P[1:]], ("l", W + 40, y + 700), ("l", -40, y + 700)), fill((0, 0, 0), shader=lin((0, y - 260), (0, y + 520), cl0, cl1)))
    if snow:
        for i in range(1, len(P) - 1):
            if P[i][1] < P[i - 1][1] and P[i][1] < P[i + 1][1]:
                (a, b), (l, m), (r, q) = P[i], P[i - 1], P[i + 1]
                c.drawPath(K.poly([(a, b), (lerp(a, r, .4), lerp(b, q, .4)), (lerp(a, r, .18), lerp(b, q, .28)), (a + 6, lerp(b, q, .44)), (lerp(a, l, .16), lerp(b, m, .26)), (lerp(a, l, .4), lerp(b, m, .4))]), fill((250, 252, 255)))


FAR = [(-40, 160), (120, -60), (240, 60), (420, -170), (600, 40), (760, -110), (900, 30), (1120, -40)]
NEAR = [(-40, 330), (180, 130), (330, 260), (640, -250), (860, 120), (960, 40), (1120, 260)]


def camp(c, x, y, t, u):
    ridge(c, y - 60, NEAR, (150, 176, 214), (60, 84, 130))
    c.drawRect(skia.Rect.MakeXYWH(-10, y + 200, W + 20, 460), fill((0, 0, 0), shader=lin((0, y + 200), (0, y + 560), (226, 236, 248), (150, 176, 210))))
    for k, (px, s) in enumerate(((300, 190), (560, 260), (840, 200))):
        art(c, t, "tambu", px, y + 250 + 14 * (k % 2), s)


def icefall(c, x, y, t, u):
    r = random.Random(12)
    for k in range(34):
        yy = (r.uniform(0, 860) + t * 16) % 860 - 430
        px, s = r.uniform(120, W), r.uniform(70, 170)
        h = s * r.uniform(.8, 1.5)
        c.save()
        c.translate(px, y + yy)
        c.rotate(r.uniform(-14, 14))
        c.drawPath(K.poly([(-s / 2, h / 2), (-s * .42, -h * .4), (-s * .05, -h / 2), (s * .46, -h * .34), (s / 2, h / 2)]), fill((0, 0, 0), shader=lin((0, -h / 2), (0, h / 2), (240, 250, 255), (112, 178, 222))))
        c.drawPath(K.poly([(s * .1, -h * .47), (s * .46, -h * .34), (s / 2, h / 2), (s * .2, h / 2)]), fill((70, 130, 190), .5))
        c.restore()


def ladder(c, x, y, t, u):
    for s in (-1, 1):
        e = [(x + s * (150 + 26 * math.sin(k * 1.3)), y - 480 + k * 120) for k in range(9)]
        edge = -20 if s < 0 else W + 20
        c.drawPath(K.poly([(edge, y - 480)] + e + [(edge, y + 480)]), fill((0, 0, 0), shader=lin((edge, 0), (x + s * 150, 0), (236, 246, 255), (126, 186, 226))))
    c.drawRect(skia.Rect.MakeXYWH(x - 128, y - 520, 256, 1040), fill((4, 16, 44), .55, 20))
    for d in (-34, 34):
        c.drawLine(x - 250, y + d, x + 250, y + d, stroke((206, 212, 222), 13))
    for k in range(11):
        c.drawLine(x - 240 + k * 48, y - 34, x - 240 + k * 48, y + 34, stroke((170, 178, 192), 9))
    art(c, t, "climber", x - 200 + 330 * u, y - 116 - 12 * abs(math.sin(t * 4)), 230)


def storm(c, x, y, t, u):
    ridge(c, y + 60, NEAR, (120, 140, 186), (36, 50, 92))
    for k in range(46):
        q = (t * 1.7 + k * .377) % 1
        yy = y - 400 + (k * 97) % 800
        c.drawLine(W * (1.15 - 1.4 * q), yy, W * (1.15 - 1.4 * q) + 130, yy - 22, stroke(WHT, 5, .6))


def third(c, x, y, t, u):
    for k, (h, s, cl) in enumerate(((1, "नीचे", (110, 206, 255)), (1 / 3, "यहाँ", (255, 110, 90)))):
        px, hh, full = x - 210 + 400 * k, 520, 520 * h * out3(u * 1.8 - .4 * k)
        K.rrect(c, px - 95, y - 260, 190, hh, 60, fill(WHT, .16))
        K.rrect(c, px - 95, y + 260 - full, 190, full, min(60, full / 2), fill(cl))
        K.rrect(c, px - 95, y - 260, 190, hh, 60, stroke(WHT, 7, .8))
        text(c, px, y + 320, s, 66, WHT, sw=8)
    text(c, x, y - 330, "ऑक्सीजन", 76, YEL, sw=10)


def boil(c, x, y, t, u):
    glow(c, x, y + 160, 420, (255, 140, 50), .7)
    art(c, t, "aag", x, y + 215, 290)
    art(c, t, "ketli", x, y - 20, 440, rot=2 * math.sin(t * 14))
    for k in range(7):
        q = (t * .6 + k / 7) % 1
        c.drawCircle(x + 90 * math.sin(k * 2 + q * 3), y - 210 - 230 * q, 26 + 46 * q, fill(WHT, .4 * (1 - q), 14))
    text(c, x + 270, y + 230, "71°C", 112, YEL, sw=12)


def peak(flag=False):
    def f(c, x, y, t, u):
        glow(c, x + 40, y - 200, 520, (255, 220, 150), .6)
        ridge(c, y + 160, FAR, (150, 170, 214), (70, 92, 146))
        ridge(c, y + 40, [(-40, 420), (250, 170), (420, 60), (640, -300), (820, 60), (980, 240), (1120, 380)], (190, 210, 240), (56, 78, 126))
        if flag:
            art(c, t, "jhanda", 492, y - 262, 200, anchor="b", by="h", flip=True)
            for dx in (-66, 14):
                art(c, t, "climber", 640 + dx, y - 236, 190, anchor="b", by="h")
    return f


def sea(c, x, y, t, u):
    c.drawRect(skia.Rect.MakeXYWH(-10, y - 420, W + 20, 860), fill((0, 0, 0), shader=lin((0, y - 420), (0, y + 440), (34, 140, 190, .0), (20, 110, 170, 1), (8, 50, 100, 1), (8, 50, 100, 0))))
    c.drawPath(path(("m", -20, y + 290), ("c", 300, y + 240, 700, y + 330, W + 20, y + 270), ("l", W + 20, y + 470), ("l", -20, y + 470)), fill((0, 0, 0), shader=lin((0, y + 250), (0, y + 470), (150, 130, 96), (60, 60, 70))))
    for k, (px, h) in enumerate(((230, 330), (350, 230), (800, 260), (930, 380), (1030, 250))):
        lily(c, px, y + 300, h, t + k, ((236, 150, 130), (240, 206, 130), (206, 150, 220))[k % 3])
    trilo(c, x - 60 + 30 * t, y + 250, .95, 96, (206, 150, 90), (90, 54, 34))
    trilo(c, x + 180 - 26 * t, y + 345, .62, -84, (180, 130, 90), (80, 50, 34))
    trilo(c, x + 40 + 22 * math.sin(t * .8), y - 90 - 10 * t, 1.15, 24 + 8 * math.sin(t * 1.2), (214, 164, 104), (90, 54, 34))
    for k in range(16):
        q = (t * .18 + k * .37) % 1
        c.drawCircle(150 + (k * 173) % 880, y + 260 - 620 * q, 5 + 5 * (k % 3), stroke((200, 236, 255), 3, .7 * math.sin(math.pi * q)))


# samay
def pigeon(c, x, y, t, u):
    glow(c, x, y, 540, (255, 220, 150), .5)
    c.drawLine(x - 420, y + 210, x + 420, y + 210, stroke((60, 50, 50), 16))
    art(c, t, "kabootar", x, y + 216 - 26 * abs(math.sin(t * 5)), 420, anchor="b", flip=int(t * .7) % 2 == 1)
    if u > .55:
        art(c, t, "trex", x + 10, y - (390 if "kabootar" in docu3d.BANI else 230), 330 * out3((u - .55) / .2), a=.75)


def snowy(c, x, y, t, u):
    art(c, t, "mammoth", x + 30 * (u - .5), y - 10 + 6 * math.sin(t * 4), 640)
    r = random.Random(1)
    for k in range(60):
        c.drawCircle((r.uniform(0, W) + 60 * t) % W, y - 430 + (r.uniform(0, 860) + 150 * t) % 860, r.uniform(3, 9), fill(WHT, .85))


def ground(c, y, a, b):
    c.drawPath(path(("m", -20, y + 40), ("c", 300, y - 50, 760, y + 80, W + 20, y - 10), ("l", W + 20, y + 330), ("l", -20, y + 330)), fill((0, 0, 0), shader=lin((0, y), (0, y + 330), a, (*b, 0))))


def giza(c, x, y, t, u):
    glow(c, x + 250, y - 280, 330, (255, 220, 120), .9)
    c.drawCircle(x + 250, y - 280, 80, fill((255, 236, 170)))
    ground(c, y + 230, (232, 192, 112), (170, 120, 60))
    if teen(c, t, "pyramid", x + 20, y + 330, 940, anchor="b"):
        ground(c, y + 236, (232, 192, 112), (170, 120, 60))
        return
    for px, s in ((x - 40, 330), (x + 300, 170)):
        by = y + 250
        c.drawPath(K.poly([(px - s, by), (px, by - s * 1.25), (px + s * .28, by)]), fill((240, 200, 120)))
        c.drawPath(K.poly([(px + s * .28, by), (px, by - s * 1.25), (px + s, by)]), fill((176, 126, 62)))
        for k in range(1, 9):
            q = k / 9
            c.drawLine(px - s * q, by - s * 1.25 * (1 - q), px + s * .28 * q, by - s * 1.25 * (1 - q), stroke((190, 146, 76), 3, .7))


def cave(c, x, y, t, u):
    ground(c, y + 210, (92, 70, 54), (40, 30, 26))
    glow(c, x, y + 120, 560 + 20 * math.sin(t * 11), (255, 150, 50), .9)
    art(c, t, "aag", x, y + 280, 330, anchor="b")
    art(c, t, "gufa1", x - 260, y + 260, 430, anchor="b", by="h")
    art(c, t, "gufa2", x + 260, y + 260, 400, anchor="b", by="h")


def comet(c, x, y, t, u):
    q = smooth(u * 1.05)
    globe("earth", 300, grow=0)(c, x - 60, y + 180, t, u)
    px, py = lerp(x + 480, x + 90, q), lerp(y - 520, y - 40, q)
    for k in range(18):
        glow(c, px + 26 * k, py - 32 * k, 120 - 5 * k, (255, 150 - 4 * k, 40), .8 - .04 * k)
    if not teen(c, t, "ulka", px, py, 190, zinda=True):
        c.drawPath(K.poly([(px + 62 * math.cos(g) * (1 + .16 * math.sin(3 * g)), py + 56 * math.sin(g)) for g in np.linspace(0, 6.1, 11)]), fill((110, 84, 70)))
    if q > .97:
        glow(c, x + 90, y - 30, 700 * out3((u - .9) / .1), (255, 244, 210), 1)


def ashes(c, x, y, t, u):
    glow(c, x, y + 60, 640, (255, 80, 30), .6 + .2 * math.sin(t * 5))
    ground(c, y + 230, (60, 30, 26), (20, 10, 10))
    for k, (hx, dx, s) in enumerate((("lambi", -150, 470), ("trex", 200, 360))):
        art(c, t, hx, x + dx, y + 250, s * (1 - .1 * u), anchor="b", a=1 - .6 * u)
    r = random.Random(2)
    for k in range(50):
        c.drawCircle((r.uniform(0, W) + 30 * math.sin(t + k)) % W, y - 430 + (r.uniform(0, 800) + 110 * t) % 800, r.uniform(4, 12), fill((255, 150, 70) if k % 3 else (150, 140, 140), .8))


def jungle(hx, size, shake=0):
    def f(c, x, y, t, u):
        glow(c, x, y - 60, 620, (170, 240, 130), .4)
        for k, (px, s) in enumerate(((60, 460), (1010, 520), (300, 330))):
            art(c, t, "taad", px, y + 260, s, anchor="b", rot=3 * math.sin(t + k), by="h")
        ground(c, y + 230, (66, 120, 52), (24, 52, 30))
        st = abs(math.sin(t * 3.2))
        art(c, t, hx, x - 10 - 50 * u, y + 262 - 18 * st + shake * math.sin(t * 60) * (st < .15), size, anchor="b")
    return f


def first(c, x, y, t, u):
    """sabse purane dinosaur mein se ek: eoraptor, saath mein ande"""
    glow(c, x, y - 40, 620, (255, 220, 150), .45)
    ground(c, y + 230, (150, 104, 64), (84, 56, 40))
    if teen(c, t, "pehla", x - 10, y + 262 - 12 * abs(math.sin(t * 4)), 760, anchor="b"):
        teen(c, t, "anda", x + 250, y + 400, 250, anchor="b")
    else:
        ico("ghosla", 420, (255, 220, 150), dy=60)(c, x, y, t, u)


def bird(c, x, y, t, u):
    P = ((x + 30, y - 10, 560), (x - 130, y + 270, 270), (x - 60, y - 320, 400))
    if "gauraiya" not in docu3d.KHARAB:
        P = ((x + 120, y + 60, 430), (x - 160, y + 210, 320), (x - 40, y - 330, 560))
    for k, (px, py, s) in enumerate(P):
        glow(c, px, py, s, (255, 230, 160), .4)
        art(c, t, ("gauraiya", "kabootar", "baaz")[k], px, py + 18 * math.sin(t * 3 + k), s)


# chhoti duniya
def strand(c, x, y, t, u):
    """ek baal, bahut paas se: seedha dhaaga, upar chhilke"""
    c.save()
    c.translate(x, y)
    c.rotate(9)
    w = 175
    c.drawRect(skia.Rect.MakeLTRB(-w, -700, w, 700), fill((0, 0, 0), shader=skia.GradientShader.MakeLinear([skia.Point(-w, 0), skia.Point(w, 0)], [col((34, 20, 16)), col((120, 76, 50)), col((186, 128, 88)), col((104, 62, 42)), col((26, 15, 13))], [0, .28, .42, .7, 1])))
    c.clipRect(skia.Rect.MakeLTRB(-w, -700, w, 700), True)
    r = random.Random(4)
    for k in range(17):
        yy = -700 + ((k * 86 + 14 * t) % 1462)
        P = [(-w - 5 + j * 2 * (w + 5) / 12, yy + 40 * math.sin(j * .9 + k * 2.1) * .5 - 26 * math.cos((j / 6 - 1) * 1.4) + 9 * math.sin(j * 2.3 + k)) for j in range(13)]
        c.drawPath(K.poly(P, False), stroke((24, 13, 11), 9, .55))
        c.drawPath(K.poly([(a, b + 9) for a, b in P], False), stroke((236, 184, 140), 4, .32))
    c.restore()


def million(c, x, y, t, u):
    strand(c, x, y, t, u)
    k = out3(clamp((u - .25) / .5))
    n = 22
    for j in range(int(n * k)):
        c.drawCircle(x - 170 + j * 340 / n, y + 6 * math.sin(t * 4 + j), 9, fill((110, 230, 255)))
    if k > 0:
        text(c, x, y - 110, "10,00,000 परमाणु", 84, YEL, sw=12, a=k)


def onecell(c, x, y, t, u):
    cells(12, .55, 4)(c, x, y, t * .5, u)
    glow(c, x, y, 520, (255, 90, 90), .5)
    cell(c, x, y, 300, -18 + 6 * math.sin(t))


def bacteria(c, x, y, t, u):
    r = random.Random(5)
    for k in range(9):
        s = 1.0 if k == 0 else r.uniform(.3, .5)
        px, py = (x, y) if k == 0 else (r.uniform(170, 1000), y + r.choice([-1, 1]) * r.uniform(230, 390))
        if teen(c, t, "bacteria", px + 12 * math.sin(t + k), py + 10 * math.cos(t * 1.3 + k), 700 * s, rot=-16 + 50 * k + 7 * math.sin(t * 2 + k)):
            continue
        c.save()
        c.translate(px + 12 * math.sin(t + k), py + 10 * math.cos(t * 1.3 + k))
        c.rotate(-24 + 50 * k + 7 * math.sin(t * 2 + k))
        c.scale(s, s)
        for j in range(5):
            c.drawPath(path(("m", 210, -50 + 25 * j), ("c", 300, -110 + 40 * j + 30 * math.sin(t * 6 + j), 350, 40 + 10 * j, 440, -60 + 34 * j + 40 * math.sin(t * 6 + j)), close=False), stroke((120, 220, 120), 9, .85))
        K.rrect(c, -230, -100, 460, 200, 100, fill((0, 0, 0), shader=lin((0, -100), (0, 100), (190, 255, 150), (40, 150, 84))))
        c.drawOval(skia.Rect.MakeXYWH(-160, -76, 270, 46), fill(WHT, .4, 10))
        for j in range(7):
            c.drawCircle(-140 + 46 * j, 20 + 30 * math.sin(j * 2), 13, fill((20, 100, 60), .5))
        c.restore()


def virus(c, x, y, t, u):
    glow(c, x, y, 560, (255, 90, 140), .5)
    if teen(c, t, "virus", x, y + 8 * math.sin(t * 2), 620):
        for k, (dx, dy, s) in enumerate(((-330, -330, 170), (330, 300, 200), (-300, 340, 130), (120, -400, 110))):
            teen(c, t, "virus", x + dx + 14 * math.sin(t + k), y + dy + 12 * math.cos(t * 1.2 + k), s, .7, 14 * t + 40 * k)
        return
    for k in range(22):
        g = k * 2 * math.pi / 22 + t * .25
        a, b = (x + 205 * math.cos(g), y + 205 * math.sin(g)), (x + 300 * math.cos(g), y + 300 * math.sin(g))
        c.drawLine(*a, *b, stroke((226, 70, 110), 15))
        c.drawCircle(*b, 25, fill((255, 120, 150)))
    c.drawCircle(x, y, 224, fill((0, 0, 0), shader=K.rgrad(x - 80, y - 90, 360, [(0, (255, 170, 180)), (.6, (206, 50, 96)), (1, (110, 14, 60))])))
    r = random.Random(4)
    for k in range(16):
        g, d = r.uniform(0, 6.28) + t * .25, 190 * math.sqrt(r.random())
        c.drawCircle(x + d * math.cos(g), y + d * math.sin(g), 17, fill((255, 150, 170), .8))


def helix(stretch=False):
    def f(c, x, y, t, u):
        if not stretch:
            glow(c, x, y, 560, (150, 150, 255), .5)
            if teen(c, t, "dna", x, y - 30, 800):
                return
        P = [((255, 120, 120), (120, 220, 255)), ((255, 214, 90), (150, 240, 140))]
        n = 26
        q = smooth(u * 1.8) if stretch else 0
        tw, am, st = lerp(.42, .72, q), lerp(170, 44, q), lerp(36, 30, q)
        X = x - 110 * q
        pts = []
        for k in range(n):
            g = k * tw + t * 1.3
            yy = y - lerp(440, 330, q) + k * st
            pts.append((X + am * math.cos(g), X - am * math.cos(g), yy, math.sin(g)))
        for k, (a, b, yy, z) in enumerate(pts):
            m = (a + b) / 2
            c1, c2 = P[k * 7 % 2]
            c.drawLine(a, yy, m, yy, stroke(c1, 13, .9))
            c.drawLine(m, yy, b, yy, stroke(c2, 13, .9))
        for s in (0, 1):
            c.drawPath(K.poly([(p[s], p[2]) for p in pts], False), stroke((120, 140, 255) if s else (190, 130, 255), lerp(26, 13, q)))
            c.drawPath(K.poly([(p[s] - 5, p[2]) for p in pts], False), stroke(WHT, lerp(6, 3, q), .5))
        if stretch:
            art(c, t, "aadmi", x + 150, y + 430, 690, anchor="b", by="h", a=clamp(u * 4 - .6))
            text(c, x - 10, y - 385, "2 मीटर", 96, YEL, sw=12, a=clamp((u - .3) * 5))
    return f


def atom(c, x, y, t, u):
    glow(c, x, y, 520, (110, 200, 255), .5)
    if teen(c, t, "parmanu", x, y, 820):
        return
    for k in range(3):
        c.save()
        c.translate(x, y)
        c.rotate(60 * k + 10 * math.sin(t * .5))
        c.drawOval(skia.Rect.MakeXYWH(-370, -130, 740, 260), stroke((130, 214, 255), 7, .8))
        for j in range(2):
            g = t * 3 + k * 2 + j * math.pi
            ex, ey = 370 * math.cos(g), 130 * math.sin(g)
            glow(c, ex, ey, 70, (150, 230, 255), 1)
            c.drawCircle(ex, ey, 20, fill((220, 248, 255)))
        c.restore()
    for k in range(12):
        g, d = k * 2.4, 17 * math.sqrt(k)
        c.drawCircle(x + d * math.cos(g + t), y + d * math.sin(g + t), 27, fill((255, 100, 90) if k % 2 else (255, 206, 90)))


def stadium(c, x, y, t, u):
    if not teen(c, t, "stadium", x - 10, y - 20, 960):
        for k in range(6):
            w, h = 900 - 92 * k, 560 - 66 * k
            c.drawOval(skia.Rect.MakeXYWH(x - 40 - w / 2, y - h / 2, w, h), fill([(70, 84, 130), (92, 108, 160), (116, 134, 190), (70, 150, 80), (86, 176, 96), (104, 196, 112)][k]))
        r = random.Random(2)
        for k in range(240):
            g, q = r.uniform(0, 6.28), r.uniform(.72, .98)
            c.drawCircle(x - 40 + 450 * q * math.cos(g), y + 280 * q * math.sin(g), 5, fill(r.choice([(255, 210, 90), (255, 130, 120), (240, 244, 255), (130, 220, 255)]), .8))
    s = .5 + .5 * math.sin(t * 5)
    c.drawCircle(x - 40, y, 7, fill((255, 60, 50)))
    c.drawCircle(x - 40, y, 34 + 22 * s, stroke((255, 60, 50), 7, 1 - .6 * s))
    text(c, x - 40, y - 90, "मटर का दाना", 62, WHT, sw=10, a=clamp((u - .45) * 6))


def empty(c, x, y, t, u):
    r = random.Random(8)
    P = [(x + r.uniform(-1, 1) * 130 * (1 if k % 3 else 2.0), y - 300 + 640 * k / 70 + r.uniform(-14, 14)) for k in range(70)]
    pts = [(x + (92 * math.cos(k * 2.4) if k < 90 else 170 * math.cos(k * 2.4) if k < 210 else 100 * (1 if k % 2 else -1) + 40 * math.cos(k)), (y - 320 + 92 * math.sin(k * 2.4)) if k < 90 else y - 210 + (k - 90) * 2.6 if k < 210 else y + 100 + (k - 210) * 3.1) for k in range(300)]
    for k, (a, b) in enumerate(pts):
        q = smooth((u - .25) * 1.5)
        g = k * 1.7
        c.drawCircle(a + 260 * q * math.cos(g) * r.random(), b + 260 * q * math.sin(g) * r.random(), 7 - 3 * q, fill((130, 220, 255), .95 - .35 * q))


# jwalamukhi
def erupt(c, x, y, t, u):
    glow(c, x, y - 120, 620, (255, 90, 30), .8)
    for k in range(40):
        q = (t * .8 + k * .263) % 1
        g = -math.pi / 2 + .9 * math.sin(k * 5.1)
        v = 520 + 160 * math.sin(k * 3.7)
        px, py = x + v * q * math.cos(g), y - 60 + v * q * math.sin(g) + 420 * q * q
        c.drawCircle(px, py, 22 * (1 - q) + 5, fill((255, 200 - int(130 * q), 60), 1 - q * .7))
    for k in range(12):
        q = (t * .22 + k / 12) % 1
        c.drawCircle(x + 180 * math.sin(k * 2.3) * (.4 + q), y - 110 - 430 * q, 70 + 130 * q, fill((90, 76, 80), .5 * (1 - q), 24))
    if teen(c, t, "pahaad-aag", x - 30, y + 410, 940, anchor="b"):
        glow(c, x, y - 110, 230, (255, 190, 80), .9)
        return
    c.drawPath(path(("m", x - 470, y + 440), ("c", x - 260, y + 240, x - 150, y + 60, x - 90, y - 60), ("l", x + 90, y - 60), ("c", x + 150, y + 60, x + 260, y + 240, x + 470, y + 440)), fill((0, 0, 0), shader=lin((0, y - 60), (0, y + 440), (120, 60, 50), (40, 24, 34, 1), (40, 24, 34, 0))))
    for k in (-1, 0, 1):
        c.drawPath(path(("m", x + 40 * k, y - 60), ("c", x + 70 * k + 20, y + 80, x + 110 * k - 20, y + 180, x + 190 * k, y + 380), close=False), stroke((255, 130 + 40 * (k == 0), 30), 24 - 6 * abs(k), .95))


def lake(c, x, y, t, u):
    c.drawRect(skia.Rect.MakeXYWH(-10, y - 420, W + 20, 860), fill((0, 0, 0), shader=lin((0, y - 420), (0, y + 440), (120, 20, 0, 0), (236, 84, 10, 1), (255, 150, 30, 1), (120, 20, 0, 0))))
    r = random.Random(11)
    for k in range(17):                                         # thandi parat ke tukde tairte hue
        cx, cy, s = (r.uniform(0, W) + 14 * t) % (W + 200) - 100, y + r.uniform(-300, 320), r.uniform(80, 170)
        pts = [(cx + s * r.uniform(.7, 1) * math.cos(g), cy + s * .45 * r.uniform(.7, 1) * math.sin(g)) for g in np.linspace(0, 6.28, 9)[:-1]]
        p = K.poly(pts)
        c.drawPath(p, fill((52, 18, 16), .9))
        c.drawPath(p, stroke((255, 214, 90), 8, .7 + .3 * math.sin(t * 3 + k)))
    for k in range(9):
        q = (t * .9 + k * .41) % 1
        glow(c, 120 + 110 * k, y - 100 + 60 * (k % 4), 130 * q, (255, 240, 150), 1 - q)


def goldmelt(c, x, y, t, u):
    lake(c, x, y + 90, t, u)
    q = smooth(u * 1.3)
    c.save()                                                     # sona lava mein doobta-pighalta hua
    c.clipRect(skia.Rect.MakeLTRB(-10, y - 480, W + 10, y + 190))
    ok = teen(c, t, "sona", x, y + 170 + 190 * q, 620, anchor="b", rot=5 * math.sin(t * .9))
    c.restore()
    if ok:
        for k in range(9):
            glow(c, x - 300 + 75 * k, y + 186 + 8 * math.sin(t * 3 + k), 90, (255, 214, 70), .55 + .45 * q)
        c.drawOval(skia.Rect.MakeXYWH(x - 330 - 60 * q, y + 168, 660 + 120 * q, 60), fill((255, 206, 50), .35 + .55 * q, 9))
        return
    for k in range(3):
        w = 210 + 60 * q
        px, py = x + (-150, 150, 0)[k], y + (70, 70, -60)[k] + 60 * q
        h = 110 * (1 - .55 * q)
        c.drawPath(K.poly([(px - w * .38, py - h), (px + w * .38, py - h), (px + w / 2, py), (px - w / 2, py)]), fill((0, 0, 0), shader=lin((0, py - h), (0, py), (255, 240, 150), (230, 160, 20))))
        for j in range(4):
            c.drawLine(px - 70 + 46 * j, py, px - 70 + 46 * j, py + 90 * q * (.5 + .5 * math.sin(j * 2 + k)), stroke((255, 206, 50), 20, q))
    glow(c, x, y, 420, (255, 230, 120), .5)


def rockwall(c, y, seed=3):
    c.drawRect(skia.Rect.MakeXYWH(-10, y - 480, W + 20, 960), fill((58, 34, 32)))
    rocks(c, y - 460, y + 460, seed, (92, 56, 50))


def pipe(c, x, y, t, u):
    rockwall(c, y)
    L = [(x - 110 + 26 * math.sin(k * .9), y - 490 + k * 98) for k in range(11)]
    R = [(x + 110 + 26 * math.sin(k * 1.1 + 1), y - 490 + k * 98) for k in range(11)][::-1]
    p = K.poly(L + R)
    c.drawPath(p, fill((0, 0, 0), shader=lin((x - 130, 0), (x + 130, 0), (206, 60, 8), (255, 196, 70), (206, 60, 8))))
    c.drawPath(p, stroke((255, 220, 120), 8, .8))
    for k in range(22):
        q = (t * .5 + k * .29) % 1
        c.drawCircle(x + 70 * math.sin(k * 2.7), y + 430 - 860 * q, 9 + 9 * (k % 3), fill((255, 246, 190), .8))
    text(c, x + 300, y - 250, "ऊपर: लावा", 54, YEL, sw=9)
    text(c, x + 300, y + 230, "नीचे: मैग्मा", 54, (255, 150, 90), sw=9)


def chamber(c, x, y, t, u):
    rockwall(c, y, 9)
    c.drawRect(skia.Rect.MakeXYWH(x - 44, y - 480, 88, 350), fill((255, 150, 40)))
    b = [(x + (400 + 26 * math.sin(3 * g + t)) * math.cos(g), y + 60 + (250 + 18 * math.sin(4 * g - t)) * math.sin(g)) for g in np.linspace(0, 2 * math.pi, 48)[:-1]]
    p = K.poly(b)
    c.drawPath(p, fill((0, 0, 0), shader=K.rgrad(x, y + 90, 420, [(0, (255, 244, 160)), (.5, (255, 170, 40)), (1, (206, 54, 8))])))
    c.drawPath(p, stroke((255, 210, 110), 10, .8))
    r = random.Random(7)
    for k in range(26):
        q = (t * .4 + r.random()) % 1
        g = r.uniform(0, 6.28)
        d = r.uniform(0, 330)
        c.drawCircle(x + d * math.cos(g), y + 190 + d * .5 * math.sin(g) - 200 * q, r.uniform(7, 20), stroke((255, 252, 220), 5, .8 * math.sin(math.pi * q)))


def soda(c, x, y, t, u):
    glow(c, x, y, 460, (255, 200, 120), .5)
    sh = 8 * math.sin(t * 40) * clamp((u - .3) * 3)
    X = x + sh
    if teen(c, t, "soda", X, y - 30, 760, rot=2 * math.sin(t * 30) * clamp((u - .3) * 3)):
        text(c, X, y - 46, "गैस!", 84, (214, 50, 30))
        for k in range(26):
            q = (t * .9 + k * .27) % 1
            c.drawCircle(X + 82 * math.sin(k * 2.2), y + 310 - 240 * q, 5 + 4 * (k % 3), stroke((255, 226, 190), 4, .9 * math.sin(math.pi * q)))
        return
    c.drawPath(path(("m", X - 48, y - 330), ("l", X + 48, y - 330), ("l", X + 52, y - 210), ("c", X + 130, y - 140, X + 140, y - 60, X + 140, y + 10), ("l", X + 140, y + 330), ("l", X - 140, y + 330), ("l", X - 140, y + 10), ("c", X - 140, y - 60, X - 130, y - 140, X - 52, y - 210)), fill((0, 0, 0), shader=lin((X - 140, 0), (X + 140, 0), (190, 70, 14), (255, 160, 50), (170, 56, 8))))
    c.drawRect(skia.Rect.MakeXYWH(X - 140, y + 60, 280, 130), fill((250, 246, 236)))
    text(c, X, y + 126, "गैस!", 84, (214, 50, 30))
    K.rrect(c, X - 62, y - 378, 124, 56, 12, fill((214, 50, 40)))
    for k in range(24):
        q = (t * .9 + k * .27) % 1
        c.drawCircle(X + 100 * math.sin(k * 2.2), y + 310 - 480 * q, 6 + 5 * (k % 3), stroke((255, 246, 214), 4, .9 * (1 - q)))
    c.drawLine(X - 104, y + 30, X - 104, y + 310, stroke(WHT, 15, .35))


def ring(c, x, y, t, u):
    glow(c, x, y, 600, (40, 130, 200), .6)
    c.drawOval(skia.Rect.MakeXYWH(x - 330, y - 360, 660, 720), fill((0, 0, 0), shader=K.rgrad(x, y, 420, [(0, (40, 140, 206)), (1, (10, 60, 120))])))
    text(c, x, y - 20, "प्रशांत", 88, WHT, sw=10)
    text(c, x, y + 80, "महासागर", 88, WHT, sw=10)
    n = 15
    for k in range(int(n * clamp(u * 1.7)) + 1):
        g = 2.0 + k * 5.2 / n
        px, py = x + 350 * math.cos(g), y + 385 * math.sin(g)
        glow(c, px, py, 110, (255, 100, 30), .7 + .3 * math.sin(t * 6 + k))
        art(c, t, "jwalamukhi", px, py, 118)


def isle(c, x, y, t, u):
    q = out3(u * 1.3)
    c.drawCircle(x + 230, y - 300, 70, fill((255, 226, 140)))
    glow(c, x + 230, y - 300, 300, (255, 210, 120), .8)
    top = y + 180 - 330 * q
    three = teen(c, t, "pahaad-aag", x, y + 330, 900 * max(.05, q), anchor="b")
    if three:
        for k in range(10):
            z = (t * .3 + k / 10) % 1
            c.drawCircle(x + 120 * math.sin(k * 2.3) * (.3 + z), y - 90 - 260 * z, 40 + 70 * z, fill((110, 96, 100), .5 * (1 - z) * q, 20))
        glow(c, x, y - 90, 190 * q, (255, 180, 70), .9)
    else:
        c.drawPath(path(("m", x - 470, y + 260), ("c", x - 250, y + 200, x - 130, top + 30, x - 40, top), ("l", x + 60, top), ("c", x + 170, top + 40, x + 290, y + 190, x + 470, y + 260)), fill((0, 0, 0), shader=lin((0, top), (0, y + 260), (110, 70, 60), (60, 140, 70))))
        c.drawPath(path(("m", x, top), ("c", x + 40, top + 90, x - 60, y + 120, x - 30, y + 260), close=False), stroke((255, 130, 30), 26))
    for k in range(3):
        art(c, t, "taad", x + (-340, -230, 330)[k] if three else x - 250 + 230 * k, y + 250, (230 if three else 190) * q, anchor="b")
    c.drawRect(skia.Rect.MakeXYWH(-10, y + 240, W + 20, 230), fill((0, 0, 0), shader=lin((0, y + 240), (0, y + 470), (40, 150, 200), (10, 60, 110, 0))))
    for k in range(6):
        c.drawCircle(x - 30 + 40 * math.sin(k * 2), y + 230 - 160 * ((t * .5 + k / 6) % 1), 40, fill(WHT, .3, 14))


# door ke tare
def uranus(c, x, y, t, u):
    globe("uranus", 300, (170, 240, 255))(c, x, y, t, u)
    c.save()
    c.translate(x, y)
    c.rotate(8)
    c.drawLine(-520, 0, -300, 0, stroke(YEL, 12))
    c.drawLine(300, 0, 420, 0, stroke(YEL, 12))
    c.drawArc(skia.Rect.MakeXYWH(-120, -420, 240, 840), 100, 160, False, stroke(WHT, 6, .55))
    g = t * 90 % 360
    c.drawArc(skia.Rect.MakeXYWH(335, -70, 70, 140), g, 250, False, stroke(YEL, 11))
    c.restore()


def spot(c, x, y, t, u):
    """bada laal dhabba, paas se"""
    c.save()
    k = 1 + 1.9 * smooth(u * 1.7)
    c.translate(x, y)
    c.rotate(-34 * smooth(u * 1.7))
    c.translate(-260 * (k - 1) * .92, 190 * (k - 1) * .80)
    globe("jupiter", 330 * k, (255, 200, 140), grow=0)(c, 0, 0, 0, 0)
    c.restore()


def windy(c, x, y, t, u):
    globe("neptune", 320, (90, 130, 255))(c, x, y, t, u)
    for k in range(15):
        q = (t * 1.5 + k * .39) % 1
        yy = y - 280 + 40 * k
        px = lerp(-200, W + 100, q)
        c.drawLine(px, yy, px + 190, yy, stroke((220, 236, 255), 8, .75 * math.sin(math.pi * q)))


def star(c, x, y, t, u):
    screen("voyager", 520, 230)(c, x - 160, y, t, u)
    s = 1 + .2 * math.sin(t * 5)
    glow(c, x + 130, y - 390, 260 * s, (255, 170, 120), 1)
    c.drawCircle(x + 130, y - 390, 24, fill((255, 236, 214)))
    dotted(c, x - 60, y + 80, x + 112, y - 340, 14, 7, YEL, 1, u * 1.4)
    text(c, x + 210, y - 110, "1,500 गुना", 104, YEL, sw=12, a=clamp((u - .45) * 5))


# insaan gayab
def skyline(c, y, lit, seed=5):
    """raat ka shahar; lit = 0..1 kitni khidkiyan jal rahi"""
    r = random.Random(seed)
    x = -30
    while x < W + 30:
        w, h = r.randint(120, 200), r.randint(260, 640)
        c.drawRect(skia.Rect.MakeXYWH(x, y - h, w - 10, h + 500), fill((0, 0, 0), shader=lin((0, y - h), (0, y + 60), (44, 52, 92), (22, 26, 52))))
        for i in range(int((w - 40) // 34)):
            for j in range(int((h - 40) // 48)):
                on = r.random()
                c.drawRect(skia.Rect.MakeXYWH(x + 18 + i * 34, y - h + 26 + j * 48, 20, 28), fill((255, 220, 120) if on < lit else (30, 36, 66), .95))
        x += w


def gone(c, x, y, t, u):
    skyline(c, y + 170, .7)
    c.drawRect(skia.Rect.MakeXYWH(-10, y + 170, W + 20, 420), fill((44, 46, 60)))
    for k in range(6):
        q = clamp((u - .12 - .07 * k) / .12)
        px = 190 + 155 * k
        art(c, t, ("aadmi", "aurat")[k % 2], px, y + 330, 300, anchor="b", by="h", a=1 - q)
        if 0 < q < 1:
            for j in range(12):
                g = j * .52
                c.drawCircle(px + 150 * q * math.cos(g), y + 180 + 190 * q * math.sin(g), 9 * (1 - q) + 2, fill((255, 236, 170), 1 - q))


def blackout(c, x, y, t, u):
    q = .75 * (1 - clamp((u - .3) / .5))
    skyline(c, y + 290, q, 8)
    glow(c, x, y - 40, 420, (255, 214, 110), q)
    art(c, t, "bulb", x, y - 190, 260, a=.45 + .55 * (q > .05 and math.sin(t * 40) > -.6))
    if u > .82:
        art(c, t, "cross", x, y - 190, 210 * out3((u - .82) / .12))


def metro(c, x, y, t, u):
    c.drawRect(skia.Rect.MakeXYWH(-10, y - 480, W + 20, 960), fill((54, 56, 70)))
    rocks(c, y - 460, y + 460, 7, (76, 78, 94))
    c.drawPath(path(("m", 90, y + 330), ("l", 90, y - 60), ("c", 90, y - 400, 1040, y - 400, 1040, y - 60), ("l", 1040, y + 330)), fill((18, 20, 32)))
    art(c, t, "metro", x - 20, y + 90 + 6 * math.sin(t * 1.4), 400)
    lv = y + 330 - 430 * smooth(u * 1.15)
    P = [("m", 90, y + 330), ("l", 90, lv)] + [("l", 90 + k * 38, lv + 13 * math.sin(k * .8 + t * 4)) for k in range(26)] + [("l", 1040, y + 330)]
    c.drawPath(path(*P), fill((50, 140, 210), .72))
    for k in range(3):
        px = (250, 620, 900)[k]
        c.drawLine(px, y - 290, px, lv, stroke((130, 206, 250), 26, .85))


def cracks(c, x, y, t, u):
    c.drawRect(skia.Rect.MakeXYWH(-10, y - 480, W + 20, 960), fill((74, 78, 92)))
    for k in range(6):
        c.drawRect(skia.Rect.MakeXYWH(x - 14, y - 460 + k * 170, 28, 96), fill((236, 220, 150), .8))
    r = random.Random(9)
    for k in range(9):
        px, py = r.uniform(180, 1000), y - 330 + 88 * k
        P = [(px - 150, py)]
        for j in range(6):
            P.append((P[-1][0] + 52, py + r.uniform(-34, 34)))
        n = 2 + int(5 * clamp(u * 2))
        c.drawPath(K.poly(P[:n], False), stroke((30, 32, 42), 15))
        g = out3(clamp(u * 1.9 - .1 * k))
        if g > 0:
            art(c, t, ("fern", "ankur", "ped", "phool")[k % 4], px, py + 20, (150 + 90 * (k % 3)) * g, anchor="b", rot=4 * math.sin(t * 2 + k))


def wild(c, x, y, t, u):
    glow(c, x, y - 80, 620, (170, 240, 150), .35)
    for k in range(6):
        art(c, t, ("devdar", "ped")[k % 2], 90 + 190 * k, y + 170 + 24 * (k % 2), 400 + 60 * (k % 3), anchor="b", by="h", rot=1.6 * math.sin(t + k))
    ground(c, y + 170, (78, 132, 62), (30, 62, 36))
    n = 2 + int(4.9 * clamp((u - .25) / .6))
    for k, (hx, px, py, sz) in enumerate((("bhediya", 370, 240, 330), ("hiran", 800, 220, 370), ("suar", 560, 360, 270), ("lomdi", 900, 385, 290), ("hiran", 250, 400, 250), ("bhediya", 600, 450, 250))[:n]):
        art(c, t, hx, px + 16 * math.sin(t * .8 + k), y + py - 9 * abs(math.sin(t * 4 + k)), sz * (.86 if hx in docu3d.BANI else 1), anchor="b")


def ruin(c, x, y, t, u):
    ground(c, y + 210, (84, 112, 66), (34, 50, 34))
    glow(c, x, y, 560, (200, 220, 170), .35)
    q = smooth((u - .35) * 2)
    art(c, t, "ghar", x, y + 250, 600, anchor="b", a=1 - q, rot=-3 * q)
    art(c, t, "khandhar", x, y + 250, 600, anchor="b", a=q)
    for k in range(7):
        g = out3(clamp(u * 1.6 - .1 * k))
        art(c, t, ("fern", "ankur")[k % 2], x - 300 + 100 * k, y + 280, 190 * g, anchor="b", rot=5 * math.sin(t * 1.7 + k))
    for k in range(8):
        a = (t * .7 + k * .37) % 1
        c.drawCircle(x - 200 + 60 * k, y + 220 - 120 * a, 34 + 50 * a, fill((200, 196, 180), .4 * (1 - a) * q, 16))


def bridge(c, x, y, t, u):
    q = smooth((u - .4) * 1.9)
    c.drawRect(skia.Rect.MakeXYWH(-10, y + 190, W + 20, 300), fill((0, 0, 0), shader=lin((0, y + 190), (0, y + 490), (60, 140, 190), (20, 60, 110))))
    red, dk = (178, 82, 54), (112, 50, 38)
    for px in (330, 850):
        c.drawRect(skia.Rect.MakeXYWH(px - 22, y - 330, 44, 640), fill(red))
        for k in range(4):
            c.drawRect(skia.Rect.MakeXYWH(px - 34, y - 300 + 120 * k, 68, 16), fill(dk))
    for side in (-1, 1):                                           # do aadhe hisse, beech se tootkar girte hain
        c.save()
        px = 330 if side < 0 else 850
        c.translate(px, y + 60)
        c.rotate(side * -34 * q)
        L = 262 * -side
        c.drawRect(skia.Rect.MakeLTRB(min(0, L), -17, max(0, L), 17), fill(dk))
        for k in range(1, 6):
            c.drawLine(L * k / 6, -16, L * k / 6, -(330 * (1 - k / 6) ** 2 + 40), stroke(red, 6, 1 - q))
        c.restore()
        c.drawRect(skia.Rect.MakeLTRB(-10 if side < 0 else 850, y + 43, 330 if side < 0 else W + 10, y + 77), fill(dk))
        c.drawLine(px, y - 326, -20 if side < 0 else W + 20, y - 40, stroke(red, 12))
        c.drawPath(path(("m", px, y - 326), ("q", px - side * 60, y + 20 + 200 * q, px - side * 262, y + 20 + 260 * q), close=False), stroke(red, 12))
    if q > 0:
        for k in range(12):
            g = -math.pi * (k + .5) / 12
            c.drawCircle(x + 210 * q * math.cos(g), y + 210 + 170 * q * math.sin(g) + 130 * q * q, 17, fill((190, 230, 250), .9 * (1 - q) + .1))


def plastic(c, x, y, t, u):
    ground(c, y + 150, (206, 176, 116), (120, 96, 66))
    glow(c, x, y, 540, (150, 220, 255), .4)
    for k, (dx, dy, sz, ro) in enumerate(((50, -170, 560, -6), (-170, 80, 380, 24), (240, 170, 400, -12), (-60, 310, 330, 8))):
        art(c, t, "botal", x + dx, y + dy - 50, sz * .9, rot=ro + 1.5 * math.sin(t * 1.5 + k))


def bronze(c, x, y, t, u):
    glow(c, x, y - 80, 600, (255, 190, 100), .5)
    ground(c, y + 270, (96, 112, 76), (40, 54, 40))
    if not teen(c, t, "ghoda", x, y + 330, 800, anchor="b"):
        art(c, t, "ghoda", x, y + 86, 540, anchor="b")
        K.rrect(c, x - 250, y + 80, 500, 56, 8, fill((150, 146, 140)))
        K.rrect(c, x - 205, y + 134, 410, 170, 4, fill((0, 0, 0), shader=lin((x - 205, 0), (x + 205, 0), (170, 166, 158), (104, 100, 98))))
    for k in range(9):
        art(c, t, "fern", x - 330 + 82 * k, y + 330, 130 + 30 * (k % 3), anchor="b", rot=5 * math.sin(t * 1.6 + k))


# ───────────── sawariyan
def c_rocket(c, x, y, t):
    """apna banaya rocket: safed dhad, laal naak aur pankh, neeli khidki, asli jaisi lapat"""
    c.save()
    c.translate(x + 2 * math.sin(t * 31), y - 6 + 6 * math.sin(t * 2))
    glow(c, 0, 120, 120, (255, 150, 50), .7)
    for k in range(7):
        q = (t * 2.4 + k / 7) % 1
        c.drawCircle(12 * math.sin(k * 3 + t * 9), 120 + 120 * q, 22 * (1 - q) + 5, fill((220, 226, 236), .4 * (1 - q), 4))
    h = 1 + .16 * math.sin(t * 27) + .08 * math.sin(t * 41)
    if "rocket" not in docu3d.KHARAB:
        for w, l, cl in ((30, 104, (255, 110, 30)), (21, 74, (255, 190, 50)), (11, 44, (255, 250, 214))):
            c.drawPath(path(("m", -w, 82), ("q", -w * 1.1, 82 + l * .5 * h, 0, 82 + l * h), ("q", w * 1.1, 82 + l * .5 * h, w, 82)), fill(cl))
        if teen(c, t, "rocket", 0, -16, 240):
            c.restore()
            return
    for w, l, cl in ((30, 104, (255, 110, 30)), (21, 74, (255, 190, 50)), (11, 44, (255, 250, 214))):
        c.drawPath(path(("m", -w, 92), ("q", -w * 1.1, 92 + l * .5 * h, 0, 92 + l * h), ("q", w * 1.1, 92 + l * .5 * h, w, 92)), fill(cl))
    for d in (-1, 1):
        c.drawPath(path(("m", d * 36, 26), ("q", d * 84, 52, d * 80, 112), ("q", d * 58, 84, d * 32, 84)), fill((0, 0, 0), shader=lin((0, 26), (0, 112), (244, 74, 58), (150, 20, 30))))
    K.rrect(c, -27, 76, 54, 20, 6, fill((0, 0, 0), shader=lin((-27, 0), (27, 0), (120, 132, 150), (54, 62, 80))))
    body = path(("m", 0, -128), ("q", 50, -72, 46, 0), ("q", 44, 52, 30, 82), ("l", -30, 82), ("q", -44, 52, -46, 0), ("q", -50, -72, 0, -128))
    c.drawPath(body, fill((0, 0, 0), shader=skia.GradientShader.MakeLinear([skia.Point(-46, 0), skia.Point(46, 0)], [K.col((206, 216, 232)), K.col((255, 255, 255)), K.col((150, 164, 190))], [0, .36, 1])))
    c.save()
    c.clipPath(body, True)
    c.drawRect(skia.Rect.MakeLTRB(-60, -130, 60, -70), fill((0, 0, 0), shader=lin((-46, 0), (46, 0), (255, 98, 78), (176, 24, 34))))
    c.drawRect(skia.Rect.MakeLTRB(-60, 46, 60, 58), fill((236, 62, 52)))
    c.restore()
    c.drawCircle(0, -24, 25, fill((0, 0, 0), shader=lin((0, -50), (0, 2), (255, 208, 84), (196, 122, 26))))
    c.drawCircle(0, -24, 17, fill((0, 0, 0), shader=K.rgrad(-6, -30, 26, [(0, (190, 236, 255)), (1, (26, 88, 170))])))
    c.drawPath(path(("m", -10, -28), ("q", -8, -37, 2, -37), close=False), stroke(WHT, 4, .9))
    c.drawPath(path(("m", 0, 26), ("l", 7, 60), ("l", 0, 108), ("l", -7, 60)), fill((206, 40, 44)))
    c.restore()


def c_sub(c, x, y, t):
    if teen(c, t, "pandubbi", x, y + 6 * math.sin(t * 2), 220, rot=4 * math.sin(t * 1.4), flip=True):
        return
    c.save()
    c.translate(x, y)
    c.scale(.62, .62)
    sub(c, 20, 0, t, 1)
    c.restore()


def c_drill(c, x, y, t):
    x += 3 * math.sin(t * 50)
    K.rrect(c, x - 74, y - 104, 148, 150, 30, fill((0, 0, 0), shader=lin((x - 74, 0), (x + 74, 0), (255, 200, 60), (206, 112, 12))))
    c.drawRect(skia.Rect.MakeXYWH(x - 74, y + 6, 148, 16), fill((60, 60, 70)))
    c.drawCircle(x, y - 46, 38, fill((70, 78, 92)))
    c.drawCircle(x, y - 46, 29, fill((0, 0, 0), shader=K.rgrad(x - 8, y - 54, 44, [(0, (255, 246, 200)), (1, (90, 150, 190))])))
    c.drawPath(K.poly([(x - 70, y + 46), (x + 70, y + 46), (x, y + 168)]), fill((0, 0, 0), shader=lin((x - 70, 0), (x + 70, 0), (232, 238, 246), (130, 140, 158))))
    for k in range(4):
        q = ((t * 1.8 + k / 4) % 1)
        w = 70 * (1 - q)
        c.drawLine(x - w, y + 46 + 122 * q, x + w, y + 46 + 122 * q - 16 * (1 - q), stroke((90, 98, 116), 9))
    glow(c, x, y + 150, 130, (255, 200, 110), .7)


def c_probe(c, x, y, t):
    probe(c, x, y, t, .95)


def c_climb(c, x, y, t):
    c.save()
    pb = skia.PathBuilder()
    pb.addCircle(x, y, 104)
    c.clipPath(pb.detach(), True)
    c.drawRect(skia.Rect.MakeXYWH(x - 110, y - 110, 220, 220), fill((0, 0, 0), shader=lin((0, y - 104), (0, y + 104), (96, 170, 236), (214, 236, 250))))
    art(c, t, "climber", x - 4, y + 8 * abs(math.sin(t * 3)), 178)
    c.restore()
    c.drawCircle(x, y, 104, stroke(WHT, 9))


def c_clock(c, x, y, t):
    glow(c, x, y, 230, (180, 130, 255), .8)
    c.drawCircle(x, y, 104, fill((70, 50, 130)))
    c.drawCircle(x, y, 88, fill((244, 240, 255)))
    for k in range(12):
        g = k * math.pi / 6
        c.drawCircle(x + 72 * math.cos(g), y + 72 * math.sin(g), 5, fill((70, 50, 130)))
    for sp, L, w in ((-7, 60, 8), (-1.2, 40, 11)):
        c.drawLine(x, y, x + L * math.cos(t * sp), y + L * math.sin(t * sp), stroke((214, 60, 90) if L > 50 else (50, 36, 100), w))


# ───────────── meter ke shabd
def ind(v):
    """3,84,400 (hindustani comma)"""
    a, b = divmod(int(round(v)), 1000)
    if not a:
        return str(b)
    a = str(a)
    h = [a[max(0, k - 2):k] for k in range(len(a), 0, -2)][::-1]
    return ",".join(h) + f",{b:03d}"


def km(v):
    return ind(v) if v >= 20 or abs(v - round(v)) < .04 else f"{v:.1f}"


def crore(v):
    if v >= 1e9:
        return f"{v / 1e7:,.0f} करोड़"
    return f"{v / 1e7:.1f} करोड़".replace(".0 ", " ") if v >= 1e7 else f"{v / 1e5:.0f} लाख"


def ago(v):
    return f"{v / 1e7:.1f} करोड़".replace(".0 ", " ") if v >= 1e7 else f"{v / 1e5:.0f} लाख" if v >= 1e5 else f"{round(v / 100) * 100:,.0f}" if v >= 100 else "आज"


def nano(v):
    return (f"{v / 1e6:.1f} मिलीमीटर" if v >= 9.9e4 else f"{v / 1e3:.0f} माइक्रोमीटर" if v >= 1000 else f"{v:.0f} नैनोमीटर" if v >= 3 else f"{v:.1f} नैनोमीटर")


def later(v):
    if v < .9:
        return f"{v * 365:.0f} दिन" if v * 365 >= .5 else "आज"
    return "करोड़ों साल" if v > 1.4e7 else f"{v / 1e7:.0f} करोड़ साल" if v >= 9.5e6 else f"{v / 1e5:.0f} लाख साल" if v >= 1e5 else f"{ind(v)} साल"


SPACE = ((6, 8, 26), (10, 14, 44))
# line: (bolna, chuppi, meter, drishya, upar likha)      marks: [(value, naam)] barabar doori par      way: 1 = neeche, -1 = upar
TOPICS = {
    "chand": dict(
        title="चाँद असल में कितना दूर है? 😱🌕 #shorts", hook=("चाँद असल में", "कितना दूर है?"), ask=("क्या आप चाँद पर", "जाना चाहोगे?"),
        unit="किलोमीटर ऊपर", fmt=km, way=-1, craft=c_rocket, dust="star", tags=["chand", "moon facts", "space hindi", "nasa", "antariksh", "documentary hindi", "science hindi"],
        marks=[(0, "ज़मीन"), (100, "अंतरिक्ष"), (400, "स्पेस स्टेशन"), (35786, "टीवी सैटेलाइट"), (384400, "चाँद")],
        sky=[(0, (70, 160, 236), (170, 220, 250)), (12, (22, 76, 168), (96, 170, 236)), (100, (6, 14, 46), (24, 64, 140)), (400, *SPACE)],
        src="NASA Moon Facts; FAI Karman line; Wikipedia: ISS, GPS, geostationary orbit, Apollo astronauts",
        lines=[("चाँद कितना दूर है? इतना, कि बीच में तीस धरतियाँ समा जाएँ!", .5, 0, thirty, None),
               ("चलिए सीधे ऊपर! दस किलोमीटर, यहाँ यात्री विमान उड़ते हैं!", .6, 10, plane, None),
               ("सौ किलोमीटर! यहाँ से अंतरिक्ष शुरू माना जाता है!", .6, 100, limb, "अंतरिक्ष शुरू"),
               ("चार सौ किलोमीटर! यह है स्पेस स्टेशन, जो डेढ़ घंटे में पूरी धरती घूम लेता है!", .7, 400, screen("iss", 1150), "असली तस्वीर"),
               ("बीस हज़ार किलोमीटर! आपके फ़ोन का मैप, यहीं के सैटेलाइट से चलता है!", .6, 20200, orbit(3), None),
               ("छत्तीस हज़ार किलोमीटर! टीवी के सैटेलाइट, यहाँ एक ही जगह टिके दिखते हैं!", .7, 35786, orbit(1, 370, 210, still=True), None),
               ("अब आगे सिर्फ़ ख़ाली अंधेरा! और पीछे धरती, छोटी होती जा रही है!", .8, 210000, lonely, None),
               ("तीन लाख चौरासी हज़ार किलोमीटर! पहुँच गए चाँद पर!", .7, 384400, globe("moon", 400, (220, 226, 255)), None),
               ("यहाँ आज तक सिर्फ़ बारह इंसान चले हैं! और निशान मिटाने वाली हवा, यहाँ है ही नहीं!", .6, 384400, photo("foot"), None),
               ("और चाँद हर साल, क़रीब चार सेंटीमीटर, हमसे दूर जा रहा है!", 2.3, 384400, drift, None)]),
    "dharti": dict(
        title="आपके पैरों के नीचे क्या छिपा है? 😱🌍 #shorts", hook=("आपके पैरों के नीचे", "क्या छिपा है?"), ask=("क्या आप नीचे", "जाना चाहोगे?"),
        unit="किलोमीटर नीचे", fmt=km, way=1, craft=c_drill, dust="ember", tags=["dharti", "earth core", "earth facts", "geology", "documentary hindi", "science hindi"],
        marks=[(0, "ज़मीन"), (4, "खदान"), (12.3, "सबसे गहरा छेद"), (35, "पपड़ी ख़त्म"), (2900, "मैंटल ख़त्म"), (6371, "केंद्र")],
        sky=[(0, (120, 86, 58), (64, 42, 30)), (12.3, (82, 48, 34), (44, 22, 16)), (35, (120, 40, 18), (70, 20, 10)), (2900, (170, 62, 14), (100, 26, 6)), (6371, (214, 120, 30), (120, 44, 8))],
        src="USGS This Dynamic Earth; Wikipedia: Internal structure of Earth, Earth's inner core, Kola Superdeep Borehole, Mponeng Gold Mine",
        lines=[("आपके पैरों के ठीक नीचे, लोहे का एक गोला है! सूरज की सतह जितना गर्म!", .5, 0, cutaway, None),
               ("चलिए, नीचे खोदते हैं! क़रीब चार किलोमीटर पर, दुनिया की सबसे गहरी सोने की खदान!", .5, 4, soft(mine), None),
               ("यहाँ चट्टान साठ डिग्री गर्म है! इसलिए मज़दूरों के लिए, नीचे बर्फ़ भेजी जाती है!", .6, 4, soft(icy), None),
               ("बारह किलोमीटर! इंसान का सबसे गहरा छेद! यहाँ गर्मी ने, मशीन को हरा दिया!", .6, 12.3, soft(bore), None),
               ("क़रीब पैंतीस किलोमीटर! ज़मीन की पपड़ी यहाँ ख़त्म!", .5, 35, soft(crust), None),
               ("अब मैंटल! ठोस चट्टान, जो इतनी गर्म है, कि धीरे धीरे बहती है!", .6, 1500, flow(), None),
               ("दो हज़ार नौ सौ किलोमीटर! यहाँ लोहा पिघलकर, समंदर जैसा बहता है!", .5, 2900, flow(((255, 206, 90), (255, 150, 40)), 170, "पिघला लोहा", 70), None),
               ("यही बहता लोहा, धरती का चुंबक बनाता है! जो हमें सूरज की ख़तरनाक हवाओं से बचाता है!", .6, 4200, magnet, None),
               ("और छह हज़ार तीन सौ इकहत्तर किलोमीटर! यही है धरती का केंद्र!", .5, 6371, center, "5,000°C से ज़्यादा"),
               ("हमारा सबसे गहरा छेद, इस रास्ते का एक प्रतिशत भी नहीं!", 2.3, 6371, tiny, None)]),
    "sharir": dict(
        title="1 मिनट में आपके शरीर के अंदर का सफ़र 😱🫀 #shorts", hook=("आपके शरीर के", "अंदर का सफ़र"), ask=("सबसे कमाल", "क्या लगा?"),
        unit="पड़ाव", fmt=lambda v: f"{max(1, round(v))} / 8", way=1, craft=c_sub, dust="cell", tags=["human body", "sharir", "body facts", "heart", "brain", "documentary hindi", "science hindi"],
        marks=[(1, "दिल"), (2, "फेफड़े"), (3, "ख़ून"), (4, "पेट"), (5, "आँत"), (6, "हड्डी"), (7, "नसें"), (8, "दिमाग़")],
        sky=[(1, (120, 14, 30), (54, 4, 18)), (2, (150, 50, 70), (70, 14, 34)), (3, (130, 14, 28), (56, 4, 16)), (4, (96, 84, 20), (44, 34, 8)), (5, (140, 60, 50), (64, 20, 20)), (6, (110, 60, 56), (48, 18, 22)), (7, (24, 30, 92), (10, 10, 44)), (8, (84, 30, 96), (34, 8, 48))],
        src="Wikipedia: Red blood cell, Small intestine, Gastric acid, Nerve conduction velocity; Ochs 2004 (alveoli); Cleveland Clinic",
        lines=[("आपका ख़ून, क़रीब एक मिनट में, पूरे शरीर का चक्कर लगा लेता है!", .5, 1, both(cells(18), human), None),
               ("चलिए, ख़ून के साथ चलते हैं! यह है दिल! दिन में क़रीब एक लाख बार धड़कता है!", .6, 1, pulse("dil", 560), None),
               ("अब फेफड़े! इनमें हवा की करोड़ों नन्ही थैलियाँ हैं! यहीं ख़ून में ऑक्सीजन भरती है!", .6, 2, lungs, None),
               ("यह हैं ख़ून की लाल कोशिकाएँ! आपके अंदर, बीस लाख करोड़ से भी ज़्यादा!", .6, 3, cells(34, 1.35, 6), "20 लाख करोड़+"),
               ("अब पेट! यहाँ का तेज़ाब, खाने को गलाकर सूप बना देता है!", .6, 4, stomach, None),
               ("और यह है छोटी आँत! क़रीब छह मीटर लंबी! दो मंज़िला घर जितनी!", .6, 5, gut, None),
               ("अब हड्डी के अंदर! यहाँ हर सेकंड, बीस लाख से ज़्यादा नई कोशिकाएँ बनती हैं!", .6, 6, bone, None),
               ("यह हैं नसें! इनमें संदेश, चार सौ किलोमीटर प्रति घंटे तक की रफ़्तार से दौड़ते हैं!", .6, 7, nerve, None),
               ("और यह है दिमाग़! वज़न में छोटा, पर शरीर की बीस प्रतिशत एनर्जी अकेला खाता है!", .6, 8, brain, None),
               ("और यह सब, अभी, इसी पल, आपके अंदर हो रहा है!", 2.3, 8, both(cells(14, .8, 3), human), None)]),
    "suraj": dict(
        title="सूरज के कितने पास जा सकते हैं? 😱☀️ #shorts", hook=("सूरज के कितने", "पास जा सकते हैं?"), ask=("इतनी गर्मी", "सोच सकते हो?"),
        unit="किलोमीटर बाक़ी", fmt=lambda v: crore(v) if v >= 5e5 else "0", way=-1, craft=c_probe, dust="star", tags=["suraj", "sun facts", "parker solar probe", "space hindi", "nasa", "documentary hindi", "science hindi"],
        marks=[(1.5e8, "धरती"), (1.08e8, "शुक्र"), (5.8e7, "बुध"), (6e6, "मशीन"), (0, "सतह")],
        sky=[(1.5e8, *SPACE), (5.8e7, (30, 14, 34), (60, 24, 30)), (6e6, (96, 34, 14), (140, 54, 10)), (0, (150, 50, 6), (96, 20, 4))],
        src="NASA Sun, Mercury and Venus Facts; NASA Parker Solar Probe; Wikipedia: Solar corona",
        lines=[("सूरज इतना बड़ा है, कि उसमें तेरह लाख धरतियाँ समा जाएँ!", .5, 1.5e8, suncount, None),
               ("चलिए सूरज की तरफ़! दूरी, पंद्रह करोड़ किलोमीटर! रोशनी को भी आठ मिनट लगते हैं!", .6, 1.5e8, lightray, None),
               ("पहला पड़ाव, शुक्र! सबसे गर्म ग्रह! चार सौ साठ डिग्री से भी ज़्यादा!", .6, 1.08e8, globe("venus", 340, (255, 180, 90)), "460°C+"),
               ("अब बुध! दिन में चार सौ तीस डिग्री, और रात में माइनस एक सौ अस्सी!", .6, 5.8e7, daynight, None),
               ("इससे आगे कोई ग्रह नहीं! बस तेज़ रोशनी, और भयंकर गर्मी!", .6, 3e7, rays, None),
               ("क़रीब साठ लाख किलोमीटर! इंसान की कोई मशीन, इससे ज़्यादा पास नहीं गई!", .5, 6e6, parker(), None),
               ("उसकी रफ़्तार, घंटे में क़रीब सात लाख किलोमीटर! यानी दिल्ली से मुंबई, छह सेकंड में!", .6, 6e6, parker(True), None),
               ("अब सूरज का बाहरी घेरा! यहाँ गर्मी, दस लाख डिग्री से भी ज़्यादा है!", .6, 1e6, corona, "10 लाख°C+"),
               ("और हैरानी देखिए! सूरज की सतह इससे ठंडी है! सिर्फ़ साढ़े पाँच हज़ार डिग्री!", .6, 0, surface, "5,500°C"),
               ("असली भट्ठी तो अंदर है! बीचों बीच, डेढ़ करोड़ डिग्री!", 2.3, 0, furnace, "1.5 करोड़°C")]),
    "everest": dict(
        title="एवरेस्ट की चोटी पर समुद्री जीव कैसे पहुँचे? 😱🏔️ #shorts", hook=("एवरेस्ट की चोटी पर", "समुद्री जीव?"), ask=("क्या आप एवरेस्ट", "चढ़ना चाहोगे?"),
        unit="मीटर ऊपर", fmt=ind, way=-1, craft=c_climb, dust="snow", tags=["everest", "mount everest", "himalaya", "mountain facts", "documentary hindi", "science hindi"],
        marks=[(0, "समंदर"), (5364, "बेस कैंप"), (8000, "ख़तरनाक इलाक़ा"), (8849, "चोटी")],
        sky=[(0, (120, 190, 236), (210, 232, 246)), (5364, (70, 140, 210), (170, 206, 238)), (8000, (24, 60, 130), (90, 140, 200)), (8849, (12, 30, 84), (60, 104, 176))],
        src="Wikipedia: Mount Everest, Everest base camps, Khumbu Icefall, Effects of high altitude on humans, Boiling point",
        lines=[("एवरेस्ट की चोटी के पास, समुद्री जीवों के निशान मिले हैं! पर कैसे?", .5, 0, ammonite, None),
               ("चलिए ऊपर! पाँच हज़ार तीन सौ मीटर पर बेस कैंप! यहाँ ऑक्सीजन, आधी रह जाती है!", .6, 5364, soft(camp, -520, 620, 260), None),
               ("अब बर्फ़ का झरना! जो हर दिन, क़रीब एक मीटर नीचे खिसकता है!", .5, 5700, icefall, None),
               ("बीच में गहरी दरारें! जिन्हें सीढ़ियाँ बिछाकर पार करते हैं!", .6, 6000, soft(ladder), None),
               ("आठ हज़ार मीटर! इससे ऊपर, इंसान का शरीर हार मानने लगता है!", .5, 8000, soft(storm, -520, 620, 260), None),
               ("यहाँ ऑक्सीजन, नीचे के मुक़ाबले, सिर्फ़ एक तिहाई है!", .6, 8300, third, None),
               ("ऊपर पानी भी, सिर्फ़ इकहत्तर डिग्री पर उबल जाता है!", .6, 8600, boil, None),
               ("आठ हज़ार आठ सौ उनचास मीटर! यही है, दुनिया की सबसे ऊँची चोटी!", .5, 8849, soft(peak(), -900, 620, 260), None),
               ("उन्नीस सौ तिरपन में, पहली बार दो इंसान यहाँ पहुँचे!", .6, 8849, soft(peak(True), -900, 620, 260), "29 मई 1953"),
               ("और वो समुद्री जीव? करोड़ों साल पहले, यही चट्टान समंदर के नीचे थी!", 2.3, 8849, soft(sea), None)]),
    "dinosaur": dict(
        title="डायनासोर आज भी ज़िंदा हैं? 😱🦖 #shorts", hook=("डायनासोर", "आज भी ज़िंदा हैं?"), ask=("अगली बार चिड़िया को", "ग़ौर से देखना!"),
        unit="साल पहले", fmt=ago, way=1, craft=c_clock, dust="time", tags=["dinosaur", "t rex", "dinosaur facts hindi", "mammoth", "documentary hindi", "science hindi"],
        marks=[(0, "आज"), (4000, "मैमथ"), (3e5, "पहले इंसान"), (6.6e7, "उल्कापिंड"), (1.5e8, "लंबी गर्दन"), (2.3e8, "पहले डायनासोर")],
        sky=[(0, (90, 170, 226), (214, 232, 240)), (4000, (110, 160, 210), (220, 232, 244)), (3e5, (50, 34, 70), (170, 84, 50)), (6.6e7, (70, 20, 24), (190, 70, 30)), (1.5e8, (60, 140, 130), (200, 224, 150)), (2.3e8, (150, 90, 60), (236, 190, 120))],
        src="Wikipedia: Dinosaur, Tyrannosaurus, Brachiosaurus, Eoraptor, Chicxulub crater, Human, Great Pyramid; National Geographic (mammoths)",
        lines=[("डायनासोर पूरी तरह ख़त्म नहीं हुए! वो आज भी, आपके घर के बाहर घूम रहे हैं!", .5, 0, pigeon, None),
               ("यक़ीन नहीं? चलिए समय में पीछे! चार हज़ार साल! यहाँ आख़िरी मैमथ, अब भी ज़िंदा हैं!", .5, 4000, snowy, None),
               ("और मिस्र का महान पिरामिड? वो तो इससे भी पहले बन चुका था!", .6, 4600, giza, None),
               ("तीन लाख साल पहले! यहाँ थे, हमारे जैसे पहले इंसान!", .6, 3e5, cave, None),
               ("छह करोड़ साठ लाख साल! आसमान से गिरा, दस किलोमीटर चौड़ा पत्थर!", .5, 6.6e7, comet, None),
               ("और इसी के साथ, डायनासोर का राज ख़त्म हो गया!", .6, 6.6e7, ashes, None),
               ("उससे ठीक पहले, यहाँ टी रेक्स घूमता था!", .6, 6.8e7, jungle("trex", 600, 5), None),
               ("पंद्रह करोड़ साल! लंबी गर्दन वाले डायनासोर! टी रेक्स इनसे ज़्यादा, हमारे समय के क़रीब था!", .6, 1.5e8, jungle("lambi", 760), None),
               ("तेईस करोड़ साल! यहाँ से शुरू हुई, डायनासोर की कहानी!", .6, 2.3e8, first, None),
               ("और आज? हर चिड़िया, उन्हीं डायनासोर की वंशज है!", 2.3, 0, bird, None)]),
    "chhota": dict(
        title="दुनिया की सबसे छोटी चीज़ों का सफ़र 😱🔬 #shorts", hook=("इतना छोटा", "कि यक़ीन न हो!"), ask=("दिमाग़", "घूम गया ना?"),
        unit="चौड़ाई", fmt=nano, way=1, craft=c_sub, dust="dot", tags=["atom", "dna", "virus", "bacteria", "science facts hindi", "documentary hindi", "science hindi"],
        marks=[(1e5, "बाल"), (7000, "ख़ून की कोशिका"), (2000, "बैक्टीरिया"), (100, "वायरस"), (2.5, "डीएनए"), (.1, "परमाणु")],
        sky=[(1e5, (120, 84, 66), (50, 32, 30)), (7000, (110, 16, 30), (46, 4, 16)), (2000, (16, 80, 62), (6, 32, 30)), (100, (84, 18, 60), (30, 6, 30)), (2.5, (34, 30, 104), (12, 10, 48)), (.1, (6, 18, 50), (2, 6, 22))],
        src="US National Nanotechnology Initiative; Wikipedia: Atom, Atomic nucleus, Red blood cell, Escherichia coli",
        lines=[("आपके एक बाल की चौड़ाई में, क़रीब दस लाख परमाणु आ जाते हैं!", .5, 1e5, soft(million, -520, 520, 170), None),
               ("चलिए, छोटे होते हैं! यह है आपका बाल! एक मिलीमीटर का भी, दसवाँ हिस्सा!", .6, 1e5, soft(strand, -520, 520, 170), None),
               ("और छोटे! यह है ख़ून की लाल कोशिका! बाल की चौड़ाई में, ऐसी दस आ जाएँ!", .6, 7000, onecell, None),
               ("अब बैक्टीरिया! ऐसे पाँच सौ मिलें, तब जाकर एक मिलीमीटर बने!", .6, 2000, bacteria, None),
               ("और यह है वायरस! बैक्टीरिया से भी, बीस गुना छोटा!", .6, 100, virus, None),
               ("अब डीएनए! इसी धागे में लिखा है, कि आप कैसे दिखेंगे!", .6, 2.5, helix(), None),
               ("आपकी एक कोशिका का डीएनए खोल दें, तो लंबाई, दो मीटर!", .6, 2.5, helix(True), None),
               ("और यह है परमाणु! हर चीज़ इसी से बनी है! आप भी!", .6, .1, atom, None),
               ("परमाणु अगर स्टेडियम जितना हो, तो उसका केंद्र, बस मटर के एक दाने जितना!", .6, .1, stadium, None),
               ("यानी आप, और यह पूरी दुनिया, ज़्यादातर ख़ाली जगह है!", 2.3, .1, empty, None)]),
    "antariksh": dict(
        title="इंसान की सबसे दूर पहुँची चीज़ कहाँ है? 😱🚀 #shorts", hook=("इंसान की सबसे", "दूर पहुँची चीज़"), ask=("क्या वहाँ कोई", "और होगा?"),
        unit="किलोमीटर, सूरज से", fmt=crore, way=-1, craft=c_rocket, dust="star", tags=["voyager 1", "solar system", "planets", "space hindi", "nasa", "documentary hindi", "science hindi"],
        marks=[(1.5e8, "धरती"), (2.28e8, "मंगल"), (7.78e8, "बृहस्पति"), (1.43e9, "शनि"), (2.87e9, "अरुण"), (4.5e9, "वरुण"), (2.59e10, "वॉयेजर")],
        sky=[(1.5e8, *SPACE), (4.5e9, (4, 6, 22), (8, 12, 40)), (2.59e10, (2, 2, 10), (6, 6, 22))],
        src="NASA Voyager light-day (Nov 2026); NASA Jupiter, Saturn and Neptune Facts; Wikipedia: Olympus Mons, New Horizons, Proxima Centauri",
        lines=[("इंसान की बनाई एक चीज़ इतनी दूर है, कि रोशनी को भी वहाँ पहुँचने में, पूरा एक दिन लगता है!", .5, 1.5e8, screen("voyager", 900), None),
               ("चलिए उसके पीछे! पहला पड़ाव, मंगल! यहाँ का पहाड़, एवरेस्ट से दोगुने से भी ऊँचा है!", .6, 2.28e8, globe("mars", 340, (255, 140, 80)), None),
               ("अब बृहस्पति! इसमें, एक हज़ार से ज़्यादा धरतियाँ समा जाएँ!", .5, 7.78e8, globe("jupiter", 380, (255, 200, 140)), None),
               ("इसका यह लाल धब्बा, एक तूफ़ान है! हमारी धरती से भी बड़ा!", .6, 7.78e8, spot, None),
               ("यह है शनि! इसके छल्ले, बर्फ़ और पत्थर के अरबों टुकड़े हैं!", .6, 1.43e9, screen("saturn", 1060), None),
               ("अब अरुण! यह ग्रह, लेटकर घूमता है!", .6, 2.87e9, uranus, None),
               ("और वरुण! यहाँ हवाएँ, दो हज़ार किलोमीटर प्रति घंटे की रफ़्तार से चलती हैं!", .6, 4.5e9, windy, None),
               ("यह है प्लूटो! यहाँ तक पहुँचने में, यान को साढ़े नौ साल लगे थे!", .6, 4.9e9, globe("pluto", 320, (255, 220, 180)), None),
               ("और यह रहा वॉयेजर! उन्नीस सौ सतहत्तर से चल रहा है! ढाई हज़ार करोड़ किलोमीटर दूर!", .6, 2.59e10, screen("voyager", 960), None),
               ("फिर भी, सूरज के बाद सबसे पास का तारा, इससे डेढ़ हज़ार गुना दूर है!", 2.3, 2.59e10, star, None)]),
    "jwalamukhi": dict(
        title="ज्वालामुखी के अंदर क्या होता है? 😱🌋 #shorts", hook=("ज्वालामुखी के", "अंदर क्या है?"), ask=("क्या आप इसके", "पास जाओगे?"),
        unit="किलोमीटर नीचे", fmt=km, way=1, craft=c_drill, dust="ember", tags=["jwalamukhi", "volcano", "lava", "magma", "volcano facts", "documentary hindi", "science hindi"],
        marks=[(0, "मुँह"), (1, "नली"), (5, "मैग्मा भंडार"), (100, "मैग्मा का जन्म")],
        sky=[(0, (60, 26, 40), (150, 56, 30)), (1, (70, 28, 22), (36, 12, 12)), (5, (110, 36, 14), (60, 16, 8)), (100, (170, 62, 14), (96, 24, 6))],
        src="USGS lava/magma FAQs; NASA Earth Observatory: Tambora; Bull. Volcanology 2021; Wikipedia: Magma chamber, Subduction zone, Ring of Fire; NPS Hawaii Volcanoes",
        lines=[("अठारह सौ पंद्रह में, एक ज्वालामुखी ऐसा फटा, कि कई देशों में अगले साल, गर्मी का मौसम ही नहीं आया!", .5, 0, erupt, None),
               ("चलिए, ज्वालामुखी के अंदर! यहाँ लावा, बारह सौ डिग्री तक गर्म हो सकता है!", .5, 0, lake, "1,200°C तक"),
               ("इतनी गर्मी में, सोना भी पिघल जाए!", .6, 0, goldmelt, None),
               ("अब अंदर की नली! बाहर निकले तो लावा, और ज़मीन के नीचे हो, तो मैग्मा!", .6, 1, soft(pipe), None),
               ("कुछ किलोमीटर नीचे, मैग्मा का विशाल भंडार!", .5, 5, soft(chamber), None),
               ("इसमें गैस घुली होती है! बिल्कुल, सोडा की बंद बोतल जैसे!", .5, 5, soda, None),
               ("दबाव बढ़ा, और धमाका! राख, चालीस किलोमीटर से भी ऊपर जा सकती है!", .6, 5, photo("sarychev", 1300), "अंतरिक्ष से ली तस्वीर"),
               ("और मैग्मा बनता कहाँ है? अक्सर, क़रीब सौ किलोमीटर नीचे!", .6, 100, flow(), None),
               ("दुनिया के क़रीब दो तिहाई ज्वालामुखी, प्रशांत महासागर के किनारे हैं!", .6, 100, ring, "आग का घेरा"),
               ("पर यही ज्वालामुखी, नई ज़मीन भी बनाते हैं! पूरा हवाई द्वीप, लावा से बना है!", 2.3, 0, isle, None)]),
    "gayab": dict(
        title="इंसान ग़ायब हो जाएँ तो क्या होगा? (अंदाज़ा) 😱🌍 #shorts", hook=("इंसान ग़ायब हो जाएँ", "तो क्या होगा?"), ask=("आपका", "क्या अंदाज़ा है?"),
        guess=5, note="ध्यान दें: यह वैज्ञानिकों और जानकारों का अंदाज़ा है, पक्का fact नहीं। सिर्फ़ चेर्नोबिल वाली बात असली गिनती पर है।",
        unit="बाद", fmt=later, way=1, craft=c_clock, dust="time", tags=["world without humans", "earth without people", "what if", "future", "documentary hindi", "science hindi"],
        marks=[(0, "आज"), (.0055, "बिजली बंद"), (10, "जानवर"), (50, "घर"), (300, "पुल"), (5e5, "प्लास्टिक"), (1e7, "मूर्तियाँ"), (5e7, "चाँद")],
        sky=[(0, (22, 26, 66), (90, 70, 110)), (.0055, (8, 10, 30), (26, 30, 60)), (10, (110, 180, 220), (216, 232, 200)), (300, (80, 130, 180), (230, 200, 160)), (5e5, (70, 110, 150), (236, 190, 130)), (1e7, (90, 60, 100), (240, 160, 100)), (5e7, *SPACE)],
        src="Alan Weisman, The World Without Us (Scientific American, NPR, Discover); Current Biology 2015 (Chernobyl wildlife); BBC Science Focus; Space.com (Apollo footprints)",
        lines=[("अगर सारे इंसान ग़ायब हो जाएँ, तो क्या होगा? पक्का कोई नहीं जानता! यह वैज्ञानिकों का अंदाज़ा है!", .5, 0, soft(gone, -560, 560, 170), None),
               ("पहले कुछ ही दिनों में, बिजलीघर रुकने लगेंगे! और शहर, अंधेरे में डूब जाएँगे!", .5, .003, soft(blackout, -560, 560, 170), None),
               ("क़रीब दो दिन! पानी निकालने वाले पंप बंद! और न्यूयॉर्क की मेट्रो, पानी से भर जाएगी!", .6, .0055, soft(metro), None),
               ("फिर दरारों से पौधे निकलेंगे! और सड़कें, धीरे धीरे जंगल बन जाएँगी!", .6, 5, soft(cracks), None),
               ("यह वाली बात पक्की है! चेर्नोबिल से इंसान गए, तो दस साल में, जानवर दोगुने हो गए!", .6, 10, wild, None),
               ("पचास साल! ज़्यादातर घर, गिर चुके होंगे!", .5, 50, ruin, None),
               ("कुछ सौ साल! लोहे के बड़े बड़े पुल भी, टूटकर नदी में गिर जाएँगे!", .6, 300, soft(bridge, -560, 520, 120), None),
               ("पर प्लास्टिक? उसे ख़त्म होने में, लाखों साल लग सकते हैं!", .6, 5e5, plastic, None),
               ("एक करोड़ साल! काँसे की मूर्तियाँ, शायद तब भी पहचानी जा सकें!", .6, 1e7, bronze, None),
               ("और चाँद पर, हमारे क़दमों के निशान? वो शायद, करोड़ों साल तक रहेंगे!", 2.3, 5e7, photo("foot"), None)]),
}


# ───────────── roz ka chunaav
def pick(used):
    """agla topic jo abhi tak nahi bana. used = purane titles (chhote akshar, ek space)"""
    return next((k for k, T in TOPICS.items() if " ".join(T["title"].lower().split()) not in used), None)


def story(key):
    """auto.py ke liye: naam, tags aur description"""
    T = TOPICS[key]
    return {"trip": key, "title": T["title"], "tags": T["tags"], "description": T["lines"][0][0], "end_text": " ".join(T["ask"]), "beats": []}


def about(key):
    """description: jhalak + sawaal + sources + credit"""
    T = TOPICS[key]
    tags = ["#shorts", "#documentary", "#facts", "#hindifacts", "#science", "#knowledge", "#amazingfacts", "#didyouknow"] + ["#" + x.replace(" ", "") for x in T["tags"]]
    return (f"{T['lines'][0][0]}\n\n🎬 रोज़ एक नया सफ़र — Follow करो!\n💬 {' '.join(T['ask'])} कमेंट में बताओ!\n\n{' '.join(dict.fromkeys(tags))}\n\n"
            f"{T['note'] + chr(10) if 'note' in T else ''}Sources: {T['src']}\nPhotos: NASA (public domain)")


def report3d():
    print(f"🧊 3D model: {sorted(docu3d.BANI) or 'koi nahi'}" + (f"  |  purani drawing: {sorted(docu3d.KHARAB)}" if docu3d.KHARAB else ""), flush=True)


def make(key, mp4, seed=7):
    """poori video. Gemini ki awaaz na bane to error — robot/doosri awaaz mein documentary kabhi nahi"""
    os.environ["DOCU_VOICE"] = "gemini"
    f = Trip(key, seed)
    K.render(f, mp4)
    report3d()
    return f.dur


# ───────────── film
class Trip(K.Film):
    music_gain = 1.0

    def __init__(self, key, seed=7):
        super().__init__(seed)
        T = self.T = TOPICS[key]
        self.key, self.r, self.L, t = key, random.Random(seed), [], .25
        self.ready = {}
        if os.environ.get("DOCU_VOICE") == "gemini" and not self.mute:
            import gemini_voice as G
            self.ready = G.narrate([x[0] for x in T["lines"]], SR)
        for say, gap, *_ in T["lines"]:
            e = self.say(t, say)
            self.L.append((t, e))
            t = e + gap
        self.dur = t
        self.mp = [m[0] for m in T["marks"]]
        kt, kp = [0], [self.pos(T["lines"][0][2])]
        for i, (_, _, v, *_) in enumerate(T["lines"][1:], 1):
            p = self.pos(v)
            kt += [self.L[i - 1][1] - .1, self.L[i][0] + .9]
            kp += [kp[-1], p]
        kt.append(t + 9)
        kp.append(kp[-1])
        self.ts = np.arange(0, t + 1, .01)
        ker = np.hanning(45)
        self.pp = np.convolve(np.pad(np.interp(self.ts, kt, kp), 22, "edge"), ker / ker.sum(), "valid")
        v = np.zeros(len(self.ts))                               # camera har nayi line par ek jhatke se aage
        for i in range(1, len(self.L)):
            a = self.L[i][0]
            v += 1500 * np.exp(-((self.ts - a + .05) / .28) ** 2)
        self.vel, self.scr = v, np.cumsum(v + 26) * .01
        self.bits = [(self.r.random() * W, self.r.random() * (H + 200), self.r.choice([.4, .6, 1, 1, 1.5]), self.r.random()) for _ in range(130)]
        for i in range(1, len(self.L)):
            self.hit(self.L[i][0] - .2, "whoosh", .55)
        self.hit(.6, "thud", .8)

    def say(self, t, line, emo="docu"):
        if line not in self.ready:
            return super().say(t, line, emo)
        wav = self.ready[line]
        e = t + len(wav) / SR
        self.voice.append((t, wav))
        self.caps.append((t, e, K.clean(line)))
        return e

    def pos(self, v):
        """value -> 0..1 meter par (har do nishaan ke beech barabar doori)"""
        m = [x[0] for x in self.T["marks"]]
        up = m[0] < m[-1]
        idx = np.arange(len(m)) / (len(m) - 1)
        return float(np.interp(v, m, idx) if up else np.interp(v, m[::-1], idx[::-1]))

    def val(self, p):
        return float(np.interp(p, np.arange(len(self.mp)) / (len(self.mp) - 1), self.mp))

    def bed(self):
        """gehra sangeet: drone + dheemi dhadkan + ooncha tara"""
        n = int(self.dur * SR)
        t = np.arange(n) / SR
        k = 2 ** ({"chand": 0, "dharti": -2, "sharir": 1, "suraj": 2, "everest": 3, "dinosaur": -1, "chhota": 4, "antariksh": -3, "jwalamukhi": -2, "gayab": -4}.get(self.key, 0) / 12)
        out = np.zeros(n)
        for f, a in ((55, .5), (82.41, .34), (110, .24), (130.81, .16), (164.81, .11)):
            for dt in (-.17, .21):
                out += a * np.sin(2 * np.pi * (f * k + dt) * t + f) * (.72 + .28 * np.sin(2 * np.pi * t * (.05 + f / 4000) + f))
        beat = 60 / 84
        for i in range(int(self.dur / beat)):                    # dheemi thap, safar aage badhta lage
            j = int(i * beat * SR)
            x = np.arange(min(int(.34 * SR), n - j)) / SR
            out[j:j + len(x)] += (.9 if i % 4 == 0 else .5) * np.sin(2 * np.pi * (48 * x + 22 * (1 - np.exp(-x * 18)) / 18)) * np.exp(-x * 11)
        for i, (a, _) in enumerate(self.L):                      # har padaav par ghanti
            j = int(a * SR)
            f = 880 * k * (1, 1.122, 1.335, 1.498)[i % 4]
            x = np.arange(max(0, min(int(1.4 * SR), n - j))) / SR
            out[j:j + len(x)] += .42 * (np.sin(2 * np.pi * f * x) + .3 * np.sin(4 * np.pi * f * x)) * np.exp(-x * 4) * np.minimum(1, x * 200)
        out *= np.minimum(1, t / .5)
        return out / np.sqrt((out ** 2).mean()) * .062

    def back(self, c, t, p):
        st = [(self.pos(v), a, b) for v, a, b in self.T["sky"]]
        a, b = st[-1][1:]
        for (p0, a0, b0), (p1, a1, b1) in zip(st, st[1:]):
            if p <= p1:
                u = clamp((p - p0) / max(1e-6, p1 - p0))
                a, b = mixc(a0, a1, u), mixc(b0, b1, u)
                break
        c.drawRect(skia.Rect.MakeWH(W, H), fill((0, 0, 0), shader=K.vgrad(a, b)))
        S, v, w, d = float(np.interp(t, self.ts, self.scr)), float(np.interp(t, self.ts, self.vel)), self.T["way"], self.T["dust"]
        for i, (x, y, k, q) in enumerate(self.bits):
            yy = (y - w * S * k * .7) % (H + 200) - 100
            ln = min(60, v * .035 * k)
            al, cl = .25 + .6 * q, WHT
            if d == "star":
                al *= clamp((p - .12) / .15) if self.key == "chand" else 1
                al *= .6 + .4 * math.sin(t * 3 + i)
            elif d == "ember":
                cl, yy = (255, 170, 80), (yy - 40 * t * k) % (H + 200) - 100
            elif d == "cell":
                cl = (255, 130, 130)
            elif d == "snow":
                x = (x - 70 * t * k) % W
            elif d == "time":
                cl = (255, 240, 200)
            elif d == "dot":
                cl = (170, 220, 255)
            if ln > 5:
                c.drawLine(x, yy - ln, x, yy + ln, stroke(cl, 1.6 + 1.6 * k, al * .7))
            else:
                c.drawCircle(x + 8 * math.sin(t * .7 + 9 * q), yy, 1.5 + 2.3 * k, fill(cl, al * .8))

    def draw(self, c, t):
        T, L, w = self.T, self.L, self.T["way"]
        p = float(np.interp(t, self.ts, self.pp))
        self.back(c, t, p)
        for i, (_, _, _, art, note) in enumerate(T["lines"]):
            s, e = L[i]
            nx = L[i + 1][0] if i + 1 < len(L) else 1e9
            if not s - .4 < t < nx + .35:
                continue
            en = 1 if i == 0 else out3((t - s + .35) / .65)
            ex = smooth((t - nx + .38) / .6)
            y = CY + w * (1 - en) * 1500 - w * ex * 1500
            c.saveLayerAlpha(None, int(255 * clamp(min(1.6 * en, 1.5 * (1 - ex))))) if en < .7 or ex > 0 else c.save()
            art(c, CX, y, max(0, t - s), clamp((t - s) / max(.5, e - s)))
            if note:
                a = smooth((t - s - .45 * (e - s)) / .3)
                text(c, CX, y + 330, note, 82 if len(note) < 16 else 54, YEL, sw=11, a=a, scale=.85 + .15 * a)
            c.restore()
        c.drawRect(skia.Rect.MakeWH(W, H), skia.Paint(Shader=skia.GradientShader.MakeRadial(skia.Point(560, 960), 1250, [col((0, 0, 0), 0), col((0, 0, 0), .06), col((0, 0, 0), .62)], [0, .55, 1])))
        go = smooth((t - L[1][0] + .4) / .8)
        v = float(np.interp(t, self.ts, self.vel))
        if go > 0:
            T["craft"](c, 905, lerp(H + 200 if w < 0 else -250, 545, go) - w * v * .012, t)
        end = smooth((t - L[-1][1] - .2) / .4)
        if end > 0:
            c.drawRect(skia.Rect.MakeWH(W, H), fill((0, 0, 0), .72 * end))
            text(c, W / 2, 880, T["ask"][0], 96, WHT, sw=12, a=end, scale=.85 + .15 * end)
            text(c, W / 2, 1000, T["ask"][1], K.fit(T["ask"][1], 116, 940), YEL, sw=13, a=end, scale=.85 + .15 * end)
        self.meter(c, t, p, go)
        if "guess" in T:                                          # andaaza hai to saaf likho; guess = wo line jo pakki hai
            i = max(k for k, x in enumerate(L) if k == 0 or t >= x[0] - .1)
            sure = i == T["guess"] - 1
            K.rrect(c, 340, 334 if go > .5 else 392, 400, 58, 29, fill((30, 130, 70) if sure else (206, 84, 20), .92))
            text(c, 540, 364 if go > .5 else 422, "पक्की जानकारी" if sure else "सिर्फ़ अंदाज़ा", 36, WHT)
        K.captions(c, self.caps, t, y=1450, size=76)

    def meter(self, c, t, p, a):
        T = self.T
        if a < 1:
            q = smooth((t - .1) / .3) * (1 - a)
            text(c, W / 2, 225, T["hook"][0], K.fit(T["hook"][0], 74, 940), WHT, sw=9, a=q)
            text(c, W / 2, 325, T["hook"][1], K.fit(T["hook"][1], 108, 960), (255, 226, 60), sw=12, a=q, scale=.9 + .1 * q)
        if a <= 0:
            return
        K.rrect(c, 230, 158, 620, 158, 34, fill((4, 10, 26), .66 * a))
        K.rrect(c, 230, 158, 620, 158, 34, stroke((120, 214, 255), 4, .8 * a))
        s = T["fmt"](self.val(p))
        text(c, 540, 216, s, K.fit(s, 100, 570), WHT, a=a)
        text(c, 540, 287, T["unit"] if s != "आज" else "अभी भी" if self.key == "dinosaur" else "पहला दिन", 38, (140, 220, 255), a=a)
        x, y0, y1 = 58, 420, 1330
        if T["way"] < 0:
            y0, y1 = y1, y0
        c.drawLine(x, y0, x, y1, stroke(WHT, 8, .3 * a))
        yp = lerp(y0, y1, p)
        c.drawLine(x, y0, x, yp, stroke((120, 214, 255), 8, .95 * a))
        n = len(T["marks"]) - 1
        for i, (_, nm) in enumerate(T["marks"]):
            ym, on = lerp(y0, y1, i / n), p >= i / n - .004
            c.drawCircle(x, ym, 11, fill(YEL if on else (190, 206, 224), a))
            text(c, x + 24, ym, nm, 33, (255, 224, 90) if on else (224, 232, 244), "l", sw=6, a=(1 if on else .7) * a)
        glow(c, x, yp, 46, (120, 220, 255), .9 * a)
        c.drawPath(K.poly([(x - 34, yp - 17), (x - 8, yp), (x - 34, yp + 17)]), fill(WHT, a))


def main():
    if sys.argv[1] == "--stills":
        K.Film.mute = True
        f = Trip(sys.argv[3])
        ts = [float(x) for x in sys.argv[4].split(",")] if len(sys.argv) > 4 else [a + (b - a) * .82 for a, b in f.L] + [f.dur - .4, (f.L[2][0] - .1)]
        print(sys.argv[3], "dur", round(f.dur, 1))
        K.stills(f, ts, sys.argv[2], 6, 300)
        return
    f = Trip(sys.argv[2])
    K.render(f, sys.argv[1])
    report3d()
    print("✅", sys.argv[1], round(f.dur, 1), "s", E.TTS_USED)


if __name__ == "__main__":
    main()
