"""Ставит закрытый архив бренда (шрифт YS Music Headline и интро с логотипом, латиница и кириллица) в проект.

usage: python install_brand.py <архив.zip | ссылка на файл в Google Диске | ссылка на Яндекс Диск | прямая https-ссылка на zip>

Архив не лежит в открытом репозитории: шрифт YS Music Headline и логотип — корпоративные.
Ссылку на архив выдаёт ответственный за проект.
"""
import io, json, pathlib, re, sys, urllib.parse, urllib.request, zipfile

REPO = pathlib.Path(__file__).resolve().parents[1]
NEED = ["karaoke/public/fonts/ys-music-headline-black.woff2",
        "karaoke/public/intro/i_089.png", "karaoke/public/intro_wide/i_089.png",          # Yandex ✷ Music
        "karaoke/public/intro_ru/i_089.png", "karaoke/public/intro_wide_ru/i_089.png"]    # Яндекс ✷ Музыка


def fetch(src):
    p = pathlib.Path(src).expanduser()
    if p.exists():
        return p.read_bytes()
    url = src
    if "disk.yandex" in src or "yadi.sk" in src:           # публичная ссылка Яндекс Диска -> прямая ссылка
        api = "https://cloud-api.yandex.net/v1/disk/public/resources/download?public_key=" + urllib.parse.quote(src, safe="")
        url = json.load(urllib.request.urlopen(api))["href"]
    elif "drive.google.com/drive/folders" in src:
        sys.exit("Это ссылка на папку Google Диска. Откройте папку и дайте ссылку на сам файл .zip "
                 "(⋮ → Поделиться → Копировать ссылку) или скачайте его и дайте путь к файлу.")
    elif "drive.google.com" in src or "drive.usercontent.google.com" in src:   # ссылка на файл Google Диска -> прямое скачивание
        m = re.search(r"/d/([\w-]+)", src) or re.search(r"[?&]id=([\w-]+)", src)
        if not m:
            sys.exit("не понял ссылку Google Диска: " + src)
        url = f"https://drive.usercontent.google.com/download?id={m.group(1)}&export=download&confirm=t"
    print("скачиваю архив бренда…", flush=True)
    data = urllib.request.urlopen(url).read()
    if not data.startswith(b"PK"):                         # вместо архива пришла страница входа
        sys.exit("По ссылке скачался не архив: похоже, доступ к файлу ограничен. "
                 "Скачайте архив в браузере (под своим аккаунтом) и дайте путь к файлу .zip.")
    return data


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    data = fetch(sys.argv[1])
    z = zipfile.ZipFile(io.BytesIO(data))
    names = [n for n in z.namelist() if not n.startswith("__MACOSX") and not n.endswith(".DS_Store")]
    prefix = ""                                            # архив мог быть упакован вместе с верхней папкой
    if not any(n.startswith("karaoke/") for n in names):
        top = {n.split("/")[0] for n in names}
        if len(top) == 1:
            prefix = top.pop() + "/"
    for n in names:
        if n.endswith("/") or not n.startswith(prefix):
            continue
        rel = n[len(prefix):]
        if not rel.startswith("karaoke/public/") or ".." in rel:
            continue                                       # ставим только ассеты, ничего лишнего
        out = REPO / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(z.read(n))
    miss = [m for m in NEED if not (REPO / m).exists()]
    if miss:
        sys.exit("в архиве не хватает: " + ", ".join(miss))
    print("архив бренда установлен")


if __name__ == "__main__":
    main()
