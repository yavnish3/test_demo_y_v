"""Bakwaas Bulletin — stickman comedy news ("Khabar kam, bakwaas zyada!").

Anchor Khabrilal (studio) -> reporter Chutki (field, mic) -> aam aadmi ki punchline. 3 khabrein, har baar nayi:
pichhle jokes ka chhota saaransh Drive pe news_jokes.json mein, AI ko pichhle 60 dikhaye jaate hain, aur jo naya
joke kisi purane se zyada milta ho wo hata diya jaata hai.
"""
import json
import os
import random
import re

SEGMENTS = [("ब्रेकिंग न्यूज़", "BREAKING NEWS"), ("मौसम समाचार", "MAUSAM"), ("खेल खबर", "KHEL KHABAR"),
            ("एक्सक्लूसिव इंटरव्यू", "EXCLUSIVE"), ("वायरल वीडियो", "VIRAL"), ("सरकारी सूचना", "SARKARI SUCHNA")]
TOPICS = ["mummy ki chappal", "shaadi ke rishtedaar", "office ka boss", "exam aur result", "WhatsApp wale uncle",
          "petrol aur mehngai", "gully cricket", "Monday morning", "gym ka pehla din", "padosi Sharma ji",
          "bijli ka bill", "online delivery", "traffic jam", "mausam aur garmi/sardi", "phone ki battery",
          "diet aur samose", "salary day", "chhutti ki application", "ghar ka WiFi", "bachchon ka homework",
          "sarkari daftar ki line", "train ki waiting list", "shaadi ka khana", "TV remote ki ladai"]
FIELD = ["street", "kitchen", "office", "park", "gym", "cafe", "room", "classroom"]
PEOPLE = ["papa", "mummy", "dadi", "dadaji", "boss", "sharma_ji", "padosan", "chachi", "bua", "pappu", "pinky", "dost"]
EMOS = ["angry", "funny", "happy", "excited", "sad", "scared", "sneaky", "shock", "lazy", "proud", "sarcastic"]
JOKES_FILE = "news_jokes.json"

