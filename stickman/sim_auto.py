"""AI-likhit satisfying simulation Shorts — har video ka concept, logic, animation, design AI khud sochta
aur Python code likhta hai. Teen alag step (GitHub Actions mein alag-alag, taaki AI code ke paas secrets na hon):

    python stickman/sim_auto.py recent    # Drive se purane SIM titles -> work/recent.json      (Drive token)
    python stickman/sim_auto.py write     # AI: concept + code + title/tags  -> work/sim.py, work/meta.json  (sirf AI key)
    python stickman/sim_auto.py render    # code chalao (bina kisi secret)   -> work/final.mp4
    python stickman/sim_auto.py publish   # Drive pe upload + CSV row (SIM0001...)  (Drive token)
    python stickman/sim_auto.py local     # teeno ek saath, Drive ke bina (test)
"""
import ast
import json
import os
import random
import re
import subprocess
import sys
import time
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
WORK = HERE / "work"
EXAMPLE = HERE / "sim_examples" / "sword_split.py"
TEMPLATE = HERE / "sim_examples" / "template.py"
TAGS = ["satisfying", "oddly satisfying", "physics simulation", "asmr", "simulation", "satisfying video",
        "satisfying shorts", "relaxing", "mesmerizing", "physics"]
FALLBACK_DESC = [
    "Watch what happens when it's full... 💥", "Wait for the ending 🤯", "It gets crazy at the end 😳",
    "The ending is so satisfying 💥", "How long until it explodes? 👀",
]


def fallback_files():
    """sim_examples/ ke saare backup concepts (template ke alawa) — 20 alag mechanics."""
    return sorted(f for f in (HERE / "sim_examples").glob("*.py") if f.name != "template.py")
MECHANICS = [
    "a black hole / vortex that pulls and absorbs objects and grows", "lasers or light beams reflecting off mirrors",
    "magnets attracting/repelling objects into patterns", "an object that grows on every bounce",
    "gravity direction flips or rotates every few seconds", "plinko pegs sorting balls into buckets",
    "chain reaction where one hit triggers others", "fireworks: colliding particles burst into sparks",
    "two colour teams; touching converts the other team's colour", "planets/orbits that collide and merge",
    "a rotating gap: objects escape the arena and each escape spawns two more",
    "a ball leaves a paint trail and slowly paints the whole arena", "string art: lines connect every wall hit",
    "pendulum wave / synced oscillators", "falling sand/pixels building a picture",
    "a snake/chain of balls that grows by eating dots", "a spinning spiral that launches objects outward",
    "objects stack/pile up until the arena overflows", "a shockwave that pushes everything outward each beat",
    "bubbles that merge into bigger bubbles", "dominoes/blocks toppling in sequence",
]
PREFIX = "SIM"
SEED = int(os.environ.get("SIM_SEED") or (int(time.time()) % 100000))
# "Guess the song": har takkar pe in public-domain dhuno ka agla note (semitone, C=0)
_N = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}


def _mel(s):
    out = []
    for tok in s.split():
        o = tok.count("'") * 12 - tok.count(",") * 12
        out.append(_N[tok.strip("',")] + o)
    return out


SONGS = {
    "Twinkle Twinkle Little Star": _mel("C C G G A A G F F E E D D C G G F F E E D G G F F E E D C C G G A A G F F E E D D C"),
    "Ode to Joy": _mel("E E F G G F E D C C D E E D D E E F G G F E D C C D E D C C D D E C D E F E C D E F E D C D G,"),
    "Fur Elise": _mel("E' D#' E' D#' E' B D' C' A C E A B E G# B C' E E' D#' E' D#' E' B D' C' A C E A B E C' B A"),
    "Jingle Bells": _mel("E E E E E E E G C D E F F F F F E E E E D D E D G E E E E E E E G C D E F F F F F E E E G G F D C"),
    "Happy Birthday": _mel("G, G, A, G, C B, G, G, A, G, D C G, G, G E C B, A, F F E C D C"),
    "Mary Had a Little Lamb": _mel("E D C D E E E D D D E G G E D C D E E E E D D E D C"),
    "Brahms Lullaby": _mel("E E G E E G E G C' B A A G D E F D D E F D F B A G B C'"),
}
SONG_RATIO = float(os.environ.get("SIM_SONG_RATIO", "1.0") or 1.0)     # 1.0 = har video "Guess the song"
SONG = random.Random(SEED).choice(list(SONGS)) if random.Random(SEED + 1).random() < SONG_RATIO else None
FPS = int(os.environ.get("SIM_FPS", "60") or 60)
RECIPES_FILE = "sim_recipes.json"           # Drive pe: har SIM video ka recipe (kaunsa rule chala, kaunsa nahi)
SR = 44100

IDEAS = [
    "rotating blade/sword inside a ring splitting balls", "black hole that swallows balls and grows",
    "laser beams bouncing off mirrors", "balls escaping through a rotating gap in nested rings",
    "magnet pulling iron balls into a pattern", "gravity flips every few seconds", "chain reaction dominoes",
    "colour-mixing paint balls", "pixels falling to build an image", "spinning spiral that launches balls",
    "maze with a ball that leaves a trail", "ball that grows each bounce until it fills the box",
    "duplicate on every hit with a speed-up", "fireworks from colliding particles", "pendulum wave",
    "orbiting planets that collide and merge", "sand/particles pouring and forming a heart",
    "bouncing ball draws a polygon with its path", "two teams of balls battle, colours convert on contact",
    "hexagon arena shrinking over time", "balls racing through pegs (plinko) into buckets",
    "string art from a ball connecting wall hits", "water-like particle fluid filling a shape",
    "rainbow snake chasing food", "shockwave pushes balls outward then they return",
]

ARENAS = ["square box", "hexagon", "triangle", "heart shape", "star shape", "glass jar / bottle", "spiral track",
          "two nested rotating rings", "maze grid", "funnel / hourglass", "cup", "diamond", "octagon", "rectangle tank",
          "rotating square", "pentagon", "circle (only sometimes)"]
