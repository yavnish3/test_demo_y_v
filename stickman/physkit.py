"""Real Physics — pymunk (asli 2D rigid-body physics) wali sims.

simkit ki takkar haath se likhi hai (sirf gol balls). Yahan pymunk: girna, phisalna, ghoomna, joint — sab asli.
sim_runner contract: setup(rng) / step(s, dt, t) -> events / draw(s, img, d, t, hud=True) / done / progress.

MODES:
  plinko     kaanton ke beech balls girti hain -> neeche ghanti (bell curve) banti hai
  dominoes   har domino pichhle se 1.3x bada — chhota sa domino aakhir mein daitya ko gira deta hai
  wrecking   jhoolta bhaari gola blocks ki minaar todta hai — kitne vaar mein?
  pendulum   15 pendulum, alag lambai — lehar, saanp, aur 20s baad sab phir ek line mein
"""
import math

import numpy as np
import pymunk

import simlib as L

W, H = L.W, L.H
CX = 540.0
MODES = ["plinko", "dominoes", "wrecking", "pendulum"]
FINALE_T = 20.0

PALETTES = {
    "neon": {"accent": (80, 220, 255), "light": (215, 245, 255), "hot": (255, 90, 170), "bg": ((6, 10, 24), (20, 10, 44))},
    "lava": {"accent": (255, 140, 50), "light": (255, 232, 205), "hot": (255, 230, 90), "bg": ((20, 6, 8), (44, 12, 18))},
    "mint": {"accent": (60, 240, 170), "light": (215, 255, 240), "hot": (255, 120, 160), "bg": ((4, 18, 16), (10, 30, 34))},
    "candy": {"accent": (255, 110, 200), "light": (255, 225, 245), "hot": (120, 220, 255), "bg": ((22, 8, 30), (40, 14, 54))},
}
HOOKS = {
    "plinko": ["Will {n} balls make a bell curve?", "Pure chance... or a perfect curve?", "Watch randomness draw a shape"],
    "dominoes": ["Each domino is 1.3x bigger... watch the last one", "A tiny domino vs a GIANT one",
                 "Can a tiny domino topple one 50x bigger?"],
    "wrecking": ["How many hits to destroy the tower?", "Wrecking ball vs {n} blocks", "Will the tower survive?"],
    "pendulum": ["15 pendulums... wait for it", "Different lengths, same start — watch", "This pendulum wave is hypnotic"],
}
EXPLAIN = {
    "plinko": "Every ball bounces left or right at each peg by pure chance, yet together they pile into a bell curve "
              "(the normal distribution). Real 2D physics, nothing faked.",
    "dominoes": "Each domino is 1.3 times bigger than the one before. A falling domino can knock over one about 1.5x "
                "its size, so the energy grows down the line until a tiny push topples a giant.",
    "wrecking": "A heavy ball on a rope swings into a tower of blocks. Every block is simulated with real gravity, "
                "friction and momentum.",
    "pendulum": "Each pendulum is a little shorter, so it swings a little faster. They drift apart into waves and "
                "snakes, then all line up again after exactly 20 seconds.",
}
TAGS = {
    "plinko": ["galton board", "bell curve", "plinko", "normal distribution", "probability"],
    "dominoes": ["domino effect", "domino chain reaction", "giant domino", "dominoes", "chain reaction"],
    "wrecking": ["wrecking ball", "tower collapse", "destruction physics", "block tower", "physics destruction"],
    "pendulum": ["pendulum wave", "pendulum", "hypnotic", "physics demo", "harmonic motion"],
}
COMMON_TAGS = ["physics simulation", "real physics", "satisfying", "oddly satisfying", "physics", "simulation",
               "satisfying video", "science", "asmr"]


def normalize(r, rng):
    r = dict(r or {})
    mode = r.get("mode") if r.get("mode") in MODES else MODES[int(rng.integers(len(MODES)))]
    pal = r.get("palette") if r.get("palette") in PALETTES else list(PALETTES)[int(rng.integers(len(PALETTES)))]
    out = {"kit": "phys", "mode": mode, "palette": pal}
    if mode == "plinko":
        out["n"] = 240
    elif mode == "dominoes":
        out["n"] = 16
    elif mode == "wrecking":
        out["n"] = 7 * 9
    else:
        out["n"] = 15
    hook = str(r.get("hook") or "").strip()
    if not hook or len(hook) > 60:
        hook = HOOKS[mode][int(rng.integers(len(HOOKS[mode])))]
    try:
        hook = hook.format(n=out["n"])
    except (KeyError, IndexError, ValueError):
        hook = HOOKS[mode][0].format(n=out["n"])
    out["hook"] = hook
    out["explain"] = EXPLAIN[mode]
    return out


