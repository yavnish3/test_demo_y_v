"""Toon engine: bade sir wale kirdaar + roshni wale scene + har line par naya shot (sab Skia se draw, koi image AI nahi).

    python stickman/toon.py out.mp4            # sample kahani
    python stickman/toon.py --stills out.png   # sirf frames
"""
import math
import random
import sys
from functools import lru_cache

import numpy as np
import skia

import fmtkit as K
from fmtkit import H, W, back, clamp, lerp, mixc, smooth, text

INK = (22, 18, 32)
SW, SH = 1800, 1920                         # scene ki duniya (camera iske andar ghoomta hai)
BM = skia.BlendMode


# ───────────── brush
def P(col, a=1.0, blur=0, mode=None, shader=None):
    p = K.fill(col, a, blur, shader)
    if mode is not None:
        p.setBlendMode(mode)
    return p


def dark(c, k=.75):
    return tuple(int(v * k) for v in c)


def light(c, k=.3):
    return mixc(c, (255, 255, 255), k)


def path(pts, close=True, curve=False):
    b = skia.PathBuilder()
    b.moveTo(*pts[0])
    if curve:
        n = len(pts)
        for i in range(n if close else n - 1):
            p0, p1, p2, p3 = pts[i - 1 if close or i else 0], pts[i], pts[(i + 1) % n], pts[(i + 2) % n if close else min(i + 2, n - 1)]
            b.cubicTo(p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6, p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6, *p2)
    else:
        for p in pts[1:]:
            b.lineTo(*p)
    if close:
        b.close()
    return b.detach()


def shape(c, p, col, ol=7, bot=None):
    r = p.getBounds()
    c.drawPath(p, P(col, shader=K.vgrad(light(col, .10), bot or dark(col, .82), r.top(), r.bottom())))
    if ol:
        c.drawPath(p, K.stroke(INK, ol))


def box(c, x, y, w, h, col, r=6, ol=7, side=.16):
    R = skia.Rect.MakeXYWH(x, y, w, h)
    c.drawRoundRect(R, r, r, P(col, shader=K.vgrad(light(col, .10), dark(col, .84), y, y + h)))
    if side and w > 30:
        c.save()
        c.clipRect(R)
        c.drawRect(skia.Rect.MakeXYWH(x + w * .8, y, w * .2, h), P((10, 6, 40), side))
        c.restore()
    if ol:
        c.drawRoundRect(R, r, r, K.stroke(INK, ol))


def oval(c, x, y, rx, ry, col, ol=7, a=1):
    R = skia.Rect.MakeLTRB(x - rx, y - ry, x + rx, y + ry)
    c.drawOval(R, P(col, a))
    if ol:
        c.drawOval(R, K.stroke(INK, ol, a))


def glow(c, x, y, r, col, a=.6):
    sh = skia.GradientShader.MakeRadial(skia.Point(x, y), r, [K.col(col, a), K.col(col, a * .35), K.col(col, 0)], [0, .4, 1])
    c.drawCircle(x, y, r, P(col, 1, mode=BM.kScreen, shader=sh))


def beam(c, pts, col, a=.3, blur=22):
    c.drawPath(path(pts), P(col, a, blur, BM.kScreen))


def line(c, pts, w, col=INK, a=1.0, curve=False):
    c.drawPath(path(pts, False, curve), K.stroke(col, w, a))


# ───────────── scene ke tukde
def floor(c, y, col, wood=True, seed=1):
    c.drawRect(skia.Rect.MakeLTRB(0, y, SW, SH), P(col, shader=K.vgrad(light(col, .08), dark(col, .55), y, SH)))
    if wood:
        for i in range(-14, 34):
            line(c, [(900 + (i * 100 - 900) * .8, y), (900 + (i * 100 - 900) * 2.1, SH)], 4, dark(col, .6), .7)
        for k, yy in enumerate((y + 60, y + 150, y + 280, y + 450)):
            line(c, [(0, yy), (SW, yy)], 3, dark(col, .6), .35)
    box(c, -20, y - 34, SW + 40, 34, light(col, .22), 0, 6, 0)