OBJECTS = ["balls", "cubes / squares", "triangles", "stars", "glowing dots (particles)", "marbles with shine",
           "jelly blobs", "coins", "emoji-like faces (drawn with shapes)", "pixels / tiny squares", "bubbles"]
PALETTES = ["neon cyan + magenta on near-black", "pastel candy on soft cream", "fire orange/red/yellow on dark",
            "ocean blues + white", "rainbow gradient on deep purple", "gold + black luxury", "lime + electric blue",
            "monochrome white glow on black", "sunset pink/orange/violet", "matrix green on black"]

BANNED_MODULES = {"os", "sys", "subprocess", "socket", "shutil", "pathlib", "io", "builtins", "importlib", "urllib",
                  "requests", "http", "ctypes", "pickle", "marshal", "threading", "multiprocessing", "glob", "inspect",
                  "signal", "asyncio", "tempfile", "zipfile", "code", "pty"}
ALLOWED_MODULES = {"simlib", "math", "random", "numpy", "PIL", "colorsys", "itertools", "functools", "collections", "cmath",
                   "dataclasses", "typing", "time"}
BANNED_NAMES = {"open", "exec", "eval", "compile", "__import__", "globals", "locals", "vars", "getattr", "setattr",
                "delattr", "input", "breakpoint", "help", "exit", "quit", "memoryview"}
BANNED_ATTRS = {"load", "loadtxt", "genfromtxt", "fromfile", "memmap", "save", "savez", "savetxt", "tofile", "system",
                "popen", "remove", "unlink", "rmdir", "truetype", "load_path", "fromregex", "__dict__", "__class__",
                "__globals__", "__subclasses__", "__bases__", "__builtins__", "__code__", "environ"}


def check_code(code):
    """Seedha security check (AST). Return: error text ya ''."""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return f"SyntaxError: {e}"
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            for n in names:
                root = n.split(".")[0]
                if root in BANNED_MODULES or root not in ALLOWED_MODULES:
                    return f"import '{n}' allowed nahi (sirf {sorted(ALLOWED_MODULES)})"
        if isinstance(node, ast.Name) and node.id in BANNED_NAMES:
            return f"'{node.id}' allowed nahi"
        if isinstance(node, ast.Attribute) and node.attr in BANNED_ATTRS:
            return f"'.{node.attr}' allowed nahi (file/system access mana hai)"
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and ("/proc" in node.value or "/etc" in node.value):
            return "system paths allowed nahi"
    for fn in ("setup", "step", "draw", "done"):
        if not re.search(rf"^def {fn}\(", code, re.M):
            return f"'def {fn}(...)' missing"
    return ""


SIMLIB_DOC = """simlib (import simlib as L) — TESTED helpers, USE THEM (fewer bugs):
- L.W, L.H, L.CX, L.CY (=540, 1010); L.hsv(h, sat=0.78, val=1.0) -> (r,g,b); L.dark(col, k=0.6)
- A = L.Arena(n, R)  n=0 circle, 3..8 regular polygon. A.collide(p, v, r, e=0.95) -> (hit_mask, normal_speed)
  (p,v: float arrays (N,2), r: (N,), modified in place); A.draw(d, col, width); A.area; A.inner; A.wall_dist(theta);
  A.random_point(rng, margin)
- L.collide_balls(p, v, r, e=0.9, push=0.7) ball-ball collisions (vectorised); L.speed_cap(v, 700)
- bg, plain = L.backgrounds(rng, arena_or_None, accent, stars=False)  pre-rendered glowing background
- L.pick_theme(rng) -> (accent, light); L.pick_arena(rng, allow=(0,3,4,5,6,8))
- FINALE: L.finale(s, t, events) (sets s["full_t"], adds the finale event) then
  L.start_blast(s, positions, colours, sizes, rng, center=(CX,CY)) ; in step(): if s["blast"]: L.step_blast(s, dt); return []
  in draw(): L.draw_blast(d, s)  (flash + shockwave + flying pieces). Keep s["blast"]=None until then.
- L.hud(d, progress, accent, light, label=None) progress bar; L.is_done(s, t) -> True 3.2s after finale
"""


