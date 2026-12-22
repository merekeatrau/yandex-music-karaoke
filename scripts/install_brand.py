"""Ставит закрытый архив бренда (шрифт YS Music Headline и интро с логотипом, латиница и кириллица) в проект.

usage: python install_brand.py <архив.zip | папка | ссылка на Яндекс Диск (файл или папка) | ссылка на файл в Google Диске | https-ссылка на zip>

Архив не лежит в открытом репозитории: шрифт YS Music Headline и логотип — корпоративные.
Ссылку на архив выдаёт ответственный за проект. Вложенность папок внутри архива не важна: корень ищется по шрифту.
"""
import json, pathlib, re, shutil, sys, tempfile, urllib.parse, zipfile
import common as c

PUBLIC = c.K / "public"
FONT = "fonts/ys-music-headline-black.woff2"
INTROS = ["intro", "intro_wide",          # Yandex ✷ Music
          "intro_ru", "intro_wide_ru"]    # Яндекс ✷ Музыка


def direct_url(src, tmp):
    if "disk.yandex" in src or "yadi.sk" in src:           # публичная ссылка Яндекс Диска -> прямая (папку Диск отдаёт как zip)
        info = tmp / "link.json"
        c.download("https://cloud-api.yandex.net/v1/disk/public/resources/download?public_key="
                   + urllib.parse.quote(src, safe=""), info)
        return json.loads(info.read_text(encoding="utf-8"))["href"]
    if "drive.google.com/drive/folders" in src:
        sys.exit("Это ссылка на папку Google Диска. Откройте папку и дайте ссылку на сам файл .zip "
                 "(⋮ → Поделиться → Копировать ссылку) или скачайте его и дайте путь к файлу.")
    if "drive.google.com" in src or "drive.usercontent.google.com" in src:
        m = re.search(r"/d/([\w-]+)", src) or re.search(r"[?&]id=([\w-]+)", src)
        if not m:
            sys.exit("не понял ссылку Google Диска: " + src)
        return f"https://drive.usercontent.google.com/download?id={m.group(1)}&export=download&confirm=t"
    return src


def unpack(src, tmp):
    p = pathlib.Path(src).expanduser()
    if p.is_dir():
        return p
    if not p.exists():
        if not src.startswith("http"):
            sys.exit(f"нет такого файла или папки: {src}")
        p = tmp / "brand.zip"
        url = direct_url(src, tmp)
        print("скачиваю архив бренда (~260 МБ)…")
        c.download(url, p)
    if not zipfile.is_zipfile(p):                          # вместо архива пришла страница входа
        sys.exit("По ссылке скачался не архив: похоже, доступ к файлу ограничен. "
                 "Скачайте архив в браузере (под своим аккаунтом) и дайте путь к файлу .zip.")
    out = tmp / "x"
    zipfile.ZipFile(p).extractall(out)
    return out


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    with tempfile.TemporaryDirectory() as t:
        root = unpack(sys.argv[1], pathlib.Path(t))
        font = next((f for f in root.rglob(pathlib.Path(FONT).name) if "__MACOSX" not in f.parts), None)
        if not font:
            sys.exit("в архиве нет шрифта " + FONT)
        base = font.parents[1]
        miss = [i for i in INTROS if len(list((base / i).glob("i_*.png"))) < 90]
        if miss:
            sys.exit("в архиве не хватает кадров интро: " + ", ".join(miss))
        (PUBLIC / "fonts").mkdir(parents=True, exist_ok=True)
        shutil.copy2(font, PUBLIC / FONT)
        for i in INTROS:                                   # берём только известные ассеты, ничего лишнего
            (PUBLIC / i).mkdir(exist_ok=True)
            for f in (base / i).glob("i_*.png"):
                shutil.copy2(f, PUBLIC / i / f.name)
        if (base / "logo.svg").exists():
            shutil.copy2(base / "logo.svg", PUBLIC / "logo.svg")
    print("архив бренда установлен")


if __name__ == "__main__":
    c.main(main)
