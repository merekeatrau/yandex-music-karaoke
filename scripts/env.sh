# Подключается всеми скриптами: программы проекта лежат в .tools/ (uv, Node.js, ffmpeg, ffprobe) и идут первыми в PATH,
# поэтому системные Homebrew/git не нужны и не мешают. Ставит их setup.sh.
REPO=${${(%):-%x}:A:h:h}
TOOLS="$REPO/.tools"
export PATH="$TOOLS/bin:$TOOLS/node/bin:$PATH"
export UV_PYTHON_INSTALL_DIR="$TOOLS/python"