def sim_prompt(recent, ideas, viral=(), pick=None):
    example = TEMPLATE.read_text()
    rec = "\n".join(f"- {t}" for t in recent[-30:]) or "- (none yet)"
    vir = "\n".join(f"- {v}" for v in list(viral)[:15]) or "- (no data today)"
    return f"""You are a top creator of viral "oddly satisfying" physics/simulation YouTube Shorts (like
"A sword spins around the circle. Every ball it crushes against the wall splits in two... until there's no room left.").
Invent ONE brand-new simulation concept and write its complete Python code.

Every video must feel DIFFERENT: new mechanic/rule, new visual style (colours, background, shapes, glow, trails),
new arena (circle, hexagon, square, spiral, star, nested rings...), and a satisfying FINALE/REVEAL
— the FINALE IS MANDATORY: when the arena is full it must BLAST: the arena/box breaks into flying shards,
every object bursts outward with gravity, a white flash and shockwave rings, and emit {{"kind": "finale"}} at that moment. It must build tension
(something grows/fills/speeds up) so people watch till the end. Total length 25-45 seconds.

THIS VIDEO MUST USE (so every video looks different):
- Core mechanic: {pick["mechanic"]}
- Arena: {pick["arena"]}
- Objects: {pick["objects"]}
- Colour palette: {pick["palette"]}

READABLE PACING (very important — viewers must SEE what happens):
- Start slow and simple, escalate gradually over ~25 s (more objects / faster), then the BLAST.
- Rotating things: at most 1 full turn per 2.5 s at the start, max 1 turn per second at the end.
- Objects at least 12 px radius, max speed ~700 px/s, clear outlines and strong contrast with the background.
- One clear rule the viewer understands in 2 seconds (put it in TITLE).

Already made (do NOT repeat these concepts):
{rec}

RESEARCH — the most-viewed simulation Shorts of the last 30 days (study WHY they work: the one-line rule in the
title, the escalation, the finale/reveal, the "watch till the end" tension). Make something in this winning style
but with YOUR OWN new mechanic — never copy one of them:
{vir}

Optional inspiration (twist or combine, don't copy literally): {", ".join(ideas)}

CODE CONTRACT (strict):
- Allowed imports ONLY: simlib, math, random, numpy as np, colorsys, PIL (Image, ImageDraw, ImageFilter).
  No file/network/os access, no open(), no fonts, no getattr/eval/exec.
- STRONGLY prefer simlib for arena, collisions, background, HUD and the blast (see below) — focus your code on the NEW RULE.
- The runner automatically adds neon bloom glow, motion trails, vignette and a finale screen-shake: use a DARK background
  and BRIGHT saturated objects so it looks stunning. Make objects big and readable.
- SAFETY: if t > 38 and the finale has not happened, trigger it anyway. The finale should normally happen at 18-35 s.

{SIMLIB_DOC}
- Canvas 1080x1920 (portrait). Keep the arena between y=520 and y=1500 (top/bottom have overlay text).
- TITLE = "short English hook shown on screen (max 45 chars)"
- def setup(rng): rng is numpy Generator. Return a dict state. Pre-render static background here (fast).
- def step(state, dt, t): advance physics by dt seconds (called 4x per frame at 30fps). Return a list of events,
  each {{"pitch": 0..1, "vol": 0..1, "kind": "hit"|"split"|"pop"|"finale"}} — one per collision/spawn (sounds are made
  from these). Emit exactly one {{"kind": "finale"}} at the big reveal.
- def draw(state, img, d, t): draw the WHOLE frame onto img (PIL RGB 1080x1920) using d (ImageDraw). Paste the
  pre-rendered background first. Make it beautiful: glow, vivid colours, outlines.
- def done(state, t): return True about 3 seconds after the finale. MUST become True before t=48.
- def progress(state): 0..1 (optional, for a progress bar you draw yourself).
- PERFORMANCE: vectorise with numpy, at most ~700 moving objects, each frame must render in < 0.15 s.

NOT allowed: swords/blades, "splitting in two", or anything similar to the template — invent your own idea around
the core mechanic above. Here is the code TEMPLATE (structure only, it has no concept — fill it with yours):
```python
{example}
```

Answer with EXACTLY two blocks:
1) ```json {{"concept": "one sentence", "title": "YouTube title, English, 1-2 emoji, max 70 chars, ends with #shorts",
   "description": "2 short lines that tease the ending + 'Comment what I should simulate next 👇'",
   "tags": ["15-20 tags: satisfying, oddly satisfying, physics simulation, asmr, ... plus concept tags"]}} ```
2) ```python <full code> ```
"""


def ask(messages, key, model):
    import story_ai
    res = story_ai.post({"model": model, "messages": messages, "temperature": 0.9}, key, timeout=240)
    return res["choices"][0]["message"]["content"]


def parse_answer(text):
    j = re.search(r"```json\s*(\{.*?\})\s*```", text, re.S)
    c = re.search(r"```python\s*(.*?)```", text, re.S)
    if not c:
        raise ValueError("python code block nahi mila")
    meta = {}
    if j:
        try:
            meta = json.loads(j.group(1))
        except json.JSONDecodeError:
            meta = {}
    return meta, c.group(1).strip() + "\n"


def run_code(code_path, out_mp4, ev_json, test=False, timeout=1700, extra=()):
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(WORK), "PYTHONDONTWRITEBYTECODE": "1",
           "SIM_SEED": str(SEED), "SIM_SONG": SONG or "", "SIM_FPS": str(FPS)}   # check aur render dono same seed -> same result
    cmd = [sys.executable, str(HERE / "sim_runner.py"), str(code_path), str(out_mp4), str(ev_json)]
    if test:
        cmd.append("--test")
    cmd += list(extra)
    Path(ev_json).unlink(missing_ok=True)                        # purani file se dhokha na ho
    r = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=timeout, cwd=str(WORK))
    if r.returncode != 0:
        return (r.stderr or r.stdout)[-2500:]
    if not Path(ev_json).exists():                               # taichi kabhi bina kuch likhe exit 0 kar deta hai
        return "runner bina nateeja likhe band ho gaya\n" + (r.stderr or r.stdout)[-1500:]
    return ""


def deep_check():
    """Pura 48s simulation bina video ke — finale, motion, events, speed. Return: '' (pass) ya AI ke liye saaf error."""
    err = run_code(WORK / "sim.py", WORK / "chk.mp4", WORK / "chk.json", timeout=300, extra=["--check"])
    if err:
        return "Python error while running:\n" + err
    st = json.loads((WORK / "chk.json").read_text())
    probs = []
    if st["finale_t"] is None:
        probs.append("No {'kind': 'finale'} event was ever emitted. Emit it exactly once at the big reveal "
                     "(use L.finale(s, t, events)).")
    if st["finished"] is None:
        probs.append("done(state, t) never returned True within 48 s, so the video never ends. The finale must happen "
                     "around 18-35 s (make progress faster) and done() must return True ~3 s after it "
                     "(use L.is_done). Also add: if t > 38 and no finale yet, trigger the finale.")
    elif st["finished"] < 9:
        probs.append(f"The video ends too early ({st['finished']:.1f} s). Slow the build-up so the finale is at 18-35 s.")
    if st["finale_t"] is not None and not (10 <= st["finale_t"] <= 36):
        probs.append(f"The finale happened at {st['finale_t']:.1f} s; it must happen NATURALLY between 15 and 35 s "
                     "(tune spawn/growth speed) — the 38 s safety is only a backup.")
    if st["n_events"] < 25:
        probs.append(f"Only {st['n_events']} sound events. Emit an event for every collision/spawn/pop (aim 60+), "
                     "each one plays the next note of a song.")
    if st["visual_std"] and max(st["visual_std"]) < 4:
        probs.append("Frames are almost blank — draw() must paste the background and draw the objects.")
    if st["motion"] < 0.6:
        probs.append("Almost nothing moves between frames. Objects must visibly move every frame.")
    if st.get("outside", 0) > 0.12:
        probs.append(f"Objects leave the arena: {st['outside'] * 100:.0f}% of the bright pixels are outside the play area "
                     "(screen edges / top / bottom). Keep every object INSIDE the arena (collide with its walls) and "
                     "keep sizes small enough to fit (radius <= 40 px).")
    if st["max_draw"] > 0.3:
        probs.append(f"draw() is too slow ({st['max_draw']:.2f} s per frame, max 0.15). Pre-render static parts in setup, "
                     "draw fewer/simpler shapes.")
    print(f"   🔬 check: finale={st['finale_t']} done={st['finished']} events={st['n_events']} "
          f"motion={st['motion']:.1f} draw={st['max_draw']:.2f}s")
    return "\n".join(f"- {x}" for x in probs)


