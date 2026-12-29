"""3D jaanwaron ki kahani -> video. Kahaniyan teend_bank.py mein; 3D engine teend.py; models models3d/ (CC0).

    python stickman/teend_play.py 0 out.mp4 [--stills out.png] [--mute]
Kahani ka har "beat": who/say/emo, act {kaun: clip ya (clip, x, z)}, face {kaun: kaun|"cam"|degree}, at {kaun: (x, z, yaw[, y])} (seedha wahan),
hold {kaun: prop|None|("list ka naam", size)}, cam ("wide" | "two" | "close:kaun" | "low:kaun" | "on:kaun,kaun"), mark {kaun: "!"|"?"|"dil"|"zzz"}, sfx, wait, set {jagah ki cheez: 0..1}.
Scene mein "cheezein": LIST.csv ki koi bhi cheez (dhoondhna aur likhna: teend_list.py). Khaali jagah: "maidan" (ghaas), "gali" (kachchi zameen).
"""
import math
import sys
from functools import lru_cache

import numpy as np
import skia

import engine as E
import fmtkit as K
import teend as D
import teend_insaan as IN
import teend_list as L3
import teend_putla as PT
from fmtkit import FPS, H, SR, W, back, clamp, lerp, smooth

ROLE = {   # naam: model, bada-chhota, awaaz, caption ka rang
    "billi": dict(m="jaanwar/animal_cat", s=1.0, voice="kid_f|Champa", hi=(255, 206, 70)),
    "lomdi": dict(m="jaanwar/animal_fox", s=1.08, voice="f|Neha", hi=(255, 146, 72)),
    "ullu": dict(m="jaanwar/animal_owl", s=1.0, voice="old_m|Yash", hi=(150, 214, 255)),
}
ROLE.update({k: dict(v, s=v["h"] / .75, putla=True) for k, v in PT.PUTLE.items()})      # LIST ke cartoon jo bolte hain: kisan, chhotu, munni, chacha, chachi, dadaji, daroga, chor, gaay, kutta, sher, haathi, panda
ROLE.update({k: dict(v, s=v["h"] / .75, putla=True, insaan=True) for k, v in IN.INSAAN.items()})        # asli insaan: havaldar, raju, vicky, mistri, sahab, babu, bhaiya, doctor, guard, madam, didi, mummy, nurse, bittu
ONCE = {"jump", "hit", "death", "attack", "call"} | IN.ONCE                  # ek hi baar chalne wale clip
MOVE = {"walk": .62, "run": 1.7, "fly": 1.3}                       # raftaar (unit/s)
CLIP_SFX = {"jump": "boing", "hit": "vineboom", "death": "thud"}


def M(name, **k):
    return dict(m=D.model(name), key=name, M=D.place(**k))


def B(w, h, d, col, **k):
    return dict(m=D.box(w, h, d, col), key=("box", w, h, d, col), M=D.place(**k))


# ───────────── jagah: (seed, t, state) -> cheezein
@lru_cache(maxsize=4)
def _city(seed):
    r = np.random.default_rng(seed)
    S = 2.3
    it = [B(70, .1, 40, (126, 178, 96), y=-.13, z=-8), B(60, .14, 5.4, (176, 160, 146), y=-.14, z=1.3), B(60, .1, 2.2, (170, 158, 146), y=-.02, z=-6.6)]
    for i in range(-5, 6):
        it.append(M("sheher/road_straight_crossing" if i == 0 else "sheher/road_straight", x=i * 2 * S * .95, y=-.17, z=-3.6, yaw=90, s=S * .95))
    names = list("ABCDEFGH")
    r.shuffle(names)
    for i in range(-4, 5):
        it.append(M(f"sheher/building_{names[i % 8]}", x=i * 2 * S * .98, y=.02, z=-10.0, s=S))
    for x, z, y in ((-1.9, -1.05, 0), (2.3, -1.05, 180)):
        it.append(M("sheher/streetlight", x=x, z=z, yaw=y + 90, s=2.2))
    it += [M("sheher/firehydrant", x=1.55, z=-.95, s=2.0), M("sheher/bench", x=-.95, z=-1.05, s=2.6), M("sheher/bush", x=-2.9, z=-.9, s=2.4), M("sheher/bush", x=3.2, z=-.95, s=2.8),
           M("sheher/trash_A", x=-1.55, z=-.95, s=2.2), M("sheher/trafficlight_A", x=2.95, z=-1.2, yaw=90, s=2.2)]
    for x in (-7.5, -4.2, 4.6, 8):
        it.append(M("sheher/bush", x=x, z=-6.2, s=3.4))
    return it


