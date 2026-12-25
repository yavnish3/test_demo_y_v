"""Toon kahani: AI likhta hai (har baar naya dhancha + jagah + log), doosra AI number deta hai, normal() galtiyan theek karta hai.
    python stickman/toon_ai.py out.json      (Env: TOON_SEED, AI keys)"""
import json
import os
import random
import re
import sys
import time

import fmtkit as K
from fmtkit import clamp

PLACE_HI = dict(bedroom="kamra", living="ghar ka hall", kitchen="rasoi", street="bazaar/sadak", office="office", classroom="school class", metro="metro ke andar",
                hospital="hospital", park="park", wedding="shaadi ka mandap", gym="gym", village="gaon", restaurant="restaurant", police="thana", rooftop="chhat",
                space="chaand/antariksh", jungle="jungle", beach="samudra kinara", stage="stage/show", airport="airport", bathroom="bathroom")
ALIAS = dict(home="living", house="living", hall="living", room="bedroom", school="classroom", market="street", road="street", train="metro", station="metro",
             moon="space", forest="jungle", farm="village", hotel="restaurant", cafe="restaurant", terrace="rooftop", party="wedding", shop="street", bank="office",
             court="stage", theatre="stage", garden="park", clinic="hospital", jail="police", bus="metro")
TYPES = ("man", "woman", "boy", "girl", "oldman", "oldwoman")
ROLES = ("police", "doctor", "chef", "boss", "teacher", "groom", "bride", "ghost", "alien", "robot", "villager", "king")
EMO = ("angry", "funny", "happy", "excited", "sad", "scared", "sneaky", "shock", "lazy", "proud", "sarcastic")


from toon_bank import MORE, A, S  # noqa: E402

