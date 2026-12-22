#!/bin/zsh
# Установка всего, что нужно караоке-конструктору, одной командой. Повторный запуск безопасен (докачивает/чинит).
#   zsh setup.sh <архив бренда: путь к .zip или ссылка на Google Диск / Яндекс Диск>
# Архив бренда (шрифт и интро с логотипом) нужен один раз; в открытом репозитории его нет.
# Требования: Mac на Apple Silicon (M1–M4), ~15 ГБ свободного места, интернет.
# Не нужны: git, Homebrew, Xcode, пароль администратора. Всё ставится в папку проекта (.tools/, .venv/, node_modules/)
# и в кэш моделей в домашней папке; версии программ зафиксированы ниже и проверяются по контрольным суммам.
set -e
REPO=${0:A:h}; cd "$REPO"
source scripts/env.sh
BRAND=${1:-$BRAND_PACK}
if [[ ! -s karaoke/public/fonts/ys-music-headline-black.woff2 && -z "$BRAND" ]]; then
  echo "Нужен архив бренда (шрифт и интро с логотипом). Запустите: zsh setup.sh <путь к архиву .zip или ссылка на Google Диск / Яндекс Диск>"
  echo "Ссылку выдаёт ответственный за проект."
  exit 2
fi
step(){ print -P "\n%F{yellow}== $1%f"; }

UV_VER=0.11.28;   UV_SHA=33540eb7c883ab857eff79bd5ac2aa31fe27b595abecb4a9c003a2c998447232
NODE_VER=v26.15.1; NODE_SHA=61736b6519adcc3142aba5a7cffe0763cd750f96b58a27ea4c95f109d9fe6515

# скачать с повторами и проверить sha256
fetch(){ curl -fL --retry 5 --retry-all-errors -o "$3" "$1"; echo "$2  $3" | shasum -a 256 -c - >/dev/null || { echo "контрольная сумма не совпала: $1"; rm -f "$3"; exit 1; }; }

step "0. Проверка системы"
[[ "$(uname -s)" == "Darwin" ]] || { echo "Нужен macOS"; exit 1; }
[[ "$(uname -m)" == "arm64" ]] || { echo "Нужен Mac на Apple Silicon (M1–M4): на Intel-Mac нужные версии PyTorch не ставятся"; exit 1; }
FREE_GB=$(df -g "$HOME" | awk 'NR==2{print $4}')
(( FREE_GB >= 15 )) || echo "ВНИМАНИЕ: свободно ${FREE_GB} ГБ, нужно ~15 ГБ"

step "1. Программы в .tools/: uv $UV_VER, Node.js $NODE_VER"
mkdir -p "$TOOLS/bin"
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
if [[ "$("$TOOLS/bin/uv" --version 2>/dev/null)" != "uv $UV_VER"* ]]; then
  fetch "https://github.com/astral-sh/uv/releases/download/$UV_VER/uv-aarch64-apple-darwin.tar.gz" $UV_SHA "$TMP/uv.tgz"
  tar -xzf "$TMP/uv.tgz" -C "$TMP"
  mv -f "$TMP"/uv-aarch64-apple-darwin/{uv,uvx} "$TOOLS/bin/"
fi
uv --version
if [[ "$("$TOOLS/node/bin/node" -v 2>/dev/null)" != "$NODE_VER" ]]; then
  fetch "https://nodejs.org/dist/$NODE_VER/node-$NODE_VER-darwin-arm64.tar.gz" $NODE_SHA "$TMP/node.tgz"
  tar -xzf "$TMP/node.tgz" -C "$TMP"
  rm -rf "$TOOLS/node"; mv "$TMP/node-$NODE_VER-darwin-arm64" "$TOOLS/node"
fi
echo "node $(node -v)"

step "2. Python 3.11 и пакеты (.venv, ~1 ГБ)"
uv python install 3.11
[[ -x .venv/bin/python ]] || uv venv .venv --python 3.11
uv pip install --python .venv/bin/python -r requirements.txt
# ffmpeg 9 из пакета imageio-ffmpeg (в нём есть DXV3 для Resolume)
ln -sf "$(.venv/bin/python -c 'import imageio_ffmpeg as i; print(i.get_ffmpeg_exe())')" "$TOOLS/bin/ffmpeg"
ffmpeg -hide_banner -encoders 2>/dev/null | grep -q " dxv " || { echo "ffmpeg без DXV — переустановите: rm -rf .venv && zsh setup.sh"; exit 1; }

step "3. Remotion (karaoke/node_modules, ~1 ГБ)"
cd karaoke
npm ci --no-audit --no-fund
# ffprobe (длительность треков) — из Remotion; его библиотеки лежат рядом с ним, поэтому обёртка, а не ссылка
rm -f "$TOOLS/bin/ffprobe"
cat > "$TOOLS/bin/ffprobe" <<'SH'
#!/bin/sh
D="$(cd "$(dirname "$0")/../../karaoke/node_modules/@remotion/compositor-darwin-arm64" && pwd)"
DYLD_LIBRARY_PATH="$D" exec "$D/ffprobe" "$@"
SH
chmod +x "$TOOLS/bin/ffprobe"
ffprobe -version >/dev/null
# headless Chrome падает, если в пути есть кириллица — держим копию в ASCII-пути ~/remotion-browser
BROWSER=~/remotion-browser/chrome-headless-shell-mac-arm64/chrome-headless-shell
if [[ ! -x "$BROWSER" ]]; then
  npx remotion browser ensure
  setopt local_options null_glob
  SRC=(node_modules/.remotion/chrome-headless-shell/*/chrome-headless-shell-*(N/))
  (( ${#SRC} )) || { echo "не нашёл chrome-headless-shell после npx remotion browser ensure"; exit 1; }
  mkdir -p ~/remotion-browser && rsync -a --delete "${SRC[1]}/" ~/remotion-browser/chrome-headless-shell-mac-arm64/
fi
"$BROWSER" --version
cd "$REPO"

step "4. Архив бренда: шрифт и интро (латиница и кириллица)"
if [[ -n "$BRAND" ]]; then
  .venv/bin/python scripts/install_brand.py "$BRAND"
else
  echo "уже установлен"
fi

step "5. Интро для 16:9 (из 4K-интро, 90 кадров; латиница и кириллица)"
for sfx in "" _ru; do
  if [[ $(ls karaoke/public/intro_hd$sfx 2>/dev/null | wc -l) -lt 90 ]]; then
    mkdir -p karaoke/public/intro_hd$sfx
    for f in karaoke/public/intro_wide$sfx/i_*.png; do
      ffmpeg -v error -y -i "$f" -vf "scale=2160:1080:flags=lanczos,crop=1920:1080:120:0" -pix_fmt rgba "karaoke/public/intro_hd$sfx/${f:t}"
    done
  fi
done

step "6. Модели (~7,5 ГБ, один раз; 10–30 минут в зависимости от интернета)"
.venv/bin/python scripts/download_models.py

step "7. Проверка"
zsh scripts/doctor.sh
echo "\nУстановка завершена. Полная проверка (модели + кадры всех форматов): zsh scripts/selftest.sh"