def window(c, x, y, w, h, sky, night, curtain=(196, 70, 70), seed=3):
    rnd = random.Random(seed)
    box(c, x - 18, y - 18, w + 36, h + 36, (118, 76, 52), 6, 8, 0)
    c.save()
    c.clipRect(skia.Rect.MakeXYWH(x, y, w, h))
    c.drawRect(skia.Rect.MakeXYWH(x, y, w, h), P(sky[0], shader=K.vgrad(sky[0], sky[1], y, y + h)))
    if night:
        oval(c, x + w * .74, y + h * .2, 34, 34, (255, 246, 210), 0)
        glow(c, x + w * .74, y + h * .2, 150, (255, 240, 200), .6)
    else:
        oval(c, x + w * .3, y + h * .3, 46, 46, (255, 250, 220), 0)
        glow(c, x + w * .3, y + h * .3, 300, (255, 230, 150), .9)
    bx = x - 20
    while bx < x + w:
        bw, bh = rnd.randint(50, 95), rnd.uniform(.25, .6) * h
        cc = mixc(sky[1], (26, 24, 58) if night else (90, 110, 160), .75)
        c.drawRect(skia.Rect.MakeXYWH(bx, y + h - bh, bw, bh), P(cc))
        for a in range(int(bw // 24)):
            for b in range(int(bh // 34)):
                if rnd.random() < (.5 if night else .25):
                    c.drawRect(skia.Rect.MakeXYWH(bx + 8 + a * 24, y + h - bh + 12 + b * 34, 11, 16), P((255, 214, 110) if night else (190, 214, 240)))
        bx += bw + 4
    c.restore()
    c.drawRect(skia.Rect.MakeXYWH(x, y, w, h), K.stroke(INK, 7))
    line(c, [(x + w / 2, y), (x + w / 2, y + h)], 14, (118, 76, 52))
    line(c, [(x, y + h * .45), (x + w, y + h * .45)], 14, (118, 76, 52))
    line(c, [(x - 90, y - 46), (x + w + 90, y - 46)], 14, (70, 50, 44))
    for sx, d in ((x - 74, 1), (x + w + 74, -1)):
        shape(c, path([(sx, y - 46), (sx + d * 130, y - 46), (sx + d * 96, y + h * .5), (sx + d * 54, y + h + 70), (sx, y + h + 80)], curve=False), curtain)
        for k in (.3, .62):
            line(c, [(sx + d * 130 * k, y - 40), (sx + d * 70 * k, y + h + 60)], 5, dark(curtain, .7))


def frame_pic(c, x, y, w, h, kind=0):
    box(c, x, y, w, h, (150, 100, 58), 4, 7, 0)
    c.save()
    c.clipRect(skia.Rect.MakeXYWH(x + 16, y + 16, w - 32, h - 32))
    c.drawPaint(P((170, 214, 236)))
    oval(c, x + w * .7, y + h * .35, 22, 22, (255, 214, 90), 0)
    c.drawPath(path([(x, y + h), (x + w * .35, y + h * .4), (x + w * .6, y + h * .7), (x + w * .8, y + h * .5), (x + w, y + h)]), P((96, 150, 96)))
    c.restore()
    c.drawRect(skia.Rect.MakeXYWH(x + 16, y + 16, w - 32, h - 32), K.stroke(INK, 5))


def plant(c, x, y, s=1.0):
    for a in (-60, -34, -10, 14, 38, 62):
        r = math.radians(a - 90)
        q = (x + math.cos(r) * 190 * s, y - 80 * s + math.sin(r) * 190 * s)
        n = (math.cos(r + 1.57) * 30 * s, math.sin(r + 1.57) * 30 * s)
        m = (lerp(x, q[0], .55), lerp(y - 80 * s, q[1], .55))
        shape(c, path([(x, y - 80 * s), (m[0] + n[0], m[1] + n[1]), q, (m[0] - n[0], m[1] - n[1])], curve=True), (66, 142, 88), 5)
    shape(c, path([(x - 62 * s, y - 100 * s), (x + 62 * s, y - 100 * s), (x + 44 * s, y), (x - 44 * s, y)]), (196, 104, 66))


def ambience(c, tint, a=.35, vig=.55):
    """Poore scene ka rang + kone andhere"""
    c.drawRect(skia.Rect.MakeWH(SW, SH), P(tint, a, mode=BM.kMultiply))
    sh = skia.GradientShader.MakeRadial(skia.Point(SW / 2, SH * .5), 1250, [K.col((0, 0, 0), 0), K.col((8, 4, 30), vig)], [.45, 1])
    c.drawRect(skia.Rect.MakeWH(SW, SH), P((0, 0, 0), 1, shader=sh))


def bg_bedroom(c, night=False):
    wall = (96, 98, 160) if night else (240, 196, 142)
    c.drawRect(skia.Rect.MakeWH(SW, SH), P(wall, shader=K.vgrad(dark(wall, .72), light(wall, .1), 0, 1300)))
    for i in range(19):
        line(c, [(i * 100, 0), (i * 100, 1300)], 5, dark(wall, .9), .5)
    floor(c, 1300, (150, 96, 66))
    window(c, 1130, 330, 380, 500, ((24, 28, 84), (120, 84, 160)) if night else ((130, 200, 250), (255, 226, 170)), night)
    frame_pic(c, 90, 420, 230, 180)
    box(c, 760, 380, 230, 22, (130, 84, 56), 3, 6, 0)                                  # shelf
    for i, (w, h, cc) in enumerate([(30, 120, (210, 80, 70)), (26, 100, (80, 140, 200)), (34, 132, (240, 190, 80)), (28, 108, (110, 170, 110)), (26, 90, (170, 110, 190))]):
        box(c, 776 + i * 38, 380 - h, w, h, cc, 2, 5, 0)
    # palang
    box(c, 60, 860, 60, 560, (120, 72, 50), 14)
    box(c, 90, 1130, 760, 170, (240, 236, 226), 40)
    shape(c, path([(320, 1110), (700, 1100), (872, 1130), (880, 1330), (320, 1330)], curve=False), (84, 122, 196) if not night else (70, 84, 160))
    for k in range(4):
        line(c, [(400 + k * 120, 1112), (410 + k * 124, 1330)], 5, (60, 84, 150))
    box(c, 90, 1320, 790, 70, (130, 80, 54), 8)
    box(c, 850, 1060, 44, 400, (120, 72, 50), 14)
    shape(c, path([(120, 1080), (300, 1066), (324, 1150), (130, 1160)], curve=True), (252, 250, 244))
    # side table + lamp
    box(c, 960, 1130, 190, 210, (140, 92, 62), 8)
    box(c, 984, 1170, 142, 60, (164, 110, 74), 6, 5, 0)
    oval(c, 1055, 1200, 8, 8, (240, 200, 90), 4)
    box(c, 1044, 1030, 22, 100, (210, 170, 90), 4, 5, 0)
    shape(c, path([(1010, 930), (1100, 930), (1134, 1040), (976, 1040)]), (250, 214, 130))
    c.drawOval(skia.Rect.MakeLTRB(300, 1500, 1500, 1720), P((168, 74, 82)))
    c.drawOval(skia.Rect.MakeLTRB(300, 1500, 1500, 1720), K.stroke(INK, 7))
    c.drawOval(skia.Rect.MakeLTRB(370, 1524, 1430, 1696), K.stroke((240, 200, 150), 8, .8))
    if night:
        ambience(c, (92, 96, 190), .62, .7)
        glow(c, 1055, 990, 560, (255, 190, 90), .75)
        beam(c, [(1130, 330), (1510, 330), (1200, 1800), (500, 1800)], (120, 150, 255), .16, 40)
    else:
        ambience(c, (255, 222, 190), .35, .5)
        beam(c, [(1130, 330), (1510, 330), (1150, 1850), (380, 1850)], (255, 224, 150), .34, 36)


def bg_street(c):
    c.drawRect(skia.Rect.MakeWH(SW, SH), P((0, 0, 0), shader=K.vgrad((74, 58, 140), (255, 164, 110), 0, 1200)))
    oval(c, 960, 860, 120, 120, (255, 226, 150), 0)
    glow(c, 960, 860, 620, (255, 190, 110), .8)
    rnd = random.Random(8)
    x = 0
    while x < SW:
        w, h = rnd.randint(110, 190), rnd.randint(360, 760)
        c.drawRect(skia.Rect.MakeXYWH(x, 1180 - h, w, h), P((112, 78, 146), shader=K.vgrad((84, 62, 136), (190, 110, 140), 1180 - h, 1180)))
        for a in range(w // 40):
            for b in range(h // 56):
                if rnd.random() < .45:
                    c.drawRect(skia.Rect.MakeXYWH(x + 14 + a * 40, 1200 - h + b * 56, 18, 28), P((255, 218, 130), .9))
        x += w + 6
    # sadak
    c.drawRect(skia.Rect.MakeLTRB(0, 1340, SW, SH), P((92, 84, 112), shader=K.vgrad((128, 108, 126), (56, 50, 84), 1340, SH)))
    box(c, -20, 1300, SW + 40, 70, (176, 158, 160), 0, 6, 0)
    for i in range(9):
        line(c, [(i * 230, 1304), (i * 230 - 20, 1366)], 5, (110, 96, 110))
    for i in range(6):
        shape(c, path([(120 + i * 330, 1660), (300 + i * 330, 1660), (280 + i * 330, 1690), (90 + i * 330, 1690)]), (240, 226, 200), 0)
    # dukaane
    for (x, w, h, cc, aw, nm) in ((-40, 480, 760, (206, 120, 96), (222, 72, 70), "किराना"), (1330, 520, 820, (110, 150, 168), (70, 130, 190), "मोबाइल")):
        box(c, x, 1310 - h, w, h, cc, 4, 9, .2)
        for k in range(2):
            box(c, x + 70 + k * 210, 1310 - h + 60, 120, 150, (255, 220, 140), 4, 7, 0)
            line(c, [(x + 130 + k * 210, 1310 - h + 60), (x + 130 + k * 210, 1310 - h + 210)], 6)
        box(c, x + 40, 1310 - 330, w - 80, 330, (60, 44, 60), 4, 8, 0)
        c.drawRect(skia.Rect.MakeXYWH(x + 48, 1310 - 322, w - 96, 318), P((255, 190, 100), shader=K.vgrad((255, 214, 130), (180, 96, 70), 990, 1310)))
        for r in range(3):
            box(c, x + 48, 1060 + r * 84, w - 96, 12, (120, 74, 56), 0, 4, 0)
            for q in range(int((w - 120) // 46)):
                box(c, x + 62 + q * 46, 1060 + r * 84 - 46 - (q * 7 + r * 5) % 14, 30, 46 + (q * 7 + r * 5) % 14, ((220, 90, 80), (90, 160, 200), (250, 200, 90), (120, 180, 120), (230, 230, 220))[(q + r * 2) % 5], 4, 4, 0)
        n = 8
        for k in range(n):
            x0, x1 = x + 10 + k * (w - 20) / n, x + 10 + (k + 1) * (w - 20) / n
            shape(c, path([(x0, 930), (x1, 930), (x1 + (k - 3) * 5, 1030), (x0 + (k - 4) * 5, 1030)]), aw if k % 2 else (250, 240, 226), 6)
        box(c, x + 90, 830, w - 180, 92, (44, 36, 66), 10, 7, 0)
        text(c, x + w / 2, 878, nm, 60, (255, 224, 130))
        glow(c, x + w / 2, 1130, 420, (255, 180, 90), .5)
    # taar + jhaalar
    for (y0, y1, sag) in ((420, 520, 130), (560, 480, 120)):
        pts = [(u * SW, lerp(y0, y1, u) + sag * 4 * u * (1 - u)) for u in np.linspace(0, 1, 30)]
        line(c, pts, 5, (40, 28, 60))
        for k in range(1, 29, 2):
            cc = ((255, 206, 96), (255, 120, 120), (130, 220, 255))[k % 3]
            oval(c, pts[k][0], pts[k][1] + 16, 13, 17, cc, 4)
            glow(c, pts[k][0], pts[k][1] + 16, 80, cc, .7)
    box(c, 560, 520, 22, 830, (70, 60, 84), 4, 6)                                       # khamba
    line(c, [(571, 540), (690, 520)], 14, (70, 60, 84))
    shape(c, path([(650, 520), (740, 520), (766, 566), (624, 566)]), (250, 220, 140))
    ambience(c, (255, 200, 200), .28, .55)
    beam(c, [(640, 566), (750, 566), (960, 1700), (430, 1700)], (255, 214, 140), .28, 34)
    glow(c, 695, 566, 260, (255, 220, 150), .8)


def bg_office(c):
    c.drawRect(skia.Rect.MakeWH(SW, SH), P((0, 0, 0), shader=K.vgrad((70, 92, 128), (150, 178, 196), 0, 1300)))
    for i in range(4):                                                                  # sheeshe ki deewar
        x = 40 + i * 440
        c.drawRect(skia.Rect.MakeXYWH(x, 260, 420, 860), P((0, 0, 0), shader=K.vgrad((86, 116, 196), (255, 176, 136), 260, 1120)))
        rnd, bx = random.Random(i + 20), x
        while bx < x + 400:
            w, h = rnd.randint(50, 90), rnd.randint(200, 600)
            w = min(w, x + 420 - bx)
            c.drawRect(skia.Rect.MakeXYWH(bx, 1120 - h, w, h), P((70, 70, 130), shader=K.vgrad((62, 66, 130), (168, 110, 140), 1120 - h, 1120)))
            for a in range(int(w // 26)):
                for b in range(h // 40):
                    if rnd.random() < .45:
                        c.drawRect(skia.Rect.MakeXYWH(bx + 8 + a * 26, 1132 - h + b * 40, 12, 18), P((255, 222, 150)))
            bx += w + 5
        c.drawRect(skia.Rect.MakeXYWH(x, 260, 420, 860), K.stroke((50, 56, 76), 16))
        beam(c, [(x + 60, 270), (x + 150, 270), (x + 60, 1110), (x - 0, 1110)], (255, 255, 255), .12, 6)
    c.drawRect(skia.Rect.MakeLTRB(0, 0, SW, 200), P((60, 70, 96)))
    for i in range(4):
        box(c, 120 + i * 450, 130, 260, 40, (255, 250, 226), 6, 6, 0)
    floor(c, 1300, (104, 116, 146), True)
    for x, scr in ((40, (110, 210, 240)), (1240, (120, 230, 170))):                      # mez
        box(c, x, 1150, 540, 34, (190, 142, 100), 4, 7, 0)
        box(c, x + 24, 1184, 150, 230, (150, 106, 78), 4)
        box(c, x + 480, 1184, 30, 230, (150, 106, 78), 4)
        box(c, x + 210, 950, 260, 168, (44, 48, 66), 12, 7, 0)
        c.drawRect(skia.Rect.MakeXYWH(x + 226, 966, 228, 136), P(scr))
        for k in range(5):
            line(c, [(x + 244, 986 + k * 24), (x + 330 + (k * 53) % 100, 986 + k * 24)], 8, (255, 255, 255), .8)
        box(c, x + 324, 1118, 32, 32, (60, 64, 84), 2, 5, 0)
        glow(c, x + 340, 1034, 300, scr, .4)
        box(c, x + 60, 1106, 40, 44, (222, 80, 74), 6, 6, 0)
        for k in range(4):
            box(c, x + 120, 1138 - k * 12, 76, 12, (250, 246, 236), 1, 4, 0)
    plant(c, 1130, 1330, 1.15)
    ambience(c, (210, 214, 255), .3, .55)
    for i in range(4):
        glow(c, 250 + i * 450, 160, 420, (255, 244, 214), .45)


def bg_bath(c):
    c.drawRect(skia.Rect.MakeWH(SW, SH), P((96, 170, 176), shader=K.vgrad((62, 120, 134), (120, 196, 198), 0, SH)))
    for i in range(16):
        line(c, [(i * 120, 0), (i * 120, SH)], 4, (70, 134, 146), .8)
    for i in range(17):
        line(c, [(0, i * 120), (SW, i * 120)], 4, (70, 134, 146), .8)
    for a, b in ((1, 4), (13, 3), (2, 10), (12, 9), (14, 12)):
        box(c, a * 120, b * 120, 120, 120, (150, 214, 210), 0, 4, 0)
    ambience(c, (150, 170, 220), .45, .7)


BGS = {"day": bg_bedroom, "night": lambda c: bg_bedroom(c, True), "street": bg_street, "office": bg_office, "bath": bg_bath}
LIGHT = {"day": ((255, 226, 170), (92, 60, 110)), "night": ((120, 140, 255), (30, 22, 80)), "street": ((255, 190, 130), (70, 40, 110)),
         "office": ((255, 236, 220), (60, 64, 130)), "bath": ((220, 250, 255), (40, 70, 110)), "red": ((255, 90, 80), (40, 10, 40))}


@lru_cache(maxsize=None)
def bg(name):
    s = skia.Surface(int(SW * 1.25), int(SH * 1.25))
    c = s.getCanvas()
    c.scale(1.25, 1.25)
    BGS[name](c)
    return s.makeImageSnapshot()


# ───────────── kirdaar.   (0,0) = pair ke beech zameen, upar = minus
LOOK = {
    "hero": dict(hair="messy", hc=(62, 40, 34), top=(232, 92, 62), bot=(58, 76, 128)),
    "mom": dict(hair="bun", hc=(48, 32, 40), top=(222, 70, 128), bot=(222, 70, 128), saree=(250, 196, 80), bindi=True),
    "boss": dict(hair="bald", hc=(90, 84, 92), top=(56, 66, 104), bot=(44, 50, 80), tie=(214, 60, 60), glasses=True, stache=True, fat=1.3),
    "sabzi": dict(hair="scarf", hc=(70, 70, 76), top=(70, 150, 110), bot=(70, 150, 110), saree=(236, 110, 70), bindi=True, scarf=(236, 110, 70)),
    "uncle": dict(hair="side", hc=(130, 126, 134), top=(120, 160, 200), bot=(96, 84, 80), stache=True, fat=1.15),
    "friend": dict(hair="curly", hc=(40, 28, 30), top=(120, 90, 190), bot=(60, 60, 80)),
    "girl": dict(hair="long", hc=(52, 30, 30), top=(250, 180, 70), bot=(70, 90, 150)),
}
EX = {  # aankh, bhaun ki oonchai, bhaun ka jhukav, muh
    "normal": ("dot", 0, 0, "smile"), "happy": ("arc", 14, -4, "grin"), "smirk": ("half", 4, 10, "smirk"), "shock": ("wide", 34, -10, "o"),
    "scared": ("wide", 26, -22, "wobble"), "bored": ("half", -4, 0, "flat"), "sleepy": ("shut", 0, -6, "flat"), "proud": ("arc", 16, 0, "smirk"),
    "sweet": ("dot", 16, -8, "grin"), "angry": ("dot", -14, 24, "sad"), "think": ("side", 14, 12, "flat"), "scream": ("wide", 40, -14, "scream"),
}
POSE = {  # baaya haath, daaya haath (x,y), haath ka dhang, sir ka jhukav, jhuk
    "stand": ((-150, -330), (150, -330), "fist", "fist", 0, 0),
    "hips": ((-128, -372), (128, -372), "fist", "fist", 3, 0),
    "point": ((-140, -350), (270, -560), "fist", "point", 4, 4),
    "pointup": ((-140, -350), (215, -760), "fist", "point", -5, 0),
    "wave": ((-140, -350), (240, -720), "fist", "open", 5, 0),
    "shock": ((-235, -640), (235, -640), "open", "open", 0, -5),
    "cheeks": ((-150, -640), (150, -640), "open", "open", 0, -2),
    "shrug": ((-255, -520), (255, -520), "open", "open", -7, 0),
    "chest": ((-140, -350), (30, -470), "fist", "open", -5, -4),
    "tray": ((-110, -450), (150, -450), "fist", "fist", 0, 0),
    "stretch": ((-190, -900), (200, -910), "fist", "fist", -8, -3),
    "chin": ((-130, -360), (70, -590), "fist", "fist", 7, 0),
    "phone": ((-140, -350), (176, -700), "fist", "fist", 6, 0),
}


def mixp(a, b, u):
    a, b, u = POSE[a], POSE[b], back(u) if u < 1 else 1
    m = lambda p, q: (lerp(p[0], q[0], u), lerp(p[1], q[1], u))
    return m(a[0], b[0]), m(a[1], b[1]), *(b if u > .4 else a)[2:4], lerp(a[4], b[4], u), lerp(a[5], b[5], u)


def limb(c, a, b, l1, l2, side, w=25):
    """Do haddi wala haath/pair; lautata hai: beech ka jod"""
    dx, dy = b[0] - a[0], b[1] - a[1]
    d = clamp(math.hypot(dx, dy), 1, (l1 + l2) * .995)
    u = math.atan2(dy, dx)
    k = math.acos(clamp((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1, 1))
    j = (a[0] + math.cos(u + side * k) * l1, a[1] + math.sin(u + side * k) * l1)
    e = (a[0] + math.cos(u) * d, a[1] + math.sin(u) * d)
    b_ = skia.PathBuilder()
    b_.moveTo(*a)
    b_.quadTo(j[0] * 1.12 - (a[0] + e[0]) * .06, j[1] * 1.12 - (a[1] + e[1]) * .06, *e)
    p = b_.detach()
    c.drawPath(p, K.stroke((120, 110, 150), w + 7, .55))
    c.drawPath(p, K.stroke(INK, w))
    return j, e


def glove(c, p, ang, kind, flip=1):
    c.save()
    c.translate(*p)
    c.rotate(math.degrees(ang))
    c.scale(1, flip)
    wh, st = P((250, 250, 252)), K.stroke(INK, 7)
    fing = {"open": [(-46, 44), (-18, 58), (12, 58), (40, 44)], "point": [(-6, 74)], "fist": []}[kind]
    for a, ln in fing:
        r = math.radians(a)
        q = (18 + math.cos(r) * ln, math.sin(r) * ln)
        line(c, [(16, math.sin(r) * 16), q], 29)
    c.drawCircle(18, 0, 33, st)
    line(c, [(10, -18), (24, -44)], 28)
    for a, ln in fing:
        r = math.radians(a)
        line(c, [(16, math.sin(r) * 16), (18 + math.cos(r) * ln, math.sin(r) * ln)], 16, (250, 250, 252))
    line(c, [(10, -18), (24, -44)], 15, (250, 250, 252))
    c.drawCircle(18, 0, 31, wh)
    if kind != "open":
        for k in (-10, 4, 18):
            line(c, [(30, k), (45, k)], 5, INK, .8)
    line(c, [(-14, -20), (-14, 20)], 13, (250, 250, 252))
    c.restore()


def hair(c, lk, front):
    k, h = lk["hair"], lk["hc"]
    if not front:
        if k == "bun":
            shape(c, path([(-60, -230), (0, -290), (62, -230), (30, -170), (-30, -170)], curve=True), h, 8)
            shape(c, path([(-186, -20), (-150, -150), (0, -196), (150, -150), (186, -20), (168, 90), (-168, 90)], curve=True), h, 8)
        if k == "long":
            shape(c, path([(-196, 0), (-150, -160), (0, -206), (150, -160), (196, 0), (214, 210), (120, 250), (-120, 250), (-214, 210)], curve=True), h, 8)
        if k == "pony":
            shape(c, path([(120, -150), (230, -150), (280, -20), (250, 130), (200, 40), (150, -60)], curve=True), h, 8)
        if k == "bob":
            shape(c, path([(-206, 0), (-160, -160), (0, -210), (160, -160), (206, 0), (216, 120), (150, 150), (-150, 150), (-216, 120)], curve=True), h, 8)
        if k == "scarf":
            shape(c, path([(-206, 10), (-160, -160), (0, -214), (160, -160), (206, 10), (190, 170), (0, 214), (-190, 170)], curve=True), lk["scarf"], 9)
        return
    if k == "messy":
        shape(c, path([(-178, -30), (-196, -110), (-160, -120), (-150, -186), (-96, -170), (-50, -226), (-10, -184), (60, -224), (76, -176), (140, -178),
                       (146, -122), (190, -100), (172, -34), (130, -84), (86, -70), (40, -108), (-10, -76), (-64, -106), (-110, -66), (-150, -70)]), h, 8)
        line(c, [(-90, -140), (-40, -170), (20, -160)], 6, light(h, .3), .8, True)
    elif k == "spiky":
        shape(c, path([(-180, -20), (-214, -120), (-160, -130), (-170, -220), (-100, -180), (-70, -262), (-20, -190), (40, -268), (70, -186), (150, -226),
                       (146, -140), (212, -130), (178, -20), (130, -100), (-130, -100)]), h, 8)
    elif k in ("cap", "police", "chef", "party"):
        for d in (-1, 1):
            shape(c, path([(d * 186, -60), (d * 184, 14), (d * 160, 20), (d * 158, -60)]), h, 7)
        if k == "chef":
            shape(c, path([(-130, -110), (-190, -230), (-120, -300), (-40, -330), (50, -330), (130, -296), (190, -226), (130, -110)], curve=True), (250, 250, 252), 9)
            box(c, -140, -150, 280, 60, (236, 238, 246), 10, 8, 0)
        elif k == "party":
            shape(c, path([(-120, -140), (0, -390), (120, -140)]), lk["top"], 9)
            for x, y in ((-40, -190), (30, -230), (0, -310), (56, -170)):
                oval(c, x, y, 13, 13, (255, 224, 110), 0)
            oval(c, 0, -392, 26, 26, (255, 255, 255), 7)
        else:
            cc = (60, 80, 150) if k == "police" else lk["cap"]
            shape(c, path([(-184, -74), (-170, -170), (-80, -228), (80, -228), (170, -170), (184, -74)], curve=False), cc, 9)
            shape(c, path([(-190, -92), (190, -92), (214, -44), (0, -66), (-214, -44)] if k == "police" else [(-60, -96), (190, -96), (270, -52), (60, -60)]), dark(cc, .75), 8)
            oval(c, 0, -150, 26, 26, (250, 210, 90) if k == "police" else light(cc, .6), 6)
    elif k in ("pony", "bob"):
        shape(c, path([(-182, -6), (-176, -110), (-90, -186), (0, -196), (90, -186), (176, -110), (182, -6), (150, -86), (60, -100), (-20, -70), (-120, -96)]), h, 8)
        if k == "pony":
            oval(c, 128, -150, 24, 24, lk["top"], 6)
    elif k in ("bun", "scarf", "long"):
        shape(c, path([(-178, -10), (-168, -110), (-80, -186), (0, -194), (80, -186), (168, -110), (178, -10), (130, -80), (0, -150), (-130, -80)]), h, 8)
        line(c, [(0, -190), (0, -152)], 6, (214, 50, 60) if k == "bun" else dark(h, .6))
        if k == "scarf":
            shape(c, path([(-200, -4), (-160, -150), (0, -212), (160, -150), (200, -4), (160, -92), (0, -170), (-160, -92)]), lk["scarf"], 8)
    elif k == "bald":
        for s in (-1, 1):
            shape(c, path([(s * 178, -40), (s * 196, 10), (s * 176, 50), (s * 158, 10)], curve=True), h, 7)
        line(c, [(-30, -172), (-4, -206), (26, -176)], 7, INK, 1, True)
        c.drawOval(skia.Rect.MakeLTRB(-100, -150, -40, -112), P((255, 255, 255), .9, 5))
    elif k == "side":
        shape(c, path([(-180, -20), (-172, -120), (-90, -186), (40, -196), (150, -130), (180, -20), (140, -90), (20, -120), (-120, -110)]), h, 8)
    elif k == "curly":
        for i in range(13):
            a = math.radians(180 + i * 15)
            oval(c, math.cos(a) * 168, -34 + math.sin(a) * 150, 48, 48, h, 8)
        for i in range(9):
            a = math.radians(190 + i * 20)
            oval(c, math.cos(a) * 120, -50 + math.sin(a) * 100, 46, 46, h, 0)


def face(c, lk, ex, look, talk, t, seed):
    eye, up, sl, mouth = EX[ex]
    lx, ly = look[0] * 26, look[1] * 20
    blink = (t * 1.0 + seed * 1.7) % 3.3 < .11 and eye != "wide"
    for s in (-1, 1):
        x, y = s * 62 + lx, -4 + ly
        if eye == "wide":
            oval(c, x, y, 47, 52, (255, 255, 255), 8)
            oval(c, x + look[0] * 15, y + look[1] * 14, 15, 18, INK, 0)
            oval(c, x + look[0] * 15 - 5, y + look[1] * 14 - 7, 5, 5, (255, 255, 255), 0)
        elif eye == "shut" or blink:
            line(c, [(x - 26, y), (x, y + 10), (x + 26, y)], 9, INK, 1, True)
        elif eye == "arc":
            line(c, [(x - 27, y + 12), (x, y - 20), (x + 27, y + 12)], 11, INK, 1, True)
        else:
            oval(c, x + (10 if eye == "side" else 0), y, 19, 28, INK, 0)
            oval(c, x + (10 if eye == "side" else 0) - 6, y - 10, 6, 8, (255, 255, 255), 0)
            if eye == "half":
                c.drawRect(skia.Rect.MakeLTRB(x - 30, y - 36, x + 30, y - 8), P(lk.get("skin", (246, 246, 250))))
                line(c, [(x - 31, y - 8), (x + 31, y - 8)], 9)
        line(c, [(x - 32, y - 62 - up + (sl if s > 0 else -sl) * (-.5)), (x, y - 70 - up), (x + 32, y - 62 - up + (sl if s > 0 else -sl) * (.5) * -1)] if not sl
             else [(x - s * 32, y - 62 - up + sl), (x + s * 32, y - 66 - up - sl * .4)], 12, lk["hc"] if lk["hair"] not in ("bald",) else (80, 74, 84), 1, not sl)
    if ex in ("happy", "sweet", "proud"):
        for s in (-1, 1):
            c.drawOval(skia.Rect.MakeLTRB(s * 112 + lx - 26, 36, s * 112 + lx + 26, 64), P((255, 110, 120), .45, 7))
    if lk.get("bindi"):
        oval(c, lx, -66 + ly, 10, 10, (214, 40, 60), 0)
    if lk.get("ear"):
        for d in (-1, 1):
            oval(c, d * 180, 62, 15, 19, (255, 214, 90), 5)
    if lk.get("beard"):
        shape(c, path([(-176, 20), (-150, 60), (-70, 50), (0, 44), (70, 50), (150, 60), (176, 20), (160, 118), (84, 176), (0, 200), (-84, 176), (-160, 118)]), lk["hc"], 8)
    if lk.get("shades"):
        for d in (-1, 1):
            box(c, d * 62 + lx - 54, -44 + ly, 108, 76, (30, 28, 44), 26, 8, 0)
            line(c, [(d * 62 + lx - 26, -26 + ly), (d * 62 + lx - 6, -30 + ly)], 9, (255, 255, 255), .8)
        line(c, [(lx - 10, -20 + ly), (lx + 10, -20 + ly)], 10)
    if lk.get("glasses"):
        for s in (-1, 1):
            c.drawRoundRect(skia.Rect.MakeXYWH(s * 62 + lx - 50, -48 + ly, 100, 88), 26, 26, P((190, 225, 255), .28))
            c.drawRoundRect(skia.Rect.MakeXYWH(s * 62 + lx - 50, -48 + ly, 100, 88), 26, 26, K.stroke(INK, 9))
            line(c, [(s * 112 + lx, -10 + ly), (s * 176, -16)], 8)
        line(c, [(lx - 12, -8 + ly), (lx + 12, -8 + ly)], 9)
    mx, my = lx * 1.1, 84 + ly * .6
    if talk is not None and talk > .04:
        r = 14 + 40 * clamp(talk)
        p = path([(mx - 42, my - 8), (mx, my - 14), (mx + 42, my - 8), (mx + 26, my + r * .8), (mx, my + r), (mx - 26, my + r * .8)], curve=True)
        c.drawPath(p, P((120, 26, 40)))
        c.save()
        c.clipPath(p)
        c.drawRect(skia.Rect.MakeXYWH(mx - 40, my - 20, 80, 18), P((255, 255, 255)))
        oval(c, mx, my + r, 26, 16, (240, 110, 120), 0)
        c.restore()
        c.drawPath(p, K.stroke(INK, 8))
    elif mouth in ("smile", "sad"):
        d = 18 if mouth == "smile" else -18
        line(c, [(mx - 38, my), (mx, my + d), (mx + 38, my)], 9, INK, 1, True)
    elif mouth == "flat":
        line(c, [(mx - 30, my + 4), (mx + 30, my + 4)], 9)
    elif mouth == "smirk":
        line(c, [(mx - 34, my + 10), (mx + 6, my + 14), (mx + 46, my - 14)], 9, INK, 1, True)
    elif mouth == "wobble":
        line(c, [(mx - 44 + i * 11, my + (7 if i % 2 else -5) + 3 * math.sin(t * 30 + i)) for i in range(9)], 8)
    elif mouth == "o":
        oval(c, mx, my + 14, 24, 32, (120, 26, 40), 8)
    elif mouth in ("grin", "scream"):
        big = mouth == "scream"
        p = path([(mx - 62, my - 14), (mx, my - 4), (mx + 62, my - 14), (mx + 38, my + (68 if big else 30)), (mx, my + (84 if big else 42)), (mx - 38, my + (68 if big else 30))], curve=True)
        c.drawPath(p, P((120, 26, 40)))
        c.save()
        c.clipPath(p)
        c.drawRect(skia.Rect.MakeXYWH(mx - 70, my - 30, 140, 40 if big else 46), P((255, 255, 255)))
        if big:
            oval(c, mx, my + 80, 40, 24, (240, 110, 120), 0)
        c.restore()
        c.drawPath(p, K.stroke(INK, 8))
    if lk.get("stache"):
        cc = lk["hc"]
        shape(c, path([(mx, my - 32), (mx + 44, my - 38), (mx + 78, my - 6), (mx + 36, my - 12), (mx, my - 14), (mx - 36, my - 12), (mx - 78, my - 6), (mx - 44, my - 38)], curve=True), cc, 6)
    if ex in ("scared", "scream"):
        y = 10 + (t * 60) % 60
        shape(c, path([(150, y - 34), (164, y), (150, y + 14), (136, y)], curve=True), (120, 200, 250), 5)


def actor(c, x, y, s, who, ex, pose, t, look=(0, 0), talk=None, lit="day", walk=None, flip=False, seed=0, hold=None, shadow=True):
    """pose = naam ya mixp() ka nateeja"""
    lk = LOOK[who] if isinstance(who, str) else who
    skin, limbw = lk.get("skin", (250, 250, 253)), lk.get("limb", 25)
    lh, rh, kl, kr, tilt, lean = POSE[pose] if isinstance(pose, str) else pose
    fat = lk.get("fat", 1.0)
    br = math.sin(t * 2.6 + seed)
    c.save()
    c.translate(x, y)
    c.scale(-s if flip else s, s)
    if shadow:
        c.drawOval(skia.Rect.MakeLTRB(-170 * fat, -16, 170 * fat, 26), P((10, 4, 30), .45, 9))
    c.saveLayer(skia.Rect.MakeLTRB(-470, -1240, 470, 40), None)
    bob = abs(math.sin(walk)) * 16 if walk is not None else 0
    hip = (0, -285 - bob)
    for d in (-1, 1):
        if walk is None:
            ft = (d * 52, -20)
        else:
            q = walk + (0 if d > 0 else math.pi)
            ft = (math.sin(q) * 96, -20 - max(0, math.cos(q)) * 46)
        if not lk.get("saree"):
            limb(c, (d * 34 * fat, hip[1]), ft, 145, 145, -1 if walk is not None else -d * .3, limbw + 2)
        shape(c, path([(ft[0] - 30, ft[1] + 20), (ft[0] - 28, ft[1] - 14), (ft[0] + 10, ft[1] - 18), (ft[0] + 52 * (1 if walk is not None or d > 0 else -.2), ft[1] + 4), (ft[0] + 50 * (1 if walk is not None or d > 0 else .3), ft[1] + 20)], curve=True), (70, 56, 80), 7)
    c.translate(0, hip[1])
    c.rotate(lean + (2 * math.sin(walk) if walk is not None else 0))
    c.translate(0, -hip[1] - bob)
    top = -560 - 4 * br
    if lk.get("saree"):
        shape(c, path([(-84, -330), (84, -330), (132, -34), (60, -20), (-60, -20), (-132, -34)]), lk["bot"], 8)
        for k in (-60, -20, 22, 64):
            line(c, [(k * .6, -320), (k * 1.5, -30)], 5, dark(lk["bot"], .75))
        line(c, [(-128, -56), (0, -42), (128, -56)], 12, lk["saree"])
    else:
        shape(c, path([(-78 * fat, -345), (78 * fat, -345), (84 * fat, -262), (20, -240), (-20, -240), (-84 * fat, -262)]), lk["bot"], 8)
    shape(c, path([(-60, top), (60, top), (104 * min(fat, 1.15), top + 46), (92 * fat, -390), (86 * fat, -318), (-86 * fat, -318), (-92 * fat, -390), (-104 * min(fat, 1.15), top + 46)], curve=False), lk["top"], 8)
    if lk.get("saree"):
        shape(c, path([(-96, top + 30), (-40, top), (92, -372), (88, -318), (30, -318)]), lk["saree"], 7)
    elif lk.get("fit") == "stripe":
        for k in range(3):
            line(c, [(-88 * fat, top + 78 + k * 52), (88 * fat, top + 78 + k * 52)], 18, light(lk["top"], .6))
    elif lk.get("fit") == "hood":
        shape(c, path([(-84, top + 6), (0, top + 60), (84, top + 6), (60, top - 26), (-60, top - 26)], curve=True), dark(lk["top"], .85), 8)
        line(c, [(-20, top + 50), (-24, top + 110)], 7, (250, 250, 250))
        line(c, [(20, top + 50), (24, top + 110)], 7, (250, 250, 250))
        shape(c, path([(-54, top + 160), (54, top + 160), (66, top + 220), (-66, top + 220)]), dark(lk["top"], .88), 6)
    elif lk.get("fit") in ("kurta", "dress"):
        shape(c, path([(-84 * fat, top + 200), (84 * fat, top + 200), (118 * fat, -150), (-118 * fat, -150)]), lk["top"], 8)
        line(c, [(0, top + 10), (0, top + 130)], 7, dark(lk["top"], .6))
        for k in range(3):
            oval(c, 0, top + 40 + k * 36, 7, 7, (255, 226, 130), 0)
        if lk["fit"] == "dress":
            line(c, [(-88 * fat, top + 200), (88 * fat, top + 200)], 16, light(lk["top"], .5))
    elif lk.get("fit") == "coat":
        shape(c, path([(-100 * fat, top + 10), (-30, top + 6), (-14, -250), (-104 * fat, -190)]), (250, 250, 252), 8)
        shape(c, path([(100 * fat, top + 10), (30, top + 6), (14, -250), (104 * fat, -190)]), (250, 250, 252), 8)
        line(c, [(-34, top + 6), (-26, top + 90), (20, top + 120), (34, top + 6)], 9, (70, 80, 110), 1, True)
        oval(c, 6, top + 122, 15, 15, (190, 196, 214), 6)
    elif lk.get("fit") == "police":
        line(c, [(-88 * fat, -330), (88 * fat, -330)], 22, (110, 70, 50))
        oval(c, 0, -330, 16, 13, (250, 210, 90), 5)
        for d in (-1, 1):
            box(c, d * 48 - 22, top + 74, 44, 40, dark(lk["top"], .88), 4, 5, 0)
        shape(c, path([(44, top + 44), (58, top + 56), (44, top + 72), (30, top + 56)]), (250, 210, 90), 4)
    elif lk.get("fit") == "apron":
        shape(c, path([(-50, top + 40), (50, top + 40), (76, -230), (-76, -230)]), (250, 250, 252), 7)
        line(c, [(-50, top + 44), (-40, top)], 9, (250, 250, 252))
        line(c, [(50, top + 44), (40, top)], 9, (250, 250, 252))
    elif lk.get("tie"):
        shape(c, path([(-46, top), (0, top + 74), (46, top)]), (250, 250, 250), 6)
        shape(c, path([(-15, top + 12), (15, top + 12), (26, top + 150), (0, top + 184), (-26, top + 150)]), lk["tie"], 6)
    else:
        line(c, [(-40, top + 4), (0, top + 34), (40, top + 4)], 9, dark(lk["top"], .6), 1, True)
        box(c, 22, top + 86, 46, 44, light(lk["top"], .18), 6, 5, 0)
    hands = []
    for d, tgt, kd in ((-1, lh, kl), (1, rh, kr)):
        a = (d * 92 * min(fat, 1.12), top + 62)
        g = (tgt[0] + 4 * math.sin(t * 3 + d), tgt[1] + 5 * br)
        j, e = limb(c, a, g, 138, 138, -d, limbw)
        line(c, [a, (lerp(a[0], j[0], .5), lerp(a[1], j[1], .5))], 58)
        line(c, [a, (lerp(a[0], j[0], .5), lerp(a[1], j[1], .5))], 44, lk["top"])
        hands.append((e, math.atan2(e[1] - j[1], e[0] - j[0]), kd, d))
    # sir
    c.save()
    c.translate(0, top - 156 + 3 * br)
    c.rotate(tilt + 1.2 * math.sin(t * 1.7 + seed) + (talk or 0) * 2.5 * math.sin(t * 9))
    q = 1 + .035 * (talk or 0)
    c.scale(1 / q, q)
    hs_ = lk.get("head", 1.0)
    c.scale(hs_, hs_)
    line(c, [(0, 120), (0, 176)], 34)
    if lk.get("icon"):                                                                    # sir ki jagah koi cheez/jaanwar
        K.icon(c, lk["icon"], 0, -10, 430)
        c.restore()
        c.save()
        lk = dict(lk, _noface=True)
    if not lk.get("_noface"):
        hair(c, lk, False)
    p = path([(-184, 0), (-164, -104), (-88, -168), (0, -182), (88, -168), (164, -104), (184, 0), (158, 104), (84, 162), (0, 176), (-84, 162), (-158, 104)], curve=True)
    if not lk.get("_noface"):
        c.drawPath(p, P(skin))
        c.save()
        c.clipPath(p, True)
        c.drawPath(path([(184, -160), (110, -150), (150, 0), (90, 150), (-40, 200), (200, 220)], curve=True), P(mixc(skin, (110, 90, 170), .45), .55, 10))
        c.restore()
        c.drawPath(p, K.stroke(INK, 10))
        face(c, lk, ex, look, talk, t, seed)
        hair(c, lk, True)
        if lk.get("helmet"):
            c.drawCircle(0, -20, 262, P((190, 230, 255), .20))
            c.drawCircle(0, -20, 262, K.stroke(INK, 12))
            c.drawCircle(0, -20, 254, K.stroke((255, 255, 255), 5, .8))
            line(c, [(-190, -120), (-130, -190), (-70, -222)], 14, (255, 255, 255), .85, True)
            shape(c, path([(-150, 180), (150, 180), (130, 236), (-130, 236)]), (220, 224, 236), 8)
    c.restore()
    if hold:
        hold(c, hands)
    for e, an, kd, d in hands:
        glove(c, e, an, kd, -d)
    lo, sh = LIGHT[lit]                                                                  # ek taraf roshni, doosri taraf chhaya
    g = skia.GradientShader.MakeLinear([skia.Point(-240, -900), skia.Point(260, -200)], [K.col(lo, .30), K.col(lo, 0), K.col(sh, .42)], [0, .45, 1])
    c.drawRect(skia.Rect.MakeLTRB(-470, -1240, 470, 40), P((0, 0, 0), 1, mode=BM.kSrcATop, shader=g))
    c.restore()
    c.restore()


def inr(n):
    s = str(int(n))
    if len(s) <= 3:
        return s
    a, b = s[:-3], s[-3:]
    out = []
    while a:
        out.insert(0, a[-2:])
        a = a[:-2]
    return ",".join(out) + "," + b


def meter(c, x, y, n, s=1.0, pop=0.0, label=True, t=0.0):
    """Sir ke upar chamakta 'jhooth' number"""
    tx = inr(n)
    s *= 1 + .35 * pop
    w = K.width(tx, 104) + 70
    c.save()
    c.translate(x, y + 5 * math.sin(t * 2.4 + x))
    c.scale(s, s)
    glow(c, 0, 0, 250 + 170 * pop, (255, 50, 50), .55 + .4 * pop)
    K.rrect(c, -w / 2, -62, w, 124, 26, P((30, 6, 16), .82))
    K.rrect(c, -w / 2, -62, w, 124, 26, K.stroke((255, 70, 66), 7))
    text(c, 0, 4, tx, 104, (255, 92, 84), sw=2, sc=(120, 10, 20))
    if label:
        text(c, 0, -96, "झूठ", 54, (255, 214, 90), sw=8, sc=(40, 8, 20))
    c.restore()


# ───────────── sample kahani
class LieMeter(K.Film):
    music_gain = .22

    def __init__(self, seed=5):
        super().__init__(seed)
        self.shots, t = [], 0.0
        B = [  # line, awaaz, bhaav, scene
            ("सोचो, अगर हर इंसान का झूठ दिखने लगे?", "m", "shock", self.s_hook),
            ("एक सुबह मैं उठा, तो मम्मी के सिर पर एक नंबर चमक रहा था।", "m", None, self.s_mom),
            ("वो नंबर था, उनके आज तक के झूठ!", "m", "shock", self.s_what),
            ("बेटा, बस पाँच मिनट में खाना तैयार!", "f", "happy", self.s_momlie),
            ("बाहर निकला, तो हर सिर पर नंबर था!", "m", "excited", self.s_street),
            ("भैया, आपके लिए एकदम लास्ट प्राइस!", "old_f", "happy", self.s_sabzi),
            ("ऑफ़िस में बॉस का नंबर देखकर, मेरी आँखें फट गईं।", "m", "scared", self.s_boss),
            ("अगले महीने, सैलरी पक्का बढ़ेगी!", "old_m", "proud", self.s_bosslie),
            ("तभी दोस्त का फ़ोन आया।", "m", None, self.s_call),
            ("भाई, बस रास्ते में हूँ!", "kid_m", "happy", self.s_friend),
            ("घर आकर, मैंने शीशे में अपना नंबर देखा।", "m", "sneaky", self.s_mirror),
            ("ज़ीरो! मैं तो कभी झूठ नहीं बोलता!", "m", "proud", self.s_zero),
        ]
        for ln, v, emo, fn in B:
            self.voice_key = v
            e = self.say(t + .08, ln, emo)
            hold = {self.s_momlie: .7, self.s_sabzi: .7, self.s_bosslie: 1.1, self.s_friend: .8, self.s_zero: 3.6}.get(fn, .12)
            self.shots.append((t, e + hold, e, fn))
            t = e + hold
        self.dur = t
        T = {fn: (a, b, e) for a, b, e, fn in self.shots}
        self.T = T
        for a, _, e, fn in self.shots[1:]:
            self.hit(a, "whoosh", .28)
        self.hit(.05, "vineboom", .7)
        self.hit(T[self.s_what][0] + .1, "rise", .3)
        for fn in (self.s_momlie, self.s_sabzi, self.s_friend):
            self.hit(T[fn][2] + .05, "ding", .9)
        for k in range(8):
            self.hit(T[self.s_bosslie][2] + k * .09, "tick", .7)
        self.hit(T[self.s_bosslie][2] + .75, "ding", .9)
        self.hit(T[self.s_boss][0] + .6, "vineboom", .6)
        self.hit(T[self.s_call][0] + .1, "ring", .4)
        z = T[self.s_zero][2]
        for k in range(20):
            self.hit(z + .1 + k * .075, "tick", .55 + k * .03)
        self.hit(z + .1, "drumroll", .5)
        self.hit(z + 1.65, "splat", .9)
        self.hit(z + 1.7, "vineboom", .9)
        self.hit(z + 2.4, "trombone", .5)

    def amp(self, t):
        for t0, w in self.voice:
            i = int((t - t0) * K.SR)
            if 0 <= i < len(w):
                s = w[max(0, i - 700):i + 700]
                a = float(np.sqrt(np.mean(s ** 2))) * 6 if len(s) else 0
                return clamp(a) if a else .5 + .5 * math.sin(t * 22)
        return 0.0

    # camera: (cx, cy, zoom)
    def cam(self, c, name, a, b, u, t, shake=0.0):
        cx, cy, z = (lerp(a[i], b[i], u) for i in range(3))
        cx += 5 * math.sin(t * 1.3) + shake * math.sin(t * 91)
        cy += 4 * math.sin(t * 1.7) + shake * math.cos(t * 77)
        z = max(z, 1.0)
        cx, cy = clamp(cx, W / 2 / z, SW - W / 2 / z), clamp(cy, H / 2 / z, SH - H / 2 / z)
        c.translate(W / 2, H / 2)
        c.scale(z, z)
        c.translate(-cx, -cy)
        if name:
            c.drawImageRect(bg(name), skia.Rect.MakeWH(SW, SH), skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear))

    def dust(self, c, t, col=(255, 240, 200)):
        rnd = random.Random(4)
        for _ in range(26):
            x, y, r = rnd.random() * SW, rnd.random() * SH, rnd.uniform(2, 6)
            c.drawCircle((x + t * 14 * r) % SW, (y - t * 9 * r) % SH, r, P(col, .16 + .3 * (.5 + .5 * math.sin(t * 2 + x)), 1))

    def draw(self, c, t):
        a, b, e, fn = next((s for s in self.shots if t < s[1]), self.shots[-1])
        q, D = t - a, b - a
        c.save()
        p = 1 + .07 * (1 - K.out3(q / .22))                                              # cut par halka punch
        c.translate(W / 2, H / 2)
        c.scale(p, p)
        c.translate(-W / 2, -H / 2)
        fn(c, t, q, clamp(q / D), max(0, t - e), self.amp(t))
        c.restore()
        if q < .10 and a > 0:
            c.drawPaint(P((255, 255, 255), .35 * (1 - q / .10)))
        K.captions(c, self.caps, t, y=1490, size=80)

    # ── shots
    def s_hook(self, c, t, q, u, late, amp):
        c.save()
        self.cam(c, "night", (900, 900, 1.25), (900, 860, 1.5), smooth(u), t)
        c.drawRect(skia.Rect.MakeWH(SW, SH), P((255, 40, 50), .28, mode=BM.kMultiply))
        actor(c, 900, 1720, 1.18, "hero", "shock" if q < 1.5 else "scared", mixp("stand", "cheeks", q / .35), t, (0, -.9), None, "red")
        glow(c, 900, 420, 800, (255, 50, 50), .5)
        c.restore()
        meter(c, W / 2, 575, 48210 + int(q * 40), 1.0, .4 * max(0, math.sin(q * 7)), False, t)
        for i, (s, cc) in enumerate((("अगर हर इंसान का", (255, 255, 255)), ("झूठ दिखने लगे?", (255, 214, 40)))):
            text(c, W / 2, 250 + i * 138, s, 118 if i == 0 else 142, cc, sw=14, scale=back((q - i * .2) / .3), rot=-2)

    def s_mom(self, c, t, q, u, late, amp):
        self.cam(c, "day", (790, 960, 1.0), (800, 930, 1.06), smooth(u), t)
        x = lerp(1560, 1040, smooth(q / 1.5))
        actor(c, 520, 1620, 1.0, "hero", "sleepy" if q < 1.3 else "shock", mixp("stretch", "stand", (q - 1.0) / .3), t, (.8, 0), None, "day", seed=2)

        def tray(cc, hs):
            shape(cc, path([(-170, -470), (190, -470), (160, -440), (-140, -440)]), (196, 200, 214), 7)
            box(cc, -60, -530, 60, 58, (230, 90, 80), 8, 6, 0)
            for k in (0, 1):
                line(cc, [(-40 + k * 24, -550), (-30 + k * 24 + 8 * math.sin(t * 4), -590), (-42 + k * 24, -630)], 6, (255, 255, 255), .6, True)
        actor(c, x, 1600, .96, "mom", "sweet", "tray", t, (-.7, 0), None, "day", walk=q * 9 if q < 1.5 else None, flip=False, seed=1, hold=tray)
        if q > 1.0:
            meter(c, x, 545, 312, .82 * back((q - 1.0) / .35), 0, True, t)
        self.dust(c, t)

    def s_what(self, c, t, q, u, late, amp):
        self.cam(c, "day", (1040, 830, 1.25), (1040, 770, 1.5), smooth(u), t)
        actor(c, 1040, 1600, .96, "mom", "sweet", "stand", t, (-.6, 0), None, "day", seed=1)
        meter(c, 1040, 515, 312, .95, .5 * max(0, math.sin(q * 6)), True, t)
        self.dust(c, t)

    def s_momlie(self, c, t, q, u, late, amp):
        self.cam(c, "day", (820, 930, 1.1), (850, 900, 1.17), u, t)
        d = late > .05
        actor(c, 600, 1650, .98, "hero", "smirk" if d else "normal", "stand", t, (.9, -.5 if d else 0), None, "day", seed=2)
        actor(c, 1040, 1600, .96, "mom", "sweet", mixp("stand", "wave", q / .3), t, (-.6, 0), amp, "day", seed=1)
        meter(c, 1040, 545, 313 if d else 312, .84, math.exp(-late * 5) if d else 0, True, t)
        if d:
            text(c, 1250, 470 - late * 90, "+1", 100, (255, 214, 40), sw=12, a=clamp(1.2 - late * 1.4), scale=back(late / .2))
        self.dust(c, t)

    def s_street(self, c, t, q, u, late, amp):
        self.cam(c, "street", (560, 960, 1.0), (1240, 940, 1.04), smooth(u), t)
        for i, (x, who, n, s, y, fl) in enumerate(((250, "uncle", 8420, .74, 1470, False), (940, "girl", 1276, .72, 1460, False), (1560, "boss", 23508, .74, 1480, True))):
            xx = x + (q * 60 if not fl else -q * 60)
            actor(c, xx, y, s, who, ("bored", "normal", "proud")[i], "stand", t, (.4 if not fl else .4, 0), None, "street", walk=t * 6 + i, flip=fl, seed=i)
            meter(c, xx, y - 1080 * s, n, .62 * back((q - .15 - i * .18) / .3), 0, True, t)
        x = lerp(560, 1240, smooth(u)) - 215
        actor(c, x, 1720, 1.0, "hero", "shock", "shock" if q > .5 else "stand", t, (.7, -.7), None, "street", walk=t * 8, seed=5)

    def s_sabzi(self, c, t, q, u, late, amp):
        self.cam(c, "street", (560, 930, 1.04), (560, 910, 1.1), u, t)
        d = late > .05
        actor(c, 360, 1540, .98, "sabzi", "sweet", mixp("stand", "chest", q / .3), t, (.6, 0), amp, "street", seed=3)
        shape(c, path([(20, 1330), (760, 1330), (720, 1560), (60, 1560)]), (150, 96, 62), 9)          # thela
        for k in range(3):
            line(c, [(30 + k * 12, 1390 + k * 60), (750 - k * 12, 1390 + k * 60)], 6, (100, 60, 44))
        for i in range(15):
            col = ((226, 64, 56), (92, 160, 80), (250, 160, 60), (140, 76, 150))[i // 4 % 4]
            oval(c, 70 + i * 46, 1316 - (i % 2) * 22, 34, 32, col, 6)
            oval(c, 60 + i * 46, 1304 - (i % 2) * 22, 8, 6, (255, 255, 255), 0, .6)
        meter(c, 360, 480, 9871 if d else 9870, .84, math.exp(-late * 5) if d else 0, True, t)
        if d:
            text(c, 610, 410 - late * 90, "+1", 100, (255, 214, 40), sw=12, a=clamp(1.2 - late * 1.4), scale=back(late / .2))
        actor(c, 850, 1740, 1.0, "hero", "bored" if d else "think", "chin", t, (-.8, -.3), None, "street", seed=2)

    def s_boss(self, c, t, q, u, late, amp):
        z = smooth((q - .5) / .5)
        self.cam(c, "office", (790, 960, 1.0), (770, 880, 1.13), z, t, 5 * math.exp(-max(0, q - .55) * 5) if q > .55 else 0)
        actor(c, 1040, 1580, 1.0, "boss", "proud", "hips", t, (-.4, 0), None, "office", seed=1)
        actor(c, 480, 1640, .96, "hero", "scream" if q > .5 else "normal", mixp("stand", "shock", (q - .5) / .25), t, (.9, -.6), None, "office", seed=2)
        if q > .3:
            meter(c, 1040, 480, 48212, .92 * back((q - .3) / .3), max(0, .6 * math.sin(q * 6)), True, t)

    def s_bosslie(self, c, t, q, u, late, amp):
        self.cam(c, "office", (1040, 860, 1.3), (1040, 780, 1.5), smooth(u), t, 7 * clamp(late * 3) * clamp((1 - late) * 4))
        actor(c, 1040, 1580, 1.0, "boss", "happy" if late <= 0 else "proud", mixp("hips", "pointup", q / .3), t, (-.3, 0), amp, "office", seed=1)
        n = 48212 + int(clamp(late / .75) ** 1.5 * 1000)
        meter(c, 1040, 480, n, .84, clamp(late * 2) * (.5 + .5 * math.sin(late * 30)) if 0 < late < .75 else math.exp(-(late - .75) * 4) if late >= .75 else 0, True, t)

    def phone(self, c, hs):
        (x, y), _, _, _ = hs[1]
        c.save()
        c.translate(x + 12, y - 30)
        c.rotate(-10)
        box(c, -30, -64, 60, 124, (40, 44, 64), 12, 7, 0)
        c.drawRect(skia.Rect.MakeXYWH(-20, -50, 40, 92), P((130, 220, 255)))
        c.restore()

    def s_call(self, c, t, q, u, late, amp):
        self.cam(c, "street", (900, 880, 1.25), (900, 860, 1.36), u, t, 4 * (math.sin(t * 9) > .2))
        actor(c, 900, 1660, 1.05, "hero", "think", mixp("stand", "phone", q / .25), t, (.8, -.3), None, "street", seed=2, hold=self.phone)

    def s_friend(self, c, t, q, u, late, amp):
        self.cam(c, "night", (560, 1060, 1.12), (560, 1030, 1.24), smooth(u), t)
        d = late > .05
        # bistar mein leta hua dost
        c.save()
        c.translate(90, 0)
        c.save()
        c.translate(300, 1010)
        c.rotate(-14)
        c.scale(.92, .92)
        lk = LOOK["friend"]
        hair(c, lk, False)
        p = path([(-184, 0), (-164, -104), (-88, -168), (0, -182), (88, -168), (164, -104), (184, 0), (158, 104), (84, 162), (0, 176), (-84, 162), (-158, 104)], curve=True)
        c.drawPath(p, P((226, 228, 250)))
        c.drawPath(p, K.stroke(INK, 10))
        face(c, lk, "happy" if not d else "smirk", (.6, 0), amp, t, 4)
        hair(c, lk, True)
        c.restore()
        shape(c, path([(150, 1190), (330, 1150), (520, 1130 + 8 * math.sin(t * 2)), (760, 1120), (905, 1180), (900, 1370), (120, 1380)], curve=True), (92, 110, 196), 9)
        for k in range(5):
            line(c, [(260 + k * 130, 1168 - k * 6), (280 + k * 126, 1360)], 6, (62, 76, 150))
        limb(c, (430, 1180), (520, 960), 138, 138, 1)
        c.save()
        c.translate(528, 930)
        c.rotate(12)
        box(c, -34, -70, 68, 136, (40, 44, 64), 12, 7, 0)
        c.drawRect(skia.Rect.MakeXYWH(-23, -56, 46, 104), P((150, 226, 255)))
        c.restore()
        glove(c, (522, 968), -1.2, "fist")
        glow(c, 500, 940, 380, (130, 200, 255), .55)
        for k in range(3):
            z = (t * .5 + k / 3) % 1
            text(c, 720 + 120 * z, 900 - 260 * z, "z", 60 + 50 * z, (190, 200, 255), sw=6, a=(1 - z) * .0 if not d else 1 - z)
        meter(c, 330, 690, 5605 if d else 5604, .8, math.exp(-late * 5) if d else 0, True, t)
        if d:
            text(c, 590, 640 - late * 90, "+1", 96, (255, 214, 40), sw=12, a=clamp(1.2 - late * 1.4), scale=back(late / .2))
        c.restore()

    def mirror(self, c, t, ex, pose, n, look, amp, pop=0, crack=0.0, load=False):
        box(c, 440, 230, 920, 1060, (214, 170, 96), 60, 10, 0)
        c.save()
        c.clipRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(484, 274, 832, 972), 36, 36), True)
        c.drawPaint(P((0, 0, 0), shader=K.vgrad((120, 176, 196), (196, 226, 226), 274, 1246)))
        for i in range(5):
            line(c, [(484 + i * 180, 274), (484 + i * 180, 1246)], 4, (110, 160, 176), .7)
            line(c, [(484, 330 + i * 180), (1316, 330 + i * 180)], 4, (110, 160, 176), .7)
        actor(c, 900, 1660, 1.0, "hero", ex, pose, t, look, amp, "bath", seed=2)
        meter(c, 900, 480, n, .84, pop, True, t)
        beam(c, [(560, 274), (700, 274), (560, 1246), (420, 1246)], (255, 255, 255), .16, 8)
        beam(c, [(740, 274), (780, 274), (640, 1246), (600, 1246)], (255, 255, 255), .16, 5)
        if crack > 0:
            rnd = random.Random(9)
            for k in range(15):
                a, p = k / 15 * 6.283 + rnd.uniform(-.15, .15), [(900, 500)]
                for _ in range(5):
                    r = rnd.uniform(90, 190) * crack
                    a += rnd.uniform(-.35, .35)
                    p.append((p[-1][0] + math.cos(a) * r, p[-1][1] + math.sin(a) * r))
                line(c, p, 9, (255, 255, 255), .95)
                line(c, [(x + 5, y + 5) for x, y in p], 4, (50, 70, 100), .8)
        c.restore()
        c.drawRoundRect(skia.Rect.MakeXYWH(484, 274, 832, 972), 36, 36, K.stroke(INK, 8))
        for i in range(5):                                                               # sheeshe ke bulb
            x = 520 + i * 190
            oval(c, x, 190, 30, 30, (255, 246, 200), 7)
            glow(c, x, 190, 230, (255, 236, 170), .55)
        box(c, 300, 1400, 1200, 60, (240, 244, 250), 20, 8, 0)                            # basin
        shape(c, path([(560, 1460), (1240, 1460), (1140, 1640), (660, 1640)]), (228, 234, 244), 9)
        line(c, [(900, 1400), (900, 1310), (960, 1300), (970, 1340)], 26)
        line(c, [(900, 1400), (900, 1310), (960, 1300), (970, 1340)], 14, (196, 206, 222))
        box(c, 380, 1300, 70, 100, (120, 200, 150), 12, 7, 0)
        line(c, [(408, 1300), (396, 1210)], 12, (230, 80, 90))
        line(c, [(424, 1300), (442, 1216)], 12, (80, 130, 230))

    def s_mirror(self, c, t, q, u, late, amp):
        self.cam(c, "bath", (900, 960, 1.0), (900, 860, 1.12), smooth(u), t)
        self.mirror(c, t, "scared", "stand", 0, (0, -.9), None)

    def s_zero(self, c, t, q, u, late, amp):
        roll = clamp((late - .1) / 1.55)
        boom = late > 1.65
        n = 0 if late < .1 else int(9999999 * roll ** 4)
        self.cam(c, "bath", (900, 800, 1.15), (900, 700, 1.34), smooth(q / 2.5), t, 26 * math.exp(-(late - 1.65) * 3) if boom else 12 * roll)
        self.mirror(c, t, "proud" if late < .1 else "scream" if roll > .35 else "shock", mixp("stand", "chest", q / .3) if late < .1 else mixp("chest", "shock", late / .2),
                    n, (0, -.9 if late > .1 else 0), amp if late <= 0 else None, .9 * roll if not boom else .4, K.out3((late - 1.65) / .2) if boom else 0)
        if boom:
            c.drawRect(skia.Rect.MakeWH(SW, SH), P((255, 255, 255), .9 * math.exp(-(late - 1.65) * 9)))
            v = late - 1.95
            if v > 0:
                text(c, 900, 1110, "आपका नंबर कितना?", 80, (255, 214, 40), sw=14, scale=back(v / .3), rot=-3)


if __name__ == "__main__":
    if sys.argv[1] == "--stills":
        K.Film.mute = True
        f = LieMeter()
        ts = []
        for a, b, e, _ in f.shots:
            ts += [a + .5 * (b - a), b - .25]
        K.stills(f, ts, sys.argv[2], cols=6, wd=360)
        print(round(f.dur, 1))
    else:
        f = LieMeter()
        K.render(f, sys.argv[1])
        print(round(f.dur, 1), [round(s[1] - s[0], 1) for s in f.shots])
