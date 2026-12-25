"""Kahani (JSON) -> toon video. Jagah/log/style/camera/transition sab seed se alag-alag.
    python stickman/toon_play.py story.json out.mp4 [--stills out.png]      Env: TOON_SEED
Kahani ka dhancha: toon_ai.SCHEMA dekho."""
import hashlib
import json
import math
import os
import random
import sys
from functools import lru_cache

import numpy as np
import skia

import fmtkit as K
import toon as T
from fmtkit import H, W, back, clamp, lerp, smooth, text
from toon import BM, EX, INK, P, POSE, SH, SW, dark, glow, light, line, oval, path, shape
from toon_world import ACC, PLACES, world

# ───────────── design: har video ek style
def mat(sat=1.0, con=1.0, add=(0, 0, 0), mul=(1, 1, 1)):
    lr, lg, lb = .3, .59, .11
    rows = []
    for i in range(3):
        base = [(1 - sat) * l for l in (lr, lg, lb)]
        base[i] += sat
        rows += [v * con * mul[i] for v in base] + [0, (.5 - .5 * con) + add[i]]
    return rows + [0, 0, 0, 1, 0]


STYLES = {
    "pop": dict(m=mat(1.18, 1.06), over=None, hi=(255, 214, 40), tr="punch", card="stack"),
    "comic": dict(m=mat(1.35, 1.16), over="dots", hi=(255, 232, 60), tr="panel", card="burst", limb=30),
    "noir": dict(m=mat(.28, 1.22, (.02, .0, -.03), (1.08, .98, .84)), over="grain", hi=(255, 176, 60), tr="iris", card="strip", limb=22),
    "pastel": dict(m=mat(.98, .90, (.08, .06, .07)), over="paper", hi=(255, 140, 160), tr="wipe", card="stack", skin="warm", head=1.06),
    "neon": dict(m=mat(1.4, 1.18, (-.03, -.05, .06), (1.0, .86, 1.18)), over="scan", hi=(90, 255, 230), tr="slide", card="glow"),
    "retro": dict(m=mat(.62, 1.04, (.06, .03, -.05), (1.06, .98, .82)), over="film", hi=(255, 200, 90), tr="iris", card="strip", skin="warm"),
    "manga": dict(m=mat(0.0, 1.3, (.03, .03, .03)), over="dots", hi=(255, 80, 80), tr="panel", card="burst", limb=21, head=.96),
    "sunset": dict(m=mat(1.12, 1.08, (.03, .0, .0), (1.1, .95, .92)), over=None, hi=(255, 236, 120), tr="slide", card="stack", skin="tan"),
    "crayon": dict(m=mat(1.05, .94, (.05, .05, .03)), over="paper", hi=(255, 214, 60), tr="wipe", card="burst", font=K.KALAM, skin="tan", limb=28, head=1.04),
}


