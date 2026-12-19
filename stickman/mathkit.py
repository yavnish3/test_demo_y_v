"""Math Magic — ganit jo khud tasveer banata hai (3Blue1Brown/manim jaisa look, par apne sim engine pe).

Har cheez CODE se calculate hoti hai (AI se fact nahi) — isliye galat fact ka khatra nahi.
sim_runner contract: setup(rng) / step(s, dt, t) -> events / draw(s, img, d, t, hud=True) / done / progress.

MODES:
  timestable  gol ghere pe 200 bindu, har bindu i -> i*k se joda; k=2 pe dil (cardioid), phir k badhta hai
  collatz     ek number: even -> /2, odd -> 3n+1 ... kya 1 tak pahunchega? graph live banta hai
  pi          square mein random dots: gole ke andar wale / sab * 4  ->  π ke paas pahunchta hai
  fibonacci   1,1,2,3,5,8... ke square ek ke baad ek, golden spiral banta hai, ratio -> 1.618
  primes      numbers ko spiral mein likho, sirf prime chamkao -> tirchi lakeerein ubharti hain (Ulam spiral)
"""
import math

import numpy as np
from PIL import Image, ImageDraw

import simlib as L

W, H = L.W, L.H
CX, CY = 540.0, 1040.0
MODES = ["timestable", "collatz", "pi", "fibonacci", "primes"]
FINALE_T = 21.0                     # bada reveal ~21s pe, video ~24-25s

PALETTES = {
    "neon": {"accent": (80, 220, 255), "light": (210, 245, 255), "hot": (255, 90, 170), "bg": ((6, 10, 24), (18, 10, 40))},
    "sunset": {"accent": (255, 150, 60), "light": (255, 230, 200), "hot": (255, 70, 110), "bg": ((22, 8, 20), (40, 14, 30))},
    "matrix": {"accent": (60, 255, 140), "light": (210, 255, 225), "hot": (255, 230, 80), "bg": ((2, 14, 8), (8, 26, 16))},
    "royal": {"accent": (180, 130, 255), "light": (235, 225, 255), "hot": (255, 210, 80), "bg": ((10, 6, 28), (26, 12, 50))},
}

HOOKS = {
    "timestable": ["I multiplied by {k} on a circle... 🤯", "Times tables hide a secret shape", "Watch math draw a heart",
                   "Connect each dot to {k}x itself"],
    "collatz": ["Will {n} ever reach 1?", "Halve it or triple it +1... does {n} reach 1?",
                "The simplest unsolved math problem: {n}", "{n} goes on a wild ride"],
    "pi": ["Can random dots find π?", "Finding π by throwing {m} dots", "Random dots know π?!"],
    "fibonacci": ["Fibonacci draws a perfect spiral", "1, 1, 2, 3, 5, 8... watch the spiral",
                  "Nature's favourite numbers"],
    "primes": ["Plot primes on a spiral... why the lines?!", "Primes are NOT random? Watch", "The prime spiral mystery"],
}
EXPLAIN = {
    "timestable": "Put {N} dots on a circle and join dot i to dot i×k (mod {N}). At k=2 a heart-shaped cardioid "
                  "appears, k=3 gives a nephroid, and every new k draws a new flower.",
    "collatz": "The Collatz rule: if n is even, halve it; if odd, do 3n+1. Starting from {n} it takes {steps} steps "
               "and climbs as high as {peak} before reaching 1. Nobody has proved every number reaches 1!",
    "pi": "Throw random dots into a square with a circle inside. The fraction that lands inside the circle is π/4, "
          "so 4 × (inside ÷ total) gets closer to π = 3.14159... the more dots you throw.",
    "fibonacci": "Each Fibonacci number is the sum of the two before it. Squares with these sides tile into a spiral, "
                 "and the ratio of neighbours approaches the golden ratio 1.618...",
    "primes": "Write 1, 2, 3... in a square spiral and light up only the primes. Strange diagonal lines appear — "
              "the Ulam spiral, discovered in 1963 and still not fully explained.",
}
TAGS = {
    "timestable": ["times table circle", "cardioid", "math art", "modular multiplication", "mathologer"],
    "collatz": ["collatz conjecture", "3n+1", "unsolved math problem", "math mystery", "hailstone numbers"],
    "pi": ["monte carlo pi", "estimate pi", "pi day", "random dots", "probability"],
    "fibonacci": ["fibonacci spiral", "golden ratio", "golden spiral", "fibonacci sequence", "math in nature"],
    "primes": ["ulam spiral", "prime numbers", "prime spiral", "number theory", "math mystery"],
}
COMMON_TAGS = ["math", "math magic", "satisfying math", "math animation", "maths", "visual math", "math shorts",
               "satisfying", "educational", "learn math"]

