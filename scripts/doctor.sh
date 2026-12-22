#!/bin/zsh
# Проверка установки: что стоит и что нет. Ничего не меняет.
REPO=${0:A:h:h}; cd "$REPO"; source scripts/env.sh; ok=0; bad=0
chk(){ if eval "$2" >/dev/null 2>&1; then print -P "%F{green}✓%f $1"; ok=$((ok+1)); else print -P "%F{red}✗ $1%f   → $3"; bad=$((bad+1)); fi; }
chk "uv (.tools)" "test -x .tools/bin/uv && uv --version" "zsh setup.sh"
chk "Node.js (.tools)" "test -x .tools/node/bin/node && node -v" "zsh setup.sh"
chk "ffmpeg 9 с H.264 и DXV3 (.tools)" "test -L .tools/bin/ffmpeg && ffmpeg -hide_banner -encoders | grep -q ' dxv ' && ffmpeg -hide_banner -encoders | grep -q libx264" "zsh setup.sh"
chk "ffprobe (.tools)" "ffprobe -version" "zsh setup.sh"
chk "Python 3.11 (.venv)" ".venv/bin/python -c 'import sys; assert sys.version_info[:2]==(3,11)'" "zsh setup.sh"
chk "Python-пакеты" ".venv/bin/python -c 'import torch, torchaudio, demucs, transformers, uharfbuzz, fontTools, hydra, omegaconf, sentencepiece, soundfile'" "zsh setup.sh"
chk "Apple GPU (MPS)" ".venv/bin/python -c 'import torch; assert torch.backends.mps.is_available()'" "нужен Mac на Apple Silicon"
chk "Remotion (node_modules)" "test -d karaoke/node_modules/@remotion/cli" "zsh setup.sh"
chk "браузер Remotion (~/remotion-browser)" "test -x ~/remotion-browser/chrome-headless-shell-mac-arm64/chrome-headless-shell" "zsh setup.sh (шаг 3)"
chk "шрифт YS Music Headline" "test -s karaoke/public/fonts/ys-music-headline-black.woff2" "zsh setup.sh <архив бренда>"
for d in intro intro_wide intro_hd intro_ru intro_wide_ru intro_hd_ru; do chk "интро $d (90 кадров)" "test \$(ls karaoke/public/$d | wc -l) -ge 90" "zsh setup.sh <архив бренда>"; done
MODELS=$(cat <<'PY'
import os; os.environ["HF_HUB_OFFLINE"]="1"
from huggingface_hub import try_to_load_from_cache as c
need = [("facebook/mms-1b-all", f) for f in ["config.json","vocab.json","model.safetensors","adapter.uzb-script_latin.safetensors","adapter.rus.safetensors"]]
need += [("alibiserikbay/k5-kazakh-russian-stt", f) for f in ["config.json","model.safetensors","modeling_gigaam.py"]]
miss = [f"{r}/{f}" for r, f in need if not isinstance(c(r, f), str)]
import pathlib, torch
if not (pathlib.Path(torch.hub.get_dir()) / "checkpoints/model.pt").exists(): miss.append("MMS_FA model.pt")
from demucs.pretrained import get_model
try: get_model("htdemucs")
except Exception: miss.append("htdemucs")
assert not miss, miss
PY
)
chk "модели (mms-1b-all uz/ru, K5 kk, HTDemucs, MMS_FA)" ".venv/bin/python -c '$MODELS'" ".venv/bin/python scripts/download_models.py"
echo; echo "в порядке: $ok, проблем: $bad"; exit $bad