@lru_cache(maxsize=8)
def overlay(kind):
    rng = np.random.default_rng(3)
    a = np.zeros((H, W, 4), np.uint8)
    yy, xx = np.mgrid[0:H, 0:W]
    if kind == "dots":
        u, v = (xx + yy) / 11.3, (xx - yy) / 11.3
        a[..., 3] = np.where((np.cos(u * math.pi / 1.0) * np.cos(v * math.pi / 1.0)) > .55, 34, 0)
    elif kind == "scan":
        a[..., 3] = np.where(yy % 6 < 2, 34, 0)
    else:
        n = rng.normal(0, 1, (H // 2, W // 2)).repeat(2, 0).repeat(2, 1)
        a[..., 3] = np.clip(np.abs(n) * (16 if kind != "film" else 22), 0, 60)
        a[..., :3] = np.where(n[..., None] > 0, 255, 0)
        a[..., :3] = (a[..., :3].astype(np.uint16) * a[..., 3:4] // 255).astype(np.uint8)
    return skia.Image.fromarray(a, colorType=skia.kRGBA_8888_ColorType, copy=True)


# ───────────── log: type -> naya chehra
SKIN = {"white": [(250, 250, 253)], "warm": [(255, 224, 196), (250, 208, 172), (236, 184, 146)], "tan": [(240, 190, 150), (214, 156, 116), (186, 126, 92), (250, 210, 176)]}
VOICE = {"man": "m", "woman": "f", "boy": "kid_m", "girl": "kid_f", "oldman": "old_m", "oldwoman": "old_f"}
HAIRC = [(48, 32, 36), (72, 46, 36), (40, 30, 50), (96, 58, 40)]
ROLE = {"anchor": dict(hair="side", hc=(40, 30, 40), fit="tee", tie=(214, 50, 56), top=(44, 66, 140), bot=(36, 44, 80), stache=True),
        "reporter": dict(hair="pony", hc=(52, 34, 40), fit="dress", top=(240, 70, 140), bot=(240, 70, 140), scarf=(255, 214, 60), cap=(255, 214, 60)),
        "police": dict(hair="police", fit="police", top=(190, 160, 110), bot=(190, 160, 110), stache=True), "doctor": dict(fit="coat", glasses=True),
        "chef": dict(hair="chef", fit="apron"), "boss": dict(tie=(214, 60, 60), glasses=True, fat=1.25, hair="bald", fit="tee", stache=True, top=(56, 66, 104), bot=(44, 50, 80)), "teacher": dict(glasses=True),
        "groom": dict(fit="kurta", top=(236, 206, 130)), "ghost": dict(hair="messy", hc=(150, 176, 214), fit="kurta", stache=False, beard=False, skin=(214, 236, 255), top=(176, 206, 240), bot=(176, 206, 240)),
        "alien": dict(skin=(150, 226, 140), hair="none", top=(110, 80, 170), bot=(80, 60, 130), antenna=True),
        "robot": dict(skin=(196, 208, 224), hair="none", top=(120, 140, 170), bot=(90, 104, 130), antenna=True, stache=False, beard=False), "villager": dict(fit="kurta", stache=True),
        "bride": dict(saree=(250, 206, 90), top=(206, 40, 60), bot=(206, 40, 60), hair="bun", bindi=True, ear=True), "king": dict(onhead="1F451", fit="kurta", stache=True, top=(150, 40, 90))}


def make_look(typ, role, rnd, st, used):
    typ = typ if typ in VOICE else "man"
    fem = typ in ("woman", "girl", "oldwoman")
    pool = {"man": ["messy", "side", "curly", "spiky", "cap", "bald"], "boy": ["messy", "spiky", "curly", "cap"], "oldman": ["bald", "side"],
            "woman": ["bun", "long", "pony", "bob"], "girl": ["pony", "bob", "long"], "oldwoman": ["bun", "scarf"]}[typ]
    pool = [h for h in pool if h not in used["hair"]] or pool
    cols = [c for c in ACC if c not in used["col"]] or ACC
    top, other = rnd.choice(cols), rnd.choice(ACC)
    lk = dict(hair=rnd.choice(pool), hc=(196, 194, 204) if typ.startswith("old") else rnd.choice(HAIRC), top=top, cap=other, scarf=other,
              bot=rnd.choice([(58, 76, 128), (70, 62, 90), (96, 78, 66), (50, 60, 74)]), skin=rnd.choice(SKIN[st.get("skin", "white")]),
              limb=st.get("limb", 25), head=st.get("head", 1.0) * (1.08 if typ in ("boy", "girl") else 1.0),
              fat=rnd.choice([1, 1, 1.12, 1.28]) if not fem else rnd.choice([1, 1, 1.1]), size={"boy": .74, "girl": .74}.get(typ, rnd.uniform(.94, 1.04)))
    if fem and typ != "girl" and rnd.random() < (.9 if typ == "oldwoman" else .5):
        lk.update(saree=other, bindi=True, bot=top)
    else:
        lk["fit"] = rnd.choice(["tee", "stripe", "hood", "kurta"] if not fem else ["dress", "kurta", "stripe", "hood"])
    if fem:
        lk["ear"] = rnd.random() < .6
    elif typ in ("man", "oldman"):
        lk["stache"] = rnd.random() < (.7 if typ == "oldman" else .3)
        lk["beard"] = not lk["stache"] and rnd.random() < .25
    lk["glasses"] = rnd.random() < (.5 if typ.startswith("old") else .15)
    ov = dict(ROLE.get(role, {}))
    if fem:
        ov.pop("stache", 0), ov.pop("hair", 0) if role in ("boss", "ghost") else 0
        if ov:
            lk.pop("saree", 0) if "saree" not in ov else 0
    lk.update(ov)
    if role in ("anchor", "reporter"):                                                    # news ke pakke kirdaar: har video mein wahi
        lk.update(size=1.0, fat=1, beard=False, glasses=role == "anchor", saree=None, bindi=role == "reporter", ear=role == "reporter")
    if lk.get("fit") == "coat" or lk.get("tie"):
        lk["beard"] = False
    used["hair"].add(lk["hair"])
    used["col"].add(top)
    return lk


# ───────────── player
SFX_OK = {"pop", "boing", "whoosh", "splat", "thud", "sparkle", "ding", "trombone", "crunch", "gulp", "tiptoe", "clap", "ring", "snore", "rise", "fall",
          "tick", "beep", "vineboom", "scratch", "buzz", "fanfare", "drumroll", "rimshot"}
DO = {"none", "enter", "exit", "walk", "run", "jump", "dance", "shake", "fall", "float", "spin", "grow", "shrink", "vanish", "appear", "sleep", "sneak", "bow"}
DO_SFX = {"jump": "boing", "fall": "thud", "vanish": "sparkle", "appear": "sparkle", "grow": "rise", "shrink": "fall", "spin": "whoosh", "run": "step", "sneak": "tiptoe", "sleep": "snore"}
AURA = {"red": (255, 70, 60), "blue": (80, 150, 255), "green": (90, 230, 120), "gold": (255, 206, 80), "purple": (180, 100, 255), "white": (255, 255, 255)}
LIT = {"day": ((255, 236, 200), (80, 70, 130)), "evening": ((255, 190, 130), (70, 40, 110)), "night": ((140, 160, 255), (24, 18, 70))}
T.LIGHT.update({"t_" + k: v for k, v in LIT.items()})


def motion(do, q, D, late, side, t):
    """-> dx, dy, rot, scale(x, y), alpha, walk"""
    dx = dy = rot = 0.0
    sx = sy = al = 1.0
    wk = None
    if do == "enter":
        u = clamp(q / .95)
        dx, wk = side * 900 * (1 - smooth(u)), (q * 13 if u < 1 else None)
    elif do == "exit":
        u = clamp((q - max(0, D - 1.0)) / .9) if late is None else clamp(late / .8)
        dx, wk = side * 1000 * u * u, (t * 13 if u > 0 else None)
    elif do == "walk":
        dx, wk = lerp(-130, 130, q / max(D, .1)), t * 9
    elif do == "run":
        dx, wk, rot = lerp(-240, 240, q / max(D, .1)), t * 19, 7
    elif do == "sneak":
        dx, wk, rot = lerp(-150, 150, q / max(D, .1)), t * 5, 10
    elif do == "jump":
        v = abs(math.sin(q * 5.2)) if q < 2.4 else 0
        dy, sy = -230 * v, 1 + .06 * v - .07 * (v < .12)
    elif do == "dance":
        dy, rot, dx = -46 * abs(math.sin(t * 7)), 9 * math.sin(t * 7), 34 * math.sin(t * 3.5)
    elif do == "shake":
        dx, rot = 9 * math.sin(t * 58), 1.5 * math.sin(t * 47)
    elif do == "fall":
        u = clamp((q - .1) / .34)
        rot, dy, dx = 88 * u * u, -70 * u, -430 * u
        rot += 5 * math.sin((q - .44) * 24) * math.exp(-(q - .44) * 6) if q > .44 else 0
    elif do == "sleep":
        rot, dy, dx, sy = 88, -70, -430, 1 + .015 * math.sin(t * 2.4)
    elif do == "float":
        u = smooth(q / .9)
        dy, rot = -u * (290 + 36 * math.sin(t * 2.1)), u * 9 * math.sin(t * 1.3)
    elif do == "spin":
        sx = math.cos(q * 11) if q < 1.7 else 1.0
        sx = math.copysign(max(abs(sx), .12), sx)
    elif do == "grow":
        sx = sy = 1 + .55 * back((q - .1) / .5) * .62 if q > .1 else 1
    elif do == "shrink":
        sx = sy = 1 - .62 * K.out3((q - .1) / .4) if q > .1 else 1
    elif do in ("vanish", "appear"):
        u = clamp((q - .1) / .45)
        al = 1 - u if do == "vanish" else u
        sx = 1 + .3 * math.sin(u * math.pi)
    elif do == "bow":
        rot = 26 * math.sin(clamp(q / 1.4) * math.pi)
    return dx, dy, rot, sx, sy, al, wk


class ToonFilm(K.Film):
    music_gain = .22

    def __init__(self, story, seed=1, style=None):
        super().__init__(seed)
        self.st, rnd = story, random.Random(seed)
        self.sname = style if style in STYLES else story.get("style") if story.get("style") in STYLES else rnd.choice(list(STYLES))
        self.S, self.rnd = STYLES[self.sname], rnd
        used = dict(hair=set(), col=set())
        self.look = {n: make_look(c.get("type"), c.get("role"), rnd, self.S, used) for n, c in story["cast"].items()}
        self.vo = {n: c.get("voice") or VOICE.get(c.get("type"), "m") for n, c in story["cast"].items()}
        nv = "f" if story.get("narrator") == "f" else "m"
        self.shots, t, last = [], 0.0, None
        cams = ["push", "two", "low", "drift", "close"]
        for i, s in enumerate(story["shots"]):
            by = s.get("by") if s.get("by") in self.vo else None
            self.voice_key = self.vo[by] if by else nv
            e = self.say(t + .1, s["say"], s.get("emo"))
            th = s.get("then") or {}
            hold = (.95 if th else .14) + (2.3 if i == len(story["shots"]) - 1 else 0)
            cam = s.get("cam") if s.get("cam") in cams + ["wide"] else rnd.choice([x for x in cams if x != last])
            if i == 0:
                cam = "push"
            last = cam
            sh = dict(s, a=t, e=e, b=e + hold, by=by, cam=cam, i=i, then=th, wseed=int(hashlib.md5(f"{seed}{s['place']}".encode()).hexdigest()[:6], 16))
            self.shots.append(sh)
            self.sound(sh)
            t = e + hold
        self.dur = t
        for s in self.shots:                                                              # pehle hi bana lo (cache)
            world(s["place"], s["time"], s["wseed"])

    def sound(self, s):
        a, e, th = s["a"], s["e"], s["then"]
        self.hit(a, "vineboom" if s["i"] == 0 else "whoosh", .6 if s["i"] == 0 else .26)
        for w in s["who"]:
            if w.get("do") in DO_SFX:
                self.hit(a + .15, DO_SFX[w["do"]], .4)
        if th:
            self.hit(e + .04, th.get("sfx") if th.get("sfx") in SFX_OK else "ding" if th.get("text") else "pop", .8)
            for d in (th.get("do") or {}).values():
                if d in DO_SFX:
                    self.hit(e + .12, DO_SFX[d], .6)

    amp = T.LieMeter.amp
    dust = T.LieMeter.dust

    # ── kirdaaron ki jagah
    def slots(self, n):
        return {1: [(900, 1620, 1.0)], 2: [(640, 1620, .96), (1160, 1620, .96)], 3: [(565, 1590, .78), (900, 1660, .80), (1235, 1590, .78)],
                4: [(500, 1560, .72), (770, 1660, .74), (1040, 1560, .72), (1310, 1660, .74)]}[clamp(n, 1, 4)]

    def person(self, c, s, w, slot, side, t, q, late, amp, n):
        x, y, sc = slot
        lk, th = self.look[w["id"]], s["then"]
        nm = w["id"]
        on = late > 0
        ex = (th.get("ex") or {}).get(nm) if on else None
        ex = ex or w["ex"]
        pose, p2 = w["pose"], (th.get("pose") or {}).get(nm)
        pz = T.mixp(pose, p2, late / .22) if on and p2 in POSE else T.mixp("stand", pose, (q - .1) / .28)
        d2 = (th.get("do") or {}).get(nm)
        side_ = side or (-1 if self.seed % 2 else 1)
        lie = lambda d, v: v * sc * lk.get("size", 1) * (-1 if side > 0 else 1) if d in ("fall", "sleep") else v
        dx, dy, rot, sx, sy, al, wk = motion(w["do"], q, s["b"] - s["a"], None, side_, t)
        dx = lie(w["do"], dx)
        if on and d2 in DO:
            if d2 not in ("grow", "shrink", "vanish"):
                dx2, dy2, rot, sx, sy, al, wk = motion(d2, late, 1.0, late, side_, t)
                dx, dy = dx + lie(d2, dx2), dy2 - (90 * w["n"] if d2 == "fall" else 0)
            else:
                _, _, _, kx, ky, al, _ = motion(d2, late, 1.0, late, side_, t)
                sx, sy = sx * kx, sy * ky
        if s["i"] == 0 and dy < 0 and n:                                                  # pehle shot mein upar title hai
            dy *= .38
        fx = dict(w.get("fx") or {})
        fx.update((th.get("fx") or {}).get(nm) or {} if on else {})
        k = sc * lk.get("size", 1) * clamp(float(fx.get("size", 1) or 1), .3, 1.7)
        al *= clamp(float(fx.get("alpha", 1) or 1), .15, 1)
        if dy < -20 and abs(rot) < 40:                                                    # hawa mein: zameen par chhaya
            f = clamp(1 + dy / 700, .4, 1)
            c.drawOval(skia.Rect.MakeLTRB(x + dx - 150 * k * f, y - 14, x + dx + 150 * k * f, y + 22), P((10, 4, 30), .5 * f, 8))
        spk = s["by"] == nm
        lookx = (0 if n == 1 else (1 if side < 0 else -1) * .75)
        if n == 3 and side == 0:
            lookx = .5 * math.sin(t * 1.3)
        flip = side > 0
        looky = -.6 if fx.get("meter") and not spk and n == 1 else 0
        if flip:
            lookx = -lookx
        lk = dict(lk)
        if s["place"] == "space" and lk.get("skin") and not lk.get("antenna"):
            lk["helmet"] = True
        if fx.get("old"):
            lk["hc"] = (226, 224, 230)
        if fx.get("head"):
            lk["icon"] = fx["head"]
        X, Y = x + dx, y + dy
        hy = Y - 720 * k * abs(sy)                                                                  # sir ka beech
        clones = int(clamp(int(fx.get("clones", 0) or 0), 0, 6))
        if fx.get("aura") in AURA and al > .1:
            for r_ in (520, 330):
                glow(c, X, Y - 480 * k, r_ * k * (1 + .06 * math.sin(t * 6)), AURA[fx["aura"]], .7)

        def one(X, Y, k, al, sd):
            lay = al < .99
            if lay:
                c.saveLayerAlpha(None, int(255 * al))
            c.save()
            c.translate(X, Y)
            c.rotate(rot * (-1 if flip else 1))
            c.scale(sx, sy)

            def hold(cc, hs):
                if w.get("prop"):
                    (hx, hyy), an, _, _ = hs[1]
                    K.icon(cc, w["prop"], hx + 26 * math.cos(an), hyy - 66, 170, rot=5 * math.sin(t * 3))
            T.actor(c, 0, 0, k, lk, ex, pz, t + sd, (lookx, looky), amp if spk and not on else None, "t_" + s["time"], wk, flip, sd, hold, shadow=dy > -20 and abs(rot) < 40)
            if lk.get("antenna"):
                for d in (-1, 1):
                    line(c, [(d * 60 * k, -890 * k), (d * 100 * k, (-1000 + 14 * math.sin(t * 5 + d)) * k)], 12 * k)
                    oval(c, d * 100 * k, (-1006 + 14 * math.sin(t * 5 + d)) * k, 22 * k, 22 * k, (255, 220, 90), 6 * k)
            if fx.get("onhead") or lk.get("onhead"):
                K.icon(c, fx.get("onhead") or lk["onhead"], 0, -940 * k, 210 * k, rot=3 * math.sin(t * 3))
            c.restore()
            if lay:
                c.restore()
        for j in range(clones):
            u = back((q - .15 - j * .08) / .3)
            if u > 0:
                one(X + (1 if j % 2 else -1) * (150 + 110 * (j // 2)) * u, Y - 50 - 34 * (j // 2), k * .86, al, j + 3)
        one(X, Y, k, al, w["n"])
        if fx.get("think"):
            self.think(c, X + (150 if side <= 0 else -150) * k, hy - 300 * k * abs(sy), fx["think"], (.72 if s["i"] == 0 else 1) * back((q - .25) / .35), t, -1 if side <= 0 else 1)
        m = fx.get("meter")
        if m:
            n0, n1 = m["n"], m.get("to", m["n"])
            u = clamp(late / .55)
            v = int(round(lerp(n0, n1, u if abs(n1 - n0) > 1 else (1 if on else 0))))
            self.meter(c, X, hy - 300 * k, v, m.get("label", ""), .84 * back((q - .1) / .3), math.exp(-late * 4) if on and n1 != n0 else 0, t)
        return X, hy, k

    def meter(self, c, x, y, v, label, s, pop, t):
        if s <= .02:
            return
        self.my = c.getTotalMatrix().mapXY(x, y).y()                                       # parde par kahan hai (bada shabd isse bachega)
        tx = T.inr(v) if v >= 0 else "-" + T.inr(-v)
        cc = self.S["hi"] if self.sname in ("neon", "comic") else (255, 92, 84)
        s *= 1 + .35 * pop
        w = K.width(tx, 104) + 70
        c.save()
        c.translate(x, y + 5 * math.sin(t * 2.4))
        c.scale(s, s)
        glow(c, 0, 0, 250 + 170 * pop, cc, .5 + .4 * pop)
        K.rrect(c, -w / 2, -62, w, 124, 26, P((24, 8, 22), .84))
        K.rrect(c, -w / 2, -62, w, 124, 26, K.stroke(cc, 7))
        text(c, 0, 4, tx, 104, light(cc, .15), sw=2, sc=(60, 6, 14))
        text(c, 0, -98, label, 52, (255, 224, 110), sw=8, sc=(40, 8, 20))
        c.restore()

    def think(self, c, x, y, hx, s, t, d):
        if s <= .02:
            return
        c.save()
        c.translate(x, y + 6 * math.sin(t * 2))
        c.scale(s, s)
        pts = [(math.cos(a) * (168 + 16 * (i % 2)), math.sin(a) * (132 + 16 * (i % 2))) for i, a in enumerate(np.linspace(0, 6.283, 15)[:-1])]
        for k, r_ in ((1, 26), (2, 15)):
            oval(c, d * (110 + 34 * k), 118 + 44 * k, r_, r_, (255, 255, 255), 7)
        shape(c, path(pts, curve=True), (255, 255, 255), 8, (232, 236, 250))
        K.icon(c, hx, 0, 0, 190, rot=4 * math.sin(t * 3))
        c.restore()

    # ── ek shot
    def scene(self, c, s, t):
        q, late, D = t - s["a"], t - s["e"], s["b"] - s["a"]
        u, amp = clamp(q / D), self.amp(t)
        who = s["who"]
        n = len(who)
        sl = self.slots(max(n, 1))
        foc = next((i for i, w in enumerate(who) if w["id"] == s["by"]), None)
        if foc is None:
            foc = n // 2 if n != 2 else None
        fx_, fy, fk = (sl[foc] if foc is not None and n else ((sl[0][0] + sl[-1][0]) / 2, 1620, .96)) if n else (900, 1500, 1)
        hy = fy - 720 * fk * (self.look[who[foc]["id"]].get("size", 1) if n and foc is not None else 1)
        mid = (sl[0][0] + sl[-1][0]) / 2
        fly = 190 if any(w["do"] == "float" or (s["then"].get("do") or {}).get(w["id"]) == "float" for w in who) else 0
        big = any(w["do"] == "grow" or (s["then"].get("do") or {}).get(w["id"]) == "grow" for w in who)
        cam, y0 = s["cam"], s.get("y0") or (1000 if s["i"] == 0 else 820)
        zc = s["zoom"] if s.get("zoom") else 1.42 if n == 1 else 1.10 if n == 2 else 1.02
        if n == 2 and cam == "close" and (s["then"] or not s["by"] or any(w["fx"] and w["id"] != s["by"] for w in who)):
            cam = "push"
        if n > 2:
            cam = "wide"
        if big or fly or any((w.get("fx") or {}).get("clones") for w in who):
            cam = "wide" if cam in ("close", "push") or n > 1 else cam
        A = {"push": ((mid, 960, 1.0), (lerp(mid, fx_, .8 if n == 1 else .1), None, zc)), "two": ((mid, 940, 1.02), (mid, 930, 1.08)), "low": ((mid - 40, 1010, 1.14), (mid + 40, 980, 1.16)),
             "drift": ((mid - 90, 960, 1.05), (mid + 90, 950, 1.05)), "close": ((fx_, None, zc if n == 1 else 1.4), (fx_, None, zc * 1.1 if n == 1 else 1.5)), "wide": ((mid, 960, 1.0), (mid, 950, 1.03 if n < 3 else 1.0))}[cam]
        if n == 2 and cam in ("low", "drift"):
            A = ((mid - 24, 960, 1.02), (mid + 24, 950, 1.04))
        pts = [(x, hy + (960 - y0) / z if y is None else y, z) for x, y, z in A]
        if s["i"] == 0 and not s.get("zoom"):
            pts = [(mid, hy + (960 - 1010) / z, z) for z in ((1.1, 1.24) if n == 1 else (1.0, 1.04) if n == 2 else (1.0, 1.0))]
        hard = any(d in ("fall", "jump") for d in (s["then"].get("do") or {}).values()) or s["then"].get("sfx") in ("vineboom", "thud", "splat")
        c.save()
        T.LieMeter.cam(self, c, None, pts[0], pts[1], smooth(u), t, 16 * math.exp(-late * 6) if hard and late > 0 else 0)
        c.drawImageRect(world(s["place"], s["time"], s["wseed"]), skia.Rect.MakeWH(SW, SH), skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear))
        self.weather(c, s, t, q)
        order = sorted(range(n), key=lambda i: sl[i][1])
        for i in order:
            side = 0 if n == 1 or (n == 3 and i == 1) else (-1 if sl[i][0] < 900 else 1)
            self.person(c, s, dict(who[i], n=i), sl[i], side, t, q, late, amp, n)
        c.restore()

    def words(self, c, s, t):
        q, late = t - s["a"], t - s["e"]
        if s.get("card"):
            a = clamp((s["a"] + 1.5 - t) / .25)
            w = K.width(s["card"], 66) + 70
            x = lerp(-w, 0, K.out3(q / .3))
            K.rrect(c, x - 30, 262, w + 30, 104, 18, P((20, 14, 34), .88 * a))
            text(c, x + 34, 316, s["card"], 66, self.S["hi"], "l", a=a)
        th = s["then"].get("text")
        if th and late > 0:
            y = 400 - 30 * clamp(late)
            if any(w["fx"].get("meter") for w in s["who"]):
                my = getattr(self, "my", 700)
                y = min(y, my - 250) if my > 400 else 1290
            text(c, W / 2, y, th, K.fit(th, 150, 940), self.S["hi"], sw=16, sc=INK, scale=back(late / .24), rot=-4, font=self.S.get("font", K.HIND))

    def weather(self, c, s, t, q):
        rnd = random.Random(7)
        if s.get("weather") == "rain":
            for _ in range(130):
                x, v = rnd.random() * SW, rnd.uniform(1500, 2300)
                y = (rnd.random() * SH + t * v) % SH
                line(c, [(x - y * .12, y), (x - y * .12 - 9, y + 74)], 5, (190, 220, 255), .55)
        elif s.get("weather") == "snow":
            for _ in range(90):
                y = (rnd.random() * SH + t * rnd.uniform(120, 260)) % SH
                c.drawCircle((rnd.random() * SW + 40 * math.sin(t + y / 90)), y, rnd.uniform(5, 13), P((255, 255, 255), .9))
        elif s.get("weather") == "storm" and (t * 1.0 % 1.7) < .12:
            c.drawRect(skia.Rect.MakeWH(SW, SH), P((255, 255, 255), .5))
        else:
            self.dust(c, t)
        if s.get("fall"):
            for k in range(16):
                y = (rnd.random() * 2200 + max(0, q - .1) * rnd.uniform(520, 820)) - 2200
                y = (y + 2200) % 2200 - 180
                if q > .2:
                    K.icon(c, s["fall"], 300 + rnd.random() * 1200, y, rnd.uniform(90, 150), rot=t * 70 * (1 if k % 2 else -1), a=clamp((q - .2) / .3))

    def draw(self, c, t):
        s = next((x for x in self.shots if t < x["b"]), self.shots[-1])
        q, tr = t - s["a"], self.S["tr"]
        paint = skia.Paint(ColorFilter=skia.ColorFilters.Matrix(self.S["m"]))
        c.saveLayer(None, paint)
        L = .26
        pre = self.shots[s["i"] - 1] if s["i"] and q < L and tr != "punch" else None
        if pre:
            v = K.out3(q / L)
            c.save()
            if tr == "slide":
                c.translate(-W * v, 0)
            self.scene(c, pre, s["a"] - .001)
            c.restore()
            c.save()
            if tr == "slide":
                c.translate(W * (1 - v), 0)
            elif tr == "iris":
                c.clipPath(skia.PathBuilder().addCircle(W / 2, 850, 40 + 1200 * v).detach(), True)
            elif tr == "wipe":
                x = lerp(-500, W + 500, v)
                c.clipPath(path([(-900, 0), (x + 250, 0), (x - 250, H), (-900, H)]), True)
            elif tr == "panel":
                k = lerp(.3, 1, back(q / L))
                c.translate(W / 2, H / 2)
                c.scale(k, k)
                c.rotate(-6 * (1 - v))
                c.translate(-W / 2, -H / 2)
                c.drawRect(skia.Rect.MakeLTRB(-26, -26, W + 26, H + 26), P((255, 255, 255)))
                c.clipRect(skia.Rect.MakeWH(W, H))
            self.scene(c, s, t)
            c.restore()
        else:
            c.save()
            if tr == "punch":
                k = 1 + .07 * (1 - K.out3(q / .22))
                c.translate(W / 2, H / 2)
                c.scale(k, k)
                c.translate(-W / 2, -H / 2)
            self.scene(c, s, t)
            c.restore()
        c.restore()
        ov = self.S["over"]
        if ov:
            jx, jy = ((int(t * 12) * 37) % 60, (int(t * 12) * 53) % 60) if ov in ("grain", "film") else (0, 0)
            c.drawImageRect(overlay(ov), skia.Rect.MakeXYWH(-jx, -jy, W + 60, H + 60))
        if ov == "film":
            c.drawRect(skia.Rect.MakeWH(W, H), P((0, 0, 0), .06 * (.5 + .5 * math.sin(t * 31))))
        self.words(c, s, t)
        if s["i"] == 0:
            self.hook(c, t, q)
        font = self.S.get("font", K.HIND)
        K.captions(c, self.caps, t, y=1490, size=80 if font == K.HIND else 84, hi=self.S["hi"], font=font)
        v = t - (self.shots[-1]["e"] + 1.0)
        if v > 0 and self.st.get("end"):
            ls = K.wrap(self.st["end"], 92, 900, font)
            for i, l in enumerate(ls):
                text(c, W / 2, 1450 + i * 116, l, 92, self.S["hi"], sw=15, sc=INK, scale=back((v - i * .1) / .3), rot=-2, font=font)
        # OpenMoji ka credit video par nahi, description mein jaata hai (toon_auto.py)

    def hook(self, c, t, q):
        ls, font, hi, kind = self.st["hook"][:2], self.S.get("font", K.HIND), self.S["hi"], self.S["card"]
        out = clamp((self.shots[0]["b"] - t) / .15)
        y = 270
        if kind == "burst":
            k = back(q / .3) * out
            c.save()
            c.translate(W / 2, y + 62)
            c.scale(k, k)
            c.rotate(-3)
            pts = [(math.cos(a) * (560 if i % 2 else 470), math.sin(a) * (235 if i % 2 else 178)) for i, a in enumerate(np.linspace(0, 6.283, 37)[:-1])]
            shape(c, path(pts), hi if self.sname != "manga" else (255, 255, 255), 10, hi if self.sname != "manga" else (240, 240, 240))
            for i, l in enumerate(ls):
                text(c, 0, -58 + i * 122, l, K.fit(l, 112, 800, font), (24, 18, 36) if i == 0 else (206, 30, 50), font=font)
            c.restore()
            return
        for i, l in enumerate(ls):
            k, sz = back((q - i * .18) / .3) * out, K.fit(l, 118 if i == 0 else 144, 960, font)
            yy = y + i * 140
            if kind == "strip":
                w = (K.width(l, sz, font) + 80) * clamp((q - i * .18) / .25) * out
                c.save()
                c.translate(W / 2, yy)
                c.rotate(-2.5)
                c.drawRect(skia.Rect.MakeXYWH(-w / 2, -sz * .56, w, sz * 1.12), P((16, 12, 22) if i == 0 else hi, .95))
                c.restore()
                text(c, W / 2, yy, l, sz, (255, 255, 255) if i == 0 else (20, 14, 24), a=k and clamp(k), rot=-2.5, font=font)
            else:
                if kind == "glow":
                    text(c, W / 2, yy, l, sz, (255, 60, 200) if i == 0 else (30, 200, 255), sw=26, sc=(255, 60, 200) if i == 0 else (30, 160, 255), a=.35, scale=k, font=font)
                text(c, W / 2, yy, l, sz, (255, 255, 255) if i == 0 else hi, sw=14, sc=INK, scale=k, rot=-2, font=font)


def stills(film, out, per=1, cols=6, wd=360):
    ts = []
    for s in film.shots:
        ts += [s["a"] + .6 * (s["e"] - s["a"])] + ([s["e"] + .5] if s["then"] and per > 1 else [])
    K.stills(film, ts + [film.dur - .3], out, cols, wd)


if __name__ == "__main__":
    import toon_ai
    st = toon_ai.normal(json.loads(open(sys.argv[1]).read())) if sys.argv[1].endswith(".json") else toon_ai.normal(toon_ai.BANK[int(sys.argv[1])])
    seed = int(os.environ.get("TOON_SEED") or 1)
    if "--stills" in sys.argv:
        K.Film.mute = True
        f = ToonFilm(st, seed, os.environ.get("TOON_STYLE"))
        stills(f, sys.argv[-1], 2)
    else:
        f = ToonFilm(st, seed, os.environ.get("TOON_STYLE"))
        K.render(f, sys.argv[2])
    print(st["title"], f.sname, round(f.dur, 1))
