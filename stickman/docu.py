"""Documentary Shorts: "ek safar, ek meter". Camera seedha neeche utarta hai, side mein gehrai ka meter chalta hai.

    python stickman/docu.py out.mp4 [--stills out.png]
Script haath se likhi hai aur har fact do jagah se mila hua (FACTS dekho). AI yahan kuch nahi likhta.
"""
import math
import os
import random
import sys
from functools import lru_cache

import numpy as np
import skia

import engine as E
import fmtkit as K
from fmtkit import H, W, clamp, col, fill, lerp, out3, smooth, stroke, text

SR, BM = E.SR, skia.BlendMode
DATA = K.HERE / "data" / "docu"
FACTS = """एवरेस्ट 8,849 m; चैलेंजर डीप 10,935 m (oceanservice.noaa.gov/facts/oceandepth.html, NCEI)
1,000 m के नीचे सूरज की रोशनी नहीं (oceanexplorer.noaa.gov/facts/light-distributed.html)
टाइटैनिक क़रीब 3,800 m (en.wikipedia.org/wiki/Wreck_of_the_Titanic)
सबसे गहरी फ़िल्माई मछली 8,336 m (nhm.ac.uk, npr.org, अप्रैल 2023)
दबाव 1,000 गुना से ज़्यादा; 1960 में ट्रिएस्ट (en.wikipedia.org/wiki/Challenger_Deep, Mariana_Trench)
प्लास्टिक की थैली 10,898 m, मारियाना खाई (guinnessworldrecords.com 562338, JAMSTEC)"""

# (line, bhaav, is line ke baad ki chuppi)
SEA = [
    ("दुनिया का सबसे ऊँचा पहाड़, एवरेस्ट! इसे यहाँ डाल दो, तो पूरा डूब जाएगा!", "docu", .45),
    ("चलिए उतरते हैं, दुनिया की सबसे गहरी जगह में!", "docu", 1.3),
    ("एक हज़ार मीटर! इससे नीचे सूरज की रोशनी कभी नहीं पहुँचती!", "docu", .5),
    ("यहाँ के जीव अपनी रोशनी ख़ुद बनाते हैं!", "docu", 1.5),
    ("तीन हज़ार आठ सौ मीटर! यहाँ पड़ा है टाइटैनिक! और हम आधे रास्ते भी नहीं पहुँचे!", "docu", 1.6),
    ("आठ हज़ार मीटर के पार! इससे गहरी मछली आज तक कैमरे में नहीं दिखी!", "docu", .7),
    ("अब हम एवरेस्ट की ऊँचाई से भी ज़्यादा नीचे हैं!", "docu", 1.3),
    ("क़रीब ग्यारह हज़ार मीटर! यही है तला! यहाँ दबाव ज़मीन से हज़ार गुना ज़्यादा है!", "docu", .5),
    ("उन्नीस सौ साठ में, पहली बार दो इंसान यहाँ तक पहुँचे!", "docu", .5),
    ("और इसी खाई की तह में, वैज्ञानिकों को क्या दिखा? प्लास्टिक की एक थैली!", "docu", .6),
    ("जहाँ इंसान मुश्किल से पहुँचता है, वहाँ हमारा कचरा पहुँच चुका है!", "docu", 2.4),
]
MARKS = [(1000, "रोशनी ख़त्म"), (3800, "टाइटैनिक"), (8849, "एवरेस्ट"), (10935, "तला")]
DEEP = 10935


def mix(a, b, u):
    return K.mixc(a, b, clamp(u))


def water(d):
    """gehrai -> (upar ka rang, neeche ka rang)"""
    st = [(0, (74, 190, 226), (12, 96, 158)), (200, (22, 118, 176), (6, 54, 108)), (600, (8, 56, 104), (3, 24, 56)),
          (1000, (4, 24, 52), (2, 10, 26)), (4000, (3, 13, 32), (1, 5, 14)), (11000, (4, 9, 22), (1, 3, 9))]
    for (a, t0, b0), (b, t1, b1) in zip(st, st[1:]):
        if d <= b:
            u = (d - a) / (b - a)
            return mix(t0, t1, u), mix(b0, b1, u)
    return st[-1][1:]


def path(*cmds, close=True):
    """[("m",x,y), ("l",..), ("c",..), ("q",..)]"""
    b = skia.PathBuilder()
    for c in cmds:
        {"m": b.moveTo, "l": b.lineTo, "c": b.cubicTo, "q": b.quadTo}[c[0]](*c[1:])
    if close:
        b.close()
    return b.detach()


def glow(c, x, y, r, cl, a=.6):
    sh = skia.GradientShader.MakeRadial(skia.Point(x, y), max(r, 1), [col(cl, a), col(cl, a * .35), col(cl, 0)], [0, .4, 1])
    c.drawCircle(x, y, r, skia.Paint(AntiAlias=True, Shader=sh, BlendMode=BM.kScreen))


def lin(p0, p1, *cs):
    return skia.GradientShader.MakeLinear([skia.Point(*p0), skia.Point(*p1)], [col(x) if len(x) == 3 else col(x[:3], x[3]) for x in cs])


@lru_cache(maxsize=4)
def photo(name):
    return skia.Image.open(str(DATA / f"{name}.jpg"))


