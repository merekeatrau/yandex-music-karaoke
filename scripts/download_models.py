"""Скачивает ВСЕ модели, нужные караоке, по точному списку (~7,5 ГБ). Повторный запуск докачивает недостающее.

Куда: кэш Hugging Face (~/.cache/huggingface) и кэш torch (~/.cache/torch) — стандартные места,
откуда их потом берут демукс, torchaudio и transformers. Whisper и прочие модели распознавания речи
караоке НЕ нужны и сюда не входят.
"""
import os
os.environ["HF_HUB_OFFLINE"] = "0"
from huggingface_hub import hf_hub_download, snapshot_download

# 1) facebook/mms-1b-all — языковая модель для uz и ru (общая часть + два адаптера). ~3,6 ГБ.
#    Весь репозиторий не качаем: в нём >1000 адаптеров других языков.
MMS = "facebook/mms-1b-all"
for f in ["config.json", "preprocessor_config.json", "tokenizer_config.json", "special_tokens_map.json",
          "vocab.json", "model.safetensors", "adapter.uzb-script_latin.safetensors", "adapter.rus.safetensors"]:
    print("mms-1b-all:", f, flush=True)
    hf_hub_download(MMS, f)

# 2) alibiserikbay/k5-kazakh-russian-stt — языковая модель для kk (+ свой код modeling_gigaam.py). ~2,3 ГБ.
print("K5 (kk)…", flush=True)
snapshot_download("alibiserikbay/k5-kazakh-russian-stt",
                  allow_patterns=["config.json", "model.safetensors", "*.py", "*.md", "*.txt"])

# 3) HTDemucs — отделение голоса от музыки. Качает сам demucs при первом запуске; скачиваем заранее.
print("HTDemucs…", flush=True)
from demucs.pretrained import get_model
get_model("htdemucs")

# 4) MMS_FA — многоязычный выравниватель torchaudio (~1,2 ГБ, в ~/.cache/torch/hub/checkpoints/model.pt).
print("MMS_FA…", flush=True)
from torchaudio.pipelines import MMS_FA
MMS_FA.get_model(with_star=True)

print("модели готовы")