PROMPT = """Tum "Bakwaas Bulletin" naam ke Hindi comedy NEWS show ke writer ho (YouTube Shorts, stickman cartoon).
Tagline: "Khabar kam, bakwaas zyada!". Anchor: KHABRILAL (studio mein, bahut serious, tez, khud ko desh ka sabse bada
patrakar samajhta hai). Reporter: CHUTKI (field mein mic leke, over-excited, "bilkul LIVE!").
Har khabar: roz ki chhoti desi baat ko BADI breaking news ki tarah — serious andaaz + bewakoof khabar = comedy.
Dhaancha har khabar ka: Khabrilal headline padhta hai -> Chutki jagah se ek sawaal poochti hai -> ek aam aadmi
(channel ka cast) jawab deta hai jo PUNCHLINE hai (twist, relatable, "ye toh mere ghar mein bhi hota hai").

COMEDY KE TAREEKE (zaroor use karo — yahi asli TV news parody ko funny banata hai):
1. CHHOTI baat, BADA news-andaaz: "Desh mein hadkamp!", "Sutron ke mutabik...", "Abhi-abhi khabar mili hai...",
   "Vishesh report", "Experts hairaan" — bilkul serious tone mein bilkul bekaar baat.
2. NAKLI aankde: "98%% mummiyon ne kaha...", "Pichhle 24 ghante mein 3 baar...", "Sirf 2 minute mein 47 taane".
3. ULTA JAWAB (misdirection): Chutki ka sawaal ek taraf le jaaye, aam aadmi ka jawab bilkul ulti taraf — wahi punchline.
4. ITNA SACH ki chubhe: har ghar ki asli aadat (mummy ka "ek minute", papa ka "AC band karo", WhatsApp good morning).
5. Punchline SABSE AAKHIR ke 2-3 shabdon mein ho.
Acche udaharan (isi level ke, par NAYE likho):
- Anchor: "Sutron ke mutabik, mummy ka 'bas ek minute' ab tak 3 ghante ka ho chuka hai!"
  Chutki: "Aap kab se intezaar kar rahe hain?"  Papa: "Shaadi ke din se, beta."
- Anchor: "Desh mein hadkamp! Ek ladke ne pehli baar charger wapas kiya!"
  Chutki: "Aapko kaisa laga?"  Dost: "Main ab bhi soch raha hoon, ye mera tha bhi?"

6 khabrein likho (hum sabse funny 3 chunenge). Sirf ye JSON:
{
 "title": "VIRAL title: 'बकवास बुलेटिन:' + sabse funny khabar ka hook, Hindi + 1-2 English search shabd, 1-2 emoji, max 70 akshar, end mein #shorts",
 "description": "2 line Hindi jhalak (punchline mat kholo) + 'कौनसी खबर सबसे फनी? कमेंट करो!' + 12 hashtags (#shorts #comedy #funnynews #hindicomedy #desicomedy #stickman #bakwaasbulletin ...)",
 "tags": ["20 search tags Hindi+English: comedy news, funny news hindi, breaking news comedy, desi comedy, ..."],
 "ticker": ["3 chhote one-liner jokes neeche chalti patti ke liye, har ek max 60 akshar, Hindi"],
 "items": [
   {"segment": "ek: %(segs)s",
    "summary": "joke ka saaransh ENGLISH mein, 6-10 shabd (repeat check ke liye)",
    "headline": "screen patti ke liye chhoti headline, Hindi, max 32 akshar",
    "anchor_line": "Khabrilal ki line, Hindi bolchaal, max 40 akshar, serious breaking-news andaaz",
    "place": "jagah ka mazedaar naam, max 18 akshar (jaise 'गली नं. 4', 'शर्मा जी का घर')",
    "scene": "ek: %(scenes)s",
    "reporter_line": "Chutki ka sawaal, max 30 akshar, over-excited",
    "person": "ek: %(people)s",
    "person_line": "PUNCHLINE, max 42 akshar, bolchaal ki Hindi, twist",
    "person_emotion": "ek: %(emos)s"}
 ]
}
RULES:
- SAAF comedy: koi ashleel/sexual/double-meaning baat nahi, koi asli gaali nahi (zaroorat ho toh {beep} likho, max 1),
  kisi dharm/jaati/region ka mazaak nahi.
- KOI asli insaan, neta, celebrity, party, company ya brand ka naam NAHI. Sab kaalpanik aur aam zindagi se.
- Lines CHHOTI aur punchy (TTS bolega). Kitabi Hindi nahi — "यार", "भाई", "अरे बाप रे" jaisi bolchaal.
- Har khabar ALAG topic aur ALAG segment."""


def _words(s):
    return {w for w in re.findall(r"[a-z]+", str(s).lower()) if len(w) > 2}


def similar(a, b):
    A, B = _words(a), _words(b)
    return len(A & B) / max(1, min(len(A), len(B))) if A and B else 0.0


def _folder():
    return os.environ.get("DRIVE_FOLDER_ID", "").strip()


def load_jokes(lib, fname=JOKES_FILE):
    if lib is None or not _folder():
        return None, []
    r = lib.drive.api.files().list(q=f"name = '{fname}' and '{_folder()}' in parents and trashed = false",
                                   fields="files(id)", supportsAllDrives=True, includeItemsFromAllDrives=True).execute()
    f = r["files"][0] if r["files"] else None
    if not f:
        return None, []
    try:
        return f["id"], json.loads(lib.drive.read_bytes(f["id"]).decode("utf-8"))
    except Exception:  # noqa: BLE001
        return f["id"], []


def save_jokes(lib, vid_id, items, fname=JOKES_FILE):
    import io
    from googleapiclient.http import MediaIoBaseUpload
    fid, data = load_jokes(lib, fname)
    data = (data + [{"id": vid_id, "summary": it.get("summary", ""), "headline": it.get("headline", "")}
                    for it in items])[-400:]
    body = MediaIoBaseUpload(io.BytesIO(json.dumps(data, ensure_ascii=False, indent=1).encode()),
                             mimetype="application/json")
    if fid:
        lib.drive.api.files().update(fileId=fid, media_body=body, supportsAllDrives=True).execute()
    else:
        lib.drive.api.files().create(body={"name": fname, "parents": [_folder()]}, media_body=body,
                                     fields="id", supportsAllDrives=True).execute()


