"""Naye roz ke formats ka common engine (Skia drawing + PIL Hindi text + awaaz/music mix + mp4).

Har format ek Film deta hai:   film.dur, film.draw(c, t), film.voice / film.sfx / film.caps
    import fmtkit as K
    K.render(film, "final.mp4")
"""
import gzip
import json
import math
import re
import subprocess
import time
import urllib.request
import wave
from functools import lru_cache
from pathlib import Path

import numpy as np
import skia
from PIL import Image, ImageDraw, ImageFont

import engine as E
import props as PR

HERE = Path(__file__).resolve().parent
W, H, FPS, SR = 1080, 1920, 30, E.SR
HIND, KALAM = str(HERE / "fonts" / "Hind-Bold.ttf"), str(HERE / "fonts" / "Kalam-Bold.ttf")
SVG_DIR = PR.ASSETS / "openmoji-svg"
SVG_URL = f"https://raw.githubusercontent.com/hfg-gmuend/openmoji/{PR.OM_VERSION}/black/svg/"


# ───────────── chhote helper
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def lerp(a, b, u):
    return a + (b - a) * u


def smooth(u):
    u = clamp(u)
    return u * u * u * (u * (6 * u - 15) + 10)


def out3(u):
    return 1 - (1 - clamp(u)) ** 3


def back(u):
    u = clamp(u) - 1
    return 1 + 2.4 * u ** 3 + 1.4 * u ** 2


def mixc(a, b, u):
    return tuple(int(round(lerp(a[i], b[i], u))) for i in range(3))


def col(c, a=1.0):
    return skia.Color(int(c[0]), int(c[1]), int(c[2]), int(255 * clamp(a)))


def fill(c, a=1.0, blur=0, shader=None):
    p = skia.Paint(AntiAlias=True, Color=col(c, a))
    if blur:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    if shader:
        p.setShader(shader)
    return p


def stroke(c, w, a=1.0, dash=None):
    p = skia.Paint(AntiAlias=True, Color=col(c, a), Style=skia.Paint.kStroke_Style, StrokeWidth=w,
                   StrokeCap=skia.Paint.kRound_Cap, StrokeJoin=skia.Paint.kRound_Join)
    if dash:
        p.setPathEffect(skia.DashPathEffect.Make(list(dash), 0))
    return p


def vgrad(top, bot, y0=0, y1=H):
    return skia.GradientShader.MakeLinear([skia.Point(0, y0), skia.Point(0, y1)], [col(top), col(bot)])


def rgrad(cx, cy, r, stops):
    """stops: [(pos, colour)]"""
    return skia.GradientShader.MakeRadial(skia.Point(cx, cy), max(r, 0.1), [col(c) for _, c in stops],
                                          [p for p, _ in stops])


def rrect(c, x, y, w, h, r, paint):
    c.drawRoundRect(skia.Rect.MakeXYWH(x, y, w, h), r, r, paint)


def shadow(c, x, y, w, h, r, blur=18, dy=10, a=0.25):
    rrect(c, x, y + dy, w, h, r, fill((0, 0, 0), a, blur))


def poly(pts, close=True):
    b = skia.PathBuilder()
    b.moveTo(*pts[0])
    for p in pts[1:]:
        b.lineTo(*p)
    if close:
        b.close()
    return b.detach()


# ───────────── text (PIL raqm = sahi Hindi matra) -> Skia image
CLEAN = str.maketrans({"\u2011": "-", "\u2010": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-", "\u2212": "-",
                       "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2026": "...", "\u00a0": " ",
                       "\u202f": " ", "\u2009": " ", "\u2192": ">"})


def clean(s):
    """Font mein na hone wale 'smart' akshar -> saade (warna dabba dikhta hai / QC fail)."""
    return str(s or "").translate(CLEAN)


@lru_cache(maxsize=64)
def _font(path, size):
    return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)


def to_skia(im):
    return skia.Image.fromarray(np.array(im.convert("RGBA")), colorType=skia.kRGBA_8888_ColorType, copy=True)


@lru_cache(maxsize=1500)
def _sprite(s, size, c, sw, sc, path):
    f = _font(path, size)
    x0, y0, x1, y1 = f.getbbox(s, anchor="ls", stroke_width=sw)
    asc, desc = f.getmetrics()
    w, h = int(x1 - x0) + 8, asc + desc + 2 * sw + 8
    im = Image.new("RGBA", (max(w, 1), h), (*(sc or c), 0))
    ImageDraw.Draw(im).text((4 - x0, 4 + sw + asc), s, font=f, fill=(*c, 255), anchor="ls", stroke_width=sw,
                            stroke_fill=(*(sc or c), 255))
    return to_skia(im), w, h