BANK = [
    dict(title="भूत गया नौकरी माँगने 😂", en="Ghost's Job Interview", tags=["भूत", "office comedy", "interview"], hook=["जब भूत गया", "नौकरी माँगने!"],
         cast={"भूत": dict(type="man", role="ghost"), "बॉस": dict(type="man", role="boss")}, end="आपके बॉस भी ऐसे हैं?", shots=[
             S("office", "night", "narrator", "रात बारह बजे, एक भूत नौकरी माँगने ऑफ़िस पहुँच गया!", "scared", [A("भूत", "happy", "wave", "float", alpha=.75, aura="blue")]),
             S("office", "night", "बॉस", "तो बताओ, तुम्हारी सबसे बड़ी ताक़त क्या है?", "proud", [A("भूत", "sweet", "stand", alpha=.75), A("बॉस", "think", "chin")]),
             S("office", "night", "भूत", "मैं काम के बीच में, अचानक गायब हो सकता हूँ!", "excited", [A("भूत", "proud", "pointup", alpha=.8), A("बॉस", "bored", "hips")],
               then=dict(do={"भूत": "vanish"}, ex={"बॉस": "bored"}, sfx="sparkle")),
             S("office", "night", "बॉस", "वो तो यहाँ सब करते हैं, हर सोमवार!", "sarcastic", [A("बॉस", "bored", "shrug")], cam="close"),
             S("office", "night", "भूत", "मैं तीन सौ साल से सोया नहीं हूँ!", "happy", [A("भूत", "happy", "chest", "float", alpha=.8), A("बॉस", "normal", "stand")],
               then=dict(ex={"बॉस": "shock"}, pose={"बॉस": "shock"}, text="300 साल!", sfx="vineboom")),
             S("office", "night", "बॉस", "बस! मुझे ऐसा ही आदमी चाहिए था!", "excited", [A("भूत", "happy", "stand", alpha=.8), A("बॉस", "happy", "point", "dance")], fall="party popper"),
             S("office", "evening", "भूत", "सर, छुट्टी दे दो... वरना मैं मर जाऊँगा!", "sad", [A("भूत", "scared", "cheeks", "shake", alpha=.8), A("बॉस", "proud", "hips")], card="एक महीने बाद"),
             S("office", "evening", "बॉस", "बहाना मत बनाओ, तुम पहले से मरे हुए हो!", "angry", [A("भूत", "shock", "stand", alpha=.8), A("बॉस", "angry", "point")],
               then=dict(ex={"भूत": "scream"}, pose={"भूत": "shock"}, do={"भूत": "fall"}, sfx="trombone"))]),
    dict(title="चाँद पर खुली चाय की दुकान ☕", en="Tea Stall on the Moon", tags=["चाय", "alien comedy", "space"], hook=["चाँद पर खुली", "चाय की दुकान!"],
         cast={"चायवाला": dict(type="man", role=""), "एलियन": dict(type="man", role="alien")}, end="आप चाँद पर क्या बेचोगे?", shots=[
             S("space", "night", "narrator", "साल इक्कीस सौ में, चाँद पर पहली चाय की दुकान खुली!", "excited", [A("चायवाला", "happy", "wave", prop="hot beverage")]),
             S("space", "night", "चायवाला", "गरमा गरम चाय! ऑक्सीजन बिल्कुल फ़्री!", "happy", [A("चायवाला", "happy", "pointup", "dance", prop="hot beverage")]),
             S("space", "night", "एलियन", "भैया, एक कटिंग देना!", "funny", [A("एलियन", "sweet", "wave", "enter"), A("चायवाला", "shock", "stand", prop="hot beverage")]),
             S("space", "night", "चायवाला", "हाँ जी, पाँच सौ रुपये!", "proud", [A("एलियन", "normal", "stand"), A("चायवाला", "smirk", "chest", meter=dict(label="रुपये", n=10, to=500))],
               then=dict(ex={"एलियन": "scream"}, pose={"एलियन": "shock"}, sfx="vineboom")),
             S("space", "night", "एलियन", "इतनी महँगी? धरती पर तो दस की मिलती है!", "angry", [A("एलियन", "angry", "point", "shake"), A("चायवाला", "bored", "hips")]),
             S("space", "night", "चायवाला", "भैया, दूध चार लाख किलोमीटर दूर से आता है!", "sarcastic", [A("एलियन", "think", "chin", think="cow"), A("चायवाला", "proud", "shrug")]),
             S("space", "night", "एलियन", "वाह! अदरक वाली! मेरे तो पैर ही ज़मीन से उठ गए!", "excited", [A("एलियन", "happy", "tray", "float", prop="hot beverage", aura="gold")], fall="sparkles"),
             S("space", "night", "narrator", "फिर उसने अपना पूरा ग्रह बुला लिया!", "shock", [A("एलियन", "happy", "wave", "jump", clones=6)], cam="wide"),
             S("space", "night", "चायवाला", "अब उधार किसके नाम लिखूँ? सबकी शकल एक जैसी है!", "scared", [A("एलियन", "sweet", "wave", clones=4), A("चायवाला", "scared", "cheeks")],
               then=dict(ex={"चायवाला": "scream"}, pose={"चायवाला": "shock"}, sfx="trombone"))]),
    dict(title="जब शादी में ग्रेविटी छुट्टी पर गई 😱", en="Wedding Without Gravity", tags=["shaadi comedy", "gravity", "what if"], hook=["शादी के बीच में", "ग्रेविटी गायब!"],
         cast={"दूल्हा": dict(type="man", role="groom"), "दुल्हन": dict(type="woman", role="bride"), "फूफाजी": dict(type="oldman", role=""), "मम्मी": dict(type="woman", role="")},
         end="आप उड़कर कहाँ जाओगे?", shots=[
             S("wedding", "evening", "narrator", "शादी में सब ठीक चल रहा था, तभी ग्रेविटी छुट्टी पर चली गई!", "shock", [A("दूल्हा", "shock", "shock", "float"), A("दुल्हन", "scared", "cheeks", "float")]),
             S("wedding", "evening", "दूल्हा", "अरे! मैं तो सच में हवा में उड़ रहा हूँ!", "scared", [A("दूल्हा", "scream", "shock", "float"), A("दुल्हन", "smirk", "hips", "float")]),
             S("wedding", "evening", "दुल्हन", "शादी का जोश है जी, इतना तो होता है!", "sarcastic", [A("दूल्हा", "scared", "cheeks", "float"), A("दुल्हन", "proud", "shrug", "float")]),
             S("street", "day", "फूफाजी", "वाह! पहली बार ट्रैफ़िक से ऊपर हूँ!", "happy", [A("फूफाजी", "happy", "stretch", "float")], cam="wide"),
             S("kitchen", "day", "मम्मी", "कोई रोटी पकड़ो! वो छत से चिपक गई!", "angry", [A("मम्मी", "scream", "pointup", "float", prop="flatbread")]),
             S("wedding", "evening", "narrator", "और फिर अचानक, ग्रेविटी वापस आ गई!", "shock", [A("दूल्हा", "shock", "shock", "float"), A("दुल्हन", "shock", "shock", "float"), A("फूफाजी", "shock", "shock", "float")],
               then=dict(do={"दूल्हा": "fall", "दुल्हन": "fall", "फूफाजी": "fall"}, text="धड़ाम!", sfx="thud")),
             S("wedding", "evening", "दुल्हन", "सब ठीक है ना? पर फूफाजी कहाँ गए?", "scared", [A("दूल्हा", "scared", "shrug"), A("दुल्हन", "think", "chin")]),
             S("wedding", "evening", "फूफाजी", "मैं बिरयानी में हूँ! और अब यहीं रहूँगा!", "happy", [A("फूफाजी", "happy", "stretch", "dance", onhead="shallow pan of food")],
               then=dict(ex={"फूफाजी": "proud"}, pose={"फूफाजी": "chest"}, sfx="fanfare"))]),
    dict(title="अगर मन की बात सबको सुनाई दे? 🤯", en="If Everyone Could Hear Your Thoughts", tags=["what if", "relatable", "hindi comedy"], hook=["अगर मन की बात", "सबको सुनाई दे?"],
         cast={"मैं": dict(type="man", role=""), "मैडम": dict(type="woman", role="teacher"), "आंटी": dict(type="oldwoman", role=""), "बॉस": dict(type="man", role="boss"), "रिया": dict(type="woman", role="")},
         end="आपके मन में क्या चल रहा है?", shots=[
             S("street", "day", "narrator", "एक दिन, सबके मन की बात ज़ोर से सुनाई देने लगी!", "shock", [A("आंटी", "smirk", "stand", think="dumpling"), A("मैं", "shock", "cheeks"), A("बॉस", "proud", "hips", think="money bag")]),
             S("classroom", "day", "मैडम", "बच्चों, मुझे पढ़ाना बहुत पसंद है!", "happy", [A("मैडम", "sweet", "wave")], then=dict(ex={"मैडम": "shock"}, sfx="scratch")),
             S("classroom", "day", "मैडम", "उफ़, ये घंटी कब बजेगी!", "sad", [A("मैडम", "bored", "cheeks", think="bell")], cam="close"),
             S("living", "evening", "आंटी", "अरे, खाने की क्या ज़रूरत थी!", "happy", [A("मैं", "sweet", "tray", prop="cookie"), A("आंटी", "sweet", "wave")]),
             S("living", "evening", "आंटी", "एक घंटे से बैठी हूँ, समोसे कहाँ हैं!", "angry", [A("मैं", "shock", "shock"), A("आंटी", "angry", "chest", think="dumpling")]),
             S("office", "day", "बॉस", "तुम सब मेरा परिवार हो!", "proud", [A("मैं", "sweet", "stand"), A("बॉस", "proud", "point")]),
             S("office", "day", "बॉस", "वैसे, इस लड़के का नाम क्या है?", "sneaky", [A("मैं", "bored", "stand"), A("बॉस", "think", "chin", think="red question mark")],
               then=dict(ex={"मैं": "angry"}, sfx="rimshot")),
             S("park", "evening", "रिया", "नहीं, मैं बिल्कुल नाराज़ नहीं हूँ।", "lazy", [A("मैं", "happy", "wave", prop="bouquet"), A("रिया", "bored", "hips")]),
             S("park", "night", "narrator", "फिर उसके मन की आवाज़, पूरे शहर ने सुनी!", "scared", [A("मैं", "scream", "shock", "shake"), A("रिया", "angry", "hips", "grow", aura="red", think="volcano")],
               weather="storm", then=dict(do={"मैं": "exit"}, text="भागो!", sfx="vineboom"))]),
]

