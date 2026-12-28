"""3D kahani ka video banao + jaanch. UPLOAD NAHI karta, sirf stickman/work/ mein file.

    TEEND_STORY=0 python stickman/teend_auto.py
"""
import json
import os
import sys
import time

import engine as E
import fmtkit as K
import qc
import teend_bank
from teend_play import Film3D

WORK = K.HERE / "work"


def main():
    WORK.mkdir(exist_ok=True)
    n = int(os.environ.get("TEEND_STORY") or 0) % len(teend_bank.BANK)
    st = teend_bank.BANK[n]
    qc.track_text()
    t0 = time.time()
    film = Film3D(st, n + 1)
    print(f"📖 {st['title']}\n" + "\n".join(film.L) + f"\n🎙️  awaaz {time.time() - t0:.0f}s {E.TTS_USED}  {film.dur:.1f}s", flush=True)
    t0 = time.time()
    K.frame(film, 1.0)
    print("🖥️  3D:", film.stage.gl.info["GL_RENDERER"], flush=True)
    mp4 = WORK / "final.mp4"
    K.render(film, mp4)
    print(f"🎬 render {time.time() - t0:.0f}s", flush=True)
    K.stills(film, [film.dur * (i + .5) / 20 for i in range(20)], str(WORK / "dekho.png"))
    bad = qc.check_text() + qc.check_video(mp4, 15, 59)
    if os.environ.get("GITHUB_ACTIONS") and E.TTS_USED["edge"]:
        bad.append(f"{E.TTS_USED['edge']} line robot awaaz mein")
    (WORK / "meta.json").write_text(json.dumps({"title": st["title"], "tags": st["tags"], "lines": film.L, "duration": round(film.dur, 1)}, ensure_ascii=False, indent=1))
    return 0 if qc.report(st["title"], bad) else 1


if __name__ == "__main__":
    sys.exit(main())