# ───────────── cheezein
def sub(c, x, y, t, lamp=1.0, tilt=0.0):
    """peeli pandubbi, sheeshe ka gola aage"""
    c.save()
    c.translate(x, y + 9 * math.sin(t * 1.7))
    c.rotate(tilt + 1.6 * math.sin(t * 1.1))
    # pankha
    for k in range(3):
        a = t * 16 + k * 2.09
        c.drawOval(skia.Rect.MakeXYWH(-232, min(0, 58 * math.cos(a)), 15, abs(58 * math.cos(a)) + 4), fill((196, 204, 214), .75))
    K.rrect(c, -226, -13, 40, 26, 9, fill((92, 100, 116)))
    c.drawPath(path(("m", -196, -24), ("l", -236, -92), ("l", -176, -92), ("l", -120, -40)), fill((0, 0, 0), shader=lin((0, -92), (0, -24), (255, 168, 30), (214, 112, 14))))
    c.drawPath(path(("m", -196, 24), ("l", -232, 84), ("l", -176, 84), ("l", -120, 40)), fill((178, 92, 12)))
    # skid
    for sx in (-90, 60):
        c.drawLine(sx, 70, sx - 8, 116, stroke((70, 78, 94), 11))
    c.drawLine(-140, 120, 120, 120, stroke((92, 102, 120), 15))
    c.drawLine(-140, 116, 120, 116, stroke((168, 178, 194), 4))
    # dhad
    body = skia.Rect.MakeLTRB(-206, -86, 150, 86)
    c.drawOval(body, fill((0, 0, 0), shader=lin((0, -86), (0, 90), (255, 226, 92), (250, 176, 22), (168, 88, 8))))
    c.save()
    pb = skia.PathBuilder()
    pb.addOval(body)
    c.clipPath(pb.detach(), True)
    c.drawRect(skia.Rect.MakeXYWH(-210, 8, 380, 20), fill((208, 48, 40)))
    c.drawOval(skia.Rect.MakeXYWH(-160, -84, 250, 40), fill((255, 255, 255), .42, 9))
    for rx in range(-170, 100, 30):
        c.drawCircle(rx, 46, 3.4, fill((120, 62, 6), .7))
    c.restore()
    # upar ka dhakkan
    K.rrect(c, -74, -116, 92, 44, 13, fill((0, 0, 0), shader=lin((0, -116), (0, -72), (255, 210, 70), (216, 132, 14))))
    K.rrect(c, -84, -124, 112, 15, 7, fill((92, 102, 120)))
    c.drawLine(-54, -124, -54, -172, stroke((150, 160, 176), 6))
    c.drawCircle(-54, -176, 8, fill((255, 60, 50), .55 + .45 * (math.sin(t * 6) > 0)))
    glow(c, -54, -176, 46, (255, 70, 50), .7 * (math.sin(t * 6) > 0))
    for wx in (-126, -50):
        c.drawCircle(wx, -20, 25, fill((92, 102, 120)))
        c.drawCircle(wx, -20, 18, fill((0, 0, 0), shader=K.rgrad(wx - 5, -26, 30, [(0, (255, 244, 190)), (1, (236, 168, 60))])))
    # sheesha + chalak
    c.drawCircle(112, -6, 88, fill((82, 92, 110)))
    c.drawCircle(114, -6, 78, fill((0, 0, 0), shader=K.rgrad(100, -20, 96, [(0, (255, 236, 172)), (.55, (150, 170, 170)), (1, (34, 66, 92))])))
    c.drawCircle(104, 2, 23, fill((56, 40, 44)))
    c.drawPath(path(("m", 62, 66), ("c", 66, 22, 142, 22, 148, 62)), fill((40, 60, 104)))
    c.drawPath(path(("m", 148, -58), ("c", 184, -34, 188, 10, 170, 42), ("c", 176, 6, 168, -28, 148, -58)), fill((255, 255, 255), .7, 2))
    c.drawArc(skia.Rect.MakeXYWH(36, -84, 156, 156), 190, 80, False, stroke((255, 255, 255), 5, .5))
    # batti
    K.rrect(c, 58, 88, 62, 32, 11, fill((70, 78, 94)))
    c.drawCircle(120, 104, 19, fill(mix((130, 130, 120), (255, 252, 226), lamp)))
    glow(c, 124, 106, 120, (255, 246, 206), .9 * lamp)
    c.restore()


def beam(c, x, y, ang, L, spread, a):
    """batti ki roshni (x,y se ang degree)"""
    if a <= .01:
        return
    c.save()
    c.translate(x, y)
    c.rotate(ang)
    for k, w in enumerate((1.0, .62, .34)):
        sh = lin((0, 0), (L, 0), (214, 238, 255, .34 * a), (170, 214, 250, .14 * a), (140, 190, 240, 0))
        p = skia.Paint(AntiAlias=True, Shader=sh, BlendMode=BM.kScreen, MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 24 - 6 * k))
        c.drawPath(path(("m", 0, -10), ("l", L, -L * spread * w), ("l", L, L * spread * w), ("l", 0, 10)), p)
    c.restore()


def jelly(c, x, y, s, t, cl, a=1.0):
    pu = .5 + .5 * math.sin(t * 2.6 + x)
    w, h = s * (1.0 - .13 * pu), s * (.72 + .16 * pu)
    glow(c, x, y, s * 2.3, cl, .42 * a)
    for k in range(7):
        x0 = x + (k - 3) * w * .25
        b = skia.PathBuilder()
        b.moveTo(x0, y + 4)
        for j in range(1, 9):
            b.lineTo(x0 + math.sin(t * 2.2 + j * .7 + k) * s * .055 * j, y + j * s * (.24 + .05 * (k % 3)))
        c.drawPath(b.detach(), stroke(mix(cl, (255, 255, 255), .35), max(2, s * .028), .55 * a))
    d = path(("m", x - w, y + 6), ("c", x - w, y - h * 1.5, x + w, y - h * 1.5, x + w, y + 6), ("q", x + w * .5, y - s * .12, x, y + 6), ("q", x - w * .5, y - s * .12, x - w, y + 6))
    c.drawPath(d, skia.Paint(AntiAlias=True, Shader=skia.GradientShader.MakeRadial(skia.Point(x, y - h * .4), s * 1.3, [col((255, 255, 255), .85 * a), col(cl, .6 * a), col(cl, .16 * a)], [0, .4, 1])))
    c.drawPath(d, stroke(mix(cl, (255, 255, 255), .55), 3, .8 * a))


