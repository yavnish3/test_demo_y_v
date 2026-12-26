"""Stickman silent-comedy engine v2: story JSON -> Shorts video (1080x1920).
Koi dialogue nahi — sirf expressions, expression-awaazein, cartoon SFX, music.
Characters (1-2), scenes, ~40 actions, props (OpenMoji 4000+ / AI / built-in).

    .venv/bin/python engine.py stories/aakhri_samosa.json out/video.mp4
    .venv/bin/python engine.py stories/aakhri_samosa.json --preview
"""
import argparse
import asyncio
import glob
import hashlib
import json
import math
import os
import random
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

import props as PR

ROOT = Path(__file__).resolve().parent

OUT = ROOT / "out"
CACHE = ROOT / "cache"
W, H, FPS, S = 1080, 1920, 30, 2
GROUND = 1500
SR = 44100
DUR = 30.0

HEAD_R, NECK, TORSO, SHOULDER = 95, 18, 230, 200
UPPER, LOWER, THIGH, SHIN = 140, 135, 150, 150
LINE = 15
INK = (25, 25, 25)

TABLE_X = 560
BED_HIP = (430.0, 1268.0)      # bed pe letne pe hip yahan (bedroom scenes)
BED_STAND_X = 470              # bed ke saamne khade hone ki jagah
TREAD_X = 290                  # gym treadmill pe khade hone ki jagah
HOME_A, HOME_B = 340, 830
PROP_ON_TABLE = (790.0, 1128.0)
GLASS_ON_TABLE = (960.0, 1125.0)


def _find_font():
    env = os.environ.get("STICKMAN_FONT")
    if env:
        return env, 0
    own = Path(__file__).resolve().parent / "fonts" / "Hind-Bold.ttf"   # Hindi + English dono (Noto Devanagari
    if own.exists():                                                       # mein English nahi -> CI pe dabbe □□)
        return str(own), 0
    if Path("/System/Library/Fonts/Kohinoor.ttc").exists():
        return "/System/Library/Fonts/Kohinoor.ttc", 3
    for pat in ("/usr/share/fonts/**/NotoSansDevanagari-Bold.ttf", "/usr/share/fonts/**/NotoSansDevanagari*Bold*.ttf",
                "/usr/share/fonts/**/*Devanagari*Bold*.tt*", "/usr/share/fonts/**/*Devanagari*.tt*"):
        hits = sorted(glob.glob(pat, recursive=True))
        if hits:
            return hits[0], 0
    raise SystemExit("Devanagari font nahi mila (Linux: sudo apt install fonts-noto-core)")


FONT, FONT_IDX = _find_font()
_FONTS = {}


def font(size):
    size = max(8, int(size))
    if size not in _FONTS:
        _FONTS[size] = ImageFont.truetype(FONT, size, index=FONT_IDX)
    return _FONTS[size]


# ═════════════════════════ keyframe tracks ═════════════════════════
def ease(u, kind):
    u = min(1.0, max(0.0, u))
    if kind == "lin":
        return u
    if kind == "in":
        return u * u
    if kind == "out":
        return 1 - (1 - u) ** 2
    if kind == "back":
        c = 2.2
        return 1 + (c + 1) * (u - 1) ** 3 + c * (u - 1) ** 2
    if kind == "step":
        return 1.0 if u >= 1 else 0.0
    return u * u * (3 - 2 * u)


class Tracks:
    def __init__(self, defaults):
        self.k = {n: [(0.0, v, "io")] for n, v in defaults.items()}

    def get(self, name, t):
        keys = self.k[name]
        if t <= keys[0][0]:
            return keys[0][1]
        for (t0, v0, _), (t1, v1, e) in zip(keys, keys[1:]):
            if t < t1:
                if t1 == t0:
                    return v1
                return v0 + (v1 - v0) * ease((t - t0) / (t1 - t0), e)
        return keys[-1][1]

    def sample(self, t):
        return {n: self.get(n, t) for n in self.k}

    def kf(self, t0, t1, e="io", **kw):
        for n, v in kw.items():
            cur = self.get(n, t0)
            keys = self.k[n]
            keys[:] = [k for k in keys if k[0] <= t0]
            if keys[-1][0] < t0:
                keys.append((t0, cur, "io"))
            keys.append((t1, float(v), e))


CHAR_DEF = dict(
    x=-250.0, y=0.0, lean=0.0, tilt=0.0,
    ua_l=-12.0, la_l=-6.0, ua_r=12.0, la_r=6.0, th_l=-7.0, sh_l=-7.0, th_r=7.0, sh_r=7.0,
    walk=0.0, walk_hz=1.6, flail=0.0, laugh=0.0, thumb=0.0, shiver=0.0,
    eye=1.0, px=0.0, py=0.0, psize=1.0, brow=0.0, browy=0.0, smile=0.35, mopen=0.0, mround=0.0, look=0.0,
    red=0.0, steam=0.0, tears=0.0, sweat=0.0, sparkle=0.0, love=0.0, zzz=0.0, dizzy=0.0, cool=0.0,
    wind=0.0, fire=0.0, vis=0.0, lie=0.0, blanket=0.0, dumb=0.0, brush=0.0, foam=0.0,
)
GLOBAL_DEF = dict(
    s_x=PROP_ON_TABLE[0], s_y=PROP_ON_TABLE[1], s_rot=0.0, s_hand=0.0, s_handb=0.0, s_mouth=0.0, s_mouthb=0.0,
    s_scale=1.0, s_hot=0.0, s_vis=1.0,
    g_hand=0.0, g_mouth=0.0, g_who=0.0, g_level=1.0,
    t_x=0.0, t_y=0.0, t_rot=0.0, t_vis=0.0, dust=0.0, dust_x=700.0,
    cz=1.2, cx=560.0, cy=1150.0, shake=0.0, ring=0.0, tread=0.0,
    tv=0.0, cook=0.0, burnt=0.0, book=0.0, bus_x=1500.0,
)
DEF = {**dict(CHAR_DEF), **{"b_" + k: v for k, v in CHAR_DEF.items()}, **GLOBAL_DEF}

EXPR = {
    "neutral": dict(eye=1.0, px=0, py=0, psize=1.0, brow=0, browy=0, smile=0.35, mopen=0, mround=0),
    "happy": dict(eye=0.9, psize=1.0, brow=0.3, browy=0.2, smile=1.0, mopen=0.15, mround=0),
    "excited": dict(eye=1.35, psize=1.35, brow=0.6, browy=1.0, smile=1.0, mopen=0.65, mround=0),
    "sneaky": dict(eye=0.45, psize=1.0, brow=-0.7, browy=0, smile=0.7, mopen=0, mround=0),
    "pain": dict(eye=0.0, brow=0.9, browy=0.3, smile=-0.6, mopen=0.85, mround=0),
    "shock": dict(eye=1.45, psize=0.6, brow=1.0, browy=1.2, smile=-0.3, mopen=1.0, mround=0),
    "sad": dict(eye=0.75, py=0.6, psize=1.1, brow=1.0, browy=0.2, smile=-1.0, mopen=0.0, mround=0),
    "blow": dict(eye=0.6, brow=0.2, smile=-0.2, mopen=0.35, mround=1.0),
    "laugh": dict(eye=0.0, brow=0.4, browy=0.5, smile=1.0, mopen=0.95, mround=0),
    "fire": dict(eye=1.45, psize=0.55, brow=1.0, browy=1.3, smile=-0.2, mopen=1.0, mround=0),
    "chew": dict(eye=0.0, brow=0.3, smile=0.9, mopen=0.0, mround=0),
    "angry": dict(eye=0.7, psize=0.9, brow=-1.0, browy=0, smile=-0.8, mopen=0.3, mround=0),
    "scared": dict(eye=1.3, psize=0.5, brow=1.0, browy=0.8, smile=-0.7, mopen=0.4, mround=0),
    "sleep": dict(eye=0.0, brow=0.0, smile=0.1, mopen=0.0, mround=0),
    "love": dict(eye=1.1, psize=1.2, brow=0.5, browy=0.6, smile=1.0, mopen=0.2, mround=0),
    "cool": dict(eye=0.9, brow=-0.3, smile=0.8, mopen=0, mround=0),
}
STAND = dict(lean=0, tilt=0, ua_l=-12, la_l=-6, ua_r=12, la_r=6, th_l=-7, sh_l=-7, th_r=7, sh_r=7, y=0)
ARMS_DOWN = dict(ua_l=-12, la_l=-6, ua_r=12, la_r=6)


# ═════════════════════════ characters ═════════════════════════
CHAR_TYPES = {
    "man": dict(hair="short", hair_col=(40, 30, 25), outfit="shirt", scale=1.0, voice="m"),
    "boy": dict(hair="spiky", hair_col=(40, 30, 25), outfit="shirt", scale=0.8, voice="kid_m"),
    "girl": dict(hair="ponytail", hair_col=(40, 30, 25), outfit="dress", scale=0.8, voice="kid_f"),
    "woman": dict(hair="long", hair_col=(35, 25, 20), outfit="dress", scale=0.95, bindi=True, voice="f"),
    "mummy": dict(hair="bun", hair_col=(35, 25, 20), outfit="saree", scale=0.95, bindi=True, voice="f"),
    "papa": dict(hair="short", hair_col=(40, 30, 25), outfit="kurta", scale=1.0, mustache=True, voice="m"),
    "dadaji": dict(hair="bald", hair_col=(220, 220, 220), outfit="kurta", scale=0.95, glasses=True,
                   mustache=True, mustache_col=(230, 230, 230), voice="old_m"),
    "dadi": dict(hair="bun", hair_col=(225, 225, 225), outfit="saree", scale=0.9, glasses=True, bindi=True,
                 voice="old_f"),
    "teacher": dict(hair="short", hair_col=(40, 30, 25), outfit="shirt", scale=1.0, glasses=True, voice="m"),
    "student": dict(hair="spiky", hair_col=(40, 30, 25), outfit="shirt", scale=0.85, voice="kid_m"),
    "office": dict(hair="short", hair_col=(40, 30, 25), outfit="shirt", scale=1.0, tie=True, voice="m"),
    "gamer": dict(hair="spiky", hair_col=(60, 40, 30), outfit="shirt", scale=0.85, headphones=True, voice="kid_m"),
    "chef": dict(hair="short", hair_col=(40, 30, 25), outfit="shirt", scale=1.0, chef_hat=True, mustache=True, voice="m"),
    "girl_teen": dict(hair="long", hair_col=(50, 30, 25), outfit="dress", scale=0.88, voice="kid_f"),
    "plain": dict(hair="none", outfit="none", scale=1.0, voice="m"),
}
SKINS = [(241, 196, 160), (226, 176, 134), (205, 150, 110), (180, 125, 90)]
CAST_SKIN = {"pappu": (230, 180, 140), "pinky": (238, 190, 152), "mummy": (226, 176, 134), "papa": (205, 150, 110),
             "dadi": (215, 165, 125), "dadaji": (200, 148, 110), "boss": (225, 178, 140), "teacher": (210, 160, 120),
             "dost": (190, 135, 100), "sharma_ji": (220, 170, 130), "padosan": (241, 196, 160), "chachi": (215, 162, 122),
             "bua": (225, 172, 132)}
CAST_PANTS = {"pappu": (60, 70, 100), "papa": (235, 232, 225), "dadaji": (235, 232, 225), "boss": (50, 50, 60),
              "dost": (60, 60, 70), "sharma_ji": (110, 90, 70), "teacher": (70, 60, 50)}
OUTL = (50, 35, 30)           # cartoon outline

# Pakka cast (har video mein wahi parivaar — channel ki pehchaan): naam -> (base type, kapdon ka rang, extra)
CAST = {
    "pappu": ("boy", (70, 130, 230), {}), "pinky": ("girl", (240, 120, 180), {}),
    "mummy": ("mummy", (250, 140, 50), {}), "papa": ("papa", (245, 245, 245), {}),
    "dadi": ("dadi", (150, 90, 210), {}), "dadaji": ("dadaji", (245, 245, 245), {}),
    "boss": ("office", (150, 150, 150), {"glasses": True}), "teacher": ("teacher", (70, 180, 100), {}),
    "dost": ("student", (230, 70, 70), {"cap": True}),
    "sharma_ji": ("papa", (120, 160, 120), {"glasses": True}), "padosan": ("woman", (90, 200, 200), {}),
    "chachi": ("mummy", (230, 70, 120), {"glasses": True}), "bua": ("woman", (250, 200, 60), {}),
    # Bakwaas Bulletin (comedy news): anchor + reporter
    "khabrilal": ("office", (40, 60, 130), {"glasses": True, "tie": True, "mustache": True}),
    "chutki": ("woman", (250, 70, 140), {"hair": "ponytail"}),
    "host": ("office", (190, 40, 170), {"tie": True}),             # Talent Ka Tamasha ka host
}
VOICES = {"m": ("hi-IN-MadhurNeural", 0), "f": ("hi-IN-SwaraNeural", 0), "kid_m": ("hi-IN-MadhurNeural", 35),
          "kid_f": ("hi-IN-SwaraNeural", 30), "old_m": ("hi-IN-MadhurNeural", -15), "old_f": ("hi-IN-SwaraNeural", -10)}
COLORS = {"red": (230, 70, 70), "blue": (70, 130, 230), "green": (70, 180, 100), "yellow": (250, 200, 60),
          "orange": (250, 140, 50), "pink": (240, 120, 180), "purple": (150, 90, 210), "sky": (100, 190, 240),
          "white": (245, 245, 245), "black": (60, 60, 60), "brown": (150, 100, 60), "grey": (150, 150, 150)}


def parse_color(c, default):
    if isinstance(c, str):
        c = c.strip().lower()
        if c in COLORS:
            return COLORS[c]
        if len(c) == 7 and c.startswith("#"):
            try:
                return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
            except ValueError:
                pass
    return default


def make_style(spec, rnd):
    spec = spec if isinstance(spec, dict) else {}
    typ = str(spec.get("type", "plain")).lower()
    if typ in CAST:                                   # cast ka look hamesha same
        base, col, extra = CAST[typ]
        st = dict(CHAR_TYPES[base], **extra)
        st.update(type=typ, outfit_col=col, ink=INK, cap_col=(230, 60, 60))
        st["skin"] = CAST_SKIN.get(typ, SKINS[1])
        st["pants"] = CAST_PANTS.get(typ, (55, 65, 95))
        st["blink_off"] = (sum(map(ord, typ)) % 17) / 5.0
        return st
    st = dict(CHAR_TYPES.get(typ, CHAR_TYPES["plain"]))
    st["type"] = typ
    st["outfit_col"] = parse_color(spec.get("outfit_color"), rnd.choice(list(COLORS.values())[:8]))
    for k in ("glasses", "mustache", "cap", "bindi", "tie", "headphones", "chef_hat"):
        if k in spec:
            st[k] = bool(spec[k])
    # thodi random variety (agar AI ne nahi bataya)
    if "glasses" not in spec and typ not in ("dadaji", "dadi", "teacher") and rnd.random() < 0.2:
        st["glasses"] = True
    if "cap" not in spec and typ in ("boy", "man", "student", "gamer") and rnd.random() < 0.25:
        st["cap"] = True
    st["ink"] = rnd.choice([INK, INK, (35, 35, 80), (70, 40, 30)])
    if spec.get("hair") in ("none", "short", "spiky", "long", "bun", "ponytail", "bald"):
        st["hair"] = spec["hair"]
    st["cap_col"] = parse_color(spec.get("cap_color"), (230, 60, 60))
    st["skin"] = rnd.choice(SKINS)
    st["pants"] = rnd.choice([(55, 65, 95), (70, 60, 50), (40, 40, 45), (90, 100, 120)])
    st["blink_off"] = rnd.random() * 3
    if st.get("hair") == "none":
        st["hair"], st["hair_col"] = "short", (40, 30, 25)
    if st.get("outfit") == "none":
        st["outfit"] = "shirt"
    return st


# ═════════════════════════ kinematics ═════════════════════════
def vec(a, length):
    r = math.radians(a)
    return math.sin(r) * length, math.cos(r) * length


def char_params(p, who):
    pre = "" if who == "a" else "b_"
    c = {k: p[pre + k] for k in CHAR_DEF}
    c["_phase"] = p.get(pre + "_phase", 0.0)
    c["_t"] = p.get("_t", 0.0)
    return c


def skeleton(c, sc=1.0):
    th_l, sh_l, th_r, sh_r = c["th_l"], c["sh_l"], c["th_r"], c["sh_r"]
    ua_l, la_l, ua_r, la_r = c["ua_l"], c["la_l"], c["ua_r"], c["la_r"]
    ph, w, tt = c.get("_phase", 0.0), c["walk"], c.get("_t", 0.0)
    if w:
        s = math.sin(ph)
        th_l += w * 26 * s
        th_r -= w * 26 * s
        sh_l = th_l - w * 30 * max(0.0, -s)
        sh_r = th_r - w * 30 * max(0.0, s)
        ua_l -= w * 20 * s
        ua_r += w * 20 * s
    if c["flail"]:
        f = c["flail"] * 35
        ua_l += f * math.sin(tt * 22)
        ua_r += f * math.sin(tt * 22 + 2)
        la_l += f * math.sin(tt * 22 + 1)
        la_r += f * math.sin(tt * 22 + 3)
    thg, shn, up_, lo_ = THIGH * sc, SHIN * sc, UPPER * sc, LOWER * sc
    drop = max(vec(th_l, thg)[1] + vec(sh_l, shn)[1], vec(th_r, thg)[1] + vec(sh_r, shn)[1])
    y = c["y"]
    if c["laugh"]:
        y += c["laugh"] * 7 * math.sin(tt * 38)
    if not w and c.get("lie", 0) < 0.5:                # saans (zinda lagta hai)
        y += 2.5 * math.sin(tt * 2.4)
    talk_tilt = 4 * c["mopen"] * math.sin(tt * 13)       # bolte waqt sar hilna
    x = c["x"] + (c["shiver"] * 5 * math.sin(tt * 70) if c["shiver"] else 0)
    hip = (x, GROUND - drop + y)
    add = lambda a, b: (a[0] + b[0], a[1] + b[1])
    up = lambda ang, ln: (math.sin(math.radians(ang)) * ln, -math.cos(math.radians(ang)) * ln)
    neck = add(hip, up(c["lean"], TORSO * sc))
    shoulder = add(hip, up(c["lean"], SHOULDER * sc))
    head = add(neck, up(c["lean"] + c["tilt"] + talk_tilt, (NECK + HEAD_R) * sc))
    side = (math.cos(math.radians(c["lean"])) * 40 * sc, math.sin(math.radians(c["lean"])) * 40 * sc)
    shp_l, shp_r = (shoulder[0] - side[0], shoulder[1] - side[1]), (shoulder[0] + side[0], shoulder[1] + side[1])
    el_l = add(shp_l, vec(ua_l, up_)); hd_l = add(el_l, vec(la_l, lo_))
    el_r = add(shp_r, vec(ua_r, up_)); hd_r = add(el_r, vec(la_r, lo_))
    kn_l = add(hip, vec(th_l, thg)); ft_l = add(kn_l, vec(sh_l, shn))
    kn_r = add(hip, vec(th_r, thg)); ft_r = add(kn_r, vec(sh_r, shn))
    mouth = (head[0] + c["look"] * 14 * sc, head[1] + 42 * sc)
    pts = dict(hip=hip, neck=neck, shoulder=shoulder, head=head, el_l=el_l, hd_l=hd_l, el_r=el_r, hd_r=hd_r,
               kn_l=kn_l, ft_l=ft_l, kn_r=kn_r, ft_r=ft_r, mouth=mouth, shp_l=shp_l, shp_r=shp_r)
    lie = c.get("lie", 0.0)
    if lie > 0.001:                       # let jaana: poora sharir hip ke around ghoomta hai, bed/zameen pe
        ang = math.radians(-90 * lie)
        cs, sn = math.cos(ang), math.sin(ang)
        bed = BED_HIP if scene_at(tt) in BED_SCENES else (hip[0] + 120, GROUND - 40 * sc)
        tx, ty = lerp(hip[0], bed[0], lie), lerp(hip[1], bed[1], lie)
        for k_, (px_, py_) in list(pts.items()):
            dx, dy = px_ - hip[0], py_ - hip[1]
            pts[k_] = (tx + dx * cs - dy * sn, ty + dx * sn + dy * cs)
    pts["sc"] = sc
    return pts


# ═════════════════════════ story -> keyframes ═════════════════════════
T = Tracks(DEF)
TEXTS, BUBBLES, VOICE, SFX, MUSIC_CUTS, CARDS, DEMOS = [], [], [], [], [], [], []   # DEMOS: (t0,t1,spec)
BANNERS, FLASHES, LOOKS, SUBS = [], [], [], []
NEWS_LT = []                     # Bakwaas Bulletin: (t0, t1, label, text) neeche ki headline patti
NEWS_BRK = []                    # (t0, label) — beech screen pe laal "BREAKING" patti
SCORES = []                      # Talent Ka Tamasha: (t0, judge_no, score) score card
TOTALS = []                      # (t0, total, max)
STICKERS, IMPACTS = [], []   # emoji sticker (t0,t1,emoji_name,who), comic word (t0,t1,text,x,y)
SCENE_TL = []          # [(t, scene)] — video ke beech jagah badal sakti hai (real life: bed -> bathroom -> bus)
BED_SCENES = ("bedroom", "bedroom_night")
# activity -> kahan hoti hai (pehli jagah default; doosri jagah pe ho toh flash cut se wahan chale jaate hain)
NEEDS_SCENE = {
    "treadmill": ("gym",), "lift_weights": ("gym",), "cook": ("kitchen",), "brush_teeth": ("bathroom",),
    "type_computer": ("office",), "wait_bus": ("street",), "watch_tv": ("room", "bedroom", "bedroom_night"),
    "study": ("room", "classroom", "bedroom", "bedroom_night"),
    "yawn_sleep": ("bedroom", "bedroom_night", "classroom", "office"),
}


def scene_at(t):
    cur = SCENE_TL[0][1] if SCENE_TL else STYLE.get("scene", "room")
    for t0, sc in SCENE_TL:
        if t >= t0:
            cur = sc
    return cur   # SUBS: (t0,t1,text) bolne wali line ka subtitle   # segment banner (t0,t1,text), white flash times, (t0, who, outfit_col)

# fun-fact animation templates (Grok/AI inhi mein se chunta hai)
VIS_TYPES = {
    "count": "a + uske saath n cheezein ek-ek karke aati hain (b) — jaise octopus + 3 dil",
    "grow": "a bada hota jaata hai (b = kaaran, jaise sun) — jaise garmi mein tower badhta hai",
    "shrink": "a chhota hota hai (b = kaaran, jaise snowflake)",
    "compare": "a aur b saath mein, bigger ('a' ya 'b') bada dikhta hai — jaise aankh > dimaag",
    "become": "a -> b (a asal mein b hai / a se b banta hai) — jaise oont ka kubad = charbi",
    "travel": "a se b tak kuch jaata hai, label = samay/doori — jaise sun -> earth '8 मिनट'",
    "counter": "a ke saath number 0 se n tak ginti, unit — jaise lungs 20000 'बार रोज़'",
    "cant": "a koshish karta hai par nahi kar paata, bada X — jaise haathi kood nahi sakta",
    "sleep": "a so raha hai, ghadi tez ghoomti hai, label — jaise billi 16 घंटे",
    "old": "a ke saath saal ki ginti n — jaise shehad 3000 साल",
    "many": "n chhoti a milke ek b banati hain — jaise 12 madhumakkhi = 1 chammach shehad",
}
STYLE = {}


def clean_voice(v):
    """Sirf chhoti expression-awaaz (max 3 shabd, 16 akshar) — dialogue nahi."""
    v = " ".join(str(v or "").split())
    return v if v and len(v) <= 16 and len(v.split()) <= 3 else ""


def strip_emoji(txt):
    """Hindi font mein emoji nahi hote (dabba dikhta hai) — screen text se hata do."""
    out = []
    for ch in str(txt or ""):
        o = ord(ch)
        if o in (0x200D, 0xFE0F, 0xFE0E) or 0x2190 <= o <= 0x2BFF or 0x1F000 <= o <= 0x1FFFF or 0x2600 <= o <= 0x27BF:
            continue
        out.append(ch)
    return " ".join("".join(out).split())


def clean_caption(c):
    return strip_emoji(c)[:22]