def write_step(recent, viral=()):
    """Default: simkit recipe (AI chunta hai, engine tested). SIM_CODE_RATIO > 0 ho toh kabhi-kabhi AI poora code likhe."""
    WORK.mkdir(exist_ok=True)
    roll = random.Random(SEED + 5).random()
    math_mix = float(os.environ.get("MATH_MIX", "0.25") or 0)        # Math Magic (mathkit)
    phys_mix = float(os.environ.get("PHYS_MIX", "0.2") or 0)         # Real Physics (pymunk)
    fluid_mix = float(os.environ.get("FLUID_MIX", "0.2") or 0)       # paani / jelly / ret (taichi MPM)
    if roll < math_mix + phys_mix + fluid_mix:
        kind = "math" if roll < math_mix else ("phys" if roll < math_mix + phys_mix else "fluid")
        try:
            return extra_step(kind)
        except Exception as e:  # noqa: BLE001
            print(f"⚠️  {kind} fail ({str(e)[:160]}) — normal sim")
    if random.Random(SEED + 3).random() >= float(os.environ.get("SIM_CODE_RATIO", "0") or 0):
        return kit_step(recent, viral)
    return code_step(recent, viral)


def extra_step(kind="math"):
    """Math Magic (mathkit) ya Real Physics (physkit, pymunk). Sab code se — AI ki zaroorat nahi, fact galat nahi."""
    import numpy as np
    if kind == "math":
        import mathkit as M
    elif kind == "phys":
        import physkit as M
    else:
        import fluidkit as M
    pp = WORK / "perf.json"
    perf = json.loads(pp.read_text()) if pp.exists() else {}
    last = [str(m) for m in (perf.get("last_modes") or [])[:3]]
    rnd = random.Random(SEED + 7)
    modes = [m for m in M.MODES if f"{kind}:{m}" not in last] or M.MODES
    mode = rnd.choice(modes)
    for attempt in range(3):
        rc = M.normalize({"mode": mode}, np.random.default_rng(SEED + attempt))
        (WORK / "sim.py").write_text(M.code_for(rc))
        err = deep_check()
        if not err:
            break
        print(f"   🔧 {kind} #{attempt + 1} test fail: {err.splitlines()[0][:160]}")
    else:
        raise RuntimeError(f"{kind} check fail")
    tag2 = {"math": "#math", "phys": "#physics", "fluid": "#satisfying"}[kind]
    title = f"{rc['hook'].rstrip('🤯 ').strip()} {rnd.choice(['🤯', '😱', '🧠', '✨'])} #shorts {tag2}"
    ask_ = "Comment which number I should try next 👇" if kind == "math" else "Comment what I should simulate next 👇"
    desc = f"{rc['hook']}\n\n{rc['explain']}\n\n{ask_}"
    tags = list(dict.fromkeys(M.TAGS[mode] + M.COMMON_TAGS + TAGS))[:25]
    rc_save = {**rc, "mode": f"{kind}:{mode}", "arena": kind, "objects": mode}
    (WORK / "meta.json").write_text(json.dumps({"concept": f"{kind}:{mode}", "title": title, "description": desc,
                                                "tags": tags, "recipe": rc_save, "song": SONG,
                                                "source": f"{kind}kit"}, ensure_ascii=False))
    name = {"math": "Math Magic", "phys": "Real Physics", "fluid": "Fluid Magic"}[kind]
    print(f"   🧮 {name}: {mode} | {rc['palette']} | hook: {rc['hook']}")
    return True


def code_step(recent, viral=()):
    """AI se concept+code (fix loop ke saath). Return True agar work/sim.py taiyaar."""
    import story_ai
    ratio = float(os.environ.get("SIM_AI_RATIO", "0.35") or 0.35)    # kitni video AI ke naye concept se
    if random.Random(SEED + 7).random() > ratio:
        print(f"🎲 Is baar tested concept (AI ratio {ratio:.0%})")
        use_fallback()
        return True
    ideas = random.sample(IDEAS, 3)
    # code ke liye tez models pehle: GitHub Models -> Groq -> baaki -> OpenRouter (free bade models dheeme hain)
    order = {"github": 0, "groq": 1, "openrouter": 9}
    provs = sorted(story_ai.providers(), key=lambda kb: next((v for k, v in order.items() if k in kb[1]), 5))
    for key, base in provs:
        name = {"openrouter": "OpenRouter", "groq": "Groq", "googleapis": "Gemini", "github": "GitHub Models",
                "cerebras": "Cerebras", "nvidia": "NVIDIA"}.get(next((k for k in ("openrouter", "groq", "googleapis", "github", "cerebras", "nvidia")
                                                  if k in base), ""), "xAI")
        try:
            model = story_ai.pick_model(key, task="code")
            print(f"🤖 {name} / {model}: naya simulation concept + code...")
            pick = {"mechanic": random.choice(MECHANICS), "arena": random.choice(ARENAS),
                    "objects": random.choice(OBJECTS), "palette": random.choice(PALETTES)}
            print(f"   🎲 mechanic={pick['mechanic']} | arena={pick['arena']} | objects={pick['objects']} | {pick['palette']}")
            msgs = [{"role": "user", "content": sim_prompt(recent, ideas, viral, pick)}]
            for attempt in range(4):
                text = ask(msgs, key, model)
                meta, code = parse_answer(text)
                err = check_code(code)
                if not err:
                    (WORK / "sim.py").write_text(code)
                    err = deep_check()
                if not err:
                    meta.setdefault("title", "Satisfying simulation 🤯 #shorts")
                    (WORK / "meta.json").write_text(json.dumps({**meta, "source": f"{name}:{model}"}, ensure_ascii=False))
                    print(f"   ✅ concept: {meta.get('concept', '')}")
                    return True
                print(f"   🔧 fix #{attempt + 1}: {err.splitlines()[-1][:160] if err else ''}")
                msgs += [{"role": "assistant", "content": text},
                         {"role": "user", "content": f"Your code failed the automatic test:\n{err}\n\nFix it and reply again with "
                                                     "the same two blocks, with the FULL corrected code (not a diff)."}]
        except Exception as e:  # noqa: BLE001
            print(f"⚠️  {name} fail: {e}")
    use_fallback()
    return True