COLLATZ_START = [27, 97, 871, 703, 649, 231, 327, 313, 2463, 6171, 1161, 2919, 3711]


def collatz(n):
    seq = [n]
    while n != 1:
        n = n // 2 if n % 2 == 0 else 3 * n + 1
        seq.append(n)
    return seq


def normalize(r, rng):
    """Recipe saaf karo: mode, palette, parameter, hook."""
    r = dict(r or {})
    mode = r.get("mode") if r.get("mode") in MODES else MODES[int(rng.integers(len(MODES)))]
    pal = r.get("palette") if r.get("palette") in PALETTES else list(PALETTES)[int(rng.integers(len(PALETTES)))]
    out = {"kit": "math", "mode": mode, "palette": pal}
    if mode == "timestable":
        out.update(N=200, k0=2, k1=int(rng.choice([34, 51, 67])))
        fmt = {"k": 2}
    elif mode == "collatz":
        n = int(r.get("n") or rng.choice(COLLATZ_START))
        seq = collatz(n)
        out.update(n=n, steps=len(seq) - 1, peak=max(seq))
        fmt = {"n": n}
    elif mode == "pi":
        out.update(m=int(rng.choice([20000, 30000])))
        fmt = {"m": f"{out['m']:,}"}
    elif mode == "fibonacci":
        out.update(k=14)
        fmt = {}
    else:
        out.update(cell=8)
        fmt = {}
    hook = str(r.get("hook") or "").strip()
    if not hook or len(hook) > 60:
        opts = HOOKS[mode]
        hook = opts[int(rng.integers(len(opts)))]
    try:
        hook = hook.format(**fmt)
    except (KeyError, IndexError, ValueError):
        hook = HOOKS[mode][0].format(**{**fmt, "k": 2, "n": out.get("n", 27), "m": "20,000"})
    out["hook"] = hook
    out["explain"] = EXPLAIN[mode].format(N=out.get("N", 200), n=out.get("n"), steps=out.get("steps"),
                                          peak=f"{out.get('peak', 0):,}")
    return out


def _bg(pal):
    a, b = np.array(pal["bg"][0], np.float32), np.array(pal["bg"][1], np.float32)
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    img = (a * (1 - y) + b * y) * np.ones((1, W, 1), np.float32)
    g = np.zeros((H, W), np.float32)                                    # halka graph-paper grid
    g[::60, :] = 10
    g[:, ::60] = 10
    img += g[..., None]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))


