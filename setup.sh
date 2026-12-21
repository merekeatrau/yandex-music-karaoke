#!/bin/zsh
# Установка всего, что нужно караоке-конструктору, одной командой. Повторный запуск безопасен (докачивает/чинит).
#   ./setup.sh <архив бренда: путь к .zip или ссылка на Яндекс Диск>
# Архив бренда (шрифт и интро с логотипом) нужен один раз; в открытом репозитории его нет.
# Требования: Mac на Apple Silicon (M1–M4), macOS 14+, ~15 ГБ свободного места, интернет, Homebrew.
set -e
REPO=${0:A:h}; cd "$REPO"
BRAND=${1:-$BRAND_PACK}
if [[ ! -s karaoke/public/fonts/ys-music-headline-black.woff2 && -z "$BRAND" ]]; then
  echo "Нужен архив бренда (шрифт и интро с логотипом). Запустите: ./setup.sh <путь к архиву .zip или ссылка на Яндекс Диск>"
  echo "Ссылку выдаёт ответственный за проект."
  exit 2
fi
step(){ print -P "\n%F{yellow}== $1%f"; }

step "0. Проверка системы"
[[ "$(uname -s)" == "Darwin" ]] || { echo "Нужен macOS"; exit 1; }
[[ "$(uname -m)" == "arm64" ]] || echo "ВНИМАНИЕ: не Apple Silicon — отделение голоса будет в разы медленнее"
FREE_GB=$(df -g "$HOME" | awk 'NR==2{print $4}')
(( FREE_GB >= 15 )) || echo "ВНИМАНИЕ: свободно ${FREE_GB} ГБ, нужно ~15 ГБ"
if ! command -v brew >/dev/null; then
  echo "Нет Homebrew. Установите его сами в Терминале (попросит пароль от Mac), потом запустите ./setup.sh снова:"
  echo '  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"'
  exit 1
fi

step "1. Программы: ffmpeg (≥ 7.1, нужен для DXV3), Node.js, uv"
for p in ffmpeg node uv; do brew list --formula "$p" >/dev/null 2>&1 || brew install "$p"; done
ffmpeg -hide_banner -encoders 2>/dev/null | grep -q " dxv " || { echo "ffmpeg без кодировщика DXV — обновите: brew upgrade ffmpeg"; exit 1; }

step "2. Python 3.11 и пакеты (.venv, ~1 ГБ)"
uv python install 3.11
[[ -x .venv/bin/python ]] || uv venv .venv --python 3.11
uv pip install --python .venv/bin/python -r requirements.txt

step "3. Remotion (karaoke/node_modules, ~1 ГБ)"
cd karaoke
npm ci --no-audit --no-fund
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