def clean_item(it, rnd):
    if not isinstance(it, dict):
        return None
    need = ("headline", "anchor_line", "reporter_line", "person_line")
    if not all(str(it.get(k) or "").strip() for k in need):
        return None
    it = {k: str(v).strip() if isinstance(v, str) else v for k, v in it.items()}
    seg = it.get("segment")
    it["segment"] = seg if seg in [s for s, _ in SEGMENTS] else rnd.choice(SEGMENTS)[0]
    it["scene"] = it.get("scene") if it.get("scene") in FIELD else rnd.choice(FIELD)
    it["person"] = it.get("person") if it.get("person") in PEOPLE else rnd.choice(PEOPLE)
    emo = it.get("person_emotion") if it.get("person_emotion") in EMOS else "sarcastic"
    it["person_emotion"] = {"sad": "sarcastic", "lazy": "funny", "sneaky": "funny"}.get(emo, emo)   # dheemi tone nahi
    it["_len"] = len(it["anchor_line"]) + len(it["reporter_line"]) + len(it["person_line"])
    it["place"] = (it.get("place") or "गली नं. 4")[:18]
    return it


def make_news(key, model, old_jokes, seed):
    import story_ai
    rnd = random.Random(seed)
    sysmsg = PROMPT % {"segs": ", ".join(s for s, _ in SEGMENTS), "scenes": ", ".join(FIELD),
                       "people": ", ".join(PEOPLE), "emos": ", ".join(EMOS)}
    old = "\n".join(f"- {j.get('summary') or j.get('headline')}" for j in old_jokes[-60:]) or "- (koi nahi)"
    topics = rnd.sample(TOPICS, 6)
    user = (f"Aaj ke topics mein se chuno (ya inse milte-julte): {', '.join(topics)}.\n"
            f"Ye jokes pehle chal chuke hain — inse BILKUL alag topic aur punchline:\n{old}\n"
            f"Random number: {rnd.randint(1, 10 ** 6)}")
    raw = story_ai.chat([{"role": "system", "content": sysmsg}, {"role": "user", "content": user}], key, model,
                        temperature=1.0)
    if not isinstance(raw, dict) or not isinstance(raw.get("items"), list):
        raise RuntimeError("news JSON sahi nahi")
    items = []
    for it in raw["items"]:
        it = clean_item(it, rnd)
        if it and (len(it["anchor_line"]) > 66 or len(it["reporter_line"]) > 42 or len(it["person_line"]) > 62):
            print(f"   ✂️  bahut lambi khabar hatayi: {it['headline']}")
            it = None
        if not it:
            continue
        if any(similar(it.get("summary", ""), j.get("summary", "")) > 0.5 for j in old_jokes):
            print(f"   ♻️  purana jaisa joke hataya: {it.get('summary')}")
            continue
        if any(x["segment"] == it["segment"] and len(items) < 4 for x in items) and len(raw["items"]) > 3:
            pass
        items.append(it)
    if not items:
        raise RuntimeError("ek bhi nayi khabar nahi mili")
    if len(items) < 3:                                         # AI ki kam padi -> baaki haath ki likhi, jo chali nahi
        print(f"   ➕ AI ki {len(items)} khabar + bank se {3 - len(items)}")
        items += from_bank(old_jokes, seed, 3 - len(items), items)
    ranked = rank(items, key, model)
    pick = [it for it in ranked if it["_len"] <= 150][:3]      # ~42s ki video: kul lambai seemit
    if len(pick) < 3:
        pick = sorted(ranked, key=lambda it: it["_len"])[:3]
    raw["items"] = [it for it in ranked if it in pick]         # funny order bana rahe
    return raw


