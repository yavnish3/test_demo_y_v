"""simkit — tested "Lego" engine for satisfying simulation Shorts.

AI ab poora code nahi likhta; wo sirf ek RECIPE chunta hai (rule + arena + objects + rang + hook), aur ye engine
use chalata hai. Har rule ki pacing apne aap ~16-22s pe finale laati hai, sab cheezein arena ke andar rehti hain.

    import simkit as K
    RECIPE = {...}
    TITLE = RECIPE["hook"]
    setup, step, draw, done, progress = K.make(RECIPE)
"""
import math

import numpy as np
from PIL import Image, ImageDraw

import simlib as L

W, H = 1080, 1920
CX, CY = 540.0, 1010.0

MODES = {
    "duplicate": "every wall hit spawns one more ball, until the arena is packed -> BLAST",
    "grow": "one ball grows on every wall hit until it fills the arena -> BLAST",
    "escape": "balls escape through a rotating gap in the ring; every escape spawns 2 more inside",
    "race": "2-4 colour balls race; every wall hit = +1 point (lines drawn between hits); first to the target WINS",
    "convert": "two colour teams; when balls touch, one converts the other; one colour takes over",
    "fill": "balls pour in from the top and pile up until the container overflows -> BLAST",
    "shrink": "the arena shrinks a little on every wall hit until it is tiny -> BLAST",
    "merge": "many small bubbles merge on contact into bigger ones until only ONE giant remains",
    "rings": "a ball is trapped inside 5-10 nested rotating rings with gaps; each ring it escapes SHATTERS",
    "battle": "2-4 colour balls with HP bars fight; every clash deals damage; the last ball alive WINS",
    "split": "one big ball splits into two smaller balls on every wall hit until there are dozens -> BLAST",
    "blackhole": "a black hole in the middle swallows the falling balls and grows with every ball it eats",
    "paint": "bouncing balls paint the floor of the arena with colour until it is fully covered -> BLAST",
}
SHAPES = {"circle": 0, "triangle": 3, "square": 4, "pentagon": 5, "hexagon": 6, "octagon": 8}
OBJECTS = ["ball", "marble", "coin", "jelly", "square", "star", "ring", "face"]
BACKGROUNDS = ["gradient", "stars", "grid", "dots"]
PALETTES = {
    "neon": dict(bg=((6, 4, 20), (24, 8, 40)), accent=(0, 240, 255), light=(255, 120, 230),
                 cols=[(0, 240, 255), (255, 60, 200), (170, 90, 255), (60, 255, 170), (255, 230, 80)]),
    "candy": dict(bg=((40, 18, 48), (70, 30, 70)), accent=(255, 150, 200), light=(255, 230, 245),
                  cols=[(255, 140, 190), (140, 220, 255), (255, 230, 140), (190, 160, 255), (150, 255, 200)]),
    "fire": dict(bg=((14, 4, 2), (40, 10, 4)), accent=(255, 120, 30), light=(255, 220, 120),
                 cols=[(255, 70, 30), (255, 150, 30), (255, 220, 60), (255, 100, 80), (255, 190, 120)]),
    "ocean": dict(bg=((2, 10, 28), (4, 30, 60)), accent=(60, 200, 255), light=(200, 245, 255),
                  cols=[(40, 160, 255), (80, 230, 255), (220, 250, 255), (60, 120, 255), (120, 255, 230)]),
    "rainbow": dict(bg=((16, 6, 30), (36, 10, 60)), accent=(255, 255, 255), light=(255, 240, 160),
                    cols=[(255, 70, 80), (255, 160, 40), (255, 235, 60), (70, 230, 120), (60, 150, 255), (180, 100, 255)]),
    "gold": dict(bg=((6, 5, 2), (26, 20, 8)), accent=(255, 205, 80), light=(255, 240, 190),
                 cols=[(255, 205, 80), (255, 180, 40), (255, 235, 150), (230, 160, 60), (255, 255, 220)]),
    "lime": dict(bg=((2, 12, 20), (6, 26, 44)), accent=(170, 255, 60), light=(120, 200, 255),
                 cols=[(170, 255, 60), (60, 160, 255), (120, 255, 200), (230, 255, 120), (90, 220, 255)]),
    "mono": dict(bg=((0, 0, 0), (14, 14, 22)), accent=(255, 255, 255), light=(190, 210, 255),
                 cols=[(255, 255, 255), (200, 215, 255), (160, 180, 230), (235, 235, 255)]),
    "sunset": dict(bg=((24, 6, 30), (60, 14, 40)), accent=(255, 130, 90), light=(255, 210, 160),
                   cols=[(255, 110, 90), (255, 170, 80), (230, 90, 170), (160, 90, 230), (255, 220, 140)]),
    "matrix": dict(bg=((0, 6, 2), (0, 20, 8)), accent=(60, 255, 120), light=(180, 255, 200),
                   cols=[(60, 255, 120), (30, 200, 90), (160, 255, 180), (100, 255, 60), (220, 255, 230)]),
}
TEAMS = [("RED", (255, 70, 80)), ("BLUE", (60, 140, 255)), ("GREEN", (70, 230, 120)), ("YELLOW", (255, 220, 60)),
         ("PURPLE", (180, 100, 255)), ("ORANGE", (255, 150, 40)), ("PINK", (255, 100, 200)), ("CYAN", (60, 230, 240))]
HOOKS = {
    "duplicate": ["Every bounce adds one more ball", "1 ball... every hit makes another", "How many until it breaks?"],
    "grow": ["This ball grows every time it bounces", "It gets bigger with every hit...", "Can it fill the whole box?"],
    "escape": ["Every escape spawns 2 more balls", "Can they all escape?", "1 ball escapes = 2 more appear"],
    "race": ["Which color wins? Pick one now!", "First to {n} hits wins. Pick a color!", "Comment your color before the end!"],
    "convert": ["{a} vs {b}: who takes over?", "Touch = convert. Which color wins?", "Pick a side: {a} or {b}?"],
    "fill": ["Will it overflow?", "How many balls fit in here?", "Watch it fill up..."],
    "shrink": ["The box shrinks with every bounce", "Every hit makes it smaller...", "How small can it get?"],
    "merge": ["They merge until only ONE is left", "Bubbles merge into one giant", "Watch them become one..."],
    "rings": ["Can it escape all {n} rings?", "Ring by ring... can it break out?", "{n} rings. One ball. Can it escape?"],
    "battle": ["{a} vs {b}: who survives?", "Last ball standing wins. Pick one!", "Which ball wins the fight?"],
    "split": ["It splits on every bounce", "1 ball becomes {n}... watch", "Every hit splits it in two"],
    "blackhole": ["The black hole eats everything", "How big can the black hole get?", "It grows with every ball it eats"],
    "paint": ["Can it paint the whole arena?", "Every bounce paints the floor", "How long to cover it all?"],
}


