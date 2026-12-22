#!/bin/zsh
# Доп. формат по запросу площадки: .mov DXV3 (Resolume). Делается ПОСЛЕ make_karaoke.sh для того же id.
#
#   scripts/make_dxv3.sh <id> <трек> [минус]
#
# Рендерит мастер без потерь (ProRes 4444) и из него до трёх .mov DXV3 (DXT1, «Normal Quality»), звук PCM.
# Кладёт рядом с mp4 (в OUT_DIR, по умолчанию ~/Downloads/<id>). Мастер потом удаляется.
# Размер ~310 МБ на минуту видео 1080p — это нормально для DXV3.
set -e
ID=$1; AUDIO=$2; INSTR=${3:-}
[[ -z "$ID" || -z "$AUDIO" ]] && { echo "usage: $0 <id> <трек> [минус]"; exit 1; }
AUDIO=${AUDIO:A}; [[ -n "$INSTR" ]] && INSTR=${INSTR:A}
REPO=${0:A:h:h}; K="$REPO/karaoke"; PY="$REPO/.venv/bin/python"
source "$REPO/scripts/env.sh"
cd "$K"
[[ -f "songs/$ID/props.json" ]] || { echo "сначала scripts/make_karaoke.sh для $ID"; exit 1; }
DL=${OUT_DIR:-~/Downloads/$ID}; mkdir -p "$DL" work
DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "public/audio/$ID.mp3")
MASTER="work/${ID}_master.mov"
echo "1/2 мастер ProRes 4444"
npx remotion render src/index.ts Karaoke "$MASTER" --props="songs/$ID/props.json" --codec=prores --prores-profile=4444 --muted --log=error
echo "2/2 DXV3"
ffmpeg -v error -y -i "$MASTER" -i "$AUDIO" -map 0:v -map 1:a -pix_fmt rgba -c:v dxv -format dxt1 -c:a pcm_s16le -t "$DUR" "$DL/karaoke_${ID}_full_DXV3.mov"
ffmpeg -v error -y -i "$MASTER" -map 0:v -pix_fmt rgba -c:v dxv -format dxt1 "$DL/karaoke_${ID}_full_no_audio_DXV3.mov"
if [[ -n "$INSTR" ]]; then
  # минус выравнивается так же, как в mp4 (сдвиг ищет add_instrumental.py)
  LAG=$($PY -c "
import sys; sys.argv=['x']; sys.path.insert(0,'tools')
from add_instrumental import offset
print(offset('work/sep/htdemucs/$ID/no_vocals.wav', '$INSTR'))" | tail -1)
  AF=$($PY -c "l=float('$LAG'); print(f'atrim=start={l:.4f},asetpts=PTS-STARTPTS,apad' if l>0 else f'adelay={int(-l*1000)}|{int(-l*1000)},apad')")
  ffmpeg -v error -y -i "$MASTER" -i "$INSTR" -map 0:v -map 1:a -pix_fmt rgba -c:v dxv -format dxt1 -c:a pcm_s16le -af "$AF" -t "$DUR" "$DL/karaoke_${ID}_instrumental_DXV3.mov"
fi
rm -f "$MASTER"
echo "готово: $DL"; ls -1 "$DL" | grep DXV3
