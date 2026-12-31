"""Documentary ki 3D cheezein: naam (dil, trex, tambu) -> LIST.csv ka model. Model video bante waqt apne GitHub se utar aata hai.

    teen(c, t, "dil", x, y, 560)      bana to True; model ya 3D na mile to False, tab purani drawing chalti hai (video rukti nahi)
Naya model chunna:  python stickman/teend_list.py dil          (list mein dhoondho)
                    python stickman/docu3d.py dekho.png cartoon-human-heart low-poly-human-heart      (tasveer dekho)
phir CHEEZ mein likho. yaw = kis taraf se, jhool = kitna daayen-baayen ghoome, spin = degree/second, upar = camera kitna ooncha, tint = rang"""
import math
import sys
from functools import lru_cache

import numpy as np
import skia

PX = 1080                                                        # 3D tasveer (chaukor, background saaf)
CHHOTA = 330                                                     # isse chhoti cheez ek hi baar banti hai, phir wahi tasveer
DIST, FOV = 6.4, 26


def E(n, yaw=-25, jhool=22, spin=0, upar=.35, tint=(1, 1, 1), light="docu"):
    return dict(n=n, yaw=yaw, jhool=jhool, spin=spin, upar=upar, tint=tint, light=light)


CHEEZ = {
    # sharir
    "dil": E("cartoon-human-heart", -30, 18), "phephde": E("cartoon-human-lungs", 0, 26), "hawa": E("lung-alveoli-model", 20), "pet": E("cartoon-human-stomach", -48, 22),
    "aant": E("human-small-intestine", 0, 24), "haddi": E("human-femur-bone", 0, 40), "dimaag": E("cartoon-human-brain", 28, 34), "shareer": E("human-internal-organs-model", 0, 30),
    "nas": E("neuron-nerve-cell-model", 0, 40), "khoon": E(None, 0, 0, upar=2.6), "makaan": E("indian-house", -18, 8),
    # everest
    "climber": E("mountaineer-character", -28, 14), "tambu": E("dome-camping-tent", -20, 6), "ketli": E("stovetop-tea-kettle", 25, 14, tint=(.80, .84, .92)),
    # samay
    "kabootar": E("city-pigeon", -48, 16), "gauraiya": E("house-sparrow", -40, 16), "baaz": E("flying-bald-eagle", -14, 12), "trex": E("tyrannosaurus-rex", -56, 12), "lambi": E("brachiosaurus", -62, 10),
    "pehla": E("eoraptor", -30, 14), "anda": E("dinosaur-egg-nest", 0, 10, upar=2.2), "gufa1": E("caveman-character", 24, 8, tint=(.74, .60, .52)), "gufa2": E("caveman-character", -30, 8, tint=(.68, .54, .46)),
    "pyramid": E("pyramids-of-giza", -28, 8, upar=1.0, tint=(1.0, .80, .50)), "ulka": E("rocky-space-asteroid", 0, 0, spin=70, tint=(.62, .5, .42)), "taad": E("coconut-palm-with-coconuts", 0, 8),
    # chhoti duniya
    "virus": E("virus-particle", 0, 0, spin=26), "bacteria": E("e-coli-bacteria", 72, 14, upar=1.6, tint=(.62, 1.25, .62)), "dna": E("cartoon-dna-helix", 0, 0, spin=46, tint=(.72, .74, 1.0)),
    "parmanu": E("carbon-atom-model", 0, 16, upar=1.0), "stadium": E("cricket-stadium", 0, 10, upar=4.4), "aadmi": E("realistic-young-indian-man", -8, 12), "aurat": E("indian-woman-in-salwar-kameez", 8, 12),
    # aag aur suraj
    "suraj-andar": E("sun-layers-model", 0, 16, upar=1.4), "pahaad-aag": E("low-poly-volcano", 0, 10, upar=1.0), "jwalamukhi": E("low-poly-volcano", 0, 0, upar=1.0), "sona": E("Gold_Ingots", -20, 10, upar=1.4, tint=(1.25, .95, .30)),
    "soda": E("plastic-soda-bottle", 0, 0, spin=0),
    # insaan gayab
    "bulb": E("incandescent-light-bulb", 0, 20, tint=(1.0, .92, .66)), "metro": E("silver-subway-train-car", -32, 5), "ghar": E("abandoned-house", -24, 8), "khandhar": E("destroyed-building-ruins", -24, 8),
    "bhediya": E("gray-wolf", -52, 0), "hiran": E("axis-deer", 48, 0), "suar": E("wild-boar", -50, 0), "lomdi": E("wild-animals/red-fox", -50, 0),
    "botal": E("plastic-water-bottle", 0, 30), "ghoda": E("Statue_Horse", -38, 14, tint=(.78, .50, .24)),
    "fern": E("green-fern-frond", 0, 0), "ankur": E("nature_pack/Grass", 0, 0), "phool": E("yellow-sunflower", 0, 0), "ped": E("old-oak-tree", 0, 0), "devdar": E("khet-jungle-gaon/pine-tree", 0, 0),
    # sawari
    "rocket": E("cartoon-rocket-ship", -18, 0), "pandubbi": E("cartoon-yellow-submarine", 30, 0),
}
KHARAB, BANI = {}, set()                                         # jo nahi chali (naam: wajah), jo 3D mein bani