class Director:
    ACTIONS = {
        "walk_in": "character chal ke andar aata hai (shuru mein)",
        "enter": "doosra character (b) andar aata hai",
        "wave": "haath hila ke hello",
        "notice": "prop ko dekh ke aankhein chamakti hain, excited",
        "sneaky_look": "chupke se idhar-udhar dekhta hai",
        "tiptoe": "dabe paon table tak jaata hai",
        "touch_hot": "prop chhuta hai, garam hai, haath jalta hai",
        "blow": "prop pe phook maarta hai",
        "grab": "table se prop uthata hai",
        "use_item": "prop haath mein le ke dekhta/chalata hai, hansta hai (phone, kitaab...)",
        "slip_juggle": "prop haath se phisalta hai, juggle karta hai, gir jaata hai",
        "drop": "prop zameen pe gir jaata hai",
        "pick_up": "zameen se prop uthata hai",
        "eat": "prop kha jaata hai (sirf khane ki cheez)",
        "spicy_fire": "teekha laga, muh se aag, bhaagta hai, paani peeta hai",
        "drink_water": "glass se paani peeta hai",
        "sad": "rota hai, aansu",
        "shock": "zor se chaunk ke uchhalta hai",
        "angry": "gussa, laal chehra, pair patakta hai",
        "scared": "dar ke kaanpta hai, pasina",
        "think": "sochta hai, '?'",
        "idea": "achanak idea aata hai, bulb",
        "dance": "khushi mein naachta hai",
        "cheer": "jeet ki khushi mein uchhalta hai",
        "facepalm": "maatha pakad leta hai",
        "shrug": "kandhe uchkata hai, '?'",
        "love": "dil wali aankhein, pyaar",
        "cool": "kaala chashma laga ke style",
        "yawn_sleep": "ubaasi le ke BED pe let ke so jaata hai, kambal, Zzz (bedroom scene mein)",
        "wake_up": "jhatke se jaag ke bed se uthta hai (prop alarm clock ho toh pehle alarm bajta hai)",
        "sneeze": "aa..aa..chhee! zor ki chheenk",
        "treadmill": "gym mein treadmill pe daudta hai, speed badhti hai, peeche gir jaata hai (scene gym)",
        "lift_weights": "gym mein dumbbell uthata hai, thak ke gira deta hai (scene gym)",
        "get_up": "bed/zameen se uthta hai",
        "watch_tv": "TV chalu karke dekhta hai, hansta phir chaunkta hai (scene room)",
        "cook": "kitchen mein chulhe pe khana banata hai, jal jaata hai, dhuan (scene kitchen)",
        "study": "table pe kitaab padhte-padhte so jaata hai, jhatke se jaagta hai (room/classroom)",
        "type_computer": "office mein computer pe tez typing, deadline ka tension (scene office)",
        "brush_teeth": "bathroom mein shishe ke saamne brush, jhaag (scene bathroom)",
        "wait_bus": "bus stop pe intezaar, bus bina ruke nikal jaati hai, peeche bhaagta hai (scene street)",
        "exercise": "jumping jacks, pasina",
        "slip_fall": "phisal ke peeth ke bal girta hai, chakkar",
        "hide": "neeche jhuk ke chhupta hai",
        "run_away": "darr ke bhaag jaata hai aur wapas aata hai",
        "laugh": "zor se hansta hai + thumbs up (aakhir mein)",
        "caption": "screen pe chhota Hindi text (text field)",
        "_line": "(kisi bhi beat mein optional field 'line': chhoti boli hui baat, max 6 shabd — video mein 2-4 baar)",
        "segment": "naya hissa shuru (text: banner jaise 'टाइप 1: आलसी', 'उम्मीद', 'हकीकत', 'पहले', 'अब') — flash cut, sab reset",
        "fact": "fun fact ANIMATION se dikhao (text: chhota Hindi label max 40 akshar, visual: template), character reaction",
        "scold": "doosre ko daantta hai (ungli dikha ke), doosra darta hai",
        "throw_item": "doosre pe throw_item phenkta hai (jaise chappal), sar pe lagti hai",
        "chase": "doosre ke peeche bhaagta hai",
        "give": "prop doosre ko deta hai",
        "snatch": "doosre se prop chheen leta hai",
        "high_five": "dono high five",
        "point_laugh": "doosre pe ungli dikha ke hansta hai",
        "talk": "haath se ishaare karte hue bolta hai (line ke saath)",
        "punch": "(news) punchline ke baad zoom + ba-dum-tss",
        "scorecard": "(tamasha) judge score card uthata hai",
        "total": "(tamasha) kul score + contestant ka reaction",
    }

    def __init__(self, story):
        self.story = story
        self.t = 0.0
        self.who = "a"
        self.has_b = isinstance(story.get("characters"), dict) and isinstance(story["characters"].get("b"), dict)
        self.b_in = False
        self.state = "table"
        self.holder = None
        self.glass_full = True
        self.seg_count = 0
        self.lines = 0
        self.lying = False
        info = STYLE["prop_info"]
        self.edible = bool(story.get("prop_edible", info[0] == "builtin"))
        self.hot = bool(story.get("prop_hot", False))

    # ───────── helpers ─────────
    @property
    def other(self):
        return "b" if self.who == "a" else "a"

    def key(self, k, who=None):
        who = who or self.who
        return ("b_" + k) if (who == "b" and k in CHAR_DEF) else k

    def kf(self, t0, t1, e="io", who=None, **kw):
        T.kf(t0, t1, e, **{self.key(k, who): v for k, v in kw.items()})

    def get(self, k, t=None, who=None):
        return T.get(self.key(k, who), self.t if t is None else t)

    def expr(self, t0, t1, name, e="io", who=None, **extra):
        self.kf(t0, t1, e, who=who, **{**EXPR[name], **extra})

    def skel(self, t, who=None):
        c = char_params(T.sample(t), who or self.who)
        c["walk"] = 0
        c["flail"] = 0
        return skeleton(c, STYLE["chars"][who or self.who]["scale"])

    def hand_at(self, t, side="r", who=None):
        return self.skel(t, who)["hd_" + side]

    def x(self, who=None):
        return self.get("x", who=who)

    def toward_other(self):
        if not self.b_in:
            return 1
        return 1 if self.x(self.other) > self.x() else -1

    def say(self, at, beat, default="", who=None):
        v = clean_voice(beat.get("voice")) if "voice" in beat else default
        if v:
            VOICE.append((at, v, self.vwho(who or self.who), beat.get("emotion") or EMO_GUESS.get(beat.get("action"))))

    def line(self, at, text, who=None, sub=True, emo=None, cam=False):
        """Boli hui line + subtitle, emotion ke hisaab se awaaz. Video mein max 7."""
        text = strip_emoji(text)[:56]
        if not text or self.lines >= (22 if STYLE.get("tv") else 14):
            return 0.0
        # "ghuma ke gaali": {beep} — bola nahi jaata, beep bajta hai, subtitle mein #@%!
        beeps = []
        if "{beep}" in text.lower() or "[beep]" in text.lower():
            import re as _re
            parts = _re.split(r"\{beep\}|\[beep\]", text, flags=_re.I)
            pos, total = 0, max(1, len(text))
            for prt in parts[:-1]:
                pos += len(prt)
                beeps.append(pos / total)
                pos += 6
            sub_text = "#@%!".join(parts)
            text = " ... ".join(x.strip() for x in parts).strip(" .") or "हम्म"
        else:
            sub_text = None
        self.lines += 1
        emo = emo if emo in EMO_VOICE else None
        if emo == "angry" and not text.endswith(("!", "?")):
            text += "!"
        elif emo == "sad" and not text.endswith("..."):
            text = text.rstrip("!.") + "..."
        vw = self.vwho(who or self.who)
        VOICE.append((at, text, vw, emo))
        try:                                                    # asli awaaz kitni lambi hai (timing sahi rahe)
            dur = len(tts_wav(text, vw, emo)) / SR + 0.2
        except Exception:  # noqa: BLE001
            dur = 0.9 + len(text) * 0.075
        for r in beeps:
            SFX.append((at + 0.15 + r * (dur - 0.6), "beep", 0.55))
        if sub:
            SUBS.append((at, at + dur, sub_text or text))
        if cam and not STYLE.get("tv"):
            self.alive(at, dur, who or self.who, emo, gest=cam == "gest")
        k = "" if (who or self.who) == "a" else "b_"
        for j in range(int(dur / 0.16)):                       # muh chalana
            s_ = at + j * 0.16
            T.kf(s_, s_ + 0.08, **{k + "mopen": 0.45})
            T.kf(s_ + 0.08, s_ + 0.16, **{k + "mopen": 0.05})
        return dur

    def bubble(self, t0, t1, ch, who=None):
        BUBBLES.append((t0, t1, ch, who or self.who))

    def cam(self, t0, t1, z, who=None, cy=870, e="out"):
        T.kf(t0, t1, e, cz=z, cx=self.x(who), cy=cy)

    def cam_reset(self, t0, t1):
        z, cy = STYLE.get("cam", (1.2, 1150))
        T.kf(t0, t1, cz=z, cx=560, cy=cy)

    def hk(self, who=None):
        return "s_hand" if (who or self.who) == "a" else "s_handb"

    def mk(self, who=None):
        return "s_mouth" if (who or self.who) == "a" else "s_mouthb"

    def walk_to(self, x_to, tiptoe=False, who=None, start=None, run=False):
        a = self.t if start is None else start
        x0 = self.get("x", a, who)
        if abs(x_to - x0) < 25:
            return a
        speed = 170 if tiptoe else (650 if run else 340)
        d = max(0.5, abs(x_to - x0) / speed)
        if tiptoe:
            self.kf(a, a + 0.25, who=who, ua_l=-150, la_l=-60, ua_r=150, la_r=60)
        self.kf(a, a + 0.15, who=who, walk=1.3 if run else (0.8 if tiptoe else 1.0),
                walk_hz=3.4 if run else (1.0 if tiptoe else 1.7))
        self.kf(a, a + d, "lin" if (tiptoe or run) else "io", who=who, x=x_to)
        self.kf(a + d - 0.2, a + d, who=who, walk=0.0)
        if tiptoe:
            self.kf(a + d - 0.2, a + d + 0.1, who=who, **ARMS_DOWN)
        return a + d + 0.1

    def go(self, x_to, **kw):
        self.t = self.walk_to(x_to, **kw)

    def ensure_near_table(self):
        if self.b_in and abs(self.x(self.other) - TABLE_X) < 160:
            self.walk_to(HOME_A - 60 if self.other == "a" else HOME_B + 120, who=self.other)
        if abs(self.x() - TABLE_X) > 40:
            self.go(TABLE_X)

    def ensure_in_hand(self):
        if self.state == "hand" and self.holder == self.who:
            return True
        if self.state == "hand" and self.holder != self.who:
            self.snatch({})
        elif self.state in ("table", "hidden"):
            self.grab({})
        elif self.state == "floor":
            self.pick_up({})
        return self.state == "hand" and self.holder == self.who

    def detach(self, at):
        hp = self.hand_at(at, who=self.holder) if self.holder else (T.get("s_x", at), T.get("s_y", at))
        T.kf(at - 0.01, at, "step", s_x=hp[0], s_y=hp[1])
        T.kf(at, at + 0.01, "step", s_hand=0.0, s_handb=0.0, s_mouth=0.0, s_mouthb=0.0)
        self.holder = None

    # ───────── actions ─────────
    def walk_in(self, b):
        self.kf(0.0, 0.01, "step", vis=1.0)
        self.go(HOME_A if self.who == "a" else HOME_B)
        self.say(self.t - 0.4, b)

    def enter(self, b):
        if self.b_in or not self.has_b:
            return
        a = self.t
        self.kf(a, a + 0.01, "step", who="b", vis=1.0, x=1350)
        self.b_in = True
        end = self.walk_to(HOME_B, who="b", start=a + 0.02)
        self.kf(a, a + 0.3, who="a", look=0.8, px=1.0)
        self.t = end
        self.say(self.t - 0.3, b, who="b")

    def wave(self, b):
        a = self.t
        self.expr(a, a + 0.2, "happy")
        for k in range(4):
            s = a + k * 0.22
            self.kf(s, s + 0.11, ua_r=150, la_r=200 if k % 2 else 150)
        self.say(a + 0.1, b, "हेलो!")
        self.kf(a + 0.9, a + 1.2, **ARMS_DOWN)
        self.t = a + 1.25

    def notice(self, b):
        a = self.t
        d = 1 if T.get("s_x", a) > self.x() else -1
        self.kf(a, a + 0.3, look=0.9 * d, px=1.0 * d, tilt=8 * d)
        self.expr(a + 0.4, a + 0.6, "excited", "back", px=1.0 * d, sparkle=1.0)
        self.kf(a + 0.4, a + 0.6, "back", y=-40)
        self.kf(a + 0.65, a + 0.9, "in", y=0)
        self.bubble(a + 0.4, a + 1.4, "!")
        self.say(a + 0.45, b, "ओहो!")
        SFX.append((a + 0.4, "sparkle", 0.5))
        self.cam(a + 0.35, a + 0.7, 1.8)
        self.cam_reset(a + 1.3, a + 1.6)
        self.kf(a + 1.3, a + 1.6, sparkle=0.0, tilt=0, look=0.3 * d)
        self.t = a + 1.7

    def sneaky_look(self, b):
        a = self.t
        self.expr(a, a + 0.25, "sneaky", px=-1.0)
        self.kf(a, a + 0.25, look=-0.9, tilt=-10)
        self.say(a + 0.3, b, "हम्म्म...")
        self.kf(a + 0.9, a + 1.15, px=1.0, look=0.9, tilt=10)
        self.kf(a + 1.6, a + 1.8, tilt=0, look=0.3, px=0.4)
        self.t = a + 1.9

    def tiptoe(self, b):
        self.say(self.t, b)
        if self.b_in and self.state != "table":
            target = self.x(self.other) - 220 * self.toward_other()
        else:
            target = TABLE_X
        self.go(target, tiptoe=True)

    def touch_hot(self, b):
        if self.state != "table":
            return self.shock(b)
        self.ensure_near_table()
        a = self.t
        self.kf(a, a + 0.5, ua_l=-12, la_l=-6, ua_r=62, la_r=75, lean=8)
        self.expr(a, a + 0.4, "happy", px=1.0)
        self.expr(a + 0.62, a + 0.7, "pain", "lin", red=0.25)
        self.kf(a + 0.62, a + 0.75, "out", y=-90, ua_r=150, la_r=170, lean=-6)
        T.kf(a + 0.62, a + 0.75, "out", shake=1.0, s_hot=1.0)
        self.kf(a + 0.75, a + 1.1, "in", y=0)
        T.kf(a + 1.0, a + 1.3, shake=0.0)
        SFX.extend([(a + 0.62, "sizzle", 0.55), (a + 1.1, "thud", 0.4)])
        self.say(a + 0.66, b, "आह्ह्ह!")
        self.bubble(a + 0.65, a + 1.4, "!")
        for k in range(6):
            s = a + 1.1 + k * 0.12
            self.kf(s, s + 0.06, "lin", ua_r=120 if k % 2 else 160, la_r=150 if k % 2 else 200)
        self.kf(a + 1.85, a + 2.05, ua_r=12, la_r=6, red=0.0, lean=0)
        self.expr(a + 1.85, a + 2.05, "neutral")
        self.hot = True
        self.t = a + 2.1

    def blow(self, b):
        if self.state == "gone":
            return
        if self.state == "table":
            self.ensure_near_table()
        a = self.t
        if self.state == "table":
            self.kf(a, a + 0.3, lean=18, tilt=12)
        elif self.holder == self.who:
            self.kf(a, a + 0.3, ua_r=-30, la_r=-140)
        self.expr(a, a + 0.2, "blow", px=1.0 if self.state == "table" else 0.0, py=0.4)
        self.kf(a + 0.2, a + 0.4, wind=1.0)
        self.kf(a + 1.0, a + 1.2, wind=0.0)
        T.kf(a + 1.0, a + 1.2, s_hot=0.0)
        self.say(a + 0.2, b, "फ़ूऊऊऊ")
        SFX.append((a + 0.2, "whoosh", 0.45))
        self.kf(a + 1.1, a + 1.4, lean=0, tilt=0)
        self.expr(a + 1.2, a + 1.4, "happy")
        self.hot = False
        self.t = a + 1.5

    def grab(self, b):
        if self.state == "hidden":                # zaroorat pe wapas table pe
            T.kf(self.t, self.t + 0.01, "step", s_vis=1.0)
            self.state = "table"
        if self.state != "table":
            return
        self.ensure_near_table()
        a = self.t
        self.kf(a, a + 0.35, lean=6, ua_r=62, la_r=75)
        T.kf(a + 0.35, a + 0.5, **{self.hk(): 1.0})
        SFX.append((a + 0.45, "pop", 0.35))
        self.expr(a + 0.35, a + 0.55, "happy", px=0.3)
        self.say(a + 0.4, b)
        self.kf(a + 0.6, a + 1.0, lean=0, ua_r=20, la_r=-40)
        self.state, self.holder = "hand", self.who
        self.t = a + 1.05

    def use_item(self, b):
        if not self.ensure_in_hand():
            return
        a = self.t
        self.kf(a, a + 0.35, ua_r=40, la_r=-130, tilt=6)
        self.expr(a + 0.2, a + 0.4, "happy", px=0.5, py=0.6)
        self.say(a + 0.6, b, "हे हे हे")
        self.kf(a + 0.6, a + 0.8, laugh=0.6)
        self.expr(a + 0.6, a + 0.8, "laugh")
        self.kf(a + 1.8, a + 2.0, laugh=0.0, tilt=0)
        self.expr(a + 1.8, a + 2.0, "happy")
        self.t = a + 2.05

    def slip_juggle(self, b):
        if not self.ensure_in_hand():
            return
        a = self.t
        self.kf(a, a + 0.6, ua_r=-10, la_r=-150)
        self.expr(a + 0.3, a + 0.6, "excited", px=0.0, py=0.6)
        sl = a + 0.9
        self.detach(sl)
        hp = (T.get("s_x", sl), T.get("s_y", sl))
        sc = STYLE["chars"][self.who]["scale"]
        T.kf(sl, sl + 0.45, "out", s_y=hp[1] - 300 * sc, s_x=hp[0] + 40, s_rot=260)
        SFX.append((sl, "boing", 0.55))
        self.expr(sl + 0.02, sl + 0.15, "shock", py=-1.0)
        cx0 = self.x()
        self.kf(sl + 0.02, sl + 0.2, "out", ua_l=-160, la_l=-170, ua_r=160, la_r=170)
        self.cam(sl + 0.02, sl + 0.2, 1.4, cy=900)
        self.say(sl + 0.15, b, "अरे अरे अरे!")
        self.bubble(sl + 0.05, sl + 1.2, "!")
        top = self.hand_at(sl + 0.2, "l")[1]
        tj = sl + 0.45
        for i in range(4):
            jx = cx0 - 60 * sc if i % 2 == 0 else cx0 + 60 * sc
            T.kf(tj, tj + 0.18, "in", s_y=top, s_x=jx, s_rot=260 + 180 * (i + 1))
            SFX.append((tj + 0.18, "pop", 0.4))
            T.kf(tj + 0.18, tj + 0.3, "out", s_y=top - 170, s_x=jx + (40 if i % 2 == 0 else -40))
            self.kf(tj, tj + 0.18, ua_l=-120 if i % 2 == 0 else -160, ua_r=160 if i % 2 == 0 else 120)
            self.kf(tj, tj + 0.12, px=-0.8 if i % 2 == 0 else 0.8)
            tj += 0.3
        self.state = "air"
        self.t = tj
        self.drop({"voice": ""})

    def drop(self, b):
        a = self.t
        if self.state == "hand":
            self.detach(a)
        elif self.state == "table":
            self.ensure_near_table(); a = self.t
            self.kf(a, a + 0.25, ua_r=62, la_r=75, lean=8)
            a += 0.25
            T.kf(a, a + 0.15, "out", s_y=1060, s_x=860)
            a += 0.15
        elif self.state != "air":
            return
        fx = T.get("s_x", a)
        fx = min(1000, max(120, fx + (40 if fx > self.x() else -40)))
        T.kf(a, a + 0.45, "in", s_x=fx, s_y=GROUND - 26, s_rot=T.get("s_rot", a) + 540)
        SFX.extend([(a, "whoosh", 0.35), (a + 0.45, "splat", 0.7)])
        f = a + 0.45
        T.kf(f, f + 0.01, "step", dust_x=fx)
        T.kf(f, f + 0.05, "lin", dust=1.0)
        T.kf(f + 0.6, f + 1.0, dust=0.0)
        self.expr(a, a + 0.2, "shock", py=1.0, px=0.6)
        self.kf(a, a + 0.25, lean=0, **ARMS_DOWN)
        self.cam_reset(a, a + 0.25)
        T.kf(f, f + 0.1, "out", shake=0.8)
        T.kf(f + 0.2, f + 0.4, shake=0.0)
        self.bubble(a + 0.05, f + 0.6, "!")
        self.say(a + 0.1, b)
        self.state = "floor"
        self.t = f + 0.6

    def pick_up(self, b):
        if self.state != "floor":
            return
        sx = T.get("s_x", self.t)
        self.go(sx - 110 if sx > 200 else sx + 110)
        a = self.t
        self.expr(a, a + 0.2, "excited", py=1.0)
        self.kf(a, a + 0.4, lean=45, th_l=-80, sh_l=10, th_r=-30, sh_r=40, ua_r=60, la_r=50)
        T.kf(a + 0.4, a + 0.5, **{self.hk(): 1.0})
        SFX.append((a + 0.45, "pop", 0.35))
        self.kf(a + 0.6, a + 1.0, **STAND)
        self.kf(a + 0.6, a + 1.0, ua_r=20, la_r=-40)
        self.expr(a + 0.7, a + 0.9, "sneaky", px=0.6, smile=1.0)
        self.say(a + 0.75, b, "हे हे हे")
        self.state, self.holder = "hand", self.who
        self.t = a + 1.6

    def eat(self, b):
        if not self.edible:
            return self.use_item(b)
        if not self.ensure_in_hand():
            return
        a = self.t
        self.kf(a, a + 0.35, ua_r=-30, la_r=-140)
        T.kf(a + 0.35, a + 0.6, **{self.mk(): 1.0})
        self.kf(a + 0.35, a + 0.55, mopen=1.0, eye=1.2)
        self.kf(a + 0.65, a + 0.7, "lin", mopen=0.0)
        T.kf(a + 0.65, a + 0.7, "lin", s_scale=0.55)
        SFX.append((a + 0.67, "crunch", 0.6))
        self.kf(a + 1.05, a + 1.15, mopen=1.0)
        self.kf(a + 1.2, a + 1.25, "lin", mopen=0.0)
        T.kf(a + 1.2, a + 1.25, "lin", s_scale=0.0)
        SFX.append((a + 1.22, "crunch", 0.6))
        T.kf(a + 1.25, a + 1.45, **{self.mk(): 0.0})
        self.kf(a + 1.25, a + 1.45, ua_r=12, la_r=6)
        self.expr(a + 1.25, a + 1.45, "chew")
        self.say(a + 1.45, b, "म्म्म्म!")
        for k in range(5):
            s = a + 1.45 + k * 0.18
            self.kf(s, s + 0.09, mopen=0.25)
            self.kf(s + 0.09, s + 0.18, mopen=0.0)
        self.expr(a + 2.4, a + 2.6, "happy")
        self.state, self.holder = "gone", None
        self.t = a + 2.6

    def spicy_fire(self, b):
        a = self.t
        self.expr(a, a + 0.15, "neutral", eye=1.2, px=0.0)
        self.kf(a, a + 0.8, "in", red=1.0, sweat=1.0)
        self.bubble(a + 0.15, a + 0.75, "?")
        MUSIC_CUTS.append((a, a + 0.85))
        self.cam(a + 0.5, a + 0.8, 2.0, cy=860, e="io")
        f = a + 0.85
        self.expr(f, f + 0.1, "fire", "lin")
        self.kf(f, f + 0.1, "lin", fire=1.0, steam=1.0)
        T.kf(f, f + 0.1, "lin", shake=1.0)
        self.cam_reset(f, f + 0.1)
        self.say(f + 0.05, b, "आआआआआ!")
        SFX.extend([(f, "fire", 0.7), (f + 0.75, "boing", 0.3)])
        self.kf(f + 0.45, f + 0.65, walk=1.4, walk_hz=3.6, flail=1.0, ua_l=-150, ua_r=150, la_l=-150, la_r=150)
        for k, xx in enumerate((220, 640, 260, 560)):
            self.kf(f + 0.55 + k * 0.5, f + 1.05 + k * 0.5, x=xx)
        self.kf(f + 1.15, f + 1.25, fire=0.3)
        self.kf(f + 1.75, f + 1.85, fire=1.0)
        self.kf(f + 2.45, f + 2.75, walk=0.0, flail=0.0, fire=0.0, **ARMS_DOWN)
        T.kf(f + 2.45, f + 2.75, shake=0.3)
        self.t = f + 2.8
        if self.glass_full:
            self.drink_water({"voice": "आहा!"})
        else:
            self.kf(self.t, self.t + 1.0, red=0.0, steam=0.0, sweat=0.0)
            T.kf(self.t, self.t + 1.0, shake=0.0)
            self.t += 1.0

    def drink_water(self, b):
        if not self.glass_full:
            return
        self.ensure_near_table()
        a = self.t
        T.kf(a, a + 0.01, "step", g_who=0.0 if self.who == "a" else 1.0)
        self.kf(a, a + 0.35, ua_l=-12, la_l=-6, ua_r=70, la_r=82, lean=10)
        T.kf(a + 0.35, a + 0.45, g_hand=1.0)
        SFX.append((a + 0.4, "pop", 0.3))
        self.kf(a + 0.45, a + 0.85, lean=-8, tilt=-15, ua_r=100, la_r=-120)
        T.kf(a + 0.45, a + 0.85, g_mouth=1.0)
        self.expr(a + 0.5, a + 0.7, "chew", eye=0.0, smile=0.0)
        self.kf(a + 0.85, a + 1.0, mopen=0.4)
        for k in range(3):
            SFX.append((a + 0.95 + k * 0.42, "gulp", 0.6))
        T.kf(a + 0.9, a + 2.2, "lin", g_level=0.0, shake=0.0)
        self.kf(a + 0.9, a + 2.2, "lin", red=0.0, steam=0.0, sweat=0.0)
        T.kf(a + 2.2, a + 2.5, g_mouth=0.0)
        self.kf(a + 2.2, a + 2.5, lean=0, tilt=0, ua_r=20, la_r=30, mopen=0.0)
        self.expr(a + 2.3, a + 2.5, "happy")
        self.say(a + 2.3, b, "आहा!")
        self.glass_full = False
        self.t = a + 2.6

    def sad(self, b):
        a = self.t
        self.expr(a, a + 0.4, "sad", px=0.4, tears=1.0)
        self.kf(a, a + 0.6, tilt=-6, lean=-4, ua_l=-4, ua_r=4)
        self.cam(a, a + 0.8, 1.9, cy=860, e="io")
        SFX.append((a + 0.05, "trombone", 0.55))
        MUSIC_CUTS.append((a - 0.2, a + 2.1))
        self.say(a + 0.2, b, "ओह नो...")
        self.cam_reset(a + 1.9, a + 2.2)
        self.kf(a + 1.9, a + 2.2, tears=0.0, tilt=0, lean=0)
        self.expr(a + 1.9, a + 2.2, "neutral")
        self.t = a + 2.3

    def shock(self, b):
        a = self.t
        self.expr(a, a + 0.12, "shock", "back", py=-0.5)
        self.kf(a, a + 0.15, "out", y=-110, ua_l=-150, la_l=-170, ua_r=150, la_r=170)
        T.kf(a, a + 0.15, "out", shake=0.8)
        self.kf(a + 0.15, a + 0.45, "in", y=0)
        T.kf(a + 0.4, a + 0.6, shake=0.0)
        self.cam(a, a + 0.25, 1.6, cy=900)
        SFX.extend([(a, "boing", 0.5), (a + 0.45, "thud", 0.4)])
        self.bubble(a + 0.02, a + 1.1, "!")
        self.say(a + 0.05, b, "अरे!")
        self.cam_reset(a + 1.0, a + 1.3)
        self.kf(a + 1.0, a + 1.3, **ARMS_DOWN)
        self.expr(a + 1.0, a + 1.3, "neutral")
        self.t = a + 1.35

    def angry(self, b):
        a = self.t
        self.expr(a, a + 0.25, "angry", red=0.9, steam=1.0)
        self.kf(a, a + 0.25, ua_l=-40, la_l=40, ua_r=40, la_r=-40)
        self.cam(a, a + 0.25, 1.6, cy=900)
        for k in range(4):
            s = a + 0.3 + k * 0.25
            self.kf(s, s + 0.1, "out", y=-35)
            self.kf(s + 0.1, s + 0.22, "in", y=0)
            SFX.append((s + 0.22, "thud", 0.45))
        T.kf(a + 0.3, a + 0.4, shake=0.6)
        self.say(a + 0.3, b, "उफ्फ!")
        T.kf(a + 1.4, a + 1.7, shake=0.0)
        self.cam_reset(a + 1.4, a + 1.7)
        self.kf(a + 1.4, a + 1.7, red=0.0, steam=0.0, **ARMS_DOWN)
        self.expr(a + 1.4, a + 1.7, "neutral")
        self.t = a + 1.75

    def scared(self, b):
        a = self.t
        self.expr(a, a + 0.2, "scared", sweat=1.0)
        self.kf(a, a + 0.25, shiver=1.0, ua_l=-40, la_l=-150, ua_r=40, la_r=150, lean=-6)
        SFX.append((a, "chatter", 0.4))
        self.say(a + 0.2, b, "ब्ब्ब्ब...")
        self.cam(a, a + 0.3, 1.6, cy=900)
        self.cam_reset(a + 1.5, a + 1.8)
        self.kf(a + 1.5, a + 1.8, shiver=0.0, sweat=0.0, lean=0, **ARMS_DOWN)
        self.expr(a + 1.5, a + 1.8, "neutral")
        self.t = a + 1.85

    def think(self, b):
        a = self.t
        self.expr(a, a + 0.3, "neutral", eye=0.8, px=0.7, py=-0.9, brow=0.5, smile=0.0)
        if self.holder != self.who:
            self.kf(a, a + 0.35, ua_r=20, la_r=-150, tilt=-8)
        self.bubble(a + 0.3, a + 1.5, "?")
        self.say(a + 0.35, b, "हम्म्म...")
        self.kf(a + 1.5, a + 1.8, tilt=0)
        if self.holder != self.who:
            self.kf(a + 1.5, a + 1.8, ua_r=12, la_r=6)
        self.expr(a + 1.5, a + 1.8, "neutral")
        self.t = a + 1.85

    def idea(self, b):
        a = self.t
        self.expr(a, a + 0.15, "excited", "back", px=0, py=-1)
        self.kf(a, a + 0.2, "out", y=-30, ua_l=-160, la_l=-180)
        self.kf(a + 0.2, a + 0.4, "in", y=0)
        self.bubble(a, a + 1.3, "💡")
        SFX.append((a, "ding", 0.6))
        self.say(a + 0.1, b, "आहा!")
        self.kf(a + 1.2, a + 1.5, ua_l=-12, la_l=-6)
        self.expr(a + 1.2, a + 1.5, "sneaky", smile=1.0)
        self.t = a + 1.55

    def dance(self, b):
        a = self.t
        self.expr(a, a + 0.2, "laugh")
        self.say(a + 0.1, b, "वाह!")
        holding = self.holder == self.who
        for k in range(6):
            s = a + k * 0.3
            sgn = 1 if k % 2 else -1
            arm = dict(ua_l=-150, la_l=-170, ua_r=40, la_r=80) if k % 2 else dict(ua_l=-40, la_l=-80, ua_r=150, la_r=170)
            if holding:
                arm.pop("ua_r"); arm.pop("la_r")
            self.kf(s, s + 0.15, lean=12 * sgn, th_l=-20 * sgn - 7, th_r=20 * sgn + 7, **arm)
            SFX.append((s, "pop", 0.25))
        self.kf(a + 1.8, a + 2.1, lean=0, th_l=-7, th_r=7, ua_l=-12, la_l=-6)
        if not holding:
            self.kf(a + 1.8, a + 2.1, ua_r=12, la_r=6)
        self.expr(a + 1.8, a + 2.0, "happy")
        self.t = a + 2.15

    def cheer(self, b):
        a = self.t
        self.expr(a, a + 0.15, "excited")
        for k in range(2):
            s = a + k * 0.55
            self.kf(s, s + 0.2, "out", y=-120, ua_l=-160, la_l=-175, ua_r=160, la_r=175, th_l=-30, th_r=30)
            self.kf(s + 0.2, s + 0.45, "in", y=0, th_l=-7, th_r=7)
            SFX.append((s, "boing", 0.3))
        SFX.append((a + 0.1, "sparkle", 0.5))
        self.say(a + 0.1, b, "येएए!")
        self.kf(a + 1.2, a + 1.5, **ARMS_DOWN)
        self.expr(a + 1.2, a + 1.5, "happy")
        self.t = a + 1.55

    def facepalm(self, b):
        a = self.t
        self.expr(a, a + 0.2, "neutral", eye=0.0, smile=-0.6, brow=0.8)
        self.kf(a, a + 0.2, "out", ua_l=30, la_l=-160, tilt=10)
        SFX.append((a + 0.2, "thud", 0.5))
        self.say(a + 0.25, b, "उफ्फ...")
        self.kf(a + 1.3, a + 1.6, ua_l=-12, la_l=-6, tilt=0)
        self.expr(a + 1.3, a + 1.6, "neutral")
        self.t = a + 1.7

    def shrug(self, b):
        a = self.t
        holding = self.holder == self.who
        self.expr(a, a + 0.2, "neutral", eye=0.9, brow=0.9, browy=0.6, smile=-0.3)
        self.kf(a, a + 0.25, ua_l=-60, la_l=-130, tilt=-10)
        if not holding:
            self.kf(a, a + 0.25, ua_r=60, la_r=130)
        self.bubble(a + 0.2, a + 1.2, "?")
        self.say(a + 0.2, b)
        self.kf(a + 1.2, a + 1.5, ua_l=-12, la_l=-6, tilt=0)
        if not holding:
            self.kf(a + 1.2, a + 1.5, ua_r=12, la_r=6)
        self.t = a + 1.6

    def love(self, b):
        a = self.t
        self.expr(a, a + 0.3, "love", love=1.0)
        self.kf(a, a + 0.4, tilt=10, lean=-4, ua_l=-20, la_l=-150)
        SFX.append((a, "sparkle", 0.4))
        self.say(a + 0.3, b, "आहा...")
        self.kf(a + 1.8, a + 2.1, love=0.0, tilt=0, lean=0, ua_l=-12, la_l=-6)
        self.expr(a + 1.8, a + 2.1, "happy")
        self.t = a + 2.15

    def cool(self, b):
        a = self.t
        self.kf(a, a + 0.3, "out", cool=1.0)
        self.expr(a, a + 0.3, "cool")
        self.kf(a + 0.3, a + 0.5, lean=-6, ua_l=-50, la_l=40)
        SFX.append((a + 0.3, "ding", 0.4))
        self.say(a + 0.4, b, "हम्म!")
        self.cam(a + 0.3, a + 0.6, 1.5, cy=930)
        self.cam_reset(a + 1.6, a + 1.9)
        self.kf(a + 1.6, a + 1.9, lean=0, ua_l=-12, la_l=-6, cool=0.0)
        self.t = a + 1.95

    def has_bed(self):
        return scene_at(self.t) in BED_SCENES

    def news_cast(self, a, b, reset):
        """News format: is hisse mein kaun dikhe (anchor studio mein beech mein; field pe reporter + aam aadmi)."""
        cast = b["cast"]
        for w in ("a", "b"):
            typ = cast.get(w)
            if typ:
                st = make_style({"type": typ}, random.Random(typ))
                STYLE["chars"][w] = st
                STYLE["chars"][f"{w}@{typ}"] = st
                STYLE.setdefault("swaps", []).append((a, w, st))
                STYLE.setdefault("cur", {})[w] = typ
        sc_ = b.get("scene")
        xa = 330 if sc_ == "studio" else (540 if (sc_ == "judges" or not cast.get("b")) else HOME_A)
        self.kf(a, a + 0.01, "step", who="a", vis=1.0, x=xa, **reset)
        if cast.get("b"):
            self.kf(a, a + 0.01, "step", who="b", vis=1.0, x=HOME_B, **reset)
            self.b_in = True
        else:
            self.kf(a, a + 0.01, "step", who="b", vis=0.0)
            self.b_in = False

    def alive(self, at, dur, w, emo, gest=False):
        """Insaan jaisa dikhe: camera bolne wale pe (TV serial jaisa), bolte waqt haath ke ishaare, sunne wale
        ke chehre pe reaction."""
        self.close_n = getattr(self, "close_n", 0) + 1
        z, cy0 = STYLE.get("cam", (1.2, 1150))
        sc = STYLE["chars"][w]["scale"]
        if self.close_n % 3:                                     # 2 close-up, phir 1 wide
            T.kf(at - 0.05, at + 0.18, "io", cz=z * 1.3, cx=self.x(w), cy=cy0 - 140 * sc)
        else:
            T.kf(at - 0.05, at + 0.22, "io", cz=z, cx=560, cy=cy0)
        for j in range(max(1, int(dur / 0.85)) if gest else 0):
            s_ = at + 0.08 + j * 0.85
            self.kf(s_, s_ + 0.28, who=w, ua_r=52 if j % 2 == 0 else 28, la_r=92 if j % 2 == 0 else 50)
            self.kf(s_ + 0.42, s_ + 0.7, who=w, **ARMS_DOWN)
        o = "b" if w == "a" else "a"
        if self.b_in:
            react = {"angry": "scared", "funny": "laugh", "sarcastic": "angry", "shock": "shock", "excited": "happy",
                     "sad": "sad", "proud": "sneaky", "scared": "excited", "happy": "happy"}.get(emo, "neutral")
            self.expr(at + dur * 0.55, at + dur * 0.55 + 0.2, react, who=o)

    def vwho(self, who):
        """Awaaz ki pehchaan: news mein kirdaar badalte hain -> 'a@khabrilal' jaisi key."""
        typ = STYLE.get("cur", {}).get(who)
        return f"{who}@{typ}" if typ and f"{who}@{typ}" in STYLE["chars"] else who

    def talk(self, b):
        """Bolte waqt haath se ishaare (news anchor / reporter / koi bhi)."""
        a = self.t
        emo = b.get("emotion")
        face = {"angry": "angry", "excited": "excited", "shock": "excited", "funny": "happy", "happy": "happy",
                "proud": "happy", "sad": "sad"}.get(emo, "neutral")
        self.expr(a, a + 0.2, face if face in EXPR else "neutral")
        for k in range(4):
            s_ = a + 0.1 + k * 0.42
            self.kf(s_, s_ + 0.21, ua_r=55 if k % 2 == 0 else 30, la_r=95 if k % 2 == 0 else 55)
        self.kf(a + 1.8, a + 2.0, **ARMS_DOWN)
        if STYLE.get("tv") and scene_at(a) in ("studio", "judges"):     # TV jaisa dheere-dheere zoom-in
            z, cy = STYLE.get("cam", (1.2, 1150))
            T.kf(a, a + 3.5, "io", cz=z * 1.14, cx=380 if scene_at(a) == "studio" else 540, cy=cy - 70)
        self.t = a + 0.3

    def scorecard(self, b):
        """Judge score card uthata hai (number bada pop) + taaliyan/buzzer."""
        a = self.t
        sc = int(max(0, min(10, b.get("score", 5))))
        SCORES.append((a, int(b.get("judge", 0)), sc))
        self.kf(a, a + 0.2, ua_r=150, la_r=170)                 # haath upar (card)
        SFX.append((a, "pop", 0.7))
        SFX.append((a + 0.15, "clap" if sc >= 5 else "buzz", 0.7))
        self.kf(a + 1.0, a + 1.2, **ARMS_DOWN)
        self.t = a + 1.1

    def total(self, b):
        """Kul number + contestant ka reaction (khushi ya rona)."""
        a = self.t
        tot = int(b.get("total", 0))
        mx = int(b.get("max", 30))
        TOTALS.append((a, tot, mx))
        SFX.append((a, "drumroll", 0.7))
        good = tot >= mx * 0.5
        SFX.append((a + 1.2, "fanfare" if good else "trombone", 0.7))
        if good:
            self.dance(b)
        else:
            self.sad(b)
        self.t = max(self.t, a + 2.0)

    def punch(self, b):
        """Punchline ke baad: jhatke se zoom bolne wale pe + ba-dum-tss + reporter ka shocked chehra."""
        a = self.t
        z, cy = STYLE.get("cam", (1.2, 1150))
        T.kf(a, a + 0.12, "out", cz=z * 1.55, cx=self.x("b"), cy=cy - 280)
        SFX.append((a, "rimshot", 0.9))
        self.expr(a, a + 0.15, "excited", who="a")
        T.kf(a + 1.0, a + 1.2, "io", cz=z, cx=560, cy=cy)
        self.t = a + 1.15

    def cut(self, scene):
        """Flash cut se nayi jagah (prop haath mein ho toh saath rehta hai)."""
        a = self.t
        FLASHES.append(a)
        SCENE_TL.append((a, scene))
        SFX.append((a, "whoosh", 0.45))
        reset = dict(STAND, **EXPR["neutral"], red=0, steam=0, tears=0, sweat=0, zzz=0, dizzy=0, fire=0, wind=0,
                     shiver=0, laugh=0, flail=0, walk=0, lie=0, blanket=0, dumb=0, brush=0, foam=0, look=0)
        self.kf(a, a + 0.01, "step", who="a", x=HOME_A, **reset)
        if self.b_in:
            self.kf(a, a + 0.01, "step", who="b", x=HOME_B, **reset)
        T.kf(a, a + 0.01, "step", tv=0, cook=0, burnt=0, book=0, bus_x=1500, tread=0, ring=0, shake=0, g_level=1,
             g_hand=0, g_mouth=0, t_vis=0, dust=0)
        if self.state != "hand":                  # nayi jagah pe purana prop nahi dikhta (real life)
            T.kf(a, a + 0.01, "step", s_x=PROP_ON_TABLE[0], s_y=PROP_ON_TABLE[1], s_rot=0, s_scale=1, s_vis=0)
            if self.state != "gone":
                self.state = "hidden"
        z, cy = STYLE.get("cam", (1.2, 1150))
        T.kf(a, a + 0.01, "step", cz=z, cx=560, cy=cy)
        self.lying, self.glass_full = False, True
        self.t = a + 0.3

    def lie_down(self, a):
        """Bed (ya zameen) pe let jaana + kambal. Return: khatam time."""
        self.kf(a, a + 0.6, lie=1.0, lean=0, tilt=0, th_l=-35, sh_l=35, th_r=-28, sh_r=42,
                ua_l=-10, la_l=-5, ua_r=10, la_r=5)
        if self.has_bed():
            self.kf(a + 0.6, a + 1.0, blanket=1.0)
            T.kf(a + 0.3, a + 0.9, cz=1.3, cx=430, cy=1180)
        SFX.append((a + 0.55, "thud", 0.3))
        self.lying = True
        return a + 1.0

    def get_up(self, b=None, fast=False):
        if not self.lying:
            return
        a = self.t
        d = 0.25 if fast else 0.6
        self.kf(a, a + 0.2, blanket=0.0)
        self.kf(a + 0.1, a + 0.1 + d, lie=0.0, **STAND)
        self.cam_reset(a, a + 0.1 + d)
        self.lying = False
        self.t = a + 0.15 + d

    def yawn_sleep(self, b):
        a = self.t
        if self.has_bed() and not self.lying:
            self.go(BED_STAND_X)
            a = self.t
        self.expr(a, a + 0.4, "neutral", eye=0.2, mopen=1.0, mround=0)
        self.kf(a, a + 0.5, ua_l=-150, la_l=-200, ua_r=150, la_r=200, lean=-4)
        self.say(a + 0.2, b, "हाआआ...")
        self.kf(a + 1.0, a + 1.3, **ARMS_DOWN)
        if self.has_bed() or b.get("on_floor"):
            e = self.lie_down(a + 1.1)
            self.expr(e - 0.4, e, "sleep", zzz=1.0)
        else:                                      # class/office mein khade-khade / jhuk ke
            self.kf(a + 1.0, a + 1.4, lean=4, tilt=18)
            self.expr(a + 1.0, a + 1.4, "sleep", zzz=1.0)
            self.cam(a + 1.2, a + 1.6, 1.5, cy=930, e="io")
            e = a + 1.4
        SFX.append((e + 0.1, "snore", 0.5))
        self.t = e + 1.6

    def wake_up(self, b):
        a = self.t
        if "alarm" in STYLE.get("prop_name", "") and self.state == "table":
            T.kf(a, a + 0.05, ring=1.0)
            SFX.append((a, "ring", 0.6))
            T.kf(a + 1.3, a + 1.4, ring=0.0)
            if self.lying:                         # kambal mein karwat — "5 minute aur"
                self.expr(a + 0.2, a + 0.4, "pain", zzz=0.0)
            a += 0.6
        self.kf(a, a + 0.01, zzz=0.0)
        self.expr(a, a + 0.12, "shock", "back")
        self.bubble(a, a + 1.0, "!")
        self.say(a + 0.05, b, "हैं?!")
        SFX.append((a, "boing", 0.5))
        T.kf(a, a + 0.15, shake=0.8)
        T.kf(a + 0.4, a + 0.6, shake=0.0)
        if self.lying:
            self.t = a + 0.2
            self.get_up(fast=True)
            a2 = self.t
            self.kf(a2, a2 + 0.15, "out", y=-90, ua_l=-150, la_l=-170, ua_r=150, la_r=170)
            self.kf(a2 + 0.15, a2 + 0.45, "in", y=0)
            self.kf(a2 + 0.8, a2 + 1.1, **ARMS_DOWN)
            self.expr(a2 + 0.8, a2 + 1.1, "neutral", eye=1.2)
            self.t = a2 + 1.15
            return
        self.kf(a, a + 0.15, "out", y=-120, lean=0, tilt=0, ua_l=-150, la_l=-170, ua_r=150, la_r=170)
        self.kf(a + 0.15, a + 0.45, "in", y=0)
        self.cam_reset(a, a + 0.3)
        self.kf(a + 0.9, a + 1.2, **ARMS_DOWN)
        self.expr(a + 0.9, a + 1.2, "neutral", eye=1.2)
        self.t = a + 1.25

    def treadmill(self, b):
        if scene_at(self.t) != "gym":
            return self.exercise(b)
        self.go(TREAD_X)
        a = self.t
        self.kf(a, a + 0.25, "out", y=-48)                     # deck pe chadhna
        T.kf(a + 0.2, a + 0.3, tread=1.0)
        T.kf(a, a + 0.4, cz=1.3, cx=TREAD_X + 60, cy=1150)
        self.expr(a + 0.2, a + 0.4, "happy")
        self.kf(a + 0.3, a + 0.5, walk=1.0, walk_hz=2.4)
        self.kf(a + 1.0, a + 2.2, sweat=1.0, red=0.5, walk_hz=3.2)
        self.expr(a + 1.6, a + 1.9, "pain", eye=0.3, smile=-0.4)
        self.say(a + 1.4, b, "हुँह... हुँह...")
        f = a + 2.6                                              # speed badh gayi!
        self.kf(f, f + 0.2, walk_hz=4.8, flail=1.0)
        self.expr(f, f + 0.15, "shock")
        self.bubble(f, f + 0.9, "!")
        SFX.append((f, "boing", 0.4))
        g = f + 0.9                                              # peeche gir jaana
        self.kf(g, g + 0.1, walk=0.0, flail=0.0)
        self.kf(g, g + 0.45, "out", x=TREAD_X + 280, lean=-80, th_l=60, sh_l=80, th_r=80, sh_r=95, y=60,
                ua_l=-150, ua_r=150)
        T.kf(g + 0.4, g + 0.5, "out", shake=1.0)
        T.kf(g + 0.1, g + 0.2, tread=0.0)
        SFX.extend([(g, "whoosh", 0.5), (g + 0.45, "splat", 0.6)])
        self.expr(g + 0.45, g + 0.6, "pain", dizzy=1.0)
        T.kf(g + 0.7, g + 0.9, shake=0.0)
        self.cam_reset(g + 0.2, g + 0.6)
        e = g + 2.0
        self.kf(e, e + 0.5, dizzy=0.0, sweat=0.0, red=0.0, **STAND)
        self.expr(e, e + 0.5, "neutral", eye=0.8)
        self.t = e + 0.55

    def watch_tv(self, b):
        self.go(520)
        a = self.t
        T.kf(a, a + 0.05, "step", tv=1.0)
        SFX.append((a, "pop", 0.4))
        self.kf(a, a + 0.3, look=0.7, px=1.0, tilt=4)
        self.expr(a + 0.3, a + 0.5, "happy", px=1.0)
        self.kf(a + 0.8, a + 1.0, laugh=0.8)
        self.expr(a + 0.8, a + 1.0, "laugh")
        self.say(a + 0.9, b, "हा हा हा!")
        self.kf(a + 1.9, a + 2.0, laugh=0.0)
        self.expr(a + 2.0, a + 2.12, "shock", "back", px=1.0)
        self.bubble(a + 2.0, a + 2.9, "!")
        SFX.append((a + 2.0, "boing", 0.4))
        self.kf(a + 3.0, a + 3.3, look=0.0, tilt=0)
        self.expr(a + 3.0, a + 3.3, "neutral")
        T.kf(a + 3.2, a + 3.25, "step", tv=0.0)
        self.t = a + 3.35

    def cook(self, b):
        if abs(self.x() - TABLE_X) > 40:
            self.go(TABLE_X)
        a = self.t
        T.kf(a, a + 0.05, "step", cook=1.0)
        SFX.extend([(a, "pop", 0.3), (a + 0.3, "sizzle", 0.35), (a + 1.0, "sizzle", 0.35)])
        self.expr(a, a + 0.3, "happy", px=1.0)
        for k in range(8):                                    # karchhi chalana
            s_ = a + 0.3 + k * 0.22
            self.kf(s_, s_ + 0.11, ua_r=70, la_r=50)
            self.kf(s_ + 0.11, s_ + 0.22, ua_r=55, la_r=95)
        self.say(a + 0.6, b, "म्म्म... खुशबू!")
        f = a + 2.2                                           # jal gaya!
        T.kf(f, f + 0.6, burnt=1.0)
        self.expr(f + 0.3, f + 0.42, "shock", "back", px=1.0)
        self.bubble(f + 0.3, f + 1.2, "!")
        SFX.append((f + 0.3, "boing", 0.4))
        self.kf(f + 0.5, f + 0.7, flail=0.8, ua_l=-120, ua_r=120)
        self.kf(f + 1.5, f + 1.8, flail=0.0, **ARMS_DOWN)
        T.kf(f + 1.6, f + 1.7, "step", cook=0.0)
        T.kf(f + 1.7, f + 2.4, burnt=0.0)
        self.expr(f + 1.6, f + 1.9, "sad", tears=0)
        self.t = f + 2.0

    def study(self, b):
        if abs(self.x() - TABLE_X) > 40:
            self.go(TABLE_X)
        a = self.t
        T.kf(a, a + 0.05, "step", book=1.0)
        self.kf(a, a + 0.4, lean=22, tilt=8, ua_l=40, la_l=80, ua_r=60, la_r=85)
        for k in range(4):                                    # aankhein line pe chalti
            s_ = a + 0.4 + k * 0.45
            self.kf(s_, s_ + 0.4, px=1.0 if k % 2 == 0 else -0.2, py=0.8)
        self.expr(a + 2.0, a + 2.6, "sleepy" if "sleepy" in EXPR else "sleep", eye=0.3)
        self.kf(a + 2.6, a + 2.9, "in", lean=38, tilt=25, zzz=1.0)        # sar kitaab pe
        SFX.extend([(a + 2.9, "thud", 0.4), (a + 3.1, "snore", 0.4)])
        self.expr(a + 2.6, a + 2.9, "sleep")
        w = a + 4.3                                           # jhatke se jaagna
        self.kf(w, w + 0.15, "out", lean=-4, tilt=0, zzz=0.0)
        self.expr(w, w + 0.12, "shock", "back")
        self.bubble(w, w + 0.9, "!")
        SFX.append((w, "boing", 0.4))
        self.say(w + 0.05, b, "हैं?! मैं पढ़ रहा था!")
        self.kf(w + 0.9, w + 1.2, lean=0, **ARMS_DOWN)
        T.kf(w + 1.1, w + 1.15, "step", book=0.0)
        self.expr(w + 0.9, w + 1.2, "neutral")
        self.t = w + 1.25

    def type_computer(self, b):
        if abs(self.x() - TABLE_X) > 40:
            self.go(TABLE_X)
        a = self.t
        self.kf(a, a + 0.3, lean=14, ua_l=55, la_l=85, ua_r=70, la_r=90, look=0.6, px=1.0)
        self.expr(a, a + 0.3, "neutral", eye=1.1, brow=-0.4, smile=0.0, px=1.0)
        for k in range(14):
            s_ = a + 0.35 + k * 0.13
            self.kf(s_, s_ + 0.065, la_l=75 if k % 2 else 95, la_r=100 if k % 2 else 80)
            SFX.append((s_, "tick", 0.35))
        self.kf(a + 1.0, a + 2.2, sweat=1.0, red=0.3)
        self.say(a + 0.8, b, "डेडलाइन... डेडलाइन...")
        self.expr(a + 2.2, a + 2.4, "pain", eye=0.0)
        self.kf(a + 2.4, a + 2.7, lean=0, look=0.0, sweat=0.0, red=0.0, **ARMS_DOWN)
        self.expr(a + 2.5, a + 2.8, "neutral")
        self.t = a + 2.85

    def brush_teeth(self, b):
        self.go(520)
        a = self.t
        self.kf(a, a + 0.05, "step", brush=1.0)
        self.kf(a, a + 0.35, ua_r=-25, la_r=-150, look=0.5, px=1.0)
        self.expr(a + 0.3, a + 0.5, "neutral", eye=0.7, mopen=0.3, smile=0.6)
        for k in range(10):
            s_ = a + 0.4 + k * 0.16
            self.kf(s_, s_ + 0.08, la_r=-140)
            self.kf(s_ + 0.08, s_ + 0.16, la_r=-160)
        self.kf(a + 0.6, a + 1.6, foam=1.0)
        SFX.extend([(a + 0.5, "crunch", 0.2), (a + 1.2, "crunch", 0.2)])
        self.say(a + 1.0, b, "क्श्श्श...")
        self.kf(a + 2.1, a + 2.4, foam=0.0, ua_r=12, la_r=6, look=0.0)
        self.kf(a + 2.2, a + 2.25, "step", brush=0.0)
        self.expr(a + 2.2, a + 2.5, "happy")
        self.t = a + 2.55

    def wait_bus(self, b):
        self.go(600)
        a = self.t
        self.kf(a, a + 0.3, ua_l=-30, la_l=-160, look=-0.3, px=-0.5, py=0.4)     # ghadi dekhna
        self.expr(a, a + 0.3, "neutral", eye=0.8, brow=0.4, smile=-0.2)
        for k in range(5):                                                        # pair thapthapana
            s_ = a + 0.4 + k * 0.3
            self.kf(s_, s_ + 0.15, th_r=30, sh_r=-10)
            self.kf(s_ + 0.15, s_ + 0.3, th_r=7, sh_r=7)
            SFX.append((s_ + 0.15, "step", 0.25))
        self.say(a + 0.8, b, "बस कब आएगी?")
        g = a + 2.0                                                               # bus aayi... aur nikal gayi
        self.kf(g, g + 0.3, ua_l=-12, la_l=-6, look=0.7, px=1.0, py=0)
        T.kf(g, g + 0.01, "step", bus_x=1450.0)
        T.kf(g + 0.05, g + 1.4, "lin", bus_x=-650.0)
        SFX.extend([(g + 0.1, "whoosh", 0.6), (g + 0.4, "whoosh", 0.5)])
        self.expr(g + 0.4, g + 0.55, "excited", px=1.0)
        self.kf(g + 0.4, g + 0.6, ua_r=150, la_r=180)                            # haath hila ke rokna
        self.expr(g + 1.0, g + 1.12, "shock", px=-1.0)
        self.bubble(g + 1.0, g + 1.8, "!")
        h = g + 1.4
        self.kf(h, h + 0.2, flail=0.7, look=-0.7, px=-1.0)
        e = self.walk_to(380, start=h, run=True)
        self.say(h + 0.1, {}, "रुको! रुको!")
        self.kf(e, e + 0.3, flail=0.0, **ARMS_DOWN)
        self.expr(e, e + 0.3, "angry", red=0.6)
        self.kf(e + 0.8, e + 1.1, red=0.0)
        self.t = e + 1.15

    def lift_weights(self, b):
        if abs(self.x() - TABLE_X) > 40:
            self.go(TABLE_X)
        a = self.t
        self.kf(a, a + 0.3, lean=20, ua_r=60, la_r=50)
        self.kf(a + 0.3, a + 0.35, "step", dumb=1.0)
        SFX.append((a + 0.32, "thud", 0.3))
        self.kf(a + 0.4, a + 0.7, lean=0, ua_l=-10, la_l=-5, ua_r=10, la_r=5)
        self.expr(a + 0.4, a + 0.6, "cool")
        for k in range(5):
            s_ = a + 0.8 + k * 0.4
            self.kf(s_, s_ + 0.2, la_l=170, la_r=-170)
            self.kf(s_ + 0.2, s_ + 0.4, la_l=-5, la_r=5)
        self.kf(a + 1.4, a + 2.8, sweat=1.0, red=0.7)
        self.expr(a + 1.8, a + 2.1, "pain", eye=0.0)
        self.say(a + 1.0, b, "हुँह!")
        e = a + 2.9                                              # haath jawab de gaye
        self.kf(e, e + 0.15, "out", dumb=0.0, lean=10, ua_l=-12, la_l=-6, ua_r=12, la_r=6)
        SFX.extend([(e + 0.1, "thud", 0.6), (e + 0.1, "boing", 0.3)])
        T.kf(e + 0.1, e + 0.2, "out", shake=0.7)
        T.kf(e + 0.3, e + 0.5, shake=0.0)
        self.kf(e + 0.6, e + 0.9, lean=0, sweat=0.0, red=0.0)
        self.expr(e + 0.6, e + 0.9, "neutral")
        self.t = e + 0.95

    def sneeze(self, b):
        a = self.t
        for k in range(2):
            s = a + k * 0.5
            self.expr(s, s + 0.3, "neutral", eye=0.3 + 0.2 * k, mopen=0.5, brow=0.8, smile=-0.2)
            self.kf(s, s + 0.3, lean=-8 - 4 * k, tilt=-10 - 5 * k)
        self.say(a, b, "आ... आ... छी!")
        s = a + 1.1
        self.expr(s, s + 0.08, "pain", "lin")
        self.kf(s, s + 0.1, "out", lean=18, tilt=16, wind=1.0)
        T.kf(s, s + 0.1, "out", shake=1.0)
        SFX.append((s, "whoosh", 0.6))
        T.kf(s + 0.3, s + 0.5, shake=0.0)
        self.kf(s + 0.5, s + 0.8, lean=0, tilt=0, wind=0.0)
        self.expr(s + 0.6, s + 0.8, "neutral")
        self.t = s + 0.85

    def exercise(self, b):
        a = self.t
        self.expr(a, a + 0.2, "neutral", eye=0.8, smile=0.0, brow=-0.3)
        for k in range(5):
            s = a + k * 0.36
            self.kf(s, s + 0.18, ua_l=-165, la_l=-175, ua_r=165, la_r=175, th_l=-28, sh_l=-28, th_r=28, sh_r=28)
            self.kf(s + 0.18, s + 0.36, ua_l=-15, la_l=-8, ua_r=15, la_r=8, th_l=-7, sh_l=-7, th_r=7, sh_r=7)
            SFX.append((s + 0.18, "step", 0.3))
        self.kf(a + 0.8, a + 1.8, sweat=1.0, red=0.4)
        self.say(a + 0.4, b, "हुँह! हुँह!")
        self.expr(a + 1.9, a + 2.1, "pain", "io", eye=0.0)
        self.kf(a + 1.9, a + 2.2, lean=20)
        self.kf(a + 2.6, a + 2.9, lean=0, sweat=0.0, red=0.0)
        self.expr(a + 2.6, a + 2.9, "neutral")
        self.t = a + 2.95

    def slip_fall(self, b):
        a = self.t
        self.expr(a, a + 0.1, "shock")
        self.kf(a, a + 0.15, "out", th_r=60, sh_r=70, ua_l=-150, ua_r=150, lean=-20)
        SFX.append((a, "boing", 0.5))
        self.kf(a + 0.15, a + 0.45, "in", lean=-80, th_l=60, sh_l=80, th_r=80, sh_r=95, y=60)
        T.kf(a + 0.45, a + 0.55, "out", shake=1.0)
        SFX.append((a + 0.45, "splat", 0.6))
        self.say(a + 0.2, b, "आआ!")
        self.expr(a + 0.5, a + 0.7, "pain", dizzy=1.0)
        T.kf(a + 0.7, a + 0.9, shake=0.0)
        self.cam(a + 0.5, a + 0.8, 1.5, cy=1200, e="io")
        e = a + 2.0
        self.kf(e, e + 0.5, dizzy=0.0, **STAND)
        self.expr(e, e + 0.5, "neutral", eye=0.8)
        self.cam_reset(e, e + 0.5)
        self.t = e + 0.55

    def hide(self, b):
        a = self.t
        self.expr(a, a + 0.2, "scared", px=1.0)
        self.kf(a, a + 0.35, lean=30, th_l=-95, sh_l=20, th_r=-60, sh_r=40, ua_l=-120, la_l=-160, ua_r=120, la_r=160)
        self.say(a + 0.2, b, "श्श्श...")
        self.kf(a + 0.6, a + 0.8, px=-1.0)
        self.kf(a + 1.1, a + 1.3, px=1.0)
        self.kf(a + 1.7, a + 2.0, **STAND)
        self.expr(a + 1.7, a + 2.0, "neutral")
        self.t = a + 2.05

    def run_away(self, b):
        a = self.t
        self.expr(a, a + 0.15, "scared")
        self.kf(a, a + 0.15, flail=1.0, ua_l=-150, ua_r=150)
        self.say(a + 0.05, b, "बचाओ!")
        d = -1 if self.x() < 540 else 1
        end = self.walk_to(-260 if d < 0 else 1340, start=a + 0.1, run=True)
        self.kf(end - 0.1, end, flail=0.0, **ARMS_DOWN)
        SFX.append((a, "whoosh", 0.4))
        self.t = end + 0.4
        self.go(HOME_A if self.who == "a" else HOME_B, run=True)

    def laugh(self, b):
        a = self.t
        self.expr(a, a + 0.25, "laugh")
        self.kf(a, a + 0.3, laugh=1.0, lean=-6, ua_l=-150, la_l=-175, thumb=1.0)
        self.say(a + 0.3, b, "हा हा हा हा!")
        SFX.append((a + 0.15, "sparkle", 0.4))
        if self.b_in:
            o = self.other
            self.expr(a + 0.4, a + 0.6, "laugh", who=o)
            self.kf(a + 0.4, a + 0.7, laugh=1.0, who=o)
            T.kf(a + 0.8, a + 1.2, cz=1.25, cx=(self.x() + self.x(o)) / 2, cy=1100)
        else:
            T.kf(a + 0.8, a + 1.2, cz=1.4, cx=self.x(), cy=1080)
        self.t = a + 2.4

    def fact(self, b):
        txt = strip_emoji(b.get("text"))[:48]
        vis = b.get("visual") if isinstance(b.get("visual"), dict) else {}
        typ = vis.get("type") if vis.get("type") in VIS_TYPES else ("count" if vis.get("n") and vis.get("b") else
                                                                     "become" if vis.get("b") else "counter" if vis.get("n") else "grow")
        def info(name, default):
            return PR.find(name) if name and PR.find(name) else (PR.find(default) if default else None)
        a_info = info(vis.get("a") or b.get("icon"), "red question mark") or ("builtin", "samosa")
        if a_info[0] == "openmoji":
            STYLE["om"] = True
        defaults = {"count": "red heart", "grow": "sun", "shrink": "snowflake", "travel": "globe showing asia-australia",
                    "sleep": "alarm clock", "old": "hourglass done", "many": "spoon", "compare": "red question mark",
                    "become": "sparkles"}
        b_info = info(vis.get("b"), defaults.get(typ))
        try:
            n = int(float(str(vis.get("n", 3)).replace(",", "")))
        except ValueError:
            n = 3
        spec = dict(type=typ, a=a_info, b=b_info, n=max(1, n), label=strip_emoji(vis.get("label"))[:20],
                    unit=strip_emoji(vis.get("unit"))[:20], bigger=vis.get("bigger", "a"))
        if self.x() > 320:                       # stickman side mein, demo beech mein
            self.go(250)
        a = self.t
        dur = 5.2
        T.kf(a, a + 0.01, "step", s_vis=0.0)
        self.cam_reset(a, a + 0.3)
        DEMOS.append((a, a + dur, spec))
        if txt and b.get("speak", True):
            self.line(a + 0.3, txt, sub=False)
        if txt:
            TEXTS.append((a + 0.4, a + dur, txt, 1720, 96 if len(txt) <= 18 else (80 if len(txt) <= 26 else 66),
                          (255, 255, 255)))
        # sfx timeline per template
        tl = {"count": [(0.25 + i * 0.45 / min(n, 10), "pop", 0.5) for i in range(min(n, 10))],
              "grow": [(0.3, "rise", 0.5)], "shrink": [(0.3, "fall", 0.5)], "compare": [(0.4, "rise", 0.4), (0.7, "ding", 0.5)],
              "become": [(0.35, "whoosh", 0.4), (0.55, "sparkle", 0.5)], "travel": [(0.25, "whoosh", 0.5), (0.75, "ding", 0.5)],
              "counter": [(0.2 + k * 0.05, "tick", 0.3) for k in range(11)] + [(0.75, "ding", 0.5)],
              "cant": [(0.2, "boing", 0.35), (0.4, "boing", 0.35), (0.65, "buzz", 0.5)],
              "sleep": [(0.2, "snore", 0.45)], "old": [(0.2 + k * 0.05, "tick", 0.3) for k in range(11)] + [(0.75, "ding", 0.5)],
              "many": [(0.2 + k * 0.05, "pop", 0.25) for k in range(11)] + [(0.78, "ding", 0.5)]}
        SFX.append((a, "pop", 0.5))
        for u, name, g in tl[typ]:
            SFX.append((a + u * dur, name, g))
        # stickman: demo ki taraf ishara, dekhna, phir climax pe reaction
        self.expr(a, a + 0.3, "neutral", eye=1.1, px=1.0, py=-0.3, brow=0.5, smile=0.3)
        self.kf(a, a + 0.35, look=0.7, ua_r=95, la_r=75, tilt=6)
        r = a + dur * 0.76
        react = str(b.get("react") or random.Random(txt).choice(["shock", "excited", "idea"]))
        self.kf(r, r + 0.25, ua_r=12, la_r=6, tilt=0)
        if react == "shock":
            self.expr(r, r + 0.12, "shock", "back", py=-0.3, px=0.6)
            self.kf(r, r + 0.15, "out", y=-70)
            self.kf(r + 0.15, r + 0.4, "in", y=0)
            self.bubble(r, r + 1.0, "!")
        elif react == "idea":
            self.expr(r, r + 0.15, "excited", px=0.6, py=-1)
            self.bubble(r, r + 1.1, "💡")
        else:
            self.expr(r, r + 0.2, "excited", sparkle=1.0, px=0.6)
            self.kf(r + 0.9, r + 1.1, sparkle=0.0)
        self.say(r + 0.05, b, random.Random(txt + "v").choice(["वाह!", "क्या?!", "अरे बाप रे!", "सच में?", "ओहो!"]))
        self.expr(a + dur - 0.3, a + dur, "happy", px=0.0)
        self.kf(a + dur - 0.3, a + dur, look=0.0)
        self.t = a + dur + 0.15

    def segment(self, b):
        """Naya hissa: '3 तरह के लोग' / 'उम्मीद vs हकीकत' / 'पहले vs अब' — flash cut, banner, sab reset."""
        a = self.t
        txt = clean_caption(b.get("text"))[:24]
        BANNERS[:] = [(x0, min(x1, a), tx) for x0, x1, tx in BANNERS]
        if txt:
            BANNERS.append((a, 999, txt))
            self.banner_say = txt
        FLASHES.append(a)
        if b.get("scene") in ALL_SCENES:
            SCENE_TL.append((a, b["scene"]))
        SFX.append((a, "whoosh", 0.5))
        reset = dict(STAND, **EXPR["neutral"], red=0, steam=0, tears=0, sweat=0, love=0, zzz=0, dizzy=0, cool=0,
                     fire=0, wind=0, shiver=0, laugh=0, flail=0, walk=0, sparkle=0, thumb=0, look=0,
                     lie=0, blanket=0, dumb=0, brush=0, foam=0)
        self.kf(a, a + 0.01, "step", who="a", vis=1.0, x=HOME_A, **reset)
        if self.b_in:
            self.kf(a, a + 0.01, "step", who="b", x=HOME_B, **reset)
        is_fact = STYLE.get("is_fact")
        T.kf(a, a + 0.01, "step", s_x=PROP_ON_TABLE[0], s_y=PROP_ON_TABLE[1], s_rot=0, s_hand=0, s_handb=0,
             s_mouth=0, s_mouthb=0, s_scale=1, s_vis=0 if is_fact else 1, g_hand=0, g_mouth=0, g_level=1,
             t_vis=0, dust=0, shake=0, ring=0, tread=0, tv=0, cook=0, burnt=0, book=0, bus_x=1500)
        z, cy = STYLE.get("cam", (1.2, 1150))
        T.kf(a, a + 0.01, "step", cz=z, cx=560, cy=cy)
        if isinstance(b.get("cast"), dict):
            self.news_cast(a, b, reset)
        if b.get("breaking"):
            NEWS_BRK.append((a, strip_emoji(b["breaking"])[:20]))
            SFX.append((a + 0.05, "newshit", 0.8))
        if isinstance(b.get("news_lt"), (list, tuple)) and len(b["news_lt"]) == 2:
            NEWS_LT[:] = [(x0, min(x1, a), lb, tx) for x0, x1, lb, tx in NEWS_LT]
            NEWS_LT.append((a, 999, str(b["news_lt"][0])[:24], strip_emoji(b["news_lt"][1])[:40]))
        if b.get("new_look", True) and self.seg_count > 0:
            LOOKS.append((a, "a", random.Random(txt).choice(list(COLORS.values())[:8])))
        self.seg_count += 1
        self.state, self.holder, self.glass_full = "table", None, True
        self.lying = False
        self.t = a + (0.15 if STYLE.get("tv") else 0.35)
        if getattr(self, "banner_say", None):
            if b.get("say", True):
                self.t += self.line(self.t, self.banner_say, who="a", sub=False, emo="excited")
            self.banner_say = None

    def caption(self, b):
        txt = clean_caption(b.get("text"))
        if txt:
            d_ = self.line(self.t + 0.1, txt, sub=False, emo=b.get("emotion") or "excited")
            TEXTS.append((self.t, self.t + max(2.3, d_ + 0.4), txt, 1700, 104, (255, 255, 255)))
            SFX.append((self.t, "ding", 0.6))
            self.t += max(0.3, d_)
        else:
            self.t += 0.3

    # ───────── do characters ─────────
    def need_b(self):
        if not self.has_b:
            return False
        if not self.b_in:
            w = self.who
            self.enter({})
            self.who = w
        return True

    def face_each_other(self, t0, t1):
        d = 1 if self.x("b") > self.x("a") else -1
        self.kf(t0, t1, who="a", px=d, look=0.6 * d)
        self.kf(t0, t1, who="b", px=-d, look=-0.6 * d)

    def scold(self, b):
        if not self.need_b():
            return self.angry(b)
        o = self.other
        d = self.toward_other()
        if abs(self.x() - self.x(o)) > 380:
            self.go(self.x(o) - 300 * d)
        a = self.t
        self.face_each_other(a, a + 0.2)
        self.expr(a, a + 0.25, "angry", red=0.8, steam=1.0, px=d)
        arm = dict(ua_r=95, la_r=95) if d > 0 else dict(ua_l=-95, la_l=-95)
        self.kf(a, a + 0.25, lean=8 * d, **arm)
        for k in range(3):
            s = a + 0.3 + k * 0.3
            self.kf(s, s + 0.15, **({"la_r": 70} if d > 0 else {"la_l": -70}))
            self.kf(s + 0.15, s + 0.3, **({"la_r": 95} if d > 0 else {"la_l": -95}))
        self.say(a + 0.3, b, "ऐ!")
        self.expr(a + 0.3, a + 0.5, "scared", who=o, sweat=1.0, px=-d)
        self.kf(a + 0.3, a + 0.5, who=o, shiver=1.0, lean=-10 * d, ua_l=-40, la_l=-150, ua_r=40, la_r=150)
        T.kf(a + 0.3, a + 0.6, cz=1.3, cx=(self.x() + self.x(o)) / 2, cy=1080)
        e = a + 1.8
        self.kf(e, e + 0.3, red=0.0, steam=0.0, lean=0, **ARMS_DOWN)
        self.expr(e, e + 0.3, "neutral")
        self.kf(e, e + 0.3, who=o, shiver=0.0, sweat=0.0, lean=0, **ARMS_DOWN)
        self.expr(e, e + 0.3, "sad", who=o, tears=0)
        self.cam_reset(e, e + 0.3)
        self.t = e + 0.35

    def throw_item(self, b):
        if not self.need_b():
            return self.angry(b)
        a, o = self.t, self.other
        d = self.toward_other()
        self.expr(a, a + 0.2, "angry", red=0.7, px=d)
        if d > 0:
            self.kf(a, a + 0.35, ua_r=-160, la_r=-200, lean=-10)
        else:
            self.kf(a, a + 0.35, ua_l=160, la_l=200, lean=10)
        self.say(a + 0.1, b, "ये ले!")
        r = a + 0.5
        hand = self.hand_at(r, "r" if d > 0 else "l")
        if d > 0:
            self.kf(r - 0.1, r + 0.05, "out", ua_r=80, la_r=80, lean=10)
        else:
            self.kf(r - 0.1, r + 0.05, "out", ua_l=-80, la_l=-80, lean=-10)
        target = self.skel(r + 0.5, o)["head"]
        T.kf(r - 0.01, r, "step", t_x=hand[0], t_y=hand[1], t_vis=1.0, t_rot=0)
        T.kf(r, r + 0.5, "lin", t_x=target[0], t_rot=720 * d)
        T.kf(r, r + 0.25, "out", t_y=min(hand[1], target[1]) - 200)
        T.kf(r + 0.25, r + 0.5, "in", t_y=target[1])
        SFX.append((r, "whoosh", 0.5))
        h = r + 0.5
        SFX.extend([(h, "thud", 0.7), (h, "boing", 0.4)])
        self.expr(h, h + 0.08, "pain", "lin", who=o, dizzy=1.0)
        self.kf(h, h + 0.12, "out", who=o, tilt=-20 * d, lean=-12 * d)
        T.kf(h, h + 0.1, "out", shake=1.0)
        T.kf(h + 0.3, h + 0.5, shake=0.0)
        self.bubble(h, h + 1.0, "!", who=o)
        self.say(h + 0.05, {}, "आउच!", who=o)
        T.kf(h, h + 0.5, "in", t_x=target[0] - 120 * d, t_y=GROUND - 30, t_rot=900 * d)
        T.kf(h + 1.2, h + 1.21, "step", t_vis=0.0)
        self.cam(h, h + 0.2, 1.5, who=o, cy=900)
        self.kf(a + 0.9, a + 1.2, red=0.0, lean=0, **ARMS_DOWN)
        self.expr(a + 1.0, a + 1.2, "sneaky", smile=1.0)
        e = h + 1.4
        self.kf(e, e + 0.3, who=o, dizzy=0.0, tilt=0, lean=0)
        self.expr(e, e + 0.3, "sad", who=o, tears=0)
        self.cam_reset(e, e + 0.3)
        self.t = e + 0.35

    def chase(self, b):
        if not self.need_b():
            return self.run_away(b)
        a, o = self.t, self.other
        self.expr(a, a + 0.2, "angry", red=0.6)
        self.expr(a, a + 0.2, "scared", who=o)
        self.say(a + 0.1, b, "रुक!")
        self.say(a + 0.4, {}, "बचाओ!", who=o)
        self.kf(a, a + 0.2, who=o, flail=1.0)
        e1 = self.walk_to(-260, who=o, start=a + 0.2, run=True)
        e2 = self.walk_to(-200, start=a + 0.45, run=True)
        e = max(e1, e2) + 0.5
        self.kf(e, e + 0.01, "step", who=o, x=-260)
        self.kf(e, e + 0.01, "step", x=-460)
        home_o = HOME_B if o == "b" else HOME_A
        home_s = home_o - 260 if o == "b" else home_o + 260
        e3 = self.walk_to(home_o, who=o, start=e + 0.05, run=True)
        e4 = self.walk_to(home_s, start=e + 0.3, run=True)
        self.kf(e3 - 0.1, e3, who=o, flail=0.0, **ARMS_DOWN)
        self.expr(e4, e4 + 0.2, "sneaky", smile=1.0)
        self.expr(e3, e3 + 0.2, "sad", who=o, tears=0)
        self.t = max(e3, e4) + 0.2

    def give(self, b):
        if not self.need_b() or not self.ensure_in_hand():
            return
        o = self.other
        d = self.toward_other()
        if abs(self.x() - self.x(o)) > 300:
            self.go(self.x(o) - 240 * d)
        a = self.t
        self.face_each_other(a, a + 0.2)
        self.expr(a, a + 0.2, "happy")
        self.kf(a, a + 0.35, ua_r=70 if d > 0 else -30, la_r=80 if d > 0 else -60)
        self.kf(a + 0.15, a + 0.45, who=o, ua_r=70 if d < 0 else -30, la_r=80 if d < 0 else -60)
        T.kf(a + 0.45, a + 0.7, **{self.hk(o): 1.0})
        T.kf(a + 0.7, a + 0.71, "step", **{self.hk(): 0.0})
        SFX.append((a + 0.6, "pop", 0.4))
        self.expr(a + 0.6, a + 0.8, "excited", who=o, sparkle=1.0)
        self.say(a + 0.65, {}, "वाह!", who=o)
        self.say(a + 0.1, b)
        self.kf(a + 0.9, a + 1.2, **ARMS_DOWN)
        self.kf(a + 0.9, a + 1.2, who=o, ua_r=20, la_r=-40, sparkle=0.0)
        self.holder = o
        self.t = a + 1.3

    def snatch(self, b):
        if not self.need_b():
            return
        o = self.other
        if self.state != "hand" or self.holder != o:
            if self.state == "table":
                return self.grab(b)
            return
        d = self.toward_other()
        self.go(self.x(o) - 170 * d, run=True)
        a = self.t
        self.expr(a, a + 0.15, "sneaky", smile=1.0, px=d)
        self.kf(a, a + 0.2, ua_r=80 if d > 0 else -40, la_r=90 if d > 0 else -80)
        T.kf(a + 0.2, a + 0.21, "step", **{self.hk(): 0.0})
        T.kf(a + 0.2, a + 0.4, **{self.hk(): 1.0})
        T.kf(a + 0.4, a + 0.41, "step", **{self.hk(o): 0.0})
        SFX.append((a + 0.3, "whoosh", 0.4))
        self.say(a + 0.3, b, "हे हे!")
        self.expr(a + 0.4, a + 0.55, "shock", who=o)
        self.bubble(a + 0.4, a + 1.2, "!", who=o)
        self.kf(a + 0.5, a + 0.8, ua_r=20, la_r=-40)
        self.holder = self.who
        self.t = self.walk_to(self.x(o) - 380 * d, start=a + 0.6, run=True)
        self.expr(self.t, self.t + 0.3, "angry", who=o, red=0.7)
        self.kf(self.t + 0.6, self.t + 0.9, who=o, red=0.0)

    def high_five(self, b):
        if not self.need_b():
            return self.cheer(b)
        o = self.other
        mid = (self.x() + self.x(o)) / 2
        d = self.toward_other()
        e1 = self.walk_to(mid - 120 * d, start=self.t)
        e2 = self.walk_to(mid + 120 * d, who=o, start=self.t)
        a = max(e1, e2)
        self.expr(a, a + 0.2, "excited")
        self.expr(a, a + 0.2, "excited", who=o)
        self.kf(a, a + 0.25, ua_r=130 if d > 0 else -60, la_r=160 if d > 0 else -150)
        self.kf(a, a + 0.25, who=o, ua_l=-130 if d > 0 else 60, la_l=-160 if d > 0 else 150)
        SFX.extend([(a + 0.25, "clap", 0.7), (a + 0.25, "sparkle", 0.4)])
        self.say(a + 0.25, b, "येएए!")
        self.kf(a + 0.9, a + 1.2, **ARMS_DOWN)
        self.kf(a + 0.9, a + 1.2, who=o, **ARMS_DOWN)
        self.expr(a + 0.9, a + 1.1, "happy")
        self.expr(a + 0.9, a + 1.1, "happy", who=o)
        self.t = a + 1.25

    def point_laugh(self, b):
        if not self.need_b():
            return self.laugh(b)
        a, o = self.t, self.other
        d = self.toward_other()
        self.face_each_other(a, a + 0.2)
        self.expr(a, a + 0.2, "laugh")
        self.kf(a, a + 0.25, laugh=1.0, **(dict(ua_r=95, la_r=95) if d > 0 else dict(ua_l=-95, la_l=-95)))
        self.say(a + 0.2, b, "हा हा हा!")
        self.expr(a + 0.3, a + 0.5, "angry", who=o, red=0.6)
        T.kf(a + 0.3, a + 0.6, cz=1.25, cx=(self.x() + self.x(o)) / 2, cy=1100)
        self.t = a + 2.2

    def prep(self, act):
        """Activity se pehle: sahi jagah (flash cut) aur bed se uthna."""
        need = NEEDS_SCENE.get(act)
        if need and scene_at(self.t) not in need:
            night = any(w in str(self.story.get("title", "")) + str(self.story.get("hook", ""))
                        for w in ("रात", "night", "नींद"))
            self.cut("bedroom_night" if (need[0] == "bedroom" and night) else need[0])
        if self.lying and act not in ("wake_up", "yawn_sleep", "think", "caption", "segment", "get_up", "sad",
                                      "love", "scared"):
            self.get_up()

    # ───────── build ─────────
    # action -> (emoji sticker, comic word, meme sfx)
    FX = {
        "shock": ("face screaming in fear", None, "vineboom"), "wake_up": ("face screaming in fear", None, "vineboom"),
        "laugh": ("face with tears of joy", None, None), "point_laugh": ("rolling on the floor laughing", None, None),
        "angry": ("enraged face", None, "vineboom"), "scold": ("enraged face", None, None),
        "sad": ("loudly crying face", None, None), "spicy_fire": ("fire", "आग!", "vineboom"),
        "facepalm": ("person facepalming", None, "scratch"), "love": ("smiling face with heart-eyes", None, None),
        "slip_fall": ("skull", "धड़ाम!", "vineboom"), "drop": (None, "छपाक!", None),
        "throw_item": ("dizzy", "ठक!", "vineboom"), "treadmill": ("skull", "धड़ाम!", None),
        "cook": ("fire", None, None), "scared": ("fearful face", None, None), "cool": ("smiling face with sunglasses", None, None),
        "idea": (None, None, None), "eat": ("face savoring food", None, None), "lift_weights": ("flexed biceps", None, None),
        "study": ("sleeping face", None, None), "yawn_sleep": ("sleeping face", None, None), "dance": ("party popper", None, None),
        "cheer": ("party popper", None, None), "wait_bus": ("bus", None, "scratch"), "snatch": ("smiling face with horns", None, None),
    }

    # in actions mein badan zyada nahi hilta -> bolte waqt camera/haath/reaction safe
    TALKY = {"talk", "think", "idea", "shock", "angry", "sad", "scared", "facepalm", "shrug", "love", "cool", "laugh",
             "notice", "sneaky_look", "wave", "scold", "point_laugh", "cheer", "use_item", "watch_tv", "study",
             "type_computer", "sneeze", "hide"}

    GESTURE = {"talk", "shock", "angry", "sad", "scared", "love", "notice", "sneaky_look"}   # haath khaali

    def react_fx(self, act, a0):
        """Har reaction pe emoji sticker + comic word + meme sound (popular Shorts style)."""
        fx = self.FX.get(act)
        if not fx:
            return
        emo, word, snd = fx
        dur = max(0.6, self.t - a0)
        at = a0 + min(0.9, dur * 0.4)
        who = self.who
        # emoji stickers band (asli design) — sirf comic word + awaaz
        if word:
            hx = self.get("x", at, who)
            IMPACTS.append((at + 0.2, at + 1.1, word, hx + 40, 1180))
        if snd:
            SFX.append((at, snd, 0.55))

    def build(self, max_len=27.0):
        beats = [b for b in self.story.get("beats", []) if isinstance(b, dict) and b.get("action") in self.ACTIONS
                 and not str(b.get("action")).startswith("_")]
        if not beats:
            beats = [{"action": "walk_in"}, {"action": "laugh"}]
        if beats[0].get("action") not in ("walk_in", "segment"):
            T.k["vis"] = [(0.0, 1.0, "io")]                      # pehle se scene mein khada hai
            T.k["x"] = [(0.0, float(HOME_A), "io")]
            if self.has_b:                                       # hook: dono pehle frame se aamne-saamne
                T.k["b_vis"] = [(0.0, 1.0, "io")]
                T.k["b_x"] = [(0.0, float(HOME_B), "io")]
                self.b_in = True
        if len(beats) == 1:
            beats.append({"action": "laugh"})
        hook = clean_caption(self.story.get("hook")) or "देखो क्या हुआ"
        if not STYLE.get("tv"):
            TEXTS.append((0.25, 999, hook, 230, 118 if len(hook) < 14 else 96, STYLE["accent"]))
            SFX.append((0.25, "pop", 0.6))
        else:
            SFX.extend([(0.0, "newsjingle", 0.9)] if STYLE.get("news") else [(0.0, "fanfare", 0.9), (0.5, "clap", 0.6)])
            self.t = max(self.t, 1.45)                           # pehle 1.45s logo sting
        if beats[0].get("action") not in ("walk_in", "segment"):   # hook bhi bolo (character pehle se scene mein)
            self.t = max(self.t, 0.3 + self.line(0.3, hook, who="a", sub=False, emo="excited"))
        for b in beats[:-1]:
            if self.t > max_len - 5:
                break
            act = b["action"]
            self.who = "b" if (b.get("who") == "b" and self.has_b) else "a"
            if act == "enter":
                self.who = "b"
            elif self.who == "b" and not self.b_in:
                self.enter({})
                self.who = "b"
            self.prep(act)
            a0 = self.t
            if b.get("line"):                       # dialogue ho toh chhoti expression-awaaz nahi (takraav na ho)
                b = dict(b, voice="")
            getattr(self, act)(b)
            if b.get("line"):
                off = 0.1 if STYLE.get("tv") else 0.15
                d_ = self.line(a0 + off, b["line"], emo=b.get("emotion") or EMO_GUESS.get(act),
                               cam=("gest" if act in self.GESTURE else act in self.TALKY))
                self.t = max(self.t, a0 + off + d_)
            self.t += 0.05
            self.react_fx(act, a0)
        last = beats[-1]
        self.who = "b" if (last.get("who") == "b" and self.b_in) else "a"
        self.prep(last["action"])
        a0 = self.t
        if last.get("line"):
            last = dict(last, voice="")
        getattr(self, last["action"])(last)
        self.react_fx(last["action"], a0)
        if last.get("line"):
            d_ = self.line(a0 + 0.25, last["line"], emo=last.get("emotion") or EMO_GUESS.get(last["action"]))
            self.t = max(self.t, a0 + 0.25 + d_)
        if last["action"] not in ("laugh", "point_laugh") and not STYLE.get("tv"):   # freeze-style ending
            self.t += 1.0
        end1 = strip_emoji(self.story.get("end_text"))[:30] or "तुम भी ऐसा करते हो?"
        end2 = clean_caption(self.story.get("end_sub")) or "कमेंट करो!"
        e0 = self.t - 1.6                      # neeche wale caption end text se na takrayein
        TEXTS[:] = [(a_, min(b_, e0) if (y_ > 1500 and b_ > e0) else b_, tx, y_, sz, fl)
                    for a_, b_, tx, y_, sz, fl in TEXTS if not (y_ > 1500 and a_ >= e0)]
        self.lines = min(self.lines, 12)                          # aakhri sawaal hamesha bola jaaye
        e_at = self.t - 1.0
        STYLE["end_at"] = e_at
        if STYLE.get("tv"):                   # TV show: sawaal aakhri line mein bola ja chuka, yahan sirf likha hua
            e_at = self.t - 0.3
            STYLE["end_at"] = e_at
            d1, d2 = 0.9, 1.6
        else:
            d1 = self.line(e_at, end1, who="a", sub=False, emo="funny")
            d2 = self.line(e_at + d1, end2, who="a", sub=False, emo="excited")
        TEXTS.append((e_at, 999, end1, 1620, 92 if len(end1) <= 20 else 74, (255, 255, 255)))
        TEXTS.append((e_at + d1, 999, end2, 1760, 80, STYLE["accent"]))
        SFX.extend([(e_at, "pop", 0.5), (e_at + d1, "pop", 0.4)])
        self.t = max(self.t, e_at + d1 + d2)
        return self.t + 0.8


