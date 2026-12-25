"""AI (Groq ya xAI Grok) se nayi stickman kahani + missing props ki drawing.

    GROQ_API_KEY=... python story_ai.py           # ek kahani print
Env: GROQ_API_KEY ya XAI_API_KEY (ek zaroori), AI_MODEL / GROK_MODEL (optional, warna khud chunta hai)
Key "gsk_..." -> Groq (api.groq.com), "xai-..." -> xAI Grok (api.x.ai)
"""
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request

import engine
import props as PR

XAI_API, GROQ_API, OR_API = "https://api.x.ai/v1", "https://api.groq.com/openai/v1", "https://openrouter.ai/api/v1"
GEMINI_API = "https://generativelanguage.googleapis.com/v1beta/openai"
GH_API = "https://models.github.ai/inference"           # GitHub Models: 30 July 2026 ko band ho gaya, ab use NAHI hota
CEREBRAS_API = "https://api.cerebras.ai/v1"
NVIDIA_API = "https://integrate.api.nvidia.com/v1"      # NVIDIA NIM (build.nvidia.com, free credits)
# Cloudflare Workers AI: CF_API_TOKEN + CF_ACCOUNT_ID (dono zaroori). Free plan: roz 10,000 neurons; bade model paid plan maangte hain
CF_API = f"https://api.cloudflare.com/client/v4/accounts/{os.environ.get('CF_ACCOUNT_ID', '').strip()}/ai/v1"
CF_MODELS = ["@cf/aisingapore/gemma-sea-lion-v4-27b-it", "@cf/google/gemma-4-26b-a4b-it"]
# Gemini use NAHI hota (uski key doosre project ki hai)
PROVIDER_ENV = [("OPENROUTER_API_KEY", OR_API), ("GROQ_API_KEY", GROQ_API),
                ("NVIDIA_API_KEY", NVIDIA_API), ("CEREBRAS_API_KEY", CEREBRAS_API), ("XAI_API_KEY", XAI_API),
                ("GROK_API_KEY", XAI_API), ("CF_API_TOKEN", CF_API)]
MODEL_PATTERNS = {
    GEMINI_API: [r"gemini-[\d.]+-pro$", r"gemini-[\d.]+-pro", r"gemini-[\d.]+-flash$", r"gemini-[\d.]+-flash"],
    GH_API: [r"^openai/gpt-5$", r"^openai/gpt-4\.1$", r"^openai/gpt-4o$", r"^deepseek/deepseek-v3", r"^openai/gpt-4\.1-mini$"],
    CEREBRAS_API: [r"gpt-oss-120b", r"qwen-3-235b", r"llama-3\.3-70b", r"llama"],
    NVIDIA_API: [r"^deepseek-ai/deepseek-v3", r"^qwen/qwen3-coder", r"^qwen/qwen3-235b", r"^openai/gpt-oss-120b",
                 r"^meta/llama-3\.3-70b-instruct", r"^nvidia/llama-3\.1-nemotron-ultra"],
}
# OpenRouter: in patterns mein se jo pehla mile (naya version pehle) — Hindi comedy ke liye bade models
# sirf FREE models (":free") — koi kharcha nahi. OPENROUTER_PAID=true ho tabhi paid models.
OR_FREE_PATTERNS = [r"^google/gemma-4-31b", r"^google/gemma", r"^z-ai/glm", r"^deepseek/", r"^recursive/flint",
                    r"^meta-llama/llama-4", r"^qwen/", r"^nvidia/nemotron-3\.5-lightning", r"^baidu/ernie"]
OR_BACKUP = ["google/gemma-4-31b-it:free", "z-ai/glm-5.3:free", "recursive/flint-v1.1:free", "nvidia/nemotron-3.5-lightning:free"]
OR_PATTERNS = [r"^anthropic/claude-sonnet", r"^openai/gpt-5(\.\d)?$", r"^google/gemini-[\d.]+-pro"]
PREFERRED = {
    XAI_API: ["grok-4-fast-non-reasoning", "grok-4-fast", "grok-4", "grok-3-mini", "grok-3"],
    OR_API: [],
    GEMINI_API: ["gemini-2.5-flash"], GH_API: ["openai/gpt-4.1"], CEREBRAS_API: ["gpt-oss-120b"],
    NVIDIA_API: ["meta/llama-3.3-70b-instruct"],
    GROQ_API: ["moonshotai/kimi-k2-instruct-0905", "moonshotai/kimi-k2-instruct", "openai/gpt-oss-120b",
               "llama-3.3-70b-versatile", "openai/gpt-oss-20b", "llama-3.1-8b-instant"],
}
API = GROQ_API


def providers():
    """Saare available (key, base) — Gemini, GitHub Models, OpenRouter, Groq, Cerebras, xAI. Ek fail ho toh agla."""
    out = []
    for name, fixed in PROVIDER_ENV:
        k = os.environ.get(name, "").strip()
        if not k or (fixed == CF_API and not os.environ.get("CF_ACCOUNT_ID", "").strip()):
            continue
        if fixed == CF_API:
            base = fixed
        elif name in ("GEMINI_API_KEY", "GH_MODELS_TOKEN", "CEREBRAS_API_KEY", "NVIDIA_API_KEY"):
            base = fixed
        elif k.startswith("sk-or-") or name == "OPENROUTER_API_KEY":
            base = OR_API
        elif k.startswith("xai-"):
            base = XAI_API
        elif k.startswith("gsk_"):
            base = GROQ_API
        else:
            base = GROQ_API if name == "GROQ_API_KEY" else XAI_API
        if (k, base) not in out:
            out.append((k, base))
    return out


