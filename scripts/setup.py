"""Установка всего, что нужно караоке-конструктору. Запускать через setup.sh (Mac, Linux) или setup.ps1 (Windows):
они ставят uv и Python, дальше всё делает этот файл. Повторный запуск безопасен (докачивает/чинит).

Не нужны: git, Homebrew, Xcode, права администратора. Всё ставится в папку проекта (.tools/, .venv/, node_modules/)
и в кэш моделей в домашней папке; версии зафиксированы и проверяются по контрольным суммам.
"""
import argparse, os, pathlib, shutil, subprocess, sys, tarfile, tempfile, zipfile
import common as c

NODE_VER = "v26.15.1"
NODE = {  # система-процессор: (файл, sha256). На Windows ARM работает версия x64.
    "darwin-arm64": ("tar.gz", "61736b6519adcc3142aba5a7cffe0763cd750f96b58a27ea4c95f109d9fe6515"),
    "darwin-x64": ("tar.gz", "e03baed9ebdf74d98987bff133984d3546458ace517fe6669c6e995ff0c61a32"),
    "linux-x64": ("tar.gz", "1866b4e5a0116e006cdffd40c32980429760613406df18fa5e8900efd0a662cd"),
    "win-x64": ("zip", "d2547f11d5f9b9d227c73ae32ce7c47ea9acfdf1fe77421268909c5e0c37de1e"),
}


def step(text):
    print(f"\n== {text}")


def install_node():
    node = c.NODE_BIN / ("node" + c.EXE)
    if node.exists() and c.output([node, "-v"], check=False) == NODE_VER:
        return
    key = "win-x64" if c.WIN else f"{'darwin' if c.MAC else 'linux'}-{c.machine()}"
    ext, sha = NODE[key]
    name = f"node-{NODE_VER}-{key}"
    with tempfile.TemporaryDirectory(dir=c.TOOLS) as tmp:
        arc = pathlib.Path(tmp) / f"node.{ext}"
        c.download(f"https://nodejs.org/dist/{NODE_VER}/{name}.{ext}", arc, sha)
        if ext == "zip":
            zipfile.ZipFile(arc).extractall(tmp)
        else:
            tarfile.open(arc).extractall(tmp)
        shutil.rmtree(c.TOOLS / "node", ignore_errors=True)
        shutil.move(str(pathlib.Path(tmp) / name), str(c.TOOLS / "node"))


def link_ffmpeg():
    src = pathlib.Path(c.output([c.VENV_PY, "-c", "import imageio_ffmpeg as i; print(i.get_ffmpeg_exe())"]))
    dst = c.BIN / ("ffmpeg" + c.EXE)
    if c.WIN:                                    # символьные ссылки на Windows требуют прав — копируем
        if not dst.exists() or dst.stat().st_size != src.stat().st_size:
            shutil.copy2(src, dst)
    else:
        dst.unlink(missing_ok=True)
        dst.symlink_to(src)
    if " dxv " not in c.output(["ffmpeg", "-hide_banner", "-encoders"], stderr=subprocess.DEVNULL):
        sys.exit("ffmpeg без DXV — удалите папку .venv и запустите установку снова")


def link_ffprobe():
    """ffprobe берём из Remotion. Его библиотеки лежат рядом с ним: на Mac и Linux нужна обёртка, на Windows хватает PATH."""
    if not c.WIN:
        var = "DYLD_LIBRARY_PATH" if c.MAC else "LD_LIBRARY_PATH"
        dst = c.BIN / "ffprobe"
        dst.unlink(missing_ok=True)
        dst.write_text(f'#!/bin/sh\nD="$(cd "$(dirname "$0")/../../karaoke/node_modules/@remotion/{c.compositor().name}" && pwd)"\n'
                       f'{var}="$D" exec "$D/ffprobe" "$@"\n', encoding="utf-8")
        dst.chmod(0o755)
    c.output(["ffprobe", "-version"])