def angler(c, x, y, s, t, a=1.0):
    """daraavni machhli jiske sar par batti"""
    c.save()
    c.translate(x, y + 10 * math.sin(t * 1.5))
    c.scale(s, s)
    lx, ly = -196, -92 + 9 * math.sin(t * 3)
    fin = math.sin(t * 7) * 16
    c.drawPath(path(("m", 118, 0), ("l", 206, -62 + fin), ("l", 184, 0), ("l", 206, 62 + fin)), fill((46, 34, 46), a))
    c.drawPath(path(("m", 0, -86), ("l", 46, -140), ("l", 92, -66)), fill((40, 30, 42), a))
    c.drawPath(path(("m", -138, 30), ("c", -128, -104, 24, -128, 134, -18), ("c", 146, 4, 140, 22, 120, 34), ("c", 40, 120, -84, 126, -146, 74), ("l", -56, 40)),
               skia.Paint(AntiAlias=True, Alphaf=a, Shader=K.rgrad(-150, -60, 330, [(0, (196, 160, 148)), (.45, (112, 82, 92)), (1, (44, 32, 48))])))
    c.drawPath(path(("m", -138, 30), ("l", -52, 42), ("l", -144, 74)), fill((92, 16, 26), a))
    for k in range(6):
        tx = -132 + k * 15
        c.drawPath(path(("m", tx - 6, 31 + k * 1.6), ("l", tx + 6, 32 + k * 1.6), ("l", tx, 52)), fill((240, 238, 220), a))
        c.drawPath(path(("m", tx - 6, 72 - k * 5), ("l", tx + 6, 68 - k * 5), ("l", tx, 50 - k)), fill((226, 222, 200), a))
    c.drawCircle(-74, -22, 17, fill((226, 232, 214), a))
    c.drawCircle(-79, -22, 8, fill((8, 8, 12), a))
    c.drawPath(path(("m", -40, -92), ("c", -80, -186, -168, -176, lx, ly), close=False), stroke((106, 84, 86), 7, a))
    glow(c, lx, ly, 210, (120, 255, 226), .85 * a)
    c.drawCircle(lx, ly, 15, fill((226, 255, 246), a))
    c.restore()


def snailfish(c, x, y, s, t, a=1.0):
    """pili, naram, paardarshi machhli"""
    n, up, dn = 44, [], []
    for k in range(n + 1):
        u = k / n
        th = 66 * min(1, u / .16) ** .5 * (1 - u) ** 1.7 * (1 + .9 * u)
        yy = math.sin(t * 5 - u * 5.4) * 34 * u ** 1.4
        up.append((u * 430 - 120, yy - th - 5 * min(1, u * 6)))
        dn.append((u * 430 - 120, yy + th * .8 + 5 * min(1, u * 6)))
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    glow(c, 0, 0, 330, (255, 206, 214), .28 * a)
    d = K.poly(up + dn[::-1])
    c.drawPath(d, skia.Paint(AntiAlias=True, Alphaf=a, Shader=skia.GradientShader.MakeLinear([skia.Point(-120, 0), skia.Point(310, 0)], [col((255, 236, 234)), col((248, 196, 204), .95), col((220, 160, 190), .45)])))
    c.drawPath(d, stroke((255, 246, 246), 3, .7 * a))
    c.drawOval(skia.Rect.MakeXYWH(-60, -14, 96, 56), fill((220, 104, 120), .38 * a, 12))
    w = 14 * math.sin(t * 6)
    c.drawPath(path(("m", -40, 24), ("c", -20, 80 + w, 50, 92 + w, 62, 60 + w), ("c", 40, 50, 10, 34, 0, 18)), fill((255, 214, 220), .75 * a))
    c.drawCircle(-86, -8, 9, fill((16, 14, 24), a))
    c.drawCircle(-89, -11, 3, fill((255, 255, 255), a))
    c.drawArc(skia.Rect.MakeXYWH(-116, 4, 34, 18), 20, 110, False, stroke((190, 110, 124), 4, a))
    c.restore()


def fishes(c, x, y, t, n, seed, cl, a=1.0):
    r = random.Random(seed)
    for k in range(n):
        fx, fy, s = x + r.uniform(-330, 330) - 40 * t, y + r.uniform(-150, 150), r.uniform(.6, 1.15)
        w = math.sin(t * 11 + k) * 7
        c.save()
        c.translate(fx, fy + 8 * math.sin(t * 2 + k))
        c.scale(s, s)
        c.drawPath(path(("m", -38, 0), ("c", -16, -22, 20, -17, 34, 0), ("c", 20, 17, -16, 22, -38, 0)), fill(cl, a))
        c.drawPath(path(("m", 28, 0), ("l", 56, -17 + w), ("l", 50, 0), ("l", 56, 17 + w)), fill(cl, a))
        c.drawCircle(-22, -4, 3.4, fill((10, 20, 40), a))
        c.restore()


def whale(c, x, y, s, t, a=1.0):
    w = 26 * math.sin(t * 1.6)
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    p = skia.Paint(AntiAlias=True, Alphaf=a, Shader=lin((0, -120), (0, 120), (26, 66, 104), (8, 30, 58)))
    c.drawPath(path(("m", -330, -20), ("c", -330, -122, -150, -128, 40, -92), ("c", 170, -66, 270, -30, 340, w * .5), ("c", 280, 40, 120, 84, -70, 96), ("c", -240, 104, -336, 74, -330, -20)), p)
    c.drawPath(path(("m", 324, w * .5 - 8), ("c", 380, -30 + w, 420, -76 + w, 452, -74 + w), ("c", 436, -30 + w, 430, 20 + w, 456, 62 + w), ("c", 410, 60 + w, 372, 30 + w, 322, w * .5 + 12)), p)
    c.drawPath(path(("m", -120, 78), ("c", -96, 150, -40, 172, -10, 160), ("c", -34, 130, -40, 104, -52, 84)), p)
    c.drawCircle(-226, 20, 7, fill((200, 226, 240), .8 * a))
    c.drawPath(path(("m", -326, 26), ("c", -290, 56, -250, 56, -206, 48), close=False), stroke((90, 140, 176), 5, .6 * a))
    c.restore()


