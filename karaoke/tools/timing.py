"""Тайминги строк караоке. Логика — в ../../speechcore/lyrics.py.

usage: python timing.py vocals.wav lyrics.txt out.json [--lang uz|ru|kk]
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from speechcore.lyrics import main

if __name__ == "__main__":
    main()