def width(s, size, path=HIND):
    return _font(path, int(size)).getlength(clean(s))


def text(c, x, y, s, size, colour, anchor="m", sw=0, sc=(15, 15, 20), a=1.0, scale=1.0, rot=0, font=HIND):
    """y = beech ki line. anchor: l / m / r"""
    s = clean(s)
    if not s.strip() or a <= 0.01 or scale <= 0.02:
        return 0
    im, w, h = _sprite(s, int(size), tuple(colour), int(sw), tuple(sc) if sw else None, font)
    c.save()
    c.translate(x, y)
    if rot:
        c.rotate(rot)
    c.scale(scale, scale)
    ox = {"l": 0, "m": -w / 2, "r": -w}[anchor]
    c.drawImage(im, ox, -h / 2, skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear),
                skia.Paint(Alphaf=clamp(a)))
    c.restore()
    return w * scale


def wrap(s, size, maxw, path=HIND):
    lines, cur = [], ""
    for w_ in clean(s).split():
        nxt = (cur + " " + w_).strip()
        if cur and width(nxt, size, path) > maxw:
            lines.append(cur)
            cur = w_
        else:
            cur = nxt
    return lines + ([cur] if cur else [])


def fit(s, size, maxw, path=HIND, least=28):
    while size > least and width(s, size, path) > maxw:
        size -= 2
    return size


# ───────────── OpenMoji: rangeen PNG + line SVG (whiteboard ke strokes)
USED = {"om": False}


@lru_cache(maxsize=256)
def _icon(hexcode, px):
    PR.ensure_assets()
    im = Image.open(PR.OM_DIR / f"{hexcode}.png").convert("RGBA")
    im = im.crop(im.getbbox())
    k = px / max(im.size)
    im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    USED["om"] = True
    return to_skia(im), im.width, im.height


def has_icon(hexcode):
    PR.ensure_assets()
    return (PR.OM_DIR / f"{hexcode}.png").exists()


def icon(c, hexcode, cx, cy, size, a=1.0, rot=0, flip=False, anchor="m", by="max"):
    """by='max': lambi side = size; by='h': oonchai = size. anchor 'b' = cy neeche ka kinara."""
    im, w, h = _icon(hexcode, 600)
    k = size / (h if by == "h" else max(w, h))
    c.save()
    c.translate(cx, cy)
    if rot:
        c.rotate(rot)
    c.scale(-k if flip else k, k)
    c.drawImage(im, -w / 2, -h if anchor == "b" else -h / 2,
                skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear), skia.Paint(Alphaf=clamp(a)))
    c.restore()
    return w * k, h * k


def icon_ratio(hexcode):
    _, w, h = _icon(hexcode, 600)
    return w / h


@lru_cache(maxsize=1)
def _names():
    return {ann: hx for ann, _, _, hx in PR.catalog()}


def find_icon(name):
    """English noun -> OpenMoji hex (AI ke bane props nahi — unki quality kachchi hai)."""
    n = " ".join(str(name).lower().split())
    n = PR.ALIASES.get(n, n)
    if n in _names():
        return _names()[n]
    q = set(PR.words(n))
    best = max(((2.0 * len(q & aw) + 0.6 * len(q & tw) - 0.15 * len(aw - q) + (1.5 if q <= aw else 0), hx)
                for _, aw, tw, hx in PR.catalog() if q & (aw | tw)), default=(0, None))
    return best[1] if q and best[0] >= 2.2 else None


class _SkPen:
    """fontTools pen -> alag-alag contour (har stroke)."""
    def __init__(self):
        self.b, self.n = skia.PathBuilder(), 0

    def moveTo(self, p):
        self.b.moveTo(*p)

    def lineTo(self, p):
        self.b.lineTo(*p)
        self.n += 1

    def curveTo(self, a, b, p):
        self.b.cubicTo(*a, *b, *p)
        self.n += 1

    def qCurveTo(self, *pts):
        for i in range(0, len(pts) - 1, 2):
            self.b.quadTo(*pts[i], *pts[i + 1])
        self.n += 1

    def closePath(self):
        self.b.close()

    def endPath(self):
        pass

    def addComponent(self, *a):
        pass


