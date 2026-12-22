"""Минимальная часть общего ядра speech_core, нужная караоке: транслитерация и имена моделей.

Полная версия (распознавание речи для видеоайди, Whisper и т.д.) сюда намеренно не входит.
"""
import os, re

os.environ.setdefault("HF_HUB_OFFLINE", "1")   # модели скачивает установка; при работе сеть не нужна

K5 = "alibiserikbay/k5-kazakh-russian-stt"      # казахский + русский (GigaAM CTC)

# Кириллица (русская + казахская) -> латиница, для многоязычной модели MMS_FA
TR = dict(zip("абвгдежзийклмнопрстуфхцчшщъыьэюяәғқңөұүһі",
    ["a","b","v","g","d","e","zh","z","i","y","k","l","m","n","o","p","r","s","t","u","f","kh","ts","ch","sh","shch","","y","","e","yu","ya",
     "a","g","k","ng","o","u","u","h","i"]))
TR.update({"ё": "yo", "ў": "o'", "ҳ": "h"})


def latin(w):
    return "".join(TR.get(c, c) for c in w.lower())


# Узбекская кириллица -> официальная узбекская латиница (oʻ, gʻ — с ʻ, как в словаре модели MMS uzb)
_UZ = {"а": "a", "б": "b", "в": "v", "г": "g", "ғ": "gʻ", "д": "d", "ё": "yo", "ж": "j", "з": "z", "и": "i",
       "й": "y", "к": "k", "қ": "q", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r", "с": "s",
       "т": "t", "у": "u", "ў": "oʻ", "ф": "f", "х": "x", "ҳ": "h", "ц": "s", "ч": "ch", "ш": "sh", "ъ": "ʼ",
       "ь": "", "э": "e", "ю": "yu", "я": "ya"}
_VOWELS = set("аеёиоуўэюяaeiou")


def uz_cyr_to_latin(text):
    """Узбекский текст кириллицей -> латиница. «е» в начале слова и после гласной/ъ/ь — «ye»."""
    out, prev = [], ""
    for ch in text:
        lo = ch.lower()
        if lo == "е":
            rep = "ye" if (not prev or not prev.isalpha() or prev in _VOWELS or prev in "ъь") else "e"
        else:
            rep = _UZ.get(lo)
        if rep is None:
            out.append(ch)
        else:
            out.append(rep.capitalize() if ch.isupper() and rep else rep)
        prev = lo
    return "".join(out)


def has_uz_cyrillic(text):
    return bool(re.search(r"[а-яёўқғҳ]", text.lower()))