# ------------------------------------------------------------------ recipe
def normalize(r, rng):
    """AI ka recipe saaf karo: galat/missing cheez -> sahi random choice. Return: poora recipe dict."""
    r = dict(r or {})
    pick = lambda xs: xs[int(rng.integers(len(xs)))]  # noqa: E731
    mode = r.get("mode") if r.get("mode") in MODES else pick(list(MODES))
    shape = r.get("arena") if r.get("arena") in SHAPES else pick(list(SHAPES))
    if mode in ("escape", "rings"):
        shape = "circle"
    obj = r.get("objects") if r.get("objects") in OBJECTS else pick(OBJECTS)
    if mode == "merge" and obj in ("square", "star"):
        obj = "jelly"
    if mode in ("race", "battle", "rings", "paint", "blackhole") and obj in ("ring", "star", "square"):
        obj = "marble"
    pal = r.get("palette") if r.get("palette") in PALETTES else pick(list(PALETTES))
    bg = r.get("background") if r.get("background") in BACKGROUNDS else pick(BACKGROUNDS)
    spin = r.get("spin")
    spin = float(spin) if isinstance(spin, (int, float)) else float(rng.choice([0.0, 0.0, 0.35, -0.5, 0.8]))
    spin = max(-1.2, min(1.2, spin))
    if mode == "escape":
        spin = math.copysign(max(1.0, abs(spin) if spin else 1.4), spin or 1.0)
    if mode in ("paint", "rings"):
        spin = 0.0                                   # paint: farsh ghoome nahi; rings: har ring khud ghoomti hai
    grav = r.get("gravity")
    grav = bool(grav) if isinstance(grav, bool) else bool(rng.random() < 0.4)
    if mode in ("fill", "rings"):
        grav = True
    if mode in ("convert", "merge", "race", "battle", "blackhole"):
        grav = False
    teams = r.get("teams")
    teams = int(teams) if isinstance(teams, (int, float)) else int(rng.choice([2, 2, 3, 4]))
    teams = max(2, min(4, teams)) if mode in ("race", "battle") else 2
    finale = r.get("finale_at")
    finale = float(finale) if isinstance(finale, (int, float)) else float(rng.uniform(16, 22))
    finale = max(14.0, min(24.0, finale))
    out = dict(mode=mode, arena=shape, objects=obj, palette=pal, background=bg, spin=round(spin, 2), gravity=grav,
               teams=teams, finale_at=round(finale, 1))
    out["lines"] = bool(r.get("lines")) if isinstance(r.get("lines"), bool) else (mode == "race" or rng.random() < 0.4)
    if mode not in ("race", "grow"):
        out["lines"] = False
    tids = r.get("team_ids")
    if not (isinstance(tids, list) and len(tids) >= out["teams"] and all(isinstance(x, int) and 0 <= x < len(TEAMS) for x in tids)
            and len(set(tids)) == len(tids)):
        tids = [int(x) for x in rng.permutation(len(TEAMS))[:out["teams"]]]
    out["team_ids"] = [int(x) for x in tids[:out["teams"]]]
    tgt = r.get("target")
    lo, hi, dflt = {"rings": (5, 10, (6, 10)), "split": (32, 64, (32, 65))}.get(mode, (15, 40, (22, 30)))
    out["target"] = int(tgt) if isinstance(tgt, (int, float)) and lo <= tgt <= hi else int(rng.integers(*dflt))
    if mode == "split":
        out["target"] = 64 if out["target"] > 48 else 32
    hook = str(r.get("hook") or "").strip()
    if not hook or len(hook) > 60:
        hook = pick(HOOKS[mode])
    a, b = (TEAMS[out["team_ids"][0]][0].title(), TEAMS[out["team_ids"][1]][0].title())
    try:
        hook = hook.format(n=out["target"], a=a, b=b)
    except (KeyError, IndexError, ValueError):
        hook = hook.replace("{", "").replace("}", "")
    out["hook"] = hook
    return out


# ------------------------------------------------------------------ arena (ghoomta, chhota hota, gap wala)
class Arena:
    def __init__(self, n, R, spin=0.0, gap=0.0):
        self.n, self.R, self.spin, self.gap = n, R, spin, gap
        self.ang = 0.0
        self.rot0 = (-math.pi / 2 if n % 2 else math.pi / n) if n else 0.0

    @property
    def apo(self):
        return self.R * math.cos(math.pi / self.n) if self.n else self.R

    @property
    def area(self):
        return self.R ** 2 * (math.pi if self.n == 0 else self.n * math.sin(2 * math.pi / self.n) / 2)

    def verts(self):
        a = self.rot0 + self.ang + np.arange(self.n) * 2 * np.pi / self.n
        return [(CX + math.cos(x) * self.R, CY + math.sin(x) * self.R) for x in a]

    def normals(self):
        mids = self.rot0 + self.ang + np.arange(self.n) * 2 * np.pi / self.n + np.pi / self.n
        return np.stack([np.cos(mids), np.sin(mids)], 1)

    def collide(self, p, v, r, e=1.0):
        """Return: hit (bool N), hit points (N,2), escaped (bool N — sirf gap wale gole mein)."""
        N = len(p)
        hit = np.zeros(N, bool)
        esc = np.zeros(N, bool)
        pts = p.copy()
        if N == 0:
            return hit, pts, esc
        c = np.array([CX, CY])
        if self.n == 0:
            d = p - c
            dist = np.linalg.norm(d, axis=1) + 1e-9
            nn = d / dist[:, None]
            if self.gap > 0:
                th = np.arctan2(d[:, 1], d[:, 0])
                rel = (th - self.ang + np.pi) % (2 * np.pi) - np.pi
                through = np.abs(rel) < self.gap / 2 - r / self.R
                esc = dist - r > self.R + 4
                out = (dist + r > self.R) & ~through & (dist < self.R + r)
            else:
                out = dist + r > self.R
            if out.any():
                p[out] = c + nn[out] * (self.R - r[out, None])
                vn = (v[out] * nn[out]).sum(1)
                pos = np.maximum(vn, 0)
                v[out] -= ((1 + e) * pos)[:, None] * nn[out]
                hit[out] = vn > 0
                pts[out] = c + nn[out] * self.R
            return hit, pts, esc
        apo = self.apo
        for nn in self.normals():
            rel = p - c
            pen = rel @ nn + r - apo
            m = pen > 0
            if m.any():
                p[m] -= pen[m, None] * nn
                vn = v[m] @ nn
                pos = np.maximum(vn, 0)
                v[m] -= ((1 + e) * pos)[:, None] * nn
                hit[m] |= vn > 0
                pts[m] = p[m] + nn * r[m, None]
        return hit, pts, esc

    def inside_point(self, rng, margin):
        for _ in range(200):
            x, y = rng.uniform(-1, 1, 2) * (self.R - margin)
            q = np.array([x, y])
            if self.n == 0:
                if x * x + y * y < (self.R - margin) ** 2:
                    return q + [CX, CY]
            elif np.all(self.normals() @ q < self.apo - margin):
                return q + [CX, CY]
        return np.array([CX, CY])

    def draw(self, d, col, w=7, fill=None, dots=True):
        if self.n == 0:
            box = [CX - self.R, CY - self.R, CX + self.R, CY + self.R]
            if fill:
                d.ellipse(box, fill=fill)
            if self.gap > 0:
                a0 = math.degrees(self.ang + self.gap / 2)
                d.arc(box, a0, a0 + 360 - math.degrees(self.gap), fill=col, width=w)
                for sgn in ((-1, 1) if dots else ()):                 # gap ke kinaare chamakte dot
                    a = self.ang + sgn * self.gap / 2
                    x, y = CX + math.cos(a) * self.R, CY + math.sin(a) * self.R
                    d.ellipse([x - 2 * w, y - 2 * w, x + 2 * w, y + 2 * w], fill=(255, 255, 255), outline=col, width=3)
            else:
                d.ellipse(box, outline=col, width=w)
                if self.spin:
                    for k in range(12):                                # ghoomne ka ehsaas
                        a = self.ang + k * math.pi / 6
                        x, y = CX + math.cos(a) * (self.R - 16), CY + math.sin(a) * (self.R - 16)
                        d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=col)
        else:
            vs = self.verts()
            if fill:
                d.polygon(vs, fill=fill)
            d.line(vs + [vs[0]], fill=col, width=w, joint="curve")