def _provs():
    import story_ai
    order = {"github": 0, "groq": 1, "openrouter": 9}
    out = []
    for key, base in sorted(story_ai.providers(), key=lambda kb: next((v for k, v in order.items() if k in kb[1]), 5)):
        name = next((n for k, n in (("openrouter", "OpenRouter"), ("groq", "Groq"), ("github", "GitHub Models"),
                                    ("cerebras", "Cerebras"), ("nvidia", "NVIDIA")) if k in base), "AI")
        out.append((key, name))
    return out


def mode_weights(perf):
    """Jo rule pehle zyada chala (views), use zyada mauka. Data kam ho toh sab barabar."""
    import simkit as K
    w = {m: 1.0 for m in K.MODES}
    stats = (perf or {}).get("modes", {})
    avg_all = [v["avg"] for v in stats.values() if v.get("n", 0) >= 2]
    if avg_all:
        base = max(1.0, sum(avg_all) / len(avg_all))
        for m, v in stats.items():
            if m in w and v.get("n", 0) >= 2:
                w[m] = max(0.35, min(3.0, (v["avg"] + 5) / (base + 5)))
    for m in (perf or {}).get("last_modes", [])[:2]:       # pichhli 2 video ka rule dobara nahi
        if m in w:
            w[m] *= 0.15
    return w


def kit_prompt(recent, viral, perf, forced):
    import simkit as K
    stats = (perf or {}).get("modes", {})
    st_txt = "\n".join(f"- {m}: {v['n']} videos, avg {v['avg']:.0f} views" for m, v in stats.items()) or "- no data yet"
    last = (perf or {}).get("last", [])[:6]
    return f"""You design viral "oddly satisfying physics simulation" YouTube Shorts. A tested engine renders them;
you only choose the RECIPE and write the packaging. Make it different from the recent videos.

RULE for this video (fixed): "{forced}" — {K.MODES[forced]}

Options:
- arena: {list(K.SHAPES)}   ("escape" and "rings" always use circle)
- objects: {K.OBJECTS}
- palette: {list(K.PALETTES)}
- background: {K.BACKGROUNDS}
- spin: arena rotation, -1.2..1.2 rad/s (0 = still)
- gravity: true/false
- teams (race/battle): 2-4;  team_ids: indexes into {[n for n, _ in K.TEAMS]}
- target: race = 15-40 hits to win; rings = 5-10 rings; split = 32 or 64 balls
- lines: true/false (race/grow: draw a line between wall hits = string art)

Recent recipes (avoid repeating the same combo):
{json.dumps(last, ensure_ascii=False)}
Recent titles: {json.dumps(recent[-12:], ensure_ascii=False)}
How our past rules performed:
{st_txt}
Viral simulation Shorts right now (learn their hooks/titles):
{chr(10).join(viral[:10]) or "-"}

The hook and title MUST describe what really happens in this rule (exactly: {K.MODES[forced]}) — never promise
something that does not happen (e.g. in "escape" the ring FILLS UP, it never empties). Do not invent numbers
(only use {{n}} for the real target).
The "hook" is shown big at the top for the whole video: max 45 characters, English, a QUESTION or a challenge that
makes viewers predict and comment (e.g. "Which color wins? Pick one now!", "Will it overflow?").
For race/convert/battle you can use {{a}} and {{b}} for the first two team names; {{n}} = target (race hits, rings count, split balls).

Reply with ONE json block only:
```json
{{"mode": "{forced}", "arena": "...", "objects": "...", "palette": "...", "background": "...", "spin": 0.4,
 "gravity": false, "teams": 2, "team_ids": [0, 1], "target": 24, "lines": true,
 "hook": "...", "title": "YouTube title, max 70 chars, 1-2 emoji, ends with #shorts",
 "description": "2 lines: tease the ending + ask viewers to comment their guess",
 "tags": ["15-20 search tags"]}}
```"""


