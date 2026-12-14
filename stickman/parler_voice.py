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
    name, pitch = SPEAKERS.get(voice_key, SPEAKERS["m"])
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
    with torch.inference_mode():
        gen = m["model"].generate(input_ids=d.input_ids, attention_mask=d.attention_mask,
                                  prompt_input_ids=p.input_ids, prompt_attention_mask=p.attention_mask)
    a = gen.cpu().numpy().squeeze().astype(np.float32)
    sr = int(m["model"].config.sampling_rate)
    if sr != sr_out and len(a):
        x = np.linspace(0, len(a) - 1, int(len(a) * sr_out / sr))
        a = np.interp(x, np.arange(len(a)), a).astype(np.float32)
    nz = np.nonzero(np.abs(a) > 0.01)[0]                    # aage-peeche ki chuppi kaato
    if len(nz):
        a = a[max(0, nz[0] - 800): nz[-1] + 2000]
    peak = float(np.abs(a).max() or 1)
    return a / peak * 0.85
