"""Bakwaas Bulletin, naye cartoon roop mein: ek video = ek khabar, poori hansi wali kahani.

    python stickman/toon_news.py <bank number> out.mp4 [--stills out.png]
from auto.py: make(old_jokes, seed) -> kahani, render(kahani, mp4) -> seconds
"""
import json
import os
import random
import re
import sys
import time
import unicodedata

import skia

import engine as E
import fmtkit as K
import parler_voice as PV
import toon_ai as AI
import toon_play as TP
import toon_world as TW
from fmtkit import H, W, clamp, lerp, text
from toon import P, SH, SW, beam, box, dark, floor, glow, light, line, oval, path, shape
from toon_news_bank import CH, KH, NEWS

RED, YEL = (222, 28, 40), (255, 206, 46)
STYLES = ("pop", "comic", "sunset", "neon", "pastel")                                      # news saaf aur chamakdar dikhe


# ───────────── studio (har video mein rang aur saja-wat alag)
def studio(c, r):
    base = r.r.choice([(38, 48, 128), (92, 40, 120), (22, 92, 112), (120, 36, 70), (40, 84, 66)])
    c.drawRect(skia.Rect.MakeWH(SW, SH), P((0, 0, 0), shader=K.vgrad(light(base, .12), dark(base, .45), 0, 1300)))
    kind = r.r.randrange(3)
    if kind == 0:
        for k in range(13):
            box(c, 20 + k * 140, -10, 62, 1310, light(base, .10 + .12 * (k % 2)), 0, 0, 0)
    elif kind == 1:
        for k in range(6):
            for j in range(8):
                box(c, 20 + k * 300 + 150 * (j % 2), 20 + j * 160, 270, 130, light(base, .06 + .07 * ((k + j) % 3)), 16, 0, 0)
    else:
        for k in range(9, 0, -1):
            c.drawCircle(900, 640, k * 130, P(light(base, .05 * (k % 3) + .04)))
    for x in (170, 1630):
        box(c, x - 26, 120, 52, 1180, light(r.a, .1), 10, 7)
        glow(c, x, 640, 420, light(r.a, .3), .45)
    # board
    box(c, 560, 250, 680, 350, (18, 18, 40), 34, 12, 0)
    K.rrect(c, 578, 268, 644, 314, 24, K.stroke(YEL, 9))
    r.label(c, 900, 344, "बकवास", 124, YEL, sw=9, sc=(140, 20, 30))
    r.label(c, 900, 448, "बुलेटिन", 108, (255, 255, 255), sw=9, sc=(140, 20, 30))
    r.label(c, 900, 548, "खबर कम, बकवास ज़्यादा!", 46, (255, 170, 170))
    floor(c, 1300, dark(base, .7), wood=False)
    for x0, x1 in ((420, 700), (1380, 1100)):
        beam(c, [(x0 - 30, 0), (x0 + 30, 0), (x1 + 260, 1740), (x1 - 260, 1740)], (255, 250, 220), .18, 24)


TW.PLACES["studio"] = studio


