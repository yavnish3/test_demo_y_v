"""Google Gemini ki awaaz (documentary ke liye). Poori script = SIRF EK request, phir yahin lines mein baanti jaati hai.

Niyam: din mein ek baar, raat ko (key doosre project ki hai). Isliye yahan koi retry nahi, aur jo ban gaya wo cache mein rehta hai.
Raftaar: lambi chuppi MAX_GAP tak chhoti, phir PACE (akshar/second) tak tez. Sur (pitch) wahi rehta hai.
"""
import base64
import datetime
import difflib
import hashlib
import io
import json
import os
import re
import subprocess
import time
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


def night(now=None):
    """raat 8 se subah 5 (India) — key sirf raat ko"""
    h = (now or datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5, minutes=30)))).hour
    return h >= 20 or h < 5


def ask(lines):
    """ek request -> (awaaz, sr)"""
    body = {"contents": [{"role": "user", "parts": [{"text": " <long pause> ".join(lines), "speech_metadata": {"style": STYLE}}]}],
            "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"voice": VOICE}}}}
    f = CACHE / (hashlib.md5(json.dumps(body, sort_keys=True).encode()).hexdigest()[:14] + ".wav")
    if not f.exists():
        if not night():
            raise RuntimeError("Gemini ki awaaz sirf raat ko (8 baje ke baad)")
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
    cost = np.array([[abs(said[s] - w) - 2.0 * min((t - s) / sr, .7) for s, t in gaps] for w in want]).reshape(k, len(gaps))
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


def polish(a, sr, lines, sr_out, pace=PACE, cut=None):
    """poori recording -> har line ki tez, barabar awaaz"""
    part = [tight(x, sr) for x in (cut or split(a, sr, lines))]
    now = sum(map(len, lines)) / (sum(map(len, part)) / sr)
    x = float(np.clip(pace / now, 1, MAX_TEMPO))
    out = [faster(p, sr, x, sr_out) for p in part]
    v = np.concatenate(out)
    g = min(10 ** (-17 / 20) / np.sqrt(np.mean(v[np.abs(v) > .01] ** 2)), .9 / np.abs(v).max())
    print(f"🎙️  Gemini {VOICE}: {len(a) / sr:.1f}s -> {len(v) / sr_out:.1f}s ({now:.1f} -> {now * x:.1f} akshar/s, {x:.2f}x)", flush=True)
    return [p * g for p in out]


def wav_bytes(a, sr):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setparams((1, 2, sr, 0, "NONE", ""))
        w.writeframes((np.clip(a, -1, 1) * 32767).astype("<i2").tobytes())
    return b.getvalue()


EARS = ("whisper-large-v3", "whisper-large-v3-turbo")


def hear(a, sr, model=EARS[0]):
    """Groq whisper (free, din mein 100 request) -> [(shabd, shuru, ant)]"""
    m = "docujaanch7f3a"
    form = (("model", model), ("language", "hi"), ("temperature", "0"), ("response_format", "verbose_json"), ("timestamp_granularities[]", "word"))
    body = b"".join(f'--{m}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in form)
    body += f'--{m}\r\nContent-Disposition: form-data; name="file"; filename="a.wav"\r\nContent-Type: audio/wav\r\n\r\n'.encode() + wav_bytes(a, sr) + f"\r\n--{m}--\r\n".encode()
    r = urllib.request.Request("https://api.groq.com/openai/v1/audio/transcriptions", body,
                               {"Authorization": "Bearer " + os.environ["GROQ_API_KEY"].strip(), "Content-Type": f"multipart/form-data; boundary={m}", "User-Agent": "shorts/1.0"})
    return [(w["word"], w["start"], w["end"]) for w in json.load(urllib.request.urlopen(r, timeout=120))["words"]]


def hear_bits(a, sr, model, most=24):
    """wahi, par lambi recording ko chuppi par tod kar: 30 second ke jod par model kabhi line chhod deta hai"""
    out, at = [], 0
    while at < len(a):
        end = len(a)
        if end - at > most * sr:
            g = [(t - s, (s + t) // 2) for s, t in quiet(a, sr, .25) if at + 10 * sr < s < at + most * sr]
            end = max(g)[1] if g else at + most * sr
        out += [(w, s + at / sr, t + at / sr) for w, s, t in hear(a[at:end], sr, model)]
        at = end
    return out


def alike(a, b):
    a, b = (re.sub(r"[^\u0915-\u0939\u0905-\u0914]", "", x) for x in (a, b))    # sirf akshar, matra/nishaan nahi
    return difflib.SequenceMatcher(None, a, b, False).ratio()


def by_words(a, sr, lines, said):
    """suni hui baat se baanto: har line ko uske shabd mile, aur kaat wahan ho jahan do shabdon ke beech lambi chuppi hai"""
    n, k = len(said), len(lines)
    q, hush = quiet(a, sr, .08), [None] * (n + 1)                  # hush[e] = shabd e se theek pehle ki sabse lambi chuppi
    for e in range(1, n):
        lo, hi = ((said[e - 1][1] + said[e - 1][2]) / 2 - .1) * sr, ((said[e][1] + said[e][2]) / 2 + .1) * sr
        g = [(min(t, hi) - max(s, lo), s, t) for s, t in q if t > lo and s < hi]
        hush[e] = max(g) if g else None
    best, back = np.full((k + 1, n + 1), -np.inf), np.zeros((k + 1, n + 1), int)
    best[0, 0] = 0
    size = [len(x.split()) for x in lines]
    for i in range(k):
        for e in range(1, n + 1):
            if (i < k - 1 and not hush[e]) or (i == k - 1 and e < n):
                continue
            rest = 3 * min(hush[e][0] / sr, .7) if i < k - 1 else 0
            for b in range(max(0, e - 2 * size[i] - 4), e):
                if best[i, b] > -np.inf:
                    v = best[i, b] + rest + size[i] * alike(" ".join(w for w, _, _ in said[b:e]), lines[i])
                    if v > best[i + 1, e]:
                        best[i + 1, e], back[i + 1, e] = v, b
    if best[k, n] == -np.inf:
        raise RuntimeError("recording script se mel nahi khati")
    cut, e = [n], n
    for i in range(k, 0, -1):
        e = back[i, e]
        cut.insert(0, int(e))
    low = []
    for i in range(k):
        got = " ".join(w for w, _, _ in said[cut[i]: cut[i + 1]])
        sc = alike(got, lines[i])
        print(f"   👂 {i + 1} ({sc:.2f}): {got[:80]}", flush=True)
        if sc < .5:
            low.append(i + 1)
    if low:
        raise RuntimeError(f"line {low} theek se nahi suni gayi")
    edge = [0] + [x for e in cut[1:-1] for x in hush[e][1:]] + [len(a)]
    return [a[edge[2 * i]: edge[2 * i + 1]] for i in range(k)]


def narrate(lines, sr_out):
    """EK Gemini request -> suno -> lines mein baanto. Zara bhi shak ho to error (documentary us din nahi banti)"""
    a, sr = ask(lines)
    for listen in (hear, hear_bits):
        for model in EARS:                                         # ek ki limit bhari ho ya wo line chhod de to doosra
            try:
                return dict(zip(lines, polish(a, sr, lines, sr_out, cut=by_words(a, sr, lines, listen(a, sr, model)))))
            except Exception as e:  # noqa: BLE001
                print(f"⚠️  {model}: {str(e)[:120]}", flush=True)
                time.sleep(5)
    raise RuntimeError("recording ki jaanch nahi ho payi")
