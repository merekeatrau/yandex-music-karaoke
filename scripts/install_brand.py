"""Ставит закрытый архив бренда (шрифт YS Music Headline и интро с логотипом, латиница и кириллица) в проект.

usage: python install_brand.py <архив.zip | ссылка на Яндекс Диск | прямая https-ссылка на zip>

Архив не лежит в открытом репозитории: шрифт YS Music Headline и логотип — корпоративные.
Ссылку на архив выдаёт ответственный за проект.
"""
import io, json, pathlib, sys, urllib.parse, urllib.request, zipfile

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
    print("скачиваю архив бренда…", flush=True)
    return urllib.request.urlopen(url).read()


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