# ------------------------------------------------------------------ helpers
def mix(a, b, u):
    return tuple(int(a[i] + (b[i] - a[i]) * u) for i in range(3))


def ramp(s, t):
    """Kitni progress honi chahiye abhi (0..1) — finale_at pe 1."""
    return max(0.0, min(1.0, (t - 0.8) / (s["T"] - 0.8)))


def gate(s, t, slack=0.04):
    return s["prog"] < ramp(s, t) + slack


def lagging(s, t):
    return s["prog"] < ramp(s, t) - 0.08


def rot(v, a):
    c, sn = math.cos(a), math.sin(a)
    return np.array([v[0] * c - v[1] * sn, v[0] * sn + v[1] * c])


def add_ball(s, pos, vel, r, col, team=0):
    s["p"] = np.vstack([s["p"], pos])
    s["v"] = np.vstack([s["v"], vel])
    s["r"] = np.append(s["r"], r)
    s["team"] = np.append(s["team"], team).astype(int)
    s["col"].append(tuple(col))
    s["sq"] = np.append(s["sq"], 0.0)
    s["ang"] = np.append(s["ang"], float(s["rng"].uniform(0, 6.28)))
    s["last"] = np.vstack([s["last"], pos])


def remove(s, keep):
    for k in ("p", "v", "r", "team", "sq", "ang", "last"):
        s[k] = s[k][keep]
    s["col"] = [c for c, k in zip(s["col"], keep) if k]


def keep_speed(s, lo, hi):
    if not len(s["r"]):
        return
    sp = np.linalg.norm(s["v"], axis=1) + 1e-9
    tgt = np.clip(sp, lo, hi)
    s["v"] *= (tgt / sp)[:, None]


def ball_col(s, k):
    cols = s["pal"]["cols"]
    return cols[k % len(cols)]


def make_bg(rng, pal, style):
    a = np.zeros((H, W, 3), np.float32)
    yy = np.linspace(0, 1, H)[:, None, None]
    a[:] = np.array(pal["bg"][0]) * (1 - yy) + np.array(pal["bg"][1]) * yy
    acc = np.array(pal["accent"], np.float32)
    if style == "stars":
        idx = rng.integers(0, W * H, 320)
        a.reshape(-1, 3)[idx] = 170 + rng.uniform(0, 80, (320, 1))
    elif style == "grid":
        a[::60, :] += acc * 0.10
        a[:, ::60] += acc * 0.10
    elif style == "dots":
        a[30::70, 30::70] += acc * 0.45
        a[31::70, 30::70] += acc * 0.45
        a[30::70, 31::70] += acc * 0.45
        a[31::70, 31::70] += acc * 0.45
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


# ------------------------------------------------------------------ drawing objects
def draw_obj(d, kind, x, y, r, col, ang=0.0, sq=0.0):
    out = L.dark(col, 0.55)
    if r < 3:
        return
    if kind == "jelly":
        k = sq * 0.35
        d.ellipse([x - r * (1 + k), y - r * (1 - k), x + r * (1 + k), y + r * (1 - k)], fill=col, outline=out, width=3)
        d.ellipse([x - r * 0.5, y - r * 0.55, x - r * 0.1, y - r * 0.2], fill=mix(col, (255, 255, 255), 0.6))
    elif kind == "square":
        pts = [(x + math.cos(ang + k * math.pi / 2) * r * 1.25, y + math.sin(ang + k * math.pi / 2) * r * 1.25)
               for k in range(4)]
        d.polygon(pts, fill=col, outline=out)
    elif kind == "star":
        pts = []
        for k in range(10):
            rr = r * 1.25 if k % 2 == 0 else r * 0.55
            a = ang + k * math.pi / 5
            pts.append((x + math.cos(a) * rr, y + math.sin(a) * rr))
        d.polygon(pts, fill=col, outline=out)
    elif kind == "ring":
        d.ellipse([x - r, y - r, x + r, y + r], outline=col, width=max(3, int(r * 0.35)))
    elif kind == "coin":
        d.ellipse([x - r, y - r, x + r, y + r], fill=L.dark(col, 0.8), outline=out, width=2)
        d.ellipse([x - r * 0.72, y - r * 0.72, x + r * 0.72, y + r * 0.72], fill=col, outline=L.dark(col, 0.7), width=2)
        d.ellipse([x - r * 0.45, y - r * 0.6, x - r * 0.15, y - r * 0.3], fill=mix(col, (255, 255, 255), 0.7))
    elif kind == "face":
        d.ellipse([x - r, y - r, x + r, y + r], fill=col, outline=out, width=2)
        if r >= 12:
            e = r * 0.16
            for sx in (-0.35, 0.35):
                d.ellipse([x + sx * r - e, y - r * 0.25 - e, x + sx * r + e, y - r * 0.25 + e], fill=(20, 20, 30))
            d.arc([x - r * 0.5, y - r * 0.3, x + r * 0.5, y + r * 0.55], 20, 160, fill=(20, 20, 30), width=max(2, int(r * 0.1)))
    elif kind == "marble":
        d.ellipse([x - r, y - r, x + r, y + r], fill=col, outline=out, width=2)
        d.ellipse([x - r * 0.6, y - r * 0.65, x - r * 0.05, y - r * 0.15], fill=mix(col, (255, 255, 255), 0.75))
        d.ellipse([x + r * 0.2, y + r * 0.3, x + r * 0.45, y + r * 0.55], fill=mix(col, (255, 255, 255), 0.35))
    else:
        d.ellipse([x - r, y - r, x + r, y + r], fill=col, outline=mix(col, (255, 255, 255), 0.5), width=3)