BANK += MORE

FORMULA = [
    "'अगर ... हो जाए?' — ek ajeeb niyam/superpower poori duniya pe lag jaaye, 3-4 alag jagah uska asar, ant mein hero khud phanse",
    "Ulti duniya — do logon ki jagah badal jaaye (bachcha-papa, boss-naukar, marij-doctor), ant mein palti",
    "Koi cheez ya jaanwar bolne lage (phone, fridge, kutta, sofa) aur sabke raaz khol de — cast mein uska 'role' robot/ghost jaisa, ya fx.head emoji",
    "Anjaan mehmaan — alien / bhoot / robot / raja aaj ke zamane ki aam cheez pehli baar kare (metro, ration line, diet, OTP)",
    "Chhota jhooth jo har shot mein bada hota jaaye, ant mein sabse bada dhamaka",
    "Mukaabla — do log kisi bekaar si baat pe jung lad rahe hain, ant mein teesra jeet jaaye",
    "Bhavishya 2126 — aaj ki aadat bhavishya mein kitni ajeeb ho gayi",
    "Time travel — dada-dadi ke zamane mein ya raja ke darbaar mein aaj ka ladka phans gaya",
    "Jaasoosi — ghar/office mein choti si chori (samosa, charger, remote), 3 shak, ant mein chaunkane wala chor",
    "Wish galat poori hui — jinn/robot ne wish ko shabd-dar-shabd poora kar diya",
    "Dil ko chhoone wali kahani — chhoti si neki, ant mein aansu wali muskaan (comedy kam, bhaav zyada)",
    "Aakhri insaan / akela din — sab gayab ho gaye, hero ka maza aur phir musibat",
    "Kisi cheez ki kahani usi ki zubaani (chappal, ATM, alarm ghadi, tiffin) — hero ke sir pe fx.head emoji",
    "Ek jhooti afwaah poore mohalle mein ghoomkar wapas usi ke paas aaye, bilkul badli hui",
    "Darawni raat jiska raaz bahut mazedaar nikle",
    "Superhero jiski power bilkul bekaar hai, par ant mein wahi kaam aaye",
]


