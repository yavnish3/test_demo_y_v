"""Ek nayi stickman video: Grok kahani -> render -> Drive pe upload + CSV mein nayi row (ST0001, ST0002...).
Uploader (../uploader.py) phir use YouTube pe daal deta hai.

    python stickman/auto.py            # repo root se
    python stickman/auto.py --local    # sirf banao, Drive pe mat bhejo
Env: GROQ_API_KEY ya XAI_API_KEY, AI_MODEL (opt), DRIVE_FOLDER_ID + Google tokens (uploader jaise)
"""
import argparse
import csv
import io
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import engine  # noqa: E402
import props as PR  # noqa: E402
import story_ai  # noqa: E402

PREFIX = os.environ.get("STICKMAN_PREFIX", "ST")
CREDIT = "Icons: OpenMoji (openmoji.org, CC BY-SA 4.0)"


def next_id(meta):
    nums = [int(m.group(1)) for i in meta if (m := re.fullmatch(rf"{PREFIX}(\d+)", i))]
    return f"{PREFIX}{(max(nums) + 1 if nums else 1):04d}"


def title_key(t):
    return " ".join(str(t).lower().split())


def news_turn(meta, every):
    """Roz EK news: pichhli (every-1) stickman videos mein koi news na ho tabhi. every = ek din ki stickman videos (2)."""
    ids = sorted((i for i in meta if re.fullmatch(rf"{PREFIX}\d+", i)), key=lambda i: int(i[len(PREFIX):]))
    last = ids[-(every - 1):] if every > 1 else []
    return not any("bakwaasbulletin" in " ".join(map(str, meta[i].values())).lower() for i in last)


def pick_mode(seed, meta=None):
    """NEWS_EVERY = har kitni stickman video mein ek news (default 2 = roz 1 news + 1 doosri, 0 = band),
    TREND_MIX = trending topic wali video ka hissa (default 0.25 ≈ roz 1 of 4),
    STORY_MIX = baaki mein fact wali ka hissa (default 0.5)."""
    import random
    def num(name, d):
        try:
            return min(1.0, max(0.0, float(os.environ.get(name, d))))
        except ValueError:
            return float(d)
    r = random.Random(seed)
    try:
        every = int(os.environ.get("NEWS_EVERY") or 2)
    except ValueError:
        every = 2
    if every > 0 and (news_turn(meta, every) if meta else r.random() < 1 / every):        # Bakwaas Bulletin
        return "news"
    if r.random() < num("TREND_MIX", "0.25"):
        return "trend"
    return "fact" if r.random() < num("STORY_MIX", "0.5") else "comedy"


OR_NEWS = ["google/gemma-4-31b-it:free", "z-ai/glm-5.3:free", "google/gemma-4-26b-a4b-it:free"]
_DASH = str.maketrans({"\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2015": "-", "\u2212": "-", "\u00a0": " ", "\u202f": " ", "\u2009": " ", "\u200b": None, "\ufeff": None})


def safe_text(x):
    """AI ke ajeeb dash/space jo Hindi font mein nahi (dabba bante the, QC rok deta tha) -> saade."""
    if isinstance(x, str):
        return x.translate(_DASH)
    if isinstance(x, list):
        return [safe_text(v) for v in x]
    if isinstance(x, dict):
        return {k: safe_text(v) for k, v in x.items()}
    return x