PALETTES = [
    dict(wall=((255, 244, 222), (247, 222, 182)), floor=(205, 160, 110), table=(150, 95, 50)),
    dict(wall=((226, 242, 255), (196, 222, 245)), floor=(176, 140, 110), table=(120, 85, 60)),
    dict(wall=((235, 250, 230), (205, 232, 200)), floor=(196, 150, 105), table=(140, 90, 55)),
    dict(wall=((255, 232, 238), (245, 205, 215)), floor=(190, 150, 120), table=(130, 85, 70)),
    dict(wall=((244, 236, 255), (220, 205, 245)), floor=(180, 145, 115), table=(115, 80, 65)),
]
SCENES = ["room", "kitchen", "classroom", "park", "office", "bedroom_night", "street", "cafe", "gym", "bedroom",
          "bathroom"]
ALL_SCENES = SCENES + ["studio", "stage", "judges"]   # TV shows ke liye (AI ki normal list mein nahi)


def setup(story):
    global T, DUR
    T = Tracks(DEF)
    for lst in (TEXTS, BUBBLES, VOICE, SFX, MUSIC_CUTS, CARDS, DEMOS, BANNERS, FLASHES, LOOKS, SUBS, SCENE_TL,
                STICKERS, IMPACTS, NEWS_LT, NEWS_BRK, SCORES, TOTALS):
        lst.clear()
    rnd = random.Random(str(story.get("title", "")) + str(story.get("hook", "")))
    STYLE.clear()
    STYLE.update(rnd.choice(PALETTES))
    STYLE["seed"] = rnd.randint(0, 10 ** 6)
    STYLE["scene"] = story.get("scene") if story.get("scene") in SCENES else rnd.choice(SCENES[:5] + SCENES[6:8])
    # jagah kahani se match ho (real life jaisa): pehli jagah-wali activity ke hisaab se shuru
    words = (str(story.get("title", "")) + str(story.get("hook", ""))).lower()
    night = any(w in words for w in ("रात", "night", "नींद"))
    if any(w in words for w in ("gym", "जिम")):
        STYLE["scene"] = "gym"
    for b_ in story.get("beats", []):
        need = NEEDS_SCENE.get(b_.get("action")) if isinstance(b_, dict) else None
        if b_.get("action") == "segment" if isinstance(b_, dict) else False:
            if b_.get("scene") in ALL_SCENES:
                STYLE["scene"] = b_["scene"]
            break
        if need:
            if STYLE["scene"] not in need:
                STYLE["scene"] = "bedroom_night" if (need[0] == "bedroom" and night) else need[0]
            break
    SCENE_TL.append((0.0, STYLE["scene"]))
    STYLE["beats"] = story.get("beats", [])
    STYLE["news"] = bool(story.get("news"))
    STYLE["tamasha"] = bool(story.get("tamasha"))
    STYLE["tv"] = STYLE["news"] or STYLE["tamasha"]
    STYLE["ticker"] = str(story.get("ticker") or "")
    two = isinstance(story.get("characters"), dict) and isinstance(story["characters"].get("b"), dict)
    STYLE["cam"] = rnd.choice([(1.22, 1150), (1.28, 1170)]) if two else rnd.choice([(1.38, 1180), (1.45, 1200), (1.34, 1170)])
    STYLE["accent"] = rnd.choice([(255, 214, 10), (255, 120, 40), (90, 230, 120), (80, 200, 255)])
    chars = story.get("characters") if isinstance(story.get("characters"), dict) else {}
    STYLE["chars"] = {"a": make_style(chars.get("a", {"type": "plain"}), rnd),
                      "b": make_style(chars.get("b", {"type": "plain"}), rnd)}
    pname = str(story.get("prop", "samosa"))
    STYLE["prop_name"] = pname.lower()
    STYLE["prop_info"] = PR.find(pname) or ("builtin", "samosa")
    STYLE["throw_info"] = PR.find(story.get("throw_item") or "chappal") or PR.find("chappal")
    STYLE["om"] = any(i and i[0] == "openmoji" for i in (STYLE["prop_info"], STYLE["throw_info"]))
    d = Director(story)
    is_fact = any(isinstance(b, dict) and b.get("action") == "fact" for b in story.get("beats", []))
    STYLE["is_fact"] = is_fact
    mirror_roll = rnd.random() < 0.45
    z, cy = STYLE["cam"]
    # pehla second: zoom-in se punch-out (scroll rokne wala motion)
    T.k["cz"], T.k["cy"] = [(0.0, z * 1.35, "io"), (0.8, z, "out")], [(0.0, float(cy) - 120, "io"), (0.8, float(cy), "out")]
    STYLE["plate"] = d.edible and not is_fact
    if is_fact:
        T.k["s_vis"] = [(0.0, 0.0, "io")]
    T.k["s_hot"] = [(0.0, 1.0 if d.hot else 0.0, "io")]
    DUR = min(62.0 if STYLE["tv"] else 46.0, d.build(max_len=60.0 if STYLE["tv"] else 27.0))
    texty = {"classroom", "cafe", "street", "studio", "stage", "judges"}                 # in jagahon pe likha hua hai — ulta na ho
    STYLE["mirror"] = (not is_fact) and mirror_roll and not ({sc for _, sc in SCENE_TL} & texty)
    TEXTS[:] = [(a, min(b, DUR - 0.05), *rest) for a, b, *rest in TEXTS]
    return DUR


