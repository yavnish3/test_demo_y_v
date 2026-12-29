"""LIST.csv = saari 3D cheezein. Kahani likhne se pehle yahin dhoondho, phir naam kahani mein likho; video bante waqt model khud utar aata hai.

    python stickman/teend_list.py chai thela          (dhoondho; Hinglish ya English)
    python stickman/teend_list.py --kahani            (bank ki sab kahaniyon ki cheezein list mein hain? utar kar jaanch)

Kahani mein: scene ka  cheezein=[dict(n="indian-tea-stall", x=1.6, z=-1.2, yaw=-20, h=1.7), ...]   (h = unchai ya w = chaudai; billi ~1 unit)
             beat ka   hold={"billi": ("ripe-mango", .24)}                                           (naam, kitna bada)
n = file ka naam, ya "pack/naam" agar do pack mein ho, ya list ka number.
"""
import csv
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
import zipfile
from functools import lru_cache

import numpy as np

import teend as D

RAW = "https://raw.githubusercontent.com/yavnish3/test_demo_y_v/"
HI = {"chai": "tea", "thela": "cart|stall", "dukaan": "shop|stall|store", "dukan": "shop|stall|store", "kirana": "grocery", "gaon": "village", "ghar": "house", "gaadi": "car|truck|bus", "auto": "rickshaw", "bail": "bullock|ox", "bailgaadi": "bullock",
      "gaay": "cow", "bhains": "buffalo", "bakri": "goat", "kutta": "dog", "billi": "cat", "murga": "rooster|chicken", "murgi": "hen|chicken", "ghoda": "horse", "haathi": "elephant", "sher": "lion|tiger", "bandar": "monkey|macaque",
      "saanp": "snake|cobra", "mor": "peacock", "ped": "tree", "aam": "mango", "kela": "banana", "nariyal": "coconut", "sabzi": "vegetable|produce|market", "kisan": "farmer", "police": "police", "aurat": "woman", "aadmi": "man",
      "ladka": "boy", "ladki": "girl", "kursi": "chair", "mez": "table", "charpai": "bed|cot", "pankha": "fan", "nal": "tap|faucet|pump", "matka": "pot", "patang": "kite", "saikil": "bicycle", "rail": "train", "naav": "boat",
      "bandook": "gun", "bijli": "electric|power", "kuan": "well", "khet": "field|farm", "sadak": "road", "pul": "bridge", "phone": "phone", "tv": "television|tv", "diya": "diya", "dhol": "drum", "jaadu": "wizard|magic"}


@lru_cache(maxsize=1)
def rows():
    with open(D.LIB / "LIST.csv", encoding="utf-8-sig", newline="") as f:
        return [r for r in csv.DictReader(f) if r["type"] == "model"]


def stem(r):
    return r["file"].rsplit("/", 1)[-1].rsplit(".", 1)[0]


def khojo(words, limit=40):
    out = []
    for r in rows():
        if "KAHANI MEIN NAHI" in r["kya_hai"]:
            continue
        nm, al = (r["naam"] + " " + stem(r)).lower(), " ".join((r["kya_hai"], r["pack"])).lower()
        s = 0
        for w in words:
            w = w.lower()
            p = re.compile(r"\b(" + "|".join([re.escape(w)] + ([HI[w]] if w in HI else [])) + r")(s|es)?\b")
            s += 3 if p.search(nm) else 1 if p.search(al) else -99
        if s > 0:
            out.append((-s, {"main": 0, "3d-library": 1}.get(r["git_branch"], 2), len(r["naam"]), r))
    return [x[3] for x in sorted(out, key=lambda x: x[:3])[:limit]]


@lru_cache(maxsize=None)
def dhoondo(ref):
    if isinstance(ref, int) or str(ref).isdigit():
        h = [r for r in rows() if r["no"] == str(ref)]
    else:
        pk, _, n = str(ref).rpartition("/")
        h = [r for r in rows() if n.lower() in (stem(r).lower(), r["naam"].lower()) and (not pk or r["pack"] == pk or r["pack"].endswith("/" + pk))]
    if not h:
        raise KeyError(f"{ref!r} LIST.csv mein nahi. Milta-julta: {[stem(r) for r in khojo(re.split(r'[^a-zA-Z]+', str(ref)), 5)]}")
    if len({r["pack"] for r in h}) > 1:
        raise KeyError(f"{ref!r} kai pack mein hai, aise likho: {[r['pack'] + '/' + stem(r) for r in h][:6]}")
    if "KAHANI MEIN NAHI" in h[0]["kya_hai"]:
        raise KeyError(f"{ref!r} list mein KAHANI MEIN NAHI likha hai")
    return h[0]


def _url(url, a=None, b=None):
    """url ke bytes [a:b]; 4 baar koshish. (bytes, headers, asli url)"""
    h = {"User-Agent": "image-search/1.0"}
    if a is not None:
        h["Range"] = f"bytes={a}-{b - 1}"
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=60) as r:
                if a is not None and r.status != 206:
                    raise ValueError("server ne hissa nahi diya")
                return r.read(), r.headers, r.url
        except Exception:
            if k == 3:
                raise
            time.sleep(2 + 3 * k)


