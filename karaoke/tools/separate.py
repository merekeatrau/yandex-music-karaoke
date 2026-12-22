"""Отделение голоса Demucs (htdemucs, два стема: vocals / no_vocals) — воспроизводимо.

Demucs по умолчанию сдвигает звук на случайную величину (shift trick), из-за этого каждый прогон даёт
чуть другой вокал, и тайминги спорных строк «гуляют». Фиксируем зерно случайности — результат одинаковый.

usage: python separate.py <track.wav> <out_dir>
"""
import random, sys, types
import numpy as np, torch

random.seed(0); np.random.seed(0); torch.manual_seed(0)
try:
    import sphn                                    # на Mac с Intel его нет (overrides.txt)
except ImportError:
    def _no_sphn(*_):
        raise RuntimeError("sphn не установлен")   # demucs сам перейдёт на ffmpeg
    sys.modules["sphn"] = types.SimpleNamespace(read=_no_sphn)
from demucs.separate import main

# видеокарта Apple, NVIDIA или процессор — что есть
device = "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"
main(["--two-stems=vocals", "-n", "htdemucs", "-d", device, "-o", sys.argv[2], sys.argv[1]])