def rank(items, key, model):
    """AI judge: har khabar ko funny-pan pe 1-10 number; sabse funny pehle. Fail ho toh jaise the waise."""
    import story_ai
    txt = "\n".join(f"{i + 1}. Anchor: {it['anchor_line']} | Reporter: {it['reporter_line']} | "
                    f"Jawab: {it['person_line']}" for i, it in enumerate(items))
    try:
        res = story_ai.chat([{"role": "user", "content":
                              "Tum ek sakht comedy judge ho (Indian family audience, YouTube Shorts). Har khabar ko 1-10 "
                              "number do: kitni FUNNY, kitni RELATABLE, punchline kitni tez. Boring ya samajh na aane "
                              "wali ko kam number. Sirf JSON: {\"scores\": [7, 4, ...]}\n\n" + txt}],
                            key, model, temperature=0.2)
        sc = [float(x) for x in res.get("scores", [])]
        if len(sc) == len(items):
            order = sorted(range(len(items)), key=lambda i: -sc[i])
            print("   🏆 judge:", [f"{sc[i]:.0f}" for i in order])
            return [items[i] for i in order]
    except Exception as e:  # noqa: BLE001
        print(f"   (judge fail: {str(e)[:80]})")
    return items


def from_bank(old_jokes, seed, n=3, have=()):
    """Haath ki likhi khabrein: pehle wo jo kabhi nahi chali; sab chal chuki ho to sabse purani. Ek bulletin mein alag segment."""
    from news_bank import ITEMS
    last = {}
    for k, j in enumerate(old_jokes):
        last[j.get("summary")] = k
        last[j.get("headline")] = k
    rnd = random.Random(seed)
    pool = [clean_item(dict(it), rnd) for it in ITEMS]
    rnd.shuffle(pool)
    pool.sort(key=lambda it: max(last.get(it["summary"], -1), last.get(it["headline"], -1)))
    out, segs, ppl = [], {x["segment"] for x in have}, {x["person"] for x in have}
    fresh = [it for it in pool if it["summary"] not in last and it["headline"] not in last] or pool
    if len(fresh) < n:
        fresh = pool
    for strict in (True, False):
        for it in fresh:
            if len(out) < n and it not in out and not (strict and (it["segment"] in segs or it["person"] in ppl)):
                out.append(it)
                segs.add(it["segment"])
                ppl.add(it["person"])
    return out


def bank_news(old_jokes, seed):
    """AI bilkul na chale to poora bulletin bank se — har baar alag khabrein, alag title, alag patti."""
    from news_bank import TICKER
    items = from_bank(old_jokes, seed)
    head = items[0]["headline"].rstrip("!")
    return {"title": f"बकवास बुलेटिन: {head}! 😱😂 #shorts",
            "description": f"{items[0]['headline']} और भी बकवास खबरें! कौनसी खबर सबसे फनी? कमेंट करो!\n"
                           "#shorts #comedy #funnynews #hindicomedy #desicomedy #stickman #bakwaasbulletin",
            "tags": FALLBACK["tags"], "ticker": random.Random(seed).sample(TICKER, 3), "items": items}


