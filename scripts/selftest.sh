#!/bin/zsh
# Проверка установки (~1 минута): все модели грузятся без интернета и каждый формат рисуется с обоими логотипами.
# Песня не нужна. Картинки — /tmp/karaoke_selftest_<формат>_<логотип>.png
set -e
REPO=${0:A:h:h}; K="$REPO/karaoke"; PY="$REPO/.venv/bin/python"; cd "$K"
source "$REPO/scripts/env.sh"
echo "1/2 модели"
"$PY" - <<'PY'
import sys, warnings, logging; warnings.filterwarnings("ignore"); logging.disable(logging.WARNING)
sys.path.insert(0, "..")
from transformers.utils import logging as tl; tl.set_verbosity_error()
from speechcore.lyrics import mms_fa_model, uzb_model, mms_lang_model, k5_model
for name, make in [("MMS_FA (все языки)", mms_fa_model), ("MMS uzb", uzb_model),
                   ("MMS rus", lambda: mms_lang_model("rus", "'")), ("K5 (kk)", k5_model)]:
    make(); print("   ✓", name)
from demucs.pretrained import get_model
get_model("htdemucs"); print("   ✓ HTDemucs")
PY
echo "2/2 кадры: 3 формата × 2 логотипа"
mkdir -p songs/selftest
for L in classic wide hd; do for G in en ru; do
  $PY -I -c "
import json
lines = ['Первая строка песни', 'Вторая строка, она немного длиннее первой', 'Ikkinchi qator, oʻzbekcha', 'Қазақша жол, көп-көп']
json.dump({'audio':'','durationSec':30,'layout':'$L','logo':'$G','lines':[{'text':t,'start':5+i*4,'end':8.5+i*4} for i,t in enumerate(lines)]}, open('songs/selftest/props_${L}_${G}.json','w'), ensure_ascii=False)"
  $PY -I tools/break_lines.py "songs/selftest/props_${L}_${G}.json" "$L" >/dev/null
  npx remotion still src/index.ts Karaoke "/tmp/karaoke_selftest_${L}_${G}.png" --props="songs/selftest/props_${L}_${G}.json" --frame=270 --log=error
  echo "   ✓ $L / $G"
done; done
echo "ВСЁ В ПОРЯДКЕ"