def get_news(used_keys, seed, lib):
    """Bakwaas Bulletin: AI se 3 nayi khabrein (purane jokes se alag), na mile toh backup bulletin."""
    import news as N
    _, old = N.load_jokes(lib) if lib is not None else (None, [])
    print(f"📺 Mode: Bakwaas Bulletin (pichhle {len(old)} jokes se alag)")
    try:                                                      # naya cartoon roop: ek khabar, lambi hansi wali kahani
        import toon_news
        st = toon_news.make(old, seed)
        return st, f"toon-news:{st['source']}"
    except Exception as e:  # noqa: BLE001
        print(f"⚠️  toon news fail: {str(e)[:160]} — purane roop mein")
    order = []
    for key, base in story_ai.providers():
        model = story_ai.pick_model(key)
        order.append((key, model))
        if base == story_ai.OR_API:                           # ek free model band/busy ho to doosre
            order += [(key, m) for m in OR_NEWS if m != model]
    for key, model in order:
        try:
            print(f"🤖 AI ({model}) se khabrein...")
            raw = N.make_news(key, model, old, seed)
            st = N.to_story(raw)
            if title_key(st.get("title", "")) in used_keys:
                st["title"] = st["title"].replace("#shorts", "").strip() + " 😂 #shorts"
            for it in raw["items"]:
                print(f"   🗞️  {it['headline']}  ->  {it['person_line']}")
            return st, f"news:{model}"
        except Exception as e:  # noqa: BLE001
            print(f"⚠️  news fail: {str(e)[:160]}")
    raw = N.bank_news(old, seed)
    print("↩️  AI nahi chala — bank se nayi khabrein:", " | ".join(it["headline"] for it in raw["items"]))
    return N.to_story(raw), "news:bank"


def get_story(recent_titles, used_keys, seed, lib=None):
    mode = pick_mode(seed, lib.meta if lib is not None else None)
    if mode == "news":
        return get_news(used_keys, seed, lib)
    trends = []
    if mode == "trend":
        import trends as TR
        trends = TR.get_trends()
        if not trends:
            mode = "comedy"
    print(f"🎭 Mode: {dict(fact='fun fact', comedy='real-life comedy', trend='aaj ka trend').get(mode)}")
    provs = story_ai.providers()
    if not provs:
        print("⚠️  Koi AI key nahi (OPENROUTER_API_KEY / GROQ_API_KEY) — backup kahani")
    cands = []                                  # har provider ke best (free) model se ek kahani
    for key, base in provs:
        name = {"openrouter": "OpenRouter", "groq": "Groq", "googleapis": "Gemini", "github": "GitHub Models",
                "cerebras": "Cerebras", "nvidia": "NVIDIA", "cloudflare": "Cloudflare"}.get(next((k for k in ("openrouter", "groq", "googleapis", "github", "cerebras", "nvidia", "cloudflare")
                                                  if k in base), ""), "xAI")
        try:
            model = story_ai.pick_model(key)
            print(f"🤖 AI ({name} / {model}) se kahani...")
            for attempt in range(2):
                s = story_ai.make_story(key, model, recent_titles, seed=seed + attempt, mode=mode, trends=trends)
                if title_key(s.get("title", "")) not in used_keys:
                    print(f"   ✍️  {s.get('title')}")
                    cands.append((s, f"{name}:{model}", key, model))
                    break
            if len(cands) >= 3:                     # 3 kahaniyan kaafi (judge chunega)
                break
                print("   title repeat hua, dobara...")
        except Exception as e:  # noqa: BLE001
            print(f"⚠️  {name} fail: {e}")
    if not cands:
        return story_ai.fallback_story(seed, "fact" if mode == "fact" else "comedy"), "fallback"
    jk, jm = cands[-1][2], cands[-1][3]           # judge: Groq (agar hai) — tez aur free
    best = story_ai.judge([c[0] for c in cands], jk, jm)
    s, src, key, model = cands[best]
    if mode != "fact":                                        # dusra pass: insaan jaisi baat-cheet
        s = story_ai.polish(s, key, model)
    if not str(s.get("title") or "").strip():                 # AI title bhool gaya -> hook/pehli line se
        first = next((b.get("line") for b in s.get("beats", []) if isinstance(b, dict) and b.get("line")), "")
        s["title"] = f"{s.get('hook') or first or 'देखो क्या हुआ'} 😂 #shorts"
    if mode == "trend":
        print(f"📈 Chuna hua trend: {s.get('trend') or '(koi safe nahi — normal comedy)'}")
    icons = []
    for b in s.get("beats", []):
        v = b.get("visual") if isinstance(b, dict) and isinstance(b.get("visual"), dict) else {}
        icons += [v.get("a"), v.get("b")]
    for nm in [s.get("prop"), s.get("throw_item")] + icons:
        story_ai.ensure_prop(nm, key, model)
    return s, src