# ═════════════════════════ drawing ═════════════════════════
class Painter:
    def __init__(self, img):
        self.img = img
        self.d = ImageDraw.Draw(img)

    def line(self, pts, fill=INK, width=LINE):
        self.d.line([(x * S, y * S) for x, y in pts], fill=fill, width=max(1, int(width * S)), joint="curve")
        for x, y in (pts[0], pts[-1]):
            r = width * S / 2
            self.d.ellipse([x * S - r, y * S - r, x * S + r, y * S + r], fill=fill)

    def circle(self, c, r, fill=None, outline=None, width=0):
        x, y = c
        self.d.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], fill=fill, outline=outline,
                       width=int(width * S))

    def ellipse(self, c, rx, ry, fill=None, outline=None, width=0):
        x, y = c
        self.d.ellipse([(x - rx) * S, (y - ry) * S, (x + rx) * S, (y + ry) * S], fill=fill, outline=outline,
                       width=int(width * S))

    def poly(self, pts, fill=None, outline=None, width=0):
        self.d.polygon([(x * S, y * S) for x, y in pts], fill=fill, outline=outline, width=int(width * S))

    def paste(self, im, c, rot=0.0):
        if rot:
            im = im.rotate(-rot, resample=Image.BICUBIC, expand=True)
        self.img.paste(im, (int(c[0] * S - im.width / 2), int(c[1] * S - im.height / 2)), im)