class NewsFilm(TP.ToonFilm):
    music_gain = .30

    def __init__(self, story, seed=1, style=None):
        for s in story["shots"]:                                                          # studio: anchor + board dono poore dikhein
            if s["place"] == "studio":
                s["zoom"], s["y0"], s["cam"] = (1.2, 960, "push") if len(s["who"]) == 1 else (1.06, 960, "push")
                for w in s["who"]:
                    w["fx"].pop("meter", None)                                            # board ke upar na chadhe
        super().__init__(story, seed, style if style in TP.STYLES else random.Random(seed * 7).choice(STYLES))
        for n, h in (story.get("hair") or {}).items():
            if n in self.look:
                self.look[n]["hair"] = h
        self.brk = []                                                                     # (time, likhawat) laal patti
        prev = None
        for s in self.shots:
            if s["place"] == "studio" and prev != "studio" and s["by"] == KH and s["i"] < len(self.shots) - 1:
                self.brk.append((s["a"], "ब्रेकिंग न्यूज़" if not self.brk else self.rnd.choice(["ताज़ा अपडेट", "बड़ा ख़ुलासा", "सबसे पहले हम"])))
                self.hit(s["a"] + .05, "newshit" if self.brk[1:] else "newsjingle", .7)
            prev = s["place"]
        self.tick = "   •   ".join(story.get("ticker") or []) or "खबर कम, बकवास ज़्यादा!"

    def bed(self):
        return E.news_bed(self.dur, self.seed) * .8

    def person(self, c, s, w, slot, side, t, q, late, amp, n):
        if late > 0 and (s["then"].get("do") or {}).get(w["id"]) == "fall":                # gira hua neeche ki patti ke peechhe na chhupe
            slot = (slot[0], slot[1] - 190 * clamp(late / .3), slot[2])
        out = super().person(c, s, w, slot, side, t, q, late, amp, n)
        if s["place"] == "studio" and w["id"] == KH:                                      # anchor ke aage desk
            x, y, sc = slot
            fall = (s["then"].get("do") or {}).get(KH) == "fall" and late > 0
            if not fall:
                d = lambda v: v * sc
                box(c, x - d(300), y - d(330), d(600), d(420), RED, 18, 8)
                box(c, x - d(300), y - d(270), d(600), d(30), YEL, 0, 0, 0)
                box(c, x - d(340), y - d(372), d(680), d(54), (250, 250, 255), 20, 8, 0)
                K.icon(c, "1F3A4", x - d(210), y - d(430), d(150), rot=-12)
        return out

    def hook(self, c, t, q):
        """pehla second: board ke saath badi headline"""

    def words(self, c, s, t):
        th = s["then"].get("text")
        if th and s["e"] < t < s["e"] + (1.0 if s["i"] == len(self.shots) - 1 else 99):                                                             # bada shabd sir ke upar nahi, beech mein
            late = t - s["e"]
            y = 330 if s["place"] != "studio" else 1290
            text(c, W / 2, y, th, K.fit(th, 150, 940), self.S["hi"], sw=16, sc=(20, 14, 30), scale=K.back(late / .24), rot=-4)
        if s.get("card"):
            a, w = clamp((s["a"] + 1.5 - t) / .25), K.width(s["card"], 66) + 70
            x = lerp(-w, 0, K.out3((t - s["a"]) / .3))
            K.rrect(c, x - 30, 290, w + 30, 104, 18, P((20, 14, 34), .88 * a))
            text(c, x + 34, 344, s["card"], 66, self.S["hi"], "l", a=a)

    def draw(self, c, t):
        super().draw(c, t)
        s = next((x for x in self.shots if t < x["b"]), self.shots[-1])
        R = skia.Rect.MakeXYWH
        # LIVE + comedy
        K.rrect(c, 36, 104, 190, 74, 16, P(RED if int(t * 2.2) % 2 == 0 else (150, 18, 28)))
        c.drawCircle(70, 141, 13, P((255, 255, 255)))
        text(c, 146, 143, "LIVE", 48, (255, 255, 255))
        K.rrect(c, W - 296, 104, 260, 74, 16, P((20, 16, 40), .85))
        text(c, W - 166, 143, "कॉमेडी न्यूज़", 44, YEL)
        # neeche headline
        lb, tx = ("LIVE", f"चुटकी, {self.st['spot']} से") if s["place"] != "studio" else ("आज की ख़बर", self.st["headline"])
        q = clamp((t - .3) / .3) if s["i"] == 0 else 1
        x0 = lerp(-W, 0, K.out3(q))
        lw = K.width(lb, 44) + 44
        c.drawRect(R(x0 + 30, 1626, lw, 64), P(RED))
        text(c, x0 + 30 + lw / 2, 1659, lb, 44, (255, 255, 255))
        c.drawRect(R(x0 + 30, 1690, W - 60, 96), P((252, 252, 255)))
        c.drawRect(R(x0 + 30, 1690, 14, 96), P(YEL))
        text(c, x0 + 66, 1739, tx, K.fit(tx, 62, 930), (24, 20, 44), "l")
        # chalti patti
        c.drawRect(R(0, 1812, W, 76), P(YEL))
        tw = K.width(self.tick, 46) + 260
        off = (t * 170) % tw
        for k in range(3):
            text(c, 330 + k * tw - off, 1851, self.tick, 46, (34, 22, 40), "l")
        c.drawRect(R(0, 1812, 230, 76), P(RED))
        text(c, 115, 1851, "बकवास", 46, (255, 255, 255))
        for t0, tx in self.brk:                                                           # laal patti
            u = t - t0
            if 0 <= u < 1.15:
                x = -W * (1 - K.out3(u / .2)) + (W * clamp((u - .95) / .2) ** 2 if u > .95 else 0)
                y = 1180
                c.drawRect(R(x, y, W, 210), P(RED))
                c.drawRect(R(x, y, W, 18), P(YEL))
                c.drawRect(R(x, y + 192, W, 18), P(YEL))
                text(c, x + W / 2, y + 108, tx, 130, (255, 255, 255), sw=8, sc=(110, 0, 14))


