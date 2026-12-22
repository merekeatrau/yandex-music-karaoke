"""Проверка установки: что стоит и что нет. Ничего не меняет. Чинит всё повторный запуск установки (setup.sh / setup.ps1)."""
import importlib, os, pathlib, subprocess, sys
import common as c

os.environ["HF_HUB_OFFLINE"] = "1"


def packages():
    for m in "torch torchaudio demucs transformers uharfbuzz fontTools hydra omegaconf sentencepiece soundfile".split():
        importlib.import_module(m)


def ffmpeg():
    enc = c.output(["ffmpeg", "-hide_banner", "-encoders"], stderr=subprocess.DEVNULL)
    assert " dxv " in enc and "libx264" in enc and "libmp3lame" in enc


def models():
    import torch
    from huggingface_hub import try_to_load_from_cache as cached
    from demucs.pretrained import get_model
    need = [("facebook/mms-1b-all", f) for f in ("config.json", "vocab.json", "model.safetensors", "adapter.uzb-script_latin.safetensors", "adapter.rus.safetensors")]
    need += [("alibiserikbay/k5-kazakh-russian-stt", f) for f in ("config.json", "model.safetensors", "modeling_gigaam.py")]
    miss = [f"{r}/{f}" for r, f in need if not isinstance(cached(r, f), str)]
    if not (pathlib.Path(torch.hub.get_dir()) / "checkpoints/model.pt").exists():
        miss.append("MMS_FA model.pt")
    assert not miss, "нет " + ", ".join(miss)
    get_model("htdemucs")


def exists(p):
    assert pathlib.Path(p).exists(), f"нет {p}"


def frames(name):
    n = len(list((c.K / "public" / name).glob("i_*.png")))
    assert n >= 90, f"кадров {n} из 90"


CHECKS = [("Python 3.11 (.venv)", lambda: exists(c.VENV_PY)), ("Python-пакеты", packages),
          ("Node.js (.tools)", lambda: c.output(["node", "-v"])), ("ffmpeg с H.264, MP3 и DXV3", ffmpeg),
          ("ffprobe", lambda: c.output(["ffprobe", "-version"])), ("Remotion", lambda: exists(c.REMOTION_CLI)),
          ("браузер для рендера", lambda: exists(c.BROWSER_TXT.read_text(encoding="utf-8"))),
          ("шрифт YS Music Headline (архив бренда)", lambda: exists(c.FONT))]
CHECKS += [(f"интро {d} (90 кадров)", lambda d=d: frames(d)) for d in ("intro", "intro_wide", "intro_hd", "intro_ru", "intro_wide_ru", "intro_hd_ru")]
CHECKS += [("модели (MMS uz/ru, K5 kk, HTDemucs, MMS_FA)", models)]


def main():
    bad = 0
    for name, check in CHECKS:
        try:
            check(); print("✓", name)
        except Exception as e:
            bad += 1; print("✗", name, "—", str(e)[:300] or type(e).__name__)
    try:
        import torch
        print("отделение голоса считает:", "видеокарта Apple" if torch.backends.mps.is_available() else "видеокарта NVIDIA" if torch.cuda.is_available() else "процессор (медленнее, но работает)")
    except ImportError:
        pass
    print(f"\nв порядке: {len(CHECKS) - bad}, проблем: {bad}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
