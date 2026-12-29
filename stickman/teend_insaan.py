"""Asli insaan (Microsoft Rocketbox): 80 haddiyan, haath-ungliyan hilti hain, shabd ke hisaab se hont, palak, haav-bhaav.

Model repo mein nahi rakhe: video bante waqt teend_list.lao() Rocketbox ki release se sirf wahi file laata hai.
Kahani mein act ke naam: KLIP. Baithne ke liye kursi scene ki "cheezein" mein rakho (seat ki unchai ~.27 x h).
"""
import math
from functools import lru_cache

import numpy as np

import teend as D
import teend_list as L

INSAAN = {   # naam: model (LIST ka naam), aurat/aadmi ki chaal, h unchai (billi ~.75), awaaz, caption ka rang
    "havaldar": dict(m="Police_Male_01", chaal="male", h=1.3, voice="m|Aman", hi=(130, 180, 255)),
    "raju": dict(m="Wood_Male_01", chaal="male", h=1.28, voice="m|Varun", hi=(255, 214, 120)),
    "vicky": dict(m="Male_Adult_17", chaal="male", h=1.28, voice="m|Karan", hi=(120, 200, 255)),
    "mistri": dict(m="Construction_Male_08", chaal="male", h=1.28, voice="m|Nikhil", hi=(255, 226, 70)),
    "sahab": dict(m="Business_Male_05", chaal="male", h=1.32, voice="m|Suresh", hi=(200, 160, 255)),
    "babu": dict(m="Business_Male_06", chaal="male", h=1.27, voice="m|Sanjay", hi=(235, 235, 235)),
    "bhaiya": dict(m="Male_Adult_07", chaal="male", h=1.29, voice="m|Yash", hi=(255, 170, 110)),
    "doctor": dict(m="Medical_Male_03", chaal="male", h=1.3, voice="old_m|Suresh", hi=(150, 230, 220)),
    "guard": dict(m="Security_Male_01", chaal="male", h=1.28, voice="old_m|Yash", hi=(190, 205, 235)),
    "madam": dict(m="Business_Female_01", chaal="female", h=1.22, voice="f|Isha", hi=(255, 130, 170)),
    "didi": dict(m="Female_Adult_11", chaal="female", h=1.2, voice="f|Neha", hi=(255, 176, 90)),
    "mummy": dict(m="Female_Adult_09", chaal="female", h=1.2, voice="f|Radha", hi=(255, 150, 200)),
    "nurse": dict(m="Medical_Female_01", chaal="female", h=1.2, voice="f|Sunita", hi=(160, 235, 190)),
    "bittu": dict(m="Male_Child_01", chaal="male", h=0.95, voice="kid_m|Sanjay", hi=(255, 220, 60)),
}
KLIP = {     # kahani ka naam: (clip, raftaar)
    "idle": ("idle", 1), "walk": ("walk", 1), "run": ("walk", 1.65), "tahalna": ("stroll", 1), "call": ("wave", 1), "wave": ("wave", 1), "look": ("idle_look_around", 1), "yawn": ("yawn", 1), "phone": ("phone_talk", 1),
    "text": ("phone_text", 1), "drink": ("drink", 1), "eat": ("drink", 1), "akhbaar": ("newspaper", 1), "knock": ("knock_door", 1), "kaam": ("work_table", 1), "baitho": ("sit_down_chair", 1.25),
    "baitha": ("sit_chair_idle", 1), "utho": ("stand_up_chair", 1.25), "hit": ("idle", 1), "jump": ("idle", 1),
}
ONCE = {"wave", "call", "look", "yawn", "knock", "baitho", "utho", "hit", "jump"}
BAAD = {"baitho": "baitha"}                                          # ek baar wale clip ke baad kya
CHAAL = {"walk", "run", "tahalna"}
VIS = ["AA_VI_00_Sil", "AA_VI_01_PP", "AA_VI_02_FF", "AA_VI_03_TH", "AA_VI_04_DD", "AA_VI_05_KK", "AA_VI_06_CH", "AA_VI_07_SS", "AA_VI_08_nn", "AA_VI_09_RR", "AA_VI_10_aa", "AA_VI_11_E", "AA_VI_12_I", "AA_VI_13_O", "AA_VI_14_U"]
_MAATRA = {**dict.fromkeys("आाऑॉ", 10), **dict.fromkeys("इईिी", 12), **dict.fromkeys("एऐेैऍॅ", 11), **dict.fromkeys("ओऔोौ", 13), **dict.fromkeys("उऊुू", 14), "अ": 10, "ऋ": 9, "ृ": 9}
_VYANJAN = {**dict.fromkeys("पफबभम", 1), "व": 2, **dict.fromkeys("तथदध", 3), **dict.fromkeys("टठडढल", 4), **dict.fromkeys("कखगघङह", 5), **dict.fromkeys("चछजझशषञ", 6), "स": 7, **dict.fromkeys("नण", 8), "र": 9, "य": 12}