def lerp(a, b, u):
    return a + (b - a) * u


def lerp2(a, b, u):
    return (lerp(a[0], b[0], u), lerp(a[1], b[1], u))


def quad(p0, p1, p2, n=14):
    return [((1 - u) ** 2 * p0[0] + 2 * (1 - u) * u * p1[0] + u * u * p2[0],
             (1 - u) ** 2 * p0[1] + 2 * (1 - u) * u * p1[1] + u * u * p2[1]) for u in np.linspace(0, 1, n)]


def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


# ───────── scenes ─────────
def _wall(d, top, bot, until):
    top, bot = np.array(top), np.array(bot)
    for yy in range(0, until * S, 4):
        c = tuple(int(v) for v in top + (bot - top) * (yy / (until * S)))
        d.rectangle([0, yy, W * S, yy + 4], fill=c)


def _rect(d, x0, y0, x1, y1, fill, outline=None, w=6, r=0):
    if r:
        d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], r * S, fill=fill, outline=outline, width=w)
    else:
        d.rectangle([x0 * S, y0 * S, x1 * S, y1 * S], fill=fill, outline=outline, width=w)


def _ell(d, x0, y0, x1, y1, fill, outline=None, w=0):
    d.ellipse([x0 * S, y0 * S, x1 * S, y1 * S], fill=fill, outline=outline, width=w)


def _window(d, wx, wy, ww, wh, night=False):
    _rect(d, wx, wy, wx + ww, wy + wh, (30, 40, 90) if night else (160, 215, 250), (120, 80, 45), 14, 8)
    if night:
        _ell(d, wx + 180, wy + 50, wx + 250, wy + 120, (245, 240, 200))
        for k in range(8):
            x, y = wx + 20 + (k * 53) % (ww - 40), wy + 30 + (k * 37) % (wh - 60)
            _ell(d, x, y, x + 6, y + 6, (255, 255, 230))
    else:
        _ell(d, wx + 190, wy + 50, wx + 260, wy + 120, (255, 225, 90))
        for cx_, cy_ in ((wx + 80, wy + 230), (wx + 120, wy + 215), (wx + 160, wy + 232)):
            _ell(d, cx_ - 45, cy_ - 30, cx_ + 45, cy_ + 30, (255, 255, 255))
    d.line([(wx + ww / 2) * S, wy * S, (wx + ww / 2) * S, (wy + wh) * S], fill=(120, 80, 45), width=10 * S)
    d.line([wx * S, (wy + wh / 2) * S, (wx + ww) * S, (wy + wh / 2) * S], fill=(120, 80, 45), width=10 * S)


def _decor(d, clock=None, plant=None):
    """Deewar ghadi + gamla (kamra zinda lage)."""
    if clock:
        x, y = clock
        _ell(d, x - 58, y - 58, x + 58, y + 58, (250, 250, 245), (90, 60, 40), 10)
        for a_ in range(0, 360, 30):
            dx, dy = math.sin(math.radians(a_)), -math.cos(math.radians(a_))
            d.line([(x + dx * 44) * S, (y + dy * 44) * S, (x + dx * 50) * S, (y + dy * 50) * S], fill=(90, 60, 40), width=3 * S)
        d.line([x * S, y * S, x * S, (y - 34) * S], fill=(40, 40, 40), width=5 * S)
        d.line([x * S, y * S, (x + 26) * S, (y + 8) * S], fill=(40, 40, 40), width=4 * S)
    if plant:
        x, y = plant
        d.polygon([((x - 40) * S, (y - 90) * S), ((x + 40) * S, (y - 90) * S), ((x + 30) * S, y * S), ((x - 30) * S, y * S)],
                  fill=(190, 100, 60), outline=(120, 60, 35))
        for a_, ln in ((-40, 150), (-15, 190), (10, 170), (35, 140), (-60, 110), (55, 115)):
            tx, ty = x + math.sin(math.radians(a_)) * ln, y - 90 - math.cos(math.radians(a_)) * ln
            d.polygon([(x * S, (y - 90) * S), ((tx - 14) * S, (ty + 20) * S), (tx * S, ty * S), ((tx + 14) * S, (ty + 20) * S)],
                      fill=(70, 160, 80), outline=(40, 110, 50))


def _bed(d, night):
    """Bada bed (x 20..650): headboard baayein, takiya, chadar."""
    sheet = (200, 120, 150) if night else (120, 170, 230)
    _rect(d, 20, 1080, 60, GROUND, (130, 85, 55), (80, 50, 30), 6, 8)                 # headboard
    _rect(d, 40, 1290, 650, 1400, (250, 250, 250), (180, 180, 180), 6, 10)            # gadda
    _rect(d, 40, 1330, 650, 1420, sheet, shade(sheet, 0.7), 6, 10)                    # chadar
    _rect(d, 40, 1420, 650, 1440, (130, 85, 55), (80, 50, 30), 4, 0)
    for lx in (60, 620):
        _rect(d, lx, 1440, lx + 22, GROUND, (110, 70, 45), None, 0)
    _ell(d, 64, 1240, 230, 1305, (255, 255, 255), (180, 180, 180), 6)                 # takiya


def _table(d, col, top=1170):
    _rect(d, 660, top, 1040, top + 30, col, (90, 55, 25), 8, 8)
    for lx in (690, 990):
        _rect(d, lx, top + 30, lx + 26, GROUND, shade(col, 0.85), (90, 55, 25), 6)


def _studio_bg():
    """Bakwaas Bulletin ka news studio: neela backdrop, badi screen pe logo, roshni ki patti."""
    img = Image.new("RGB", (W * S, H * S))
    d = ImageDraw.Draw(img)
    _wall(d, (8, 18, 52), (34, 12, 64), H)
    for k in range(9):                                     # peeche roshni ki khadi pattiyan
        x = 60 + k * 125
        _rect(d, x, 380, x + 26, GROUND, (40, 70, 150) if k % 2 else (60, 40, 120), None, 0)
    _rect(d, 520, 560, 990, 1020, (12, 14, 30), (255, 200, 60), 10, 30)          # daayein badi screen
    for gx in range(545, 975, 42):                         # screen pe dots (world map jaisa)
        for gy in range(590, 1000, 42):
            if (gx * 7 + gy * 3) % 5 < 2:
                _ell(d, gx - 5, gy - 5, gx + 5, gy + 5, (40, 80, 160))
    d.text((755 * S, 700 * S), "BAKWAAS", font=font(92 * S), fill=(255, 210, 60), anchor="mm",
           stroke_width=5 * S, stroke_fill=(150, 30, 30))
    d.text((755 * S, 810 * S), "BULLETIN", font=font(86 * S), fill=(255, 255, 255), anchor="mm",
           stroke_width=5 * S, stroke_fill=(150, 30, 30))
    d.text((755 * S, 920 * S), "खबर कम, बकवास ज़्यादा!", font=font(40 * S), fill=(255, 120, 120), anchor="mm")
    _rect(d, 0, GROUND, W, H, (20, 16, 40), None, 0)
    return img


def draw_studio_desk(P):
    """Anchor ke aage ki desk (characters ke baad banti hai, taaki taange chhup jaayein)."""
    d = P.d
    _rect(d, 150, 1225, 930, 1265, (250, 250, 255), (30, 30, 60), 6, 14)          # desk ka upar
    _rect(d, 190, 1262, 890, GROUND + 10, (180, 30, 40), (30, 30, 60), 6, 0)      # saamne ka panel
    _rect(d, 190, 1300, 890, 1330, (255, 200, 60), None, 0)
    d.text((540 * S, 1410 * S), "BB NEWS", font=font(70 * S), fill=(255, 255, 255), anchor="mm",
           stroke_width=3 * S, stroke_fill=(90, 10, 20))


def draw_mic(P, hand):
    x, y = hand
    P.line([(x, y + 10), (x - 18, y - 55)], fill=(40, 40, 50), width=12)
    P.circle((x - 22, y - 70), 20, fill=(70, 70, 80), outline=(20, 20, 20), width=3)
    P.poly([(x - 8, y - 20), (x + 26, y - 30), (x + 26, y), (x - 8, y + 6)], fill=(255, 210, 60))


def _stage_bg(judges=False):
    """Talent Ka Tamasha: stage (parde, spotlight, bulb wala board) ya judges ki taraf ka view."""
    img = Image.new("RGB", (W * S, H * S))
    d = ImageDraw.Draw(img)
    _wall(d, (30, 8, 50), (70, 20, 80), H)
    if not judges:
        for k in range(10):                                  # peeche taare/lights
            x, y = 120 + k * 95, 430 + (k % 3) * 60
            _ell(d, x - 6, y - 6, x + 6, y + 6, (255, 230, 150))
        d.polygon([(540 * S, 380 * S), (300 * S, GROUND * S), (780 * S, GROUND * S)], fill=(90, 50, 110))   # spotlight
        _ell(d, 260, GROUND - 40, 820, GROUND + 40, (150, 110, 160))
        for side in (0, 1):                                  # laal parde
            x0 = 0 if side == 0 else 930
            _rect(d, x0, 360, x0 + 150, GROUND, (170, 20, 40), None, 0)
            for k in range(5):
                xx = x0 + 15 + k * 28
                _rect(d, xx, 360, xx + 8, GROUND, (130, 10, 30), None, 0)
        _rect(d, 0, GROUND, W, H, (90, 50, 30), None, 0)     # lakdi ka stage
        for k in range(12):
            _rect(d, k * 95, GROUND, k * 95 + 4, H, (70, 35, 20), None, 0)
    else:
        for k in range(8):
            x = 70 + k * 135
            _rect(d, x, 380, x + 30, GROUND, (90, 40, 120) if k % 2 else (60, 30, 100), None, 0)
        _rect(d, 0, GROUND, W, H, (25, 15, 35), None, 0)
    # bulbs wala board: TALENT KA TAMASHA
    _rect(d, 170, 400, 910, 640, (20, 10, 30), (255, 200, 60), 10, 30)
    for k in range(26):
        x = 185 + k * 28
        for y in (412, 628):
            _ell(d, x - 7, y - 7, x + 7, y + 7, (255, 230, 120) if k % 2 else (255, 140, 60))
    d.text((540 * S, 480 * S), "TALENT KA", font=font(70 * S), fill=(255, 255, 255), anchor="mm",
           stroke_width=4 * S, stroke_fill=(150, 20, 90))
    d.text((540 * S, 570 * S), "TAMASHA", font=font(96 * S), fill=(255, 210, 60), anchor="mm",
           stroke_width=5 * S, stroke_fill=(150, 20, 90))
    return img


def draw_judges_desk(P):
    d = P.d
    _rect(d, 120, 1225, 960, 1265, (255, 230, 150), (40, 20, 50), 6, 14)
    _rect(d, 160, 1262, 920, GROUND + 10, (60, 20, 90), (40, 20, 50), 6, 0)
    _rect(d, 160, 1300, 920, 1325, (255, 200, 60), None, 0)
    d.text((540 * S, 1410 * S), "JUDGE", font=font(66 * S), fill=(255, 230, 150), anchor="mm",
           stroke_width=3 * S, stroke_fill=(30, 10, 40))
    P.circle((830, 1210), 26, fill=(230, 30, 40), outline=(60, 10, 10), width=4)       # buzzer


def draw_tamasha_overlay(d, t):
    """Shuru ka title card, judges ke score card, upar score ki patti, kul number."""
    if t < 1.45:
        u = min(1.0, t / 0.5)
        d.rectangle([0, 0, W, H], fill=(60, 10, 80))
        for k in range(8):                                    # ghoomti roshni
            a_ = t * 2.5 + k * math.pi / 4
            d.polygon([(W / 2, H / 2), (W / 2 + math.cos(a_) * 1400, H / 2 + math.sin(a_) * 1400),
                       (W / 2 + math.cos(a_ + 0.18) * 1400, H / 2 + math.sin(a_ + 0.18) * 1400)], fill=(100, 30, 120))
        sc = 0.6 + 0.4 * ease(u, "back")
        d.text((W / 2, 840), "TALENT KA", font=font(int(120 * sc)), fill=(255, 255, 255), anchor="mm",
               stroke_width=8, stroke_fill=(150, 20, 90))
        d.text((W / 2, 990), "TAMASHA", font=font(int(160 * sc)), fill=(255, 210, 60), anchor="mm",
               stroke_width=9, stroke_fill=(150, 20, 90))
        return
    got = [(t0, j, sc) for t0, j, sc in SCORES if t0 <= t]
    if SCORES:                                                # upar: 3 judges ke number
        for j in range(3):
            x = 540 + (j - 1) * 190
            have = [sc for t0, jj, sc in got if jj == j]
            d.rounded_rectangle([x - 75, 300, x + 75, 400], 20, fill=(255, 255, 255) if have else (60, 30, 80),
                                outline=(255, 200, 60), width=5)
            d.text((x, 350), str(have[-1]) if have else "?", font=font(64),
                   fill=(30, 20, 40) if have else (255, 230, 150), anchor="mm")
    for t0, j, sc in SCORES:                                  # bada score card (pop)
        u = t - t0
        if 0 <= u < 1.4:
            k = ease(min(1.0, u / 0.25), "back") * (1 - max(0.0, (u - 1.2) / 0.2))
            if k > 0.05:
                w_, h_ = 300 * k, 380 * k
                cx, cy = 540, 960
                d.rounded_rectangle([cx - w_ / 2, cy - h_ / 2, cx + w_ / 2, cy + h_ / 2], int(30 * k) + 1,
                                    fill=(255, 255, 255), outline=(230, 30, 60), width=10)
                d.text((cx, cy), str(sc), font=font(max(10, int(230 * k))),
                       fill=(230, 30, 60) if sc < 5 else (30, 160, 70), anchor="mm")
    for t0, tot, mx in TOTALS:
        u = t - t0
        if u >= 1.2:
            k = ease(min(1.0, (u - 1.2) / 0.3), "back")
            d.rounded_rectangle([140, 880 - 110 * k, 940, 880 + 110 * k], 30, fill=(255, 210, 60),
                                outline=(150, 20, 90), width=8)
            d.text((540, 880), f"TOTAL: {tot}/{mx}", font=font(max(10, int(110 * k))), fill=(60, 10, 70), anchor="mm")
        elif u >= 0:
            d.text((540, 880), "...", font=font(140), fill=(255, 230, 150), anchor="mm", stroke_width=6,
                   stroke_fill=(60, 10, 70))