def kit_step(recent, viral=()):
    """AI recipe chunta hai -> simkit chalata hai -> deep_check. AI fail ho toh random recipe (engine tested hai)."""
    import numpy as np
    import simkit as K
    pp = WORK / "perf.json"
    perf = json.loads(pp.read_text()) if pp.exists() else {}
    rnd = random.Random(SEED + 11)
    w = mode_weights(perf)
    modes = list(w)
    forced = rnd.choices(modes, weights=[w[m] for m in modes])[0]
    print(f"🎲 Rule: {forced}  (weights: " + ", ".join(f"{m}={w[m]:.2f}" for m in modes) + ")")
    meta, raw = {}, {}
    for key, name in _provs():
        try:
            import story_ai
            model = story_ai.pick_model(key, task="story")
            print(f"🤖 {name} / {model}: recipe + title...")
            text = ask([{"role": "user", "content": kit_prompt(recent, viral, perf, forced)}], key, model)
            j = re.search(r"\{.*\}", text, re.S)
            raw = json.loads(j.group(0))
            meta = {"source": f"kit+{name}:{model}"}
            break
        except Exception as e:  # noqa: BLE001
            print(f"⚠️  {name} fail: {str(e)[:160]}")
    raw = {**raw, "mode": forced}
    for attempt in range(4):
        rc = K.normalize(raw if attempt == 0 else {"mode": forced}, np.random.default_rng(SEED + attempt))
        (WORK / "sim.py").write_text(K.code_for(rc))
        err = deep_check()
        if not err:
            break
        print(f"   🔧 recipe #{attempt + 1} test fail: {err.splitlines()[0][:160]}")
    else:
        use_fallback()
        return True
    hook = rc["hook"]
    title = str(raw.get("title") or "").strip() if attempt == 0 else ""
    if not title or len(title) > 95:
        title = f"{hook} {rnd.choice(['🤯', '😱', '💥', '👀', '🔥'])} #shorts"
    if "#shorts" not in title.lower():
        title = f"{title} #shorts"
    desc = str(raw.get("description") or "").strip() if attempt == 0 else ""
    if not desc:
        desc = f"{hook} {rnd.choice(FALLBACK_DESC)}\nComment your guess before the end 👇"
    tags = [str(t)[:40] for t in (raw.get("tags") or []) if str(t).strip()] if attempt == 0 else []
    extra = {"race": ["which color wins", "color race", "ball race"], "convert": ["color battle", "team battle"],
             "escape": ["ball escape", "escape the circle"], "duplicate": ["balls multiply", "every bounce"],
             "grow": ["growing ball", "every bounce grows"], "fill": ["will it overflow", "marble fill"],
             "shrink": ["shrinking box"], "merge": ["bubbles merge", "merge simulation"],
             "rings": ["escape the rings", "ball escape", "ring escape"], "battle": ["ball battle", "last one standing"],
             "split": ["ball splits", "every bounce splits"], "blackhole": ["black hole", "black hole simulation"],
             "paint": ["paint simulation", "paint the circle"]}.get(forced, [])
    tags = list(dict.fromkeys(tags + extra + TAGS + (["guess the song"] if SONG else [])))[:25]
    meta.update({"concept": f"kit:{forced}", "title": title, "description": desc, "tags": tags, "recipe": rc,
                 "song": SONG})
    meta.setdefault("source", "kit:random")
    (WORK / "meta.json").write_text(json.dumps(meta, ensure_ascii=False))
    print(f"   ✅ {forced} | {rc['arena']} | {rc['objects']} | {rc['palette']} | {rc['background']} | hook: {hook}")
    return True


def use_fallback():
    f = random.choice(fallback_files())
    fname = f.name
    m = re.search(r'^TITLE = "(.*)"', f.read_text(), re.M)
    hook = m.group(1) if m else "Satisfying simulation"
    title = f"{hook} 🤯 #shorts"[:95]
    desc = f"{hook}. {random.choice(FALLBACK_DESC)}"
    print(f"⚠️  AI code nahi chala — backup concept: {fname}")
    (WORK / "sim.py").write_text(f.read_text())
    (WORK / "meta.json").write_text(json.dumps({
        "concept": fname, "title": title, "description": desc + "\nComment what I should simulate next 👇",
        "tags": TAGS, "source": f"fallback:{fname}"}, ensure_ascii=False))


def build_audio(events, dur, path, seed, song=None):
    """Har takkar ek musical note (har video ka alag instrument), peeche halka music, finale se pehle tension
    riser, aur BLAST pe boom + whoosh + chord."""
    import numpy as np
    import engine as E
    rnd = random.Random(seed)
    base = rnd.choice([220.0, 246.9, 261.6, 293.7, 329.6])
    scale = [0, 2, 4, 7, 9, 12, 14, 16, 19, 21, 24]
    inst = rnd.choice(["pluck", "bell", "marimba", "glass"])
    rng = np.random.default_rng(seed % 1000)
    cache = {}

    def note(semi):
        if semi not in cache:
            f = base * 2 ** (semi / 12)
            if inst == "pluck":
                cache[semi] = E.pluck(f, 0.45, 0.994, rng) * 0.9
            elif inst == "bell":
                cache[semi] = E.tone(f, 0.7, harm=(1, 0.5, 0.25, 0.12), decay=5)
            elif inst == "marimba":
                cache[semi] = E.tone(f, 0.35, harm=(1, 0.15, 0.05), decay=13)
            else:
                cache[semi] = E.tone(f * 2, 0.6, harm=(1, 0.08), decay=4) * 0.8
        return cache[semi]

    n = int(dur * SR) + SR
    mix = np.zeros(n)
    fin = next((e["t"] for e in events if e["kind"] == "finale"), None)
    melody = SONGS.get(song) if song else None
    if not melody:
        music = E.music(dur, seed) * 0.07                               # halka background music
        mix[: len(music)] += music
    else:                                                               # song mode: har takkar = agla note
        base = 261.6
        last, k = -1.0, 0
        for e in events:
            if e["kind"] == "finale" or e["t"] - last < 0.12:
                continue
            last = e["t"]
            semi = melody[k % len(melody)]
            k += 1
            f = base * 2 ** (semi / 12)
            key = ("mel", semi)
            if key not in cache:
                cache[key] = (E.pluck(f, 0.6, 0.995, rng) * 0.7 + E.tone(f, 0.6, harm=(1, 0.3), decay=5) * 0.5)
            i0 = int(e["t"] * SR)
            sg = cache[key]
            mix[i0:i0 + len(sg)] += sg[: n - i0] * 0.8
        events = [e for e in events if e["kind"] == "finale"]           # baaki random notes nahi
    per = {}
    for e in events:
        fr = int(e["t"] * 30)
        per[fr] = per.get(fr, 0) + 1
        i0 = int(e["t"] * SR)
        if e["kind"] == "finale":
            for name, g in (("vineboom", 1.0), ("whoosh", 0.7), ("sparkle", 0.7)):
                sg = E.sfx(name)
                mix[i0:i0 + len(sg)] += sg[: n - i0] * g
            for k, semi in enumerate((0, 4, 7, 12, 16, 19)):
                sg = E.tone(base * 2 ** (semi / 12), 3.0, harm=(1, 0.4, 0.15), decay=1.1) * 0.2
                j = i0 + int(0.07 * k * SR)
                mix[j:j + len(sg)] += sg[: n - j]
            continue
        if per[fr] > 3:
            continue
        semi = scale[min(len(scale) - 1, max(0, int(e["pitch"] * (len(scale) - 1))))]
        sg = note(semi) * (0.18 + 0.32 * min(1.0, e["vol"]))
        mix[i0:i0 + len(sg)] += sg[: n - i0]
    if fin and fin > 3:                                                 # tension riser (blast se 3s pehle)
        L_ = int(3.0 * SR)
        tt = np.arange(L_) / SR
        fq = 180 * 2 ** (tt * 1.6)
        riser = np.sin(2 * np.pi * np.cumsum(fq) / SR) * (tt / 3.0) ** 2 * 0.25
        riser += rng.uniform(-1, 1, L_) * (tt / 3.0) ** 3 * 0.08
        j = int((fin - 3.0) * SR)
        mix[j:j + L_] += riser[: n - j]
    mix = mix[: int(dur * SR)]
    fade = int(0.6 * SR)
    mix[-fade:] *= np.linspace(1, 0, fade)
    mix = mix / max(1e-6, np.abs(mix).max()) * 0.9
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())