def _d(**k):
    """chhote naam -> asli morph (L/R dono)"""
    N = dict(muskaan=("AK_44_MouthSmileLeft", "AK_45_MouthSmileRight"), udaas=("AK_30_MouthFrownLeft", "AK_31_MouthFrownRight"), bhau_neeche=("AK_01_BrowDownLeft", "AK_02_BrowDownRight"), bhau_andar=("AK_03_BrowInnerUp",),
             bhau_upar=("AK_04_BrowOuterUpLeft", "AK_05_BrowOuterUpRight", "AK_03_BrowInnerUp"), aankh_badi=("AK_21_EyeWideLeft", "AK_22_EyeWideRight"), aankh_chhoti=("AK_19_EyeSquintLeft", "AK_20_EyeSquintRight"),
             jabda=("AK_25_JawOpen",), naak=("AK_50_NoseSneerLeft", "AK_51_NoseSneerRight"))
    return {m: v for n, v in k.items() for m in N[n]}


HAAV = {
    "shock": _d(bhau_upar=.9, aankh_badi=.9, jabda=.16), "excited": _d(muskaan=.55, bhau_upar=.45, aankh_badi=.3), "happy": _d(muskaan=.65, aankh_chhoti=.3), "funny": _d(muskaan=.42, bhau_upar=.2), "proud": _d(muskaan=.45, bhau_upar=.3, aankh_chhoti=.2),
    "sad": _d(udaas=.7, bhau_andar=.8), "cry": _d(udaas=.85, bhau_andar=.95, aankh_chhoti=.5), "angry": _d(bhau_neeche=.95, naak=.45, aankh_chhoti=.35, udaas=.3), "scared": _d(bhau_andar=.9, aankh_badi=.8, udaas=.3),
}
SADA = _d(muskaan=.12)


def hont(text, amp):
    """likhe shabd + awaaz ki leher -> har frame mein hont ka aakaar (n, 15)"""
    s = []                                                            # (viseme, kitna lamba)
    
    for i, c in enumerate(text):
        nx = text[i + 1:i + 2]
        if c in _MAATRA:
            s.append((_MAATRA[c], 1.5))
        elif c in _VYANJAN:
            s.append((_VYANJAN[c], .7))
            if nx and nx not in _MAATRA and nx != "्" and nx not in " ,.!?।":   # chhupa hua "a"
                s.append((10, .7))
    n = len(amp)
    out = np.zeros((n, 15))
    if not s or not n:
        return out
    e = np.cumsum(np.asarray(amp, float) + .04)                       # chuppi mein shabd aage na badhe
    e = e / e[-1]
    ed = np.cumsum([w for _, w in s]) / sum(w for _, w in s)
    k = np.minimum(np.searchsorted(ed, e), len(s) - 1)
    a = np.clip(np.asarray(amp, float), 0, 1)
    for i in range(n):
        v = s[k[i]][0]
        out[i, v] = (.30 + .60 * a[i]) if v >= 10 else .75 * min(1, .35 + a[i])
    q = np.pad(out, ((2, 2), (0, 0)))
    return q[:-4] * .1 + q[1:-3] * .22 + q[2:-2] * .36 + q[3:-1] * .22 + q[4:] * .1