def make_background(sc=None):
    if (sc or STYLE.get("scene")) == "studio":
        return _studio_bg()
    if (sc or STYLE.get("scene")) in ("stage", "judges"):
        return _stage_bg(judges=(sc or STYLE.get("scene")) == "judges")
    img = Image.new("RGB", (W * S, H * S))
    d = ImageDraw.Draw(img)
    sc = sc or STYLE["scene"]
    fl, tb = STYLE["floor"], STYLE["table"]
    if sc == "park":
        _wall(d, (150, 210, 255), (215, 240, 255), GROUND)
        _ell(d, 760, 380, 900, 520, (255, 225, 90))
        for cx_, cy_ in ((250, 520), (320, 500), (600, 650), (660, 630)):
            _ell(d, cx_ - 70, cy_ - 40, cx_ + 70, cy_ + 40, (255, 255, 255))
        _rect(d, 0, 1250, W, GROUND, (120, 190, 110), None, 0)
        _rect(d, 120, 900, 175, 1300, (130, 85, 50), None, 0)
        for cx_, cy_, r in ((150, 860, 150), (60, 960, 100), (250, 960, 110)):
            _ell(d, cx_ - r, cy_ - r, cx_ + r, cy_ + r, (70, 160, 80))
        d.rectangle([0, GROUND * S, W * S, H * S], fill=(100, 170, 90))
        _rect(d, 660, 1170, 1040, 1200, (170, 110, 60), (90, 55, 25), 8, 6)
        _rect(d, 660, 1080, 1040, 1105, (170, 110, 60), (90, 55, 25), 6, 6)
        for lx in (690, 990):
            _rect(d, lx, 1200, lx + 22, GROUND, (110, 110, 110), None, 0)
    else:
        night = sc == "bedroom_night"

        wall = ((60, 70, 120), (40, 50, 95)) if night else STYLE["wall"]
        if sc == "gym":
            wall = ((120, 135, 160), (90, 100, 125))
        elif sc == "bathroom":
            wall = ((225, 240, 248), (200, 225, 238))
        if sc == "gym":
            fl = (70, 70, 78)
        _wall(d, wall[0], wall[1], GROUND)
        flc = (90, 80, 100) if night else (fl if sc != "gym" else (70, 70, 78))
        d.rectangle([0, GROUND * S, W * S, H * S], fill=flc)
        for yy in range(GROUND * S + 60, H * S, 120):
            d.line([0, yy, W * S, yy], fill=shade(flc, 0.92), width=4)
        d.rectangle([0, (GROUND - 18) * S, W * S, GROUND * S], fill=shade(flc, 0.8))
        if sc not in ("gym", "bathroom", "kitchen"):           # lakdi ke takhte (staggered seams)
            rnd_f = random.Random(STYLE["seed"] + 7)
            for row, yy in enumerate(range(GROUND, H, 60)):
                off = rnd_f.randint(0, 160)
                for xx in range(-off, W, 260):
                    d.line([xx * S, yy * S, xx * S, (yy + 60) * S], fill=shade(flc, 0.86), width=3)
        for j in range(10):                                    # deewar-farsh ke kone mein parchhai
            yy = GROUND - 18 - j * 6
            d.line([0, yy * S, W * S, yy * S], fill=shade(wall[1], 0.9 + j * 0.01), width=6 * S)
        if sc == "kitchen":
            for yy in range(1000, GROUND - 18, 60):
                d.line([0, yy * S, W * S, yy * S], fill=shade(wall[1], 0.93), width=3)
            for xx in range(0, W, 60):
                d.line([xx * S, 1000 * S, xx * S, (GROUND - 18) * S], fill=shade(wall[1], 0.93), width=3)
            _rect(d, 60, 560, 300, 820, (200, 160, 110), (120, 80, 45), 8, 6)
            d.line([180 * S, 560 * S, 180 * S, 820 * S], fill=(120, 80, 45), width=8)
            _rect(d, 700, 520, 1000, 760, (200, 160, 110), (120, 80, 45), 8, 6)
            d.line([850 * S, 520 * S, 850 * S, 760 * S], fill=(120, 80, 45), width=8)
            _rect(d, 640, 1150, 1080, 1200, (200, 200, 205), (110, 110, 120), 8, 6)
            _rect(d, 660, 1200, 1060, GROUND, (170, 130, 90), (110, 80, 50), 6, 0)
            d.line([860 * S, 1200 * S, 860 * S, GROUND * S], fill=(110, 80, 50), width=6)
        elif sc == "classroom":
            _rect(d, 120, 480, 960, 860, (40, 80, 60), (130, 90, 50), 18, 6)
            rnd = random.Random(STYLE["seed"])
            for k in range(3):
                y = 560 + k * 90
                x0 = 200 + rnd.randint(0, 80)
                d.line([x0 * S, y * S, (x0 + rnd.randint(200, 500)) * S, (y + rnd.randint(-8, 8)) * S],
                       fill=(230, 230, 220), width=6 * S)
            d.text((800 * S, 770 * S), "2+2=?", font=font(70 * S), fill=(235, 235, 225), anchor="mm")
            _table(d, (190, 140, 80))
        elif sc == "office":
            _window(d, 90, 520, 300, 360)
            _decor(d, clock=(560, 590), plant=None)
            _rect(d, 720, 560, 980, 760, (250, 250, 250), (150, 150, 150), 8, 4)
            pts = [(750, 730), (800, 690), (850, 710), (900, 640), (950, 600)]
            d.line([(x * S, y * S) for x, y in pts], fill=(220, 70, 70), width=8 * S)
            _table(d, (120, 120, 130))
            _rect(d, 900, 1040, 1020, 1130, (40, 40, 50), (20, 20, 25), 6, 6)
            _rect(d, 950, 1130, 970, 1170, (60, 60, 70), None, 0)
        elif sc == "street":
            _wall(d, (150, 205, 250), (225, 240, 255), 1000)
            rnd = random.Random(STYLE["seed"])
            x = -20
            while x < W:                                                      # buildings
                bw, bh = rnd.randint(150, 260), rnd.randint(380, 640)
                col = rnd.choice([(230, 180, 140), (200, 200, 215), (240, 210, 160), (190, 160, 200), (170, 205, 190)])
                _rect(d, x, 1000 - bh + 300, x + bw, GROUND - 18, col, shade(col, 0.7), 6)
                for wy in range(1000 - bh + 340, GROUND - 120, 90):
                    for wx in range(x + 25, x + bw - 40, 60):
                        _rect(d, wx, wy, wx + 34, wy + 48, (255, 245, 200) if rnd.random() < 0.3 else (150, 190, 230), None, 0)
                x += bw + rnd.randint(0, 30)
            d.rectangle([0, GROUND * S, W * S, H * S], fill=(90, 90, 100))                 # road
            for xx in range(40, W, 200):
                _rect(d, xx, 1700, xx + 110, 1716, (250, 250, 250), None, 0)
            _rect(d, 0, GROUND - 20, W, GROUND + 18, (180, 180, 180), None, 0)            # footpath
            _rect(d, 1000, 820, 1016, GROUND, (90, 90, 100), None, 0)                    # bus stop sign
            _ell(d, 960, 760, 1056, 856, (40, 120, 220), (20, 60, 120), 6)
            d.text((1008 * S, 808 * S), "BUS", font=font(30 * S), fill=(255, 255, 255), anchor="mm")
            _rect(d, 660, 1170, 960, 1200, (120, 120, 130), (60, 60, 70), 6, 6)          # bench
            for lx in (680, 930):
                _rect(d, lx, 1200, lx + 18, GROUND - 20, (80, 80, 90), None, 0)
        elif sc == "cafe":
            _rect(d, 110, 470, 500, 830, (45, 45, 50), (130, 90, 50), 14, 6)              # menu board
            d.text((305 * S, 530 * S), "MENU", font=font(56 * S), fill=(250, 220, 120), anchor="mm")
            for k_ in range(4):
                y = 610 + k_ * 55
                d.line([160 * S, y * S, 360 * S, y * S], fill=(230, 230, 230), width=5 * S)
                d.line([400 * S, y * S, 450 * S, y * S], fill=(230, 230, 230), width=5 * S)
            for k_ in range(3):                                                           # hanging lamps
                x = 640 + k_ * 160
                d.line([x * S, 0, x * S, 560 * S], fill=(60, 60, 60), width=4 * S)
                d.polygon([((x - 50) * S, 620 * S), ((x + 50) * S, 620 * S), (x * S, 560 * S)], fill=(250, 190, 60))
            _rect(d, 630, 1150, 1080, 1200, (120, 80, 50), (70, 45, 25), 8, 6)            # counter
            _rect(d, 650, 1200, 1060, GROUND, (160, 110, 70), (90, 60, 35), 6, 0)
        elif sc == "gym":
            _rect(d, 140, 520, 940, 900, (200, 225, 240), (160, 160, 170), 12, 4)      # mirror
            for k_ in range(4):
                d.line([(220 + k_ * 190) * S, 540 * S, (300 + k_ * 190) * S, 880 * S], fill=(235, 245, 252), width=10 * S)
            for k_ in range(GROUND * S, H * S, 90 * S):                               # rubber mats
                d.line([0, k_, W * S, k_], fill=(60, 60, 66), width=4)
            # treadmill
            _rect(d, 110, GROUND - 60, 470, GROUND - 18, (50, 50, 55), (20, 20, 25), 6, 10)
            _rect(d, 130, 1100, 152, GROUND - 50, (90, 90, 100), None, 0)
            _rect(d, 100, 1060, 230, 1130, (40, 40, 48), (20, 20, 25), 6, 6)
            _rect(d, 118, 1075, 212, 1112, (90, 220, 140), None, 0)
            d.line([150 * S, 1190 * S, 330 * S, 1190 * S], fill=(90, 90, 100), width=10 * S)
            # dumbbell rack (table ki jagah)
            _rect(d, 660, 1170, 1040, 1200, (60, 60, 70), (30, 30, 35), 8, 6)
            for lx in (690, 990):
                _rect(d, lx, 1200, lx + 26, GROUND, (80, 80, 90), None, 0)
            for k_ in range(4):
                x = 900 + k_ * 0
            for x in (900, 975):
                d.line([(x - 26) * S, 1150 * S, (x + 26) * S, 1150 * S], fill=(40, 40, 40), width=8 * S)
                for sx in (-26, 26):
                    _rect(d, x + sx - 9, 1128, x + sx + 9, 1172, (30, 30, 35), None, 0)
        elif sc == "bathroom":
            for yy in range(400, GROUND - 18, 70):
                d.line([0, yy * S, W * S, yy * S], fill=shade(wall[1], 0.9), width=3)
            for xx in range(0, W, 70):
                d.line([xx * S, 400 * S, xx * S, (GROUND - 18) * S], fill=shade(wall[1], 0.9), width=3)
            _rect(d, 700, 640, 1010, 980, (205, 230, 245), (150, 150, 160), 12, 30)    # shisha
            d.line([740 * S, 700 * S, 800 * S, 760 * S], fill=(235, 245, 255), width=10 * S)
            _rect(d, 650, 1150, 1060, 1200, (250, 250, 250), (170, 170, 180), 6, 10)    # sink counter
            _ell(d, 780, 1150, 930, 1180, (215, 225, 235), (160, 170, 180), 4)
            _rect(d, 845, 1100, 860, 1150, (170, 175, 185), None, 0)
            _rect(d, 700, 1200, 1010, GROUND, (230, 230, 235), (170, 170, 180), 6, 0)
            _rect(d, 80, 560, 220, 900, (120, 200, 190), (80, 150, 140), 6, 10)          # towel
        elif sc in ("bedroom", "bedroom_night"):
            _window(d, 720, 480, 280, 330, night=night)
            _decor(d, clock=(420, 560))
            _bed(d, night)
            _table(d, (110, 80, 60) if night else shade(tb, 1.0))
            _rect(d, 960, 1050, 1000, 1170, (230, 200, 120), None, 0)
            d.polygon([(925 * S, 1060 * S), (1035 * S, 1060 * S), (1010 * S, 990 * S), (950 * S, 990 * S)],
                      fill=(255, 230, 150) if night else (250, 210, 120))
        else:
            _window(d, 90, 520, 300, 360)
            _decor(d, clock=(560, 600), plant=(1000, GROUND - 20))
            _rect(d, 700, 560, 940, 740, (255, 250, 240), (150, 100, 60), 12)
            d.polygon([(730 * S, 710 * S), (800 * S, 620 * S), (860 * S, 690 * S), (890 * S, 650 * S),
                       (915 * S, 710 * S)], fill=(120, 180, 120))
            _table(d, tb)
    if STYLE.get("plate") and sc == (SCENE_TL[0][1] if SCENE_TL else STYLE["scene"]):
        _ell(d, 705, 1150, 875, 1182, (250, 250, 250), (170, 170, 170), 6)
    return img


# ───────── characters ─────────
def draw_hair_back(P, st, hx, hy, k):
    col = st.get("hair_col", INK)
    if st["hair"] == "long":
        P.poly([(hx - 98 * k, hy - 20 * k), (hx + 98 * k, hy - 20 * k), (hx + 92 * k, hy + 120 * k),
                (hx - 92 * k, hy + 120 * k)], fill=col)
    elif st["hair"] == "ponytail":
        P.ellipse((hx + 105 * k, hy + 10 * k), 26 * k, 60 * k, fill=col, outline=INK, width=4)


def draw_hair_front(P, st, hx, hy, k):
    col, r = st.get("hair_col", INK), HEAD_R * k
    hair = st["hair"]
    if hair in ("short", "long", "bun", "ponytail", "spiky"):
        pts = [(hx + math.cos(a) * r * 1.04, hy + math.sin(a) * r * 1.04)
               for a in np.linspace(math.pi * 1.05, math.pi * 1.95, 18)]
        pts += [(hx + r * 0.7, hy - r * 0.45), (hx, hy - r * 0.62), (hx - r * 0.7, hy - r * 0.45)]
        P.poly(pts, fill=col)
        if hair == "spiky":
            for j in range(5):
                a = math.pi * (1.2 + j * 0.15)
                bx, by = hx + math.cos(a) * r, hy + math.sin(a) * r
                tx, ty = hx + math.cos(a) * r * 1.35, hy + math.sin(a) * r * 1.35
                P.poly([(bx - 14 * k, by), (tx, ty), (bx + 14 * k, by)], fill=col)
        if hair == "bun":
            P.circle((hx, hy - r * 1.12), 32 * k, fill=col, outline=INK, width=4)
    elif hair == "bald":
        for s in (-1, 1):
            P.ellipse((hx + s * r * 0.95, hy - r * 0.1), 18 * k, 32 * k, fill=col, outline=INK, width=3)
    if st.get("chef_hat"):
        for dx in (-0.55, 0, 0.55):
            P.circle((hx + dx * r, hy - r * 1.25), r * 0.45, fill=(255, 255, 255), outline=INK, width=4)
        P.poly([(hx - r * 0.8, hy - r * 0.75), (hx + r * 0.8, hy - r * 0.75), (hx + r * 0.75, hy - r * 1.15),
                (hx - r * 0.75, hy - r * 1.15)], fill=(255, 255, 255), outline=INK, width=4)
    if st.get("headphones"):
        pts = [(hx + math.cos(a) * r * 1.12, hy + math.sin(a) * r * 1.12) for a in np.linspace(math.pi * 1.05, math.pi * 1.95, 16)]
        P.line(pts, fill=(40, 40, 40), width=12 * k)
        for sgn in (-1, 1):
            P.ellipse((hx + sgn * r * 1.02, hy), 20 * k, 32 * k, fill=(230, 60, 60), outline=INK, width=4)
    if st.get("cap"):
        cc = st.get("cap_col", (230, 60, 60))
        pts = [(hx + math.cos(a) * r * 1.06, hy + math.sin(a) * r * 1.06) for a in np.linspace(math.pi, math.pi * 2, 18)]
        P.poly(pts + [(hx + r * 1.06, hy - r * 0.25), (hx - r * 1.06, hy - r * 0.25)], fill=cc, outline=INK, width=4)
        P.poly([(hx + r * 0.2, hy - r * 0.32), (hx + r * 1.55, hy - r * 0.32), (hx + r * 1.5, hy - r * 0.18),
                (hx + r * 0.2, hy - r * 0.18)], fill=shade(cc, 0.8), outline=INK, width=4)


def capsule(P, pts, w, col):
    """Cartoon limb: moti outline + rang."""
    P.line(pts, fill=OUTL, width=w + 7)
    P.line(pts, fill=col, width=w)


def body_frame(sk, k):
    hx, hy = sk["hip"]
    nx, ny = sk["shoulder"]
    ux, uy = nx - hx, ny - hy
    L = math.hypot(ux, uy) or 1
    ux, uy = ux / L, uy / L
    return (ux, uy), (-uy, ux)


def draw_body(P, st, sk, k, c):
    """Legs, torso, kapde (cartoon style). Arms alag (draw_arm)."""
    o = st.get("outfit", "shirt")
    col, skin, pants = st["outfit_col"], st["skin"], st.get("pants", (55, 65, 95))
    (ux, uy), (vx, vy) = body_frame(sk, k)
    hip, sh = sk["hip"], sk["shoulder"]
    long_wear = o in ("dress", "saree")
    for side in ("l", "r"):                                    # legs + joote
        capsule(P, [hip, sk["kn_" + side], sk["ft_" + side]], (22 if long_wear else 34) * k,
                skin if long_wear else pants)
    for side, sg in (("l", -1), ("r", 1)):
        fx, fy = sk["ft_" + side]
        if c.get("lie", 0) < 0.5:
            P.ellipse((fx + sg * 10 * k, fy + 4 * k), 30 * k, 15 * k, fill=(55, 40, 35) if not long_wear else (190, 60, 70),
                      outline=OUTL, width=3)
    def pt(base, a_, b_):
        return (base[0] + ux * a_ + vx * b_, base[1] + uy * a_ + vy * b_)
    if long_wear:
        knee = lerp2(sk["kn_l"], sk["kn_r"], 0.5)
        feet = lerp2(sk["ft_l"], sk["ft_r"], 0.5)
        bottom = lerp2(knee, feet, 0.2 if o == "dress" else 0.8)
        flare = (90 if o == "dress" else 80) * k
        poly = [pt(sh, 14 * k, -44 * k), pt(sh, 14 * k, 44 * k), pt(hip, 0, 40 * k),
                (bottom[0] + vx * flare, bottom[1] + vy * flare), (bottom[0] - vx * flare, bottom[1] - vy * flare),
                pt(hip, 0, -40 * k)]
        P.poly(poly, fill=col, outline=OUTL, width=5)
        P.poly([pt(sh, 10 * k, -40 * k), pt(sh, 10 * k, 10 * k), pt(hip, -30 * k, -10 * k), pt(hip, -20 * k, -38 * k)],
               fill=shade(col, 0.88))                           # halka shade
        if o == "saree":
            P.poly([pt(sh, 16 * k, 40 * k), pt(sh, 16 * k, 10 * k), (bottom[0] - vx * 40 * k, bottom[1] - 120 * k),
                    (bottom[0] - vx * 10 * k, bottom[1] - 150 * k)], fill=shade(col, 0.72), outline=OUTL, width=3)
            P.line([(bottom[0] - vx * flare, bottom[1] - 8), (bottom[0] + vx * flare, bottom[1] - 8)],
                   fill=(250, 210, 80), width=9)
    else:
        bottom_d = -40 * k if o == "kurta" else 10 * k              # kurta neeche tak
        bot = pt(hip, bottom_d, 0)
        wide = 50 * k if o == "kurta" else 42 * k
        poly = [pt(sh, 16 * k, -48 * k), pt(sh, 16 * k, 48 * k), pt(sh, -20 * k, 52 * k),
                (bot[0] + vx * wide, bot[1] + vy * wide), (bot[0] - vx * wide, bot[1] - vy * wide), pt(sh, -20 * k, -52 * k)]
        P.poly(poly, fill=col, outline=OUTL, width=5)
        P.poly([pt(sh, 10 * k, -44 * k), pt(sh, 10 * k, -12 * k), (bot[0] - vx * 10 * k, bot[1]), (bot[0] - vx * 38 * k, bot[1])],
               fill=shade(col, 0.88))
        P.poly([pt(sh, 16 * k, -16 * k), pt(sh, 16 * k, 16 * k), pt(sh, 0, 0)], fill=shade(col, 0.75))   # collar
        if o == "kurta":
            P.line([pt(sh, 10 * k, 0), pt(sh, -60 * k, 0)], fill=shade(col, 0.6), width=4)
        if st.get("tie"):
            P.poly([pt(sh, 12 * k, -8 * k), pt(sh, 12 * k, 8 * k), pt(sh, -80 * k, 12 * k), pt(sh, -100 * k, 0),
                    pt(sh, -80 * k, -12 * k)], fill=(200, 40, 50), outline=OUTL, width=3)
    # gardan
    capsule(P, [sk["shoulder"], sk["neck"]], 24 * k, skin)


def draw_arm(P, st, sk, k, side):
    sleeve = st["outfit_col"] if st.get("outfit") != "saree" else st["skin"]
    capsule(P, [sk["shp_" + side], sk["el_" + side]], 26 * k, sleeve)
    capsule(P, [sk["el_" + side], sk["hd_" + side]], 21 * k, st["skin"])
    P.circle(sk["hd_" + side], 15 * k, fill=st["skin"], outline=OUTL, width=3)


def draw_heart(P, c, r, col):
    x, y = c
    P.circle((x - r * 0.5, y - r * 0.2), r * 0.55, fill=col)
    P.circle((x + r * 0.5, y - r * 0.2), r * 0.55, fill=col)
    P.poly([(x - r * 1.02, y - r * 0.05), (x + r * 1.02, y - r * 0.05), (x, y + r * 1.0)], fill=col)


def draw_star(P, c, r, col=(255, 210, 40)):
    pts = []
    for j in range(10):
        a = math.pi / 2 + j * math.pi / 5
        rr = r if j % 2 == 0 else r * 0.45
        pts.append((c[0] + math.cos(a) * rr, c[1] - math.sin(a) * rr))
    P.poly(pts, fill=col, outline=(180, 120, 0), width=2)


def draw_face(P, c, st, hx, hy, k, t):
    red = c["red"]
    sk_ = st.get("skin", (241, 196, 160))
    face = tuple(int(lerp(sk_[i], (235, 85, 65)[i], red)) for i in range(3))
    for sd in (-1, 1):                                          # kaan
        P.ellipse((hx + sd * HEAD_R * 0.97 * k, hy + 4 * k), 17 * k, 22 * k, fill=face, outline=OUTL, width=4)
    P.circle((hx, hy), HEAD_R * k, fill=face, outline=OUTL, width=LINE * 0.6)
    P.ellipse((hx - 8 * k, hy - 30 * k), 34 * k, 22 * k, fill=tuple(min(255, v + 14) for v in face))   # chamak
    draw_hair_front(P, st, hx, hy, k)
    lk0 = c["look"] * 16 * k
    for sd in (-1, 1):                                          # gaal
        P.ellipse((hx + sd * 52 * k + lk0, hy + 22 * k), 15 * k, 9 * k, fill=(min(255, face[0] + 10), max(0, face[1] - 30), max(0, face[2] - 25)))
    P.line(quad((hx + lk0 - 6 * k, hy + 6 * k), (hx + lk0 + 6 * k, hy + 20 * k), (hx + lk0 - 4 * k, hy + 22 * k), 8),
           fill=shade(face, 0.65), width=4 * k)                # naak
    blink = c["eye"] > 0.3 and c["love"] < 0.3 and ((t + st.get("blink_off", 0)) % 3.4) < 0.11
    lk = c["look"] * 16 * k
    ex_off, ey = 34 * k, hy - 12 * k
    if c["cool"] < 0.95:
        for side in (-1, 1):
            ex = hx + side * ex_off + lk
            eo = c["eye"]
            if c["love"] > 0.3:
                draw_heart(P, (ex, ey), 22 * k * (0.9 + 0.1 * math.sin(t * 12)), (230, 40, 70))
            elif blink:
                P.line([(ex - 17 * k, ey + 2 * k), (ex + 17 * k, ey + 2 * k)], fill=OUTL, width=6 * k)
            elif eo < 0.15:
                if c["smile"] > 0.3 or c["zzz"] > 0.3:
                    bend = 1 if c["smile"] > 0.3 else -0.3
                    P.line(quad((ex - 18 * k, ey + 6 * k), (ex, ey - 16 * k * bend), (ex + 18 * k, ey + 6 * k)),
                           width=7 * k)
                else:
                    P.line([(ex - 16 * side * k, ey - 12 * k), (ex + 14 * side * k, ey), (ex - 16 * side * k, ey + 12 * k)],
                           width=7 * k)
            else:
                rx, ry = 21 * k * min(1.25, 0.85 + 0.25 * eo), 25 * k * eo
                P.ellipse((ex, ey), rx, ry, fill=(255, 255, 255), outline=INK, width=5 * k)
                pr = min(11 * k * c["psize"], rx - 4, ry - 2)
                if pr > 2:
                    pxx = ex + c["px"] * (rx - pr - 3)
                    pyy = ey + c["py"] * max(0.0, ry - pr - 3)
                    P.circle((pxx, pyy), pr, fill=(20, 20, 20))
                    P.circle((pxx - pr * 0.35, pyy - pr * 0.35), pr * 0.3, fill=(255, 255, 255))
            by = ey - 40 * k - c["browy"] * 12 * k - (eo - 1) * 8 * k
            b = c["brow"]
            P.line([(ex - side * 18 * k, by - b * 11 * k), (ex + side * 20 * k, by + b * 4 * k)], width=7 * k)
            if c["sparkle"] > 0.05:
                s_ = (10 + 8 * math.sin(t * 18 + side)) * k
                cx_, cy_ = ex + side * 12 * k, ey - 14 * k
                for a in (0, 90):
                    dx, dy = vec(a, s_ * c["sparkle"])
                    P.line([(cx_ - dx, cy_ - dy), (cx_ + dx, cy_ + dy)], fill=(255, 255, 255), width=4)
            if st.get("glasses"):
                P.circle((ex, ey), 30 * k, outline=(40, 40, 40), width=5 * k)
        if st.get("glasses"):
            P.line([(hx - 6 * k + lk, ey), (hx + 6 * k + lk, ey)], fill=(40, 40, 40), width=5 * k)
    if c["cool"] > 0.05:
        dy = (1 - c["cool"]) * -160 * k
        for s in (-1, 1):
            P.poly([(hx + s * 8 * k + lk, ey - 18 * k + dy), (hx + s * 62 * k + lk, ey - 22 * k + dy),
                    (hx + s * 56 * k + lk, ey + 16 * k + dy), (hx + s * 14 * k + lk, ey + 16 * k + dy)], fill=(15, 15, 20))
        P.line([(hx - 10 * k + lk, ey - 14 * k + dy), (hx + 10 * k + lk, ey - 14 * k + dy)], width=5 * k)
    if st.get("bindi"):
        P.circle((hx + lk, hy - 52 * k), 6 * k, fill=(220, 30, 40))
    mx, my = hx + lk * 0.9, hy + 42 * k
    if st.get("mustache"):
        mc = st.get("mustache_col", (40, 30, 25))
        P.poly([(mx - 36 * k, my - 6 * k), (mx, my - 20 * k), (mx + 36 * k, my - 6 * k), (mx + 30 * k, my - 14 * k),
                (mx, my - 26 * k), (mx - 30 * k, my - 14 * k)], fill=mc)
    sm, mo = c["smile"], c["mopen"]
    if c["mround"] > 0.5:
        r = (8 + 14 * mo) * k
        P.ellipse((mx, my), r * 0.9, r, fill=(110, 20, 25), outline=INK, width=5 * k)
    elif mo < 0.06:
        P.line(quad((mx - 28 * k, my - sm * 10 * k), (mx, my + sm * 16 * k), (mx + 28 * k, my - sm * 10 * k)), width=7 * k)
    else:
        w_ = (28 + 6 * mo) * k
        l, r_ = (mx - w_, my - sm * 10 * k), (mx + w_, my - sm * 10 * k)
        upper = quad(l, (mx, my - sm * 2 * k - mo * 14 * k), r_)
        lower = quad(r_, (mx, my + sm * 16 * k + mo * 52 * k), l)
        P.poly(upper + lower, fill=(110, 20, 25), outline=INK, width=5 * k)
        if mo > 0.4:
            P.ellipse((mx, my + sm * 6 * k + mo * 26 * k), w_ * 0.45, (7 + 5 * mo) * k, fill=(235, 110, 120))
    if c["tears"] > 0.05:
        for side in (-1, 1):
            for j in range(3):
                ph = (t * 1.6 + j / 3) % 1
                a_ = c["tears"] * (1 - ph)
                P.ellipse((hx + side * (ex_off + 6 * k) + lk, ey + 22 * k + ph * 140 * k), 7 * a_ * k + 1,
                          10 * a_ * k + 1, fill=(90, 170, 255))
    if c["sweat"] > 0.05:
        j = (t * 1.3) % 1
        P.ellipse((hx + HEAD_R * 0.85 * k, hy - 30 * k + j * 60 * k), 9 * c["sweat"] * k, 14 * c["sweat"] * k,
                  fill=(120, 190, 255), outline=(60, 120, 200), width=2)
    if c["steam"] > 0.05:
        for side in (-1, 1):
            for j in range(3):
                ph = (t * 2.2 + j / 3) % 1
                P.circle((hx + side * (HEAD_R * k + 10 + ph * 60), hy - 10 - ph * 90), (14 + ph * 26) * c["steam"] * k,
                         fill=(250, 250, 250), outline=(200, 200, 200), width=3)
    if c["love"] > 0.05:
        for j in range(3):
            ph = (t * 0.8 + j / 3) % 1
            draw_heart(P, (hx - 80 * k + j * 80 * k, hy - 120 * k - ph * 150), 16 * k * c["love"] * (1 - ph * 0.5),
                       (240, 60, 100))
    if c["zzz"] > 0.05:
        for j in range(3):
            ph = (t * 0.7 + j / 3) % 1
            P.d.text(((hx + 90 * k + ph * 80) * S, (hy - 90 * k - ph * 140) * S), "Z",
                     font=font((30 + 30 * ph) * S * k), fill=(90, 90, 200), anchor="mm",
                     stroke_width=3 * S, stroke_fill=(255, 255, 255))
    if c["dizzy"] > 0.05:
        for j in range(4):
            a_ = t * 6 + j * math.pi / 2
            draw_star(P, (hx + math.cos(a_) * 90 * k, hy - 110 * k + math.sin(a_) * 22 * k), 14 * k * c["dizzy"])


def draw_fire(P, m, f, t):
    ln = 330 * f
    for j, col in enumerate(((255, 90, 20), (255, 170, 30), (255, 240, 120))):
        fl = 1 - j * 0.25
        pts = []
        for i in range(10):
            u = i / 9
            pts.append((m[0] + 10 + ln * fl * u, m[1] - (16 + 60 * u) * fl + math.sin(t * 40 + i * 2 + j) * 14))
        for i in range(9, -1, -1):
            u = i / 9
            pts.append((m[0] + 10 + ln * fl * u, m[1] + (16 + 60 * u) * fl + math.cos(t * 37 + i * 2 + j) * 14))
        P.poly(pts, fill=col)


