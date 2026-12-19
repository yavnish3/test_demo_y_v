#!/usr/bin/env bash
# Parler (Hindi emotional TTS) ko GitHub ki CPU machine pe install karo.
# Pehle torch + torchaudio DONO CPU index se (PyPI wala torchaudio CUDA 13 maangta hai -> libcudart error),
# phir parler-tts unhi versions ke saath (constraint), phir naya protobuf (sentencepiece ke liye).
set -euo pipefail
CPU=https://download.pytorch.org/whl/cpu
pip install -q "torch==2.15.0" "torchaudio==2.11.1" --index-url "$CPU"   # 2.16 mein torch.jit.script hata -> Parler toota
python - > /tmp/torch-pins.txt <<'PY'
import torch, torchaudio
print(f"torch=={torch.__version__}")
print(f"torchaudio=={torchaudio.__version__}")
PY
cat /tmp/torch-pins.txt
pip install -q -r stickman/requirements-tts.txt -c /tmp/torch-pins.txt --extra-index-url "$CPU"
pip install -q -U "protobuf>=5.29"
python -c "import torch, torchaudio, parler_tts, sentencepiece; from google.protobuf import runtime_version; print('parler ready', torch.__version__, torchaudio.__version__)"