def prompt(seed, recent):
    r = random.Random(seed)
    pl = r.sample(list(PLACE_HI), 5)
    ex = r.choice(BANK)
    return f"""Tum India ke sabse mazedaar Shorts lekhak ho. Ek BILKUL NAYI 35-45 second ki cartoon kahani likho (Hindi, Devanagari, aam bolchaal).

DHANCHA (isi pe): {r.choice(FORMULA)}
JAGAH (inme se 2-4 chuno, kahani jahan jaaye): {', '.join(f'{p} ({PLACE_HI[p]})' for p in pl)}
SHURUAAT ka time: {r.choice(['day', 'evening', 'night'])}
Ye ho chuki hain, inse milti-julti BILKUL nahi: {'; '.join([*recent[-40:], *(b['title'] for b in BANK)])}

NIYAM
- Pehla shot: ek hi vaakya mein ajeeb baat bata do (dekhne wala ruk jaaye). Har shot kahani aage badhaye, "isliye/par" se juda ho.
- Aakhri shot: aisa twist jo pehli baat se juda ho par socha na ho. Yahi sabse zaroori hai, pehle twist socho phir kahani.
- 8-10 shot. Har "say" 5-13 shabd (max 75 akshar), ek saans mein bolne layak. Dialogue zyada, narrator kam. Ank shabdon mein.
- 2-4 log, sabka alag swabhaav. Jo bol raha hai wo us shot ke "who" mein ho.
- Jo bola ja raha hai wahi dikhe: ex / pose / do / fx dhyan se chuno, har shot alag.
- Saaf-suthra: gaali, double-meaning, dharm, jaati, neta, asli celebrity, brand, khoon, sharab nahi. Kisi ke rang/motape ka mazaak nahi.

SIRF JSON do, is dhanche mein:
{{"title": "Hindi title max 45 akshar + 1 emoji", "en": "short English title", "tags": ["5-8 tags"], "hook": ["max 16 akshar", "max 16 akshar"], "narrator": "m" ya "f",
 "cast": {{"naam": {{"type": {'|'.join(TYPES)}, "role": "" ya {'|'.join(ROLES)}}}}},
 "shots": [{{"place": "...", "time": "day|evening|night", "by": "narrator" ya cast ka naam, "say": "...", "emo": {'|'.join(EMO)},
   "who": [{{"id": "naam", "ex": {'|'.join(('normal', 'happy', 'smirk', 'shock', 'scared', 'bored', 'sleepy', 'proud', 'sweet', 'angry', 'think', 'scream'))},
     "pose": stand|hips|point|pointup|wave|shock|cheeks|shrug|chest|tray|stretch|chin|phone,
     "do": none|enter|exit|walk|run|sneak|jump|dance|shake|fall|float|spin|grow|shrink|vanish|appear|sleep|bow,
     "prop": "haath mein cheez, English emoji naam (optional)",
     "fx": {{"think": "emoji naam", "meter": {{"label": "chhota Hindi shabd", "n": 5, "to": 9}}, "alpha": 0.4, "size": 0.5, "clones": 4, "aura": "red|blue|green|gold|purple", "head": "emoji naam (sir ki jagah)", "onhead": "emoji naam"}} (sab optional)}}],
   "then": {{"ex": {{"naam": "..."}}, "pose": {{}}, "do": {{}}, "text": "bada shabd max 12 akshar", "sfx": "ding|vineboom|trombone|boing|thud|splat|fanfare|rimshot|sparkle"}} (bolne ke baad ka reaction, 3-5 shots mein),
   "card": "jaise: अगले दिन (optional)", "fall": "upar se barasne wali emoji (optional)", "weather": "rain|snow|storm (optional)"}}],
 "end": "comment karwane wala chhota sawaal"}}

Udaharan (sirf dhancha dekho, kahani copy mat karo):
{json.dumps(ex, ensure_ascii=False)}"""