# ------------------------------------------------------------------ build
def make(recipe):
    R0 = recipe

    def setup(rng):
        rc = normalize(R0, rng)
        n = SHAPES[rc["arena"]]
        R = {3: 520.0, 4: 470.0}.get(n, 450.0)
        mode = rc["mode"]
        gap = 0.8 if mode == "escape" else 0.0
        s = {"rng": rng, "rc": rc, "mode": mode, "T": rc["finale_at"], "pal": PALETTES[rc["palette"]],
             "arena": Arena(n, R, rc["spin"], gap), "R0": R, "prog": 0.0, "full_t": None, "blast": None,
             "p": np.zeros((0, 2)), "v": np.zeros((0, 2)), "r": np.zeros(0), "team": np.zeros(0, int), "col": [],
             "sq": np.zeros(0), "ang": np.zeros(0), "last": np.zeros((0, 2)), "segs": [], "count": 0, "out": [],
             "score": [], "winner": None, "teams": [], "note": 0, "spawn_acc": 0.0, "shards": []}
        s["bg"] = make_bg(rng, s["pal"], rc["background"])
        s["inner_fill"] = L.dark(s["pal"]["bg"][0], 0.6)
        A = s["arena"]
        sp = 650.0
        if mode == "duplicate":
            s["target"] = int(rng.integers(90, 150))
            add_ball(s, A.inside_point(rng, 120), rot(np.array([sp, 0.0]), rng.uniform(0, 6.28)), 15.0, ball_col(s, 0))
        elif mode == "grow":
            add_ball(s, A.inside_point(rng, 120), rot(np.array([720.0, 0.0]), rng.uniform(0, 6.28)), 22.0, ball_col(s, 0))
            s["rmax"] = A.apo * 0.82
        elif mode == "escape":
            s["target"] = int(rng.integers(36, 50))
            for k in range(3):
                add_ball(s, np.array([CX, CY]) + rng.uniform(-30, 30, 2), rot(np.array([650.0, 0.0]), rng.uniform(0, 6.28)),
                         18.0, ball_col(s, k))
        elif mode == "race":
            tm = [TEAMS[i] for i in rc["team_ids"]]
            s["teams"] = tm
            s["score"] = [0] * len(tm)
            s["target"] = rc["target"]
            for k, (_, c) in enumerate(tm):
                add_ball(s, A.inside_point(rng, 140), rot(np.array([880.0, 0.0]), rng.uniform(0, 6.28)), 36.0, c, k)
        elif mode == "convert":
            tm = [TEAMS[i] for i in rc["team_ids"][:2]]
            s["teams"] = tm
            for k in range(36):
                q = A.inside_point(rng, 60)
                team = 0 if (q[0] < CX) else 1
                add_ball(s, q, rot(np.array([480.0, 0.0]), rng.uniform(0, 6.28)), 19.0, tm[team][1], team)
            s["cool"] = np.zeros(36)
        elif mode == "fill":
            r = 20.0
            s["ball_r"] = r
            s["target"] = int(A.area * 0.42 / (math.pi * r * r))
        elif mode == "shrink":
            s["Rmin"] = 170.0
            for k in range(int(rng.integers(4, 7))):
                add_ball(s, A.inside_point(rng, 120), rot(np.array([sp, 0.0]), rng.uniform(0, 6.28)), 18.0, ball_col(s, k))
        elif mode == "rings":
            n = rc["target"]
            s["rings"] = []
            for k in range(n):
                Rk = 130 + (440 - 130) * k / max(1, n - 1)
                ring = Arena(0, Rk, (1.0 + 0.35 * (k % 3)) * (1 if k % 2 else -1), 0.75)
                ring.ang = float(rng.uniform(0, 6.28))
                s["rings"].append(ring)
            s["ring_k"] = 0
            add_ball(s, np.array([CX, CY]), rot(np.array([600.0, 0.0]), rng.uniform(0, 6.28)), 22.0, s["pal"]["light"])
        elif mode == "battle":
            tm = [TEAMS[i] for i in rc["team_ids"]]
            s["teams"] = tm
            s["hp"] = [100.0] * len(tm)
            s["score"] = [100] * len(tm)
            s["alive"] = list(range(len(tm)))
            for k, (_, c) in enumerate(tm):
                a = 2 * math.pi * k / len(tm)
                add_ball(s, np.array([CX + math.cos(a) * 220, CY + math.sin(a) * 220]),
                         rot(np.array([760.0, 0.0]), rng.uniform(0, 6.28)), 44.0, c, k)
            s["cool"] = 0.0
        elif mode == "split":
            add_ball(s, A.inside_point(rng, 160), rot(np.array([620.0, 0.0]), rng.uniform(0, 6.28)),
                     84.0 if rc["target"] == 64 else 72.0, ball_col(s, 0))
        elif mode == "blackhole":
            s["hole"] = 26.0
            s["hole_max"] = A.apo * 0.78
        elif mode == "paint":
            s["canvas"] = Image.new("RGB", (W, H))
            s["mask"] = Image.new("L", (W, H), 0)
            s["cdraw"] = (ImageDraw.Draw(s["canvas"]), ImageDraw.Draw(s["mask"]))
            yy, xx = np.mgrid[10:H:20, 10:W:20]
            q = np.stack([xx - CX, yy - CY], -1).astype(float)
            if A.n == 0:
                inside = (q ** 2).sum(-1) < (A.R - 6) ** 2
            else:
                inside = np.all(q @ A.normals().T < A.apo - 6, -1)
            s["cells"] = inside
            s["painted"] = np.zeros_like(inside)
            for k in range(int(rng.integers(1, 4))):
                add_ball(s, A.inside_point(rng, 140), rot(np.array([780.0, 0.0]), rng.uniform(0, 6.28)), 22.0,
                         ball_col(s, k), k)
        elif mode == "merge":
            for k in range(36):
                add_ball(s, A.inside_point(rng, 50), rot(np.array([430.0, 0.0]), rng.uniform(0, 6.28)), 17.0, ball_col(s, k))
            s["n0"] = 36
        return s

    def note(s, ev, pitch=None, vol=0.55, kind="hit"):
        s["note"] += 1
        ev.append({"pitch": float(pitch if pitch is not None else (s["note"] % 12) / 11), "vol": vol, "kind": kind})

    def finale(s, t, ev):
        s["full_t"] = t
        if s["mode"] == "blackhole":                      # black hole khud phatta hai
            add_ball(s, np.array([CX, CY]), np.zeros(2), s["hole"], s["pal"]["accent"])
        rng = s["rng"]
        pos, cols, sz = [], [], []
        tot = float((s["r"] ** 2).sum()) or 1.0
        for (x, y), r, c in zip(s["p"], s["r"], s["col"]):
            k = max(3, int(650 * r * r / tot))
            a = rng.uniform(0, 2 * np.pi, k)
            rr = np.sqrt(rng.uniform(0, 1, k)) * r
            pos += list(np.stack([x + np.cos(a) * rr, y + np.sin(a) * rr], 1))
            cols += [c] * k
            sz += list(rng.uniform(4, 11, k))
        A = s["arena"]                                   # arena ki deewar bhi tukdon mein bikhre
        if A.n == 0:
            edge = [(CX + math.cos(a) * A.R, CY + math.sin(a) * A.R) for a in np.linspace(0, 2 * np.pi, 140, endpoint=False)]
        else:
            vs = A.verts()
            edge = [(vs[k][0] + (vs[(k + 1) % A.n][0] - vs[k][0]) * u, vs[k][1] + (vs[(k + 1) % A.n][1] - vs[k][1]) * u)
                    for k in range(A.n) for u in np.linspace(0, 1, 140 // A.n, endpoint=False)]
        if s["mode"] != "rings":
            pos += [np.array(e) for e in edge]
            cols += [s["pal"]["accent"]] * len(edge)
            sz += list(rng.uniform(4, 8, len(edge)))
        if not pos:
            pos, cols, sz = [[CX, CY]], [s["pal"]["accent"]], [8]
        w = s["r"] ** 2
        ctr = tuple((s["p"] * w[:, None]).sum(0) / w.sum()) if len(w) and len(w) <= 4 else (CX, CY)
        L.start_blast(s, pos, cols, sz, rng, center=ctr)
        ev.append({"pitch": 0.0, "vol": 1.0, "kind": "finale"})

    def step(s, dt, t):
        ev = []
        if s["blast"] is not None:
            L.step_blast(s, dt)
            return ev
        rc, A, mode, rng = s["rc"], s["arena"], s["mode"], s["rng"]
        A.ang += A.spin * dt
        if rc["gravity"]:
            s["v"][:, 1] += (1500.0 if mode == "fill" else 900.0) * dt
        s["p"] += s["v"] * dt
        s["sq"] *= max(0.0, 1 - 6 * dt)
        s["ang"] += dt * 2.0
        # gendon ki aapas mein takkar
        if mode in ("grow", "race", "convert", "shrink", "fill") and len(s["r"]) > 1:
            pre = None
            if mode == "convert":
                dif = s["p"][:, None] - s["p"][None]
                dd = np.sqrt((dif ** 2).sum(-1))
                rr = s["r"][:, None] + s["r"][None]
                iu = np.triu_indices(len(s["r"]), 1)
                m = (dd[iu] < rr[iu])
                pre = (iu[0][m], iu[1][m])
            L.collide_balls(s["p"], s["v"], s["r"], e=0.2 if mode == "fill" else 0.95, push=0.9 if mode == "fill" else 0.7)
            if pre is not None:
                convert_pairs(s, t, ev, *pre)
        if mode == "merge" and len(s["r"]) > 1:
            merge_step(s, t, ev)
        if mode == "battle" and len(s["r"]) > 1:
            battle_step(s, t, ev)
        for sh in s["shards"]:
            sh[3] += 1300 * dt
            sh[0] += sh[2] * dt
            sh[1] += sh[3] * dt
        if s["shards"]:
            s["shards"] = [sh for sh in s["shards"] if sh[1] < H + 40][-900:]
        e = 0.35 if mode == "fill" else (0.6 if mode == "blackhole" else 1.0)
        if mode == "rings":
            ring = s["rings"][s["ring_k"]]
            ring.gap = min(2.3, ring.gap + dt * 0.7) if lagging(s, t) else (max(0.45, ring.gap - dt * 0.2) if not gate(s, t) else ring.gap)
            for rg in s["rings"][s["ring_k"]:]:
                rg.ang += rg.spin * dt
            hit, pts, esc = ring.collide(s["p"], s["v"], s["r"], 1.0)
        else:
            hit, pts, esc = A.collide(s["p"], s["v"], s["r"], e)
        idx = np.nonzero(hit)[0]
        for i in idx:
            s["sq"][i] = 1.0
        # ---- rule
        if mode == "duplicate":
            for i in idx:
                if len(s["r"]) < s["target"] and gate(s, t):
                    for _ in range(2 if lagging(s, t) else 1):
                        nv = rot(s["v"][i], rng.uniform(-0.9, 0.9))
                        add_ball(s, s["p"][i] - s["v"][i] * 0.01, nv, s["r"][i], ball_col(s, len(s["r"])))
                    note(s, ev)
            s["prog"] = (len(s["r"]) - 1) / (s["target"] - 1)
        elif mode == "grow":
            for i in idx:
                if gate(s, t):
                    s["count"] += 1
                    s["r"][i] = min(s["rmax"], s["r"][i] * (1.11 if lagging(s, t) else 1.07) + 2.0)
                    note(s, ev, pitch=min(1.0, s["prog"]))
                    seg_add(s, i, pts[i])
                else:
                    note(s, ev, vol=0.3)
            s["prog"] = float((s["r"][0] - 22) / (s["rmax"] - 22))
            s["col"][0] = mix(s["pal"]["cols"][0], s["pal"]["cols"][1 % len(s["pal"]["cols"])], s["prog"])
        elif mode == "escape":
            if lagging(s, t):
                A.gap = min(1.6, A.gap + dt * 0.25)
            gone = np.nonzero(esc)[0]
            for i in gone:
                s["out"].append([float(s["p"][i][0]), float(s["p"][i][1]), float(s["v"][i][0]), float(s["v"][i][1]),
                                 s["r"][i], s["col"][i]])
            for i in idx[:3]:
                note(s, ev, vol=0.3)
            if len(gone):
                remove(s, ~esc)                                   # pehle hatao, phir nayi jodo
            for _ in gone:
                s["count"] += 1
                for k in range((3 if lagging(s, t) else 2) if gate(s, t) else 1):
                    add_ball(s, np.array([CX, CY]) + rng.uniform(-20, 20, 2), rot(np.array([600.0, 0.0]), rng.uniform(0, 6.28)),
                             18.0, ball_col(s, s["count"] + k))
                note(s, ev, vol=0.7)
            for o in s["out"]:
                o[3] += 1500 * dt
                o[0] += o[2] * dt
                o[1] += o[3] * dt
            s["out"] = [o for o in s["out"] if o[1] < H + 60 and -60 < o[0] < W + 60][-200:]
            s["prog"] = (len(s["r"]) - 1) / (s["target"] - 1)
        elif mode == "race":
            for i in idx:
                if gate(s, t, 0.02):
                    k = int(s["team"][i])
                    others = [sc for j, sc in enumerate(s["score"]) if j != k]
                    if others and s["score"][k] - max(others) >= 3 and rng.random() < 0.55:
                        continue                                   # leader dheema -> muqabla aakhir tak kareeb
                    s["score"][k] += 2 if lagging(s, t) else 1
                    seg_add(s, i, pts[i])
                    note(s, ev)
            s["prog"] = max(s["score"]) / s["target"]
            if s["prog"] >= 1 and s["winner"] is None:
                s["winner"] = int(np.argmax(s["score"]))
        elif mode == "shrink":
            for i in idx:
                if gate(s, t):
                    A.R = max(s["Rmin"], A.R * (0.975 if lagging(s, t) else 0.985))
                    note(s, ev)
            s["prog"] = (s["R0"] - A.R) / (s["R0"] - s["Rmin"])
        elif mode == "fill":
            want = int(ramp(s, t) * s["target"]) + 1
            s["spawn_acc"] += dt
            if len(s["r"]) < min(want, s["target"]) and s["spawn_acc"] > 0.05:
                s["spawn_acc"] = 0.0
                top = np.array([CX + rng.uniform(-50, 50), CY - A.apo * 0.72])
                add_ball(s, top, np.array([rng.uniform(-120, 120), 250.0]), s["ball_r"],
                         L.hsv((len(s["r"]) / max(1, s["target"])) % 1) if s["rc"]["palette"] == "rainbow"
                         else ball_col(s, len(s["r"])))
                note(s, ev)
            s["v"] *= (1 - 0.6 * dt)
            s["prog"] = len(s["r"]) / s["target"]
        elif mode == "convert":
            cnt = np.bincount(s["team"], minlength=2)
            s["prog"] = (cnt.max() - 18) / 18
            s["score"] = list(cnt)
            if s["prog"] >= 1:
                s["winner"] = int(np.argmax(cnt))
        elif mode == "merge":
            s["prog"] = (s["n0"] - len(s["r"])) / (s["n0"] - 1)
        elif mode == "rings":
            for i in idx[:2]:
                note(s, ev, vol=0.35)
            if esc.any():
                ring = s["rings"][s["ring_k"]]
                col = ball_col(s, s["ring_k"])
                for a in np.linspace(0, 2 * np.pi, 70, endpoint=False):     # ring toot ke girti hai
                    x, y = CX + math.cos(a) * ring.R, CY + math.sin(a) * ring.R
                    sp = rng.uniform(80, 420)
                    s["shards"].append([x, y, math.cos(a) * sp, math.sin(a) * sp - 200, col, float(rng.uniform(4, 9))])
                s["ring_k"] += 1
                s["count"] += 1
                note(s, ev, vol=0.9, kind="pop")
            s["prog"] = s["ring_k"] / len(s["rings"])
            if s["ring_k"] >= len(s["rings"]):
                s["ring_k"] = len(s["rings"]) - 1
        elif mode == "battle":
            for i in idx[:2]:
                note(s, ev, vol=0.3)
            dealt = sum(100 - max(0.0, h) for h in s["hp"])
            s["prog"] = min(0.97, dealt / (100.0 * (len(s["teams"]) - 1) + 40))   # 100% sirf jab ek bache
            if len(s["alive"]) == 1:
                s["prog"] = 1.0
                s["winner"] = s["alive"][0]
        elif mode == "split":
            for i in idx:
                if len(s["r"]) < s["rc"]["target"] and gate(s, t) and s["r"][i] > 5:
                    r2 = s["r"][i] / math.sqrt(2)
                    v0 = s["v"][i].copy()
                    s["r"][i] = r2
                    s["v"][i] = rot(v0, 0.45)
                    s["sq"][i] = 1.0
                    add_ball(s, s["p"][i].copy(), rot(v0, -0.45), r2, ball_col(s, len(s["r"])))
                    note(s, ev)
            s["prog"] = (len(s["r"]) - 1) / (s["rc"]["target"] - 1)
        elif mode == "blackhole":
            rate = (16.0 if lagging(s, t) else 7.0) if gate(s, t) else 1.5
            s["spawn_acc"] += dt * rate
            while s["spawn_acc"] >= 1 and len(s["r"]) < 220:
                s["spawn_acc"] -= 1
                a = rng.uniform(0, 2 * np.pi)
                pos = np.array([CX + math.cos(a) * A.apo * 0.85, CY + math.sin(a) * A.apo * 0.85])
                add_ball(s, pos, np.array([-math.sin(a), math.cos(a)]) * rng.uniform(150, 260), 16.0,
                         ball_col(s, int(rng.integers(0, 9))))
            if len(s["r"]):
                rel = np.array([CX, CY]) - s["p"]
                dist = np.linalg.norm(rel, axis=1) + 1e-6
                pull = 70000 * (s["hole"] / 26) ** 0.5 * (2.2 if lagging(s, t) else 1.0)
                s["v"] += rel / dist[:, None] * (pull / np.maximum(dist, 60))[:, None] * dt
                s["v"] *= (1 - 0.8 * dt)
                eat = dist < s["hole"]
                k = int(eat.sum())
                if k:
                    remove(s, ~eat)
                    s["count"] += k
                    s["hole"] = min(s["hole_max"], math.sqrt(s["hole"] ** 2 + k * (900 if lagging(s, t) else 560)))
                    for _ in range(min(k, 2)):
                        note(s, ev, vol=0.6, kind="pop")
            s["prog"] = (s["hole"] - 26) / (s["hole_max"] - 26)
        elif mode == "paint":
            bw = 58 if lagging(s, t) else (16 if not gate(s, t) else 30)
            cd, md = s["cdraw"]
            for k, (x, y) in enumerate(s["p"]):
                c = L.hsv((t * 0.07 + k / max(1, len(s["r"]))) % 1, 0.75, 1.0)
                s["col"][k] = c
                cd.ellipse([x - bw, y - bw, x + bw, y + bw], fill=L.dark(c, 0.8))
                md.ellipse([x - bw, y - bw, x + bw, y + bw], fill=255)
                gx0, gx1 = max(0, int((x - bw) // 20)), min(s["cells"].shape[1], int((x + bw) // 20) + 1)
                gy0, gy1 = max(0, int((y - bw) // 20)), min(s["cells"].shape[0], int((y + bw) // 20) + 1)
                if gx1 > gx0 and gy1 > gy0:
                    yy, xx = np.mgrid[gy0:gy1, gx0:gx1]
                    near = (xx * 20 + 10 - x) ** 2 + (yy * 20 + 10 - y) ** 2 < bw * bw
                    s["painted"][gy0:gy1, gx0:gx1] |= near
            for i in idx[:2]:
                note(s, ev, vol=0.5)
            cov = (s["painted"] & s["cells"]).sum() / max(1, s["cells"].sum())
            s["count"] = int(cov * 100)
            s["prog"] = cov / 0.9
        if mode == "race":
            keep_speed(s, 880, 880)
        elif rc["gravity"] and mode != "fill":
            keep_speed(s, 520, 1500)                              # gravity mein bhi uchhal kabhi khatam na ho
        elif mode not in ("fill", "blackhole"):
            keep_speed(s, 380, 950)
        if mode in ("convert", "merge"):
            for i in idx[:2]:
                note(s, ev, vol=0.25)
        s["prog"] = max(0.0, min(1.0, s["prog"]))
        if s["full_t"] is None and (s["prog"] >= 1.0 or t > s["T"] + 5):
            if mode == "race" and s["winner"] is None:
                s["winner"] = int(np.argmax(s["score"]))
            if mode == "convert" and s["winner"] is None:
                s["winner"] = int(np.argmax(np.bincount(s["team"], minlength=2)))
            if mode == "battle" and s["winner"] is None:
                s["winner"] = int(np.argmax(s["hp"]))
            finale(s, t, ev)
        return ev

    def seg_add(s, i, pt):
        if not s["rc"]["lines"]:
            return
        a = s["last"][i].copy()
        s["segs"].append((float(a[0]), float(a[1]), float(pt[0]), float(pt[1]), s["col"][i]))
        s["segs"] = s["segs"][-260:]
        s["last"][i] = pt

    def convert_pairs(s, t, ev, I, J):
        rng = s["rng"]
        cnt = np.bincount(s["team"], minlength=2)
        lead = int(np.argmax(cnt))
        bias = 0.5 + 0.42 * ramp(s, t) if gate(s, t) else 0.4
        for i, j in zip(I, J):
            if s["team"][i] == s["team"][j] or s["cool"][i] > t or s["cool"][j] > t:
                continue
            win_team = lead if rng.random() < bias else 1 - lead
            loser = j if s["team"][i] == win_team else i
            s["team"][loser] = win_team
            s["col"][loser] = s["teams"][win_team][1]
            s["sq"][loser] = 1.0
            s["cool"][i] = s["cool"][j] = t + 0.35
            note(s, ev, vol=0.6)

    def battle_step(s, t, ev):
        """Aapas mein khinchaav (ladai), takkar pe dono ka HP ghatta hai; 0 pe ball phat jaati hai."""
        p, r = s["p"], s["r"]
        n = len(r)
        for i in range(n):                                     # sabse paas wale dushman ki taraf
            d = p - p[i]
            dist = np.linalg.norm(d, axis=1)
            dist[i] = 1e9
            j = int(np.argmin(dist))
            s["v"][i] += d[j] / (dist[j] + 1e-6) * (520 if (lagging(s, t) or t > s["T"]) else 260) / 120
        dif = p[:, None] - p[None]
        dd = np.sqrt((dif ** 2).sum(-1))
        iu = np.triu_indices(n, 1)
        m = dd[iu] < (r[:, None] + r[None])[iu]
        if m.any() and t > s["cool"]:
            s["cool"] = t + 0.25
            rng = s["rng"]
            for i, j in zip(iu[0][m], iu[1][m]):
                base = (22.0 if lagging(s, t) else 12.0) * (1.0 if gate(s, t) else 0.35)
                if t > s["T"]:                                  # tay samay ke baad: aakhri ladai tez
                    base = 32.0
                si, sj = np.linalg.norm(s["v"][i]), np.linalg.norm(s["v"][j])
                pre = list(s["hp"])
                for a, b, sa, sb in ((i, j, si, sj), (j, i, sj, si)):
                    ta = int(s["team"][a])
                    dmg = base * (0.6 + 0.8 * sb / (sa + sb + 1e-6)) * rng.uniform(0.7, 1.3)
                    if s["hp"][ta] >= max(s["hp"]) - 1e-6 and len(s["alive"]) > 1:
                        dmg *= 1.3                                  # aage wale ko zyada chot -> comeback
                    s["hp"][ta] = max(0.0, s["hp"][ta] - dmg)
                    s["sq"][a] = 1.0
                if all(s["hp"][int(tm)] <= 0 for tm in s["team"]):     # dono saath na marein: zyada HP wala bache
                    best = max((int(tm) for tm in s["team"]), key=lambda k: pre[k])
                    s["hp"][best] = 3.0
                note(s, ev, vol=0.8, kind="hit")
        L.collide_balls(s["p"], s["v"], s["r"], e=1.0)
        s["score"] = [int(round(h)) for h in s["hp"]]
        dead = np.array([s["hp"][int(tm)] <= 0 for tm in s["team"]])
        if dead.any() and len(r) - dead.sum() >= 1:
            for i in np.nonzero(dead)[0]:
                x, y = s["p"][i]
                for a in np.linspace(0, 2 * np.pi, 60, endpoint=False):
                    sp = s["rng"].uniform(150, 700)
                    s["shards"].append([x, y, math.cos(a) * sp, math.sin(a) * sp - 250, s["col"][i], 7.0])
                note(s, ev, vol=1.0, kind="pop")
            s["alive"] = [int(tm) for tm, d in zip(s["team"], dead) if not d]
            remove(s, ~dead)

    def merge_step(s, t, ev):
        p, r = s["p"], s["r"]
        dif = p[:, None] - p[None]
        dd = np.sqrt((dif ** 2).sum(-1))
        rr = r[:, None] + r[None]
        iu = np.triu_indices(len(r), 1)
        m = dd[iu] < rr[iu]
        if lagging(s, t):                                   # dheere ho -> beech ki taraf halka kheencho
            s["v"] += (np.array([CX, CY]) - p) * 2.5 * (1 / 120)
        if not m.any():
            return
        if not gate(s, t):
            L.collide_balls(s["p"], s["v"], s["r"], e=0.95)
            return
        i, j = int(iu[0][m][0]), int(iu[1][m][0])
        a1, a2 = r[i] ** 2, r[j] ** 2
        big, small = (i, j) if a1 >= a2 else (j, i)
        s["p"][big] = (p[i] * a1 + p[j] * a2) / (a1 + a2)
        s["v"][big] = (s["v"][i] * a1 + s["v"][j] * a2) / (a1 + a2)
        s["r"][big] = math.sqrt(a1 + a2)
        s["sq"][big] = 1.0
        keep = np.ones(len(r), bool)
        keep[small] = False
        remove(s, keep)
        note(s, ev, pitch=min(1.0, s["prog"]), vol=0.7)

    def progress(s):
        return float(s["prog"])

    def draw(s, img, d, t, hud=True):
        img.paste(s["bg"])
        pal, A, rc = s["pal"], s["arena"], s["rc"]
        if s["mode"] == "paint":
            if s["blast"] is None:
                A.draw(d, pal["accent"], 7, fill=s["inner_fill"])
            img.paste(s["canvas"], (0, 0), s["mask"])
            if s["blast"] is None:
                A.draw(d, pal["accent"], 7)
        if s["mode"] == "rings" and s["blast"] is None:
            for k in range(s["ring_k"], len(s["rings"])):
                s["rings"][k].draw(d, ball_col(s, k), 8 if k == s["ring_k"] else 6, dots=False)
        if s["mode"] == "blackhole" and s["blast"] is None:
            A.draw(d, pal["accent"], 7, fill=s["inner_fill"])
            hr = s["hole"]
            for j in range(5, 0, -1):
                rr = hr + j * 9
                d.ellipse([CX - rr, CY - rr, CX + rr, CY + rr], fill=L.dark(pal["accent"], 0.12 + 0.1 * (5 - j)))
            d.ellipse([CX - hr, CY - hr, CX + hr, CY + hr], fill=(0, 0, 0), outline=(255, 255, 255), width=3)
        if s["blast"] is None:
            if s["mode"] not in ("paint", "rings", "blackhole"):
                A.draw(d, pal["accent"], 7, fill=s["inner_fill"])
            for x0, y0, x1, y1, c in s["segs"]:
                d.line([(x0, y0), (x1, y1)], fill=L.dark(c, 0.75), width=2)
            for o in s["out"]:
                draw_obj(d, rc["objects"], o[0], o[1], o[4], o[5])
            for (x, y), r, c, a, q in zip(s["p"], s["r"], s["col"], s["ang"], s["sq"]):
                draw_obj(d, rc["objects"], x, y, r, c, a, q)
        else:
            L.draw_blast(d, s, squares=rc["objects"] in ("square", "pixel"))
        for x, y, _, _, c, z in s["shards"]:                 # tooti ring / phati ball ke tukde
            d.ellipse([x - z, y - z, x + z, y + z], fill=c)
        if hud:
            hud_draw(s, d, t)

    def hud_draw(s, d, t):
        pal, mode = s["pal"], s["mode"]
        if mode in ("race", "convert", "battle") and t < 2.2 and s["blast"] is None:   # shuru: apna rang chuno
            a = min(1.0, (2.2 - t) / 0.4)
            d.text((CX, CY - 60), "PICK YOUR COLOR!", font=L.font(84), fill=mix((0, 0, 0), (255, 255, 255), a),
                   anchor="mm", stroke_width=8, stroke_fill=(0, 0, 0))
            names = s["teams"]
            tw = sum(d.textlength(n_, font=L.font(56)) for n_, _ in names) + 50 * (len(names) - 1)
            x = CX - tw / 2
            for n_, c in names:
                d.text((x, CY + 40), n_, font=L.font(56), fill=mix((0, 0, 0), c, a), anchor="lm", stroke_width=6,
                       stroke_fill=(0, 0, 0))
                x += d.textlength(n_, font=L.font(56)) + 50
        if mode in ("race", "convert", "battle"):
            teams = s["teams"]
            tot = {"race": s.get("target", 1), "convert": 36, "battle": 100}[mode]
            y0 = 340 if len(teams) > 2 else 372
            for k, (name, c) in enumerate(teams):
                y = y0 + k * 52
                sc = s["score"][k] if s["score"] else 0
                d.rounded_rectangle([130, y, 950, y + 44], 22, fill=(15, 15, 25), outline=c, width=3)
                w = 812 * min(1.0, sc / tot)
                if w > 10:
                    d.rounded_rectangle([134, y + 4, 134 + w, y + 40], 18, fill=c)
                d.text((154, y + 22), name, font=L.font(32), fill=(255, 255, 255), anchor="lm", stroke_width=4,
                       stroke_fill=(0, 0, 0))
                d.text((930, y + 22), str(sc), font=L.font(34), fill=(255, 255, 255), anchor="rm", stroke_width=4,
                       stroke_fill=(0, 0, 0))
            if s["winner"] is not None and s["full_t"] is not None and t > s["full_t"] + 0.25:
                name, c = teams[s["winner"]]
                d.text((CX, CY), f"{name} WINS!", font=L.font(120), fill=c, anchor="mm", stroke_width=10,
                       stroke_fill=(0, 0, 0))
            return
        label = {"duplicate": f"{len(s['r'])} balls", "escape": f"{len(s['r'])} inside  |  {s['count']} escaped",
                 "fill": f"{len(s['r'])} / {s.get('target', 0)}", "merge": f"{len(s['r'])} left",
                 "shrink": f"size {int(s['arena'].R / s['R0'] * 100)}%", "grow": f"{s['count']} bounces",
                 "rings": f"{s.get('count', 0)} / {len(s.get('rings', []))} rings", "split": f"{len(s['r'])} balls",
                 "blackhole": f"{s['count']} eaten", "paint": f"{s['count']}% painted"}.get(mode)
        if s["blast"] is None and s["prog"] >= 0.9:
            label = "ALMOST..." if int(t * 4) % 2 == 0 else label
        if s["blast"] is not None:
            label = {"duplicate": f"{len(s['r'])} balls!", "fill": "OVERFLOW!", "merge": "ONE!", "escape": "FULL!",
                     "shrink": "BOOM!", "grow": "FULL!", "rings": "ESCAPED!", "split": f"{len(s['r'])} balls!",
                     "blackhole": "BOOM!", "paint": "100% painted!"}.get(mode, label)
        L.hud(d, s["prog"], pal["accent"], pal["light"], label)

    def done(s, t):
        return L.is_done(s, t, 2.6)

    draw.hud = hud_draw          # runner HUD ko trails/bloom ke BAAD banata hai (number ghulte nahi)
    return setup, step, draw, done, progress


def code_for(recipe):
    """sim_runner ke liye chhota sim.py (sirf recipe + engine)."""
    import json
    rc = json.dumps(recipe, ensure_ascii=True)
    mode = recipe.get("mode")
    trails = 0.35 if mode in ("fill", "merge", "convert", "duplicate") else 0.5
    slow = 0.93
    if mode == "rings":
        slow = (recipe.get("target", 7) - 1) / recipe.get("target", 7) - 0.01     # aakhri ring
    cta = ("Which color did you pick? Comment!" if mode in ("race", "battle", "convert")
           else "Did you guess the song? Comment!")
    return (f"import json\nimport simkit as K\n\nRECIPE = json.loads({rc!r})\nTITLE = RECIPE['hook']\nTRAILS = {trails}\n"
            f"SLOWMO = {slow:.3f}\nCTA = {cta!r}\n"
            "setup, step, draw, done, progress = K.make(RECIPE)\n")