def render_step():
    WORK.mkdir(exist_ok=True)
    err = run_code(WORK / "sim.py", WORK / "video.mp4", WORK / "events.json")
    if err:
        print(f"⚠️  render fail: {err[-400:]} — backup se")
        use_fallback()
        err = run_code(WORK / "sim.py", WORK / "video.mp4", WORK / "events.json")
        if err:
            raise RuntimeError(err)
    st = json.loads((WORK / "events.json").read_text())
    fps = int(st.get("fps") or 30)
    if st["finished"] is None or st["frames"] < 9 * fps:          # render mein finale nahi / bahut chhota -> backup
        print(f"⚠️  render theek nahi (finished={st['finished']}, {st['frames'] / fps:.1f}s) — backup concept")
        use_fallback()
        err = run_code(WORK / "sim.py", WORK / "video.mp4", WORK / "events.json")
        if err:
            raise RuntimeError(err)
        st = json.loads((WORK / "events.json").read_text())
        fps = int(st.get("fps") or 30)
    dur = st["frames"] / fps
    build_audio(st["events"], dur, WORK / "audio.wav", int(time.time()), song=SONG)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(WORK / "video.mp4"), "-i", str(WORK / "audio.wav"),
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
                    str(WORK / "final.mp4")], check=True)
    meta = json.loads((WORK / "meta.json").read_text())
    meta["duration"] = dur
    (WORK / "meta.json").write_text(json.dumps(meta, ensure_ascii=False))
    print(f"✅ {WORK / 'final.mp4'}  ({dur:.1f}s, {len(st['events'])} events)")


RESEARCH_QUERIES = ["satisfying physics simulation", "bouncing balls simulation satisfying", "ball escape circle simulation",
                    "satisfying simulation shorts", "marble physics satisfying", "balls multiply every bounce",
                    "oddly satisfying animation loop", "particle simulation satisfying"]


def research(n_queries=2):
    """YouTube pe pichhle 30 din ke sabse zyada dekhe gaye simulation Shorts (title + views + description ki line)."""
    import datetime as dt
    import uploader as U
    from googleapiclient.discovery import build
    api = build("youtube", "v3", credentials=U.credentials("youtube"), cache_discovery=False)
    since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ids = []
    for q in random.sample(RESEARCH_QUERIES, n_queries):
        r = api.search().list(part="id", q=q, type="video", videoDuration="short", order="viewCount",
                              publishedAfter=since, maxResults=25, safeSearch="strict").execute()
        ids += [it["id"]["videoId"] for it in r.get("items", [])]
    out = []
    for k in range(0, len(ids), 50):
        r = api.videos().list(part="snippet,statistics", id=",".join(ids[k:k + 50])).execute()
        for v in r.get("items", []):
            desc = (v["snippet"].get("description") or "").strip().split("\n")[0][:160]
            out.append((int(v["statistics"].get("viewCount", 0)), v["snippet"]["title"][:90], desc))
    out.sort(reverse=True)
    seen, top = set(), []
    for views, title, desc in out:
        if title not in seen:
            seen.add(title)
            top.append(f"{views:,} views — {title} — {desc}")
    return top[:15]


def load_recipes(lib):
    f = None
    if True:
        folder = os.environ["DRIVE_FOLDER_ID"].strip()
        r = lib.drive.api.files().list(q=f"name = '{RECIPES_FILE}' and '{folder}' in parents and trashed = false",
                                       fields="files(id,name)", supportsAllDrives=True,
                                       includeItemsFromAllDrives=True).execute()["files"]
        f = r[0] if r else None
    if not f:
        return None, {}
    try:
        return f["id"], json.loads(lib.drive.read_bytes(f["id"]).decode("utf-8"))
    except Exception:  # noqa: BLE001
        return f["id"], {}