# ───────────── kahani: AI, warna haath ki likhi
def finish(raw, src, seed):
    """toon ki jaanch + news ki cheezein"""
    from news_bank import TICKER
    n = AI.normal(dict(raw, hook=["बकवास बुलेटिन", "खबर कम, बकवास ज़्यादा!"]))
    if KH not in n["cast"] or CH not in n["cast"]:
        raise ValueError("Khabrilal/Chutki gayab")
    n["cast"][KH].update(type="man", role="anchor")
    n["cast"][CH].update(type="woman", role="reporter")
    dev = lambda x, d, m: (lambda v: v if 3 <= len(v) <= m and any("\u0900" <= ch <= "\u097f" for ch in v) else d)(K.clean(x).strip())
    n["headline"] = dev(raw.get("headline"), "देश की सबसे बकवास ख़बर!", 34)
    n["spot"] = dev(raw.get("spot"), "मौक़े", 20)
    v = raw.get("voice") if isinstance(raw.get("voice"), dict) else {}
    for k, c in n["cast"].items():                                                        # gawah ki awaaz anchor se alag
        c["voice"] = v.get(k) if v.get(k) in E.VOICES else None
    for k, x in PV.assign(n["cast"]).items():                                              # umar/kaam dekhkar, sabki alag
        n["cast"][k]["voice"] = x
    n["ticker"] = random.Random(seed).sample(TICKER, 4)
    return dict(n, title=f"{n['title']} #shorts", hair=raw.get("hair") if isinstance(raw.get("hair"), dict) and src == "bank" else {}, news=True, toon=True, source=src, end_text=n["end"],
                description=f"{n['headline']} देखिए बकवास बुलेटिन, खबर कम, बकवास ज़्यादा!\n{n['end']} कमेंट करो!\n#shorts #comedy #funnynews #hindicomedy #desicomedy #bakwaasbulletin\n\nसब काल्पनिक, सिर्फ़ हँसी के लिए। Icons: OpenMoji (CC BY-SA 4.0)",
                news_items=[{"summary": n["en"], "headline": n["title"]}])


ANGLES = ["roz ki cheez (sabzi, bartan, phone, takiya) hadtal/interview par, apna dukhda sunaye", "ghar ki aam aadat ko desh ka sabse bada kaand bana do",
          "jaanwar/keeda/bhoot ka pehla interview, uska nazariya bilkul ulta", "mohalle ki chhoti ladai jo court, sarkar, antariksh tak pahunch jaaye",
          "bachche ne bade ko ulta sawaal/jawab de diya", "chor/thag khud pareshan ho jaaye", "shaadi/rishtedaar ka hungama", "office/school ka ajeeb niyam"]