# ───────────── AI ki galtiyan theek karo
def _icon(n):
    n = str(n or "").strip()
    if not n:
        return None
    if re.fullmatch(r"[0-9A-F]{4,5}(-[0-9A-F]{4,5})*", n) and K.has_icon(n):
        return n
    hx = "-".join(f"{ord(ch):X}" for ch in n if ord(ch) > 0x2000 and ord(ch) != 0xFE0F)
    return hx if hx and K.has_icon(hx) else K.find_icon(n) if n.isascii() else None


def _fx(fx):
    out, fx = {}, fx if isinstance(fx, dict) else {}
    for k in ("think", "head", "onhead"):
        if _icon(fx.get(k)):
            out[k] = _icon(fx[k])
    for k, a, b in (("alpha", .3, 1), ("size", .4, 1.5), ("clones", 0, 6)):
        try:
            if fx.get(k):
                out[k] = clamp(float(fx[k]), a, b)
        except (TypeError, ValueError):
            pass
    if isinstance(fx.get("aura"), str):
        out["aura"] = fx["aura"]
    if fx.get("old"):                                                                     # baal safed
        out["old"] = True
    m = fx.get("meter")
    if isinstance(m, dict):
        try:
            n = int(float(m.get("n", 0)))
            out["meter"] = dict(label=str(m.get("label") or "")[:12], n=max(-10 ** 8, min(10 ** 8, n)), to=max(-10 ** 8, min(10 ** 8, int(float(m.get("to", n))))))
        except (TypeError, ValueError):
            pass
    return out