def sheher(seed, t, st):
    it = list(_city(seed))
    for k, (nm, sp, z, off) in enumerate((("taxi", 3.0, -2.75, 3), ("hatchback", -2.6, -4.5, 9), ("police", 2.4, -2.75, 17), ("sedan", -3.1, -4.5, 20))):
        x = (off + t * sp) % 26 - 13
        it.append(M(f"sheher/car_{nm}", x=x, y=.06, z=z, yaw=90 if sp > 0 else -90, s=1.75))
    return it, (), dict(center=(0, 0, -2.2), reach=8.5)


R = .62                                                            # rasoi ki cheezein kitni badi


@lru_cache(maxsize=2)
def _kitchen(_):
    it = [M("restaurant/floor_kitchen", x=i * 4 * R, y=-.5 * R, z=j * 4 * R + .6, s=R) for i in range(-2, 3) for j in range(-1, 4)]
    wl = ["wall", "wall", "wall_window_closed", "wall", "wall"]
    it += [M(f"restaurant/{n}", x=(i - 2) * 4 * R, z=-2.0, s=R) for i, n in enumerate(wl)]
    it += [B(14, 1.6, .2, (176, 112, 84), y=4 * R - .16, z=-1.86)]
    for i, n in ((-2.35, "kitchencounter_straight_A_decorated"), (-1.11, "stove_multi_decorated"), (.13, "kitchencounter_sink"), (2.9, "kitchencounter_straight_B"), (4.14, "kitchencounter_straight_A")):
        it.append(M(f"restaurant/{n}", x=i, z=-1.2, s=R))
    it += [M("restaurant/extractorhood", x=-1.11, y=1.55, z=-1.35, s=R), M("restaurant/jar_A_medium", x=.55, y=R, z=-1.5, s=R), M("restaurant/papertowel", x=2.75, y=R, z=-1.3, s=R),
           M("restaurant/crate_tomatoes", x=-2.6, z=.15, s=R * .8, yaw=20), M("restaurant/crate_lettuce", x=2.75, z=-.1, s=R * .8, yaw=-15)]
    it += [M("restaurant/shelf_papertowel_decorated", x=.2, y=1.3, z=-1.72, s=R)]
    return it


FR = (1.42, -1.2)


def rasoi(seed, t, st):
    it = list(_kitchen(0))
    o = st.get("fridge", 0.0)
    base = D.place(x=FR[0], z=FR[1], s=R)
    it.append(dict(m=D.part("restaurant/fridge_A", "")[0], key="fr0", M=base))
    for nm, dg in (("door_bottom", 108), ("door_top", 122)):
        pr, pv = D.part("restaurant/fridge_A", nm)
        it.append(dict(m=pr, key="fr" + nm, M=base @ D.place(*pv, yaw=dg * o) @ D.place(*(-pv))))
    full = st.get("khana", 1.0)
    lamps = ()
    if o > .02:
        if full > .5:
            for nm, x, y, s in (("food_ingredient_cheese", -.32, .62, .8), ("food_burger", .32, .62, .62), ("food_ingredient_ham", -.3, 1.32, .55), ("food_ingredient_tomato", .35, 1.32, .6),
                                ("jar_C_small", -.35, 1.9, .8), ("food_ingredient_carrot", .3, 1.9, .7)):
                it.append(dict(m=D.model("restaurant/" + nm), key=nm, M=base @ D.place(x=x, y=y, z=.25, s=s)))
        else:
            it.append(dict(m=D.model("restaurant/food_ingredient_lettuce_slice"), key="patta", M=base @ D.place(x=0, y=.64, z=.3, s=.8)))
        lamps = (((FR[0], 1.0, FR[1] + .75), .55, tuple(np.array((1.7, 1.35, .8)) * smooth(o))),)
    return it, lamps, dict(center=(0, .4, 0), reach=4.6)


