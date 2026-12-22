#!/bin/sh
# Установка на Mac и Linux:  sh setup.sh "<архив бренда: ссылка на Яндекс Диск / Google Диск, путь к .zip или папке>" --country kz|uz|all
# (Windows — setup.ps1.) Архив бренда нужен один раз. Здесь ставится только uv, остальное делает scripts/setup.py.
set -e
cd "$(dirname "$0")"
UV_VER=0.11.28
case "$(uname -s)-$(uname -m)" in
  Darwin-arm64)  A=aarch64-apple-darwin;      SHA=33540eb7c883ab857eff79bd5ac2aa31fe27b595abecb4a9c003a2c998447232 ;;
  Darwin-x86_64) A=x86_64-apple-darwin;       SHA=2ad79983127ffca7d77b77ce6a24278d7e4f7b817a1acf72fea5f8124b4aac5e ;;
  Linux-x86_64)  A=x86_64-unknown-linux-gnu;  SHA=e490a6464492183c5d4534a5527fb4440f7f2bb2f228162ad7e4afe076dc0224 ;;
  *) echo "Система не поддерживается: $(uname -s) $(uname -m)"; exit 1 ;;
esac
export UV_PYTHON_INSTALL_DIR="$PWD/.tools/python" UV_PYTHON_PREFERENCE=only-managed PYTHONUTF8=1
UV=.tools/bin/uv
case "$("$UV" --version 2>/dev/null)" in
  "uv $UV_VER"*) ;;
  *)
    mkdir -p .tools/bin; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
    curl -fL --retry 5 -sS -o "$T/uv.tgz" "https://github.com/astral-sh/uv/releases/download/$UV_VER/uv-$A.tar.gz"
    if command -v shasum >/dev/null; then GOT=$(shasum -a 256 "$T/uv.tgz"); else GOT=$(sha256sum "$T/uv.tgz"); fi
    [ "${GOT%% *}" = "$SHA" ] || { echo "контрольная сумма uv не совпала"; exit 1; }
    tar -xzf "$T/uv.tgz" -C "$T"; mv -f "$T/uv-$A/uv" "$UV" ;;
esac
"$UV" run --no-project --python 3.11 scripts/setup.py "$@"