def normal(st):
    """Saaf kahani lautata hai; bahut kharab ho to ValueError."""
    from toon import EX, POSE
    from toon_play import DO
    from toon_world import PLACES
    dev = lambda s: len(re.findall(r"[\u0900-\u097F]", str(s)))
    cast = {}
    for n, c in (st.get("cast") or {}).items():
        c = c if isinstance(c, dict) else {}
        cast[str(n)] = dict(type=c.get("type") if c.get("type") in TYPES else "man", role=c.get("role") if c.get("role") in ROLES else "")
    if not cast or len(cast) > 6:
        raise ValueError("cast galat")
    shots, prev = [], None
    for s in st.get("shots") or []:
        say = " ".join(K.clean(s.get("say")).split())
        if not dev(say):
            continue
        if len(say) > 105:
            raise ValueError(f"line lambi: {say[:40]}")
        if re.search(r"[A-Za-z]{3,}", say):
            raise ValueError(f"English line: {say[:40]}")
        pl = str(s.get("place", "")).lower().strip()
        pl = pl if pl in PLACES else ALIAS.get(pl, prev["place"] if prev else "street")
        who, seen = [], set()
        for w in (s.get("who") or [])[:3]:
            if not isinstance(w, dict) or w.get("id") not in cast or w["id"] in seen:
                continue
            seen.add(w["id"])
            who.append(dict(id=w["id"], ex=w.get("ex") if w.get("ex") in EX else "normal", pose=w.get("pose") if w.get("pose") in POSE else "stand",
                            do=w.get("do") if w.get("do") in DO else "none", prop=_icon(w.get("prop")), fx=_fx(w.get("fx"))))
        by = s.get("by") if s.get("by") in cast else "narrator"
        if by != "narrator" and by not in seen:
            who = (who + [dict(id=by, ex="normal", pose="chest", do="none", prop=None, fx={})])[-3:]
        if not who:
            who = [dict(id=next(iter(cast)), ex="shock", pose="shock", do="none", prop=None, fx={})]
        for w in who:                                                                    # bolte waqt gayab/baahar nahi
            if w["id"] == by and w["do"] in ("exit", "vanish", "sleep", "fall"):
                w["do"] = "none"
        th0, th = s.get("then") if isinstance(s.get("then"), dict) else {}, {}
        ids = {w["id"] for w in who}
        for k, ok in (("ex", EX), ("pose", POSE), ("do", DO)):
            d = {n: v for n, v in (th0.get(k) or {}).items() if n in ids and v in ok} if isinstance(th0.get(k), dict) else {}
            if d:
                th[k] = d
        if isinstance(th0.get("fx"), dict):
            th["fx"] = {n: _fx(v) for n, v in th0["fx"].items() if n in ids}
        tx = K.clean(th0.get("text")).strip()
        if tx and len(tx) <= 16 and not re.search(r"[A-Za-z]{3,}", tx):
            th["text"] = tx
        if th0.get("sfx"):
            th["sfx"] = str(th0["sfx"])
        if any((w["fx"].get("meter") or {}).get("to") != (w["fx"].get("meter") or {}).get("n") for w in who):
            th.setdefault("sfx", "ding")
        if set(th) == {"sfx"} and not any("meter" in w["fx"] for w in who):
            th["ex"] = {}
        prev = dict(place=pl, time=s.get("time") if s.get("time") in ("day", "evening", "night") else prev["time"] if prev else "day", by=by, say=say,
                    emo=s.get("emo") if s.get("emo") in EMO else None, who=who, then=th, cam=s.get("cam"), fall=_icon(s.get("fall")),
                    weather=s.get("weather") if pl in ("street", "park", "village", "rooftop", "jungle", "beach") else None,
                    card=K.clean(s.get("card")).strip()[:20] if dev(s.get("card")) else None)
        shots.append(prev)
    tot = sum(len(s["say"]) for s in shots)
    if not 7 <= len(shots) <= 13 or not 260 <= tot <= 720:
        raise ValueError(f"{len(shots)} shot, {tot} akshar")
    hook = [K.clean(h).strip() for h in (st.get("hook") or []) if dev(h)][:2]
    if len(hook) < 2 or max(map(len, hook)) > 26:
        raise ValueError("hook galat")
    t = " ".join(str(st.get("title") or "").split())
    if not dev(t) or len(t) > 70:
        raise ValueError("title galat")
    return dict(title=t, en=str(st.get("en") or "")[:50], tags=[str(x)[:30] for x in (st.get("tags") or [])][:10], hook=hook, narrator=st.get("narrator"),
                cast=cast, shots=shots, end=(lambda e: e if dev(e) and len(e) <= 44 else "आप होते तो क्या करते?")(K.clean(st.get("end")).strip()), style=st.get("style"))


JUDGE = """Tum sakht comedy editor ho. Is Shorts kahani ko padho aur imaandari se number do (10 = lakhon views, 5 = theek-thaak, 3 = bekaar).
Dekho: shuruaat rokti hai? har line pichhli se judi hai aur samajh aati hai? Hindi sahi aur bolchaal wali hai? aakhri twist sach mein mazedaar/chhoone wala hai?
Gandi, dharm/jaati/rajneeti, asli insaan/brand ho to 0. JSON do: {"score": n, "kami": "ek line"}
"""


def judge(st, order):
    chk, by = ask(JUDGE + st["title"] + "\n" + lines(st), order)
    try:
        return float((chk or {}).get("score") or 0), str((chk or {}).get("kami") or "")[:200], by
    except (TypeError, ValueError):
        return 0.0, "", by


def lines(st):
    return "\n".join(f"[{s['place']}] {s['by']}: {s['say']}" + (f"  ({s['then'].get('text')})" if s["then"].get("text") else "") for s in st["shots"])


OR_MODELS = ["google/gemma-4-31b-it:free", "z-ai/glm-5.3:free", "prime-intellect/intellect-4:free", "recursive/flint-v1.1:free",
             "nvidia/nemotron-3-ultra-550b-a55b:free", "google/gemma-4-26b-a4b-it:free"]
_DEAD = {}


def brains():
    """[(naam, key, model)] — GitHub Models, Groq, NVIDIA..., OpenRouter ke kai free model"""
    import sim_auto
    import story_ai
    out = []
    for key, name in sim_auto._provs():
        if story_ai.base_for(key) == story_ai.CF_API:                                     # sabse pehle: poori kahani deta hai, limit kam lagti hai
            out = [(f"Cloudflare {m.split('/')[-1]}", key, m) for m in story_ai.CF_MODELS] + out
        elif name == "OpenRouter":
            out += [(m.split("/")[1].split(":")[0], key, m) for m in OR_MODELS]
        else:
            out.append((name, key, story_ai.pick_model(key, task="story")))
    return out