def bag(c, x, y, s, t, a=1.0):
    """plastic ki thaili"""
    w = lambda k: 9 * math.sin(t * 1.5 + k)
    c.save()
    c.translate(x, y)
    c.rotate(-9 + 3 * math.sin(t * 1.1))
    c.scale(s, s)
    glow(c, 0, 0, 300, (220, 236, 255), .3 * a)
    d = path(("m", -112, -92 + w(0)), ("c", -132, -20, -136 + w(1), 62, -122, 122), ("c", -60, 146 + w(2), 60, 140, 120, 120 + w(3)), ("c", 138, 50, 126 + w(2), -28, 104, -96), ("c", 84, -84, 70, -66, 62, -40), ("c", 44, -22, -46, -20, -64, -38), ("c", -72, -66, -88, -84, -112, -92 + w(0)))
    c.drawPath(d, skia.Paint(AntiAlias=True, Alphaf=a, Shader=lin((-120, -90), (120, 130), (255, 255, 255, .95), (206, 220, 236, .72), (240, 246, 255, .9))))
    for hx in (-88, 82):
        c.drawPath(path(("m", hx - 20, -84), ("c", hx - 26, -176 + w(1), hx + 26, -176 + w(1), hx + 18, -80), close=False), stroke((244, 248, 255), 15, .92 * a))
    for k in range(6):
        q = -90 + k * 36
        c.drawPath(path(("m", q, -30 + 6 * k % 17), ("c", q + 14, 20, q - 16 + w(k), 62, q + 8, 116), close=False), stroke((150, 172, 200), 3.4, .55 * a))
    c.drawCircle(0, 46, 40, stroke((214, 60, 60), 9, .62 * a))
    c.drawPath(path(("m", -20, 40), ("q", 0, 76, 22, 40), close=False), stroke((214, 60, 60), 8, .62 * a))
    c.restore()


def card(c, name, x, y, w, rot, a, cap, credit):
    im = photo(name)
    h = w * im.height() / im.width()
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    K.shadow(c, -w / 2 - 22, -h / 2 - 22, w + 44, h + 124, 12, 30, 18, .6 * a)
    K.rrect(c, -w / 2 - 22, -h / 2 - 22, w + 44, h + 124, 10, fill((246, 242, 230), a))
    c.drawImageRect(im, skia.Rect.MakeXYWH(-w / 2, -h / 2, w, h), skia.SamplingOptions(skia.CubicResampler.Mitchell()), skia.Paint(Alphaf=a))
    text(c, 0, h / 2 + 40, cap, 46, (36, 34, 40), a=a)
    text(c, 0, h / 2 + 80, credit, 24, (120, 114, 108), a=a)
    c.restore()