FALLBACK = {
    "title": "बकवास बुलेटिन: Monday को टाइम पे पहुँचा लड़का 😱😂 #shorts",
    "description": "आज की सबसे बड़ी बकवास खबरें! कौनसी खबर सबसे फनी? कमेंट करो!\n#shorts #comedy #funnynews #hindicomedy #desicomedy #stickman #bakwaasbulletin",
    "tags": ["comedy news", "funny news hindi", "breaking news comedy", "desi comedy", "stickman comedy", "hindi jokes",
             "bakwaas bulletin", "funny shorts", "hindi comedy", "relatable"],
    "ticker": ["पेट्रोल इतना महंगा कि लोग अब बाइक सिर्फ सेल्फी के लिए निकालते हैं",
               "वैज्ञानिक हैरान: मम्मी की चप्पल का निशाना आज भी 100%",
               "रिमोट गुम, पूरा घर सदमे में"],
    "items": [
        {"segment": "ब्रेकिंग न्यूज़", "summary": "boy reaches office on time monday boss suspicious",
         "headline": "Monday को टाइम पे पहुँचा लड़का!", "anchor_line": "लड़का Monday को टाइम पे ऑफिस पहुँचा!",
         "place": "ऑफिस गेट", "scene": "office", "reporter_line": "बॉस जी, आपको कैसा लगा?",
         "person": "boss", "person_line": "मैंने HR बुलाया, पक्का कोई गड़बड़ है!", "person_emotion": "shock"},
        {"segment": "मौसम समाचार", "summary": "relatives rain forecast wedding season aunty prepared questions",
         "headline": "रिश्तेदारों की बारिश का अलर्ट!", "anchor_line": "चेतावनी! आज रिश्तेदारों की भारी बारिश!",
         "place": "शर्मा जी का घर", "scene": "room", "reporter_line": "आंटी जी, आप तैयार हैं?",
         "person": "chachi", "person_line": "हाँ, किसकी नौकरी गई, लिस्ट तैयार है!", "person_emotion": "proud"},
        {"segment": "खेल खबर", "summary": "gully cricket ball neighbour house match cancelled forever",
         "headline": "गली क्रिकेट मैच अनिश्चितकाल रद्द", "anchor_line": "सन्नाटा! गेंद पड़ोसी के घर चली गई!",
         "place": "गली नं. 4", "scene": "street", "reporter_line": "अंकल, गेंद वापस मिलेगी क्या?",
         "person": "sharma_ji", "person_line": "गेंद नहीं, अब तुम्हारे पापा से मिलूँगा!", "person_emotion": "angry"},
    ],
}


def to_story(news):
    """News JSON -> engine story (beats). Pehla beat studio, har khabar: studio -> field, aakhir mein sign-off."""
    items = news["items"][:3]
    lt_label = {s: e for s, e in SEGMENTS}
    beats = [{"action": "segment", "text": "", "scene": "studio", "cast": {"a": "khabrilal"}, "new_look": False,
              "news_lt": ["LIVE", "बकवास बुलेटिन — खबर कम, बकवास ज़्यादा!"]},
             {"action": "talk", "line": "नमस्कार! ये है बकवास बुलेटिन!", "emotion": "news"}]
    for i, it in enumerate(items):
        beats += [
            {"action": "segment", "text": "", "scene": "studio", "cast": {"a": "khabrilal"},
             "new_look": False, "say": False, "news_lt": [it["segment"], it["headline"]],
             "breaking": it["segment"]},
            {"action": "talk", "line": it["anchor_line"], "emotion": "news"},
            {"action": "segment", "text": "", "scene": it["scene"], "new_look": False,
             "cast": {"a": "chutki", "b": it["person"]}, "news_lt": ["LIVE", f"चुटकी — {it['place']}"]},
            {"action": "talk", "line": it["reporter_line"], "emotion": "excited"},
            {"action": "talk", "who": "b", "line": it["person_line"], "emotion": it["person_emotion"]},
            {"action": "punch"},
        ]
    beats += [{"action": "segment", "text": "", "scene": "studio", "cast": {"a": "khabrilal"}, "new_look": False,
               "news_lt": ["LIVE", "कल फिर मिलेंगे!"]},
              {"action": "talk", "line": "कौनसी खबर सबसे फनी? कमेंट करो! कल फिर मिलेंगे!", "emotion": "news"}]
    return {
        "news": True, "title": news.get("title") or f"बकवास बुलेटिन: {items[0]['headline']} 😂 #shorts",
        "description": news.get("description") or f"{items[0]['headline']}... और भी बकवास खबरें! कौनसी सबसे फनी? कमेंट करो!",
        "tags": news.get("tags") or FALLBACK["tags"], "hook": "बकवास बुलेटिन", "scene": "studio",
        "prop": "microphone", "prop_edible": False,
        "characters": {"a": {"type": "khabrilal"}, "b": {"type": items[0]["person"]}},
        "ticker": re.sub(r"[\U00010000-\U0010ffff\u2600-\u27bf\ufe0f]", "",
                         "   •   ".join(str(x) for x in (news.get("ticker") or FALLBACK["ticker"])[:3])),
        "beats": beats, "end_text": "कौनसी खबर सबसे फनी?", "end_sub": "कमेंट करो!",
        "news_items": items,
    }