@lru_cache(maxsize=2)
def _home(_):
    s = .62
    it = [B(14, .1, 9, (196, 146, 102), y=-.1, z=.6), B(14, 3.6, .2, (246, 214, 170), z=-2.0), B(14, .16, .24, (255, 246, 232), z=-1.98)]
    it += [M("furniture/couch_pillows", x=0, z=-1.25, s=s), M("furniture/rug_rectangle_stripes_A", x=0, y=.005, z=.35, s=s * 1.1), M("furniture/lamp_standing", x=1.65, z=-1.35, s=s),
           M("furniture/cabinet_medium_decorated", x=-2.0, z=-1.4, s=s), M("furniture/pictureframe_large_A", x=-.55, y=1.7, z=-1.88, s=s), M("furniture/pictureframe_medium", x=.6, y=1.75, z=-1.88, s=s),
           M("furniture/cactus_medium_A", x=2.45, z=-1.2, s=s), M("furniture/armchair_pillows", x=2.6, z=.1, yaw=-60, s=s), M("furniture/shelf_B_large_decorated", x=3.6, y=1.3, z=-1.8, s=s)]
    return it


def ghar(seed, t, st):
    return list(_home(0)), (), dict(center=(0, .4, 0), reach=4.6)


@lru_cache(maxsize=2)
def _snow(_):
    it = [B(80, .1, 60, (236, 242, 252), y=-.1, z=-10), M("sardi/prop_igloo", x=-1.9, z=-3.6, yaw=25, s=.8), M("sardi/prop_snowman_classic", x=1.7, z=-1.5, yaw=-20, s=.8),
          M("sardi/prop_lantern_post", x=.75, z=-2.2, s=.8), M("sardi/prop_sled", x=-1.6, z=-.7, yaw=60, s=.7)]
    r = np.random.default_rng(4)
    for i in range(26):
        it.append(M("sardi/prop_pine_snow_small", x=float(r.uniform(-11, 11)), z=float(-6 - r.uniform(0, 9)), yaw=float(r.uniform(0, 360)), s=float(r.uniform(1.0, 2.2))))
    return it


def barf(seed, t, st):
    return list(_snow(0)), (), dict(center=(0, 0, -1.5), reach=6.5)


def _khula(col):
    it = [B(90, .1, 70, col, y=-.1, z=-14)]
    return lambda seed, t, st: (list(it), (), dict(center=(0, 0, -1.5), reach=7.5))


PLACES = {"sheher": sheher, "rasoi": rasoi, "ghar": ghar, "barf": barf, "maidan": _khula((104, 156, 74)), "gali": _khula((158, 112, 70))}
HOLD = {"burger": ("restaurant/food_burger", .23), "cheese": ("restaurant/food_ingredient_cheese", .26), "gajar": ("restaurant/food_ingredient_carrot", .3), "salad": ("restaurant/food_ingredient_lettuce", .26),
        "tamatar": ("restaurant/food_ingredient_tomato", .28)}


