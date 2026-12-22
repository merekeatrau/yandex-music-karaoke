#!/bin/zsh
# Обновление кода проекта до последней версии с GitHub. git не нужен: скачивается архив ветки main.
# Заменяется только код и инструкции; установленные программы (.tools, .venv, node_modules), модели,
# архив бренда (шрифт, интро) и песни (karaoke/songs, work, inbox) остаются. Потом setup.sh доставит новое, если нужно.
set -e
REPO=${0:A:h:h}; cd "$REPO"
URL=${UPDATE_URL:-https://github.com/merekeatrau/yandex-music-karaoke/archive/refs/heads/main.zip}
if [[ -d .git ]]; then
  git pull --ff-only
else
  TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
  curl -fL --retry 5 --retry-all-errors -o "$TMP/main.zip" "$URL"
  unzip -q "$TMP/main.zip" -d "$TMP"
  SRC=("$TMP"/yandex-music-karaoke-*(/N))
  (( ${#SRC} == 1 )) || { echo "в архиве не та структура"; exit 1; }
  rsync -a --exclude=.tools --exclude=.venv --exclude=node_modules --exclude=work --exclude=songs \
        --exclude=out --exclude=audio --exclude=fonts --exclude='intro*' --exclude=logo.svg --exclude=inbox \
        "${SRC[1]}/" "$REPO/"
fi
echo "код обновлён, проверяю установку…"
zsh setup.sh