DEF_HASH = ["#shorts", "#stickman", "#comedy", "#funny", "#hindicomedy", "#desicomedy", "#relatable", "#viral",
            "#trending", "#ytshorts", "#funnyshorts", "#animation"]
FACT_HASH = ["#facts", "#amazingfacts", "#hindifacts", "#didyouknow", "#knowledge"]
NEWS_HASH = ["#bakwaasbulletin", "#comedynews", "#funnynews", "#breakingnews", "#hindinews"]


def build_meta(story, title):
    """Achha description (jhalak + CTA + hashtags + credit) aur tags list."""
    raw = str(story.get("description") or "").strip()
    teaser = " ".join(w for w in raw.split() if not w.startswith("#")).strip() or title
    story_tags = story.get("tags") if isinstance(story.get("tags"), list) else []
    hashes = re.findall(r"#[\w\u0900-\u097F]+", raw)
    is_fact = any(isinstance(b, dict) and b.get("action") == "fact" for b in story.get("beats", []))
    is_news = bool(story.get("news"))
    for t in story_tags[:10]:
        h = "#" + re.sub(r"\s+", "", str(t))
        if len(h) > 2:
            hashes.append(h)
    hashes += (FACT_HASH if is_fact else []) + (NEWS_HASH if is_news else []) + DEF_HASH
    seen, uniq = set(), []
    for h in hashes:
        if h.lower() not in seen:
            seen.add(h.lower())
            uniq.append(h)
    cta = ("📺 रोज़ की बकवास खबरों के लिए Follow करो — खबर कम, बकवास ज़्यादा!" if is_news else
           "🤯 ऐसे ही मज़ेदार facts के लिए Follow करो!" if is_fact else
           "😂 ऐसी ही रोज़ की मज़ेदार कहानियों के लिए Follow करो!")
    ask = story["end_text"] if story.get("toon") else "कौनसी खबर सबसे फनी — 1, 2 या 3?" if is_news else "आपके साथ भी ऐसा हुआ है?"
    desc = (f"{teaser}\n\n{cta}\n💬 कमेंट में बताओ — {ask}\n\n"
            f"{' '.join(uniq[:22])}")[:4800]                      # OpenMoji credit video ke andar hai
    tags = [str(t).strip() for t in story_tags if str(t).strip()][:25]
    return desc, tags


def unique_title(title, used_keys, vid_id):
    t = " ".join(str(title or "Stickman Comedy #shorts").split())[:90]
    if "#shorts" not in t.lower():
        t = f"{t[:85]} #shorts"
    if title_key(t) in used_keys:
        t = f"{t[:80]} | {vid_id}"
    return t


