"""Обновление кода проекта до последней версии с GitHub. git не нужен: скачивается архив ветки main.

Заменяется только код и инструкции; программы, модели, архив бренда и песни остаются. Потом запускается установка —
она доставит новое, если нужно."""
import os, pathlib, shutil, sys, tempfile, zipfile
import common as c

URL = os.environ.get("UPDATE_URL", "https://github.com/merekeatrau/yandex-music-karaoke/archive/refs/heads/main.zip")
KEEP = (".tools", ".venv", "inbox", "karaoke/node_modules", "karaoke/songs", "karaoke/work", "karaoke/out",
        "karaoke/public/audio", "karaoke/public/fonts", "karaoke/public/intro", "karaoke/public/logo.svg")


def main():
    if (c.REPO / ".git").exists():
        sys.exit("это git-копия — обновите её через git pull, затем запустите установку")
    with tempfile.TemporaryDirectory() as t:
        t = pathlib.Path(t)
        c.download(URL, t / "main.zip")
        zipfile.ZipFile(t / "main.zip").extractall(t / "x")
        src = next((t / "x").iterdir())
        for f in src.rglob("*"):
            rel = f.relative_to(src)
            if f.is_file() and not rel.as_posix().startswith(KEEP):
                (c.REPO / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(f, c.REPO / rel)
    print("код обновлён, проверяю установку…")
    c.run([sys.executable, c.REPO / "scripts/setup.py"])


if __name__ == "__main__":
    c.main(main)