@lru_cache(maxsize=1)
def stage():
    import teend as D
    D.LIGHTS["docu"] = dict(D.LIGHTS["din"], sun=(-.5, .75, .75), sunc=(1.9, 1.78, 1.62), sky=(.60, .66, .82), gnd=(.36, .31, .31), rim=.34, expo=.72)
    return D.Stage(PX, PX, shadow=1024)


def _khoon():
    """khoon ki lal koshika: beech se dabi hui tikiya (list mein nahi hai, isliye khud bani)"""
    n, m = 64, 40
    r = np.concatenate([np.linspace(0, 1, m) ** .8, np.linspace(1, 0, m)[1:] ** .8])
    s = np.concatenate([np.ones(m), -np.ones(m - 1)])
    h = s * .5 * np.sqrt(np.maximum(0, 1 - r ** 2)) * (.21 + 2.0 * r ** 2 - 1.12 * r ** 4)
    g = np.linspace(0, 2 * np.pi, n + 1)
    P = np.stack([np.outer(r, np.cos(g)), np.repeat(h[:, None], n + 1, 1), np.outer(r, np.sin(g))], -1).reshape(-1, 3).astype(np.float32)
    I = []
    for i in range(len(r) - 1):
        a = i * (n + 1) + np.arange(n)
        I.append(np.stack([a, a + 1, a + n + 1, a + 1, a + n + 2, a + n + 1], 1))
    I = np.concatenate(I).reshape(-1, 3).astype(np.int32)
    N, fn = np.zeros_like(P), np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]])
    for k in range(3):
        np.add.at(N, I[:, k], fn)
    N = N.reshape(len(r), n + 1, 3)
    N[:, 0] = N[:, -1] = N[:, 0] + N[:, -1]
    N = N.reshape(-1, 3)
    k = len(P)
    return [dict(pos=P, nrm=N.astype(np.float32), uv=np.zeros((k, 2), np.float32), jn=np.zeros((k, 4), np.float32), wt=np.tile(np.array([1, 0, 0, 0], np.float32), (k, 1)), idx=I.ravel(),
                 skin=False, node=0, tex=None, etex=None, col=(.62, .022, .03, 1.0), emi=(0, 0, 0), near=False)]


@lru_cache(maxsize=None)
def _item(n):
    """beech (0,0,0), sabse lambi taraf 2"""
    import teend as D
    import teend_list as TL
    if n is None:
        return dict(m=_khoon(), key="khoon"), np.eye(4)
    o = TL.rakho(n, bada=2.0)
    lo, hi, _ = TL.naap(o["key"])
    return o, D.trs((0, -(hi - lo)[1] / max(1e-6, (hi - lo).max()), 0)) @ o["M"]


def tasveer(e, yaw):
    import teend as D
    o, M = _item(e["n"])
    g = math.atan2(e["upar"], DIST)
    eye = (0, DIST * math.sin(g), DIST * math.cos(g))
    it = dict(o, M=D.place(0, 0, 0, yaw) @ M, tint=e["tint"])
    return stage().frame([it], eye, (0, 0, 0), fov=FOV, light=e["light"], center=(0, 0, 0), reach=1.9, fog=(900, 1000), sky=False)


