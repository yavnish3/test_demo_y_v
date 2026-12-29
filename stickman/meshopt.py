"""EXT_meshopt_compression kholna (sirf numpy). Format: glTF ke is extension ki likhit bidhi."""
import numpy as np


def _vertex(d, n, st):
    if d[0] & 0xF0 != 0xA0 or d[0] & 0x0F:
        raise ValueError("meshopt vertex: anjaan version")
    a = np.frombuffer(d, np.uint8)
    out = np.zeros((n, st), np.uint8)
    last = a[len(a) - st:].copy()
    p, blk = 1, min((8192 // st) & ~15, 256)
    for i0 in range(0, n, blk):
        m = min(blk, n - i0)
        g = (m + 15) // 16
        for k in range(st):
            hd = a[p:p + (g + 3) // 4]
            p += (g + 3) // 4
            v = np.zeros(g * 16, np.uint8)
            for j in range(g):
                md = (int(hd[j >> 2]) >> ((j & 3) * 2)) & 3
                if md == 3:
                    v[j * 16:j * 16 + 16] = a[p:p + 16]
                    p += 16
                elif md:
                    if md == 1:
                        b = a[p:p + 4]
                        x = np.stack([b >> 6, (b >> 4) & 3, (b >> 2) & 3, b & 3], 1).ravel()
                        p, top = p + 4, 3
                    else:
                        b = a[p:p + 8]
                        x = np.stack([b >> 4, b & 15], 1).ravel()
                        p, top = p + 8, 15
                    e = x == top
                    c = int(e.sum())
                    if c:
                        x = x.copy()
                        x[e] = a[p:p + c]
                        p += c
                    v[j * 16:j * 16 + 16] = x
            v = v[:m]
            v = (v >> 1) ^ (-(v & 1).astype(np.int16)).astype(np.uint8)                       # zigzag
            s = (np.cumsum(v.astype(np.int64)) + int(last[k])).astype(np.uint8)
            out[i0:i0 + m, k] = s
            last[k] = s[-1]
    return out


def _tri(d, n):
    if d[0] & 0xF0 != 0xE0 or (d[0] & 0x0F) > 1:
        raise ValueError("meshopt index: anjaan version")
    fm = 13 if d[0] & 0x0F else 15
    ef, vf = [(0, 0)] * 16, [0] * 16
    eo = vo = nx = la = 0
    p, aux, out = 1 + n // 3, len(d) - 16, []

    def idx():
        nonlocal p, la
        v = s = 0
        while True:
            b = d[p]
            p += 1
            v |= (b & 127) << s
            s += 7
            if b < 128:
                break
        la = (la + ((v >> 1) ^ -(v & 1))) & 0xFFFFFFFF
        return la

    def pv(x):
        nonlocal vo
        vf[vo] = x
        vo = (vo + 1) & 15

    def pe(x, y):
        nonlocal eo
        ef[eo] = (x, y)
        eo = (eo + 1) & 15

    for t in range(n // 3):
        c0 = d[1 + t]
        if c0 < 0xF0:
            a, b = ef[(eo - 1 - (c0 >> 4)) & 15]
            f = c0 & 15
            if f < fm:
                if f == 0:
                    c = nx
                    nx += 1
                    pv(c)
                else:
                    c = vf[(vo - 1 - f) & 15]
            else:
                if f != 15:
                    la = la + (f - (f ^ 3))
                    c = la
                else:
                    c = idx()
                pv(c)
            pe(c, b)
            pe(a, c)
        else:
            if c0 < 0xFE:
                x, fa = d[aux + (c0 & 15)], 0
            else:
                x, fa = d[p], 0 if c0 == 0xFE else 15
                p += 1
                if x == 0:
                    nx = 0
            fb, fc = x >> 4, x & 15
            if fa == 0:
                a = nx
                nx += 1
            if fb == 0:
                b = nx
                nx += 1
            else:
                b = vf[(vo - fb) & 15]
            if fc == 0:
                c = nx
                nx += 1
            else:
                c = vf[(vo - fc) & 15]
            far = c0 >= 0xFE
            if fa == 15:
                a = idx()
            if far and fb == 15:
                b = idx()
            if far and fc == 15:
                c = idx()
            pv(a)
            if fb == 0 or (far and fb == 15):
                pv(b)
            if fc == 0 or (far and fc == 15):
                pv(c)
            pe(b, a)
            pe(c, b)
            pe(a, c)
        out += (a, b, c)
    return np.array(out, np.uint32)


def _seq(d, n):
    if d[0] & 0xF0 != 0xD0:
        raise ValueError("meshopt sequence: anjaan version")
    p, la, out = 1, [0, 0], []
    for _ in range(n):
        v = s = 0
        while True:
            b = d[p]
            p += 1
            v |= (b & 127) << s
            s += 7
            if b < 128:
                break
        k = v & 1
        v >>= 1
        la[k] = (la[k] + ((v >> 1) ^ -(v & 1))) & 0xFFFFFFFF
        out.append(la[k])
    return np.array(out, np.uint32)


def _filter(b, f, st):
    if f == "OCTAHEDRAL":
        dt = np.int8 if st == 4 else np.int16
        q = b.reshape(-1).view(dt).reshape(-1, 4).copy()
        x, y, o = (q[:, i].astype(np.float32) for i in range(3))
        z = o - np.abs(x) - np.abs(y)
        t = np.minimum(z, 0)
        x, y = x + np.where(x >= 0, t, -t), y + np.where(y >= 0, t, -t)
        s = np.iinfo(dt).max / np.sqrt(x * x + y * y + z * z)
        for i, v in enumerate((x, y, z)):
            v = v * s
            q[:, i] = np.trunc(v + np.where(v >= 0, .5, -.5))
        return q
    if f == "QUATERNION":
        q = b.reshape(-1).view(np.int16).reshape(-1, 4)
        s = (1 / np.sqrt(2)) / (q[:, 3] | 3).astype(np.float64)
        v = q[:, :3] * s[:, None]
        w = np.sqrt(np.maximum(0, 1 - (v * v).sum(1)))
        c, r, o = q[:, 3] & 3, np.arange(len(q)), np.zeros((len(q), 4))
        for i in range(3):
            o[r, (c + 1 + i) & 3] = v[:, i]
        o[r, c] = w
        o *= 32767
        return np.trunc(o + np.where(o >= 0, .5, -.5)).astype(np.int16)
    if f == "EXPONENTIAL":
        v = b.reshape(-1).view(np.int32)
        return np.ldexp(((v << 8) >> 8).astype(np.float32), v >> 24).astype(np.float32)
    raise ValueError(f"meshopt filter {f}")


def kholo(d, e):
    """dabi bytes + extension ki jaankari -> khuli bytes"""
    n, st, md = e["count"], e["byteStride"], e["mode"]
    if md == "ATTRIBUTES":
        o = _vertex(d, n, st)
        f = e.get("filter", "NONE")
        return (o if f == "NONE" else _filter(o, f, st)).tobytes()
    o = _tri(d, n) if md == "TRIANGLES" else _seq(d, n)
    return o.astype(np.uint16 if st == 2 else np.uint32).tobytes()
