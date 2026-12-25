"""Toon ki duniya: jagahein. Har jagah ka rang, saamaan aur time (day/evening/night) har video mein badalta hai.
world(name, time, seed) -> skia.Image (SW x SH scene)"""
import math
import random
from functools import lru_cache

import numpy as np
import skia

import fmtkit as K
from fmtkit import lerp, mixc, text
from toon import BM, INK, SH, SW, P, ambience, beam, box, dark, floor, frame_pic, glow, light, line, oval, path, plant, shape

SKY = {"day": ((96, 178, 240), (206, 236, 250)), "evening": ((86, 64, 150), (255, 168, 116)), "night": ((16, 18, 58), (74, 66, 140))}
WALLS = [(240, 196, 142), (150, 200, 190), (236, 168, 150), (168, 184, 226), (222, 206, 150), (196, 170, 214), (170, 206, 160), (244, 214, 190)]
ACC = [(214, 74, 70), (64, 130, 190), (240, 176, 64), (92, 160, 104), (150, 96, 180), (232, 120, 70), (60, 160, 160), (222, 96, 140)]
WOOD = [(150, 96, 66), (178, 126, 84), (122, 80, 66), (166, 110, 90)]


class R:
    """Is scene ke chune hue rang + mirror (label seedha rahe)"""
    def __init__(self, seed, time):
        self.r = random.Random(seed)
        self.time, self.night, self.flip = time, time == "night", self.r.random() < .5
        self.wall, self.wood = self.r.choice(WALLS), self.r.choice(WOOD)
        self.a, self.b, self.c = self.r.sample(ACC, 3)

    def label(self, c, x, y, s, size, col, **kw):
        c.save()
        c.translate(x, y)
        if self.flip:
            c.scale(-1, 1)
        text(c, 0, 0, s, size, col, **kw)
        c.restore()


# ───────────── bade tukde
def sky(c, r, y1=1300, sun=True):
    a, b = SKY[r.time]
    c.drawRect(skia.Rect.MakeWH(SW, SH), P((0, 0, 0), shader=K.vgrad(a, b, 0, y1)))
    x = r.r.randint(420, 1380)
    if r.night:
        for _ in range(110):
            c.drawCircle(r.r.random() * SW, r.r.random() * y1 * .7, r.r.uniform(2, 5), P((255, 255, 240), r.r.uniform(.4, 1)))
        oval(c, x, 330, 80, 80, (255, 248, 216), 0)
        glow(c, x, 330, 420, (200, 210, 255), .5)
    elif sun:
        y = 330 if r.time == "day" else 900
        oval(c, x, y, 95, 95, (255, 246, 200), 0)
        glow(c, x, y, 620, (255, 220, 130), .75)
    if not r.night:
        for _ in range(5):
            cx, cy, s = r.r.random() * SW, r.r.randint(150, 640), r.r.uniform(.6, 1.3)
            for dx, dy, q in ((-70, 10, 46), (0, -14, 66), (70, 8, 50), (120, 20, 30), (-116, 22, 28)):
                c.drawCircle(cx + dx * s, cy + dy * s, q * s, P((255, 255, 255) if r.time == "day" else (255, 206, 200), .8))