def _json(out):
    """AI ka JSON; chhoti galtiyan (fence, faltu/chhuta comma) theek karke."""
    x = re.search(r"\{.*\}", out or "", re.S).group(0)
    try:
        return json.loads(x)
    except json.JSONDecodeError:
        import json_repair
        d = json_repair.loads(x)
        if not isinstance(d, dict):
            raise
        return d


def ask(txt, order, tries=6):
    """Pehla jo sahi JSON de. 429 wala thodi der aaram, 401/404 wala is run mein band."""
    import story_ai
    for name, key, model in [b for b in order if _DEAD.get(b[0], 0) < time.time()][:tries]:
        t = time.time()
        try:
            body = {"model": model, "messages": [{"role": "user", "content": txt}], "temperature": .9}
            if name in ("GitHub Models", "Cerebras"):
                body["response_format"] = {"type": "json_object"}
            if name.startswith("Cloudflare"):
                body["max_tokens"] = 9000
            return _json(story_ai._req("/chat/completions", body, key=key, timeout=150)["choices"][0]["message"]["content"]), name
        except Exception as e:  # noqa: BLE001
            code = getattr(e, "code", 0)
            _DEAD[name] = time.time() + (9999 if code in (401, 403, 404) else 65 if code == 429 else 0)
            print(f"   ⚠️  {name}: {str(e)[:80]} ({time.time() - t:.0f}s)")
    return None, None


def write(seed, recent=(), want=3, floor=7.0):
    """-> (kahani, kisne). 3 kahaniyan, doosra AI number deta hai, sabse achhi. Koi 7+ na ho to haath ki likhi bank se."""
    bs, got = brains(), []
    for k in range(want * 2):
        if len(got) >= want or not bs:
            break
        used = {g[2] for g in got}
        raw, who = ask(prompt(seed * 31 + k, list(recent)), [b for b in bs if b[0] not in used] + [b for b in bs if b[0] in used])
        if not raw:
            time.sleep(20)
            continue
        try:
            st = normal(raw)
        except Exception as e:  # noqa: BLE001
            print(f"   ({who}: {str(e)[:100]})")
            continue
        other = [b for b in bs if b[0] != who]
        sc, kami, by = judge(st, other)
        print(f"🤖 {who}: {st['title']} — {sc}/10 ({by}: {kami[:90]})")
        if 4 <= sc < 8 and kami:                                                          # kami batakar dobara likhwao
            raw2, w2 = ask(f"""Ye Shorts kahani ({sc}/10) aur sampaadak ki kami: "{kami}".
Ise kaafi behtar banao: tez shuruaat, har dialogue mazedaar aur kirdaar ke mizaj ka, aur aakhri line aisi ki hansi/jhatka lage. Kahani bekaar ho to usi soch pe nayi likho.
Wahi JSON dhancha, wahi niyam (say max 75 akshar, Devanagari, saaf-suthri, 8-10 shot). Sirf JSON.\n{json.dumps(raw, ensure_ascii=False)}""", [b for b in bs if b[0] == who] + other)
            try:
                st2 = normal(raw2)
                s2, k2, b2 = judge(st2, [b for b in bs if b[0] != w2])
                print(f"   ✍️  dobara: {st2['title']} — {s2}/10 ({b2}: {k2[:90]})")
                if s2 > sc:
                    sc, st = s2, st2
            except Exception as e:  # noqa: BLE001
                print("   (dobara:", str(e)[:90], ")")
        got.append((sc, st, who))
        if sc >= 9:
            break
    best = max(got, key=lambda x: x[0], default=(0, None, None))
    if best[0] >= floor:
        return best[1], best[2]
    left = [b for b in BANK if b["title"] not in set(recent)] or BANK
    print("↩️  AI ki kahani kamzor — bank se")
    return normal(random.Random(seed).choice(left)), "bank"


if __name__ == "__main__":
    st, who = write(int(os.environ.get("TOON_SEED") or 1))
    print(who, "\n" + lines(st))
    open(sys.argv[1], "w").write(json.dumps(st, ensure_ascii=False, indent=1))