def base_for(key):
    return next((b for k, b in providers() if k == key), API)


def get_key():
    """(key, base_url) — env se. Prefix se provider pehchano."""
    for name in ("OPENROUTER_API_KEY", "GROQ_API_KEY", "XAI_API_KEY", "GROK_API_KEY"):
        k = os.environ.get(name, "").strip()
        if k:
            if k.startswith("sk-or-") or name == "OPENROUTER_API_KEY":
                return k, OR_API
            if k.startswith("xai-"):
                return k, XAI_API
            if k.startswith("gsk_"):
                return k, GROQ_API
            return k, XAI_API if name != "GROQ_API_KEY" else GROQ_API
    return "", GROQ_API

THEMES = [   # real life — jo har Indian ADULT ke saath hota hai (badon ki zindagi)
    "pati ne biwi ka birthday bhool gaya", "salary aayi aur 3 din mein khatam", "EMI aur credit card ka bill",
    "Sharma ji ka beta phir se promotion le aaya", "rishtedaar shaadi kab karoge poochte hain",
    "biwi ke saath shopping, pati ka wallet", "boss ne Sunday ko call kiya", "work from home mein mute bhool gaye",
    "saas pehli baar ghar aayi", "padosan ki nayi car", "30 ki umar, gym aur kamar dard", "diet vs shaadi ka khana",
    "arranged marriage ki pehli mulaqat", "pati ka khana banana", "biwi ka 'main naraz nahi hoon'",
    "office party mein dance", "bijli ka bill aur AC", "papa ka WhatsApp forward", "landlord ka kiraya",
    "chachi ki gossip", "income tax aur CA", "petrol ke daam", "train mein uncle ka gyaan", "sale mein shopping",
    "WiFi bilkul slow", "phone 1% battery", "Monday subah office", "salary ka din vs month end",
    "rishtedaar marks poochte hain", "light chali gayi garmi mein", "online order galat aaya", "OTP late aaya",
    "traffic jam mein late", "sardi mein thande paani se nahana", "raat ko machhar", "group project mein akela kaam",
    "exam ki raat padhai", "mummy ki chappal", "alarm aur 5 minute aur", "gym ka pehla din", "diet ka pehla din",
    "shaadi ka khana", "dost ka lunchbox", "teacher ka surprise test", "bhai-behen ka remote jhagda",
    "doodh ubal gaya", "garam chai jal gayi", "report card ka din", "cockroach ka dar", "online class mein so jaana",
    "selfie ka chakkar", "auto wala extra paise", "bill split karna", "WhatsApp group mein good morning",
    "naya phone gir gaya", "earphone ulajh gaye", "fridge mein khana chori", "neend nahi aati raat ko",
    "boss ka call chhutti pe", "cricket mein galat shot", "barish mein chhata ud gaya", "garmi mein AC",
]

COMEDY_FORMATS = [
    ("story", "classic chhoti kahani: shuruaat, twist, punchline (ant mein ulta ho jaaye)"),
    ("types", "'3 तरह के लोग जब ...' — hook mein ye likho; 3 'segment' beats (text: 'टाइप 1: आलसी' jaisa), har segment ke "
              "baad 2-3 actions jo us type ko dikhayein; teesra type sabse funny"),
    ("expect_reality", "'उम्मीद vs हकीकत' — segment 'उम्मीद' (sab perfect, khush, cool, dance) phir segment 'हकीकत' "
                       "(sab ulta: gir gaya, jal gaya, sad, facepalm)"),
    ("pov", "'POV: ...' hook (jaise 'POV: मम्मी ने देख लिया') — character seedha dekhne wale ki taraf over-react karta hai"),
    ("vs", "'X vs Y' takkar (jaise 'मम्मी vs मैं', 'टीचर vs स्टूडेंट', 'बॉस vs मैं') — characters.b zaroori, dono ke beech action"),
    ("before_after", "'पहले vs अब' — segment 'पहले' aur segment 'अब' (jaise 'शादी से पहले' / 'शादी के बाद', 'बचपन' / 'अब')"),
    ("when", "'जब ...' hook (jaise 'जब WiFi चला जाए') — ek situation pe ek ke baad ek over-the-top reactions"),
]

FACT_TOPICS = ["jaanwar", "insaan ka sharir", "antariksh / chand / suraj", "khana", "bharat", "itihaas",
               "samundar", "science", "paudhe", "pakshi", "keede-makode", "duniya ke record"]


def _req(path, body=None, key=None, timeout=90):
    req = urllib.request.Request(base_for(key) + path, data=json.dumps(body).encode() if body else None,
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                                          "User-Agent": "stickman-shorts/1.0"},
                                 method="POST" if body else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def post(body, key, timeout=90):
    """chat call; OpenRouter ka free model band (404) ya busy (429) ho to turant agla free model."""
    m = str(body.get("model"))
    line = [m] + ([x for x in OR_BACKUP if x != m] if base_for(key) == OR_API and m.endswith(":free") else [])
    for i, x in enumerate(line):
        try:
            return _req("/chat/completions", {**body, "model": x}, key=key, timeout=timeout)
        except urllib.error.HTTPError as e:
            if e.code not in (404, 429) or i == len(line) - 1:
                raise
            print(f"   ({x}: {e.code}, agla: {line[i + 1]})")


