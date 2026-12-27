"""Naye cartoon (toon) Shorts: kahani -> video -> jaanch. UPLOAD NAHI karta, sirf work/ mein file banata hai.

    python stickman/toon_auto.py                 # AI ki kahani (kamzor ho to bank se)
    TOON_STORY=7 python stickman/toon_auto.py    # bank ki kahani number 7
Env: TOON_SEED, TOON_STYLE, TOON_STORY, TTS_ENGINE. work/recent.json (list of titles) ho to wo kahaniyan dobara nahi.
Banata hai: work/final.mp4, work/meta.json, work/events.json, work/story.json, work/dekho.png
"""
import json
import os
import random
import sys
import time

import engine as E
import fmtkit as K
import qc
import toon_ai
import toon_play

WORK = E.ROOT / "work" if hasattr(E, "ROOT") else __import__("pathlib").Path(__file__).parent / "work"


def main():
    WORK.mkdir(exist_ok=True)
    seed = int(os.environ.get("TOON_SEED") or random.randrange(1, 10 ** 8))
    pick = (os.environ.get("TOON_STORY") or "ai").strip()
    rec = WORK / "recent.json"
    if pick == "docu":                                                    # documentary ka test
        import docu
        film = docu.Dive(seed)
        print(f"🎙️  awaaz {E.TTS_USED}  {film.dur:.1f}s", flush=True)
        qc.track_text()
        K.render(film, WORK / "final.mp4")
        K.stills(film, [film.dur * (i + .5) / 20 for i in range(20)], str(WORK / "dekho.png"))
        bad = qc.check_text() + qc.check_video(WORK / "final.mp4", 15, 90) + ([f"{E.TTS_USED['edge']} line robot awaaz"] if E.TTS_USED["edge"] else [])
        (WORK / "meta.json").write_text(json.dumps({"title": docu.TITLE, "lines": film.L, "facts": docu.FACTS}, ensure_ascii=False, indent=1))
        return 0 if qc.report(docu.TITLE, bad) else 1
    if pick.startswith("trip:"):                                          # trips.py ka topic, bina Gemini (Parler awaaz)
        import trips
        key = pick[5:]
        qc.track_text()
        film = trips.Trip(key, seed)
        K.render(film, WORK / "final.mp4")
        K.stills(film, [film.dur * (i + .5) / 20 for i in range(20)], str(WORK / "dekho.png"))
        (WORK / "meta.json").write_text(json.dumps({**trips.story(key), "description": trips.about(key)}, ensure_ascii=False, indent=1))
        return 0 if qc.report(trips.TOPICS[key]["title"], qc.check_text() + qc.check_video(WORK / "final.mp4", 25, 90)) else 1
    recent = [str(r.get("title") if isinstance(r, dict) else r) for r in json.loads(rec.read_text())] if rec.exists() else []
    news = pick.startswith("news")                                        # "news" = AI/bank, "news3" = bank ki number 3
    if news:
        import toon_news as N
        st = N.finish(N.NEWS[int(pick[4:]) % len(N.NEWS)], "bank", seed) if pick[4:].isdigit() else N.make([], seed)
        who = st["source"]
    elif pick.isdigit():
        st, who = toon_ai.normal(toon_ai.BANK[int(pick) % len(toon_ai.BANK)]), "bank"
    else:
        st, who = toon_ai.write(seed, recent)
    print(f"📖 {st['title']}  ({who}, seed {seed})\n{toon_ai.lines(st)}", flush=True)
    (WORK / "story.json").write_text(json.dumps(st, ensure_ascii=False, indent=1))

    qc.track_text()
    t0 = time.time()
    film = (N.NewsFilm if news else toon_play.ToonFilm)(st, seed, os.environ.get("TOON_STYLE") or None)
    print(f"🎙️  awaaz {time.time() - t0:.0f}s  {E.TTS_USED}  style={film.sname}  {film.dur:.1f}s", flush=True)
    bad = []
    if os.environ.get("GITHUB_ACTIONS") and os.environ.get("TTS_ENGINE") != "edge" and E.TTS_USED["edge"]:
        bad.append(f"{E.TTS_USED['edge']} line Parler ki jagah robot awaaz mein")
    t0 = time.time()
    mp4 = WORK / "final.mp4"
    K.render(film, mp4)
    print(f"🎬 render {time.time() - t0:.0f}s", flush=True)
    toon_play.stills(film, str(WORK / "dekho.png"), 2)
    txt = qc.check_text()
    bad += txt + qc.check_video(mp4, 15, 90 if news else 59)
    tags = list(dict.fromkeys(st.get("tags") or []))[:12]
    (WORK / "meta.json").write_text(json.dumps({
        "concept": "toon", "title": st["title"], "tags": tags, "source": who, "seed": seed, "style": film.sname, "duration": round(film.dur, 1),
        "description": f"{st['title']}\n{st.get('en', '')}\n\nIcons: OpenMoji (CC BY-SA 4.0)"}, ensure_ascii=False, indent=1))
    (WORK / "events.json").write_text(json.dumps({"qc_text": txt}, ensure_ascii=False))
    return 0 if qc.report(st["title"], bad) else 1


if __name__ == "__main__":
    sys.exit(main())