def _bg(pal):
    from PIL import Image
    a, b = np.array(pal["bg"][0], np.float32), np.array(pal["bg"][1], np.float32)
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    img = (a * (1 - y) + b * y) * np.ones((1, W, 1), np.float32)
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))


def _seg(space, a, b, r=4, e=0.3, f=0.6):
    s = pymunk.Segment(space.static_body, a, b, r)
    s.elasticity, s.friction = e, f
    space.add(s)
    return s


def make(recipe):
    rc = recipe
    mode, pal = rc["mode"], PALETTES[rc["palette"]]
    A, LT, HOT = pal["accent"], pal["light"], pal["hot"]

    def setup(rng):
        sp = pymunk.Space()
        sp.iterations = 25
        s = {"bg": _bg(pal), "sp": sp, "rng": rng, "ev": [], "last_ev": -1.0, "t": 0.0, "prog": 0.0, "full_t": None,
             "label": ""}

        def hit(arb, space, data):
            if not arb.is_first_contact:
                return
            imp = arb.total_impulse.length
            if imp < s.get("imp_min", 60) or s["t"] - s["last_ev"] < 0.03:
                return
            s["last_ev"] = s["t"]
            y = arb.contact_point_set.points[0].point_a.y if arb.contact_point_set.points else 1000
            s["ev"].append({"pitch": float(min(1.0, max(0.0, 1 - (y - 520) / 1000))),
                            "vol": float(min(1.0, 0.25 + imp / s.get("imp_ref", 2500))), "kind": "hit"})

        sp.on_collision(post_solve=hit)

        if mode == "plinko":
            sp.gravity = (0, 1500)
            sp.damping = 0.6                                       # hawa ka halka rukaav

            def kick(arb, space, data):                            # har kaanta: 50-50 baayein ya daayein (asli Galton)
                b = arb.shapes[0].body
                side = 1 if s["rng"].random() < 0.5 else -1
                b.velocity = (side * 130.0, max(60.0, b.velocity.y * 0.35))

            sp.on_collision(1, 2, begin=kick)

            def air(arb, space, data):                             # kaanton ke beech balls aapas mein na takrayein
                if min(arb.shapes[0].body.position.y, arb.shapes[1].body.position.y) < s["bin_top"] - 10:
                    arb.process_collision = False

            sp.on_collision(1, 1, pre_solve=air)
            rows, gap = 14, 54
            s["imp_min"], s["imp_ref"] = 25, 900
            pegs = []
            for r_ in range(rows):
                for k in range(r_ + 3):
                    x = CX + (k - (r_ + 2) / 2) * gap
                    y = 640 + r_ * gap * 0.82
                    c = pymunk.Circle(sp.static_body, 6, (x, y))
                    c.elasticity, c.friction = 0.15, 0.05
                    c.collision_type = 2
                    sp.add(c)
                    pegs.append((x, y))
            s["pegs"] = pegs
            top = 640 + rows * gap * 0.82 + 20
            s["bin_top"], s["floor"] = top, 1545
            nb = rows + 3
            s["bins_x"] = [CX + (k - nb / 2) * gap for k in range(nb + 1)]
            for x in s["bins_x"]:
                _seg(sp, (x, top + 10), (x, s["floor"]), 3, 0.1, 0.4)
            _seg(sp, (s["bins_x"][0], s["floor"]), (s["bins_x"][-1], s["floor"]), 5, 0.1, 0.6)
            _seg(sp, (s["bins_x"][0], 560), (s["bins_x"][0], s["floor"]), 4)              # deewarein
            _seg(sp, (s["bins_x"][-1], 560), (s["bins_x"][-1], s["floor"]), 4)
            _seg(sp, (s["bins_x"][0], 560), (CX - 40, 600), 4)                            # keep (funnel)
            _seg(sp, (s["bins_x"][-1], 560), (CX + 40, 600), 4)
            s["balls"], s["spawned"] = [], 0
        elif mode == "dominoes":
            sp.gravity = (0, 650)
            s["imp_min"], s["imp_ref"] = 4, 400
            ground = 1450.0
            _seg(sp, (-4000, ground), (40000, ground), 6, 0.0, 0.9)
            s["ground"], s["doms"] = ground, []
            x, h = 0.0, 14.0
            for i in range(rc["n"]):
                w = h * 0.2
                b = pymunk.Body(w * h * 0.01, pymunk.moment_for_box(w * h * 0.01, (w, h)))
                b.position = (x + w / 2, ground - h / 2 - 1)
                sh = pymunk.Poly.create_box(b, (w, h), radius=0.3)
                sh.friction, sh.elasticity = 0.7, 0.0
                sp.add(b, sh)
                s["doms"].append((b, sh, w, h))
                x += w + h * 0.48
                h *= 1.3
            s["fallen"], s["pushed"] = 0, False
            s["cam"] = [s["doms"][0][0].position.x + 40, ground - 60, 6.0]
        elif mode == "wrecking":
            sp.gravity = (0, 1400)
            s["imp_min"], s["imp_ref"] = 200, 9000
            ground = 1520.0
            _seg(sp, (90, ground), (990, ground), 6, 0.1, 0.9)
            _seg(sp, (90, 1390), (90, ground), 6, 0.2)          # baayein neechi deewar: gola upar se aata hai
            _seg(sp, (990, 520), (990, ground), 6, 0.2)
            bw, bh, cols, rows = 62, 34, 7, 9
            x0 = 700 - cols * bw / 2
            s["blocks"] = []
            for r_ in range(rows):
                for c_ in range(cols):
                    b = pymunk.Body(1.0, pymunk.moment_for_box(1.0, (bw - 2, bh - 2)))
                    b.position = (x0 + c_ * bw + bw / 2 + (bw / 2 if r_ % 2 else 0) * 0, ground - bh / 2 - r_ * bh)
                    sh = pymunk.Poly.create_box(b, (bw - 2, bh - 2), radius=1)
                    sh.friction, sh.elasticity = 0.8, 0.05
                    sp.add(b, sh)
                    s["blocks"].append((b, sh, b.position.y))
            piv, rope = (400.0, 500.0), 850.0                    # lambi rassi: sabse neeche gola minaar ke beech
            a0 = math.radians(62)
            ball = pymunk.Body(110, pymunk.moment_for_circle(110, 0, 58))
            ball.position = (piv[0] - rope * math.sin(a0), piv[1] + rope * math.cos(a0))
            bs = pymunk.Circle(ball, 58)
            bs.friction, bs.elasticity = 0.5, 0.2
            j = pymunk.PinJoint(sp.static_body, ball, piv, (0, 0))
            s["ball"], s["piv"], s["hold"] = ball, piv, True
            s["ball_parts"] = (ball, bs, j)
            s["hits"], s["last_hit"] = 0, -9.0
        else:
            s["n"], s["G"] = rc["n"], FINALE_T
            s["T"] = [FINALE_T / (12 + k) for k in range(rc["n"])]
            s["amp"], s["sign"] = 0.55, [1] * rc["n"]
            s["trail"] = [[] for _ in range(rc["n"])]
        return s

    def step(s, dt, t):
        s["t"] = t
        sp = s["sp"]
        if mode == "plinko":
            n = rc["n"]
            want = min(n, int(max(0.0, t - 0.6) / 14.0 * n))
            while s["spawned"] < want:
                k = s["spawned"]
                b = pymunk.Body(1, pymunk.moment_for_circle(1, 0, 8))
                b.position = (CX + float(s["rng"].normal(0, 2)), 585)
                c = pymunk.Circle(b, 8)
                c.elasticity, c.friction = 0.0, 0.05
                c.collision_type = 1
                sp.add(b, c)
                s["balls"].append((b, L.hsv((k / n * 0.85) % 1, 0.7, 1.0)))
                s["spawned"] += 1
            sp.step(dt)
            landed = sum(1 for b, _ in s["balls"] if b.position.y > s["bin_top"] + 20)
            s["prog"] = landed / n
            s["label"] = f"{landed} / {n} landed"
            if s["full_t"] is None and s["spawned"] >= n and (landed >= n - 2 or t > FINALE_T + 4):
                s["label"] = "The bell curve!"
                L.finale(s, t, s["ev"])
        elif mode == "dominoes":
            if not s["pushed"] and t > 1.5:
                b, _, w, h = s["doms"][0]
                b.apply_impulse_at_local_point((b.mass * 90, 0), (0, -h * 0.4))
                s["pushed"] = True
            sp.step(dt)
            fallen = sum(1 for b, _, _, _ in s["doms"] if abs(b.angle) > 0.5)
            s["fallen"] = fallen
            s["prog"] = fallen / rc["n"]
            last = s["doms"][-1]
            ratio = last[3] / s["doms"][0][3]
            s["label"] = f"domino {min(rc['n'], fallen + 1)} / {rc['n']}"
            if s["full_t"] is None and abs(last[0].angle) > 1.35:
                s["label"] = f"The last one is {ratio:.0f}x bigger!"
                L.finale(s, t, s["ev"])
            if s["full_t"] is None and t > 34:
                L.finale(s, t, s["ev"])
        elif mode == "wrecking":
            if s["hold"] and t > 1.2:
                sp.add(*s["ball_parts"])
                s["hold"] = False
            sp.step(dt)
            bl = s["ball"]
            if not s["hold"] and bl.position.x > 480 and bl.velocity.x > 300 and t - s["last_hit"] > 1.2:
                s["hits"] += 1
                s["last_hit"] = t
            moved = sum(1 for b, _, y0 in s["blocks"] if abs(b.position.y - y0) > 30 or abs(b.angle) > 0.6)
            s["prog"] = min(1.0, moved / (0.85 * len(s["blocks"])))
            s["label"] = f"hits: {s['hits']}  |  {moved} blocks down"
            if not s["hold"] and s["full_t"] is None and bl.position.x < s["piv"][0] and bl.velocity.x > 0:
                bl.apply_force_at_local_point((bl.mass * 1500, 0), (0, 0))   # jhoola: har swing pe dhakka
            if s["full_t"] is None and ((s["prog"] >= 1.0 and t > 12) or t > FINALE_T + 6):
                s["label"] = (f"Destroyed in {max(1, s['hits'])} hits!" if s["prog"] >= 1.0
                              else f"It survived {s['hits']} hits!")
                L.finale(s, t, s["ev"])
        else:
            t = s["teff"] = t if t <= FINALE_T else FINALE_T + (t - FINALE_T) * 0.04   # sync ke baad slow-mo
            for k in range(s["n"]):
                sg = 1 if math.sin(2 * math.pi * t / s["T"][k]) >= 0 else -1
                if sg != s["sign"][k]:
                    s["sign"][k] = sg
                    if t > 0.1:
                        s["ev"].append({"pitch": k / (s["n"] - 1), "vol": 0.45, "kind": "hit"})
            s["prog"] = min(1.0, t / FINALE_T)
            s["label"] = f"{min(t, FINALE_T):4.1f}s / {FINALE_T:.0f}s"
            if s["full_t"] is None and t >= FINALE_T:
                s["label"] = "All in sync again!"
                L.finale(s, t, s["ev"])
        ev, s["ev"] = s["ev"], []
        return ev

    def progress(s):
        return float(s["prog"])

    def draw(s, img, d, t, hud=True):
        img.paste(s["bg"])
        if mode == "plinko":
            xs = s["bins_x"]
            for x in xs:
                d.line([(x, s["bin_top"] + 10), (x, s["floor"])], fill=L.dark(LT, 0.55), width=4)
            d.line([(xs[0], s["floor"]), (xs[-1], s["floor"])], fill=LT, width=8)
            d.line([(xs[0], 560), (xs[0], s["floor"])], fill=L.dark(LT, 0.7), width=6)
            d.line([(xs[-1], 560), (xs[-1], s["floor"])], fill=L.dark(LT, 0.7), width=6)
            d.line([(xs[0], 560), (CX - 40, 600)], fill=L.dark(LT, 0.7), width=6)
            d.line([(xs[-1], 560), (CX + 40, 600)], fill=L.dark(LT, 0.7), width=6)
            for x, y in s["pegs"]:
                d.ellipse([x - 6, y - 6, x + 6, y + 6], fill=A)
            for b, c in s["balls"]:
                x, y = b.position
                d.ellipse([x - 8, y - 8, x + 8, y + 8], fill=c)
            if s["full_t"] is not None:                          # asli ghanti (normal curve) upar se
                u = min(1.0, (t - s["full_t"]) / 0.8)
                n_rows = len(xs) - 1
                mu, sd = CX, 54 * math.sqrt((n_rows - 3 + 2) / 4)
                cnt = len(s["balls"])
                peak = cnt * 54 / (sd * math.sqrt(2 * math.pi))
                pts = []
                for x in range(int(xs[0]), int(xs[-1]) + 1, 6):
                    hgt = peak * math.exp(-0.5 * ((x - mu) / sd) ** 2) * 16 / 3.1 * u
                    pts.append((x, s["floor"] - 6 - hgt))
                d.line(pts, fill=HOT, width=7, joint="curve")
        elif mode == "dominoes":
            doms = s["doms"]
            k = min(len(doms) - 1, s["fallen"] + 1)
            tgt_x = doms[k][0].position.x
            tgt_h = doms[k][3]
            vis_w = max(tgt_h * 2.6, 60)
            cam = s["cam"]
            zoom = 860 / vis_w
            cam[0] += (tgt_x - tgt_h * 0.4 - cam[0]) * 0.06
            cam[2] += (zoom - cam[2]) * 0.05
            if s["full_t"] is not None:
                allw = doms[-1][0].position.x + doms[-1][3] - doms[0][0].position.x
                cam[0] += ((doms[0][0].position.x + allw / 2) - cam[0]) * 0.05
                cam[2] += (860 / allw - cam[2]) * 0.05
            z = cam[2]

            def tx(p):
                return CX + (p[0] - cam[0]) * z, 1450 - (s["ground"] - p[1]) * z

            d.rectangle([0, 1450, W, 1560], fill=L.dark(A, 0.25))
            d.line([(0, 1450), (W, 1450)], fill=LT, width=5)
            for i, (b, sh, w, h) in enumerate(doms):
                pts = [tx(b.local_to_world(v)) for v in sh.get_vertices()]
                if max(p[0] for p in pts) < -50 or min(p[0] for p in pts) > W + 50:
                    continue
                col = L.hsv((i / len(doms) * 0.8) % 1, 0.65, 1.0)
                d.polygon(pts, fill=col, outline=(20, 20, 30))
            img.paste(s["bg"].crop((0, 0, 96, H)), (0, 0))              # frame: kinare saaf (play area ke andar)
            img.paste(s["bg"].crop((984, 0, W, H)), (984, 0))
            d.rectangle([96, 520, 984, 1560], outline=L.dark(LT, 0.6), width=4)
        elif mode == "wrecking":
            d.line([(90, 1520), (990, 1520)], fill=LT, width=8)
            d.line([(90, 1390), (90, 1520)], fill=L.dark(LT, 0.5), width=6)
            d.line([(990, 520), (990, 1520)], fill=L.dark(LT, 0.5), width=6)
            for i, (b, sh, _) in enumerate(s["blocks"]):
                pts = [b.local_to_world(v) for v in sh.get_vertices()]
                col = L.hsv(((i // 7) / 9 * 0.7) % 1, 0.6, 0.95)
                d.polygon(pts, fill=col, outline=(15, 15, 25))
            bl, piv = s["ball"], s["piv"]
            bx, by = bl.position
            d.line([piv, (bx, by)], fill=LT, width=5)
            d.ellipse([piv[0] - 10, piv[1] - 10, piv[0] + 10, piv[1] + 10], fill=LT)
            d.ellipse([bx - 58, by - 58, bx + 58, by + 58], fill=(70, 72, 84), outline=HOT, width=6)
            d.ellipse([bx - 30, by - 36, bx - 8, by - 14], fill=(140, 142, 160))
        else:
            rows = s["n"]
            top, bot = 640, 1470
            d.line([(CX, top - 40), (CX, bot + 40)], fill=L.dark(LT, 0.35), width=3)
            for k in range(rows):
                y = top + (bot - top) * k / (rows - 1)
                th = s["amp"] * math.cos(2 * math.pi * s.get("teff", t) / s["T"][k])
                x = CX + 400 * math.sin(th) / math.sin(s["amp"])
                tr = s["trail"][k]
                tr.append((x, y))
                del tr[:-10]
                col = L.hsv((k / rows * 0.85) % 1, 0.7, 1.0)
                for j in range(1, len(tr)):
                    d.line([tr[j - 1], tr[j]], fill=L.dark(col, 0.25 + 0.06 * j), width=6)
                d.line([(CX, y), (x, y)], fill=L.dark(col, 0.4), width=2)
                d.ellipse([x - 22, y - 22, x + 22, y + 22], fill=col, outline=(255, 255, 255), width=3)
        if hud:
            hud_draw(s, d, t)

    def hud_draw(s, d, t):
        L.hud(d, s["prog"], A, LT, s["label"])

    def done(s, t):
        return L.is_done(s, t, 3.2)

    draw.hud = hud_draw
    return setup, step, draw, done, progress


def code_for(recipe):
    import json
    rc = json.dumps(recipe, ensure_ascii=True)
    trails = {"plinko": 0.3, "dominoes": 0.0, "wrecking": 0.35, "pendulum": 0.0}[recipe["mode"]]
    cta = {"plinko": "Which bin would your ball land in? Comment!", "dominoes": "How many dominoes to topple a building? Comment!",
           "wrecking": "How many hits did you guess? Comment!", "pendulum": "Did you wait for the sync? Comment!"}[recipe["mode"]]
    return (f"import json\nimport physkit as K\n\nRECIPE = json.loads({rc!r})\nTITLE = RECIPE['hook']\n"
            f"TRAILS = {trails}\nCTA = {cta!r}\nsetup, step, draw, done, progress = K.make(RECIPE)\n")
