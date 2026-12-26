"""Awaaz ka TEST: ek hi news ki lines Parler aur OmniVoice dono se. Roz ke loop ise nahi chalate, kuch upload nahi hota.

    python stickman/voice_test.py lines                    # sirf lines dikhao
    python stickman/voice_test.py parler OUT               # asli channel wali awaaz + time
    python stickman/voice_test.py omni OUT REF STEPS       # REF = parler wala folder (namoona awaaz wahi se)
    python stickman/voice_test.py own OUT STEPS NAAM,NAAM  # OmniVoice ki APNI awaaz, Parler ke bina (har kirdaar alag)
    python stickman/voice_test.py audition OUT NAAM,NAAM   # Parler ke alag speaker, sab wahi 5 lines bolte hain
    python stickman/voice_test.py check FOLDER...          # Whisper se sunkar dekho shabd sahi bole ya nahi
OmniVoice ka model CC-BY-NC hai (kamai wale kaam ke liye nahi) — sirf tulna ke liye.
"""
import json
import os
import resource
import sys
import time
import wave
from pathlib import Path

import numpy as np

SR = 24000
STORY = os.environ.get("VT_STORY") or "The 5 AM Challenge"


def lines():
    """[(naam, awaaz, emotion, line)] — awaaz wahi jo toon_news.finish deta hai"""
    from toon_news_bank import KH, NEWS
    b = next(n for n in NEWS if n["en"] == STORY)
    vk = lambda n: b["voice"].get(n) or ("m" if n == KH else "old_m" if b["cast"][n]["type"] == "man" else "f")
    return [(s["by"], vk(s["by"]), None if s.get("emo") == "news" else s.get("emo"), s["say"]) for s in b["shots"]]


def save(p, a):
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(SR)
        w.writeframes((np.clip(a, -1, 1) * 32767).astype("<i2").tobytes())