@lru_cache(maxsize=64)
def strokes(hexcode):
    """OpenMoji ki line drawing -> [(skia.Path contour, lambai, bhara hua?)] 72x72 box mein."""
    from xml.etree import ElementTree as ET
    from fontTools.pens.transformPen import TransformPen
    from fontTools.svgLib.path import SVGPath
    SVG_DIR.mkdir(parents=True, exist_ok=True)
    f = SVG_DIR / f"{hexcode}.svg"
    if not f.exists():
        with urllib.request.urlopen(SVG_URL + f.name, timeout=40) as r:
            f.write_bytes(r.read())
    USED["om"] = True
    root, out = ET.fromstring(f.read_bytes()), []
    ns = "{http://www.w3.org/2000/svg}"
    for el in root.iter():
        if el.tag not in {ns + t for t in ("path", "circle", "ellipse", "line", "polyline", "polygon", "rect")}:
            continue
        one = ET.Element(ns + "svg")
        one.append(el)
        pen = _SkPen()
        try:
            SVGPath.fromstring(ET.tostring(one)).draw(TransformPen(pen, (1, 0, 0, 1, 0, 0)))
        except Exception:  # noqa: BLE001
            continue
        solid = el.get("fill") not in (None, "none") and el.get("stroke") in (None, "none")
        m = skia.PathMeasure(pen.b.detach(), False)
        while True:
            L = m.getLength()
            if L > 0.6:
                seg = skia.Path()
                m.getSegment(0, L, seg, True)
                out.append((seg, L, solid))
            if not m.nextContour():
                break
    return out


def draw_strokes(c, hexcode, cx, cy, size, u, ink=(30, 34, 48), sw=2.0, a=1.0):
    """Drawing ka u hissa (0..1) — pen jahan hai wo (x, y) lautata hai."""
    segs = strokes(hexcode)
    total = sum(L for _, L, _ in segs) or 1
    left, tip, k = total * clamp(u), None, size / 72
    c.save()
    c.translate(cx - size / 2, cy - size / 2)
    c.scale(k, k)
    for path, L, solid in segs:
        if left <= 0:
            break
        if left >= L:
            c.drawPath(path, fill(ink, a) if solid else stroke(ink, sw, a))
        else:
            m, seg = skia.PathMeasure(path, False), skia.Path()
            m.getSegment(0, left, seg, True)
            c.drawPath(seg, stroke(ink, sw, a))
            pos = m.getPosTan(left)
            pt = pos[0] if isinstance(pos, (tuple, list)) else pos
            tip = (cx - size / 2 + pt.x() * k, cy - size / 2 + pt.y() * k)
        left -= L
    c.restore()
    return tip


# ───────────── duniya ka map (Natural Earth, public domain; Bharat ki official seema)
@lru_cache(maxsize=1)
def world():
    d = json.loads(gzip.decompress((HERE / "data" / "world_ind.json.gz").read_bytes()))
    return {n: (v["iso"], [np.array(r, float) for r in v["rings"]]) for n, v in d.items()}


# ───────────── film
class Film:
    lang, voice_key, mute = "hi", "m", False
    music_gain = 0.13

    def __init__(self, seed):
        self.seed, self.dur = seed, 20.0
        self.voice, self.sfx, self.caps = [], [], []       # (t, wav) / (t, naam, gain) / (t0, t1, text)

    def bed(self):
        """peeche ka music"""
        return E.music(self.dur, self.seed)

    def say(self, t, line, emo="excited"):
        """Awaaz banao, caption lagao; lautata hai: khatam hone ka time."""
        E.STYLE = {"chars": {"a": {"voice": self.voice_key}}}
        if self.mute:                                                             # sirf frames dekhne ke liye (awaaz ka andaza)
            wav = np.zeros(int((.55 + .062 * len(line)) * SR), np.float32)
        else:
            for k in range(8):                                                    # network ki ek-baar ki gadbad
                try:
                    wav = E.tts_wav(clean(line), "a", emo)
                    break
                except Exception:  # noqa: BLE001
                    if k == 7:
                        raise
                    time.sleep(1.5 + k)
        self.voice.append((t, wav))
        d = len(wav) / SR
        self.caps.append((t, t + d, clean(line)))
        return t + d

    def hit(self, t, name, gain=0.5):
        self.sfx.append((t, name, gain))

    def draw(self, c, t):
        raise NotImplementedError