@lru_cache(maxsize=None)
def tayyar(w):
    """(model naam, model, chaal model, chaal ki haddi -> model ki haddi, pelvis ka anupaat, size)"""
    ro = INSAAN[w]
    nm = L.lao(ro["m"])
    m, c = D.model(nm), D.model(L.chaal(ro["chaal"]))
    inv = {i: n for n, i in c.idx.items()}
    lo, hi, _ = L.naap(nm)
    pv = "Bip01 Pelvis"
    return nm, m, c, {i: m.idx[n] for i, n in inv.items() if n in m.idx}, m.rest[m.idx[pv]][0][1] / c.rest[c.idx[pv]][0][1], ro["h"] / (hi[1] - lo[1])


def dur(w, clip):
    k, v = KLIP[clip]
    return .6 if clip in ("hit", "jump") else tayyar(w)[2].clips[k][0] / v


@lru_cache(maxsize=None)
def _aage(w, k):
    """clip mein pelvis kitna khisakta hai (poore clip mein)"""
    c = tayyar(w)[2]
    v = next(x[3] for x in c.clips[k][1] if x[0] == c.idx["Bip01 Pelvis"] and x[1] == "translation")
    return v[-1] - v[0]


def raftaar(w, clip):
    """unit/s: itni hi tez khiskao to pair nahi phisalte"""
    k, v = KLIP[clip]
    _, _, c, _, r, s = tayyar(w)
    return _aage(w, k)[2] / c.clips[k][0] * r * s * v


def _clip(w, clip, t):
    """{model ki haddi: {path: value}}"""
    k, v = KLIP.get(clip) or (clip, 1)
    _, _, c, mp, r, _ = tayyar(w)
    once, d = clip in ONCE and clip not in ("hit", "jump"), c.clips[k][0]
    t = t * v
    out = {}
    for i, p in c.sample(k, t, not once).items():
        if i not in mp:
            continue
        q = {"rotation": p["rotation"]} if "rotation" in p else {}
        if "translation" in p and i == c.idx["Bip01 Pelvis"]:
            x = p["translation"].copy()
            if clip in CHAAL:
                x[2] -= _aage(w, k)[2] * ((t % d) / d)                # aage badhna kahani karti hai
            q["translation"] = x * r
        out[mp[i]] = q
    return out


def _mila(a, b, u, sirf=None):
    if u <= 0:
        return a
    out = dict(a)
    for i in set(a) | set(b):
        if sirf is not None and i not in sirf:
            continue
        p, q, o = a.get(i, {}), b.get(i, {}), {}
        for k in set(p) | set(q):
            if k in p and k in q:
                o[k] = D.nlerp(p[k], q[k], u) if k == "rotation" else p[k] + (q[k] - p[k]) * u
            else:
                o[k] = p.get(k, q.get(k))
        out[i] = o
    return out


@lru_cache(maxsize=None)
def _hissa(w, kaun):
    """kamar ke upar / sirf gardan-sir ki haddiyan"""
    m = tayyar(w)[1]
    root = m.idx["Bip01 Spine1" if kaun == "upar" else "Bip01 Neck"]
    out = set()
    for i in range(len(m.nodes)):
        j = i
        while j is not None and j != root:
            j = m.par.get(j)
        if j == root:
            out.add(i)
    return frozenset(out)