def draw_character(P, c, st, t, held=None, who="a"):
    for t0, w_, col in LOOKS:
        if w_ == who and t >= t0:
            st = {**st, "outfit_col": col}
    k = st["scale"]
    sk = skeleton(c, k)
    hx, hy = sk["head"]
    draw_hair_back(P, st, hx, hy, k)
    draw_arm(P, st, sk, k, "l")
    draw_body(P, st, sk, k, c)
    draw_face(P, c, st, hx, hy, k, t)
    if held:
        held(P, sk)
    draw_arm(P, st, sk, k, "r")
    if c["thumb"] > 0.5:
        x_, y_ = sk["hd_l"]
        capsule(P, [(x_, y_), (x_ + 4, y_ - 30 * k)], 11 * k, st["skin"])
    if c["wind"] > 0.05:
        m = sk["mouth"]
        for j in range(3):
            ph = (t * 3 + j / 3) % 1
            x0 = m[0] + 40 + ph * 120
            y0 = m[1] - 20 + j * 22
            P.line([(x0, y0), (x0 + 50 * c["wind"], y0 + 6)], fill=(120, 170, 220), width=6)
    if c["fire"] > 0.05:
        draw_fire(P, sk["mouth"], c["fire"], t)
    if c.get("brush", 0) > 0.5:
        x_, y_ = sk["hd_r"]
        P.line([(x_, y_), (x_ + 40 * k, y_ - 20 * k)], fill=(80, 170, 240), width=8 * k)
        P.line([(x_ + 30 * k, y_ - 24 * k), (x_ + 46 * k, y_ - 30 * k)], fill=(255, 255, 255), width=10 * k)
    if c.get("foam", 0) > 0.05:
        mx_, my_ = sk["mouth"]
        for j in range(6):
            P.circle((mx_ - 26 * k + j * 11 * k, my_ + 8 * k + 6 * math.sin(t * 9 + j) * k), (7 + 3 * (j % 3)) * k * c["foam"],
                     fill=(255, 255, 255), outline=(200, 220, 235), width=2)
    if c.get("dumb", 0) > 0.5:
        for h in ("hd_l", "hd_r"):
            x_, y_ = sk[h]
            P.line([(x_ - 30 * k, y_), (x_ + 30 * k, y_)], fill=(40, 40, 40), width=9 * k)
            for sx in (-30, 30):
                P.poly([(x_ + (sx - 9) * k, y_ - 24 * k), (x_ + (sx + 9) * k, y_ - 24 * k),
                        (x_ + (sx + 9) * k, y_ + 24 * k), (x_ + (sx - 9) * k, y_ + 24 * k)], fill=(30, 30, 35))
    if c.get("blanket", 0) > 0.03 and c.get("lie", 0) > 0.5:
        hx_ = sk["hip"][0]
        fx_ = max(sk["ft_l"][0], sk["ft_r"][0], sk["kn_l"][0], sk["kn_r"][0]) + 30
        x0 = lerp(fx_, hx_ - 230 * k, c["blanket"])
        top = min(sk["kn_l"][1], sk["kn_r"][1], sk["hip"][1]) - 30
        P.poly([(x0, top + 20), (x0 + 30, top - 10), (fx_, top - 18), (fx_ + 10, 1340), (x0 - 10, 1340)],
               fill=(250, 200, 90), outline=(170, 120, 40), width=5)
        for j in range(3):
            yy = top + 18 + j * 22
            P.line([(x0 + 20, yy), (fx_ - 10, yy - 6)], fill=(230, 170, 60), width=4)
    return sk


# ───────── props ─────────
def _rot_pts(c, rot, scale, pts):
    r = math.radians(rot)
    cs, sn = math.cos(r), math.sin(r)
    return [(c[0] + (x * cs - y * sn) * scale, c[1] + (x * sn + y * cs) * scale) for x, y in pts]


def _ring(cx, cy, rx, ry, n=16):
    return [(cx + math.cos(2 * math.pi * j / n) * rx, cy + math.sin(2 * math.pi * j / n) * ry) for j in range(n)]


def draw_builtin(P, kind, c, rot, scale):
    ink = (40, 30, 25)
    poly = lambda pts, fill, w=5: P.poly(_rot_pts(c, rot, scale, pts), fill=fill, outline=ink, width=w)
    dot = lambda x, y, r, fill: P.circle(_rot_pts(c, rot, scale, [(x, y)])[0], r * scale, fill=fill)
    if kind == "laddoo":
        poly(_ring(0, 0, 36, 36), (255, 170, 30))
        for x, y in ((-12, -10), (10, -14), (14, 8), (-8, 14), (0, 0)):
            dot(x, y, 3, (220, 120, 10))
    elif kind == "dumbbell":
        P.line(_rot_pts(c, rot, scale, [(-34, 0), (34, 0)]), fill=(40, 40, 40), width=10 * scale)
        for sx in (-34, 34):
            poly([(sx - 11, -26), (sx + 11, -26), (sx + 11, 26), (sx - 11, 26)], (40, 40, 48), 3)
    elif kind == "jalebi":
        for j in range(3):
            P.line(_rot_pts(c, rot, scale, _ring(0, 0, 38 - j * 12, 38 - j * 12, 14) + [(38 - j * 12, 0)]),
                   fill=(255, 150, 20), width=9 * scale)
    else:
        poly([(0, -48), (42, 24), (-42, 24)], (235, 165, 60), 6)
        for x, y in ((-10, 0), (12, 6), (0, 14)):
            dot(x, y, 3, (170, 100, 35))


def draw_prop(P, info, c, rot, scale, hot, t, size=105):
    if scale < 0.03 or not info:
        return
    if info[0] == "builtin":
        draw_builtin(P, info[1], c, rot, scale)
    else:
        im = PR.image(info[0], str(info[1]), int(size * S))
        if scale < 0.98:
            im = im.resize((max(2, int(im.width * scale)), max(2, int(im.height * scale))), Image.LANCZOS)
        P.paste(im, c, rot)
    if hot > 0.05:
        for j in range(3):
            ph = (t * 0.9 + j / 3) % 1
            x0 = c[0] - 26 + j * 26
            pts_ = [(x0 + 10 * math.sin(ph * 6 + i), c[1] - 60 - i * 14 - ph * 30) for i in range(5)]
            P.line(pts_, fill=(235, 235, 235), width=5 * hot * (1 - ph) + 1)


def draw_glass(P, c, tilt, level):
    a = math.radians(tilt)
    def rot(dx, dy):
        return (c[0] + dx * math.cos(a) - dy * math.sin(a), c[1] + dx * math.sin(a) + dy * math.cos(a))
    if level > 0.02:
        top = 45 - 85 * level
        P.poly([rot(-20 - 6 * (1 - (top + 45) / 90), top), rot(20 + 6 * (1 - (top + 45) / 90), top),
                rot(20, 45), rot(-20, 45)], fill=(110, 185, 255))
    P.poly([rot(-26, -45), rot(26, -45), rot(20, 45), rot(-20, 45)], outline=(80, 120, 160), width=5)


def draw_bubble(P, pos, t, t0, ch):
    sc = ease(min(1.0, (t - t0) / 0.15), "back")
    x, y = pos
    if ch == "💡":
        P.circle((x, y), 44 * sc, fill=(255, 235, 90), outline=(200, 150, 0), width=5)
        P.poly([(x - 20 * sc, y + 40 * sc), (x + 20 * sc, y + 40 * sc), (x + 16 * sc, y + 66 * sc),
                (x - 16 * sc, y + 66 * sc)], fill=(150, 150, 160))
        for a in range(0, 360, 45):
            dx, dy = vec(a, 70 * sc)
            P.line([(x + dx * 0.8, y + dy * 0.8), (x + dx, y + dy)], fill=(255, 200, 40), width=5)
        return
    P.d.text((x * S, y * S), ch, font=font(130 * sc * S), fill=(230, 40, 40), anchor="mm", stroke_width=6 * S,
             stroke_fill=(255, 255, 255))


def wrap(d, txt, fnt, maxw):
    lines, cur = [], ""
    for w_ in txt.split():
        trial = (cur + " " + w_).strip()
        if d.textlength(trial, font=fnt) <= maxw or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w_
    if cur:
        lines.append(cur)
    return lines


def draw_card(out, d, txt, icon, sc, alpha):
    """Fun-fact card: neeche (zameen wale hisse mein), camera se alag."""
    if sc < 0.05 or alpha <= 0:
        return
    size = 58
    fnt = font(size)
    lines = wrap(d, txt, fnt, 880)
    while len(lines) > 4 and size > 40:
        size -= 6
        fnt = font(size)
        lines = wrap(d, txt, fnt, 880)
    icon_h = 150 if icon else 0
    h = 70 + icon_h + len(lines) * int(size * 1.35) + 30
    cx, top = W / 2, max(1240, 1880 - h)
    bw = 960 * (0.7 + 0.3 * min(1, sc))
    d.rounded_rectangle([cx - bw / 2, top, cx + bw / 2, top + h], 36, fill=(255, 252, 240),
                        outline=STYLE["accent"], width=8)
    d.rounded_rectangle([cx - 210, top - 34, cx + 210, top + 30], 30, fill=STYLE["accent"], outline=(30, 30, 30), width=4)
    d.text((cx, top - 2), "क्या आप जानते हो?", font=font(40), fill=(25, 25, 25), anchor="mm")
    y = top + 50
    if icon:
        if icon[0] == "builtin":
            im = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
            tmp = Painter(im)
            draw_builtin(tmp, icon[1], (75, 75), 0, 1.4)
            im = im.crop(im.getbbox() or (0, 0, 300, 300))
            im.thumbnail((140, 140))
        else:
            im = PR.image(icon[0], str(icon[1]), 140)
        out.paste(im, (int(cx - im.width / 2), int(y)), im)
        y += icon_h
    for ln in lines:
        d.text((cx, y + size * 0.6), ln, font=fnt, fill=(30, 30, 30), anchor="mm")
        y += int(size * 1.35)


DEMO_C = (730.0, 860.0)


def fmt_num(v):
    return f"{int(round(v)):,}"


def draw_demo(P, spec, u, t):
    """Fun-fact animation. u = 0..1 progress."""
    cx, cy = DEMO_C
    pop = lambda s0, d=0.15: ease(min(1.0, max(0.0, (u - s0) / d)), "back") if u >= s0 else 0.0
    prog = lambda s0, s1: ease((u - s0) / (s1 - s0), "io")
    icon = lambda inf, c, size, rot=0.0: draw_prop(P, inf, c, rot, 1.0, 0, t, size=max(4, size)) if inf and size > 4 else None
    def text(xy, s_, size, fill=(30, 30, 30), stroke=(255, 255, 255)):
        if size > 6:
            P.d.text((xy[0] * S, xy[1] * S), s_, font=font(size * S), fill=fill, anchor="mm", stroke_width=5 * S,
                     stroke_fill=stroke)
    # halka glow background
    g = pop(0.0, 0.2)
    if g > 0:
        P.circle((cx, cy), 270 * g, fill=(255, 255, 255))
        P.circle((cx, cy), 270 * g, outline=STYLE["accent"], width=8)
    typ, A, B, n = spec["type"], spec["a"], spec["b"], spec["n"]
    if typ == "count":
        icon(A, (cx, cy - 70), 200 * pop(0.05))
        m = min(n, 10)
        for i in range(m):
            st = 0.25 + i * 0.45 / m
            k = pop(st)
            if k <= 0:
                continue
            x = cx + (i - (m - 1) / 2) * min(105, 430 / m)
            beat = 1 + 0.12 * math.sin(t * 14 + i) if u > st + 0.15 else 1
            icon(B or A, (x, cy + 120), 85 * k * beat)
            text((x, cy + 190), str(i + 1), 44 * k, fill=(220, 40, 40))
    elif typ in ("grow", "shrink"):
        e = prog(0.3, 0.72)
        size = 210 * (1 + 0.45 * e) if typ == "grow" else 210 * (1 - 0.45 * e)
        base = cy + 190
        icon(A, (cx - 40, base - size / 2), size * pop(0.05))
        icon(B, (cx + 170, cy - 170), 110 * pop(0.18))
        if e > 0.02:
            x0 = cx + 140
            y1 = base - (size if typ == "grow" else 210)
            y2 = base - (210 if typ == "grow" else size)
            P.line([(x0, base), (x0, min(y1, y2))], fill=(220, 40, 40), width=8)
            tip = min(y1, y2) if typ == "grow" else max(y1, y2)
            d = -1 if typ == "grow" else 1
            P.poly([(x0 - 20, tip - d * 4), (x0 + 20, tip - d * 4), (x0, tip + d * 30)], fill=(220, 40, 40))
    elif typ == "compare":
        e = prog(0.4, 0.7)
        big_a = str(spec.get("bigger", "a")).lower() != "b"
        sa = 150 * (1 + (0.4 if big_a else -0.3) * e)
        sb = 150 * (1 + (-0.3 if big_a else 0.4) * e)
        icon(A, (cx - 150, cy), sa * pop(0.05))
        icon(B, (cx + 150, cy), sb * pop(0.18))
        k = pop(0.7)
        text((cx, cy), ">" if big_a else "<", 120 * k, fill=(220, 40, 40))
    elif typ == "become":
        icon(A, (cx - 160, cy), 170 * pop(0.05))
        k = pop(0.35)
        if k > 0:
            P.line([(cx - 55, cy), (cx + 40 * k, cy)], fill=(220, 40, 40), width=12)
            P.poly([(cx + 40 * k, cy - 26), (cx + 40 * k, cy + 26), (cx + 40 * k + 36, cy)], fill=(220, 40, 40))
        kb = pop(0.55)
        icon(B, (cx + 170, cy), 170 * kb)
        if 0.55 < u < 0.85:
            for j in range(5):
                a_ = t * 4 + j * 1.256
                draw_star(P, (cx + 170 + math.cos(a_) * 120, cy + math.sin(a_) * 110), 16)
    elif typ == "travel":
        pa, pb = (cx - 190, cy - 130), (cx + 170, cy + 120)
        icon(A, pa, 150 * pop(0.05))
        icon(B, pb, 150 * pop(0.12))
        e = prog(0.25, 0.75)
        if 0.25 <= u:
            for j in range(6):
                q = max(0.0, e - j * 0.04)
                x, y = lerp(pa[0], pb[0], q), lerp(pa[1], pb[1], q)
                P.circle((x, y), (22 - j * 3), fill=(255, 210, 40))
        if spec["label"]:
            text((cx, cy + 220), spec["label"], 70 * pop(0.75), fill=(220, 40, 40))
    elif typ in ("counter", "old"):
        pulse = 1 + 0.06 * math.sin(t * 10)
        if typ == "counter":
            icon(A, (cx, cy - 90), 190 * pop(0.05) * pulse)
        else:
            icon(A, (cx - 90, cy - 90), 170 * pop(0.05))
            icon(B, (cx + 120, cy - 110), 110 * pop(0.12), rot=180 * ((t * 1.2) % 1))
        v = n * prog(0.2, 0.75)
        if u >= 0.2:
            text((cx, cy + 110), fmt_num(v), 110, fill=(220, 40, 40))
            unit = spec["unit"] or ("साल" if typ == "old" else "")
            if unit:
                text((cx, cy + 205), unit, 56)
    elif typ == "cant":
        hop = 0.0
        for s0 in (0.2, 0.4):
            if s0 <= u < s0 + 0.12:
                q = (u - s0) / 0.12
                hop = math.sin(q * math.pi) * 22
        size = 230 * pop(0.05)
        icon(A, (cx, cy + 60 - hop), size)
        if hop:
            text((cx + 150, cy - 120), "?", 70, fill=(220, 40, 40))
        k = pop(0.62)
        if k > 0:
            r = 150 * k
            P.line([(cx - r, cy - r + 60), (cx + r, cy + r + 60)], fill=(230, 40, 40), width=26)
            P.line([(cx + r, cy - r + 60), (cx - r, cy + r + 60)], fill=(230, 40, 40), width=26)
    elif typ == "sleep":
        icon(A, (cx - 40, cy + 40), 220 * pop(0.05))
        for j in range(3):
            ph = (t * 0.7 + j / 3) % 1
            P.d.text(((cx + 60 + ph * 90) * S, (cy - 80 - ph * 150) * S), "Z", font=font((34 + 34 * ph) * S),
                     fill=(90, 90, 200), anchor="mm", stroke_width=3 * S, stroke_fill=(255, 255, 255))
        icon(B, (cx + 175, cy - 170), 105 * pop(0.15), rot=(t * 400) % 360 if u > 0.2 else 0)
        if spec["label"]:
            text((cx, cy + 220), spec["label"], 70 * pop(0.6), fill=(220, 40, 40))
    elif typ == "many":
        icon(B, (cx, cy + 130), 170 * pop(0.05))
        m = min(n, 12)
        rnd = random.Random(m)
        e = prog(0.2, 0.75)
        for i in range(m):
            st = i / m * 0.7
            q = min(1.0, max(0.0, (e - st) / 0.3))
            if e < st:
                continue
            sx, sy = cx + rnd.uniform(-240, 240), cy - 240 + rnd.uniform(-30, 30)
            x, y = lerp(sx, cx + rnd.uniform(-50, 50), q), lerp(sy, cy + 90, q)
            icon(A, (x, y), 70 * (1 - 0.4 * q))
        text((cx - 190, cy - 200), f"{fmt_num(n)}×", 70 * pop(0.75), fill=(220, 40, 40))
    if typ not in ("travel", "sleep") and spec["label"]:
        text((cx, cy + 250), spec["label"], 60 * pop(0.7), fill=(220, 40, 40))


_VIG = {}


def _vignette():
    if "m" not in _VIG:
        yy, xx = np.mgrid[0:H, 0:W]
        dx, dy = (xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2)
        r = np.sqrt(dx * dx * 0.9 + dy * dy * 0.55)
        m = np.clip(1.0 - np.clip(r - 0.55, 0, 1) * 0.55, 0.62, 1.0)
        _VIG["m"] = Image.fromarray((m * 255).astype(np.uint8), "L")
        _VIG["b"] = Image.new("RGB", (W, H), (10, 10, 20))
    return _VIG["m"]


def _black():
    _vignette()
    return _VIG["b"]


def draw_word_captions(d, txt, u, dt):
    words = txt.split()
    n = len(words)
    shown = max(1, min(n, int(u * n) + 1))
    size = 84 if len(txt) <= 22 else 70
    fnt = font(size)
    lines, cur = [], []
    for w_ in words[:n]:
        trial = " ".join(cur + [w_])
        if cur and d.textlength(trial, font=fnt) > 940:
            lines.append(cur)
            cur = [w_]
        else:
            cur.append(w_)
    if cur:
        lines.append(cur)
    y = 1470 - (len(lines) - 1) * size * 0.6
    idx = 0
    for ln in lines:
        widths = [d.textlength(w_ + " ", font=fnt) for w_ in ln]
        x = W / 2 - sum(widths) / 2
        for w_, ww in zip(ln, widths):
            if idx < shown:
                active = idx == shown - 1
                pop = 1.12 if active and (dt * 6) % 1 < 0.5 else 1.0
                f2 = font(size * pop) if pop != 1.0 else fnt
                d.text((x + ww / 2 - d.textlength(" ", font=fnt) / 2, y), w_, font=f2, anchor="mm",
                       fill=(255, 225, 40) if active else (255, 255, 255), stroke_width=8, stroke_fill=(15, 15, 15))
            x += ww
            idx += 1
        y += size * 1.2


def cstyle(who, t):
    """Is samay ka kirdaar (news mein segment ke saath badalta hai)."""
    st = None
    for t0, w, sty in STYLE.get("swaps", ()):
        if w == who and t0 <= t + 1e-6:
            st = sty
    return st or STYLE["chars"][who]


def draw_news_overlay(d, t):
    """LIVE badge, neeche headline patti, chalti ticker, 'sab kaalpanik' — Bakwaas Bulletin."""
    end = STYLE.get("end_at", 999)
    if t < 1.45:                                            # shuru ka logo sting
        u = min(1.0, t / 0.5)
        d.rectangle([0, 0, W, H], fill=(120, 10, 20))
        for k in range(12):
            y = (k * 170 + t * 900) % H
            d.rectangle([0, y, W, y + 40], fill=(150, 20, 30))
        sc = 0.6 + 0.4 * ease(u, "back")
        d.text((W / 2, 820), "BAKWAAS", font=font(int(150 * sc)), fill=(255, 210, 60), anchor="mm",
               stroke_width=8, stroke_fill=(60, 0, 10))
        d.text((W / 2, 980), "BULLETIN", font=font(int(140 * sc)), fill=(255, 255, 255), anchor="mm",
               stroke_width=8, stroke_fill=(60, 0, 10))
        if t > 0.5:
            d.text((W / 2, 1120), "खबर कम, बकवास ज़्यादा!", font=font(60), fill=(255, 230, 230), anchor="mm",
                   stroke_width=4, stroke_fill=(60, 0, 10))
        return
    for t0, lb in NEWS_BRK:                                 # beech screen pe BREAKING patti
        u = t - t0
        if 0 <= u < 1.0:
            x = -W * (1 - ease(min(1.0, u / 0.2), "out")) + (W * ease((u - 0.8) / 0.2, "io") if u > 0.8 else 0)
            d.rectangle([x, 860, x + W, 1060], fill=(220, 25, 35))
            d.rectangle([x, 860, x + W, 880], fill=(255, 210, 60))
            d.rectangle([x, 1040, x + W, 1060], fill=(255, 210, 60))
            d.text((x + W / 2, 960), lb, font=font(96), fill=(255, 255, 255), anchor="mm", stroke_width=5,
                   stroke_fill=(90, 0, 10))
    blink = (int(t * 2.2) % 2 == 0)
    d.rounded_rectangle([40, 395, 190, 455], 12, fill=(220, 30, 40) if blink else (150, 20, 30))
    d.ellipse([58, 414, 80, 436], fill=(255, 255, 255))
    d.text((132, 425), "LIVE", font=font(40), fill=(255, 255, 255), anchor="mm")
    if t < end:
        for t0, t1, lb, tx in NEWS_LT:
            if t0 <= t < t1:
                u = min(1.0, (t - t0) / 0.3)
                x0 = -700 * (1 - ease(u, "out"))
                lw = d.textlength(lb, font=font(40)) + 40
                d.rectangle([x0 + 30, 1640, x0 + 30 + lw, 1700], fill=(220, 30, 40))
                d.text((x0 + 30 + lw / 2, 1670), lb, font=font(40), fill=(255, 255, 255), anchor="mm")
                d.rectangle([x0 + 30, 1700, x0 + 1050, 1770], fill=(250, 250, 255))
                d.text((x0 + 50, 1735), tx, font=font(46), fill=(20, 20, 40), anchor="lm")
    tick = STYLE.get("ticker") or "बकवास बुलेटिन — खबर कम, बकवास ज़्यादा!"
    d.rectangle([0, 1830, W, 1900], fill=(255, 200, 40))
    tw = d.textlength(tick, font=font(42)) + 200
    x = W - (t * 190) % (tw + W)
    d.text((x, 1865), tick, font=font(42), fill=(30, 20, 40), anchor="lm")
    d.rectangle([0, 1830, 250, 1900], fill=(200, 20, 30))
    d.text((125, 1865), "BAKWAAS", font=font(38), fill=(255, 255, 255), anchor="mm")
    if t < end:                                             # aakhir mein yahan "कमेंट करो!" aata hai
        d.text((W - 20, 1815), "Comedy News — सब काल्पनिक", font=font(26), fill=(230, 230, 240), anchor="rs",
               stroke_width=2, stroke_fill=(20, 20, 30))


