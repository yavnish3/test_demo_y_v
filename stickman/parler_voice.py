"""AI4Bharat Indic Parler-TTS: Hindi awaaz jisme emotion likh ke diya jaata hai (gussa, darr, khushi...).
Model HuggingFace pe gated hai -> HF_TOKEN env chahiye (terms ek baar accept karke). Na mile toh engine
apne aap Microsoft (edge-tts) awaaz pe chala jaata hai.
"""
import os

import numpy as np

MODEL_ID = "ai4bharat/indic-parler-tts"
_M = {}

# character awaaz -> (speaker, pitch/pace description)
SPEAKERS = {
    "m": ("Rohit", "a moderate pitch"), "f": ("Divya", "a moderate pitch"),
    "kid_m": ("Aman", "a high pitch, like a young boy"), "kid_f": ("Rani", "a high pitch, like a young girl"),
    "old_m": ("Rohit", "a deep, low pitch, like an old man"), "old_f": ("Divya", "a slightly low pitch, like an elderly woman"),
}
# Har kirdaar ki alag awaaz, kirdaar ke hisaab se. "f|Neha" = mahila andaaz + Neha ki awaaz.
# Kram audition se (voice_test.py audition, 21 speaker): saaf Hindi + awaaz kitni bhaari/patli (Hz). Maya, Bikram, Amrita, Arjun, Aditi saaf nahi bole.
FIXED = {"खबरीलाल": "Rohit", "चुटकी": "Rani"}                # show ke pakke log: har video mein yahi, kisi aur ko nahi milti
CAST = {
    "young_m": ("m", ["Varun", "Nikhil", "Sanjay", "Karan", "Suresh"]),
    "mid_m": ("m", ["Suresh", "Nikhil", "Varun", "Karan", "Yash"]),
    "boss_m": ("m", ["Aman", "Suresh", "Varun", "Nikhil"]),             # police, boss, daroga: sabse bhaari
    "old_m": ("old_m", ["Yash", "Suresh", "Aman", "Nikhil"]),           # dheemi
    "kid_m": ("kid_m", ["Sanjay", "Bhanu", "Karan", "Nikhil"]),         # mardon mein sabse patli
    "young_f": ("f", ["Isha", "Radha", "Sunita", "Neha"]),
    "mid_f": ("f", ["Neha", "Radha", "Isha", "Sunita"]),
    "old_f": ("old_f", ["Divya", "Neha", "Radha"]),                     # Divya sabse bhaari
    "kid_f": ("kid_f", ["Champa", "Sunita", "Radha"]),                  # sabse patli
}
ELDER = ("जी", "पापा", "अंकल", "चाचा", "मामा", "मास्टर", "दुकान", "ठेले", "चायवाला", "ड्राइवर", "मम्मी", "माँ", "आंटी", "बुआ", "चाची", "मामी", "मौसी")


def kind(name, typ, role="", want=""):
    """kirdaar -> CAST ki kism. want = kahani mein likhi awaaz (kid_m, old_f...)"""
    name, typ, role = str(name or ""), str(typ or ""), str(role or "")
    if want in ("kid_m", "kid_f", "old_f") or typ in ("boy", "girl"):
        return want if want in ("kid_m", "kid_f", "old_f") else "kid_m" if typ == "boy" else "kid_f"
    if typ in ("oldman", "oldwoman"):
        return "old_m" if typ == "oldman" else "old_f"
    elder = any(name.endswith(w) if w == "जी" else w in name for w in ELDER)
    if typ == "woman" or want == "f":
        return "mid_f" if elder else "young_f"
    return "boss_m" if role in ("police", "boss") else "mid_m" if elder or want == "old_m" else "young_m"