def upload_to_drive(lib, mp4, vid_id, title, desc, duration, tags=()):
    from googleapiclient.http import MediaFileUpload, MediaIoBaseUpload
    api = lib.drive.api
    folder = os.environ["DRIVE_FOLDER_ID"].strip()
    fname = f"{vid_id}_stickman.mp4"
    there = api.files().list(q=f"name = '{fname}' and '{folder}' in parents and trashed = false", fields="files(id, size)",
                             supportsAllDrives=True, includeItemsFromAllDrives=True).execute().get("files", [])
    if any(int(f.get("size") or 0) == os.path.getsize(mp4) for f in there):       # pichhli koshish mein file pahunch chuki thi
        print(f"☁️  Drive pe pehle se hai: {fname}")
    else:
        print(f"☁️  Drive pe upload: {fname}")
        api.files().create(body={"name": fname, "parents": [folder]},
                           media_body=MediaFileUpload(str(mp4), mimetype="video/mp4", resumable=True),
                           fields="id", supportsAllDrives=True).execute()
    # CSV mein row (video pehle, row baad mein — taaki uploader ko adhoori row na mile)
    mf = lib.meta_file
    if mf["mimeType"] == "application/vnd.google-apps.spreadsheet":
        raise RuntimeError("Metadata Google Sheet hai, CSV nahi — row add nahi kar sakte")
    raw = lib.drive.read_bytes(mf["id"]).decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(raw)))
    header = [h.strip() for h in rows[0]]
    if any(fname in r for r in rows[1:]):
        print(f"📝 CSV mein row pehle se hai: {vid_id}")
        return
    vals = {"Unique ID": vid_id, "File Name": fname, "Title": title, "Description": desc,
            "Duration (seconds)": f"{duration:.0f}", "Tags": ", ".join(tags)}
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    if "Tags" not in header:                       # ek baar: Tags column jodo (purani rows mein khaali)
        rows[0] = rows[0] + ["Tags"]
        header.append("Tags")
        w.writerows(rows)
        body = buf.getvalue()
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
    else:
        body = raw if raw.endswith("\n") else raw + "\n"
    w.writerow([vals.get(h, "") for h in header])
    new = ("\ufeff" if lib.csv_bom else "") + body + buf.getvalue()
    api.files().update(fileId=mf["id"], media_body=MediaIoBaseUpload(io.BytesIO(new.encode("utf-8")),
                                                                      mimetype="text/csv"),
                       supportsAllDrives=True).execute()
    print(f"📝 CSV mein row judi: {vid_id} — {title}")


def send(mp4, vid_id, title, desc, duration, tags, tries=5):
    """Drive se NAYA connection (video banne mein 10+ min lagte hain, purana band ho jaata hai) + fail pe dobara. -> lib"""
    import uploader as U
    for k in range(tries):
        try:
            lib = U.Library(U.Drive(U.credentials("drive")))
            upload_to_drive(lib, mp4, vid_id, title, desc, duration, tags)
            return lib
        except (Exception, SystemExit) as e:  # noqa: BLE001 — uploader ka die() bhi (Library net error pe yahi karta hai)
            if k == tries - 1:
                raise
            print(f"⚠️  Drive upload fail ({e.__class__.__name__}: {str(e)[:120]}) — dobara {k + 2}/{tries}", flush=True)
            time.sleep(5 * 2 ** k)


def get_trip(used, meta=None):
    """Raat wali video = documentary (haath se likhe topic, stickman/trips.py). Din mein, ya topic khatam: None"""
    import gemini_voice as G
    if os.environ.get("DOCU_AUTO", "true") == "false" or not os.environ.get("GEMINI_API_KEY", "").strip() or not G.night():
        return None
    import trips
    ids = sorted((i for i in meta or {} if re.fullmatch(rf"{PREFIX}\d+", i)), key=lambda i: int(i[len(PREFIX):]))
    if ids and title_key(meta[ids[-1]].get("Title", "")) in {title_key(T["title"]) for T in trips.TOPICS.values()}:
        print("🎞️  Aaj ki documentary ban chuki — Gemini din mein ek hi baar")
        return None
    key = trips.pick(used)
    left = sum(title_key(T["title"]) not in used for T in trips.TOPICS.values())
    print(f"🎞️  Documentary: {key or 'saare topic ban chuke'} (bache topic: {left})")
    return trips.story(key) if key else None