def captions(c, caps, t, y=1420, size=74, dark=False, hi=(255, 214, 40), font=HIND):
    """3-4 shabd ka tukda, bolta shabd rangeen. Time = akshar ki ginti ke hisaab se (lamba shabd zyada der)."""
    for t0, t1, line in caps:
        if not t0 <= t < t1 + 0.12:
            continue
        ws = line.split()
        wt = np.cumsum([0] + [len(w_) + 1.5 + (4 if w_[-1] in "।,?!." else 0) for w_ in ws])
        now = (t - t0) / max(0.2, t1 - t0) * wt[-1]
        k = int(clamp(np.searchsorted(wt, now, "right") - 1, 0, len(ws) - 1))
        groups, cur = [], []
        for i, w_ in enumerate(ws):
            if cur and (len(cur) == 4 or width(" ".join(ws[j] for j in cur + [i]), size, font) > 860):
                groups.append(cur)
                cur = []
            cur.append(i)
            if w_[-1] in "।?!":
                groups.append(cur)
                cur = []
        groups += [cur] if cur else []
        g = next(g_ for g_ in groups if k in g_)
        sp = width(" ", size, font) + 4
        tot = sum(width(ws[i], size, font) for i in g) + sp * (len(g) - 1)
        s_age = (now - wt[g[0]]) / wt[-1] * (t1 - t0)
        pop = 0.9 + 0.1 * back(s_age / 0.16)
        x = W / 2 - tot / 2 * pop
        for i in g:
            ww = width(ws[i], size, font)
            on = i == k
            text(c, x + ww / 2 * pop, y, ws[i], size, hi if on else (255, 255, 255), sw=9,
                 sc=(18, 18, 26), scale=pop * (1.08 if on else 1.0), font=font)
            x += (ww + sp) * pop
        return


def credit(c, s, t, dur, colour=(255, 255, 255)):
    if t > dur - 3:
        text(c, W / 2, 1880, s, 24, colour, a=0.75 * clamp(t - dur + 3), sw=2, sc=(40, 40, 40))


def mix(film):
    n = int(film.dur * SR)
    voice, fx = np.zeros(n + 4 * SR), np.zeros(n + 4 * SR)
    for t, wav in film.voice:
        i = int(t * SR)
        s = wav[: max(0, len(voice) - i)]
        voice[i:i + len(s)] += s
    for t, name, g in film.sfx:
        i, s = int(t * SR), E.sfx(name)
        if 0 <= i < n:
            s = s[: len(fx) - i]
            fx[i:i + len(s)] += s * g
    bed = film.bed()[:n]
    bed = np.pad(bed, (0, n - len(bed)))
    # ducking: awaaz aate hi music dheema, ruke to wapas (100ms / 450ms)
    hop = SR // 100
    env = np.sqrt(np.convolve(voice[:n] ** 2, np.ones(hop * 3) / (hop * 3), "same"))[::hop] > 0.02
    g, cur = np.empty(len(env)), 1.0
    for i, on in enumerate(env):
        cur += ((0.32 if on else 1.0) - cur) * (0.2 if on else 0.045)
        g[i] = cur
    bed = bed * np.interp(np.arange(n), np.arange(len(g)) * hop, g) * film.music_gain
    out = voice[:n] * 0.95 + fx[:n] * 0.55 + bed
    fade = int(0.5 * SR)
    out[-fade:] *= np.linspace(1, 0, fade)
    ref = np.percentile(np.abs(out), 99.5)                                        # tez jhatke (boom/pop) naram karo, warna baaki sab dheema rehta hai
    out = np.tanh(out / max(1e-6, ref) * 0.75)
    return out / max(1e-6, np.abs(out).max()) * 0.9


def frame(film, t, surf=None):
    surf = surf or skia.Surface(W, H)
    c = surf.getCanvas()
    c.clear(skia.ColorBLACK)
    c.save()
    film.draw(c, t)
    c.restore()
    return surf.toarray(colorType=skia.kRGBA_8888_ColorType)


def stills(film, times, path, cols=5, wd=330):
    ims = [Image.fromarray(frame(film, min(t, film.dur - 0.05))[:, :, :3]).resize((wd, wd * H // W), Image.LANCZOS)
           for t in times]
    rows = math.ceil(len(ims) / cols)
    out = Image.new("RGB", (cols * wd, rows * ims[0].height))
    for i, im in enumerate(ims):
        out.paste(im, (i % cols * wd, i // cols * im.height))
    out.save(path)


def render(film, mp4):
    mp4 = Path(mp4)
    wav = mp4.with_suffix(".mix.wav")
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((mix(film) * 32767).astype(np.int16).tobytes())
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "medium", "-crf", "19",
                           "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000,alimiter=limit=0.8:level=false", "-ar", "48000",
                           "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(mp4)],
                          stdin=subprocess.PIPE)
    surf = skia.Surface(W, H)
    for i in range(int(film.dur * FPS)):
        ff.stdin.write(frame(film, i / FPS, surf).tobytes())
    ff.stdin.close()
    if ff.wait() != 0:
        raise RuntimeError("ffmpeg fail")
    wav.unlink(missing_ok=True)


def slugtags(tags):
    return " ".join("#" + re.sub(r"\W+", "", t) for t in tags[:6])