def _ease(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def _big(d, txt, col, y=600, size=96):
    d.text((CX, y), txt, font=L.font(size), fill=col, anchor="mm", stroke_width=7, stroke_fill=(0, 0, 0))


def make(recipe):
    rc = recipe
    mode, pal = rc["mode"], PALETTES[rc["palette"]]
    A, LT, HOT = pal["accent"], pal["light"], pal["hot"]

    def setup(rng):
        s = {"bg": _bg(pal), "t": 0.0, "prog": 0.0, "full_t": None, "rng": rng, "tick": 0, "label": ""}
        if mode == "timestable":
            N = rc["N"]
            ang = -math.pi / 2 + 2 * math.pi * np.arange(N) / N
            s["pts"] = np.stack([CX + 400 * np.cos(ang), CY + 400 * np.sin(ang)], 1)
            s["k"], s["shown"], s["kint"] = 2.0, 0, 2
        elif mode == "collatz":
            s["seq"] = collatz(rc["n"])
            s["i"] = 0
            s["lv"] = math.log10(max(s["seq"]))
        elif mode == "pi":
            s["layer"] = Image.new("RGB", (W, H), (0, 0, 0))
            s["mask"] = Image.new("L", (W, H), 0)
            s["n"], s["inside"] = 0, 0
        elif mode == "fibonacci":
            fib = [1, 1]
            while len(fib) < rc["k"]:
                fib.append(fib[-1] + fib[-2])
            sq, x0, y0, x1, y1 = [(0, 0, 1, 1)], 0, 0, 1, 1
            for i, f in enumerate(fib[1:], 1):
                dr = (i - 1) % 4
                if dr == 0:
                    q = (x1, y0, x1 + f, y0 + f)
                elif dr == 1:
                    q = (x0, y1, x0 + f, y1 + f)
                elif dr == 2:
                    q = (x0 - f, y0, x0, y0 + f)
                else:
                    q = (x0, y0 - f, x0 + f, y0)
                sq.append(q)
                x0, y0, x1, y1 = min(x0, q[0]), min(y0, q[1]), max(x1, q[2]), max(y1, q[3])
            s["fib"], s["sq"], s["shown"] = fib, sq, 0.0
        else:
            cell = rc["cell"]
            n_side = int(860 // cell)
            total = n_side * n_side
            xy = np.zeros((total + 1, 2), np.int32)
            x = y = 0
            dx, dy, seg, k, n = 1, 0, 1, 0, 1
            while n <= total:                                     # Ulam: 1 beech mein, phir chakkar
                for _ in range(2):
                    for _ in range(seg):
                        if n > total:
                            break
                        xy[n] = (x, y)
                        n += 1
                        x, y = x + dx, y + dy
                    dx, dy = dy, -dx
                seg += 1
            sieve = np.ones(total + 1, bool)
            sieve[:2] = False
            for p in range(2, int(total ** 0.5) + 1):
                if sieve[p]:
                    sieve[p * p::p] = False
            s.update(xy=xy, prime=sieve, total=total, shown=1, cell=cell, nprime=0,
                     layer=Image.new("RGB", (W, H), (0, 0, 0)), mask=Image.new("L", (W, H), 0))
        return s

    def note(ev, pitch, vol=0.55, kind="hit"):
        ev.append({"pitch": float(min(1.0, max(0.0, pitch))), "vol": vol, "kind": kind})

    def step(s, dt, t):
        ev = []
        s["t"] = t
        if s["full_t"] is not None:
            return ev
        if mode == "timestable":
            N = rc["N"]
            if t < 8.0:                                            # pehle k=2: lakeerein ek-ek kar ke
                want = int(N * _ease(t / 8.0) + 0.5)
                while s["shown"] < want:
                    s["shown"] += 1
                    if s["shown"] % 5 == 0:
                        note(ev, s["shown"] / N)
                s["label"] = f"x2  |  {s['shown']} lines"
            else:
                s["shown"] = N
                u = _ease((t - 8.0) / (FINALE_T - 8.0))
                s["k"] = 2 + (rc["k1"] - 2) * u
                while s["kint"] < int(s["k"]):
                    s["kint"] += 1
                    note(ev, (s["kint"] - 2) / max(1, rc["k1"] - 2), 0.7)
                s["label"] = "each dot  ->  dot x k"
            s["prog"] = min(1.0, t / FINALE_T)
            if t >= FINALE_T:
                s["k"] = float(rc["k1"])
                s["label"] = "each dot  ->  dot x k"
                L.finale(s, t, ev)
        elif mode == "collatz":
            seq = s["seq"]
            want = min(len(seq) - 1, int((len(seq) - 1) * min(1.0, t / FINALE_T) ** 1.1))
            while s["i"] < want:
                s["i"] += 1
                note(ev, math.log10(seq[s["i"]]) / s["lv"], 0.45 + 0.3 * (seq[s["i"] - 1] % 2))
            s["prog"] = s["i"] / (len(seq) - 1)
            s["label"] = f"step {s['i']}  |  peak {max(seq[:s['i'] + 1]):,}"
            if s["i"] >= len(seq) - 1:
                s["label"] = f"Reached 1 in {len(seq) - 1} steps!"
                L.finale(s, t, ev)
        elif mode == "pi":
            m = rc["m"]
            want = int(m * min(1.0, t / FINALE_T) ** 2)
            k = want - s["n"]
            if k > 0:
                rng = s["rng"]
                p = rng.random((k, 2)) * 2 - 1
                ins = (p ** 2).sum(1) <= 1
                dl, dm = ImageDraw.Draw(s["layer"]), ImageDraw.Draw(s["mask"])
                for (x, y), i in zip(p, ins):
                    px, py = CX + x * 392, CY + y * 392
                    c = A if i else HOT
                    dl.ellipse([px - 3, py - 3, px + 3, py + 3], fill=c)
                    dm.ellipse([px - 3, py - 3, px + 3, py + 3], fill=255)
                before = s["n"] // 400
                s["n"] += k
                s["inside"] += int(ins.sum())
                for _ in range(s["n"] // 400 - before):
                    est = 4 * s["inside"] / s["n"]
                    note(ev, 1 - min(1.0, abs(est - math.pi) * 8))
            s["prog"] = s["n"] / m
            s["label"] = f"{s['n']:,} dots"
            if s["n"] >= m:
                s["label"] = f"{m:,} random dots"
                L.finale(s, t, ev)
        elif mode == "fibonacci":
            n = len(s["sq"])
            old = int(s["shown"])
            s["shown"] = min(float(n), n * min(1.0, t / FINALE_T) ** 0.9)
            for i in range(old, int(s["shown"])):
                note(ev, i / n, 0.7)
            if int(s["shown"] * 3) != int((s["shown"] - 0.02) * 3):
                note(ev, (s["shown"] % 1), 0.3, "tick")
            s["prog"] = s["shown"] / n
            i = max(1, min(n - 1, int(s["shown"])))
            s["label"] = f"{s['fib'][i]} / {s['fib'][i - 1]} = {s['fib'][i] / s['fib'][i - 1]:.5f}"
            if s["shown"] >= n:
                s["label"] = "Golden ratio  1.61803..."
                L.finale(s, t, ev)
        else:
            total = s["total"]
            want = int(total * min(1.0, t / FINALE_T) ** 1.25)
            if want > s["shown"]:
                dl, dm = ImageDraw.Draw(s["layer"]), ImageDraw.Draw(s["mask"])
                c = s["cell"]
                for n in range(s["shown"] + 1, want + 1):
                    x, y = s["xy"][n]
                    px, py = CX + x * c, CY - y * c
                    if s["prime"][n]:
                        s["nprime"] += 1
                        s["recent"] = (s.get("recent") or [])[-39:] + [(px, py)]
                        col = L.hsv((n / total * 0.8) % 1, 0.65, 1.0)
                        dl.rectangle([px - c * 0.42, py - c * 0.42, px + c * 0.42, py + c * 0.42], fill=col)
                        dm.rectangle([px - c * 0.42, py - c * 0.42, px + c * 0.42, py + c * 0.42], fill=255)
                        if s["nprime"] % 12 == 0:
                            note(ev, (s["nprime"] % 60) / 60, 0.4)
                    else:
                        dl.point((px, py), fill=(70, 70, 90))
                        dm.point((px, py), fill=255)
                s["shown"] = want
            s["prog"] = s["shown"] / total
            s["label"] = f"{s['shown']:,} numbers  |  {s['nprime']:,} primes"
            if s["shown"] >= total:
                s["label"] = f"{s['nprime']:,} primes... see the lines?"
                L.finale(s, t, ev)
        return ev

    def progress(s):
        return float(s["prog"])

    def draw(s, img, d, t, hud=True):
        img.paste(s["bg"])
        glow = s["full_t"] is not None
        if mode == "timestable":
            P, N = s["pts"], rc["N"]
            d.ellipse([CX - 404, CY - 404, CX + 404, CY + 404], outline=L.dark(A, 0.6), width=3)
            k = s["k"]
            for i in range(s["shown"]):
                j = (i * k) % N
                j0, fr = int(j), j - int(j)
                x2 = P[j0][0] * (1 - fr) + P[(j0 + 1) % N][0] * fr
                y2 = P[j0][1] * (1 - fr) + P[(j0 + 1) % N][1] * fr
                col = L.hsv((i / N * 0.7 + (k - 2) * 0.03 + (t * 0.05 if glow else 0)) % 1, 0.7, 1.0)
                d.line([(P[i][0], P[i][1]), (x2, y2)], fill=col, width=2)
            for i in range(0, N, 2):
                d.ellipse([P[i][0] - 3, P[i][1] - 3, P[i][0] + 3, P[i][1] + 3], fill=LT)
        elif mode == "collatz":
            seq, i = s["seq"], s["i"]
            x0, x1, y0, y1 = 130, 950, 1500, 700
            d.line([(x0, y0), (x1, y0)], fill=L.dark(LT, 0.5), width=3)
            d.line([(x0, y0), (x0, y1 - 20)], fill=L.dark(LT, 0.5), width=3)
            n = len(seq) - 1
            pts = [(x0 + (x1 - x0) * k / n, y0 - (y0 - y1) * math.log10(v) / s["lv"]) for k, v in enumerate(seq[:i + 1])]
            for k in range(1, len(pts)):
                col = HOT if seq[k] > seq[k - 1] else A
                d.line([pts[k - 1], pts[k]], fill=col, width=5)
            px, py = pts[-1]
            r = 14 + 6 * math.sin(t * 10)
            d.ellipse([px - r, py - r, px + r, py + r], fill=LT, outline=HOT if seq[i] % 2 else A, width=4)
            pk = int(np.argmax(seq[:i + 1]))
            if pk > 0:
                d.text((pts[pk][0], pts[pk][1] - 34), f"{seq[pk]:,}", font=L.font(36), fill=HOT, anchor="mm",
                       stroke_width=4, stroke_fill=(0, 0, 0))
        elif mode in ("pi", "primes"):
            if mode == "pi":
                d.rectangle([CX - 396, CY - 396, CX + 396, CY + 396], outline=L.dark(LT, 0.7), width=4)
                d.ellipse([CX - 396, CY - 396, CX + 396, CY + 396], outline=LT, width=4)
            img.paste(s["layer"], (0, 0), s["mask"])
            if mode == "primes" and s["full_t"] is None:              # abhi kaunsa number likh rahe (chamakta ghera)
                h = s["cell"] * 0.75
                for px, py in s.get("recent") or []:                 # naye prime thodi der safed chamakte
                    d.rectangle([px - h, py - h, px + h, py + h], fill=(255, 255, 255))
                x, y = s["xy"][s["shown"]]
                px, py = CX + x * s["cell"], CY - y * s["cell"]
                r = 16 + 6 * math.sin(t * 14)
                d.ellipse([px - r, py - r, px + r, py + r], outline=HOT, width=4)
            if mode == "pi":
                d.ellipse([CX - 394, CY - 394, CX + 394, CY + 394], outline=LT, width=3)
        else:                                                       # fibonacci
            sq, shown = s["sq"], s["shown"]
            k = max(1, int(math.ceil(shown)))
            bx0 = min(q[0] for q in sq[:k]); by0 = min(q[1] for q in sq[:k])
            bx1 = max(q[2] for q in sq[:k]); by1 = max(q[3] for q in sq[:k])
            if k < len(sq):                                          # agla square aate hi camera dheere peeche
                q = sq[k]
                fr = _ease(min(1.0, (shown - int(shown)) * 2.5))
                bx0 = bx0 + (min(bx0, q[0]) - bx0) * fr; by0 = by0 + (min(by0, q[1]) - by0) * fr
                bx1 = bx1 + (max(bx1, q[2]) - bx1) * fr; by1 = by1 + (max(by1, q[3]) - by1) * fr
            sc = min(820 / (bx1 - bx0), 820 / (by1 - by0))
            mx, my = (bx0 + bx1) / 2, (by0 + by1) / 2

            def tx(x, y):
                return CX + (x - mx) * sc, CY - (y - my) * sc

            for i, q in enumerate(sq[:k + 1] if k < len(sq) else sq):
                a = 1.0 if i < int(shown) else _ease((shown - int(shown) - 0.3) / 0.7)
                if a <= 0.01:
                    continue
                (ax, ay), (bx, by) = tx(q[0], q[3]), tx(q[2], q[1])
                col = L.hsv((i * 0.085) % 1, 0.55, 0.35 + 0.25 * a)
                d.rectangle([ax, ay, bx, by], fill=col, outline=LT, width=3)
                side = bx - ax
                if side > 46:
                    d.text(((ax + bx) / 2, (ay + by) / 2), str(s["fib"][i]), font=L.font(int(min(90, side * 0.35))),
                           fill=(255, 255, 255), anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0))
            arc = []                                                 # golden spiral: har square mein chauthai gola
            for i, q in enumerate(sq):
                part = 1.0 if i < int(shown) else (shown - int(shown) if i == int(shown) else 0)
                if part <= 0:
                    break
                f = q[2] - q[0]
                dr = (i - 1) % 4 if i else 3
                cx_, cy_, a0 = {0: (q[0], q[1], 90), 1: (q[2], q[1], 180), 2: (q[2], q[3], 270),
                                3: (q[0], q[3], 0)}[dr]
                for j in range(int(18 * part) + 1):
                    an = math.radians(a0 - 90 * j / 18)
                    arc.append(tx(cx_ + f * math.cos(an), cy_ + f * math.sin(an)))
            if len(arc) > 1:
                d.line(arc, fill=HOT, width=7, joint="curve")
        if hud:
            hud_draw(s, d, t)

    def hud_draw(s, d, t):
        if mode == "timestable":
            _big(d, f"x {s['k']:.1f}" if s["full_t"] is None else f"x {rc['k1']}", LT)
        elif mode == "collatz":
            _big(d, f"{s['seq'][s['i']]:,}", HOT if s["seq"][s["i"]] % 2 else LT, size=110)
        elif mode == "pi":
            est = 4 * s["inside"] / max(1, s["n"])
            _big(d, f"π ≈ {est:.4f}", LT)
            if s["full_t"] is not None:
                d.text((CX, 1530), f"real π = 3.14159...", font=L.font(48), fill=HOT, anchor="mm", stroke_width=5,
                       stroke_fill=(0, 0, 0))
        elif mode == "primes" and s["full_t"] is not None:
            d.text((CX, 1530), "Ulam spiral (1963) — still a mystery", font=L.font(42), fill=HOT, anchor="mm",
                   stroke_width=5, stroke_fill=(0, 0, 0))
        L.hud(d, s["prog"], A, LT, s["label"])

    def done(s, t):
        return L.is_done(s, t, 3.2)

    draw.hud = hud_draw
    return setup, step, draw, done, progress


def code_for(recipe):
    import json
    rc = json.dumps(recipe, ensure_ascii=True)
    trails = {"timestable": 0.25, "collatz": 0.0, "pi": 0.0, "fibonacci": 0.2, "primes": 0.0}[recipe["mode"]]
    cta = {"collatz": "Which number should I try next? Comment!", "pi": "Did you know this trick? Comment!",
           "timestable": "Which number next? Comment!", "fibonacci": "Where have you seen this spiral? Comment!",
           "primes": "Can you explain the lines? Comment!"}[recipe["mode"]]
    return (f"import json\nimport mathkit as K\n\nRECIPE = json.loads({rc!r})\nTITLE = RECIPE['hook']\n"
            f"TRAILS = {trails}\nCTA = {cta!r}\nsetup, step, draw, done, progress = K.make(RECIPE)\n")