CODE_PATTERNS = {
    GH_API: [r"^openai/gpt-5$", r"^openai/o4-mini$", r"^openai/o3-mini$", r"^openai/gpt-4\.1$", r"^deepseek/deepseek-v3",
             r"^openai/gpt-4o$"],
    OR_API: [r"^qwen/qwen3-coder.*:free$", r"^deepseek/.*:free$", r"^google/gemma-4-31b.*:free$",
             r"^recursive/flint-v.*:free$"],
    GROQ_API: [r"^moonshotai/kimi-k2-instruct-0905$", r"^openai/gpt-oss-120b$", r"^moonshotai/kimi-k2"],
}


def pick_model(key, task="story"):
    base = base_for(key)
    if base == CF_API:
        return CF_MODELS[0]
    if task == "code" and base in CODE_PATTERNS:
        try:
            if base == GH_API:
                req = urllib.request.Request("https://models.github.ai/catalog/models",
                                             headers={"Authorization": f"Bearer {key}", "User-Agent": "stickman-shorts/1.0"})
                with urllib.request.urlopen(req, timeout=60) as r:
                    data = json.loads(r.read().decode())
                ids = [m["id"] for m in (data if isinstance(data, list) else data.get("data", []))]
            else:
                ids = [m["id"] for m in _req("/models", key=key).get("data", [])]
            for pat in CODE_PATTERNS[base]:
                hits = sorted((i for i in ids if re.search(pat, i)), reverse=True)
                if hits:
                    return hits[0]
        except Exception:  # noqa: BLE001
            pass
    env = (os.environ.get("AI_MODEL") or os.environ.get("GROK_MODEL") or "").strip()
    pref = PREFERRED[base]
    if env and (base == OR_API) == ("/" in env and not env.startswith("openai/gpt-oss")):
        return env
    try:
        if base == GH_API:
            req = urllib.request.Request("https://models.github.ai/catalog/models",
                                         headers={"Authorization": f"Bearer {key}", "User-Agent": "stickman-shorts/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.loads(r.read().decode())
            ids = [m["id"] for m in (data if isinstance(data, list) else data.get("data", []))]
        else:
            ids = [m["id"].removeprefix("models/") for m in _req("/models", key=key).get("data", [])]
    except Exception:  # noqa: BLE001
        return pref[0] if pref else "openai/gpt-4o-mini"
    for pat in MODEL_PATTERNS.get(base, []):
        hits = sorted((i for i in ids if re.search(pat, i) and not any(b in i for b in ("image", "tts", "audio", "embed",
                                                                                    "live", "lite"))), reverse=True)
        if hits:
            return hits[0]
    if base == OR_API:
        paid = os.environ.get("OPENROUTER_PAID", "").strip().lower() == "true"
        for pat in (OR_PATTERNS if paid else []) + OR_FREE_PATTERNS:
            hits = sorted((i for i in ids if re.search(pat, i) and (paid or i.endswith(":free"))
                           and "image" not in i and "audio" not in i and "customtools" not in i
                           and (paid or ":batch" not in i)), reverse=True)
            if hits:
                return hits[0]
        free = sorted(i for i in ids if i.endswith(":free"))
        if free:
            return free[0]
    for p in pref:
        if p in ids:
            return p
    bad = ("image", "vision", "whisper", "tts", "guard", "embed", "audio")
    chat = [i for i in ids if not any(b in i for b in bad)]
    return chat[0] if chat else (pref[0] if pref else ids[0])


def parse_json(text):
    text = str(text or "").strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if m:
            return json.loads(m.group(0))
        raise


def chat(messages, key, model, temperature=1.0, tries=3):
    last, json_mode = None, True
    for k in range(tries + 1):
        body = {"model": model, "messages": messages, "temperature": temperature}
        if base_for(key) == CF_API:                      # warna jawab beech mein kat jaata hai
            body["max_tokens"] = 6000
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        try:
            res = post(body, key)
            return parse_json(res["choices"][0]["message"]["content"])
        except urllib.error.HTTPError as e:
            last = e
            msg = e.read()[:300]
            if e.code == 400 and json_mode:          # kuch models json mode nahi lete
                json_mode = False
                continue
            if e.code in (400, 401, 403, 404):
                raise RuntimeError(f"AI API error {e.code}: {msg!r}") from e
            time.sleep(5 * (k + 1))                  # 429 rate limit / 5xx
        except (urllib.error.URLError, KeyError, json.JSONDecodeError, TimeoutError) as e:
            last = e
            time.sleep(3 * (k + 1))
    raise RuntimeError(f"AI API fail: {last}")


def system_prompt():
    acts = "\n".join(f'- "{k}": {v}' for k, v in engine.Director.ACTIONS.items())
    types = ", ".join(engine.CHAR_TYPES)
    scenes = ", ".join(engine.SCENES)
    props = ", ".join(PR.sample_names(160))
    return f"""Tum ek viral Hindi YouTube Shorts comedy writer ho. Stickman cartoon, Mr.-Bean jaisi SILENT comedy:
koi dialogue NAHI — sirf chehre ke expressions, body action aur chhoti expression-awaazein (jaise "ओहो!", "अरे!",
"हा हा हा", "उफ्फ", "आह्ह!", "हम्म्म...", "बचाओ!", "ऐ!"). Kahani SIRF 15-25 second (chhoti = zyada log poori dekhte hain), relatable desi situation,
REAL LIFE se judi (jo har Indian ke saath hota hai — ghar, school, office, rishtedaar, phone, traffic),
shuru mein hook, beech mein twist, end mein punchline. Har baar BILKUL NAYI kahani.

Sirf ye JSON do:
{{
 "title": "VIRAL YouTube title: shuru ke 40 akshar mein curiosity/hook (sawaal ya twist ka ishaara), Hindi + 1-2 search wale English shabd (jaise Saas Bahu, Gym, Office, Exam, Mummy), 1-2 emoji, max 70 akshar, end mein #shorts. Jaise: 'मम्मी ने पकड़ लिया 😱 Exam की रात का सच #shorts'",
 "description": "2-3 line Hindi jhalak (twist mat kholo, curiosity jagao) + 12-15 hashtags (#shorts #comedy #stickman #hindicomedy #desicomedy #relatable + topic wale jaise #saasbahu #gym #exam #office)",
 "tags": ["20-25 YouTube search tags: Hindi aur English dono, topic + format + audience, jaise 'saas bahu comedy', 'सास बहू', 'gym funny', 'stickman hindi', 'desi comedy', 'relatable shorts'"],
 "hook": "screen ke upar text, Hindi, max 18 akshar",
 "scene": "ek: {scenes}",
 "prop": "kahani ki main cheez, ENGLISH noun (1-3 shabd), jaise samosa, alarm clock, pizza, mobile phone, cockroach",
 "prop_edible": true/false,
 "prop_hot": true/false,
 "throw_item": "(optional) phenkne wali cheez English mein, jaise chappal, pillow, tomato",
 "characters": {{"a": {{"type": "CAST mein se naam (papa/mummy/dadi/dadaji/boss/sharma_ji/padosan/chachi/bua/pappu/pinky/dost)"}},
                "b": {{...}} ya null (b sirf tab jab kahani mein doosra character chahiye)}},
 "beats": [{{"action": "...", "who": "a" ya "b", "line": "boli hui baat (optional)", "emotion": "angry/funny/...", "voice": "chhoti expression awaaz (optional, max 3 shabd)", "text": "sirf caption ke liye"}}],
 "end_text": "end question Hindi max 22 akshar (comment karwane wala)",
 "end_sub": "max 14 akshar, jaise 'कमेंट करो!'"
}}

CHANNEL KA PAKKA CAST (har video mein inhi mein se — log characters ko pehchaanne lagein, series jaisa lage):
  papa (pati, kanjoos, office se pareshan, biwi se darta), mummy (patni, smart, taane ki queen, chappal expert),
  dadi (saas, purane zamane ki, bahu ko taane), dadaji (bhulakkad sasur), boss (papa ka khadoos boss),
  sharma_ji (padosi, har baat mein 'mere bete ne toh...'), padosan (stylish padosan, show-off), chachi (gossip queen),
  bua (har shaadi mein nakhre), pappu (12 saal ka shararti beta), pinky (pappu ki behen), dost (papa ka office dost).
  ZYADATAR kahaniyan BADON ki (papa, mummy, dadi, boss, sharma_ji...) — shaadi-shuda zindagi, office, paisa, rishtedaar.
  Title mein character ka naam daalo (jaise "पप्पू की मम्मी ने पकड़ लिया 😱"), taaki series ban jaaye.
Actions (sirf yahi use karo, 6-9 beats — tez kahani):
{acts}

Rules:
- ADULT (badon wali) comedy: pati-patni ki nok-jhonk, saas-bahu, office/boss, salary/EMI, rishtedaar, padosi —
  smart, taane wali, relatable. Par SAAF: koi ashleel/sexual/double-meaning baat nahi, koi gaali nahi, kisi dharm/jaati
  ka mazaak nahi (YouTube aisi video ko age-restrict karke feed se hata deta hai).
- GHUMA KE GAALI (masaledaar par safe): gusse mein halke desi taane use karo — "गधे", "उल्लू", "नालायक", "निकम्मा",
  "कामचोर", "बुद्धू", "चप्पल खाएगा?", "तेरा कुछ नहीं हो सकता", "शक्ल देखी है अपनी?". Aur jab koi asli gaali dene
  wala ho toh uski jagah {{beep}} likho — engine beep bajata hai aur subtitle mein #@%! dikhata hai
  (jaise papa: "ये {{beep}} बिल फिर आ गया!"). Har video mein 1-2 beep tak. Asli gaali kabhi mat likho.
- PEHLE 2 SECOND sabse zaroori (warna log swipe kar dete hain): pehla beat SEEDHA jhagde/shock/sawaal se shuru ho
  aur usme ek "line" ho jo hook ho (jaise mummy: "पप्पू! ये क्या किया तूने?!"). walk_in se shuru MAT karo.
- Har video ALAG dikhe: hamesha "walk_in" se shuru mat karo (character pehle se scene mein ho sakta hai, ya "segment"
  se shuru), aur ant hamesha "laugh" nahi — kabhi shock / facepalm / sad / angry pe khatam (twist ending).
- REAL LIFE jaisa dikhe: activity apni sahi jagah aur sahi tareeke se ho — sona = bed pe let ke (yawn_sleep),
  gym = treadmill/lift_weights, khana banana = cook (kitchen), padhai = study, office = type_computer,
  TV = watch_tv, brush = brush_teeth, bus = wait_bus. Ek video mein jagah badal sakti hai (jaise subah ki routine:
  yawn_sleep -> wake_up -> brush_teeth -> wait_bus -> type_computer) — engine khud flash cut se sahi jagah le jaata hai.
- "notice -> sneaky_look -> tiptoe -> grab" wala pattern bahut use ho chuka — ise kam se kam use karo, naye actions chuno.
- Kisi bhi beat mein optional "line": chhoti BOLI hui baat (max 8 shabd, jaise "बस 5 मिनट और...", "ये किसने खाया?!") —
  poori video mein 8-12 lines — kahani DIALOGUE se chale (zyadatar beats mein "line" ho), har line asli
  baat-cheet jaisi. Lines desi, witty aur punchy hon — aakhri line PUNCHLINE ho
  jo twist khole (jaise mummy: "वो मिर्ची वाला था" / boss: "आज तो Sunday है").
- DIALOGUE sabse zaroori — aise likho jaise asli ghar/office mein log bolte hain (bolchaal ki Hindi + thodi English,
  jaise "यार", "भाई", "अरे बाप रे", "सीरियसली?", "ओ हैलो!"). Kitabi Hindi NAHI. Har line mein ek bhaav ho aur beat mein
  "emotion" field do: angry / funny / happy / excited / sad / scared / sneaky / shock / lazy / proud / sarcastic.
  Achhe examples:
    angry (mummy): "दस बार बोला है, फोन रख दे!"   sarcastic: "हाँ हाँ, अब तो तू IAS बनेगा"
    lazy: "बस पाँच मिनट... और पाँच मिनट..."      scared: "म-म-मम्मी आ गई!"
    sneaky: "श्श्श... किसी को पता नहीं चलेगा"     proud: "देखो, आज मैंने खाना बनाया!"
    shock: "ये क्या हो गया?!"                    funny punchline: "Sunday को कौन ऑफिस जाता है, भाई?"
  Do characters hon toh unke beech BAAT-CHEET ho (sawaal-jawaab, taana, jawab mein punchline).
- INSAAN JAISI BAAT-CHEET (sabse zaroori — robot jaisa nahi):
  * har line PICHHLI line ka seedha jawab ho (ping-pong), koi line hawa mein na ho
  * adhoore vakya aur rukna: "वो... मतलब...", "अरे सुन ना,", "हाँ तो?", "रुक-रुक-रुक!", "एक मिनट..."
  * tokna aur palatna: ek bole, doosra beech mein kaate ("बस बस, समझ गया!")
  * chhoti lines (3-8 shabd), lambe bhashan NAHI; har 2-3 line mein ek chhota joke ya taana
  * asli ghar wale shabd: "यार", "भाई", "बेटा", "अजी सुनते हो", "हे भगवान", "चल हट", "सच्ची?", "क्या बकवास है"
  * aakhri line ka PUNCHLINE twist — dekhne wala hans ke dobara dekhe
- TWIST zaroori: shuru mein dekhne wala kuch aur soche, ant mein ulta nikle (unexpected but relatable).
- "eat" sirf tab jab prop_edible true. Do-character actions (scold, throw_item, chase, give, snatch, high_five,
  point_laugh) sirf tab jab characters.b ho.
- voice mein KOI vakya nahi, sirf expression-awaaz. caption max 1-2 baar.
- Prop library mein ye jaise naam hain (koi bhi English noun chal jayega): {props}
"""


def fact_prompt():
    types = ", ".join(engine.CHAR_TYPES)
    scenes = ", ".join(engine.SCENES)
    vis = "\n".join(f'   - "{k}": {v}' for k, v in engine.VIS_TYPES.items())
    return f"""Tum ek viral Hindi YouTube Shorts creator ho. Format: FUN FACT video, stickman cartoon.
Fact LIKH KE NAHI, ANIMATION se PRACTICALLY dikhaya jaata hai (icons + movement). Screen pe sirf chhota label
(max 40 akshar). Koi dialogue NAHI, sirf expression-awaazein ("वाह!", "क्या?!", "अरे बाप रे!").

SABSE ZAROORI: facts 100% SACH aur jaane-maane hon (verified). Shaq ho toh mat likho. Koi health salah nahi.

Har fact ke liye ek "visual" template chuno jo fact ko SABSE ACHHE se dikhaye:
{vis}
Visual fields: "type", "a" (main cheez, English noun, emoji jaisa: octopus, sun, earth, elephant, cat, honey pot...),
"b" (doosri cheez, English noun), "n" (number), "label" (chhota Hindi, jaise "8 मिनट"), "unit" (jaise "बार रोज़"),
"bigger" ("a" ya "b", sirf compare ke liye).

Sirf ye JSON do:
{{
 "title": "VIRAL title: sabse hairan karne wala fact sawaal ki tarah, Hindi + search wala English shabd, 1-2 emoji, max 70 akshar, end mein #shorts (jaise 'ऑक्टोपस के 3 दिल?! 🐙🤯 Amazing Facts #shorts')",
 "description": "2-3 line Hindi jhalak (saare facts mat batao) + 12-15 hashtags (#shorts #facts #amazingfacts #hindifacts #didyouknow + topic wale)",
 "tags": ["20-25 search tags Hindi + English: 'amazing facts', 'hindi facts', 'रोचक तथ्य', topic wale (octopus facts, space facts...)"],
 "hook": "upar ka text, max 18 akshar, jaise 'क्या आप जानते हो?'",
 "scene": "ek: {scenes}",
 "prop": "pehle fact ki main cheez, English noun",
 "prop_edible": false,
 "characters": {{"a": {{"type": "pappu ya pinky ya teacher ya dadaji (channel ka cast)"}}, "b": null}},
 "beats": [
   {{"action": "walk_in"}},
   {{"action": "think"}},
   {{"action": "fact", "text": "chhota label, jaise 'ऑक्टोपस के 3 दिल!'", "visual": {{"type": "count", "a": "octopus", "b": "red heart", "n": 3}}, "react": "shock/excited/idea"}},
   ... kul 3 facts, beech mein 1-2 reaction actions (shock, facepalm, dance, cool, scared) ...
   {{"action": "laugh"}}
 ],
 "end_text": "max 22 akshar, jaise 'आपको पता था?'",
 "end_sub": "max 14 akshar, jaise 'कमेंट करो!'"
}}
Examples: haathi kood nahi sakta -> {{"type":"cant","a":"elephant"}}; suraj ki roshni 8 minute ->
{{"type":"travel","a":"sun","b":"globe showing asia-australia","label":"8 मिनट"}}; oont ka kubad charbi ->
{{"type":"become","a":"camel","b":"butter"}}; shuturmurg ki aankh dimaag se badi -> {{"type":"compare","a":"eye","b":"brain","bigger":"a"}}
"""


TREND_RULES = """Neeche aaj ke INDIA ke trending topics hain ([Viral Shorts] = pichhle 2 din ke sabse zyada dekhe gaye reels/Shorts,
[Google] = Google Trends, [YouTube] = YouTube trending). [Viral Shorts] ko pehle dekho — unka TOPIC/IDEA/trend
pakdo (copy nahi), aur apne stickman style mein NAYI kahani banao. Inme se SIRF EK topic chuno jo
halka-phulka, family-friendly aur comedy/fact ke layak ho (jaise cricket match, nayi movie, tyohar, mausam,
sona-petrol mehnga, naya phone/game, viral challenge, exam/result, chhutti).
KABHI MAT CHUNO: politics/neta/chunav, dharm/mandir-masjid, maut/hadsa/aapda, crime, jang, bimari, kisi asli
insaan ka mazaak. Kahani mein kisi asli celebrity/neta ka naam ya brand ka naam mat daalo — topic ko aam aadmi
ki relatable situation bana do (jaise 'match ke time light chali gayi', '3 ghante ki movie mein neend').
Title aur hashtags mein trend ka keyword zaroor daalo (search mein aaye), par bina asli insaan ke naam ke.
JSON mein extra field: "trend": "chuna hua topic". Agar koi bhi topic safe nahi lage toh "trend": "" aur normal
real-life comedy likho."""


POLISH = """Tum ek Hindi comedy dialogue editor ho (YouTube Shorts, desi family comedy).
Neeche ek stickman video ki beats hain (har beat: who, action, line, emotion). Sirf LINES aur EMOTION ko behtar karo:
- Asli insaan jaisi bolchaal (Hinglish chalega): "अरे सुन ना", "हाँ तो?", "एक मिनट...", "यार", "बेटा", "हे भगवान".
- Har line PICHHLI line ka seedha jawab ho — kahani ek dhaage mein chale, koi bematlab line nahi.
- Lines CHHOTI (3-8 shabd). Har 2-3 line mein ek chhota joke/taana. AAKHRI line zordaar PUNCHLINE twist.
- Wahi kahani, wahi characters, wahi actions. Jis beat mein line nahi thi, usme zaroorat ho toh chhoti line de sakte ho.
- SAAF comedy: ashleel/double-meaning/asli gaali nahi ({beep} chalega, max 1). emotion in mein se: %s
Sirf JSON: {"beats": [{"line": "...", "emotion": "..."}, ...]}  — beats ki GINTI bilkul same."""


def polish(story, key, model):
    """Dusra pass: sirf dialogue ko natural/coherent/funny banao (beats wahi). Fail ho toh story jaisi thi."""
    beats = [b for b in story.get("beats", []) if isinstance(b, dict)]
    chars = story.get("characters") or {}
    who = {w: (chars.get(w) or {}).get("type", w) if isinstance(chars.get(w), dict) else w for w in ("a", "b")}
    lst = [{"who": who.get(b.get("who", "a"), "a"), "action": b.get("action"), "line": b.get("line", ""),
            "emotion": b.get("emotion", "")} for b in beats]
    emos = "angry, funny, happy, excited, sad, scared, sneaky, shock, lazy, proud, sarcastic"
    try:
        res = chat([{"role": "system", "content": POLISH % emos},
                    {"role": "user", "content": f"Title: {story.get('title')}\n" + json.dumps(lst, ensure_ascii=False)}],
                   key, model, temperature=0.8)
        new = res.get("beats") if isinstance(res, dict) else None
        if not isinstance(new, list) or len(new) != len(beats):
            return story
        for b, nb in zip(beats, new):
            if not isinstance(nb, dict):
                continue
            ln = str(nb.get("line") or "").strip()
            if ln and len(ln) <= 60 and b.get("action") not in ("segment", "caption", "fact"):
                b["line"] = ln
                if nb.get("emotion") in emos.split(", "):
                    b["emotion"] = nb["emotion"]
        print("   ✨ dialogue polish ho gaya")
    except Exception as e:  # noqa: BLE001
        print(f"   (polish fail: {str(e)[:80]})")
    return story


def make_story(key, model, recent_titles=(), seed=None, mode="comedy", trends=()):
    rnd = random.Random(seed)
    recent = "\n".join(f"- {t}" for t in list(recent_titles)[-30:]) or "- (koi nahi)"
    if mode == "fact":
        topic = rnd.choice(FACT_TOPICS)
        user = (f"Aaj ka topic: {topic}. 3 hairan karne wale SACCHE facts.\n"
                f"Ye videos pehle ban chuki hain, inke facts REPEAT mat karna:\n{recent}\n"
                f"Random number: {rnd.randint(1, 10 ** 6)}")
        sysmsg = fact_prompt()
    elif mode == "trend" and trends:
        user = (f"{TREND_RULES}\n\nAaj ke trends:\n" + "\n".join(f"- {x}" for x in list(trends)[:40]) +
                f"\n\nFORMAT: {rnd.choice(COMEDY_FORMATS)[1]} (ya agar topic fact ke layak ho toh 'fact' actions).\n"
                f"Ye title pehle ban chuke hain, inse ALAG:\n{recent}\nRandom number: {rnd.randint(1, 10 ** 6)}")
        sysmsg = system_prompt() + "\n- 'fact' action bhi use kar sakte ho: " + json.dumps(
            {"action": "fact", "text": "chhota label", "visual": {"type": "/".join(engine.VIS_TYPES), "a": "noun", "b": "noun", "n": 3}},
            ensure_ascii=False)
    else:
        theme = rnd.choice(THEMES)
        fmt, fdesc = rnd.choice(COMEDY_FORMATS)
        user = (f"Aaj ki real-life situation (jo har Indian ke saath hoti hai): {theme}.\n"
                f"FORMAT (zaroor isi format mein): {fmt} — {fdesc}\n"
                f"Kahani aisi ho ki dekhne wala bole 'ye toh mere saath bhi hota hai!'.\n"
                f"Ye title pehle ban chuke hain, inse ALAG kahani do:\n{recent}\n"
                f"Random number: {rnd.randint(1, 10 ** 6)}")
        sysmsg = system_prompt()
    story = chat([{"role": "system", "content": sysmsg}, {"role": "user", "content": user}], key, model,
                 temperature=0.7 if mode == "fact" else 1.0)
    if not isinstance(story, dict) or not isinstance(story.get("beats"), list) or len(story["beats"]) < 4:
        raise RuntimeError("Grok ne sahi kahani nahi di")
    if not isinstance((story.get("characters") or {}).get("b"), dict):
        story.setdefault("characters", {})["b"] = None
    return story


JUDGE_PROMPT = """Tum ek strict YouTube Shorts editor ho. Neeche Hindi stickman comedy ki {n} kahaniyan (JSON) hain.
Har ek ko 1-10 number do in pe: funny, twist (ant mein unexpected), real life jaisi (desi relatable), Hindi lines ki
quality, PEHLE 2 SECOND ka hook (scroll rokega?), chhoti aur tez (15-25s), viral hone ka chance. Galat/vivaadit facts ya unsafe topic ho toh 1. Sirf JSON do:
{{"scores": [kahani 0 ka total, kahani 1 ka total, ...], "best": index, "reason": "ek line"}}

"""


def judge(stories, key, model):
    """Kai kahaniyon mein se best chuno. Return: index."""
    if len(stories) < 2:
        return 0
    slim = []
    for st in stories:
        slim.append({k: st.get(k) for k in ("title", "hook", "beats", "end_text")})
    body = JUDGE_PROMPT.format(n=len(stories)) + "\n\n".join(
        f"KAHANI {i}:\n{json.dumps(x, ensure_ascii=False)}" for i, x in enumerate(slim))
    try:
        res = chat([{"role": "user", "content": body}], key, model, temperature=0.2)
        best = int(res.get("best", 0))
        print(f"⚖️  Judge: scores={res.get('scores')} best={best} — {str(res.get('reason', ''))[:120]}")
        return best if 0 <= best < len(stories) else 0
    except Exception as e:  # noqa: BLE001
        print(f"⚠️  Judge fail: {e} — pehli kahani")
        return 0


PROP_PROMPT = """Ek ASLI dikhne wali cheez ki detailed flat-vector drawing banao (emoji jaisi nahi) — JSON shapes se,
100x100 canvas (0..100 coords). Sahi anupaat (proportions), 2-3 rang ke shade (ek taraf halka, ek taraf gehra),
chamak (highlight), patli gehri outline, chhoti details (button, label, texture lines). Cheez canvas ke beech mein,
~80% jagah le. Sirf JSON:
{"shapes":[{"type":"polygon","points":[[x,y],...],"fill":"#rrggbb"},
           {"type":"circle","cx":50,"cy":50,"r":20,"fill":"#rrggbb"},
           {"type":"ellipse","cx":50,"cy":50,"rx":30,"ry":10,"fill":"#rrggbb"},
           {"type":"rect","x":10,"y":10,"w":30,"h":20,"fill":"#rrggbb"},
           {"type":"line","points":[[x,y],[x,y]],"color":"#222222","width":4}]}
20-45 shapes, peeche wali shapes pehle. Cheez: """


def ensure_prop(name, key, model):
    """Library mein na mile toh Grok se drawing banwao aur props_ai/ mein save. Return: True agar ab mil gaya."""
    found = PR.find(name) if name else None
    if not name or (found and found[0] in ("builtin", "ai")):      # emoji (OpenMoji) nahi — apni drawing banao
        return True
    try:
        spec = chat([{"role": "user", "content": PROP_PROMPT + name}], key, model, temperature=0.4)
        if isinstance(spec, dict) and len(spec.get("shapes", [])) >= 3:
            PR.save_ai_prop(name, spec)
            print(f"🎨 Naya prop AI se bana: {name}")
            return True
    except Exception as e:  # noqa: BLE001
        print(f"⚠️  Prop '{name}' nahi bana: {e}")
    return False


FACTS = [   # backup — sab jaane-maane, verified facts, animation ke saath
    ("ऑक्टोपस के 3 दिल!", dict(type="count", a="octopus", b="red heart", n=3)),
    ("हाथी कूद नहीं सकता!", dict(type="cant", a="elephant")),
    ("सूरज की रोशनी 8 मिनट में!", dict(type="travel", a="sun", b="globe showing asia-australia", label="8 मिनट")),
    ("ऊँट के कूबड़ में पानी नहीं, चर्बी!", dict(type="become", a="camel", b="butter")),
    ("शुतुरमुर्ग की आँख दिमाग से बड़ी!", dict(type="compare", a="eye", b="brain", bigger="a")),
    ("बिल्ली रोज़ 16 घंटे तक सोती है!", dict(type="sleep", a="cat", label="16 घंटे")),
    ("हम रोज़ ~20,000 बार साँस लेते हैं!", dict(type="counter", a="lungs", n=20000, unit="बार रोज़")),
    ("शहद हज़ारों साल खराब नहीं होता!", dict(type="old", a="honey pot", n=3000, unit="साल")),
    ("12 मधुमक्खियाँ = 1 चम्मच शहद!", dict(type="many", a="honeybee", b="honey pot", n=12, label="पूरी ज़िंदगी")),
    ("गर्मी में एफिल टावर 15 cm बढ़ता है!", dict(type="grow", a="Tokyo tower", b="sun", label="+15 cm")),
    ("शार्क डायनासोर से भी पुरानी!", dict(type="compare", a="shark", b="t-rex", bigger="a", label="सबसे पुरानी")),
    ("चाँद पर पैरों के निशान लाखों साल रहते हैं!", dict(type="old", a="footprints", b="crescent moon", n=1000000, unit="साल")),
    ("1995: आलू अंतरिक्ष में उगा!", dict(type="travel", a="potato", b="rocket", label="1995")),
    ("डॉल्फ़िन आधा दिमाग जगा के सोती है!", dict(type="sleep", a="dolphin", b="brain", label="आधा दिमाग")),
    ("पेंगुइन तोहफ़े में कंकड़ देते हैं!", dict(type="become", a="penguin", b="rock")),
    ("केला असल में बेरी है!", dict(type="become", a="banana", b="strawberry", label="बेरी!")),
    ("मधुमक्खी 5 आँखों वाली होती है!", dict(type="count", a="honeybee", b="eye", n=5)),
]


def fallback_fact_story(seed=None):
    rnd = random.Random(seed)
    facts = rnd.sample(FACTS, 3)
    beats = [{"action": "walk_in"}, {"action": "think"}]
    for k, (txt, vis) in enumerate(facts):
        beats.append({"action": "fact", "text": txt, "visual": vis, "react": rnd.choice(["shock", "excited", "idea"])})
        if k < 2:
            beats.append({"action": rnd.choice(["facepalm", "dance", "cool", "scared", "shock"])})
    beats.append({"action": "laugh"})
    first = facts[0][0].rstrip("!")[:40]
    return {"title": f"{first} 🤯 | Fun Facts #shorts", "hook": "क्या आप जानते हो?", "prop": facts[0][1]["a"],
            "prop_edible": False, "scene": rnd.choice(["room", "classroom", "park", "office"]),
            "characters": {"a": {"type": rnd.choice(["pappu", "pinky", "teacher", "dadaji"])}, "b": None},
            "beats": beats, "end_text": "आपको पता था?", "end_sub": "कमेंट करो!",
            "description": "ऐसे ही मज़ेदार facts के लिए follow करो 🤯\n#shorts #facts #amazingfacts #hindi #stickman"}


def fallback_story(seed=None, mode="comedy"):
    if mode == "fact":
        return fallback_fact_story(seed)
    """Grok fail ho toh bhi video bane: random combo."""
    rnd = random.Random(seed)
    food = rnd.choice(["samosa", "laddoo", "pizza", "jalebi", "burger", "ice cream", "donut", "mango"])
    templates = [
        ["walk_in", "notice", "sneaky_look", "tiptoe", "touch_hot", "blow", "grab", "slip_juggle", "sad",
         "pick_up", "eat", "spicy_fire", "laugh"],
        ["walk_in", "yawn_sleep", "wake_up", "notice", "grab", "dance", "drop", "angry", "pick_up", "eat", "laugh"],
        ["walk_in", "exercise", "notice", "think", "idea", "grab", "eat", "facepalm", "cheer", "laugh"],
    ]
    beats = [{"action": a} for a in rnd.choice(templates)]
    typ = rnd.choice(["papa", "mummy", "dost", "pappu"])
    hooks = {"samosa": "आखिरी समोसा", "laddoo": "मीठा लड्डू", "pizza": "आखिरी पिज़्ज़ा", "jalebi": "गरम जलेबी",
             "burger": "बर्गर की भूख", "ice cream": "आइसक्रीम चोर", "donut": "डोनट का लालच", "mango": "आम का मौसम"}
    return {"title": f"{hooks[food]} 😂 | Stickman Comedy #shorts", "hook": hooks[food], "prop": food,
            "prop_edible": True, "prop_hot": food in ("samosa", "jalebi", "pizza"),
            "scene": rnd.choice(["room", "kitchen", "park", "office"]),
            "characters": {"a": {"type": typ}, "b": None}, "beats": beats,
            "end_text": "तुम भी ऐसा करते हो?", "end_sub": "कमेंट करो!",
            "description": f"{hooks[food]} 😂\n#shorts #stickman #comedy #funny #hindi"}


if __name__ == "__main__":
    key, _ = get_key()
    if not key:
        sys.exit("GROQ_API_KEY ya XAI_API_KEY set karo")
    m = pick_model(key)
    print("model:", m)
    s = make_story(key, m)
    ensure_prop(s.get("prop"), key, m)
    print(json.dumps(s, ensure_ascii=False, indent=1))
