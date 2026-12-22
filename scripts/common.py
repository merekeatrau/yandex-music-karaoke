"""Общее для всех скриптов: пути, окружение и запуск программ. Одинаково работает на Windows, macOS и Linux.

Только стандартная библиотека: setup.py запускает это до установки пакетов.
Программы проекта лежат в .tools/ (Node.js, ffmpeg, Python) и .venv/ — системные не нужны и не мешают.
"""
import hashlib, os, pathlib, platform, re, subprocess, sys

REPO = pathlib.Path(__file__).resolve().parents[1]
K = REPO / "karaoke"
TOOLS = REPO / ".tools"
BIN = TOOLS / "bin"
WIN = os.name == "nt"
MAC = sys.platform == "darwin"
EXE = ".exe" if WIN else ""
VENV_PY = REPO / (".venv/Scripts/python.exe" if WIN else ".venv/bin/python")
NODE_BIN = TOOLS / "node" if WIN else TOOLS / "node/bin"
NPM_CLI = TOOLS / ("node/node_modules/npm/bin/npm-cli.js" if WIN else "node/lib/node_modules/npm/bin/npm-cli.js")
REMOTION_CLI = K / "node_modules/@remotion/cli/remotion-cli.js"
FONT = K / "public/fonts/ys-music-headline-black.woff2"
COUNTRY_TXT = TOOLS / "country.txt"          # kz | uz | all — записывает установка
BROWSER_TXT = TOOLS / "browser.txt"          # путь к headless Chrome; читает karaoke/remotion.config.ts

# в консоли Windows по умолчанию не UTF-8 — кириллица и ✓ иначе роняют print
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)


def country():
    return COUNTRY_TXT.read_text(encoding="utf-8").strip() if COUNTRY_TXT.exists() else "all"


def compositor():
    """Папка Remotion с ffprobe под текущую систему."""
    found = sorted((K / "node_modules/@remotion").glob("compositor-*"))
    return found[0] if found else None


def env():
    e = dict(os.environ)
    dirs = [str(BIN), str(NODE_BIN)]
    if WIN and compositor():
        dirs.append(str(compositor()))       # ffprobe.exe: его библиотеки лежат рядом с ним
    e["PATH"] = os.pathsep.join(dirs + [e.get("PATH", "")])
    e.update(PYTHONUTF8="1", UV_PYTHON_INSTALL_DIR=str(TOOLS / "python"), UV_PYTHON_PREFERENCE="only-managed",
             HF_HUB_DISABLE_SYMLINKS_WARNING="1")
    return e


def program(name):
    """Полный путь к программе проекта (Windows ищет программы не в том PATH, который мы передаём)."""
    dirs = [BIN, NODE_BIN] + ([compositor()] if WIN and compositor() else [])
    for d in dirs:
        if (d / (name + EXE)).exists():
            return str(d / (name + EXE))
    return name


def run(cmd, **kw):
    cmd = [str(c) for c in cmd]
    cmd[0] = program(cmd[0]) if cmd[0] in ("ffmpeg", "ffprobe", "node", "uv") else cmd[0]
    kw.setdefault("check", True)
    kw.setdefault("env", env())
    sys.stdout.flush()
    return subprocess.run(cmd, **kw)


def output(cmd, **kw):
    return run(cmd, stdout=subprocess.PIPE, encoding="utf-8", errors="replace", **kw).stdout.strip()


def ffmpeg(*args):
    run(["ffmpeg", "-v", "error", "-y", *args])


def duration(path):
    return float(output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]))


def python(*args, **kw):
    """Скрипт проекта в .venv."""
    return run([VENV_PY, *args], cwd=K, **kw)


def remotion(*args):
    """Первый запуск браузера на медленном компьютере (антивирус, холодный диск) может не уложиться в 25 с — пробуем ещё раз."""
    try:
        run(["node", REMOTION_CLI, *args], cwd=K)
    except subprocess.CalledProcessError:
        print("   не получилось с первого раза, повторяю…")
        run(["node", REMOTION_CLI, *args], cwd=K)


def download(url, dest, sha=None):
    """curl есть в macOS, Linux и Windows 10+; с повторами и проверкой sha256."""
    curl = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "curl.exe") if WIN else "curl"
    subprocess.run([curl, "-fL", "--retry", "5", "--retry-delay", "2", "-sS", "-o", pathlib.Path(dest).name, url],
                   cwd=pathlib.Path(dest).parent, check=True)   # имя без пути: curl в Windows не дружит с кириллицей
    if sha:
        h = hashlib.sha256()
        with open(dest, "rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                h.update(block)
        if h.hexdigest() != sha:
            os.remove(dest)
            sys.exit(f"контрольная сумма не совпала: {url}")


def out_dir(value, song_id):
    """Папка для готовых видео. На Windows в именах папок нельзя : ? * " < > |"""
    p = pathlib.Path(value).expanduser() if value else pathlib.Path.home() / "Downloads" / song_id
    if WIN:
        p = p.with_name(re.sub(r'[<>:"|?*]', "", p.name).rstrip(" ."))
    p.mkdir(parents=True, exist_ok=True)
    return p.resolve()


def machine():
    m = platform.machine().lower()
    return "arm64" if m in ("arm64", "aarch64") else "x64"


def main(fn):
    """Запуск с короткой понятной ошибкой вместо длинной трассировки."""
    try:
        fn()
    except subprocess.CalledProcessError as e:
        sys.exit(f"ОШИБКА (код {e.returncode}): {' '.join(map(str, e.cmd))[:600]}")