def save_recipe(lib, vid_id, meta):
    from googleapiclient.http import MediaIoBaseUpload
    import io
    fid, data = load_recipes(lib)
    rc = meta.get("recipe") or {"mode": str(meta.get("concept", "classic"))}
    data[vid_id] = {"mode": rc.get("mode"), "arena": rc.get("arena"), "objects": rc.get("objects"),
                    "palette": rc.get("palette"), "hook": rc.get("hook"), "song": meta.get("song"),
                    "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    body = MediaIoBaseUpload(io.BytesIO(json.dumps(data, ensure_ascii=False, indent=1).encode()), mimetype="application/json")
    if fid:
        lib.drive.api.files().update(fileId=fid, media_body=body, supportsAllDrives=True).execute()
    else:
        lib.drive.api.files().create(body={"name": RECIPES_FILE, "parents": [os.environ["DRIVE_FOLDER_ID"].strip()]},
                                     media_body=body, fields="id", supportsAllDrives=True).execute()


def performance(lib):
    """Har rule ke videos ke views (dono channel jod ke, sirf 48 ghante se purane). Return: perf dict."""
    import datetime as dt
    import uploader as U
    _, recipes = load_recipes(lib)
    views = {}
    for kind in ("youtube", "youtube2"):
        try:
            api = U.YouTube(U.credentials(kind)).api
        except BaseException as e:  # noqa: BLE001  (token na ho toh die() SystemExit deta hai)
            print(f"   (stats {kind}: {e})")
            continue
        ch = api.channels().list(part="contentDetails", mine=True).execute()["items"][0]
        pl = ch["contentDetails"]["relatedPlaylists"]["uploads"]
        ids, tok = [], None
        for _ in range(4):
            r = api.playlistItems().list(part="contentDetails", playlistId=pl, maxResults=50, pageToken=tok).execute()
            ids += [i["contentDetails"]["videoId"] for i in r["items"]]
            tok = r.get("nextPageToken")
            if not tok:
                break
        now = dt.datetime.now(dt.timezone.utc)
        for k in range(0, len(ids), 50):
            for v in api.videos().list(part="snippet,statistics", id=",".join(ids[k:k + 50])).execute()["items"]:
                tags = [t.upper() for t in v["snippet"].get("tags", [])]
                sid = next((t for t in tags if t.startswith(PREFIX) and t[len(PREFIX):].isdigit()), None)
                pub = dt.datetime.fromisoformat(v["snippet"]["publishedAt"].replace("Z", "+00:00"))
                if sid and sid in recipes and (now - pub).total_seconds() > 48 * 3600:
                    views[sid] = views.get(sid, 0) + int(v["statistics"].get("viewCount", 0))
    modes = {}
    for sid, n in views.items():
        m = recipes[sid].get("mode") or "classic"
        modes.setdefault(m, []).append(n)
    order = sorted(recipes, key=lambda i: recipes[i].get("at", ""), reverse=True)
    return {"modes": {m: {"n": len(v), "avg": sum(v) / len(v)} for m, v in modes.items()},
            "last_modes": [recipes[i].get("mode") for i in order[:3]],
            "last": [{k: recipes[i].get(k) for k in ("mode", "arena", "objects", "palette", "hook")} for i in order[:6]]}


def recent_titles(lib):
    return [r.get("Title", "") for i, r in lib.meta.items() if i.startswith(PREFIX)] if lib else []


def publish_step():
    import auto
    import uploader as U
    lib = U.Library(U.Drive(U.credentials("drive")))
    meta = json.loads((WORK / "meta.json").read_text())
    used = {auto.title_key(lib.title_of(i)) for i in lib.meta}
    nums = [int(m.group(1)) for i in lib.meta if (m := re.fullmatch(rf"{PREFIX}(\d+)", i))]
    vid_id = f"{PREFIX}{(max(nums) + 1 if nums else 1):04d}"
    title = auto.unique_title(meta.get("title"), used, vid_id)
    tags = [str(t) for t in (meta.get("tags") or [])][:25]
    hashes = " ".join("#" + re.sub(r"\W+", "", t) for t in tags[:12] if re.sub(r"\W+", "", t))
    desc = f"{meta.get('description') or title}\n\n{hashes} #shorts #satisfying #physics #simulation"[:4800]
    import qc
    try:
        txt = json.loads((WORK / "events.json").read_text()).get("qc_text") or []
    except Exception:  # noqa: BLE001
        txt = []
    if not qc.report(vid_id, qc.check_video(WORK / "final.mp4", min_dur=9, max_dur=62) + txt) \
            and os.environ.get("QC_STRICT", "1") != "0":
        raise SystemExit(f"🚫 {vid_id} upload nahi hui (QC fail) — agle run mein nayi sim banegi")
    final = WORK / f"{vid_id}_sim.mp4"
    (WORK / "final.mp4").rename(final)
    auto.upload_to_drive(lib, final, vid_id, title, desc, float(meta.get("duration", 30)), tags)
    try:
        save_recipe(lib, vid_id, meta)
    except Exception as e:  # noqa: BLE001
        print(f"⚠️  recipe save nahi hua: {e}")
    print(f"✅ {vid_id}: {title}  [{meta.get('source')}]")


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "local"
    if cmd == "recent":                       # Drive token wala step: purane concepts ki list
        import uploader as U
        WORK.mkdir(exist_ok=True)
        lib = U.Library(U.Drive(U.credentials("drive")))
        (WORK / "recent.json").write_text(json.dumps(recent_titles(lib), ensure_ascii=False))
        try:
            perf = performance(lib)
            print("📊 Rule performance:", json.dumps(perf["modes"]), "| last:", perf["last_modes"])
        except Exception as e:  # noqa: BLE001
            print(f"⚠️  performance fail: {e}")
            perf = {}
        (WORK / "perf.json").write_text(json.dumps(perf, ensure_ascii=False))
        try:
            top = research()
            print(f"🔎 Research: {len(top)} viral simulation Shorts mile")
            for x in top[:5]:
                print("   ", x[:120])
        except Exception as e:  # noqa: BLE001
            print(f"⚠️  research fail: {e}")
            top = []
        (WORK / "research.json").write_text(json.dumps(top, ensure_ascii=False))
    elif cmd == "write":                      # sirf AI key wala step
        rp, rs = WORK / "recent.json", WORK / "research.json"
        write_step(json.loads(rp.read_text()) if rp.exists() else [],
                   json.loads(rs.read_text()) if rs.exists() else [])
    elif cmd == "render":
        render_step()
    elif cmd == "publish":
        publish_step()
    else:
        write_step([])
        render_step()


if __name__ == "__main__":
    main()
