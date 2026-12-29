"""3D engine (moderngl, bina Blender): GLB/GLTF padho, haddi wali animation chalao, naram parchhai ke saath frame banao.

GitHub par bina GPU ke bhi chalta hai (EGL + llvmpipe). Models: stickman/models3d (sab CC0).
"""
import base64
import io
import json
import math
import struct
import sys
import urllib.parse
from functools import lru_cache
from pathlib import Path

import moderngl
import numpy as np
from PIL import Image

import meshopt

LIB = Path(__file__).resolve().parent / "models3d"
CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
MAXJ = 84


# ───────────── ganit (column vector, row-major numpy)
def trs(t=(0, 0, 0), q=(0, 0, 0, 1), s=(1, 1, 1)):
    x, y, z, w = q
    m = np.eye(4)
    m[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                          [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                          [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * np.asarray(s, float)
    m[:3, 3] = t
    return m


def place(x=0, y=0, z=0, yaw=0, s=1.0, pitch=0, roll=0):
    """yaw/pitch/roll degree mein"""
    a, b, c = (math.radians(v) / 2 for v in (yaw, pitch, roll))
    q = qmul(qmul((0, math.sin(a), 0, math.cos(a)), (math.sin(b), 0, 0, math.cos(b))), (0, 0, math.sin(c), math.cos(c)))
    return trs((x, y, z), q, (s, s, s) if np.isscalar(s) else s)


def qmul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def nlerp(a, b, u):
    a, b = np.asarray(a, float), np.asarray(b, float)
    if (a * b).sum() < 0:
        b = -b
    q = a + (b - a) * u
    return q / np.linalg.norm(q)


def look(eye, at, up=(0, 1, 0)):
    eye = np.asarray(eye, float)
    f = np.asarray(at, float) - eye
    f /= np.linalg.norm(f)
    r = np.cross(f, up)
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    m = np.eye(4)
    m[0, :3], m[1, :3], m[2, :3] = r, u, -f
    m[:3, 3] = -m[:3, :3] @ eye
    return m


def persp(fov, asp, n=.1, f=120.0):
    k = 1 / math.tan(math.radians(fov) / 2)
    return np.array([[k / asp, 0, 0, 0], [0, k, 0, 0], [0, 0, (f + n) / (n - f), 2 * f * n / (n - f)], [0, 0, -1, 0]])


def ortho(r, n, f):
    return np.array([[1 / r, 0, 0, 0], [0, 1 / r, 0, 0], [0, 0, -2 / (f - n), -(f + n) / (f - n)], [0, 0, 0, 1]])


# ───────────── model
class Model:
    def __init__(self, name):
        f = next(p for p in (LIB / f"{name}.glb", LIB / f"{name}.gltf") if p.exists())
        raw, self.bin = f.read_bytes(), None
        if f.suffix == ".glb":
            n = struct.unpack("<I", raw[12:16])[0]
            j = json.loads(raw[20:20 + n])
            self.bin = raw[28 + n:]
        else:
            j = json.loads(raw)
        self.name, self.j, self.dir = name, j, f.parent
        if "KHR_draco_mesh_compression" in j.get("extensionsRequired", []):
            raise ValueError(f"{name}: Draco se dabi file, pehle kholo")
        self.bufs = [self._uri(b["uri"]) if b.get("uri") else self.bin for b in j["buffers"]]
        self._khula = {}
        self.nodes = j["nodes"]
        self.par = {c: i for i, n in enumerate(self.nodes) for c in n.get("children", [])}
        self.idx = {n.get("name"): i for i, n in enumerate(self.nodes)}
        self.rest = [self._trs(n) for n in self.nodes]
        self.order = sorted(range(len(self.nodes)), key=self._depth)
        self.skins = [(k["joints"], self.acc(k["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float)) for k in j.get("skins", [])]
        self.joints = self.skins[0][0] if self.skins else []
        self.clips = {}
        for a in j.get("animations", []):
            ch = []
            for c in a["channels"]:
                s = a["samplers"][c["sampler"]]
                if c["target"].get("node") is None or c["target"]["path"] == "weights":
                    continue
                v = self.acc(s["output"]).astype(float)
                if s.get("interpolation") == "CUBICSPLINE":
                    v = v[1::3]
                ch.append((c["target"]["node"], c["target"]["path"], self.acc(s["input"]).ravel().astype(float), v, s.get("interpolation") == "STEP"))
            self.clips[a["name"]] = (max(c[2][-1] for c in ch), ch)
        self.prims = self._prims()
        P_ = np.concatenate([p["pos"] for p in self.prims] or [np.zeros((1, 3))])        # sirf animation wali file mein mesh nahi
        self.lo, self.hi = P_.min(0), P_.max(0)

    def _depth(self, i):
        d = 0
        while i in self.par:
            i, d = self.par[i], d + 1
        return d

    @staticmethod
    def _trs(n):
        if "matrix" in n:
            m = np.array(n["matrix"], float).reshape(4, 4).T
            return ("m", m)
        return (np.array(n.get("translation", (0, 0, 0)), float), np.array(n.get("rotation", (0, 0, 0, 1)), float), np.array(n.get("scale", (1, 1, 1)), float))

    def _uri(self, u):
        return base64.b64decode(u.split(",", 1)[1]) if u.startswith("data:") else (self.dir / urllib.parse.unquote(u)).read_bytes()

    def _bv(self, i):
        """(bytes, kahan se, kadam); meshopt se dabi ho to kholkar"""
        v = self.j["bufferViews"][i]
        e = v.get("extensions", {}).get("EXT_meshopt_compression")
        if not e:
            return self.bufs[v["buffer"]], v.get("byteOffset", 0), v.get("byteStride")
        if i not in self._khula:
            o = e.get("byteOffset", 0)
            self._khula[i] = meshopt.kholo(self.bufs[e["buffer"]][o:o + e["byteLength"]], e)
        return self._khula[i], 0, v.get("byteStride")

    def acc(self, i):
        a = self.j["accessors"][i]
        out = self._acc(a)
        if "sparse" in a:                                            # sirf kuch bindu badle hain
            sp, out = a["sparse"], out.copy()
            k = self._acc(dict(sp["indices"], count=sp["count"], type="SCALAR")).ravel()
            out[k] = self._acc(dict(sp["values"], count=sp["count"], type=a["type"], componentType=a["componentType"], normalized=a.get("normalized")))
        return out

    def _acc(self, a):
        dt, n = np.dtype(CT[a["componentType"]]), NC[a["type"]]
        if "bufferView" not in a:                                    # khaali accessor = sab zero
            return np.zeros((a["count"], n), np.float32 if a.get("normalized") else dt)
        b, o, st = self._bv(a["bufferView"])
        off, st = o + a.get("byteOffset", 0), st or dt.itemsize * n
        if st == dt.itemsize * n:
            out = np.frombuffer(b, dt, a["count"] * n, off).reshape(-1, n)
        else:
            out = np.ndarray((a["count"], n), dt, b, off, (st, dt.itemsize)).copy()
        if a.get("normalized"):
            out = out.astype(np.float32) / np.iinfo(dt).max
        return out

    def _img(self, ti):
        t = self.j["textures"][ti]
        t = self.j["images"][t.get("extensions", {}).get("EXT_texture_webp", t).get("source", t.get("source"))]
        if t.get("uri"):
            b = self._uri(t["uri"])
        else:
            v = self.j["bufferViews"][t["bufferView"]]
            o = v.get("byteOffset", 0)
            b = self.bufs[v["buffer"]][o:o + v["byteLength"]]
        return Image.open(io.BytesIO(b)).convert("RGBA")

    def _prims(self):
        glob = self.pose()
        out = []
        for i, n in enumerate(self.nodes):
            if "mesh" not in n or any(f"_LOD{k}" in (n.get("name") or "") for k in range(1, 6)):
                continue
            for p in self.j["meshes"][n["mesh"]]["primitives"]:
                if p.get("mode", 4) != 4:
                    continue
                A = p["attributes"]
                pos = self.acc(A["POSITION"]).astype(np.float32)
                idx = self.acc(p["indices"]).ravel().astype(np.int32) if "indices" in p else np.arange(len(pos), dtype=np.int32)
                if "NORMAL" in A:
                    nrm = self.acc(A["NORMAL"]).astype(np.float32)
                else:
                    nrm = np.zeros_like(pos)
                    tri = pos[idx.reshape(-1, 3)]
                    fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
                    for k in range(3):
                        np.add.at(nrm, idx.reshape(-1, 3)[:, k], fn)
                uv = self.acc(A["TEXCOORD_0"]).astype(np.float32) if "TEXCOORD_0" in A else np.zeros((len(pos), 2), np.float32)
                skin = "JOINTS_0" in A and "skin" in n
                if skin:
                    jn, wt = self.acc(A["JOINTS_0"]).astype(np.float32), self.acc(A["WEIGHTS_0"]).astype(np.float32)
                    bad = ~np.isfinite(wt).all(1) | (np.nan_to_num(wt).sum(1) < 1e-4)
                    if bad.any() and not bad.all():                                                    # kuch files mein wazan NaN hai: paas wale bindu ka le lo
                        ok = np.flatnonzero(~bad)
                        near = [ok[np.argmin(((pos[ok] - pos[b]) ** 2).sum(1))] for b in np.flatnonzero(bad)]
                        jn, wt = jn.copy(), wt.copy()
                        jn[bad], wt[bad] = jn[near], wt[near]
                    elif bad.all():
                        wt = np.tile(np.array([1, 0, 0, 0], np.float32), (len(wt), 1))
                else:                                                                                  # bina haddi: jagah pakki karo, ek hi haddi
                    m = glob[i]
                    pos = (pos @ m[:3, :3].T + m[:3, 3]).astype(np.float32)
                    nrm = (nrm @ np.linalg.inv(m[:3, :3])).astype(np.float32)
                    jn = np.zeros((len(pos), 4), np.float32)
                    wt = np.tile(np.array([1, 0, 0, 0], np.float32), (len(pos), 1))
                mo = [np.zeros((len(pos), 3), np.float32) if "POSITION" not in t else self.acc(t["POSITION"]).astype(np.float32) for t in p.get("targets", [])]
                if mo and not skin:
                    mo = [(d @ glob[i][:3, :3].T).astype(np.float32) for d in mo]
                mn = self.j["meshes"][n["mesh"]].get("extras", {}).get("targetNames") or [str(k) for k in range(len(mo))]
                mt = self.j.get("materials", [{}])[p.get("material", 0)] if "material" in p else {}
                pb = mt.get("pbrMetallicRoughness", {})
                tx = pb.get("baseColorTexture", {}).get("index")
                em = mt.get("emissiveTexture", {}).get("index")
                out.append(dict(pos=pos, nrm=nrm, uv=uv, jn=jn, wt=wt, idx=idx, skin=skin, sk=n.get("skin", 0), node=i, morph=dict(zip(mn, mo)),
                                tex=self._img(tx) if tx is not None else None, etex=self._img(em) if em is not None else None,
                                col=tuple(pb.get("baseColorFactor", (1, 1, 1, 1))), emi=tuple(mt.get("emissiveFactor", (0, 0, 0))),
                                near=bool(self.j.get("samplers")) and self.j["samplers"][0].get("magFilter") == 9728))
        return out

    # animation
    def sample(self, clip, t, loop=True):
        """{node: {path: value}}"""
        dur, ch = self.clips[clip]
        t = t % dur if loop else min(max(t, 0), dur)
        out = {}
        for node, path, ts, vs, step in ch:
            k = int(np.clip(np.searchsorted(ts, t, "right") - 1, 0, len(ts) - 1))
            if k >= len(ts) - 1 or step:
                v = vs[k]
            else:
                u = min(1, max(0, (t - ts[k]) / max(1e-6, ts[k + 1] - ts[k])))
                v = nlerp(vs[k], vs[k + 1], u) if path == "rotation" else vs[k] + (vs[k + 1] - vs[k]) * u
            out.setdefault(node, {})[path] = v
        return out

    def pose(self, a=None, b=None, u=0.0, over=None):
        """a, b = sample(); u = b ka hissa; over = haddi khud ghumana"""
        g = [None] * len(self.nodes)
        for i in self.order:
            r = self.rest[i]
            if r[0] is not None and isinstance(r[0], str):
                m = r[1]
            else:
                v = []
                for k, path in enumerate(("translation", "rotation", "scale")):
                    x = (a or {}).get(i, {}).get(path, r[k])
                    if b is not None and u > 0:
                        y = b.get(i, {}).get(path, r[k])
                        x = nlerp(x, y, u) if k == 1 else x + (y - x) * u
                    v.append(x)
                if over and i in over:                                   # over = {node: fn([t, q, s], parent ka matrix) -> [t, q, s]}
                    v = over[i](v, g[self.par[i]] if i in self.par else np.eye(4))
                m = trs(*v)
            g[i] = g[self.par[i]] @ m if i in self.par else m
        return g

    def bones(self, glob):
        """har skin (kapde, sir, pair alag ho sakte hain) ki haddiyan"""
        return [np.stack([glob[j] @ ibm[k] for k, j in enumerate(js)]) for js, ibm in self.skins]


@lru_cache(maxsize=256)
def model(name):
    return Model(name)


@lru_cache(maxsize=64)
def part(name, node):
    """(us hisse ke prims, uska kabza) jaise fridge ka darwaza; node="" = bina hisson ke bacha model"""
    m = model(name)
    kids = {i for i, n in enumerate(m.nodes) if i in m.par}
    if node:
        i = next(k for k, n in enumerate(m.nodes) if n["name"].endswith(node))
        return [p for p in m.prims if p["node"] == i], m.pose()[i][:3, 3]
    return [p for p in m.prims if p["node"] not in kids], np.zeros(3)


def turn(axis, deg, q, G):
    """q ko duniya ke axis ke gird ghumao (G = parent ka matrix)"""
    a = np.linalg.solve(G[:3, :3], np.asarray(axis, float))
    a /= np.linalg.norm(a)
    h = math.radians(deg) / 2
    return np.array(qmul(tuple(a * math.sin(h)) + (math.cos(h),), tuple(q)))


# ───────────── chitra
VS = """#version 330
uniform mat4 VP; uniform mat4 M; uniform mat4 B[%d]; uniform int skin;
in vec3 pos; in vec3 nrm; in vec2 uv; in vec4 jn; in vec4 wt;
out vec3 wp; out vec3 wn; out vec2 tc;
void main(){
  mat4 S = mat4(1.0);
  if(skin==1) S = B[int(jn.x)]*wt.x + B[int(jn.y)]*wt.y + B[int(jn.z)]*wt.z + B[int(jn.w)]*wt.w;
  mat4 W = M*S; vec4 p = W*vec4(pos,1.0);
  wp = p.xyz; wn = mat3(W)*nrm; tc = uv; gl_Position = VP*p;
}""" % MAXJ
FS_SH = """#version 330
void main(){}"""
FS = """#version 330
uniform sampler2D tex; uniform sampler2D etex; uniform sampler2DShadow shm;
uniform vec4 col; uniform vec3 emi; uniform int hastex; uniform int hasemi; uniform vec3 tint;
uniform mat4 LVP; uniform vec3 sund; uniform vec3 sunc; uniform vec3 skyc; uniform vec3 gndc; uniform vec3 eye;
uniform vec4 lp[2]; uniform vec3 lc[2];
uniform vec3 fogc; uniform vec2 fogr; uniform float rim; uniform float expo; uniform float flat_;
in vec3 wp; in vec3 wn; in vec2 tc; out vec4 o;
const vec2 D[12] = vec2[](vec2(-.33,-.41),vec2(-.84,-.07),vec2(-.70,.46),vec2(-.20,.62),vec2(.96,-.19),vec2(.47,-.48),
  vec2(.52,.77),vec2(.19,-.89),vec2(.51,.06),vec2(.90,.41),vec2(-.32,-.93),vec2(-.79,-.60));
float shade(vec3 n){
  vec4 q = LVP*vec4(wp + n*.03,1.0); vec3 p = q.xyz*.5+.5;
  if(p.x<0.||p.x>1.||p.y<0.||p.y>1.||p.z>1.) return 1.;
  float r = fract(52.98*fract(dot(gl_FragCoord.xy, vec2(.0671,.00584))))*6.283; mat2 R = mat2(cos(r),sin(r),-sin(r),cos(r));
  float s=0.; for(int i=0;i<12;i++) s += texture(shm, vec3(p.xy + R*D[i]*.0022, p.z-.0012));
  return s/12.;
}
vec3 film(vec3 x){ x*=expo; return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.); }
void main(){
  vec4 b = col; if(hastex==1){ vec4 t = texture(tex,tc); b *= vec4(pow(t.rgb,vec3(2.2)),t.a); }
  if(b.a<.4) discard;
  b.rgb *= tint;
  vec3 n = normalize(wn); vec3 v = normalize(eye-wp); if(dot(n,v)<0.) n=-n;
  float nl = dot(n,sund); float sh = shade(n);
  float df = smoothstep(-.12,1.,nl)*sh;
  vec3 amb = mix(gndc,skyc,n.y*.5+.5);
  amb *= mix(.62,1.,smoothstep(0.,.55,wp.y+ (n.y>.8?.55:0.)));
  vec3 L = amb + sunc*df;
  for(int i=0;i<2;i++){ vec3 d = lp[i].xyz-wp; float r2 = dot(d,d); L += lc[i]*max(0.,dot(n,normalize(d))*.7+.3)/(1.+r2*lp[i].w); }
  vec3 h = normalize(sund+v); float sp = pow(max(0.,dot(n,h)),42.)*.16*sh;
  float fr = pow(1.-max(0.,dot(n,v)),3.5);
  vec3 c = mix(b.rgb*L, b.rgb, flat_) + sunc*sp + (skyc+sunc*.35)*fr*rim*(.4+.6*max(0.,n.y*.5+.5));
  if(hasemi==1) c += pow(texture(etex,tc).rgb,vec3(2.2))*emi;
  float fg = smoothstep(fogr.x,fogr.y,length(eye-wp)); c = mix(c,fogc,fg);
  o = vec4(pow(film(c),vec3(1./2.2)),1.);
}"""
VS_Q = "#version 330\nin vec2 p; out vec2 u; void main(){ u=p*.5+.5; gl_Position=vec4(p,.99999,1.); }"
FS_SKY = """#version 330
uniform vec3 top; uniform vec3 bot; uniform float mid; uniform float expo; in vec2 u; out vec4 o;
vec3 film(vec3 x){ x*=expo; return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.); }
void main(){ o=vec4(pow(film(mix(bot,top,smoothstep(mid,1.,u.y))),vec3(1./2.2)),1.); }"""

LIGHTS = {
    "subah": dict(sun=(.55, .75, .5), sunc=(2.3, 1.85, 1.3), sky=(.52, .64, .88), gnd=(.38, .32, .30), top=(.16, .42, .95), bot=(.80, .88, .95), fog=(.72, .82, .95), rim=.35, expo=.78),
    "din": dict(sun=(.35, .9, .45), sunc=(2.6, 2.45, 2.2), sky=(.7, .82, 1.0), gnd=(.42, .42, .38), top=(.10, .36, .92), bot=(.62, .80, .98), fog=(.66, .8, .95), rim=.3, expo=.78),
    "shaam": dict(sun=(.75, .42, .4), sunc=(3.0, 1.55, .8), sky=(.55, .42, .75), gnd=(.42, .26, .28), top=(.22, .16, .50), bot=(1.2, .52, .28), fog=(.95, .5, .36), rim=.5, expo=.8),
    "raat": dict(sun=(-.45, .8, .5), sunc=(.30, .40, .85), sky=(.13, .18, .42), gnd=(.08, .08, .16), top=(.01, .02, .09), bot=(.07, .10, .28), fog=(.05, .07, .2), rim=.5, expo=1.15),
    "ghar": dict(sun=(.4, .85, .6), sunc=(1.9, 1.6, 1.25), sky=(.72, .68, .70), gnd=(.42, .34, .30), top=(.5, .45, .42), bot=(.5, .45, .42), fog=(.5, .45, .42), rim=.25, expo=.85),
}


class Stage:
    def __init__(self, w=1080, h=1920, shadow=2048, samples=4):
        kw = {} if sys.platform == "darwin" else {"backend": "egl"}
        self.gl = g = moderngl.create_context(standalone=True, require=330, **kw)
        self.w, self.h = w, h
        self.p, self.ps = g.program(vertex_shader=VS, fragment_shader=FS), g.program(vertex_shader=VS, fragment_shader=FS_SH)
        self.pq = g.program(vertex_shader=VS_Q, fragment_shader=FS_SKY)
        self.quad = g.vertex_array(self.pq, [(g.buffer(np.array([-1, -1, 3, -1, -1, 3], "f4").tobytes()), "2f", "p")])
        samples = min(samples, g.max_samples)
        self.ms = g.framebuffer([g.renderbuffer((w, h), 4, samples=samples)], g.depth_renderbuffer((w, h), samples=samples))
        self.out = g.framebuffer([g.renderbuffer((w, h), 4)])
        self.sd = g.depth_texture((shadow, shadow))
        self.sd.compare_func, self.sd.repeat_x, self.sd.repeat_y = "<=", False, False
        self.sf = g.framebuffer(depth_attachment=self.sd)
        self.white = g.texture((1, 1), 4, b"\xff" * 4)
        self.cache, self.tex = {}, {}
        g.enable(moderngl.DEPTH_TEST)
        for k, v in (("tex", 0), ("etex", 1), ("shm", 2)):
            self.p[k].value = v

    def _tex(self, im, near):
        if im is None:
            return self.white
        key = (im.size, near, hash(im.tobytes()))
        if key not in self.tex:
            t = self.gl.texture(im.size, 4, im.tobytes())
            if near:
                t.filter = (moderngl.NEAREST_MIPMAP_LINEAR, moderngl.NEAREST)
            else:
                t.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
            t.build_mipmaps()
            self.tex[key] = t
        return self.tex[key]

    def mesh(self, prims, key):
        if key not in self.cache:
            res = []
            for p in prims:
                vb = self.gl.buffer(np.hstack([p["pos"], p["nrm"], p["uv"], p["jn"], p["wt"]]).astype("f4").tobytes())
                ib = self.gl.buffer(p["idx"].tobytes())
                full = self.gl.vertex_array(self.p, [(vb, "3f 3f 2f 4f 4f", "pos", "nrm", "uv", "jn", "wt")], ib)
                sh = self.gl.vertex_array(self.ps, [(vb, "3f 12x 8x 4f 4f", "pos", "jn", "wt")], ib)
                p = dict(p, vb=vb) if p.get("morph") else p
                res.append((full, sh, self._tex(p["tex"], p["near"]), self._tex(p["etex"], p["near"]) if p["etex"] else None, p))
            self.cache[key] = res
        return self.cache[key]

    def frame(self, items, eye, at, fov=32, light="din", center=(0, 0, 0), reach=9.0, lamps=(), fog=(26, 70), sky=True, expo=None):
        """items: [dict(m=Model ya prims, key, M=4x4, bones=None, tint=(1,1,1), flat=0, shadow=True, morph={"boca": 0..1}, rim=1 kinare ki chamak)]"""
        g, lt = self.gl, LIGHTS[light]
        sd = np.array(lt["sun"], float)
        sd /= np.linalg.norm(sd)
        ce = np.asarray(center, float)
        lvp = ortho(reach, .1, 60) @ look(ce + sd * 28, ce)
        tb = lambda m: np.asarray(m, "f4").T.tobytes()  # noqa: E731
        draw = [(self.mesh(it["m"].prims if isinstance(it["m"], Model) else it["m"], it["key"]), it) for it in items]

        for ms, it in draw:                                          # muh, muskaan: shape ke hisaab se bindu khiskao
            for *_, p in ms:
                if p.get("morph"):
                    pos = p["pos"] + sum((float(w) * p["morph"][n] for n, w in (it.get("morph") or {}).items() if n in p["morph"]), np.zeros(3, np.float32))
                    p["vb"].write(np.hstack([pos, p["nrm"], p["uv"], p["jn"], p["wt"]]).astype("f4").tobytes())

        def go(prog, k, cull):
            for ms, it in draw:
                if k == 1 and not it.get("shadow", True):
                    continue
                prog["M"].write(tb(it["M"]))
                bn, up = it.get("bones"), None
                if k == 0:
                    prog["tint"].value = tuple(it.get("tint", (1, 1, 1)))
                    prog["flat_"].value = float(it.get("flat", 0))
                    prog["rim"].value = lt["rim"] * it.get("rim", 1.0)
                for full, sh, tx, etx, p in ms:
                    prog["skin"].value = int(p["skin"] and bn is not None)
                    if p["skin"] and bn is not None and up != p["sk"]:
                        up = p["sk"]
                        b = np.tile(np.eye(4), (MAXJ, 1, 1))
                        b[:len(bn[up])] = bn[up]
                        prog["B"].write(b.transpose(0, 2, 1).astype("f4").tobytes())
                    if k == 0:
                        tx.use(0)
                        (etx or self.white).use(1)
                        prog["col"].value, prog["emi"].value = p["col"], p["emi"]
                        prog["hastex"].value, prog["hasemi"].value = int(p["tex"] is not None), int(etx is not None)
                    (full, sh)[k].render()

        self.sf.use()
        g.viewport = (0, 0) + self.sd.size
        self.sf.clear(depth=1.0)
        self.ps["VP"].write(tb(lvp))
        go(self.ps, 1, False)

        self.ms.use()
        g.viewport = (0, 0, self.w, self.h)
        self.ms.clear(depth=1.0)
        ex = expo or lt["expo"]
        if sky:
            g.disable(moderngl.DEPTH_TEST)
            self.pq["top"].value, self.pq["bot"].value, self.pq["mid"].value, self.pq["expo"].value = lt["top"], lt["bot"], .45, ex
            self.quad.render()
            g.enable(moderngl.DEPTH_TEST)
        q = self.p
        q["VP"].write(tb(persp(fov, self.w / self.h) @ look(eye, at)))
        q["LVP"].write(tb(lvp))
        q["sund"].value, q["sunc"].value, q["skyc"].value, q["gndc"].value = tuple(sd), lt["sunc"], lt["sky"], lt["gnd"]
        q["eye"].value, q["fogc"].value, q["fogr"].value, q["rim"].value, q["expo"].value = tuple(map(float, eye)), lt["fog"], fog, lt["rim"], ex
        lm = (list(lamps) + [((0, 0, 0), 1.0, (0, 0, 0))] * 2)[:2]                                      # (jagah, ghatav, rang)
        q["lp"].value = [tuple(map(float, a)) + (float(f),) for a, f, _ in lm]
        q["lc"].value = [tuple(map(float, c)) for _, _, c in lm]
        self.sd.use(2)
        go(q, 0, True)
        g.copy_framebuffer(self.out, self.ms)
        a = np.frombuffer(self.out.read(components=4, alignment=1), np.uint8).reshape(self.h, self.w, 4)
        return a[::-1]


def box(w, h, d, col, key=None):
    """seedha dabba (deewar, farsh): neeche beech = (0,0,0)"""
    P_, N_, I = [], [], []
    for ax in range(3):
        for sg in (-1, 1):
            n = np.zeros(3)
            n[ax] = sg
            u, v = np.roll(n, 1), np.roll(n, 2)
            k = len(P_)
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                P_.append((n + u * a + v * b) * .5)
                N_.append(n)
            I += [k, k + 1, k + 2, k, k + 2, k + 3]
    pos = np.array(P_, np.float32) * (w, h, d) + (0, h / 2, 0)
    n = len(pos)
    lin = tuple((c / 255) ** 2.2 for c in col) + (1.0,)
    return [dict(pos=pos.astype(np.float32), nrm=np.array(N_, np.float32), uv=np.zeros((n, 2), np.float32), jn=np.zeros((n, 4), np.float32),
                 wt=np.tile(np.array([1, 0, 0, 0], np.float32), (n, 1)), idx=np.array(I, np.int32), skin=False, node=0, tex=None, etex=None,
                 col=lin, emi=(0, 0, 0), near=False)]