def _lahar(t, a, b, r=.28):
    """a..b ke bich 1, kinare naram"""
    x = min((t - a + r * .6) / r, (b + r - t) / r)
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def cheezein(w, a, t, vis, bol, chauk=99.0, bada=1.0):
    """a = Film.where(); vis = is frame ke hont (15); bol = [(t0, t1, kaun, bhaav)]; chauk = chaunke kitni der hui -> (items, sir, daayan haath)"""
    nm, m, _, _, _, s = tayyar(w)
    ph = sum(map(ord, w)) * .7
    clip, khada = a["clip"], a["clip"] in ("idle", "hit", "jump")
    off = 0 if clip in ONCE or clip in CHAAL else ph
    P = _clip(w, clip, a["ct"] + off)
    if a["pu"] > 0:
        b = a["prev"]
        P = _mila(P, _clip(w, b[2], t - b[0] + (0 if b[2] in ONCE or b[2] in CHAAL else ph)), a["pu"])
    me = max([_lahar(t, x, y) for x, y, k, _ in bol if k == w] or [0])
    ot = max([_lahar(t, x, y, .5) for x, y, k, _ in bol if k != w] or [0])
    if khada and ot > me:
        P = _mila(P, _clip(w, "listen", t + ph), ot * .8)
    if me > 0:
        P = _mila(P, _clip(w, "talk", t + ph), me, None if khada else _hissa(w, "sir" if clip in ("phone", "text", "drink", "eat", "akhbaar", "wave", "call", "knock", "kaam", "baitho", "utho", "yawn") else "upar"))
    k = max(0.0, 1 - chauk / .55) if chauk >= 0 else 0.0
    ov = {}
    amp = float(max(vis[10:])) if len(vis) else 0.0
    nod = me * (math.sin(t * 6.1 + ph) * 2.2 + 4 * amp)
    ov[m.idx["Bip01 Head"]] = lambda v, G: [v[0], D.turn((1, 0, 0), nod - 9 * k, v[1], G), v[2]]
    if k:
        ov[m.idx["Bip01 Spine1"]] = lambda v, G: [v[0], D.turn((1, 0, 0), -11 * k, v[1], G), v[2]]
    g = m.pose(P, None, 0, ov)

    bh, best = dict(SADA), 0.0                                        # chehre ka bhaav: apni line par, phir dheere sada
    for x, y, kn, em in bol:
        if kn == w and t >= x - .15:
            u = _lahar(t, x, y + .5, .35)
            if u > best:
                best, bh = u, {n: HAAV.get(em, HAAV["funny"]).get(n, 0) * u + SADA.get(n, 0) * (1 - u) for n in set(HAAV.get(em, HAAV["funny"])) | set(SADA)}
    if 0 <= chauk < 1.6:
        u = _lahar(chauk, .05, 1.2, .2)
        bh = {n: max(bh.get(n, 0) * (1 - u), HAAV["shock"].get(n, 0) * u) for n in set(bh) | set(HAAV["shock"])}
    if clip == "yawn":
        u = math.sin(min(1, a["ct"] / dur(w, "yawn")) * math.pi) ** 2
        bh = {"AK_25_JawOpen": .8 * u, "AK_19_EyeSquintLeft": u, "AK_20_EyeSquintRight": u}
    bl = (t + ph * .37) % 3.4
    if bl < .16 and not 0 <= chauk < .9:
        u = 1 - abs(bl - .08) / .08
        bh = dict(bh, AK_09_EyeBlinkLeft=u, AK_10_EyeBlinkRight=u)
        for n in ("AK_21_EyeWideLeft", "AK_22_EyeWideRight"):
            bh.pop(n, None)
    for n, v in zip(VIS, vis):
        if v > .01:
            bh[n] = float(v)
    y = a["y"] + (.05 * math.sin(k * math.pi) if clip in ("hit", "jump") else 0)
    M = D.place(a["x"], y, a["z"], a["yaw"], s * bada)
    H = M @ g[m.idx["Bip01 Head"]]
    return [dict(m=m, key=(nm, w), M=M, bones=m.bones(g), morph=bh, rim=.12)], (H @ np.array([0, 0, 0, 1]))[:3], (M @ g[m.idx["Bip01 R Finger1"]])[:3, 3]