def draw_frame(bg, p, t):
    img = (bg[scene_at(t)] if isinstance(bg, dict) else bg).copy()
    P = Painter(img)
    ca, cb = char_params(p, "a"), char_params(p, "b")
    sa = skeleton(ca, cstyle("a", t)["scale"])
    sb = skeleton(cb, cstyle("b", t)["scale"])
    sp = (p["s_x"], p["s_y"])
    sp = lerp2(sp, sa["hd_r"], p["s_hand"])
    sp = lerp2(sp, sb["hd_r"], p["s_handb"])
    sp = lerp2(sp, (sa["mouth"][0] + 10, sa["mouth"][1] + 5), p["s_mouth"])
    sp = lerp2(sp, (sb["mouth"][0] + 10, sb["mouth"][1] + 5), p["s_mouthb"])
    gs = sa if p["g_who"] < 0.5 else sb
    gp = lerp2(GLASS_ON_TABLE, (gs["hd_r"][0] + 8, gs["hd_r"][1] - 20), p["g_hand"])
    gp = lerp2(gp, (gs["mouth"][0] + 50, gs["mouth"][1] - 15), p["g_mouth"])
    held_by = "a" if p["s_hand"] + p["s_mouth"] > 0.5 else ("b" if p["s_handb"] + p["s_mouthb"] > 0.5 else None)
    ring = p["ring"]
    rot = p["s_rot"] + (math.sin(t * 60) * 18 * ring if ring > 0.05 else 0)

    def held(Pn, sk):
        draw_prop(Pn, STYLE["prop_info"], sp, rot, p["s_scale"], p["s_hot"], t)

    if held_by is None and p["s_vis"] > 0.5 and not STYLE.get("tv"):
        draw_prop(P, STYLE["prop_info"], sp, rot, p["s_scale"], p["s_hot"], t)
        if ring > 0.05:
            for j in (-1, 1):
                P.line([(sp[0] + j * 60, sp[1] - 40), (sp[0] + j * 80, sp[1] - 60)], fill=(230, 60, 60), width=6)
    glass_late = p["g_mouth"] >= 0.5 and not STYLE.get("tv")
    if not glass_late and not STYLE.get("tv"):
        draw_glass(P, gp, -70 * p["g_mouth"], p["g_level"])
    if p["dust"] > 0.02:
        for j in range(7):
            a = math.radians(-80 + j * 27)
            rr = 40 + 90 * (1 - p["dust"])
            P.circle((p["dust_x"] + math.sin(a) * rr * 1.6, GROUND - 20 - abs(math.cos(a)) * rr * 0.6), 26 * p["dust"],
                     fill=(200, 185, 160))
    if scene_at(t) in ("room", "bedroom", "bedroom_night") and any(
            isinstance(b, dict) and b.get("action") == "watch_tv" for b in STYLE.get("beats", [])):
        on = p.get("tv", 0) > 0.5
        P.poly([(880, 1010), (1035, 1010), (1035, 1125), (880, 1125)], fill=(25, 25, 30))
        if on:
            hue = [(90, 160, 255), (255, 120, 90), (120, 230, 140), (255, 220, 90)][int(t * 3) % 4]
            P.poly([(892, 1022), (1023, 1022), (1023, 1113), (892, 1113)], fill=hue)
            P.circle((958 + 30 * math.sin(t * 5), 1068), 16, fill=(255, 255, 255))
        P.line([(958, 1125), (958, 1168)], fill=(40, 40, 45), width=10)
    if p.get("cook", 0) > 0.5:
        bx, by = 900, 1150
        for j in range(4):
            P.poly([(bx - 50 + j * 30, by), (bx - 38 + j * 30, by - 28 - 8 * math.sin(t * 20 + j)), (bx - 26 + j * 30, by)],
                   fill=(255, 140, 30))
        P.ellipse((bx, by - 34), 80, 16, fill=(60, 60, 65))
        P.line([(bx + 75, by - 36), (bx + 150, by - 50)], fill=(60, 60, 65), width=10)
        bt = p.get("burnt", 0)
        for j in range(3):
            ph = (t * 0.8 + j / 3) % 1
            col = tuple(int(lerp(235, 70, bt)) for _ in range(3))
            P.circle((bx - 30 + j * 30 + 15 * math.sin(t * 2 + j), by - 70 - ph * (120 + 160 * bt)),
                     (14 + 22 * ph) * (1 + bt), fill=col)
    if p.get("book", 0) > 0.5:
        P.poly([(720, 1168), (795, 1150), (795, 1165), (720, 1180)], fill=(250, 250, 245), outline=(120, 120, 120), width=3)
        P.poly([(795, 1150), (870, 1168), (870, 1180), (795, 1165)], fill=(245, 245, 240), outline=(120, 120, 120), width=3)
        for j in range(3):
            P.line([(730, 1166 - j * 0 + j * 4), (785, 1154 + j * 4)], fill=(150, 150, 160), width=2)
    bxp = p.get("bus_x", 1500)
    if -640 < bxp < 1400:
        P.poly([(bxp, 1080), (bxp + 600, 1080), (bxp + 620, 1150), (bxp + 620, 1460), (bxp, 1460)],
               fill=(230, 60, 50), outline=(120, 30, 25), width=6)
        for j in range(5):
            P.poly([(bxp + 30 + j * 115, 1120), (bxp + 120 + j * 115, 1120), (bxp + 120 + j * 115, 1230),
                    (bxp + 30 + j * 115, 1230)], fill=(170, 215, 245))
        for wx in (bxp + 110, bxp + 480):
            P.circle((wx, 1462), 44, fill=(30, 30, 30))
            P.circle((wx, 1462), 18, fill=(160, 160, 160))
    if p.get("tread", 0) > 0.5:                     # treadmill belt chal raha
        for j in range(7):
            x_ = 120 + ((t * 420 + j * 50) % 340)
            P.line([(x_, GROUND - 52), (x_ - 14, GROUND - 26)], fill=(110, 110, 120), width=4)
    for who, c, sk_ in (("b", cb, sb), ("a", ca, sa)):            # parchhai
        if c["vis"] > 0.5 and c.get("lie", 0) < 0.5:
            fx_ = (sk_["ft_l"][0] + sk_["ft_r"][0]) / 2
            lift = max(0.0, GROUND - max(sk_["ft_l"][1], sk_["ft_r"][1]))
            w_ = 90 * cstyle(who, t)["scale"] * max(0.4, 1 - lift / 300)
            P.ellipse((fx_, GROUND - 4), w_, 16 * max(0.4, 1 - lift / 300), fill=(0, 0, 0, 0) if False else
                      shade(STYLE.get("floor", (180, 140, 100)) if scene_at(t) not in ("gym",) else (70, 70, 78), 0.78))
    for who, c in (("b", cb), ("a", ca)):
        if c["vis"] > 0.5:
            draw_character(P, c, cstyle(who, t), t, held if held_by == who else None, who)
    if STYLE.get("tamasha") and scene_at(t) == "judges":
        draw_judges_desk(P)
    if STYLE.get("news"):
        if scene_at(t) == "studio":
            draw_studio_desk(P)
        elif cstyle("a", t).get("type") == "chutki" and ca["vis"] > 0.5:
            draw_mic(P, sa["hd_r"])
    if glass_late:
        draw_glass(P, gp, -70 * p["g_mouth"], p["g_level"])
    if p["t_vis"] > 0.5:
        draw_prop(P, STYLE["throw_info"], (p["t_x"], p["t_y"]), p["t_rot"], 1.0, 0, t, size=90)
    for t0, t1, spec in DEMOS:
        if t0 <= t < t1:
            draw_demo(P, spec, (t - t0) / (t1 - t0), t)
    mir = STYLE.get("mirror")
    if mir:
        img = ImageOps.mirror(img)
        P = Painter(img)
    for t0, t1, ch, who in BUBBLES:
        if t0 <= t < t1:
            s = sa if who == "a" else sb
            k = cstyle(who, t)["scale"]
            bx = s["head"][0] + 110 * k
            draw_bubble(P, (W - bx if mir else bx, s["head"][1] - 120 * k), t, t0, ch)
    for t0, t1, emo, who in STICKERS:
        if t0 <= t < t1:
            s = sa if who == "a" else sb
            k = cstyle(who, t)["scale"]
            sc = ease((t - t0) / 0.18, "back") * (1 - max(0.0, (t - (t1 - 0.15)) / 0.15))
            bx = s["head"][0] - 130 * k
            wob = 8 * math.sin((t - t0) * 9)
            inf = PR.find(emo)
            if inf and sc > 0.05:
                draw_prop(P, inf, (W - bx if mir else bx, s["head"][1] - 110 * k), wob, 1.0, 0, t, size=int(120 * sc))
    for t0, t1, word, x, y in IMPACTS:
        if t0 <= t < t1:
            sc = ease((t - t0) / 0.15, "back")
            xx = W - x if mir else x
            pts = []
            for j in range(16):
                a_ = j * math.pi / 8
                rr = (150 if j % 2 == 0 else 95) * sc
                pts.append((xx + math.cos(a_) * rr * 1.3, y + math.sin(a_) * rr * 0.8))
            P.poly(pts, fill=(255, 225, 40), outline=(30, 30, 30), width=6)
            P.d.text((xx * S, y * S), word, font=font(70 * sc * S), fill=(230, 40, 40), anchor="mm",
                     stroke_width=5 * S, stroke_fill=(255, 255, 255))
    z = max(1.0, p["cz"]) * (1 + 0.012 * math.sin(t * 0.8))       # halki saans jaisi camera drift
    if p["shake"] > 0.01:
        z = max(z, 1.05)
    studio = STYLE.get("news") and scene_at(t) == "studio"
    if studio:
        z = min(z, 1.2)                                        # anchor aur board dono poore dikhein
    cw, ch_ = W * S / z, H * S / z
    cx, cy = (W - p["cx"] if STYLE.get("mirror") else p["cx"]) * S + 10 * S * math.sin(t * 0.5), p["cy"] * S
    if p["shake"] > 0.01:
        cx += random.uniform(-1, 1) * 14 * S * p["shake"]
        cy += random.uniform(-1, 1) * 14 * S * p["shake"]
    if STYLE.get("news") and scene_at(t) != "studio":          # field: haath mein camera jaisa halka hilna
        cx += 6 * S * math.sin(t * 2.1) + 3 * S * math.sin(t * 5.3)
        cy += 5 * S * math.sin(t * 2.9 + 1.0)
    if studio:
        cx = min(max(cx, 1010 * S - cw / 2), 130 * S + cw / 2)
    cx = min(max(cx, cw / 2), W * S - cw / 2)
    cy = min(max(cy, ch_ / 2), H * S - ch_ / 2)
    out = img.resize((W, H), Image.LANCZOS, box=(cx - cw / 2, cy - ch_ / 2, cx + cw / 2, cy + ch_ / 2))
    for f in FLASHES:
        if 0 <= t - f < 0.28:
            out = Image.blend(out, Image.new("RGB", out.size, (255, 255, 255)), 0.85 * (1 - (t - f) / 0.28))
    out = Image.composite(out, _black(), _vignette())
    d = ImageDraw.Draw(out)
    if t > DUR - 2.2 and STYLE.get("om"):         # OpenMoji license credit — sirf tab jab OpenMoji drawing use hui
        d.text((W - 24, H - 22), "Icons: OpenMoji (CC BY-SA 4.0)", font=font(24), fill=(235, 235, 235),
               anchor="rs", stroke_width=2, stroke_fill=(40, 40, 40))
    for t0, t1, txt in SUBS:                      # CapCut-style: shabd ek-ek pop, bolta shabd peela
        if t0 <= t < t1:
            draw_word_captions(d, txt, (t - t0) / max(0.3, t1 - t0 - 0.2), t - t0)
    for t0, t1, txt in BANNERS:
        if t0 <= t < t1:
            sc = ease((t - t0) / 0.3, "back")
            fnt = font(66 * sc)
            tw = d.textlength(txt, font=fnt)
            d.rounded_rectangle([W / 2 - tw / 2 - 34, 330 - 50 * sc, W / 2 + tw / 2 + 34, 330 + 50 * sc], 28,
                                fill=STYLE["accent"], outline=(25, 25, 25), width=5)
            d.text((W / 2, 330), txt, font=fnt, fill=(25, 25, 25), anchor="mm")
    for t0, t1, txt, icon in CARDS:
        if t0 <= t < t1:
            draw_card(out, d, txt, icon, ease((t - t0) / 0.3, "back"), min(1.0, (t1 - t) / 0.2))
    if STYLE.get("news"):
        draw_news_overlay(d, t)
    elif STYLE.get("tamasha"):
        draw_tamasha_overlay(d, t)
    for t0, t1, txt, y, size, fill in TEXTS:
        if t0 <= t < t1:
            sc = ease((t - t0) / 0.25, "back")
            d.text((W / 2, y), txt, font=font(size * sc), fill=fill, anchor="mm",
                   stroke_width=max(1, int(9 * sc)), stroke_fill=(20, 20, 20))
    return out


# ═════════════════════════ audio ═════════════════════════
def env(n, attack=0.005, decay=6.0):
    tt = np.arange(n) / SR
    return np.minimum(1, tt / attack) * np.exp(-decay * tt)


def tone(freqs, dur, harm=(1.0,), decay=6.0):
    n = int(dur * SR)
    f = np.asarray(freqs, dtype=float)
    f = np.full(n, float(f)) if f.ndim == 0 else f[:n]
    ph = 2 * np.pi * np.cumsum(f) / SR
    return sum(a * np.sin(ph * (j + 1)) for j, a in enumerate(harm)) * env(len(f), decay=decay)


def lowpass(x, a):
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc += a * (x[i] - acc)
        y[i] = acc
    return y


_SFX = {}


def sfx(name):
    if name in _SFX:
        return _SFX[name]
    rng = np.random.default_rng(sum(map(ord, name)))
    noise = lambda d: rng.uniform(-1, 1, int(d * SR))
    if name == "pop":
        s = tone(np.linspace(500, 1400, int(0.08 * SR)), 0.08, decay=40)
    elif name == "boing":
        tt = np.arange(int(0.6 * SR)) / SR
        s = tone(180 + 260 * tt / 0.6 + 60 * np.sin(2 * np.pi * 9 * tt), 0.6, harm=(1, 0.3), decay=4)
    elif name == "whoosh":
        x = lowpass(noise(0.5), 0.15)
        s = x * np.sin(np.linspace(0, np.pi, len(x))) * 2.5
    elif name == "splat":
        s = tone(np.linspace(140, 50, int(0.3 * SR)), 0.3, decay=12)
        b = lowpass(noise(0.25), 0.4) * env(int(0.25 * SR), decay=14) * 2
        s[: len(b)] += b
    elif name == "thud":
        s = tone(np.linspace(110, 45, int(0.25 * SR)), 0.25, decay=14)
    elif name == "sizzle":
        x = noise(0.7)
        x = x - lowpass(x, 0.05)
        s = x * env(len(x), decay=3) * (0.6 + 0.4 * np.sin(np.arange(len(x)) / SR * 2 * np.pi * 30))
    elif name == "sparkle":
        s = np.zeros(int(0.9 * SR))
        for j, f in enumerate((1568, 2093, 2637, 3136)):
            tt = tone(f, 0.5, harm=(1, 0.2), decay=8)
            i = int(j * 0.07 * SR)
            s[i:i + len(tt)] += tt[: len(s) - i] * 0.6
    elif name == "ding":
        s = tone(1760, 1.0, harm=(1, 0.4, 0.15), decay=4)
    elif name == "trombone":
        parts = []
        for f, d in ((311, 0.35), (293, 0.35), (277, 0.35), (262, 1.1)):
            tt = np.arange(int(d * SR)) / SR
            vib = 1 + (0.03 * np.sin(2 * np.pi * 6 * tt) if d > 1 else 0)
            parts.append(tone(f * vib, d, harm=(1, 0.6, 0.45, 0.3, 0.2), decay=1.2 if d > 1 else 2))
        s = np.concatenate(parts) * 0.6
    elif name == "crunch":
        s = np.zeros(int(0.25 * SR))
        for j in range(5):
            b = rng.uniform(-1, 1, int(0.02 * SR)) * env(int(0.02 * SR), decay=120)
            i = int(j * 0.04 * SR + rng.uniform(0, 0.01) * SR)
            s[i:i + len(b)] += b
    elif name == "gulp":
        s = tone(np.linspace(320, 110, int(0.18 * SR)), 0.18, harm=(1, 0.3), decay=10)
    elif name == "fire":
        x = lowpass(noise(1.6), 0.06) * 3
        s = x * np.minimum(1, np.arange(len(x)) / (0.05 * SR)) * np.exp(-1.2 * np.arange(len(x)) / SR)
    elif name == "step":
        s = tone(np.linspace(160, 70, int(0.06 * SR)), 0.06, decay=50)
    elif name == "tiptoe":
        s = tone(np.linspace(900, 600, int(0.04 * SR)), 0.04, decay=80)
    elif name == "clap":
        s = lowpass(noise(0.12), 0.6) * env(int(0.12 * SR), decay=40) * 2
    elif name == "ring":
        tt = np.arange(int(1.2 * SR)) / SR
        s = np.sin(2 * np.pi * 1800 * tt) * (np.sin(2 * np.pi * 18 * tt) > 0) * 0.6
    elif name == "snore":
        tt = np.arange(int(1.4 * SR)) / SR
        s = lowpass(noise(1.4), 0.05) * 4 * np.sin(np.pi * tt / 1.4) * (0.6 + 0.4 * np.sin(2 * np.pi * 40 * tt))
    elif name == "rise":
        s = tone(np.linspace(300, 900, int(0.6 * SR)), 0.6, harm=(1, 0.3), decay=2)
    elif name == "fall":
        s = tone(np.linspace(900, 250, int(0.6 * SR)), 0.6, harm=(1, 0.3), decay=2)
    elif name == "tick":
        s = tone(2200, 0.03, decay=150)
    elif name == "beep":
        s = tone(1000, 0.38, harm=(1, 0.05), decay=0.4) * 0.8
    elif name == "vineboom":
        tt = np.arange(int(1.2 * SR)) / SR
        s = np.tanh(3 * np.sin(2 * np.pi * (55 * tt - 8 * tt * tt)) * np.exp(-3 * tt)) * 0.9
        s[: int(0.01 * SR)] += np.random.default_rng(3).uniform(-1, 1, int(0.01 * SR)) * 0.6
    elif name == "scratch":
        tt = np.arange(int(0.45 * SR)) / SR
        f = 900 * np.abs(np.sin(2 * np.pi * 3.3 * tt)) + 120
        s = lowpass(np.random.default_rng(5).uniform(-1, 1, len(tt)), 0.35) * 2.2 * np.sin(2 * np.pi * np.cumsum(f) / SR)
        s *= np.exp(-2.5 * tt)
    elif name == "buzz":
        tt = np.arange(int(0.45 * SR)) / SR
        s = np.sign(np.sin(2 * np.pi * 140 * tt)) * 0.35 * np.exp(-2 * tt)
    elif name == "chatter":
        s = np.zeros(int(1.0 * SR))
        for j in range(14):
            b = tone(np.linspace(1200, 900, int(0.02 * SR)), 0.02, decay=100)
            i = int(j * 0.07 * SR)
            s[i:i + len(b)] += b
    elif name in ("newsjingle", "newshit"):                 # TV news: brass stabs + timpani
        brass = (1, 0.7, 0.5, 0.35, 0.22, 0.12)
        notes = ((0.0, 392.0), (0.17, 392.0), (0.34, 523.3)) if name == "newsjingle" else ((0.0, 523.3),)
        L_ = 2.0 if name == "newsjingle" else 0.7
        s = np.zeros(int(L_ * SR))
        for at, f in notes:
            st_ = tone(f, 0.16, harm=brass, decay=9) * 0.8
            i = int(at * SR)
            s[i:i + len(st_)] += st_[: len(s) - i]
        hold_at = 0.52 if name == "newsjingle" else 0.0
        for f in ((261.6, 329.6, 392.0, 523.3) if name == "newsjingle" else (392.0, 523.3)):
            ch = tone(f, L_ - hold_at, harm=brass, decay=2.2) * 0.32
            i = int(hold_at * SR)
            s[i:i + len(ch)] += ch[: len(s) - i]
        roll = lowpass(noise(L_), 0.08) * env(int(L_ * SR), attack=0.3, decay=2.5) * 1.4
        s += roll[: len(s)]
        boom = tone(np.linspace(90, 50, int(0.6 * SR)), 0.6, decay=5)
        i = int(hold_at * SR)
        s[i:i + len(boom)] += boom[: len(s) - i] * 0.9
    elif name == "fanfare":                                 # game-show fanfare: tez brass arpeggio + chord
        brass = (1, 0.7, 0.5, 0.35, 0.22, 0.12)
        s = np.zeros(int(1.8 * SR))
        for k, f in enumerate((392.0, 523.3, 659.3, 784.0)):
            st_ = tone(f, 0.14, harm=brass, decay=10) * 0.7
            i = int(k * 0.11 * SR)
            s[i:i + len(st_)] += st_
        for f in (523.3, 659.3, 784.0, 1046.5):
            ch = tone(f, 1.3, harm=brass, decay=2.0) * 0.28
            i = int(0.45 * SR)
            s[i:i + len(ch)] += ch[: len(s) - i]
    elif name == "drumroll":
        L_ = 1.2
        s = np.zeros(int(1.6 * SR))
        x = lowpass(noise(L_), 0.25) * (0.5 + 0.5 * np.sin(np.arange(int(L_ * SR)) / SR * 2 * np.pi * 18) ** 2)
        x *= np.linspace(0.3, 1.0, len(x))
        s[:len(x)] += x * 1.6
        cym = noise(0.4)
        cym = (cym - lowpass(cym, 0.3)) * env(len(cym), decay=6)
        i = int(L_ * SR)
        s[i:i + len(cym)] += cym[: len(s) - i]
    elif name == "rimshot":                                 # ba-dum-tss
        s = np.zeros(int(0.9 * SR))
        for at, f in ((0.0, 210.0), (0.14, 150.0)):
            tm = tone(np.linspace(f * 1.4, f, int(0.18 * SR)), 0.18, decay=18)
            i = int(at * SR)
            s[i:i + len(tm)] += tm
        cym = noise(0.6)
        cym = (cym - lowpass(cym, 0.3)) * env(len(cym), decay=5) * 0.9
        i = int(0.3 * SR)
        s[i:i + len(cym)] += cym[: len(s) - i]
    else:
        s = np.zeros(10)
    _SFX[name] = s
    return s


def news_bed(total, seed):
    """News channel jaisa tension music: tik-tik hi-hat, dhadkan jaisa bass, halki chord."""
    n = int(total * SR)
    out = np.zeros(n + SR)
    rng = np.random.default_rng(seed % 1000)
    hat = rng.uniform(-1, 1, int(0.04 * SR))
    hat = (hat - lowpass(hat, 0.3)) * env(len(hat), decay=60)
    bass = tone(np.linspace(70, 55, int(0.35 * SR)), 0.35, decay=9)
    pad = sum(tone(f, 4.0, harm=(1, 0.3), decay=0.6) for f in (220.0, 261.6, 329.6)) * 0.12
    k = 0
    t = 0.0
    while t < total:
        i = int(t * SR)
        out[i:i + len(hat)] += hat * (0.5 if k % 2 else 0.25)
        if k % 4 == 0:
            out[i:i + len(bass)] += bass * 0.8
        if k % 16 == 0:
            out[i:i + len(pad)] += pad[: len(out) - i]
        k += 1
        t += 0.25
    return out[:n]


def pluck(f, dur, decay, rng):
    n = int(dur * SR)
    period = max(2, int(SR / f))
    buf = rng.uniform(-1, 1, period)
    out = np.empty(n)
    for i in range(n):
        j = i % period
        out[i] = buf[j]
        buf[j] = decay * 0.5 * (buf[j] + buf[(j + 1) % period])
    return out


def music(total, seed):
    """Har story ki alag dhun (pentatonic, seed se)."""
    rnd = random.Random(seed)
    step = 60 / rnd.choice([112, 120, 128, 136, 144]) / 2
    root = rnd.choice([196.0, 220.0, 246.9, 261.6, 293.7])
    scale = [0, 2, 4, 7, 9, 12, 14, 16]
    mel = [None if rnd.random() < 0.3 else rnd.choice(scale) for _ in range(32)]
    bass = [rnd.choice([0, 5, 7, -5]) for _ in range(4)]
    out = np.zeros(int(total * SR) + SR)
    cache = {}
    rng = np.random.default_rng(seed % 1000)

    def note(f, d, dec):
        key = (round(f, 1), d, dec)
        if key not in cache:
            cache[key] = pluck(f, d, dec, rng)
        return cache[key]
    i, tt = 0, 0.0
    while tt < total:
        n = mel[i % len(mel)]
        if n is not None:
            s = note(root * 2 ** (n / 12), 0.35, 0.993)
            j = int(tt * SR); out[j:j + len(s)] += s * 0.5
        if i % 4 == 0:
            s = note(root / 2 * 2 ** (bass[(i // 8) % 4] / 12), 0.5, 0.995)
            j = int(tt * SR); out[j:j + len(s)] += s * 0.7
        tt += step; i += 1
    return out[: int(total * SR)]


# emotion -> (rate %, pitch Hz, volume %) — awaaz mein bhaav
EMO_VOICE = {
    "angry": (18, 12, 25), "funny": (12, 18, 10), "happy": (10, 15, 10), "excited": (20, 22, 20),
    "sad": (-18, -18, -10), "scared": (24, 28, 5), "sneaky": (-8, -6, -35), "shock": (15, 25, 20),
    "lazy": (-22, -12, -15), "proud": (0, -6, 15), "sarcastic": (-5, 4, 0), "news": (32, -4, 25),
}
EMO_GUESS = {
    "scold": "angry", "angry": "angry", "throw_item": "angry", "chase": "angry", "sad": "sad", "scared": "scared",
    "hide": "sneaky", "sneaky_look": "sneaky", "tiptoe": "sneaky", "laugh": "funny", "point_laugh": "funny",
    "dance": "happy", "cheer": "excited", "notice": "excited", "shock": "shock", "wake_up": "shock",
    "yawn_sleep": "lazy", "study": "lazy", "cool": "proud", "facepalm": "sarcastic", "spicy_fire": "shock",
    "love": "happy", "idea": "excited", "wait_bus": "sarcastic",
}


_PARLER_OFF = {}
TTS_USED = {"parler": 0, "edge": 0, "fail": 0}       # QC: CI pe robot awaaz to nahi lagi?


def tts_wav(text, who, emo=None):
    """Pehle AI4Bharat Indic Parler (emotion ke saath), fail ho toh Microsoft edge-tts."""
    CACHE.mkdir(exist_ok=True)
    vkey = STYLE["chars"][who].get("voice", "m")
    try:
        import parler_voice as PV
        if PV.available() and not _PARLER_OFF:
            f = CACHE / f"p_{hashlib.md5((text + vkey + str(emo)).encode()).hexdigest()[:14]}.npy"
            if not f.exists():
                np.save(f, PV.synth(text, vkey, emo, SR))
            TTS_USED["parler"] += 1
            return np.load(f)
    except Exception as e:  # noqa: BLE001
        print(f"   ⚠️  Parler awaaz fail ({e.__class__.__name__}: {str(e)[:120]}) — Microsoft awaaz use kar rahe hain")
        _PARLER_OFF["x"] = True
    TTS_USED["edge"] += 1
    return _edge_wav(text, who, emo)


def _edge_wav(text, who, emo=None):
    import edge_tts
    voice, pitch = VOICES.get(str(STYLE["chars"][who].get("voice", "m")).partition("|")[0], VOICES["m"])
    r_, p_, v_ = EMO_VOICE.get(emo, (12, 0, 5))
    if STYLE.get("tv"):                           # TV show: sab tez bolte hain
        r_ = max(r_, 0) + 15
    p = f"{pitch + 20 + p_:+d}Hz"
    rate, vol = f"{r_:+d}%", f"{v_:+d}%"
    mp3 = CACHE / f"{hashlib.md5((text + voice + p + rate + vol).encode()).hexdigest()[:12]}.mp3"
    wav = mp3.with_suffix(".wav")
    if not wav.exists():
        async def go():
            await edge_tts.Communicate(text, voice, rate=rate, pitch=p, volume=vol).save(str(mp3))
        asyncio.run(go())
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3), "-ac", "1", "-ar", str(SR), str(wav)],
                       check=True)
    with wave.open(str(wav)) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    nz = np.nonzero(np.abs(a) > 0.012)[0]                 # aage-peeche ki chuppi kaato (timing tight)
    return a[max(0, nz[0] - int(0.04 * SR)): nz[-1] + int(0.12 * SR)] if len(nz) else a


def build_audio(step_events, path):
    n = int(DUR * SR)
    mix = np.zeros(n + SR * 2)

    def put(sig, t, gain):
        i = int(t * SR)
        if 0 <= i < n:
            sig = sig[: len(mix) - i]
            mix[i:i + len(sig)] += sig * gain

    vol = np.ones(n)
    ramp = int(0.3 * SR)
    for a, b in MUSIC_CUTS:
        ia, ib = max(0, int(a * SR)), min(n, int(b * SR))
        vol[ia:ib] = 0
        vol[ib:ib + ramp] = np.linspace(0, 1, len(vol[ib:ib + ramp]))
    vol[-int(0.8 * SR):] *= np.linspace(1, 0, int(0.8 * SR))
    if STYLE.get("news"):
        mix[:n] += news_bed(DUR, STYLE["seed"]) * 0.11 * vol
    elif STYLE.get("tamasha"):
        mix[:n] += music(DUR, STYLE["seed"]) * 0.10 * vol
    else:
        mix[:n] += music(DUR, STYLE["seed"]) * 0.16 * vol
    for t, name, g in SFX:
        put(sfx(name), t, g)
    for t, kind in step_events:
        put(sfx(kind), t, 0.3)
    for t, text, who, emo in VOICE:
        try:
            g = 1.15 if emo in ("angry", "shock", "excited") else 1.0
            put(tts_wav(text, who, emo), t, g * (1.35 if STYLE.get("tv") else 1.0))
        except Exception as e:  # noqa: BLE001
            print(f"   ⚠️  voice '{text}' nahi bani: {e}")
            TTS_USED["fail"] += 1
    mix = mix[:n]
    mix = mix / max(1e-6, np.max(np.abs(mix))) * 0.9
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())


# ═════════════════════════ main ═════════════════════════
def frames_params():
    out, steps = [], []
    ph = {"": 0.0, "b_": 0.0}
    last = {"": 0, "b_": 0}
    for f in range(int(DUR * FPS)):
        t = f / FPS
        p = T.sample(t)
        for pre in ("", "b_"):
            if p[pre + "walk"] > 0.05 and p[pre + "vis"] > 0.5:
                ph[pre] += 2 * math.pi * p[pre + "walk_hz"] / FPS
                k = int(ph[pre] // math.pi)
                if k != last[pre]:
                    steps.append((t, "tiptoe" if p[pre + "walk_hz"] < 1.3 else "step"))
                    last[pre] = k
            p[pre + "_phase"] = ph[pre]
        p["_t"] = t
        out.append(p)
    return out, steps


def render(story, mp4, preview_dir=None, preview_times=None):
    setup(story)
    random.seed(7)
    bg = {sc: make_background(sc) for sc in {sc for _, sc in SCENE_TL}}
    params, steps = frames_params()
    if preview_dir:
        Path(preview_dir).mkdir(parents=True, exist_ok=True)
        for old in Path(preview_dir).glob("p_*.png"):
            old.unlink()
        times = preview_times or [f / FPS for f in range(0, len(params), int(FPS * 1.5))]
        for t in times:
            f = min(len(params) - 1, int(t * FPS))
            draw_frame(bg, params[f], f / FPS).save(Path(preview_dir) / f"p_{f / FPS:05.1f}.png")
        return DUR
    mp4 = Path(mp4)
    mp4.parent.mkdir(parents=True, exist_ok=True)
    wav = mp4.with_suffix(".wav")
    print(f"🔊 audio... ({DUR:.1f}s)")
    build_audio(steps, wav)
    print("🎞️  frames...")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", str(wav),
                           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                           "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(mp4)],
                          stdin=subprocess.PIPE)
    for i, p in enumerate(params):
        ff.stdin.write(draw_frame(bg, p, i / FPS).tobytes())
        if i % 150 == 0:
            print(f"   {i / FPS:4.1f}s / {DUR:.0f}s", flush=True)
    ff.stdin.close()
    if ff.wait() != 0:
        raise RuntimeError("ffmpeg fail")
    wav.unlink(missing_ok=True)
    print("✅", mp4)
    return DUR


def main():
    ap = argparse.ArgumentParser(description="story.json -> stickman mp4")
    ap.add_argument("story")
    ap.add_argument("out", nargs="?", default=str(OUT / "video.mp4"))
    ap.add_argument("--preview", action="store_true", help="sirf PNG frames (out/preview/)")
    args = ap.parse_args()
    story = json.loads(Path(args.story).read_text())
    render(story, args.out, OUT / "preview" if args.preview else None)


if __name__ == "__main__":
    main()