# ───────────── film
class Dive(K.Film):
    voice_key, music_gain = "m|Suresh", 1.0

    def __init__(self, seed=1, script=SEA):
        super().__init__(seed)
        self.r, self.L, t = random.Random(seed), [], .25
        self.ready = {}
        if os.environ.get("DOCU_VOICE") == "gemini" and not self.mute:                      # poori script ek hi request mein
            import gemini_voice as G
            self.ready = G.narrate([x[0] for x in script], SR)
        for say, emo, gap in script:
            e = self.say(t, say, emo)
            self.L.append((t, e))
            t = e + gap
        self.dur = t
        L = self.L
        # (samay, gehrai): meter tabhi rukta hai jab awaaz wahi number bolti hai
        key = [(0, 0), (L[1][0] + .2, 0), (L[1][1] - .2, 420), (L[2][0] + .5, 1000), (L[2][1], 1040), (L[3][1], 2100), (L[4][0] + .5, 3800), (L[4][1] + .1, 3812),
               (L[5][0] + .9, 8250), (L[5][1], 8336), (L[6][0] + .7, 8849), (L[6][1], 9120), (L[7][0] + .9, 10925), (L[7][0] + 1.6, DEEP), (t + 9, DEEP)]
        self.ts = np.arange(0, t + 1, .01)
        kt, kd = zip(*key)
        d = np.interp(self.ts, kt, kd)
        ker = np.hanning(61)
        d = np.convolve(np.pad(d, 30, "edge"), ker / ker.sum(), "valid")
        d[self.ts < L[1][0]] = 0
        self.dd = np.maximum.accumulate(d)
        v = np.gradient(self.dd, .01)
        sc = 950 * np.minimum(1, v / 2600) ** .55 + 34 * (self.ts > L[1][0])
        sc[self.ts > L[7][0] + 1.4] = 0
        self.vel, self.scr = sc, np.cumsum(sc) * .01
        self.snow = [(self.r.random() * (W + 200) - 100, self.r.random() * (H + 200), self.r.choice([.45, .7, 1.0, 1.0, 1.5]), self.r.random()) for _ in range(150)]
        self.plank = [(self.r.randrange(60, W - 40), self.r.uniform(-700, 2600), self.r.random() * 6, self.r.choice([(90, 220, 255), (120, 255, 214), (170, 150, 255)])) for _ in range(54)]
        self.land = L[7][0] + 1.35
        self.bagt = L[9][0] + (L[9][1] - L[9][0]) * .60
        for tt, n, g in [(.55, "whoosh", .7), (1.0, "thud", 1.0), (1.02, "whoosh", .8), (L[1][0], "whoosh", .5), (L[3][1] + .2, "whoosh", .6), (L[4][1] + .2, "whoosh", .8),
                         (L[6][1] + .1, "whoosh", .7), (self.land, "thud", .9), (L[8][0], "whoosh", .4), (self.bagt, "thud", .7)]:
            self.hit(tt, n, g)

    def say(self, t, line, emo="docu"):
        if line not in self.ready:
            return super().say(t, line, emo)
        wav = self.ready[line]
        e = t + len(wav) / SR
        self.voice.append((t, wav))
        self.caps.append((t, e, K.clean(line)))
        return e

    def at(self, t):
        return float(np.interp(t, self.ts, self.dd))

    def S(self, t):
        return float(np.interp(t, self.ts, self.scr))

    def bed(self):
        """gehra sangeet: dheema drone + paani + sonar"""
        n = int(self.dur * SR)
        t = np.arange(n) / SR
        rng = np.random.default_rng(self.seed)
        dep = np.interp(t, self.ts, self.dd) / DEEP
        out = np.zeros(n)
        for f, a in ((55, .5), (82.41, .34), (110, .24), (130.81, .16), (164.81, .11)):
            for dt in (-.17, .21):
                out += a * np.sin(2 * np.pi * (f + dt) * t + f) * (.72 + .28 * np.sin(2 * np.pi * t * (.05 + f / 4000) + f))
        out *= 1 - .3 * dep
        out += .5 * dep * np.sin(2 * np.pi * 41.2 * t) * (.6 + .4 * np.sin(2 * np.pi * .23 * t))
        no = np.convolve(rng.normal(0, 1, n), np.ones(90) / 90, "same")
        out += no * 2.4 * np.interp(t, self.ts, .35 + self.vel / 700)
        i = int((self.L[1][0] + .4) * SR)
        while i < n - SR * 3:                                                             # sonar: ping + goonj
            for k, g in enumerate((1, .42, .2, .09)):
                j = i + int(k * .36 * SR)
                m = min(int(.9 * SR), n - j)
                x = np.arange(max(0, m)) / SR
                out[j:j + len(x)] += .55 * g * np.sin(2 * np.pi * 1180 * x) * np.exp(-x * 7) * np.minimum(1, x * 200)
            i += int(3.6 * SR)
        for bt, g in ((1.0, 1.3), (self.land, 1.5), (self.bagt, 1.9)):                      # bhaari dhamaka
            j = int(bt * SR)
            x = np.arange(min(int(2.4 * SR), n - j)) / SR
            out[j:j + len(x)] += g * np.sin(2 * np.pi * (34 * x + 30 * (1 - np.exp(-x * 5)) / 5)) * np.exp(-x * 1.9)
        out *= np.minimum(1, t / .5)
        return out / np.sqrt((out ** 2).mean()) * .062

    # ── shuruaat: Everest samudra mein
    def everest(self, c, t, u):
        top, bot = 470, 1790
        km = (bot - top) / DEEP
        z = 1 + 1.5 * smooth(u)
        c.save()
        c.translate(W / 2, lerp(H / 2, top, smooth(u)))
        c.scale(z, z)
        c.translate(-W / 2, -lerp(H / 2, top, smooth(u)))
        c.drawRect(skia.Rect.MakeWH(W, top + 6), fill((0, 0, 0), shader=K.vgrad((255, 178, 96), (255, 226, 178), 0, top)))
        glow(c, 800, 330, 380, (255, 240, 200), .9)
        c.drawCircle(800, 330, 58, fill((255, 250, 226)))
        c.drawRect(skia.Rect.MakeLTRB(0, top, W, H), fill((0, 0, 0), shader=skia.GradientShader.MakeLinear([skia.Point(0, top), skia.Point(0, bot)], [col((38, 160, 206)), col((10, 74, 136)), col((3, 22, 54)), col((2, 8, 24))], [0, .25, .6, 1])))
        for k in range(5):
            sh = lin((0, top), (0, top + 620), (190, 240, 255, .22), (120, 210, 240, 0))
            x = 130 + k * 210 + 22 * math.sin(t * .8 + k)
            c.drawPath(path(("m", x, top), ("l", x + 70, top), ("l", x + 10, top + 640), ("l", x - 150, top + 640)), skia.Paint(AntiAlias=True, Shader=sh, BlendMode=BM.kScreen))
        q = clamp((t - .15) / .85)
        drop = lerp(-1250, 0, q * q) if q < 1 else 12 * math.sin((t - 1.0) * 26) * math.exp(-(t - 1.0) * 6)
        ph = 8849 * km
        px, py = 540, bot + drop
        rock = [(-470, 0), (-392, -.16), (-330, -.21), (-262, -.42), (-214, -.46), (-150, -.70), (-104, -.75), (-42, -.95), (0, -1), (40, -.93), (92, -.80), (138, -.76), (196, -.52), (252, -.47), (318, -.24), (392, -.17), (470, 0)]
        pts = [(px + x, py + y * ph) for x, y in rock]
        c.drawPath(K.poly(pts), fill((0, 0, 0), shader=lin((0, py - ph), (0, py), (176, 192, 214), (88, 104, 134), (36, 46, 70))))
        c.drawPath(K.poly([(px, py - ph)] + [(px + x, py + y * ph) for x, y in rock if x > 0] + [(px + 60, py), (px + 96, py - .34 * ph), (px + 22, py - .56 * ph), (px + 46, py - .78 * ph)]), fill((20, 30, 56), .42))
        c.drawPath(K.poly([(px, py - ph), (px + 40, py - .93 * ph), (px + 92, py - .80 * ph), (px + 60, py - .74 * ph), (px + 34, py - .80 * ph), (px + 4, py - .70 * ph), (px - 30, py - .79 * ph), (px - 66, py - .69 * ph), (px - 104, py - .75 * ph), (px - 42, py - .95 * ph)]), fill((244, 250, 255)))
        if q >= 1:                                                                         # chheente + lehar
            v = t - 1.0
            for k in range(34):
                r = random.Random(k)
                vx, vy = r.uniform(-420, 420), r.uniform(-900, -380)
                x, y = px + vx * v, top + vy * v + 1000 * v * v
                if y < top + 10:
                    c.drawCircle(x, y, r.uniform(5, 15), fill((226, 246, 255), clamp(1.5 - v)))
            a = smooth((t - 1.5) / .5)
            if a > .01:
                yt = py - ph
                for yy in (top + 4, yt - 6):
                    c.drawLine(300, yy, 420, yy, stroke((255, 226, 80), 5, a))
                c.drawLine(360, top + 10, 360, lerp(top + 10, yt - 12, a), stroke((255, 226, 80), 6, a))
                text(c, 330, (top + yt) / 2 - 20, "2,000 मीटर", 50, (255, 226, 80), "r", sw=7, a=a)
                text(c, 330, (top + yt) / 2 + 32, "पानी और ऊपर", 36, (255, 255, 255), "r", sw=6, a=a)
        text(c, px, py - .55 * ph, "एवरेस्ट", 74, (255, 255, 255), sw=9, sc=(20, 30, 56))
        text(c, px, py - .55 * ph + 66, "8,849 मीटर", 46, (206, 226, 250), sw=7, sc=(20, 30, 56))
        b = skia.PathBuilder()
        b.moveTo(0, top + 30)
        amp = 7 + 34 * math.exp(-max(0, t - 1.0) * 2.2) * (t > 1.0)
        for x in range(0, W + 21, 20):
            b.lineTo(x, top + amp * math.sin(x * .017 - t * 5) + 4 * math.sin(x * .05 + t * 3))
        b.lineTo(W, top + 30)
        c.drawPath(b.detach(), fill((206, 244, 255), .85, 3))
        c.restore()

    def draw(self, c, t):
        L, d, S = self.L, self.at(t), self.S(t)
        u0 = (t - L[1][0] + .1) / .9
        if u0 < 1:
            self.everest(c, t, u0)
            if u0 <= .35:
                self.top(c, t, d, 0)
                K.captions(c, self.caps, t, y=1440, size=76)
                return
            c.saveLayerAlpha(None, int(255 * smooth((u0 - .35) / .65)))
        a, b = water(d)
        c.drawRect(skia.Rect.MakeWH(W, H), fill((0, 0, 0), shader=K.vgrad(a, b)))
        rays = clamp(1 - d / 620)
        if rays > 0:
            for k in range(7):
                x = 60 + k * 170 + 34 * math.sin(t * .7 + k * 1.7)
                c.drawPath(path(("m", x, -40), ("l", x + 90, -40), ("l", x - 60, 1500), ("l", x - 330, 1500)),
                           skia.Paint(AntiAlias=True, BlendMode=BM.kScreen, MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 22), Shader=lin((0, 0), (0, 1500), (196, 242, 255, .30 * rays), (120, 206, 240, 0))))
        lamp = clamp((d - 260) / 420)
        yat = lambda ta, y: y - (S - self.S(ta))                                          # samay ta par cheez screen ke y par hogi
        vis = lambda y, m=520: -m < y < H + m
        # upar ke jeev
        y = yat(L[1][1] - .5, 1120)
        if vis(y):
            fishes(c, 900 - 90 * (t - L[1][0]), y, t, 15, 4, (150, 214, 236), .8 * clamp(1.3 - d / 700))
        y = yat(L[1][1] + .9, 980)
        if vis(y):
            whale(c, 640 - 46 * (t - L[1][1]), y, 1.15, t, .9)
        # apni roshni wale
        for x, yy, ph, cl in self.plank:
            y = yat(L[3][0] + 1.0, yy)
            if vis(y, 60):
                k = clamp(math.sin(t * 2.4 + ph) * 1.5) * clamp((d - 1010) / 300)
                if k > .02:
                    glow(c, x, y, 34, cl, .85 * k)
                    c.drawCircle(x, y, 4, fill((240, 255, 255), k))
        gl = smooth((t - L[2][1]) / .8)
        for ta, x, yy, s, cl in ((L[3][0] + .5, 800, 1190, 100, (96, 214, 255)), (L[3][0] + 1.5, 190, 1290, 74, (206, 130, 255)), (L[3][0] + 1.2, 890, 420, 52, (120, 255, 206))):
            y = yat(ta, yy)
            if vis(y) and gl > 0:
                jelly(c, x + 14 * math.sin(t + x), y, s, t, cl, gl)
        y = yat(L[3][1] - .1, 1180)
        if vis(y) and t > L[3][0]:
            angler(c, 690 - 26 * (t - L[3][1]), y, 1.12, t, smooth((t - L[3][0] - .2) / .8))
        # Titanic
        a_, e_ = L[4]
        if a_ - .4 < t < e_ + 1.6:
            y = yat(a_ + 1.9, 1085)
            al = smooth((t - a_ - .2) / 1.1)
            im = photo("titanic")
            w = 1290 + 34 * (t - a_)
            h = w * im.height() / im.width()
            x0, y0 = W / 2 - w / 2 - 14 * (t - a_), y - h / 2
            c.saveLayer(skia.Rect.MakeLTRB(-10, y0 - 10, W + 10, y0 + h + 10))
            c.drawImageRect(im, skia.Rect.MakeXYWH(x0, y0, w, h), skia.SamplingOptions(skia.CubicResampler.Mitchell()), skia.Paint(Alphaf=al))
            c.drawRect(skia.Rect.MakeXYWH(-10, y0, W + 20, h), skia.Paint(BlendMode=BM.kDstIn, Shader=skia.GradientShader.MakeLinear([skia.Point(0, y0), skia.Point(0, y0 + h)], [col((0, 0, 0), 0), col((0, 0, 0), 1), col((0, 0, 0), 1), col((0, 0, 0), 0)], [0, .22, .74, 1])))
            c.restore()
        # machhli
        y = yat(L[5][0] + 2.0, 1150)
        if vis(y) and t > L[5][0]:
            snailfish(c, 640 - 34 * (t - L[5][0] - 2), y, 1.35, t, smooth((t - L[5][0] - .5) / .8))
            snailfish(c, 250 - 22 * (t - L[5][0] - 2), y + 190, .55, t + 1, .7 * smooth((t - L[5][0] - 1.2) / .8))
        # Everest ki rekha
        y = yat(L[6][0] + .7, 1060)
        if vis(y) and t > L[5][1]:
            c.drawLine(120, y, W, y, stroke((255, 226, 80), 6, .95, dash=(26, 16)))
            c.drawPath(K.poly([(560, y - 8), (680, y - 170), (722, y - 118), (768, y - 206), (900, y - 8)]), fill((0, 0, 0), shader=lin((0, y - 206), (0, y), (236, 244, 255), (112, 130, 164))))
            text(c, 620, y + 52, "एवरेस्ट यहाँ ख़त्म: 8,849 मीटर", 50, (255, 226, 80), sw=8)
        # tala
        fl = 1190 + (1 - out3((t - L[7][0] - .1) / 1.4)) * 1500
        onfl = t > L[7][0]
        # jamti barf
        for x, y, k, p in self.snow:
            v = min(46, float(np.interp(t, self.ts, self.vel)) * .03 * k)
            yy = (y - S * k * .8 - t * 14 * (1 if t < self.land else -.8)) % (H + 200) - 100
            al = (.16 + .5 * lamp * p) * (.5 + .5 * k / 1.5)
            if v > 5:
                c.drawLine(x, yy - v, x, yy + v, stroke((206, 230, 250), 1.6 + k * 1.6, al * .8))
            else:
                c.drawCircle(x + 9 * math.sin(t * .6 + p * 9), yy, 1.4 + 2.2 * k, fill((214, 234, 250), al, 1.2 if k > 1 else 0))
        if onfl:
            self.floor(c, t, fl)
        # pandubbi
        sx, sy = 590, 720
        ent = smooth((t - L[1][0] - .3) / 1.1)
        sy = lerp(-240, sy, ent)
        shk = clamp(1 - abs(t - self.land) / .35) * 12
        sx, sy = sx + shk * math.sin(t * 70), sy + shk * math.cos(t * 83) + 26 * smooth((t - self.land + .4) / .8) * (t > L[7][0])
        if t > L[4][0] and t < L[5][0]:                                                   # Titanic par photo dikhe
            sx -= 40 * smooth((t - L[4][0]) / 1) * smooth((L[5][0] - t) / 1)
            sy -= 160 * smooth((t - L[4][0]) / 1) * smooth((L[5][0] - t) / 1)
        look = smooth((t - self.bagt + .55) / .5)
        beam(c, sx + 122, sy + 106, lerp(56, 49, look) + 3 * math.sin(t * .9) * (1 - look), 1050, lerp(.30, .40, look), lamp * (1.0 + .5 * look) * (.55 if L[8][0] < t < L[8][1] else 1))
        if onfl and t > self.bagt - .5:
            bag(c, 800, fl + 24, 1.12, t, smooth((t - self.bagt + .15) / .35))
        sub(c, sx, sy, t, lamp, 7 * clamp(float(np.interp(t, self.ts, self.vel)) / 900))
        for k in range(9):                                                                # bulbule
            q = (t * .8 + k / 9) % 1
            if t < self.land:
                c.drawCircle(sx - 90 + 30 * math.sin(k * 2.2 + t * 3), sy - 110 - q * 520, 5 + 9 * (k % 3) / 2, stroke((210, 240, 255), 3, .6 * (1 - q) * ent))
        # kinaare andhere
        dk = clamp((d - 500) / 900) * .82
        if dk > 0:
            cx, cy = (560, 1000)
            c.drawRect(skia.Rect.MakeWH(W, H), skia.Paint(Shader=skia.GradientShader.MakeRadial(skia.Point(cx, cy), 1180, [col((0, 2, 8), 0), col((0, 2, 8), .12 * dk), col((0, 2, 8), dk)], [0, .5, 1])))
        self.over(c, t, sx, sy)
        if u0 < 1:
            c.restore()
        self.top(c, t, d, clamp(u0))
        K.captions(c, self.caps, t, y=1440, size=76)

    def floor(self, c, t, fl):
        b = skia.PathBuilder()
        b.moveTo(-20, H + 40)
        for x in range(-20, W + 41, 20):
            b.lineTo(x, fl + 60 + 26 * math.sin(x * .006 + 1) + 12 * math.sin(x * .021) + 5 * math.sin(x * .06))
        b.lineTo(W + 40, H + 40)
        b.close()
        c.drawPath(b.detach(), fill((0, 0, 0), shader=lin((0, fl), (0, fl + 620), (150, 134, 112), (70, 62, 58), (12, 12, 18))))
        r = random.Random(3)
        for _ in range(70):
            x, y, s = r.uniform(0, W), r.uniform(90, 560), r.uniform(4, 17)
            c.drawOval(skia.Rect.MakeXYWH(x, fl + y, s * 2.4, s), fill(r.choice([(186, 168, 140), (52, 46, 46), (110, 98, 86)]), .6))
        for k in range(5):                                                                # chhote jhinge (amphipod)
            x = (r.uniform(0, W) + 28 * t * (1 if k % 2 else -1)) % W
            y = fl + 120 + 70 * k + 5 * math.sin(t * 9 + k)
            c.drawArc(skia.Rect.MakeXYWH(x, y, 46, 30), 190, 200, False, stroke((255, 210, 190), 11, .85))
            for j in range(4):
                c.drawLine(x + 8 + j * 9, y + 12, x + 4 + j * 9 + 4 * math.sin(t * 20 + j), y + 26, stroke((240, 180, 160), 3, .8))
        v = t - self.land
        if 0 < v < 3:                                                                     # dhool
            for k in range(22):
                q = random.Random(k)
                s = 60 + 210 * out3(v / 2)
                c.drawCircle(590 + q.uniform(-1, 1) * 380 * out3(v / 1.4), fl + 40 - q.random() * 130 * out3(v), s * q.uniform(.4, .8), fill((170, 154, 130), .16 * clamp(1 - v / 3), 26))

    def over(self, c, t, sx, sy):
        L = self.L
        fade = lambda a, e, q=.3: smooth((t - a) / q) * smooth((e - t) / q)
        a = fade(L[2][0] + 1.5, L[2][1] + .4)
        if a > .01:
            text(c, 600, 1130, "सूरज की रोशनी ख़त्म", 72, (255, 214, 90), sw=9, a=a, scale=.9 + .1 * a)
        a = fade(L[4][0] + 1.4, L[4][1] + .3)
        if a > .01:
            text(c, 560, 1330, "असली तस्वीर: NOAA / IFE / URI", 28, (214, 228, 244), sw=4, a=.9 * a)
        a = fade(L[5][0] + 1.4, L[5][1] + .4)
        if a > .01:
            text(c, 620, 1290 - (self.S(t) - self.S(L[5][0] + 2.0)), "स्नेलफ़िश, 8,336 मीटर पर दिखी", 50, (255, 222, 228), sw=8, a=a)
        s, e = L[7]
        a = fade(s + (e - s) * .52, e + .4)
        if a > .01:                                                                       # dabaav ke teer
            for k in range(10):
                g = k * math.pi / 5
                pu = 30 * abs(math.sin(t * 5))
                r0 = 330 - pu
                x, y = sx - 10 + r0 * 1.02 * math.cos(g), sy - 10 + r0 * .84 * math.sin(g)
                c.save()
                c.translate(x, y)
                c.rotate(math.degrees(g) + 180)
                c.drawPath(K.poly([(-52, -11), (0, -11), (0, -29), (44, 0), (0, 29), (0, 11), (-52, 11)]), fill((255, 84, 64), .92 * a))
                c.restore()
            text(c, 590, 1240, "1,000 गुना दबाव", 96, (255, 96, 74), sw=11, a=a, scale=1 + .03 * math.sin(t * 10))
        s, e = L[8]
        a = smooth((t - s - .05) / .35) * smooth((e + .45 - t) / .35)
        if a > .01:
            card(c, "trieste", 590, 880 + 260 * (1 - out3((t - s) / .5)), 690 + 9 * (t - s), -3.2, a, "ट्रिएस्ट, जनवरी 1960", "असली तस्वीर: U.S. Navy")
        a = smooth((t - self.bagt - .35) / .3) * smooth((L[9][1] + .5 - t) / .3)
        if a > .01:
            text(c, 560, 975, "10,898 मीटर गहराई पर मिली", 56, (255, 255, 255), sw=9, a=a)
        a = smooth((t - L[10][1] - .25) / .4)
        if a > .01:
            text(c, 520, 965, "क्या आप यहाँ", 92, (255, 255, 255), sw=11, a=a, scale=.85 + .15 * a)
            text(c, 520, 1072, "उतरना चाहोगे?", 100, (255, 214, 40), sw=11, a=a, scale=.85 + .15 * a)

    def top(self, c, t, d, a):
        """gehrai ka meter"""
        if t < self.L[1][0]:
            q = smooth((t - .1) / .3)
            text(c, W / 2, 215, "दुनिया की", 66, (255, 255, 255), sw=9, a=q)
            text(c, W / 2, 305, "सबसे गहरी जगह", 100, (255, 226, 60), sw=11, a=q, scale=.9 + .1 * q)
            return
        a = smooth(a)
        K.rrect(c, 290, 158, 500, 158, 34, fill((4, 14, 30), .62 * a))
        K.rrect(c, 290, 158, 500, 158, 34, stroke((120, 214, 255), 4, .8 * a))
        s = f"{int(round(d)):,}"
        text(c, 540, 218, s, 104, (255, 255, 255), a=a)
        text(c, 540, 288, "मीटर नीचे", 38, (140, 220, 255), a=a)
        x, y0, y1 = 64, 420, 1330
        c.drawLine(x, y0, x, y1, stroke((255, 255, 255), 8, .28 * a))
        yp = lerp(y0, y1, d / DEEP)
        c.drawLine(x, y0, x, yp, stroke((120, 214, 255), 8, .95 * a))
        for m, nm in MARKS:
            ym, on = lerp(y0, y1, m / DEEP), d >= m - 5
            c.drawCircle(x, ym, 11, fill((255, 214, 40) if on else (190, 206, 224), a))
            text(c, x + 24, ym, nm, 29, (255, 224, 90) if on else (214, 226, 240), "l", sw=5, a=(.95 if on else .6) * a)
        glow(c, x, yp, 46, (120, 220, 255), .9 * a)
        c.drawPath(K.poly([(x - 34, yp - 17), (x - 8, yp), (x - 34, yp + 17)]), fill((255, 255, 255), a))


TAGS = ["samundar", "ocean facts", "mariana trench", "challenger deep", "documentary hindi", "titanic", "deep sea", "science hindi"]
TITLE = "दुनिया की सबसे गहरी जगह में क्या मिला? 😱🌊 #shorts"


def main():
    f = None if sys.argv[1] == "--stills" else Dive(int(os.environ.get("DOCU_SEED") or 7))
    if f is None:
        K.Film.mute = True
        f = Dive(7)
        ts = [float(x) for x in sys.argv[3].split(",")] if len(sys.argv) > 3 else np.linspace(.6, f.dur - .3, 20)
        print("dur", round(f.dur, 1), [(round(a, 1), round(b, 1)) for a, b in f.L])
        K.stills(f, list(ts), sys.argv[2], 5 if len(ts) > 8 else 4, 330 if len(ts) > 8 else 480)
        return
    K.render(f, sys.argv[1])
    print("✅", sys.argv[1], round(f.dur, 1), "s", E.TTS_USED)


if __name__ == "__main__":
    main()
