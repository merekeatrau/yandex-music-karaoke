#!/bin/zsh
# Одна команда: трек + текст (+ минус) -> караоке-видео.
#
#   scripts/make_karaoke.sh <id> <трек mp3/wav/m4a> <текст .txt/.docx> [язык] [формат] [минус]
#
#   id      — латиницей, без пробелов: artist_song …  (имя рабочей папки и файлов)
#   язык    — auto (по умолчанию, по тексту) | uz | ru | kk
#   формат  — classic (4:3, 1000×750) | wide (2:1, 3840×1920) | hd (16:9, 1920×1080); по умолчанию hd
#   минус   — инструментал (.wav/.mp3/.m4a); если есть — появится третья версия под минус
#
# Переменные окружения:
#   OUT_DIR=~/Downloads/"Артист — Песня"   куда положить видео (по умолчанию ~/Downloads/<id>)
#   LOGO=en | ru                            логотип: en — Yandex ✷ Music (латиница, Узбекистан), ru — Яндекс ✷ Музыка
#                                          (кириллица, Казахстан). По умолчанию en.
#   RENDER_ONLY=1                          не пересчитывать тайминги (после ручной правки karaoke/songs/<id>/timing.json)
#
# Результат в $OUT_DIR: karaoke_<id>_full.mp4 (с песней), karaoke_<id>_full_no_audio.mp4,
#                       karaoke_<id>_instrumental.mp4 (если дан минус).
set -e
ID=$1; AUDIO=$2; LYR=$3; SONG_LANG=${4:-auto}; LAYOUT=${5:-hd}; INSTR=${6:-}
if [[ -z "$ID" || -z "$AUDIO" || -z "$LYR" ]]; then
  echo "usage: $0 <id> <трек> <текст.txt|.docx> [auto|uz|ru|kk] [classic|wide|hd] [минус]"; exit 1
fi
[[ "$ID" =~ ^[a-z0-9_]+$ ]] || { echo "id должен быть латиницей в нижнем регистре: a-z 0-9 _"; exit 1; }
[[ "$LAYOUT" == (classic|wide|hd) ]] || { echo "формат: classic | wide | hd"; exit 1; }
AUDIO=${AUDIO:A}; LYR=${LYR:A}; [[ -n "$INSTR" ]] && INSTR=${INSTR:A}
REPO=${0:A:h:h}
source "$REPO/scripts/env.sh"
K="$REPO/karaoke"
PY="$REPO/.venv/bin/python"
[[ -x "$PY" ]] || { echo "Нет окружения .venv — сначала запустите zsh setup.sh"; exit 1; }
cd "$K"
mkdir -p work "songs/$ID" public/audio

if [[ -z "$RENDER_ONLY" ]]; then
  echo "1/5 текст"
  if [[ "$LYR" == *.docx ]]; then
    $PY -I tools/lyrics_from_docx.py "$LYR" "songs/$ID/lyrics.txt"
  elif [[ "$LYR" != "$K/songs/$ID/lyrics.txt" ]]; then
    cp "$LYR" "songs/$ID/lyrics.txt"
  fi
  if [[ "$SONG_LANG" == "auto" ]]; then
    SONG_LANG=$($PY -I - "songs/$ID/lyrics.txt" <<'PYEOF'
import sys, re
t = open(sys.argv[1], encoding="utf-8").read().lower()
cyr = len(re.findall(r"[а-яёәғқңөұүһіў]", t)); lat = len(re.findall(r"[a-z]", t))
if cyr > lat:
    kk = len(re.findall(r"[әңөұүһі]", t)); uz = len(re.findall(r"[ў]", t))
    print("kk" if kk > uz and kk >= 3 else "uz" if uz >= 2 else "ru")
else:
    print("uz")          # латиница в этих проектах — узбекский
PYEOF
)
    echo "   язык по тексту: $SONG_LANG"
  fi
  echo "$SONG_LANG" > "songs/$ID/lang.txt"

  echo "2/5 аудио"
  ffmpeg -v error -y -i "$AUDIO" -map 0:a -c:a pcm_s16le "work/$ID.wav"
  ffmpeg -v error -y -i "$AUDIO" -map 0:a -b:a 320k "public/audio/$ID.mp3"

  echo "3/5 отделение голоса (Demucs)"
  [[ -f "work/sep/htdemucs/$ID/vocals.wav" ]] || $PY tools/separate.py "work/$ID.wav" work/sep

  echo "4/5 тайминги (голосование моделей)"
  $PY tools/timing.py "work/sep/htdemucs/$ID/vocals.wav" "songs/$ID/lyrics.txt" "songs/$ID/timing.json" --lang "$SONG_LANG"
else
  echo "RENDER_ONLY: беру готовые тайминги songs/$ID/timing.json"
  [[ -f "songs/$ID/timing.json" ]] || { echo "нет songs/$ID/timing.json"; exit 1; }
  [[ -f "public/audio/$ID.mp3" ]] || ffmpeg -v error -y -i "$AUDIO" -map 0:a -b:a 320k "public/audio/$ID.mp3"
fi

DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "public/audio/$ID.mp3")
LOGO=${LOGO:-en}; [[ "$LOGO" == (en|ru) ]] || { echo "LOGO: en | ru"; exit 1; }
$PY -I - "$ID" "$DUR" "$LAYOUT" "$LOGO" <<'PYEOF'
import json, sys
i, dur, layout, logo = sys.argv[1], float(sys.argv[2]), sys.argv[3], sys.argv[4]
t = json.load(open(f"songs/{i}/timing.json"))
props = {"audio": f"audio/{i}.mp3", "durationSec": dur, "layout": layout, "logo": logo,
         "lines": [{"text": l["text"], "start": l["start"], "end": l["end"]} for l in t["lines"]]}
json.dump(props, open(f"songs/{i}/props.json", "w"), ensure_ascii=False)
bad = [f'строка {n + 1}: «{l["text"]}» ({l["start"]:.1f} с)' for n, l in enumerate(t["lines"]) if l.get("check")]
print("строк:", len(t["lines"]), "| проверить на слух:", len(bad))
for b in bad: print("   ", b)
PYEOF
echo "   кегль и переносы строк"
$PY -I tools/break_lines.py "songs/$ID/props.json" "$LAYOUT"

echo "5/5 рендер"
DL=${OUT_DIR:-~/Downloads/$ID}
mkdir -p "$DL"
npx remotion render src/index.ts Karaoke "$DL/karaoke_${ID}_full.mp4" --props="songs/$ID/props.json" --codec=h264 --crf=18 --log=error
ffmpeg -v error -y -i "$DL/karaoke_${ID}_full.mp4" -c:v copy -an "$DL/karaoke_${ID}_full_no_audio.mp4"
if [[ -n "$INSTR" ]]; then
  echo "+ минус: выравнивание по оригиналу"
  $PY tools/add_instrumental.py "work/sep/htdemucs/$ID/no_vocals.wav" "$INSTR" "$DL/karaoke_${ID}_full_no_audio.mp4" "$DL/karaoke_${ID}_instrumental.mp4"
fi
echo "готово: $DL"
ls -1 "$DL" | grep "karaoke_${ID}_"