def run(out, name, load, say, only=None):
    out.mkdir(parents=True, exist_ok=True)
    t = time.time()
    load()
    rep = dict(name=name, load_s=round(time.time() - t, 1), cpu=os.cpu_count(), lines=[])
    for i, (who, vk, emo, txt) in enumerate(lines()):
        if only and who not in only:
            continue
        t = time.time()
        try:
            a = np.asarray(say(txt, vk, emo, who), dtype=np.float32).squeeze()
            a = a / max(float(np.abs(a).max()), 1e-6) * .85
            save(out / f"{i:02d}.wav", a)
            row = dict(i=i, who=who, voice=vk, emo=emo, text=txt, gen_s=round(time.time() - t, 1), audio_s=round(len(a) / SR, 2))
        except Exception as e:  # noqa: BLE001
            row = dict(i=i, who=who, voice=vk, text=txt, error=f"{e.__class__.__name__}: {e}"[:300])
        rep["lines"].append(row)
        print(row, flush=True)
        ok = [r for r in rep["lines"] if "audio_s" in r]
        rep.update(gen_s=round(sum(r["gen_s"] for r in ok), 1), audio_s=round(sum(r["audio_s"] for r in ok), 1),
                   peak_gb=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 1))
        (out / "report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    print(f"⏱️  {name}: {rep['audio_s']}s awaaz, {rep['gen_s']}s lage, load {rep['load_s']}s, RAM {rep['peak_gb']} GB")
    if any("error" in r for r in rep["lines"]):
        raise SystemExit("❌ kuch lines nahi bani")


def parler(out):
    import parler_voice as PV
    run(out, "Parler", PV._load, lambda x, vk, emo, who: PV.synth(x, vk, emo, SR))


def omni_load():
    import torch
    from huggingface_hub import snapshot_download
    from omnivoice import OmniVoice
    torch.set_num_threads(os.cpu_count() or 2)
    torch.manual_seed(7)
    p = snapshot_download("k2-fsa/OmniVoice", revision="3fc979d1cd72492cd679c5ac2611e0d7ac047ba1")
    print("model GB", round(sum(f.stat().st_size for f in Path(p).rglob("*") if f.is_file()) / 1e9, 2), flush=True)
    return OmniVoice.from_pretrained(p, device_map="cpu", dtype=torch.float32)


def omni(out, ref, steps):
    m, prompts = {}, {}

    def load():
        m["x"] = omni_load()
        rows = [r for r in json.loads((ref / "report.json").read_text())["lines"] if "audio_s" in r]
        for vk in {r["voice"] for r in rows}:                                             # har awaaz ka ~5s namoona (Parler ki apni banayi awaaz, kisi asli insaan ki nahi)
            r = min((r for r in rows if r["voice"] == vk), key=lambda r: abs(r["audio_s"] - 5))
            print("namoona", vk, r["i"], r["audio_s"], flush=True)
            prompts[vk] = m["x"].create_voice_clone_prompt(ref_audio=str(ref / f"{r['i']:02d}.wav"), ref_text=r["text"])

    run(out, f"OmniVoice {steps} step", load,
        lambda x, vk, emo, who: m["x"].generate(text=x, language="hi", voice_clone_prompt=prompts[vk], num_step=steps)[0])


# kirdaar -> (OmniVoice ko awaaz ka vivran, namoone ki line)
OWN = {
    "खबरीलाल": ("male, middle-aged, low pitch", "नमस्कार! मैं हूँ खबरीलाल! और आज की सबसे बड़ी ख़बर सुनकर आप हैरान रह जाएँगे!"),
    "चुटकी": ("female, young adult, high pitch", "जी हाँ! मैं हूँ चुटकी! और मैं इस वक़्त बिल्कुल मौक़े पर मौजूद हूँ!"),
    "नीरज": ("male, young adult, moderate pitch", "अरे भाई! आज तो मैंने कमाल ही कर दिया! देखना, अब सब बदल जाएगा!"),
    "मम्मी": ("female, middle-aged, moderate pitch", "हे भगवान! ये लड़का कभी नहीं सुधरेगा! मैं तो इससे तंग आ गई हूँ!"),
    "मुर्ग़ा": ("male, elderly, high pitch", "अरे साहब! मेरी भी तो कोई सुनो! इतने साल से यही काम कर रहा हूँ!"),
}


def own(out, steps, only):
    m, prompts = {}, {}

    def load():
        m["x"] = omni_load()
        for who in only:                                                                  # pehle awaaz gadho, phir usi namoone se saari lines (warna har line mein awaaz badlegi)
            t, (ins, txt) = time.time(), OWN[who]
            a = np.asarray(m["x"].generate(text=txt, language="hi", instruct=ins, num_step=steps)[0], dtype=np.float32).squeeze()
            f = out / f"namoona-{list(OWN).index(who)}.wav"
            save(f, a / max(float(np.abs(a).max()), 1e-6) * .85)
            prompts[who] = m["x"].create_voice_clone_prompt(ref_audio=str(f), ref_text=txt)
            print("awaaz bani", who, ins, round(len(a) / SR, 1), "s,", round(time.time() - t), "s lage", flush=True)

    run(out, f"OmniVoice apni awaaz {steps} step", load,
        lambda x, vk, emo, who: m["x"].generate(text=x, language="hi", voice_clone_prompt=prompts[who], num_step=steps)[0], only)


AUD_F = [("excited", "नीरज जी, आपकी तैयारी कैसी है?"), ("excited", "अब दिन के ग्यारह बजे हैं! देखते हैं, इनकी नई ज़िंदगी कैसी है!"),
         ("scared", "चोर! चोर! घर में कोई अंधेरे में घूम रहा है!"), ("sarcastic", "अब ये सीधा परसों उठेगा! मुर्ग़ा भी साथ में सो गया है!"),
         ("funny", "नमस्कार! आज की ताज़ा ख़बर, हमारे एंकर सोते हुए पाए गए!")]
AUD_M = [("excited", "बारह अलार्म! तीन बोतल पानी! और रात दो बजे तक प्रेरणा वाले वीडियो!"), ("angry", "साहब, इसने तो मुझे उठाया! तीस साल की नौकरी में पहली बार!"),
         (None, "इतिहास रचा गया! एक युवक ने कहा, कल से सुबह पाँच बजे उठूँगा!"), ("lazy", "मैं सो नहीं रहा! मैं आँखें बंद करके मेहनत कर रहा हूँ!"),
         ("proud", "कल से मैं भी पाँच बजे उठूँगा! और बुलेटिन सुबह छह बजे होगा!")]
AUD_D = ["दुनिया का सबसे ऊँचा पहाड़, एवरेस्ट! इसे यहाँ डाल दो, तो पूरा डूब जाएगा!", "एक हज़ार मीटर... इससे नीचे, सूरज की रोशनी कभी नहीं पहुँचती।",
         "और इसी खाई की तह में, वैज्ञानिकों को क्या दिखा? प्लास्टिक की एक थैली!"]
WOMEN = "Divya Rani Champa Sunita Radha Isha Neha Amrita Maya Aditi".split()


def audition(out, names):
    import parler_voice as PV
    import torch
    PV._load()
    if names[0].startswith("docu"):                                                       # documentary: har awaaz 3 line x 2 andaaz
        for n in names:
            for emo in ("docu", "docu2"):
                d, sp, rows = out / f"{n}-{emo}".replace("|", "-"), n.split("|")[1], []
                d.mkdir(parents=True, exist_ok=True)
                torch.manual_seed(5)
                for i, txt in enumerate(AUD_D):
                    t = time.time()
                    a = PV.synth(txt, f"m|{sp}", emo, SR)
                    save(d / f"{i:02d}.wav", a)
                    rows.append(dict(i=i, who=sp, voice=sp, emo=emo, text=txt, gen_s=round(time.time() - t, 1), audio_s=round(len(a) / SR, 2)))
                    print(rows[-1], flush=True)
                (d / "report.json").write_text(json.dumps(dict(name=f"{sp} {emo}", lines=rows, gen_s=round(sum(r["gen_s"] for r in rows), 1),
                                                               audio_s=round(sum(r["audio_s"] for r in rows), 1)), ensure_ascii=False, indent=1))
        return
    for n in names:
        d = out / n.replace("|", "-")                                                     # "kid_m|Sanjay" = kirdaar wale andaaz mein
        d.mkdir(parents=True, exist_ok=True)
        PV.SPEAKERS["aud"], rows = (n, "a moderate pitch"), []
        vk = n if "|" in n else "aud"
        torch.manual_seed(11)
        for i, (emo, txt) in enumerate(AUD_F if n in WOMEN or n.split("|")[0] in ("f", "kid_f", "old_f") else AUD_M):
            t = time.time()
            a = PV.synth(txt, vk, emo, SR)
            save(d / f"{i:02d}.wav", a)
            rows.append(dict(i=i, who=n, voice=n, emo=emo, text=txt, gen_s=round(time.time() - t, 1), audio_s=round(len(a) / SR, 2)))
            print(rows[-1], flush=True)
        (d / "report.json").write_text(json.dumps(dict(name=n, lines=rows, gen_s=round(sum(r["gen_s"] for r in rows), 1),
                                                       audio_s=round(sum(r["audio_s"] for r in rows), 1)), ensure_ascii=False, indent=1))


def wav16(p):
    """24k wav -> 16k float (Whisper seedha array leta hai, av ka jhanjhat nahi)"""
    with wave.open(str(p)) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768
    a = np.convolve(a, np.ones(2) / 2, "same")
    return np.interp(np.arange(0, len(a), SR / 16000), np.arange(len(a)), a).astype(np.float32)


def check(dirs):
    import re
    import unicodedata
    from difflib import SequenceMatcher
    from faster_whisper import WhisperModel
    w = WhisperModel("large-v3-turbo", device="cpu", compute_type="int8")
    norm = lambda s: re.sub(r"[^\u0900-\u097F]", "", unicodedata.normalize("NFD", s)).replace("\u093c", "")
    for d in dirs:
        rep = json.loads((d / "report.json").read_text())
        for r in rep["lines"]:
            if "audio_s" in r:
                r["heard"] = " ".join(s.text.strip() for s in w.transcribe(wav16(d / f"{r['i']:02d}.wav"), language="hi", beam_size=5)[0])
                r["match"] = round(SequenceMatcher(None, norm(r["text"]), norm(r["heard"]), autojunk=False).ratio(), 2)
                print(rep["name"], r["i"], r["match"], "|", r["text"], "|", r["heard"], flush=True)
        ok = [r["match"] for r in rep["lines"] if "match" in r]
        rep["match"] = round(sum(ok) / max(len(ok), 1), 3)
        (d / "report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1))
        print(f"📊 {rep['name']}: shabd {rep['match'] * 100:.0f}% mile, {rep['audio_s']}s awaaz, {rep['gen_s']}s lage")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "lines":
        print(*lines(), sep="\n")
    elif a[0] == "parler":
        parler(Path(a[1]))
    elif a[0] == "omni":
        omni(Path(a[1]), Path(a[2]), int(a[3]))
    elif a[0] == "audition":
        audition(Path(a[1]), a[2].split(","))
    elif a[0] == "own":
        own(Path(a[1]), int(a[2]), a[3].split(","))
    else:
        check([Path(x) for x in a[1:]])
