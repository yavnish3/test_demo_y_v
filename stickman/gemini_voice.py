"""Google Gemini ki awaaz (documentary ke liye). Poori script = SIRF EK request, phir yahin lines mein baanti jaati hai.

Niyam: din mein ek baar, raat ko (key doosre project ki hai). Isliye yahan koi retry nahi, aur jo ban gaya wo cache mein rehta hai.
Raftaar: lambi chuppi MAX_GAP tak chhoti, phir PACE (akshar/second) tak tez. Sur (pitch) wahi rehta hai.
"""
import base64
import hashlib
import io
import json
import os
import subprocess
import urllib.request
import wave
from pathlib import Path

import numpy as np

URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash-tts:generateContent"
VOICE = "hi-in-storyteller-1"
STYLE = ("cinematic documentary narrator telling a gripping mystery in clear standard Hindi; deep, intimate, full of wonder and suspense; "
         "brisk, energetic short-video pace with no dragging; building curiosity toward the last line")
PACE, MAX_GAP, MAX_TEMPO = 13.0, .22, 1.25
CACHE = Path(__file__).parent / "work" / "gemini"


def ask(lines):
    """ek request -> (awaaz, sr)"""
    body = {"contents": [{"role": "user", "parts": [{"text": " <long pause> ".join(lines), "speech_metadata": {"style": STYLE}}]}],
            "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"voice": VOICE}}}}
    f = CACHE / (hashlib.md5(json.dumps(body, sort_keys=True).encode()).hexdigest()[:14] + ".wav")
    if not f.exists():
        r = urllib.request.Request(URL, json.dumps(body).encode(), {"x-goog-api-key": os.environ["GEMINI_API_KEY"].strip(), "Content-Type": "application/json"})
        d = json.load(urllib.request.urlopen(r, timeout=300))
        CACHE.mkdir(parents=True, exist_ok=True)
        f.write_bytes(base64.b64decode(d["candidates"][0]["content"]["parts"][0]["inlineData"]["data"]))
    return load(f)


def load(f):
    with wave.open(str(f)) as w:
        assert w.getnchannels() == 1 and w.getsampwidth() == 2
        return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768, w.getframerate()


def quiet(a, sr, least=.12):
    """chuppiyan: [(shuru, ant)] sample mein"""
    h = sr // 100
    n = len(a) // h
    e = np.sqrt((a[: n * h].reshape(n, h) ** 2).mean(1))
    q = np.concatenate([[0], (e < np.percentile(e, 95) * .035).astype(int), [0]])
    s, t = np.nonzero(np.diff(q) == 1)[0], np.nonzero(np.diff(q) == -1)[0]
    return [(i * h, j * h) for i, j in zip(s, t) if (j - i) * h >= least * sr]


def split(a, sr, lines):
    """lines ke beech ki chuppi dhundo: lambi ho aur akshar ki ginti ke hisaab se sahi jagah par ho"""
    gaps = [(s, t) for s, t in quiet(a, sr) if s > sr * .3 and t < len(a) - sr * .3]
    k = len(lines) - 1
    if len(gaps) < k:
        raise ValueError(f"{len(gaps)} chuppi, {k} chahiye")
    hush = np.zeros(len(a) + 1)                                    # sirf bolne ka samay gino, chuppi nahi
    for s, t in quiet(a, sr, .05):
        hush[s:t] = 1
    said = np.cumsum(1 - hush) / sr
    want = np.cumsum([len(x) for x in lines])[:-1] / sum(map(len, lines)) * said[-1]
    cost = np.array([[abs(said[s] - w) - .8 * min((t - s) / sr, 1.2) for s, t in gaps] for w in want]).reshape(k, len(gaps))
    best, back = np.full((k + 1, len(gaps) + 1), np.inf), {}
    best[0, :] = 0
    for i in range(1, k + 1):
        for j in range(1, len(gaps) + 1):
            use = best[i - 1, j - 1] + cost[i - 1, j - 1]
            best[i, j] = min(best[i, j - 1], use)
            back[i, j] = use <= best[i, j - 1]
    cut, i, j = [], k, len(gaps)
    while i:
        if back[i, j]:
            cut.append(gaps[j - 1])
            i -= 1
        j -= 1
    ends = [0] + [x for g in reversed(cut) for x in g] + [len(a)]
    return [a[ends[2 * n]: ends[2 * n + 1]] for n in range(k + 1)]


def tight(a, sr, most=MAX_GAP):
    """aage-peeche ki chuppi hatao, beech ki chuppi `most` second tak"""
    q, out, at = quiet(a, sr), [], 0
    for s, t in q:
        keep = .03 if s == 0 or t >= len(a) - sr // 50 else most
        if (t - s) / sr <= keep:
            continue
        h = int(keep * sr / 2)
        out.append(a[at: s + h])
        at = t - h
    out.append(a[at:])
    n, y = sr // 200, out[0]
    for x in out[1:]:                                              # 5 ms ka jod, tik-tik na aaye
        if len(y) < n or len(x) < n:
            y = np.concatenate([y, x])
            continue
        u = np.linspace(0, 1, n)
        y = np.concatenate([y[:-n], y[-n:] * (1 - u) + x[:n] * u, x[n:]])
    return y


def faster(a, sr, x, sr_out):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setparams((1, 2, sr, 0, "NONE", ""))
        w.writeframes((np.clip(a, -1, 1) * 32767).astype("<i2").tobytes())
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", "pipe:0", "-af", f"atempo={x:.4f}", "-ar", str(sr_out), "-ac", "1", "-f", "f32le", "pipe:1"],
                       input=b.getvalue(), capture_output=True, check=True)
    return np.frombuffer(p.stdout, "<f4").copy()


def polish(a, sr, lines, sr_out, pace=PACE):
    """poori recording -> har line ki tez, barabar awaaz"""
    part = [tight(x, sr) for x in split(a, sr, lines)]
    now = sum(map(len, lines)) / (sum(map(len, part)) / sr)
    x = float(np.clip(pace / now, 1, MAX_TEMPO))
    out = [faster(p, sr, x, sr_out) for p in part]
    v = np.concatenate(out)
    g = min(10 ** (-17 / 20) / np.sqrt(np.mean(v[np.abs(v) > .01] ** 2)), .9 / np.abs(v).max())
    print(f"🎙️  Gemini {VOICE}: {len(a) / sr:.1f}s -> {len(v) / sr_out:.1f}s ({now:.1f} -> {now * x:.1f} akshar/s, {x:.2f}x)", flush=True)
    return [p * g for p in out]


def narrate(lines, sr_out):
    return dict(zip(lines, polish(*ask(lines), lines, sr_out)))
