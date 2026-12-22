"""Скачивает модели. Общие нужны всегда, языковые — по стране или по языку песни. Повторный запуск докачивает недостающее.

  download_models.py kz | uz | all        страна (kz — казахский, uz — узбекский и русский, all — всё)
  download_models.py --lang uz|ru|kk      один язык: make_karaoke.py вызывает это сам, если модели языка ещё нет

Куда: кэш Hugging Face (~/.cache/huggingface) и кэш torch (~/.cache/torch) — стандартные места.
Whisper и прочие модели распознавания речи караоке НЕ нужны и сюда не входят.
"""
import os, pathlib, sys

MMS, K5 = "facebook/mms-1b-all", "alibiserikbay/k5-kazakh-russian-stt"
# mms-1b-all: общая часть 3,6 ГБ + маленький адаптер языка. Весь репозиторий не качаем: в нём >1000 адаптеров.
MMS_BASE = ["config.json", "preprocessor_config.json", "tokenizer_config.json", "special_tokens_map.json", "vocab.json", "model.safetensors"]
LANG_FILES = {
    "uz": [(MMS, f) for f in MMS_BASE + ["adapter.uzb-script_latin.safetensors"]],
    "ru": [(MMS, f) for f in MMS_BASE + ["adapter.rus.safetensors"]],
    "kk": [(K5, f) for f in ("config.json", "model.safetensors", "modeling_gigaam.py")],     # ~2,3 ГБ
}
COUNTRY_LANGS = {"kz": ["kk"], "uz": ["uz", "ru"], "all": ["uz", "ru", "kk"]}
LANG_NAME = {"uz": "узбекский", "ru": "русский", "kk": "казахский"}


def missing(lang):
    from huggingface_hub import try_to_load_from_cache as cached
    return [f"{r}/{f}" for r, f in LANG_FILES[lang] if not isinstance(cached(r, f), str)]


def aligner_file():
    import torch
    return pathlib.Path(torch.hub.get_dir()) / "checkpoints/model.pt"


def download_lang(lang):
    if not missing(lang):
        print("✓", LANG_NAME[lang], "— уже есть")
        return
    from huggingface_hub import hf_hub_download, snapshot_download
    print(LANG_NAME[lang] + "…")
    if lang == "kk":
        snapshot_download(K5, allow_patterns=["config.json", "model.safetensors", "*.py", "*.md", "*.txt"])
    else:
        for repo, f in LANG_FILES[lang]:
            hf_hub_download(repo, f)


def download_common():
    print("отделение голоса HTDemucs (~0,3 ГБ)…")
    from demucs.pretrained import get_model
    get_model("htdemucs")
    print("выравнивание MMS_FA (~1,2 ГБ)…")
    if not aligner_file().exists():
        from torchaudio.pipelines import MMS_FA
        MMS_FA.get_model(with_star=True)


if __name__ == "__main__":
    os.environ["HF_HUB_OFFLINE"] = "0"
    import common  # noqa: F401 — вывод в UTF-8
    if sys.argv[1:2] == ["--lang"]:
        download_lang(sys.argv[2])
    else:
        for l in COUNTRY_LANGS[sys.argv[1] if len(sys.argv) > 1 else "all"]:
            download_lang(l)
        download_common()
    print("модели готовы")
