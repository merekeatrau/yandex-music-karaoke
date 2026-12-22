"""Одна команда: трек + текст (+ минус) -> караоке-видео.

  <python проекта> scripts/make_karaoke.py <id> <трек> <текст .txt/.docx> [--minus файл] [--layout hd] [--logo en] [--out папка]

Результат в папке --out (по умолчанию Загрузки/<id>): karaoke_<id>_full.mp4 (с песней), karaoke_<id>_full_no_audio.mp4,
karaoke_<id>_instrumental.mp4 (если дан минус).
"""
import argparse, json, pathlib, re, shutil, sys
import common as c
import download_models as dm


def detect_lang(text):
    t = text.lower()
    count = lambda chars: len(re.findall(f"[{chars}]", t))
    if count("а-яёәғқңөұүһіў") > count("a-z"):
        kk, uz = count("әңөұүһі"), count("ў")
        return "kk" if kk > uz and kk >= 3 else "uz" if uz >= 2 else "ru"
    return "uz"                                            # латиница в этих проектах — узбекский


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("id", help="латиницей, a-z 0-9 _ : имя рабочей папки и файлов")
    p.add_argument("track", help="mp3/wav/m4a с голосом")
    p.add_argument("lyrics", help="точный текст, .txt или .docx")
    p.add_argument("--minus", help="инструментал; если есть — будет третья версия")
    p.add_argument("--lang", default="auto", choices=["auto", "uz", "ru", "kk"])
    p.add_argument("--layout", default="hd", choices=["hd", "wide", "classic"], help="16:9 1920×1080 | 2:1 3840×1920 | 4:3 1000×750")
    p.add_argument("--logo", default="ru" if c.country() == "kz" else "en", choices=["en", "ru"],
                   help="en — Yandex ✷ Music (Узбекистан), ru — Яндекс ✷ Музыка (Казахстан); по умолчанию — по стране установки")
    p.add_argument("--out", help="куда положить видео")
    p.add_argument("--render-only", action="store_true", help="не пересчитывать тайминги (после ручной правки timing.json)")
    a = p.parse_args()
    if not re.fullmatch(r"[a-z0-9_]+", a.id):
        sys.exit("id должен быть латиницей в нижнем регистре: a-z 0-9 _")
    track, lyrics = (pathlib.Path(x).expanduser().resolve() for x in (a.track, a.lyrics))
    minus = pathlib.Path(a.minus).expanduser().resolve() if a.minus else None
    for f in filter(None, (track, None if a.render_only else lyrics, minus)):
        if not f.exists():
            sys.exit(f"нет файла: {f}")

    song = c.K / "songs" / a.id
    mp3 = c.K / f"public/audio/{a.id}.mp3"
    wav = c.K / f"work/{a.id}.wav"
    stems = c.K / f"work/sep/htdemucs/{a.id}"
    for d in (song, mp3.parent, wav.parent):
        d.mkdir(parents=True, exist_ok=True)
    timing, props_file = song / "timing.json", song / "props.json"

    if not a.render_only:
        print("1/5 текст")
        txt = song / "lyrics.txt"
        if lyrics.suffix.lower() == ".docx":
            c.python("tools/lyrics_from_docx.py", lyrics, txt)
        elif lyrics != txt.resolve():
            shutil.copyfile(lyrics, txt)
        raw = txt.read_bytes()                             # Блокнот Windows: UTF-8 с BOM, UTF-16 или cp1251
        for enc in ("utf-16",) if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "cp1251"):
            try:
                text = raw.decode(enc)
                break
            except UnicodeDecodeError:
                pass
        else:
            sys.exit("не понял кодировку текста — сохраните его в UTF-8")
        txt.write_bytes(text.replace("\r\n", "\n").encode("utf-8"))
        lang = detect_lang(text) if a.lang == "auto" else a.lang
        print("   язык:", dm.LANG_NAME[lang], "| логотип:", a.logo)
        c.python(c.REPO / "scripts/download_models.py", "--lang", lang)   # докачает, если этого языка ещё нет

        print("2/5 аудио")
        c.ffmpeg("-i", track, "-map", "0:a", "-c:a", "pcm_s16le", wav)
        c.ffmpeg("-i", track, "-map", "0:a", "-b:a", "320k", mp3)

        print("3/5 отделение голоса (Demucs)")
        if not (stems / "vocals.wav").exists():
            c.python("tools/separate.py", wav, "work/sep")

        print("4/5 тайминги (голосование моделей)")
        c.python("tools/timing.py", stems / "vocals.wav", txt, timing, "--lang", lang)
    else:
        print("беру готовые тайминги", timing)
        if not timing.exists():
            sys.exit(f"нет {timing}")
        if not mp3.exists():
            c.ffmpeg("-i", track, "-map", "0:a", "-b:a", "320k", mp3)

    lines = json.loads(timing.read_text(encoding="utf-8"))["lines"]
    props_file.write_text(json.dumps({
        "audio": f"audio/{a.id}.mp3", "durationSec": c.duration(mp3), "layout": a.layout, "logo": a.logo,
        "lines": [{k: l[k] for k in ("text", "start", "end")} for l in lines]}, ensure_ascii=False), encoding="utf-8")
    bad = [f'строка {n}: «{l["text"]}» ({l["start"]:.1f} с)' for n, l in enumerate(lines, 1) if l.get("check")]
    print("строк:", len(lines), "| проверить на слух:", len(bad), *(f"\n    {b}" for b in bad))
    print("   кегль и переносы строк")
    c.python("tools/break_lines.py", props_file, a.layout)

    print("5/5 рендер")
    out = c.out_dir(a.out, a.id)
    full, silent = out / f"karaoke_{a.id}_full.mp4", out / f"karaoke_{a.id}_full_no_audio.mp4"
    c.remotion("render", "src/index.ts", "Karaoke", full, f"--props={props_file}", "--codec=h264", "--crf=18", "--log=error")
    c.ffmpeg("-i", full, "-c:v", "copy", "-an", silent)
    if minus:
        print("+ минус: выравнивание по оригиналу")
        c.python("tools/add_instrumental.py", stems / "no_vocals.wav", minus, silent, out / f"karaoke_{a.id}_instrumental.mp4")
    print("готово:", out)
    for f in sorted(out.glob(f"karaoke_{a.id}_*.mp4")):
        print("  ", f.name)


if __name__ == "__main__":
    c.main(main)
