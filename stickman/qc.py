"""Upload se pehle video ki jaanch (QC) — kharab video YouTube pe na jaaye.

Kya dekhte hain:
  - text: screen pe likhe har akshar ka glyph font mein hai? (warna □□□ dabba dikhta hai)
  - video: 1080x1920, lambai theek, kaala/khaali screen nahi, video atki (freeze) nahi
  - audio: awaaz hai (chup video nahi)
  - awaaz: CI pe Parler chalna tha par Microsoft robot awaaz lagi? (stickman)

Use:
    import qc
    qc.track_text()                 # render se PEHLE: har d.text() ka text + font yaad rakho
    problems = qc.check_video(mp4, min_dur=8, max_dur=62)
    problems += qc.check_text()
    qc.report("ST0150", problems)   # print + GitHub annotation; True = sab theek

    python stickman/qc.py video.mp4     # sirf video jaanch
"""
import json
import os
import re
import subprocess
import sys

from PIL import ImageDraw

_SEEN = {}          # font path -> set(characters)
_CMAP = {}
_ORIG = {}


def track_text():
    """ImageDraw.text ko lapet do: jo bhi text screen pe likha jaata hai, uske akshar font ke hisaab se yaad rakho."""
    if "text" in _ORIG:
        return
    _ORIG["text"] = ImageDraw.ImageDraw.text

    def text(self, xy, text, *a, **kw):
        f = kw.get("font") if "font" in kw else (a[1] if len(a) > 1 else None)
        path = getattr(f, "path", None)
        if path and isinstance(text, str):
            _SEEN.setdefault(path, set()).update(text)
        return _ORIG["text"](self, xy, text, *a, **kw)

    ImageDraw.ImageDraw.text = text


def _cmap(path):
    if path not in _CMAP:
        try:
            from fontTools.ttLib import TTFont, TTCollection
            if path.lower().endswith((".ttc", ".otc")):
                fonts = TTCollection(path).fonts
            else:
                fonts = [TTFont(path, lazy=True)]
            cm = set()
            for ft in fonts:
                cm |= set((ft.getBestCmap() or {}).keys())
            _CMAP[path] = cm
        except Exception as e:  # noqa: BLE001
            print(f"   (qc: font padh nahi paaye {path}: {e})")
            _CMAP[path] = None
    return _CMAP[path]


_IGNORE = set(" \n\t\r​‌‍️")      # zero-width joiner / variation selector: dikhte nahi


def check_text():
    """Jo akshar font mein nahi the (screen pe dabba bane) — unki list."""
    out = []
    for path, chars in _SEEN.items():
        cm = _cmap(path)
        if cm is None:
            continue
        miss = sorted(c for c in chars if c not in _IGNORE and ord(c) not in cm)
        if miss:
            out.append(f"font {os.path.basename(path)} mein ye akshar nahi (dabba □ dikhega): "
                       + " ".join(f"{c!r}(U+{ord(c):04X})" for c in miss[:12]))
    return out


def check_video(mp4, min_dur=8.0, max_dur=62.0, need_audio=True, max_black=1.2, max_freeze=4.0):
    out = []
    try:
        pr = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height",
                                        "-of", "json", str(mp4)], capture_output=True, text=True, check=True).stdout)
    except Exception as e:  # noqa: BLE001
        return [f"video khul nahi rahi: {e}"]
    dur = float(pr.get("format", {}).get("duration") or 0)
    vs = [s for s in pr.get("streams", []) if s.get("codec_type") == "video"]
    aus = [s for s in pr.get("streams", []) if s.get("codec_type") == "audio"]
    if not vs:
        return ["video stream hi nahi"]
    if (vs[0].get("width"), vs[0].get("height")) != (1080, 1920):
        out.append(f"size {vs[0].get('width')}x{vs[0].get('height')} (1080x1920 chahiye)")
    if not (min_dur <= dur <= max_dur):
        out.append(f"lambai {dur:.1f}s ({min_dur:.0f}-{max_dur:.0f}s chahiye)")
    if need_audio and not aus:
        out.append("audio nahi hai")
    err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(mp4),
                          "-vf", f"blackdetect=d=0.5:pix_th=0.06,freezedetect=n=0.002:d={max_freeze}",
                          "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
    black = sum(float(x) for x in re.findall(r"black_duration:\s*([\d.]+)", err))
    if black > max_black:
        out.append(f"{black:.1f}s kaala screen")
    fr = [float(x) for x in re.findall(r"freeze_duration:\s*([\d.]+)", err)]
    if fr:
        out.append(f"video {max(fr):.1f}s tak atki rahi (freeze)")
    if need_audio and aus:
        m = re.search(r"mean_volume:\s*(-?[\d.]+) dB", err)
        mx = re.search(r"max_volume:\s*(-?[\d.]+) dB", err)
        if m and float(m.group(1)) < -42:
            out.append(f"awaaz bahut dheemi/chup (mean {m.group(1)} dB)")
        if mx and float(mx.group(1)) > -0.05 and m and float(m.group(1)) > -8:
            out.append(f"awaaz phat rahi (mean {m.group(1)} dB)")
    return out


def report(vid, problems):
    """Print + GitHub Actions annotation (run page pe laal/peela dikhe). True = pass."""
    if not problems:
        print(f"🔎 QC pass: {vid}")
        return True
    print(f"🚫 QC FAIL: {vid}")
    for p in problems:
        print("   -", p)
    if os.environ.get("GITHUB_ACTIONS"):
        print(f"::error title=QC fail {vid}::" + " | ".join(problems)[:900])
    return False


if __name__ == "__main__":
    probs = check_video(sys.argv[1])
    sys.exit(0 if report(os.path.basename(sys.argv[1]), probs) else 1)
