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
REL = "https://github.com/yavnish3/test_demo_y_v/releases/download/"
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


def _get(url, f):
    if f.exists():
        return f
    f.parent.mkdir(parents=True, exist_ok=True)
    for k in range(4):
        try:
            b = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "image-search/1.0"}), timeout=60).read()
            break
        except Exception:
            if k == 3:
                raise
            time.sleep(2 + 3 * k)
    t = f.with_name(f.name + ".tmp")
    t.write_bytes(b)
    t.replace(f)
    return f


class _Door(io.RawIOBase):
    """GitHub release ki badi zip, bina poori utaare: jitna hissa chahiye utna hi aata hai"""

    def __init__(self, url):
        self.url, self.at, self.n = url, 0, 0
        self.n = int(self._part("bytes=0-0")[1].rsplit("/", 1)[1])

    def _part(self, rng):
        for k in range(4):
            try:
                with urllib.request.urlopen(urllib.request.Request(self.url, headers={"User-Agent": "image-search/1.0", "Range": rng}), timeout=60) as r:
                    if r.status != 206:
                        raise OSError(f"zip ka hissa nahi mila ({r.status})")
                    return r.read(), r.headers["Content-Range"]
            except Exception:
                if k == 3:
                    raise
                time.sleep(2 + 3 * k)

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.at

    def seek(self, o, w=0):
        self.at = (0, self.at, self.n)[w] + o
        return self.at

    def readinto(self, b):
        k = min(len(b), self.n - self.at)
        if k <= 0:
            return 0
        b[:k] = self._part(f"bytes={self.at}-{self.at + k - 1}")[0]
        self.at += k
        return k


@lru_cache(maxsize=None)
def _zip(url):
    return zipfile.ZipFile(io.BufferedReader(_Door(url), 1 << 18))


def _se_zip(tag, path, f):
    """mint/space-1.zip/the-moon.glb -> apni release ki space-1.zip mein se sirf wahi file"""
    z, n = path.split(".zip/", 1)
    a = _zip(f"{REL}{tag}/{z.rsplit('/', 1)[-1]}.zip")
    b = a.read(next(x for x in a.namelist() if x == n or x.endswith("/" + n)))
    f.parent.mkdir(parents=True, exist_ok=True)
    t = f.with_name(f.name + ".tmp")
    t.write_bytes(b)
    t.replace(f)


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
        _get(u, f)
    elif not f.exists():                                               # "release mint-3d": apne hi GitHub ki zip se
        _se_zip(r["git_branch"].split()[-1], p, f)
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
