"""Проверка установки (~1 минута): все модели грузятся без интернета и каждый формат рисуется с обоими логотипами.
Песня не нужна. Картинки — в папке karaoke/work/selftest."""
import json, logging, sys, warnings
import common as c

LINES = ["Первая строка песни", "Вторая строка, она немного длиннее первой", "Ikkinchi qator, oʻzbekcha", "Қазақша жол, көп-көп"]


def main():
    warnings.filterwarnings("ignore"); logging.disable(logging.WARNING)
    sys.path.insert(0, str(c.REPO))
    print("1/2 модели")
    from transformers.utils import logging as tl; tl.set_verbosity_error()
    from speechcore.lyrics import k5_model, mms_fa_model, mms_lang_model, uzb_model
    from demucs.pretrained import get_model
    for name, make in [("MMS_FA (все языки)", mms_fa_model), ("MMS uzb", uzb_model), ("MMS rus", lambda: mms_lang_model("rus", "'")),
                       ("K5 (kk)", k5_model), ("HTDemucs", lambda: get_model("htdemucs"))]:
        make(); print("   ✓", name)
    print("2/2 кадры: 3 формата × 2 логотипа")
    out = c.K / "work/selftest"
    out.mkdir(parents=True, exist_ok=True)
    for layout in ("classic", "wide", "hd"):
        for logo in ("en", "ru"):
            props = out / f"props_{layout}_{logo}.json"
            props.write_text(json.dumps({"audio": "", "durationSec": 30, "layout": layout, "logo": logo, "lines": [
                {"text": t, "start": 5 + i * 4, "end": 8.5 + i * 4} for i, t in enumerate(LINES)]}, ensure_ascii=False), encoding="utf-8")
            c.python("tools/break_lines.py", props, layout, stdout=-3)
            c.remotion("still", "src/index.ts", "Karaoke", out / f"{layout}_{logo}.png", f"--props={props}", "--frame=270", "--log=error")
            print(f"   ✓ {layout} / {logo}")
    print("ВСЁ В ПОРЯДКЕ. Картинки:", out)


if __name__ == "__main__":
    c.main(main)