def skyline(c, r, y, hmin=260, hmax=700, k=.6):
    x, b = -20, SKY[r.time][1]
    while x < SW:
        w, h = r.r.randint(100, 190), r.r.randint(hmin, hmax)
        cc = mixc(b, (60, 60, 120), k)
        c.drawRect(skia.Rect.MakeXYWH(x, y - h, w, h), P(cc, shader=K.vgrad(dark(cc, .85), mixc(cc, b, .4), y - h, y)))
        for i in range(w // 40):
            for j in range(h // 56):
                if r.r.random() < (.5 if r.time != "day" else .8):
                    c.drawRect(skia.Rect.MakeXYWH(x + 14 + i * 40, y - h + 20 + j * 56, 18, 28), P((255, 218, 130) if r.time != "day" else light(cc, .35), .9))
        x += w + 6


def hills(c, r, y, col, amp=120, seed=0):
    pts = [(0, SH)] + [(x, y - amp * (.5 + .5 * math.sin(x / 210 + seed)) - amp * .4 * math.sin(x / 90 + seed * 2)) for x in range(0, SW + 60, 60)] + [(SW, SH)]
    shape(c, path(pts), col, 7)


def ground(c, y, col):
    c.drawRect(skia.Rect.MakeLTRB(0, y, SW, SH), P((0, 0, 0), shader=K.vgrad(light(col, .08), dark(col, .55), y, SH)))
    line(c, [(0, y), (SW, y)], 7)


def walls(c, r, col=None, trim=True, pat=None):
    w = col or r.wall
    w = mixc(w, (60, 66, 140), .5) if r.night else w
    c.drawRect(skia.Rect.MakeWH(SW, SH), P(w, shader=K.vgrad(dark(w, .74), light(w, .1), 0, 1300)))
    pat = pat if pat is not None else r.r.randint(0, 3)
    if pat == 0:
        for i in range(19):
            line(c, [(i * 100, 0), (i * 100, 1300)], 5, dark(w, .9), .5)
    elif pat == 1:
        for i in range(13):
            for j in range(9):
                c.drawCircle(i * 150 + (j % 2) * 75, j * 150 + 60, 13, P(light(w, .25), .5))
    elif pat == 2:
        c.drawRect(skia.Rect.MakeLTRB(0, 960, SW, 1300), P(dark(w, .72)))
        line(c, [(0, 960), (SW, 960)], 14, light(w, .3))
    return w


def win(c, r, x, y, w, h):
    from toon import window
    window(c, x, y, w, h, SKY[r.time], r.time != "day", r.a, r.r.randint(1, 99))


def finish(c, r, lamp=None, inside=True):
    if r.night:
        ambience(c, (104, 108, 196) if inside else (120, 124, 214), .55, .65)
    elif r.time == "evening":
        ambience(c, (255, 196, 176), .4, .55)
    else:
        ambience(c, (255, 240, 220), .22, .4)
    for q in lamp or []:
        glow(c, *q)


def tree(c, x, y, s, col=(84, 160, 88)):
    box(c, x - 24 * s, y - 330 * s, 48 * s, 330 * s, (126, 82, 60), 8)
    shape(c, path([(x + math.cos(a) * (200 + 26 * (i % 2)) * s, y - 470 * s + math.sin(a) * (176 + 26 * (i % 2)) * s) for i, a in enumerate(np.linspace(0, 6.283, 17)[:-1])], curve=True), col, 8)
    for dx, dy in ((-70, -540), (30, -580), (80, -450), (-40, -430)):
        c.drawOval(skia.Rect.MakeXYWH(x + dx * s - 34 * s, y + dy * s, 68 * s, 40 * s), P(light(col, .25), .7))


def sofa(c, x, y, w, col):
    box(c, x, y - 260, w, 200, col, 40)
    box(c, x - 40, y - 190, 90, 190, dark(col, .9), 30)
    box(c, x + w - 50, y - 190, 90, 190, dark(col, .9), 30)
    for k in range(2):
        box(c, x + 50 + k * (w - 100) / 2, y - 130, (w - 100) / 2, 80, light(col, .12), 22)
    box(c, x + 10, y - 56, w - 20, 40, dark(col, .7), 8)


def table(c, x, y, w, h, col):
    box(c, x + 26, y - h, 26, h, dark(col, .8), 4, 6)
    box(c, x + w - 52, y - h, 26, h, dark(col, .8), 4, 6)
    box(c, x, y - h - 30, w, 34, col, 6)


def car(c, x, y, col, s=1.0):
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    shape(c, path([(-250, -70), (-240, -140), (-150, -160), (-90, -250), (90, -250), (160, -160), (250, -140), (260, -60), (250, -40), (-250, -40)]), col, 8)
    shape(c, path([(-120, -162), (-76, -230), (-8, -230), (-8, -162)]), (190, 226, 244), 6)
    shape(c, path([(10, -162), (10, -230), (78, -230), (126, -162)]), (190, 226, 244), 6)
    for k in (-150, 150):
        oval(c, k, -40, 52, 52, (44, 40, 54), 7)
        oval(c, k, -40, 22, 22, (200, 204, 214), 5)
    oval(c, 246, -110, 14, 18, (255, 240, 170), 5)
    c.restore()


def auto(c, x, y, s=1.0):
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    shape(c, path([(-190, -60), (-196, -240), (-150, -330), (90, -330), (150, -220), (190, -150), (196, -60)]), (250, 200, 60), 8)
    shape(c, path([(-196, -230), (-150, -336), (94, -336), (140, -240)]), (70, 150, 96), 8)
    box(c, -120, -220, 110, 130, (60, 50, 70), 10, 6)
    shape(c, path([(20, -220), (110, -220), (146, -150), (20, -150)]), (190, 226, 244), 6)
    for k in (-120, 130):
        oval(c, k, -36, 42, 42, (44, 40, 54), 7)
        oval(c, k, -36, 16, 16, (200, 204, 214), 5)
    c.restore()


def lights(c, r, y0, y1, sag=120):
    pts = [(u * SW, lerp(y0, y1, u) + sag * 4 * u * (1 - u)) for u in np.linspace(0, 1, 30)]
    line(c, pts, 5, (40, 28, 60))
    for k in range(1, 29, 2):
        cc = ((255, 206, 96), (255, 120, 120), (130, 220, 255))[k % 3]
        oval(c, pts[k][0], pts[k][1] + 16, 13, 17, cc, 4)
        glow(c, pts[k][0], pts[k][1] + 16, 80, cc, .7)


def shop(c, r, x, w, h, cc, aw, nm):
    box(c, x, 1310 - h, w, h, cc, 4, 9, .2)
    for k in range(int(w // 230)):
        box(c, x + 60 + k * 210, 1310 - h + 60, 120, 150, (255, 220, 140) if r.time != "day" else (190, 220, 236), 4, 7, 0)
        line(c, [(x + 120 + k * 210, 1310 - h + 60), (x + 120 + k * 210, 1310 - h + 210)], 6)
    c.drawRect(skia.Rect.MakeXYWH(x + 48, 988, w - 96, 318), P((255, 190, 100), shader=K.vgrad((255, 220, 150), (190, 110, 80), 990, 1310)))
    c.drawRect(skia.Rect.MakeXYWH(x + 48, 988, w - 96, 318), K.stroke(INK, 8))
    for j in range(3):
        for q in range(int((w - 120) // 46)):
            hh = 46 + (q * 7 + j * 5) % 14
            box(c, x + 62 + q * 46, 1060 + j * 84 - hh, 30, hh, ACC[(q + j * 2 + int(x)) % 8], 4, 4, 0)
        box(c, x + 48, 1060 + j * 84, w - 96, 12, (120, 74, 56), 0, 4, 0)
    for k in range(8):
        x0, x1 = x + 10 + k * (w - 20) / 8, x + 10 + (k + 1) * (w - 20) / 8
        shape(c, path([(x0, 930), (x1, 930), (x1 + (k - 3) * 5, 1030), (x0 + (k - 4) * 5, 1030)]), aw if k % 2 else (250, 240, 226), 6)
    box(c, x + 60, 826, w - 120, 96, (44, 36, 66), 10, 7, 0)
    r.label(c, x + w / 2, 876, nm, K.fit(nm, 60, w - 150), (255, 224, 130))
    if r.time != "day":
        glow(c, x + w / 2, 1130, 420, (255, 180, 90), .5)


# ───────────── jagahein
def bedroom(c, r):
    walls(c, r)
    floor(c, 1300, r.wood)
    win(c, r, 1130, 330, 360, 480)
    frame_pic(c, 90, 420, 230, 180)
    box(c, 740, 400, 250, 22, (130, 84, 56), 3, 6, 0)
    for i in range(6):
        h = 90 + (i * 37) % 50
        box(c, 754 + i * 38, 400 - h, 30, h, ACC[(i * 3 + r.r.randint(0, 7)) % 8], 2, 5, 0)
    box(c, 60, 860, 60, 560, dark(r.wood, .8), 14)
    box(c, 90, 1130, 760, 170, (240, 236, 226), 40)
    shape(c, path([(320, 1110), (700, 1100), (872, 1130), (880, 1330), (320, 1330)]), r.b)
    box(c, 90, 1320, 790, 70, dark(r.wood, .85), 8)
    box(c, 850, 1060, 44, 400, dark(r.wood, .8), 14)
    shape(c, path([(120, 1080), (300, 1066), (324, 1150), (130, 1160)], curve=True), (252, 250, 244))
    box(c, 960, 1130, 190, 210, light(r.wood, .1), 8)
    box(c, 1044, 1030, 22, 100, (210, 170, 90), 4, 5, 0)
    shape(c, path([(1010, 930), (1100, 930), (1134, 1040), (976, 1040)]), (250, 214, 130))
    rug(c, r)
    finish(c, r, [(1055, 990, 520, (255, 190, 90), .75)] if r.time != "day" else [])
    beam(c, [(1130, 330), (1490, 330), (1150, 1850), (380, 1850)], (255, 224, 150) if not r.night else (120, 150, 255), .28 if not r.night else .14, 36)


def rug(c, r, y=1610):
    for k, (rx, ry) in enumerate(((600, 110), (530, 86), (380, 60))):
        oval(c, 900, y, rx, ry, (r.c, light(r.c, .5), r.c)[k], 6 if k == 0 else 0)


def living(c, r):
    walls(c, r)
    floor(c, 1300, r.wood)
    win(c, r, 160, 340, 340, 440)
    sofa(c, 560, 1400, 640, r.b)
    frame_pic(c, 700, 480, 200, 160)
    frame_pic(c, 960, 430, 260, 210)
    box(c, 1350, 1130, 400, 200, dark(r.wood, .9), 8)
    box(c, 1370, 850, 360, 230, (36, 36, 50), 12)
    c.drawRect(skia.Rect.MakeXYWH(1388, 868, 324, 194), P((90, 180, 220), shader=K.vgrad((130, 214, 240), (70, 110, 180), 868, 1062)))
    box(c, 1520, 1080, 60, 50, (36, 36, 50), 2, 6, 0)
    plant(c, 1270, 1350, 1.0)
    line(c, [(900, 0), (900, 150)], 12, (90, 90, 110))                                   # pankha
    for d in (-1, 1):
        shape(c, path([(900 + d * 30, 150), (900 + d * 330, 120), (900 + d * 330, 166), (900 + d * 30, 176)]), (170, 120, 90))
    oval(c, 900, 162, 44, 30, (220, 200, 160))
    rug(c, r)
    finish(c, r, [(1550, 965, 420, (120, 200, 255), .5)])


def kitchen(c, r):
    w = walls(c, r, pat=3)
    for i in range(19):
        for j in range(4):
            box(c, i * 100, 760 + j * 90, 100, 90, light(w, .35 if (i + j) % 2 else .2), 0, 4, 0)
    floor(c, 1340, (190, 180, 176))
    win(c, r, 720, 330, 330, 330)
    for x in (60, 1200):
        for k in range(2):
            box(c, x + k * 250, 330, 240, 330, r.b, 8)
            oval(c, x + k * 250 + (210 if k == 0 else 30), 620, 10, 10, (250, 220, 140), 5)
    box(c, -20, 1090, 1400, 40, (236, 230, 222), 4)
    for k in range(5):
        box(c, k * 270, 1130, 262, 230, dark(r.b, .92), 6)
        line(c, [(k * 270 + 90, 1160), (k * 270 + 170, 1160)], 12, (250, 220, 140))
    box(c, 520, 1050, 330, 42, (70, 72, 86), 8)
    shape(c, path([(560, 940), (720, 940), (704, 1046), (576, 1046)]), (190, 196, 210))
    line(c, [(548, 940), (732, 940)], 16, (150, 156, 172))
    box(c, 624, 912, 30, 26, (50, 50, 60), 4, 5, 0)
    for k in range(5):
        box(c, 60 + k * 62, 1020, 50, 70, ACC[(k + r.r.randint(0, 7)) % 8], 8, 5, 0)
        box(c, 64 + k * 62, 1006, 42, 18, (240, 236, 226), 4, 4, 0)
    box(c, 1430, 640, 330, 720, light(r.c, .35), 22)                                     # fridge
    line(c, [(1430, 900), (1760, 900)], 7)
    line(c, [(1470, 760), (1470, 860)], 16, (120, 124, 140))
    line(c, [(1470, 950), (1470, 1090)], 16, (120, 124, 140))
    finish(c, r, [(900, 300, 700, (255, 236, 190), .35)])


def street(c, r):
    sky(c, r)
    skyline(c, r, 1190)
    ground(c, 1340, (120, 108, 126))
    box(c, -20, 1300, SW + 40, 70, (176, 164, 164), 0, 6, 0)
    names = ["किराना", "मोबाइल", "चाय", "मिठाई", "दवाई", "कपड़े", "बेकरी", "किताबें", "सैलून"]
    n = r.r.sample(names, 2)
    shop(c, r, -40, 480, r.r.randint(660, 900), light(r.a, .3), r.a, n[0])
    shop(c, r, 1330, 520, r.r.randint(660, 900), light(r.b, .3), r.b, n[1])
    for i in range(6):
        shape(c, path([(120 + i * 330, 1660), (300 + i * 330, 1660), (280 + i * 330, 1690), (90 + i * 330, 1690)]), (240, 226, 200), 0)
    k = r.r.randint(0, 2)
    if k == 0:
        auto(c, 1130, 1420, .95)
    elif k == 1:
        car(c, 1080, 1420, r.c, .95)
    else:
        tree(c, 1120, 1320, 1.1)
    if r.time != "day":
        lights(c, r, 420, 520)
    box(c, 560, 520, 22, 830, (70, 60, 84), 4, 6)
    line(c, [(571, 540), (690, 520)], 14, (70, 60, 84))
    shape(c, path([(650, 520), (740, 520), (766, 566), (624, 566)]), (250, 220, 140))
    finish(c, r, [(695, 566, 260, (255, 220, 150), .8)] if r.time != "day" else [], False)
    if r.time != "day":
        beam(c, [(640, 566), (750, 566), (960, 1700), (430, 1700)], (255, 214, 140), .25, 34)


def office(c, r):
    c.drawRect(skia.Rect.MakeWH(SW, SH), P(light(r.wall, .2)))
    sky(c, r, 1100, True)
    skyline(c, r, 1120, 200, 640)
    for i in range(4):
        x = 40 + i * 440
        c.drawRect(skia.Rect.MakeXYWH(x, 260, 440, 860), K.stroke((50, 56, 76), 22))
        beam(c, [(x + 60, 270), (x + 150, 270), (x + 60, 1110), (x, 1110)], (255, 255, 255), .12, 6)
    w = mixc(r.wall, (70, 80, 110), .5)
    c.drawRect(skia.Rect.MakeLTRB(0, 0, SW, 250), P(w))
    c.drawRect(skia.Rect.MakeLTRB(0, 1120, SW, 1300), P(dark(w, .8)))
    line(c, [(0, 250), (SW, 250)], 8)
    line(c, [(0, 1120), (SW, 1120)], 8)
    for i in range(4):
        box(c, 120 + i * 450, 130, 260, 40, (255, 250, 226), 6, 6, 0)
    floor(c, 1300, mixc(r.b, (110, 116, 140), .65))
    for x, scr in ((40, (110, 210, 240)), (1240, (120, 230, 170))):
        table(c, x, 1420, 540, 240, light(r.wood, .15))
        box(c, x + 210, 950, 260, 168, (44, 48, 66), 12, 7, 0)
        c.drawRect(skia.Rect.MakeXYWH(x + 226, 966, 228, 136), P(scr))
        for k in range(5):
            line(c, [(x + 244, 986 + k * 24), (x + 330 + (k * 53) % 100, 986 + k * 24)], 8, (255, 255, 255), .8)
        box(c, x + 324, 1118, 32, 34, (60, 64, 84), 2, 5, 0)
        glow(c, x + 340, 1034, 300, scr, .35)
        box(c, x + 60, 1106, 40, 44, r.a, 6, 6, 0)
        for k in range(4):
            box(c, x + 120, 1138 - k * 12, 76, 12, (250, 246, 236), 1, 4, 0)
    plant(c, 1130, 1330, 1.15)
    finish(c, r, [(250 + i * 450, 160, 420, (255, 244, 214), .4) for i in range(4)])


def classroom(c, r):
    walls(c, r, pat=2)
    floor(c, 1320, r.wood)
    box(c, 380, 330, 980, 560, (140, 92, 62), 8)                                          # board
    c.drawRect(skia.Rect.MakeXYWH(410, 360, 920, 500), P((44, 96, 78), shader=K.vgrad((40, 84, 72), (58, 116, 94), 360, 860)))
    r.label(c, 700, 480, r.r.choice(["2 + 2 = 4", "आज का पाठ", "गणित", "विज्ञान"]), 92, (240, 246, 236), font=K.KALAM)
    for k in range(3):
        line(c, [(480, 590 + k * 66), (880 + (k * 97) % 160, 590 + k * 66)], 7, (240, 246, 236), .6)
    oval(c, 1160, 690, 90, 90, (44, 96, 78), 0)
    c.drawCircle(1160, 690, 90, K.stroke((240, 246, 236), 7, .7))
    line(c, [(1160, 690), (1160, 600)], 7, (240, 246, 236), .7)
    box(c, 700, 880, 300, 24, (170, 120, 84), 4, 6, 0)
    win(c, r, 60, 420, 220, 380)
    oval(c, 1560, 500, 84, 84, (250, 248, 240), 10)
    line(c, [(1560, 500), (1560, 440)], 10)
    line(c, [(1560, 500), (1606, 520)], 10)
    for i in range(3):
        table(c, 40 + i * 610, 1440, 470, 200, light(r.wood, .22))
        for k in range(2):
            box(c, 120 + i * 610 + k * 150, 1184, 110, 26, ACC[(i * 3 + k + 2) % 8], 3, 5, 0)
    finish(c, r)


def metro(c, r):
    sky(c, r, 1000)
    skyline(c, r, 1010, 200, 520)
    w = (206, 212, 224)
    for (x, y, ww, h) in ((0, 0, SW, 330), (0, 940, SW, 420)):
        c.drawRect(skia.Rect.MakeXYWH(x, y, ww, h), P((0, 0, 0), shader=K.vgrad(light(w, .2), dark(w, .85), y, y + h)))
    for x in (-60, 560, 1180, 1740):
        c.drawRect(skia.Rect.MakeXYWH(x, 0, 120, 1360), P(w))
        line(c, [(x, 330), (x, 940)], 8)
        line(c, [(x + 120, 330), (x + 120, 940)], 8)
    line(c, [(0, 330), (SW, 330)], 8)
    line(c, [(0, 940), (SW, 940)], 8)
    box(c, 60, 120, 1680, 60, (255, 252, 236), 20, 7, 0)
    line(c, [(0, 250), (SW, 250)], 20, (150, 156, 172))
    for i in range(9):
        x = 110 + i * 200
        line(c, [(x, 250), (x, 340)], 9, (90, 90, 110))
        c.drawCircle(x, 382, 38, K.stroke(INK, 24))
        c.drawCircle(x, 382, 38, K.stroke(r.a, 12))
    for x in (90, 710, 1330):
        for k in range(3):
            box(c, x + k * 138, 1000, 130, 190, r.b, 20)
            box(c, x + k * 138, 1180, 130, 60, light(r.b, .12), 16)
        box(c, x, 1240, 414, 110, dark(w, .7), 4)
    for x in (640, 1262):
        line(c, [(x, 200), (x, 1420)], 26)
        line(c, [(x, 200), (x, 1420)], 14, (240, 206, 96))
    ground(c, 1360, (112, 116, 136))
    finish(c, r, [(900, 150, 900, (255, 250, 230), .4)])


def hospital(c, r):
    walls(c, r, (186, 224, 222), pat=2)
    floor(c, 1310, (176, 196, 204))
    win(c, r, 1240, 340, 340, 440)
    box(c, 110, 380, 170, 170, (250, 250, 252), 24)
    c.drawRect(skia.Rect.MakeXYWH(178, 410, 34, 110), P((224, 60, 60)))
    c.drawRect(skia.Rect.MakeXYWH(140, 448, 110, 34), P((224, 60, 60)))
    box(c, 60, 940, 46, 480, (190, 196, 210), 10)
    box(c, 90, 1150, 760, 120, (250, 250, 252), 30)
    shape(c, path([(330, 1130), (700, 1124), (860, 1150), (866, 1300), (330, 1300)]), light(r.b, .3))
    shape(c, path([(120, 1100), (300, 1090), (316, 1160), (126, 1170)], curve=True), (255, 255, 255))
    box(c, 90, 1290, 780, 40, (190, 196, 210), 6)
    box(c, 850, 1040, 40, 380, (190, 196, 210), 10)
    line(c, [(980, 620), (980, 1400)], 16, (150, 156, 172))
    box(c, 940, 640, 80, 130, (200, 236, 246), 18, 6, 0)
    line(c, [(980, 770), (930, 960), (860, 1080)], 6, (120, 170, 200), 1, True)
    box(c, 560, 660, 270, 200, (44, 52, 70), 14)
    line(c, [(580, 760), (640, 760), (664, 700), (690, 820), (716, 760), (810, 760)], 9, (90, 240, 150))
    glow(c, 695, 760, 260, (90, 240, 150), .4)
    finish(c, r)


def park(c, r):
    sky(c, r)
    hills(c, r, 1180, (120, 180, 120), 130, r.r.random() * 6)
    hills(c, r, 1290, (96, 160, 96), 70, r.r.random() * 6)
    ground(c, 1330, (108, 172, 92))
    for x, s in ((180, 1.35), (1560, 1.5), (1220, .8)):
        tree(c, x, 1390, s, r.r.choice([(84, 160, 88), (110, 176, 80), (240, 150, 90), (232, 130, 160)]))
    shape(c, path([(620, SH), (1240, SH), (1010, 1332), (900, 1332)]), (226, 200, 150), 7)
    for k in range(3):                                                                    # bench
        box(c, 520, 1150 + k * 44, 420, 30, r.wood, 6, 6)
    for x in (560, 880):
        box(c, x, 1150, 26, 260, (70, 70, 86), 4, 6)
    box(c, 500, 1290, 460, 34, light(r.wood, .1), 6)
    for i in range(26):
        x, y = r.r.random() * SW, r.r.randint(1400, 1880)
        if abs(x - 930) > 280:
            for a in range(5):
                oval(c, x + math.cos(a * 1.257) * 13, y + math.sin(a * 1.257) * 13, 9, 9, (r.a, r.c, (255, 255, 255))[i % 3], 0)
            oval(c, x, y, 7, 7, (255, 214, 80), 0)
    finish(c, r, None, False)


def wedding(c, r):
    r.time = "evening" if r.time == "day" else r.time
    walls(c, r, mixc(r.a, (120, 30, 70), .5), pat=1)
    for k in range(9):                                                                    # parda
        x = k * 200
        shape(c, path([(x, 200), (x + 200, 200), (x + 170, 1250), (x + 30, 1250)]), light(r.a, .12) if k % 2 else light(r.c, .2), 6)
    for k in range(6):
        pts = [(k * 300 + u * 300, 210 + 170 * 4 * u * (1 - u)) for u in np.linspace(0, 1, 12)]
        for i, (x, y) in enumerate(pts):
            oval(c, x, y, 24, 24, (250, 170, 50) if i % 2 else (250, 214, 80), 5)
    box(c, 240, 1230, 1320, 130, (168, 60, 60), 8)
    c.drawRect(skia.Rect.MakeXYWH(240, 1230, 1320, 26), P((250, 206, 100)))
    for x in (560, 960):                                                                  # singhasan
        box(c, x, 760, 280, 470, (250, 206, 100), 120, 9)
        box(c, x + 34, 800, 212, 330, r.b, 90, 7)
        box(c, x - 10, 1110, 300, 110, light(r.b, .1), 24)
    for x in (300, 1440):
        box(c, x, 480, 54, 750, (250, 222, 150), 10)
        for k in range(8):
            oval(c, x + 27 + (18 if k % 2 else -18), 500 + k * 92, 34, 34, ((240, 90, 120), (255, 255, 255), (250, 180, 60))[k % 3], 5)
    ground(c, 1360, (150, 62, 74))
    lights(c, r, 90, 90, 90)
    finish(c, r, [(900, 700, 800, (255, 210, 130), .5)])


def gym(c, r):
    walls(c, r, mixc(r.wall, (80, 90, 120), .55), pat=0)
    floor(c, 1320, (92, 92, 112), False)
    box(c, 90, 340, 760, 640, (190, 220, 236), 8, 12, 0)
    beam(c, [(180, 350), (330, 350), (180, 970), (100, 970)], (255, 255, 255), .3, 8)
    box(c, 1000, 380, 640, 130, dark(r.a, .8), 14)
    r.label(c, 1320, 448, "मेहनत = ताक़त", 78, (255, 240, 200))
    for j in range(2):
        box(c, 960, 860 + j * 180, 700, 24, (70, 74, 90), 4)
        for k in range(5):
            x, y = 1020 + k * 140, 826 + j * 180
            line(c, [(x - 34, y), (x + 34, y)], 16, (150, 156, 172))
            for d in (-1, 1):
                box(c, x + d * 40 - 15, y - 34, 30, 68, ACC[(k + j * 2) % 8], 6, 6, 0)
    for x in (980, 1620):
        box(c, x, 760, 26, 600, (70, 74, 90), 4)
    box(c, 130, 1260, 560, 60, (50, 52, 66), 12)
    box(c, 600, 900, 40, 380, (70, 74, 90), 6)
    box(c, 540, 870, 170, 80, (44, 48, 62), 12)
    finish(c, r, [(500, 160, 600, (255, 250, 230), .35), (1300, 160, 600, (255, 250, 230), .35)])


def village(c, r):
    sky(c, r)
    hills(c, r, 1150, (150, 190, 120), 120, r.r.random() * 6)
    ground(c, 1300, (196, 160, 104))
    for i in range(38):
        x = 760 + i * 28
        line(c, [(x, 1310), (x + 6 * math.sin(i), 1180)], 7, (110, 160, 70))
        oval(c, x + 6 * math.sin(i), 1172, 10, 18, (240, 200, 90), 4)
    box(c, 70, 880, 560, 430, (214, 160, 110), 6)                                          # jhopdi
    shape(c, path([(0, 900), (350, 610), (700, 900), (640, 930), (350, 720), (60, 930)]), (190, 146, 80), 9)
    shape(c, path([(60, 926), (350, 690), (640, 926)]), (212, 170, 96), 9)
    box(c, 270, 1030, 170, 280, (120, 78, 56), 6)
    for x in (110, 490):
        box(c, x, 1010, 110, 110, (90, 60, 56), 4)
    tree(c, 1570, 1380, 1.5)
    box(c, 1070, 1190, 250, 160, (176, 164, 158), 14)                                      # kuaan
    oval(c, 1195, 1190, 125, 34, (60, 70, 90), 7)
    for x in (1080, 1290):
        box(c, x, 920, 22, 280, (126, 82, 60), 4, 6)
    line(c, [(1070, 930), (1320, 930)], 20, (126, 82, 60))
    line(c, [(1195, 930), (1195, 1170)], 6, (90, 70, 60))
    finish(c, r, None, False)


def restaurant(c, r):
    walls(c, r)
    floor(c, 1320, r.wood)
    box(c, 90, 330, 560, 420, (60, 44, 50), 10)
    r.label(c, 370, 400, "मेन्यू", 76, (255, 220, 130))
    for k in range(4):
        line(c, [(140, 480 + k * 62), (430, 480 + k * 62)], 8, (250, 244, 230), .8)
        line(c, [(520, 480 + k * 62), (600, 480 + k * 62)], 8, (255, 214, 90), .9)
    win(c, r, 1260, 360, 340, 420)
    for x in (300, 900, 1500):
        line(c, [(x, 0), (x, 190)], 8)
        shape(c, path([(x - 34, 190), (x + 34, 190), (x + 100, 290), (x - 100, 290)]), r.a)
    for x in (120, 1120):
        table(c, x, 1440, 520, 230, light(r.wood, .15))
        shape(c, path([(x - 10, 1176), (x + 530, 1176), (x + 500, 1270), (x + 380, 1236), (x + 260, 1276), (x + 140, 1236), (x + 20, 1270)]), r.b)
        oval(c, x + 160, 1160, 90, 20, (250, 250, 252), 6)
        shape(c, path([(x + 90, 1150), (x + 130, 1112), (x + 190, 1108), (x + 230, 1150)], curve=True), (236, 160, 80), 6)
        box(c, x + 330, 1090, 50, 80, (190, 226, 240), 8, 6, 0)
    finish(c, r, [(x, 300, 420, (255, 214, 140), .6) for x in (300, 900, 1500)])


def police(c, r):
    walls(c, r, (206, 196, 160), pat=2)
    floor(c, 1310, (150, 140, 136))
    box(c, 600, 300, 620, 120, (40, 60, 120), 8)
    r.label(c, 910, 362, "थाना", 88, (255, 224, 130))
    c.drawRect(skia.Rect.MakeXYWH(1290, 420, 460, 880), P((40, 36, 56)))
    c.drawRect(skia.Rect.MakeXYWH(1290, 420, 460, 880), K.stroke(INK, 14))
    for k in range(8):
        line(c, [(1330 + k * 56, 420), (1330 + k * 56, 1300)], 22)
        line(c, [(1330 + k * 56, 420), (1330 + k * 56, 1300)], 11, (150, 156, 172))
    box(c, 90, 460, 330, 260, (190, 150, 100), 6)
    for k in range(6):
        box(c, 116 + (k % 3) * 98, 484 + (k // 3) * 116, 80, 96, (250, 246, 230), 2, 5, 0)
    table(c, 160, 1430, 640, 250, r.wood)
    for k in range(6):
        box(c, 200, 1136 - k * 16, 150, 16, ACC[k], 2, 4, 0)
    box(c, 600, 1090, 110, 60, (60, 60, 76), 12)
    line(c, [(610, 1086), (700, 1086)], 26, (60, 60, 76))
    finish(c, r, [(900, 200, 700, (255, 240, 190), .4)])


def rooftop(c, r):
    sky(c, r)
    skyline(c, r, 1200, 200, 620, .7)
    box(c, -20, 1130, SW + 40, 180, light(r.wall, .1), 0)
    for i in range(12):
        box(c, i * 160 + 30, 1170, 90, 110, dark(r.wall, .7), 40, 6, 0)
    ground(c, 1310, (170, 140, 130))
    for i in range(10):
        line(c, [(i * 200, 1310), (i * 300 - 500, SH)], 4, (120, 96, 96), .5)
    box(c, 90, 760, 300, 360, (40, 44, 60), 30)                                            # tanki
    for k in range(3):
        line(c, [(90, 850 + k * 90), (390, 850 + k * 90)], 7, (90, 96, 116))
    for x in (110, 340):
        box(c, x, 1120, 30, 200, (90, 90, 104), 2, 6)
    line(c, [(1000, 900), (1720, 860)], 6)
    for k in range(4):
        shape(c, path([(1050 + k * 165, 896 - k * 9), (1170 + k * 165, 890 - k * 9), (1164 + k * 165, 1060 - k * 9), (1056 + k * 165, 1066 - k * 9)]), ACC[(k * 3 + 1) % 8])
    for x in (990, 1716):
        box(c, x, 840, 20, 480, (110, 90, 84), 2, 6)
    if r.time != "day":
        lights(c, r, 620, 560)
    finish(c, r, None, False)


def space(c, r):
    r.time = "night"
    c.drawRect(skia.Rect.MakeWH(SW, SH), P((0, 0, 0), shader=K.vgrad((10, 8, 34), (64, 40, 110), 0, 1300)))
    for _ in range(220):
        c.drawCircle(r.r.random() * SW, r.r.random() * 1300, r.r.uniform(1.5, 5), P((255, 255, 255), r.r.uniform(.4, 1)))
    oval(c, 1240, 440, 190, 190, (70, 140, 214), 8)
    c.save()
    c.clipPath(path([(1240 + 186 * math.cos(a), 440 + 186 * math.sin(a)) for a in np.linspace(0, 6.28, 40)]))
    for x, y, q in ((1160, 360, 80), (1300, 470, 90), (1200, 560, 60)):
        shape(c, path([(x + q * (1 + .3 * math.sin(k * 2.3)) * math.cos(k * .785), y + q * .7 * math.sin(k * .785)) for k in range(8)], curve=True), (100, 180, 110), 0)
    c.restore()
    glow(c, 1240, 440, 420, (110, 180, 255), .5)
    oval(c, 380, 640, 80, 80, r.a, 7)
    line(c, [(250, 670), (380, 660), (510, 610)], 16, light(r.a, .4), 1, True)
    hills(c, r, 1330, (150, 146, 170), 50, 2)
    ground(c, 1350, (176, 172, 192))
    for x, y, q in ((260, 1480, 120), (1380, 1500, 150), (840, 1800, 190), (1100, 1410, 70), (560, 1660, 80)):
        oval(c, x, y, q, q * .3, (140, 136, 160), 6)
        c.drawOval(skia.Rect.MakeLTRB(x - q * .8, y - q * .14, x + q * .8, y + q * .26), P((112, 108, 134)))
    shape(c, path([(1530, 760), (1610, 900), (1610, 1240), (1450, 1240), (1450, 900)], curve=False), (240, 242, 248), 9)
    shape(c, path([(1530, 740), (1616, 904), (1444, 904)]), r.b, 9)
    oval(c, 1530, 1010, 44, 44, (150, 220, 250), 9)
    for d in (-1, 1):
        shape(c, path([(1530 + d * 80, 1130), (1530 + d * 160, 1290), (1530 + d * 80, 1240)]), r.b, 8)
    ambience(c, (190, 180, 255), .25, .5)


def jungle(c, r):
    sky(c, r)
    hills(c, r, 1100, (60, 120, 96), 200, 1)
    for i in range(9):
        x = i * 220 + r.r.randint(-50, 50)
        box(c, x, 200, 60 + (i % 3) * 20, 1130, dark((120, 84, 66), .6 + .1 * (i % 4)), 10)
    for i in range(16):
        a = r.r.random() * SW
        oval(c, a, r.r.randint(60, 330), r.r.randint(150, 260), r.r.randint(100, 160), dark((84, 160, 88), r.r.uniform(.5, .95)), 7)
    for i in range(5):
        x = 150 + i * 370
        line(c, [(x, 300), (x + 40, 560), (x - 20, 800)], 12, (70, 120, 60), 1, True)
    ground(c, 1320, (92, 130, 76))
    for i in range(14):
        plant_bush(c, r.r.random() * SW, 1360 + (i % 2) * 20, r.r.uniform(.7, 1.3))
    finish(c, r, None, False)
    beam(c, [(700, 0), (980, 0), (1240, 1800), (560, 1800)], (255, 244, 180) if not r.night else (140, 160, 255), .22, 40)


def plant_bush(c, x, y, s):
    for a in (-66, -36, -8, 22, 52):
        q = math.radians(a - 90)
        e = (x + math.cos(q) * 170 * s, y + math.sin(q) * 170 * s)
        n = (math.cos(q + 1.57) * 28 * s, math.sin(q + 1.57) * 28 * s)
        m = (lerp(x, e[0], .55), lerp(y, e[1], .55))
        shape(c, path([(x, y), (m[0] + n[0], m[1] + n[1]), e, (m[0] - n[0], m[1] - n[1])], curve=True), (60, 136, 80), 6)


def beach(c, r):
    sky(c, r, 1000)
    c.drawRect(skia.Rect.MakeLTRB(0, 960, SW, 1340), P((0, 0, 0), shader=K.vgrad((40, 130, 180), (110, 206, 214), 960, 1340)))
    line(c, [(0, 960), (SW, 960)], 6)
    for i in range(16):
        x, y = r.r.random() * SW, r.r.randint(990, 1290)
        line(c, [(x, y), (x + 60, y - 10), (x + 120, y)], 7, (255, 255, 255), .7, True)
    shape(c, path([(0, SH), (0, 1330)] + [(x, 1330 + 22 * math.sin(x / 90)) for x in range(60, SW + 1, 60)] + [(SW, SH)]), (244, 214, 150), 7)
    line(c, [(1500, 1420), (1470, 1100), (1390, 820)], 52, INK, 1, True)
    line(c, [(1500, 1420), (1470, 1100), (1390, 820)], 38, (170, 120, 80), 1, True)
    for a in (-170, -140, -100, -60, -20, 10, 200):
        q = math.radians(a)
        e = (1390 + math.cos(q) * 330, 820 + math.sin(q) * 200 + 90)
        shape(c, path([(1390, 820), (lerp(1390, e[0], .5), lerp(820, e[1], .5) - 70), e, (lerp(1390, e[0], .5), lerp(820, e[1], .5) - 10)], curve=True), (80, 160, 90), 7)
    line(c, [(420, 1440), (360, 880)], 20, (240, 236, 226))
    for k in range(6):
        a0, a1 = math.pi + k * math.pi / 6, math.pi + (k + 1) * math.pi / 6
        shape(c, path([(360, 860), (360 + 330 * math.cos(a0), 900 + 230 * math.sin(a0)), (360 + 330 * math.cos(a1), 900 + 230 * math.sin(a1))]), r.a if k % 2 else (252, 248, 236), 7)
    finish(c, r, None, False)


def stage(c, r):
    r.time = "night"
    c.drawRect(skia.Rect.MakeWH(SW, SH), P((0, 0, 0), shader=K.vgrad(dark(r.b, .25), dark(r.b, .8), 0, 1300)))
    for k in range(5):
        for sx, d in ((-20 + k * 70, 1), (SW + 20 - k * 70, -1)):
            shape(c, path([(sx, 0), (sx + d * 90, 0), (sx + d * 60, 1320), (sx, 1320)]), light((190, 40, 56), .06 * (k % 2)), 7)
    for k in range(10):
        shape(c, path([(k * 190 - 40, 0), (k * 190 + 170, 0), (k * 190 + 65, 190)], curve=True), (190, 40, 56), 7)
    box(c, -20, 1290, SW + 40, 60, (120, 72, 54), 0)
    ground(c, 1340, (150, 96, 66))
    for k in range(14):
        x = 60 + k * 130
        oval(c, x, 1320, 17, 17, (255, 236, 160), 5)
        glow(c, x, 1320, 100, (255, 230, 150), .7)
    ambience(c, (150, 130, 220), .4, .7)
    for x0, x1, cc in ((300, 700, (255, 220, 150)), (1500, 1100, (150, 200, 255)), (900, 900, (255, 255, 230))):
        beam(c, [(x0 - 30, 0), (x0 + 30, 0), (x1 + 300, 1740), (x1 - 300, 1740)], cc, .3, 22)


def airport(c, r):
    sky(c, r, 1050)
    ground(c, 1050, (130, 136, 150))
    shape(c, path([(260, 860), (380, 800), (1240, 800), (1400, 870), (1240, 930), (380, 930)], curve=True), (246, 248, 252), 9)  # jahaaz
    shape(c, path([(300, 820), (240, 640), (330, 640), (440, 806)]), r.a, 8)
    shape(c, path([(700, 890), (940, 890), (720, 1030), (620, 1030)]), (210, 216, 228), 8)
    for k in range(12):
        oval(c, 470 + k * 62, 850, 15, 18, (110, 160, 210), 5)
    for i in range(4):
        c.drawRect(skia.Rect.MakeXYWH(-10 + i * 460, 240, 460, 1000), K.stroke((60, 66, 86), 24))
    c.drawRect(skia.Rect.MakeLTRB(0, 0, SW, 240), P((70, 78, 104)))
    box(c, 500, 60, 800, 150, (30, 32, 46), 10)
    for k in range(3):
        line(c, [(540, 92 + k * 40), (840 + k * 40, 92 + k * 40)], 10, (255, 206, 90))
        line(c, [(1100, 92 + k * 40), (1250, 92 + k * 40)], 10, (110, 230, 150))
    floor(c, 1300, (186, 190, 204), False)
    for x in (60, 1180):
        for k in range(4):
            box(c, x + k * 138, 1120, 128, 170, r.b, 16)
            box(c, x + k * 138, 1280, 128, 46, light(r.b, .15), 10)
        line(c, [(x, 1346), (x + 552, 1346)], 20, (90, 96, 116))
    finish(c, r)


def bathroom(c, r):
    w = mixc(r.wall, (120, 200, 206), .6)
    c.drawRect(skia.Rect.MakeWH(SW, SH), P(w, shader=K.vgrad(dark(w, .7), light(w, .1), 0, SH)))
    for i in range(16):
        line(c, [(i * 120, 0), (i * 120, 1330)], 4, dark(w, .75), .8)
    for i in range(12):
        line(c, [(0, i * 120), (SW, i * 120)], 4, dark(w, .75), .8)
    floor(c, 1330, (150, 170, 186), False)
    box(c, 640, 260, 540, 640, (214, 170, 96), 60, 9, 0)
    c.drawRoundRect(skia.Rect.MakeXYWH(676, 296, 468, 568), 36, 36, P((0, 0, 0), shader=K.vgrad((150, 206, 226), (220, 242, 246), 296, 864)))
    beam(c, [(760, 300), (860, 300), (760, 860), (680, 860)], (255, 255, 255), .4, 8)
    for k in range(4):
        oval(c, 700 + k * 140, 220, 26, 26, (255, 246, 200), 6)
        glow(c, 700 + k * 140, 220, 200, (255, 236, 170), .5)
    box(c, 560, 1060, 700, 50, (244, 248, 252), 20)
    shape(c, path([(700, 1110), (1120, 1110), (1040, 1230), (780, 1230)]), (232, 238, 246), 8)
    box(c, 880, 1230, 60, 120, (232, 238, 246), 4)
    line(c, [(910, 1060), (910, 980), (960, 976), (966, 1010)], 22, (180, 190, 206))
    box(c, 60, 1060, 420, 300, (246, 250, 252), 60)
    shape(c, path([(40, 240), (60, 240), (60, 1120), (460, 1120), (420, 240)]), r.a, 7)
    box(c, 1380, 660, 260, 330, r.b, 10)
    line(c, [(1340, 660), (1680, 660)], 16, (180, 190, 206))
    finish(c, r)


PLACES = {k: globals()[k] for k in ("bedroom living kitchen street office classroom metro hospital park wedding gym village restaurant police "
                                    "rooftop space jungle beach stage airport bathroom").split()}


@lru_cache(maxsize=24)
def world(name, time, seed):
    s = skia.Surface(int(SW * 1.25), int(SH * 1.25))
    c = s.getCanvas()
    c.scale(1.25, 1.25)
    r = R(seed, time)
    if r.flip:
        c.translate(SW, 0)
        c.scale(-1, 1)
    PLACES[name](c, r)
    return s.makeImageSnapshot()


if __name__ == "__main__":
    import sys
    s = skia.Surface(7 * 330, 3 * 352)
    c = s.getCanvas()
    for i, n in enumerate(PLACES):
        im = world(n, ("day", "evening", "night")[i % 3], int(sys.argv[2]) + i)
        c.drawImageRect(im, skia.Rect.MakeXYWH(i % 7 * 330, i // 7 * 352, 326, 348), skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear))
    s.makeImageSnapshot().save(sys.argv[1], skia.kPNG)