class _Door(io.RawIOBase):
    """net par padi badi zip: sirf zaroori hisse utarte hain"""

    def __init__(self, url):
        _, h, self.u = _url(url, 0, 1)
        self.n, self.p = int(h["Content-Range"].split("/")[1]), 0
        self.t0 = max(0, self.n - 66000)
        self.tail = _url(self.u, self.t0, self.n)[0]

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.p

    def seek(self, o, w=0):
        self.p = (0, self.p, self.n)[w] + o
        return self.p

    def read(self, k=-1):
        a, b = self.p, self.n if k is None or k < 0 else min(self.n, self.p + k)
        self.p = max(a, b)
        if b <= a:
            return b""
        return self.tail[a - self.t0:b - self.t0] if a >= self.t0 else _url(self.u, a, b)[0]


@lru_cache(maxsize=None)
def _zip(url):
    return zipfile.ZipFile(_Door(url))


def _get(url, f, andar=None):
    """andar = zip ke andar ki file"""
    if f.exists():
        return f
    f.parent.mkdir(parents=True, exist_ok=True)
    b = _zip(url).read(andar) if andar else _url(url)[0]
    t = f.with_name(f.name + ".tmp")
    t.write_bytes(b)
    t.replace(f)
    return f


@lru_cache(maxsize=None)
def lao(ref):
    """list ki cheez -> teend.model() ka naam (zaroorat ho to utaar kar)"""
    r = dhoondo(ref)
    p = r["file"].removeprefix("stickman/models3d/")
    if r["git_branch"] == "main" and (D.LIB / p).exists():
        return p.rsplit(".", 1)[0]
    f = D.LIB / "_net" / p.replace(".zip/", "/")
    if r["git_branch"] in ("main", "3d-library"):
        u = RAW + r["git_branch"] + "/" + urllib.parse.quote(r["file"])
    else:
        u = r["link"]
    _get(u, f, p.split(".zip/", 1)[1] if u.endswith(".zip") else None)
    if f.suffix == ".gltf":                                            # saath ki .bin aur photo
        j = json.loads(f.read_text())
        for x in j.get("buffers", []) + j.get("images", []):
            if x.get("uri") and not x["uri"].startswith("data:"):
                _get(urllib.parse.urljoin(u, x["uri"]), f.parent / urllib.parse.unquote(x["uri"]))
    elif f.read_bytes()[:4] != b"glTF":
        f.unlink()
        raise ValueError(f"{ref}: GLB nahi mili")
    return str(f.relative_to(D.LIB)).rsplit(".", 1)[0]


@lru_cache(maxsize=None)
def chaal(kaun):
    """asli insaan ki 25 chaalein (male/female) -> teend.model() ka naam"""
    n = f"rocketbox-anims-{kaun}"
    with open(D.LIB / "LIST.csv", encoding="utf-8-sig", newline="") as f:
        r = next(r for r in csv.DictReader(f) if r["naam"] == n)
    return str(_get(r["link"], D.LIB / "_net" / "rocketbox-threejs-animations" / f"{n}.glb", f"{n}.glb").relative_to(D.LIB))[:-4]


@lru_cache(maxsize=None)
def naap(name):
    m = D.model(name)
    g = m.bones(m.pose()) if m.joints else None
    V = []
    for p in m.prims:
        q = p["pos"]
        if p["skin"]:
            q = np.einsum("nk,nkij,nj->ni", p["wt"], g[p["sk"]][p["jn"].astype(int)], np.c_[q, np.ones(len(q))])[:, :3]
        V.append(q)
    V = np.concatenate(V)
    return V.min(0), V.max(0), g


def rakho(n, x=0, z=0, y=0, yaw=0, h=None, w=None, bada=None):
    """scene ke liye: zameen par tika, beech se ghuma, h unchai (ya w chaudai, ya bada = sabse lambi taraf)"""
    nm = lao(n)
    lo, hi, g = naap(nm)
    d = np.maximum(hi - lo, 1e-6)
    s = h / d[1] if h else w / max(d[0], d[2]) if w else (bada or 1.0) / d.max()
    o = dict(m=D.model(nm), key=nm, M=D.place(x, y, z, yaw, s) @ D.trs((-(lo[0] + hi[0]) / 2, -lo[1], -(lo[2] + hi[2]) / 2)))
    if g:
        o["bones"] = g
    return o


def kahani_ki(st):
    """is kahani mein list ki kaunsi cheezein hain"""
    out = []
    for sc in st["scenes"]:
        out += [c["n"] for c in sc.get("cheezein", [])]
        for h in [sc.get("hold") or {}] + [b.get("hold") or {} for b in sc["beats"]]:
            out += [v[0] for v in h.values() if isinstance(v, tuple)]
    return sorted(set(out), key=str)


if __name__ == "__main__":
    if sys.argv[1:] == ["--kahani"]:
        import teend_bank
        for st in teend_bank.BANK:
            print(st["title"], [lao(n) for n in kahani_ki(st)] or "(list ki koi cheez nahi)")
    else:
        for r in khojo(sys.argv[1:]):
            print(f"{r['no']:>5}  {stem(r):42.42} {r['pack']:24.24} anim {r['animation_kitni'] or 0:>3}  {r['kya_hai'][:90]}")