def _im(a):
    return skia.Image.MakeRasterData(skia.ImageInfo.Make(PX, PX, skia.kRGBA_8888_ColorType, skia.kPremul_AlphaType), skia.Data.MakeWithCopy(np.ascontiguousarray(a).tobytes()), PX * 4).withDefaultMipmaps()


@lru_cache(maxsize=None)
def _seedha(name, k=0):
    """(ek jagah ruki tasveer, uski seema)"""
    e = CHEEZ[name]
    a = tasveer(e if not k else dict(e, upar=(2.6, 5.4, .9, 3.8)[k % 4]), e["yaw"] + 47 * k)
    al = a[:, :, 3] > 24
    ys, xs = np.flatnonzero(al.any(1)), np.flatnonzero(al.any(0))
    if not len(ys):
        raise ValueError("model khaali dikha")
    return _im(a), (int(xs[0]), int(ys[0]), int(xs[-1]) + 1, int(ys[-1]) + 1)


def teen(c, t, name, cx, cy, size, a=1.0, rot=0, flip=False, anchor="m", by="max", roop=0, zinda=None):
    """apna.art jaisa hi: size = lambi taraf (by="h" ho to unchai), anchor "b" = pair cy par. zinda=False = ruki tasveer"""
    e = CHEEZ.get(name)
    if not e or name in KHARAB:
        return False
    if a <= .004 or size <= 0:
        return True
    try:
        im, (x0, y0, x1, y1) = _seedha(name, roop)
        if (size >= CHHOTA if zinda is None else zinda) and (e["jhool"] or e["spin"]):
            im = _im(tasveer(e, e["yaw"] + e["spin"] * t + e["jhool"] * math.sin(t * 1.1)))
    except Exception as x:  # noqa: BLE001 — koi bhi gadbad ho to purani drawing
        KHARAB[name] = f"{x.__class__.__name__}: {str(x)[:140]}"
        print(f"⚠️  3D '{name}' ({e['n']}) nahi bani: {KHARAB[name]} — purani drawing", flush=True)
        return False
    BANI.add(name)
    k = size / ((y1 - y0) if by == "h" else max(x1 - x0, y1 - y0))
    c.save()
    c.translate(cx, cy)
    if rot:
        c.rotate(rot)
    c.scale(-k if flip else k, k)
    c.translate(-(x0 + x1) / 2, -y1 if anchor == "b" else -(y0 + y1) / 2)
    c.drawImage(im, 0, 0, skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear), skia.Paint(Alphaf=min(1.0, a)))
    c.restore()
    return True


def namoona(names, out, cols=6, px=300):
    """chunne ke liye: kai model (ya CHEEZ ke naam) ek tasveer mein"""
    from concurrent.futures import ThreadPoolExecutor

    from PIL import Image, ImageDraw

    import teend_list as TL
    es = [CHEEZ.get(n) or E(n) for n in names]

    def utaar(e):
        try:
            return e["n"] and TL.lao(e["n"])
        except Exception as x:  # noqa: BLE001
            return x
    with ThreadPoolExecutor(6) as ex:
        got = list(ex.map(utaar, es))
    im = Image.new("RGB", (cols * px, -(-len(names) // cols) * px), (54, 62, 84))
    d = ImageDraw.Draw(im)
    for k, (n, e, g) in enumerate(zip(names, es, got)):
        x, y = k % cols * px, k // cols * px
        try:
            if isinstance(g, Exception):
                raise g
            a = Image.fromarray(tasveer(e, e["yaw"]).copy(), "RGBA").resize((px, px), Image.LANCZOS)
            im.paste(a.convert("RGB"), (x, y), a.getchannel("A"))
        except Exception as x_:  # noqa: BLE001
            n = f"{n} XX {str(x_)[:36]}"
        d.text((x + 6, y + 5), f"{k} {n}", fill=(255, 120, 120) if " XX " in n else (255, 255, 120))
    im.save(out)


if __name__ == "__main__":
    namoona(sys.argv[2:] or list(CHEEZ), sys.argv[1])