def assign(cast):
    """{naam: {type, role, voice}} -> {naam: "f|Neha"}; ek kahani mein do kirdaar ki awaaz kabhi ek nahi."""
    out, taken = {}, set(FIXED.values())
    ks = {n: kind(n, c.get("type"), c.get("role"), c.get("voice")) for n, c in cast.items()}
    for n in cast:
        if n in FIXED:
            out[n] = f"{'f' if cast[n].get('type') == 'woman' else 'm'}|{FIXED[n]}"
    for n in sorted((n for n in cast if n not in FIXED), key=lambda n: len(CAST[ks[n]][1])):      # jinke paas kam awaazein hain unki baari pehle
        base, pool = CAST[ks[n]]
        rest = [s for b, p in CAST.values() if b[-1] == base[-1] for s in p]                      # apni kism khatam to usi gender ki koi bachi hui
        sp = next((s for s in pool + rest if s not in taken), pool[0])
        taken.add(sp)
        out[n] = f"{base}|{sp}"
    return out


EMOTION = {
    "angry": ("an angry, loud", "fast"), "funny": ("a happy, playful", "moderate"), "happy": ("a happy", "moderate"),
    "excited": ("a very excited, happy", "fast"), "sad": ("a sad", "slow"), "scared": ("a fearful, nervous", "fast"),
    "sneaky": ("a soft, whispering", "slow"), "shock": ("a surprised, shocked", "fast"), "lazy": ("a sleepy, tired", "slow"),
    "proud": ("a confident", "moderate"), "sarcastic": ("a mocking, sarcastic", "moderate"),
    "news": ("a loud, formal, dramatic, authoritative TV news-anchor", "very fast"),
    None: ("an expressive, conversational", "moderate"),
}


def available():
    return bool(os.environ.get("HF_TOKEN")) and os.environ.get("TTS_ENGINE", "auto") in ("auto", "parler")


def _load():
    if _M:
        return _M
    import torch
    from parler_tts import ParlerTTSForConditionalGeneration
    from transformers import AutoTokenizer
    tok = os.environ.get("HF_TOKEN")
    torch.set_num_threads(max(1, os.cpu_count() or 2))
    model = ParlerTTSForConditionalGeneration.from_pretrained(MODEL_ID, token=tok).eval()
    _M.update(torch=torch, model=model, tok=AutoTokenizer.from_pretrained(MODEL_ID, token=tok),
              dtok=AutoTokenizer.from_pretrained(model.config.text_encoder._name_or_path, token=tok))
    return _M


def describe(voice_key, emo):
    base, _, sp = str(voice_key).partition("|")
    name, pitch = SPEAKERS.get(base, SPEAKERS["m"])
    name = sp or name
    tone, pace = EMOTION.get(emo, EMOTION[None])
    return (f"{name} speaks naturally like a real person in a casual conversation, in {tone} tone with {pitch} and "
            f"a {pace} pace, with natural pauses and genuine emotion, not overacting. "
            f"The recording is very clear audio with no background noise.")


def synth(text, voice_key, emo, sr_out):
    """Return: float32 mono audio at sr_out."""
    m = _load()
    torch = m["torch"]
    d = m["dtok"](describe(voice_key, emo), return_tensors="pt")
    p = m["tok"](text, return_tensors="pt")
    sr = int(m["model"].config.sampling_rate)
    need = min(.35, .02 * len(text))                          # isse chhoti awaaz = model ne line boli hi nahi
    for go in range(4):                                       # kabhi-kabhi khaali awaaz aati hai: wahi line dobara
        with torch.inference_mode():
            gen = m["model"].generate(input_ids=d.input_ids, attention_mask=d.attention_mask,
                                      prompt_input_ids=p.input_ids, prompt_attention_mask=p.attention_mask)
        a = np.atleast_1d(gen.cpu().numpy().squeeze()).astype(np.float32)
        if (np.abs(a) > 0.01).sum() / sr >= need * .3 and len(a) / sr >= need:
            break
        print(f"   ↻ khaali awaaz ({len(a) / sr:.2f}s), dobara: {text[:30]}", flush=True)
    else:
        raise RuntimeError("4 baar khaali awaaz")
    if sr != sr_out and len(a):
        x = np.linspace(0, len(a) - 1, int(len(a) * sr_out / sr))
        a = np.interp(x, np.arange(len(a)), a).astype(np.float32)
    nz = np.nonzero(np.abs(a) > 0.01)[0]                    # aage-peeche ki chuppi kaato
    if len(nz):
        a = a[max(0, nz[0] - 800): nz[-1] + 2000]
    peak = float(np.abs(a).max() or 1)
    return a / peak * 0.85