def film_trip(story, mp4, seed, vid_id, used, lib):
    """documentary banao, jaancho, Drive par bhejo -> True. Kharab ho to error (main phir normal video banata hai)"""
    import qc
    import trips
    title = unique_title(story["title"], used, vid_id)
    print(f"🎬 {vid_id} (documentary:{story['trip']}): {title}", flush=True)
    qc.track_text()
    dur = trips.make(story["trip"], mp4, seed)
    if not qc.report(vid_id, qc.check_video(mp4, min_dur=25, max_dur=90) + qc.check_text()):
        raise RuntimeError("QC fail")
    if lib is None:
        print("✅ Local video:", mp4)
        return True
    try:
        send(mp4, vid_id, title, trips.about(story["trip"]), dur, story["tags"])
    except (Exception, SystemExit) as e:  # noqa: BLE001 — Drive hi band hai, doosri video banane se fayda nahi
        raise SystemExit(f"🚫 documentary bani par Drive par nahi gayi: {e}")
    print("✅ Ho gaya")
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--local", action="store_true", help="Drive pe mat bhejo, sirf stickman/out/ mein banao")
    ap.add_argument("--story", help="Grok ki jagah ye story JSON use karo")
    args = ap.parse_args()
    PR.ensure_assets()
    seed = int(time.time())

    lib, meta, used = None, {}, set()
    if not args.local:
        import uploader as U
        lib = U.Library(U.Drive(U.credentials("drive")))
        meta = lib.meta
        used = {title_key(lib.title_of(i)) for i in meta}
    recent = [r.get("Title", "") for i, r in meta.items() if i.startswith(PREFIX)]
    vid_id = next_id(meta)

    if args.story:
        story, src = json.loads(Path(args.story).read_text()), "file"
    else:
        story = src = None
    out_dir = engine.OUT if args.local else Path(tempfile.mkdtemp())
    out_dir.mkdir(parents=True, exist_ok=True)
    mp4 = out_dir / f"{vid_id}_stickman.mp4"
    if story is None:
        try:
            trip = get_trip(used, meta)
            if trip and film_trip(trip, mp4, seed, vid_id, used, lib):
                return
        except Exception as e:  # noqa: BLE001 — documentary na bane to roz jaisi stickman video
            print(f"⚠️  documentary nahi bani ({e.__class__.__name__}: {str(e)[:200]}) — normal stickman video", flush=True)
            engine.TTS_USED.update(dict.fromkeys(engine.TTS_USED, 0))
            import qc
            qc._SEEN.clear()                                      # agli video ki jaanch saaf shuru ho
        story, src = get_story(recent, used, seed, lib)
    story = safe_text(story)
    title = unique_title(story.get("title"), used, vid_id)
    desc, tags = build_meta(story, title)
    print(f"🎬 {vid_id} ({src}): {title}")

    (out_dir / f"{vid_id}_story.json").write_text(json.dumps(story, ensure_ascii=False, indent=1))
    import qc
    qc.track_text()
    if story.get("toon"):
        import toon_news
        duration = toon_news.render(story, mp4, seed)
    else:
        duration = engine.render(story, mp4)
    problems = qc.check_video(mp4, min_dur=8, max_dur=90) + qc.check_text()
    if engine.TTS_USED["fail"]:
        problems.append(f"{engine.TTS_USED['fail']} line ki awaaz bani hi nahi (chup dialogue)")
    try:
        import parler_voice as PV
        if os.environ.get("GITHUB_ACTIONS") and PV.available() and engine.TTS_USED["edge"]:
            problems.append(f"Parler nahi chala — {engine.TTS_USED['edge']} line robot (Microsoft) awaaz mein")
    except ImportError:
        pass
    ok = qc.report(vid_id, problems)
    if args.local:
        print("✅ Local video:", mp4)
        return
    if not ok and os.environ.get("QC_STRICT", "1") != "0":
        raise SystemExit(f"🚫 {vid_id} upload nahi hui (QC fail) — agle run mein nayi video banegi")
    lib = send(mp4, vid_id, title, desc, duration, tags)
    if story.get("news") and story.get("news_items"):
        try:
            import news as N
            N.save_jokes(lib, vid_id, story["news_items"])          # agli baar ye jokes repeat nahi honge
        except Exception as e:  # noqa: BLE001
            print(f"⚠️  jokes save nahi hue: {e}")
    print("✅ Ho gaya")


if __name__ == "__main__":
    main()