def install_browser():
    """Headless Chrome для рендера. Он падает, если в пути к нему есть кириллица, — держим копию в латинском пути."""
    home = pathlib.Path.home()
    if not str(home).isascii():
        home = pathlib.Path(os.environ.get("PUBLIC", r"C:\Users\Public")) if c.WIN else pathlib.Path("/Users/Shared" if c.MAC else "/var/tmp")
    names = ("chrome-headless-shell" + c.EXE, "headless_shell" + c.EXE)
    root = home / "remotion-browser"
    suffix = f"-mac-{c.machine()}" if c.MAC else "-win64" if c.WIN else "-linux"

    def find(where):
        return next((p for n in names for p in sorted(where.rglob(n)) if p.is_file()), None) if where.exists() else None

    target = root / f"chrome-headless-shell{suffix}"
    exe = find(target)
    if not exe:
        c.remotion("browser", "ensure")
        src = find(c.K / "node_modules/.remotion")
        if not src:
            sys.exit("не нашёл chrome-headless-shell после remotion browser ensure")
        shutil.copytree(src.parent, target, dirs_exist_ok=True, symlinks=True)
        exe = find(target)
    c.BROWSER_TXT.write_text(str(exe), encoding="utf-8")
    print("браузер:", exe)


def make_hd_intro():
    for sfx in ("", "_ru"):
        dst = c.K / f"public/intro_hd{sfx}"
        if len(list(dst.glob("i_*.png"))) >= 90:
            continue
        dst.mkdir(parents=True, exist_ok=True)
        c.ffmpeg("-start_number", "0", "-i", c.K / f"public/intro_wide{sfx}/i_%03d.png",
                 "-vf", "scale=2160:1080:flags=lanczos,crop=1920:1080:120:0", "-pix_fmt", "rgba",
                 "-fps_mode", "passthrough", "-start_number", "0", dst / "i_%03d.png")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("brand", nargs="?", default=os.environ.get("BRAND_PACK", ""), help="архив бренда: ссылка, .zip или папка")
    p.add_argument("--country", choices=["kz", "uz", "all"], help="какие языки ставить и какой логотип по умолчанию")
    a = p.parse_args()
    brand, country = a.brand, a.country or c.country()
    if not brand and not c.FONT.exists():
        print("Нужен архив бренда (шрифт и интро с логотипом): ссылка на Яндекс Диск / Google Диск или путь к .zip или папке.\n"
              "Передайте его установке первым параметром. Ссылку выдаёт ответственный за проект.")
        sys.exit(2)

    step("0. Проверка системы")
    free = shutil.disk_usage(pathlib.Path.home()).free / 1e9
    print(f"{sys.platform} {c.machine()}, свободно {free:.0f} ГБ")
    if free < 15:
        print("ВНИМАНИЕ: нужно ~15 ГБ свободного места")

    step(f"1. Node.js {NODE_VER} (.tools/node)")
    c.BIN.mkdir(parents=True, exist_ok=True)
    c.COUNTRY_TXT.write_text(country, encoding="utf-8")
    install_node()
    print("node", c.output(["node", "-v"]))

    step("2. Python-пакеты и ffmpeg (.venv, ~1 ГБ)")
    if not c.VENV_PY.exists():
        c.run(["uv", "venv", c.REPO / ".venv", "--python", sys.executable])
    c.run(["uv", "pip", "install", "--python", c.VENV_PY, "-r", "requirements.txt",
           "--overrides", "overrides.txt"], cwd=c.REPO)       # без полного пути: uv делит --overrides по пробелам
    link_ffmpeg()

    step("3. Remotion и браузер для рендера (karaoke/node_modules, ~1 ГБ)")
    c.run(["node", c.NPM_CLI, "ci", "--no-audit", "--no-fund"], cwd=c.K)
    link_ffprobe()
    install_browser()

    step("4. Архив бренда: шрифт и интро (латиница и кириллица)")
    if brand:
        c.run([c.VENV_PY, c.REPO / "scripts/install_brand.py", brand])
    else:
        print("уже установлен")

    step("5. Интро для 16:9 (из 4K-интро)")
    make_hd_intro()

    size = {"kz": "~4", "uz": "~5", "all": "~7,5"}[country]
    step(f"6. Модели ({size} ГБ, один раз; 10–30 минут в зависимости от интернета)")
    c.run([c.VENV_PY, c.REPO / "scripts/download_models.py", country])

    step("7. Проверка")
    c.run([c.VENV_PY, c.REPO / "scripts/doctor.py"])
    print("\nУстановка завершена. Полная проверка (модели и кадры всех форматов): scripts/selftest.py")


if __name__ == "__main__":
    c.main(main)