# ───────────── film
class Film3D(K.Film):
    def __init__(self, story, seed=1, mute=False):
        super().__init__(seed)
        self.mute, self.st = mute, story
        self.who = story["cast"]
        if len({ROLE[w]["voice"] for w in self.who}) < len(self.who):
            raise ValueError(f"do kirdaar ki ek hi awaaz: {[(w, ROLE[w]['voice']) for w in self.who]}")
        self.seg = {w: [] for w in self.who}                        # (t0, t1, clip, p0, p1, yaw, y)
        self.pos = {w: (0.0, 0.0, 0.0, 0.0) for w in self.who}      # x, z, yaw, y
        self.bol = []                                               # (t0, t1, kaun, bhaav)
        self.shots, self.scene, self.holds, self.marks, self.state, self.lines = [], [], [], [], [], []
        self.L = []
        t = 0.0
        for sc in story["scenes"]:
            self.scene.append((t, sc["place"], sc.get("light", "din"), [L3.rakho(**c) for c in sc.get("cheezein", [])]))
            on = sc["on"]
            for w in self.who:
                if w in on:
                    p = tuple(on[w]) + (0.0,) * (4 - len(on[w]))
                    self.pos[w] = p
                    self._add(w, t, "idle", p, cut=True)
                else:
                    self.pos[w] = None
                    self.seg[w].append((t, t, None, None, None, 0, 0))
            for w in self.who:
                self.holds.append((t, w, (sc.get("hold") or {}).get(w)))
            for k, v in (sc.get("set") or {}).items():
                self.state.append((t, k, v, True))
            if t > 0:
                self.hit(t - .12, "whoosh", .5)
            for b in sc["beats"]:
                t = self._beat(t, b)
        self.dur = t + story.get("tail", .5)
        self._env()

    def _add(self, w, t, clip, p, q=None, dur=0.0, cut=False):
        q = q or p
        self.seg[w].append((t, t + dur, clip, p[:2], q[:2], q[2], (p[3], q[3]), cut))

    def _yaw(self, w, f):
        x, z, yaw, y = self.pos[w]
        if f == "cam":
            return 0.0
        if isinstance(f, (int, float)):
            return float(f)
        o = self.pos[f]
        d = math.degrees(math.atan2(o[0] - x, o[1] - z))
        return clamp(d, -62, 62)                                    # chehra camera se poora na chhupe

    def _beat(self, t, b):
        if b.get("cam"):
            self.shots.append((t, b["cam"]))
        for k, v in (b.get("set") or {}).items():
            self.state.append((t + b.get("set_at", 0), k, v, False))
        for w, p in (b.get("at") or {}).items():
            self.pos[w] = tuple(p) + (0.0,) * (4 - len(p))
            self._add(w, t, "idle", self.pos[w], cut=True)
        end = t
        for w, a in (b.get("act") or {}).items():
            clip, *to = a if isinstance(a, (tuple, list)) else (a,)
            if ROLE[w].get("insaan") and clip not in IN.KLIP:
                raise KeyError(f"{w}: {clip!r} nahi aata. Aata hai: {sorted(IN.KLIP)}")
            p = self.pos[w]
            if to:
                y1 = to[2] if len(to) > 2 else p[3]
                d = math.hypot(to[0] - p[0], to[1] - p[1])
                tm = max(.35, d / (IN.raftaar(w, clip) if ROLE[w].get("insaan") and clip in IN.CHAAL else MOVE.get(clip, .8)))
                yaw = math.degrees(math.atan2(to[0] - p[0], to[1] - p[1])) if d > .02 else p[2]
                q = (to[0], to[1], yaw, y1)
                self._add(w, t, clip, p, q, tm)
                self.pos[w] = q
                self._add(w, t + tm, "idle", q)
                end = max(end, t + tm)
                self.hit(t + .05, "whoosh" if clip == "fly" else "step" if clip == "run" else "tiptoe", .5)
            else:
                self._add(w, t, clip, p)
                if clip in ONCE and clip != "death":                   # behosh = pada rahe
                    tm = IN.dur(w, clip) if ROLE[w].get("insaan") else PT.DUR[clip] if ROLE[w].get("putla") else D.model(ROLE[w]["m"]).clips[clip][0]
                    self._add(w, t + tm - .1, IN.BAAD.get(clip, "idle"), p)
                if clip in CLIP_SFX:
                    self.hit(t + .02, CLIP_SFX[clip], .6)
        for w, f in (b.get("face") or {}).items():
            p = self.pos[w]
            self.pos[w] = q = (p[0], p[1], self._yaw(w, f), p[3])
            last = self.seg[w][-1]
            self._add(w, max(t, last[0] + .01), last[2] or "idle", q)
        for w, h in (b.get("hold") or {}).items():
            self.holds.append((t, w, h))
        for w, m in (b.get("mark") or {}).items():
            self.marks.append((t + b.get("mark_at", 0), w, m))
        for s in ([b["sfx"]] if isinstance(b.get("sfx"), str) else b.get("sfx") or []):
            n, at, g = (s, 0, .7) if isinstance(s, str) else (tuple(s) + (.7,))[:3]
            self.hit(t + at, n, g)
        if b.get("say"):
            w = b["who"]
            self.voice_key = ROLE[w]["voice"]
            s0 = t + b.get("pre", .08)
            e = self.say(s0, b["say"], b.get("emo", "funny"))
            self.lines.append((s0, e, w))
            self.bol.append((s0, e, w, b.get("emo", "funny")))
            self.L.append(f"{w}: {b['say']}")
            end = max(end, e) if b.get("sync") else e
        return max(end, t) + b.get("wait", .14)

    def _env(self):
        """har kirdaar ki awaaz ki leher -> munh kitna khule"""
        n = int(self.dur * FPS) + 2
        self.amp, self.haath = {w: np.zeros(n) for w in self.who}, {}
        self.hont = {w: np.zeros((n, 15)) for w in self.who if ROLE[w].get("insaan")}
        for (t, wav), (_, _, w), (_, _, line) in zip(self.voice, self.lines, self.caps):
            hop = SR // FPS
            if self.mute:
                e = np.abs(np.sin(np.arange(max(1, len(wav) // hop)) * .9))
            else:
                e = np.array([np.sqrt((wav[i:i + hop] ** 2).mean()) for i in range(0, len(wav), hop)])
                e = e / max(1e-6, np.percentile(e, 92))
            i = int(t * FPS)
            e = np.clip((e - .12) * 1.25, 0, 1)[:max(0, n - i)]
            self.amp[w][i:i + len(e)] = e
            if w in self.hont:
                self.hont[w][i:i + len(e)] = IN.hont(line, e)
        for w in self.amp:
            self.amp[w] = np.convolve(self.amp[w], [.2, .6, .2], "same")

    # kirdaar abhi kahan, kis haal mein
    def where(self, w, t):
        S = self.seg[w]
        k = max((i for i, s in enumerate(S) if s[0] <= t), key=lambda i: (S[i][0], i))
        t0, t1, clip, p, q, yaw, ys, *cut = S[k]
        if clip is None:
            return None
        u = clamp((t - t0) / (t1 - t0)) if t1 > t0 else 1.0
        x, z = lerp(p[0], q[0], u), lerp(p[1], q[1], u)
        y = lerp(ys[0], ys[1], smooth(u))
        pc, pu, py = None, 0.0, yaw
        if k and not (cut and cut[0]) and S[k - 1][2]:
            a = S[k - 1]
            pc = a if t - t0 < .2 else None
            pu = 1 - smooth((t - t0) / .2)
            d = (a[5] - yaw + 180) % 360 - 180
            py = yaw + d * (1 - smooth((t - t0) / .28))
        # jis clip mein hai wo kab shuru hua (sirf muh ghuma ho to clip dobara shuru na ho)
        c0 = t0
        for j in range(k - 1, -1, -1):
            if S[j][2] != clip or clip in ONCE:
                break
            c0 = S[j][0]
        return dict(x=x, y=y, z=z, yaw=py, clip=clip, ct=t - c0, prev=pc, pu=pu if pc is not None and pc[2] != clip else 0)

    def actor(self, w, t):
        a = self.where(w, t)
        if a is None:
            return None
        ro = ROLE[w]
        i = int(t * FPS)
        amp = float(self.amp[w][min(i, len(self.amp[w]) - 1)])
        if ro.get("putla"):
            sq = 1.0
            for t0, x, k in self.marks:
                if x == w and k == "!" and 0 <= t - t0 < .4:
                    sq *= 1 + .16 * math.sin((t - t0) / .4 * math.pi * 2) * (1 - (t - t0) / .4)
            if ro.get("insaan"):
                ch = [t - t0 for t0, x, k in self.marks if x == w and k == "!" and t >= t0] + [a["ct"]] * (a["clip"] in ("hit", "jump"))
                it, sir, self.haath[w] = IN.cheezein(w, a, t, self.hont[w][min(i, len(self.hont[w]) - 1)], self.bol, min(ch or [99.0]))
                return it, a, sir
            it, sir = PT.cheezein(w, a["x"], a["y"], a["z"], a["yaw"], a["clip"], a["ct"], t, amp, any(s <= t < e and x == w for s, e, x in self.lines), sq)
            return it, a, sir
        m = D.model(ro["m"])
        s0 = m.sample(a["clip"], a["ct"], a["clip"] not in ONCE)
        s1 = m.sample(a["prev"][2], t - a["prev"][0], a["prev"][2] not in ONCE) if a["pu"] > 0 else None
        ph = sum(map(ord, w))
        bl = (t * 1.0 + ph * .37) % 3.1                              # palak
        lid = 1.0 if a["clip"] in ("sleep", "death") else max(0.0, 1 - abs(bl - .09) / .09) if bl < .18 else 0.0
        shut = m.clips["sleep"][1]
        ov = {}
        if a["clip"] not in ("sleep", "death", "eat"):
            jaw, lids, head = m.idx["Jaw"], m.idx["Lids"], m.idx["Head"]
            ov[jaw] = lambda v, G: [v[0], D.turn((math.cos(math.radians(0)), 0, 0), 24 * amp, v[1], G), v[2]]
            tl = next(c[3][0] for c in shut if c[0] == lids and c[1] == "translation")
            ov[lids] = lambda v, G: [v[0] + (tl - v[0]) * lid, v[1], v[2]]
            talk = any(s <= t < e and x == w for s, e, x in self.lines)
            nod = (math.sin(t * 7.3 + ph) * 3.2 * (.35 + amp) if talk else 0) - 5 * amp
            sway = math.sin(t * 2.6 + ph) * 5 if talk else math.sin(t * .9 + ph) * 2
            ov[head] = lambda v, G: [v[0], D.turn((0, 0, 1), sway, D.turn((1, 0, 0), nod, v[1], G), G), v[2]]
        g = m.pose(s0, s1, a["pu"], ov)
        sq = 1 + .035 * amp
        for t0, x, k in self.marks:                                  # chaunkna: khinchna-dabna
            if x == w and k == "!" and 0 <= t - t0 < .4:
                sq *= 1 + .22 * math.sin((t - t0) / .4 * math.pi * 2) * (1 - (t - t0) / .4)
        s = ro["s"]
        Mx = D.place(a["x"], a["y"], a["z"], a["yaw"], (s / math.sqrt(sq), s * sq, s / math.sqrt(sq)))
        return dict(m=m, key=ro["m"], M=Mx, bones=m.bones(g)), a, g

    def held(self, w, t):
        h = None
        for t0, x, k in self.holds:
            if x == w and t0 <= t:
                h = k
        return h

    def states(self, t):
        v = {}
        for t0, k, x, now in self.state:
            if t0 <= t:
                v[k] = float(x) if now else lerp(v.get(k, 0.0), x, smooth((t - t0) / .45))
        return v

    def cam(self, t, act):
        k = max((i for i, s in enumerate(self.shots) if s[0] <= t), default=0)
        t0, spec = self.shots[k]
        t1 = self.shots[k + 1][0] if k + 1 < len(self.shots) else self.dur
        kind, _, tg = spec.partition(":")
        # shot ke bich nishaana na hile: jis time shot shuru hua tab ki jagah (chalte kirdaar ka peecha: "with")
        ref = t if kind == "with" else min(t1 - .02, t0 + .02)
        who = tg.split(",") if tg else list(self.who)
        if kind != "with":                                           # koi daudta hua aa raha hai: wahan dekho jahan rukega
            ref = max([ref] + [s[1] - .01 for w in who for s in self.seg[w] if s[1] > s[0] and t0 - .05 <= s[0] <= t0 + .3])
        P = []
        for w in who:
            a = self.where(w, ref)
            if a:
                P.append((a["x"], a["y"], a["z"], ROLE[w]["s"], a["yaw"]))
        P = np.array(P or [(0, 0, 0, 1, 0)], float)
        big = max([1.0] + [ROLE[w]["s"] for w in who if ROLE[w].get("putla") and self.where(w, ref)])       # billi se kitna uncha
        c = np.array([(P[:, 0].min() + P[:, 0].max()) / 2, P[:, 1].mean() + .33 * (1 + (big - 1) * 1.15), P[:, 2].mean()])
        hw = (P[:, 0].max() - P[:, 0].min()) / 2
        fov = 30
        th = math.tan(math.radians(fov / 2))
        pad, el, az = {"close": (.36, .10, .16), "low": (.36, -.10, .0), "wide": (.40, .10, 0), "two": (.33, .09, .05), "on": (.34, .10, 0), "with": (.5, .16, .1), "top": (.7, .75, 0)}[kind]
        pad *= 1 + (big - 1) * (.55 if kind in ("close", "low") else .8)
        if kind in ("close", "low") and big > 1:
            x = next(w for w in who if ROLE[w].get("putla") and self.where(w, ref))          # muh caption ke upar rahe
            c[1] = P[:, 1].mean() + (ROLE[x]["h"] * .9 if ROLE[x].get("insaan") else PT.PUTLE[x]["muh"][1] * PT.PUTLE[x]["h"] + .13)
        ins = [ROLE[w]["h"] for w in who if ROLE[w].get("insaan") and self.where(w, ref)]
        if ins and len(ins) == len(P):                                # asli insaan: sir chhota hota hai, camera paas
            hh = max(ins)
            pad, up = {"close": (.21, .84), "low": (.24, .80), "two": (.20, .66)}.get(kind, (.27, .52))
            c[1] = P[:, 1].mean() + hh * up
        d = (hw + pad) / (th * W / H)
        if P[:, 1].max() - P[:, 1].min() > .3:                        # koi upar (fridge par) baitha hai
            d = max(d, (P[:, 1].max() - P[:, 1].min() + 1.0) / th / 1.15)
            c[1] -= .34
        if kind == "close":
            az *= 1 if P[0, 4] >= 0 else -1
            c[1] += .06
        age = t - t0
        d *= 1 - .055 * smooth(clamp(age / 3.5))
        for tm, x, m in self.marks:
            if m == "!" and 0 <= t - tm < .5 and tm >= t0:
                d *= 1 - .10 * math.sin(clamp((t - tm) / .5) * math.pi)
        a = az + .010 * math.sin(t * .8)
        eye = c + d * np.array([math.sin(a) * math.cos(el), math.sin(el), math.cos(a) * math.cos(el)])
        eye[1] = max(.07, eye[1])
        at = c - np.array([0, d * th * (.10 if kind in ("close", "low") else -.02), 0])                       # niche caption ki jagah
        sh = sum(math.exp(-(t - x) * 9) * (t >= x) for x, n, _ in self.sfx if n in ("thud", "vineboom") and x > t - 1)
        at = at + np.array([math.sin(t * 71), math.cos(t * 83), 0]) * .012 * sh
        return eye, at, fov

    def draw(self, c, t):
        if not hasattr(self, "stage"):
            self.stage = D.Stage(W, H)
        _, pl, li, extra = max((s for s in self.scene if s[0] <= t), key=lambda s: s[0])
        it, lamps, kw = PLACES[pl](self.seed, t, self.states(t))
        it += extra
        heads = {}
        for w in self.who:
            r = self.actor(w, t)
            if not r:
                continue
            o, a, g = r
            if ROLE[w].get("putla"):
                it += o
                heads[w] = g
            else:
                it.append(o)
                heads[w] = (o["M"] @ g[o["m"].idx["Head"]])[:3, 3]
            h = self.held(w, t)
            if h:
                nm, s = HOLD[h] if isinstance(h, str) else h
                f = np.array([math.sin(math.radians(a["yaw"])), 0, math.cos(math.radians(a["yaw"]))])
                side = np.array([f[2], 0, -f[0]])
                p = np.array([a["x"], a["y"], a["z"]]) + f * .36 + side * .16
                if ROLE[w].get("putla"):                             # haath ke paas
                    p = p - f * .10 + side * .06 + np.array([0, ROLE[w]["h"] * .30, 0])
                if ROLE[w].get("insaan"):                            # sach mein haath mein
                    p = self.haath[w] - np.array([0, s * .45, 0])
                it.append(dict(m=D.model(nm), key=nm, M=D.place(p[0], p[1] + .0, p[2], a["yaw"] - 90, s)) if isinstance(h, str) else L3.rakho(nm, p[0], p[2], p[1], a["yaw"], bada=s))
        eye, at, fov = self.cam(t, heads)
        im = self.stage.frame(it, eye, at, fov, li, lamps=lamps, **kw)
        c.drawImage(skia.Image.fromarray(np.ascontiguousarray(im), colorType=skia.kRGBA_8888_ColorType, copy=False), 0, 0)
        VP = D.persp(fov, W / H) @ D.look(eye, at)
        for t0, w, k in self.marks:
            if 0 <= t - t0 < (1.0 if k != "zzz" else 2.4) and w in heads:
                q = VP @ np.append(heads[w] + (0, .42 * ROLE[w]["s"] if not ROLE[w].get("putla") else .30, 0), 1)
                self._mark(c, W * (q[0] / q[3] * .5 + .5), H * (.5 - q[1] / q[3] * .5), k, t - t0, H / (q[3] * 2 * math.tan(math.radians(fov / 2))))
        self._over(c, t)
        for (t0, t1, line), (_, _, w) in zip(self.caps, self.lines):
            if t0 <= t < t1 + .12:
                K.captions(c, [(t0, t1, line)], t, y=1440, size=76, hi=ROLE[w]["hi"])

    def _mark(self, c, x, y, k, age, px):
        s = back(min(1, age / .2)) * px * .30
        a = clamp((1.0 if k != "zzz" else 2.4) - age, 0, .2) / .2
        if k == "zzz":
            for i in range(3):
                u = (age * .7 + i / 3) % 1
                K.text(c, x + px * (.10 + .22 * u), y - px * (.05 + .40 * u), "Z", px * (.10 + .10 * u), (255, 255, 255), a=a * (1 - u) * min(1, u * 5), sw=6, sc=(50, 60, 110))
            return
        if k == "dil":
            p = skia.Path()
            r = s * .5
            p.moveTo(x, y + r)
            p.cubicTo(x - 2 * r, y - r * .2, x - r, y - 1.5 * r, x, y - r * .5)
            p.cubicTo(x + r, y - 1.5 * r, x + 2 * r, y - r * .2, x, y + r)
            c.drawPath(p, K.stroke((255, 255, 255), 14, a))
            c.drawPath(p, K.fill((255, 72, 104), a))
            return
        K.text(c, x, y, k, max(8, s * 1.25), (255, 214, 40) if k == "!" else (120, 214, 255), a=a, sw=12, sc=(20, 20, 30), rot=math.sin(age * 20) * 5 * max(0, 1 - age * 2))

    def _over(self, c, t):
        for t0, *_ in self.scene[1:]:                                 # jagah badalna: gol darwaza band-khul
            u = (t - t0) / .28
            if -1 < u < 1:
                p = skia.Path()
                p.addRect(skia.Rect.MakeWH(W, H))
                p.addCircle(W / 2, H * .45, max(1, 1250 * abs(u) ** 1.4))
                p.setFillType(skia.PathFillType.kEvenOdd)
                c.drawPath(p, K.fill((18, 14, 26)))


def main():
    import teend_bank
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    film = Film3D(teend_bank.BANK[int(a[0])], int(a[0]) + 1, "--mute" in sys.argv)
    print(f"{film.dur:.1f}s  {E.TTS_USED}")
    if "--stills" in sys.argv:
        n = 20
        K.stills(film, [film.dur * (i + .5) / n for i in range(n)], a[1])
    else:
        K.render(film, a[1])


if __name__ == "__main__":
    main()