def prompt(seed, old):
    r = random.Random(seed)
    ex = {k: v for k, v in r.choice(NEWS).items() if k != "voice"}
    base = AI.prompt(seed, [])
    dh = base[base.index("SIRF JSON do"):base.index("Udaharan (sirf")]
    return f"""Tum India ke sabse mazedaar comedy NEWS lekhak ho. "Bakwaas Bulletin" ke liye EK khabar ki poori kahani likho (Hindi, Devanagari, bolchaal), 45-55 second. Log hans-hanskar lot-pot ho jaayein.

KIRDAAR: "{KH}" (anchor, hamesha place "studio", bahut serious) aur "{CH}" (reporter, mauke par mic leke, over-excited). Dono zaroori. Saath mein 1-3 gawah.
IS BAAR KA ANDAAZ: {r.choice(ANGLES)}. Jagah: {', '.join(r.sample(list(AI.PLACE_HI), 5))}, aur studio.
YE HO CHUKI, milti-julti bhi nahi: {'; '.join([*old[-40:], *(b['title'] for b in NEWS)])}

HANSI KAISE AAYE
- Bilkul bekaar baat, bilkul serious andaaz. Har shot pichhle se ZYADA bewakoof: chhoti baat, phir badi, phir pagalpan.
- Gawah ka jawab hamesha ulta aur unexpected ho, mazaak line ke AAKHRI 2-3 shabdon mein.
- Beech ki koi baat ant mein wapas aaye. Aakhri shot mein {KH} khud usi musibat mein phanse.
- 11-12 shot. Har "say" 6-14 shabd (max 80 akshar). Kul 480-640 akshar. Ank shabdon mein. English shabd bhi Devanagari mein.
- Saaf-suthra: gaali, double-meaning, dharm, jaati, neta, asli insaan/brand, sharab nahi. Kisi ke shareer/rang ka mazaak nahi.

{dh}Saath mein do cheezein aur: "headline": "patti wali headline max 30 akshar", "spot": "mauke ki jagah max 16 akshar". Hook mat do.

Udaharan (hansi ka star dekho, copy mat karo):
{json.dumps(ex, ensure_ascii=False)}"""


def copied(title):
    """AI kabhi-kabhi udaharan wali kahani hi lauta deta hai"""
    w = lambda x: {v.replace("\u093c", "") for v in re.findall(r"[\u0900-\u097F]{3,}", unicodedata.normalize("NFD", x))}
    a = w(title)
    return any(len(a & w(b["title"])) >= .6 * min(len(a), len(w(b["title"]))) for b in NEWS) if a else False


def make(old, seed, want=2, floor=7.5):
    """old = news_jokes.json. AI ki sabse achhi (doosra AI number de), 7.5 se kam ho to haath ki likhi jo abhi tak nahi chali."""
    seen = [str(j.get("headline") or j.get("summary") or "") for j in old]
    try:
        bs = AI.brains()
    except Exception as e:  # noqa: BLE001
        print("   (AI list:", str(e)[:80], ")")
        bs = []
    got, tried, t0 = [], [], time.time()
    for k in range(want + 3):
        if len(got) >= want or not bs or time.time() - t0 > 480:
            break
        raw, who = AI.ask(prompt(seed * 31 + k, seen), sorted(bs, key=lambda b: tried.count(b[0])))      # nakal/galti ke baad bhi agli baari doosre AI ki
        if who is None:
            break
        tried.append(who)
        try:
            s = finish(raw, who, seed)
            if copied(s["title"]):
                raise ValueError(f"bank ki nakal: {s['title'][:50]}")
        except Exception as e:  # noqa: BLE001
            print(f"   ({who}: {str(e)[:100]})")
            continue
        sc, kami, by = AI.judge(s, [b for b in bs if b[0] != who])
        print(f"📰 {who}: {s['title']} — {sc}/10 ({by}: {kami[:90]})")
        got.append((sc, s, who))
    best = max(got, key=lambda g: g[0], default=(0, None, None))
    if best[0] >= floor:
        return best[1]
    print("↩️  haath ki likhi khabar")
    return bank(old, seed)


def bank(old, seed):
    last = {j.get("summary"): i for i, j in enumerate(old)}
    r = random.Random(seed)
    pool = r.sample(NEWS, len(NEWS))
    return finish(min(pool, key=lambda b: last.get(b["en"], -1)), "bank", seed)            # jo kabhi nahi chali, warna sabse purani


def render(story, mp4, seed=None, style=None):
    f = NewsFilm(story, seed or random.randrange(1, 10 ** 8), style)
    K.render(f, mp4)
    return f.dur


if __name__ == "__main__":
    sd = int(os.environ.get("TOON_SEED") or 1)
    s_ = finish(NEWS[int(sys.argv[1])], "bank", sd)
    if "--stills" in sys.argv:
        K.Film.mute = True
        TP.stills(NewsFilm(s_, sd, os.environ.get("TOON_STYLE")), sys.argv[-1], 2)
    else:
        print(s_["title"], round(render(s_, sys.argv[2], sd, os.environ.get("TOON_STYLE")), 1))
