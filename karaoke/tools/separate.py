"""Отделение голоса Demucs (htdemucs, два стема: vocals / no_vocals) — воспроизводимо.

Demucs по умолчанию сдвигает звук на случайную величину (shift trick), из-за этого каждый прогон даёт
чуть другой вокал, и тайминги спорных строк «гуляют». Фиксируем зерно случайности — результат одинаковый.

usage: python separate.py <track.wav> <out_dir>
"""
import random, sys
import numpy as np, torch

random.seed(0); np.random.seed(0); torch.manual_seed(0)
from demucs.separate import main

main(["--two-stems=vocals", "-n", "htdemucs", "-d", "mps", "-o", sys.argv[2], sys.argv[1]])
