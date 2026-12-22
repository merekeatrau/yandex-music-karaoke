"""Доп. формат по запросу площадки: .mov DXV3 (Resolume). Делается ПОСЛЕ make_karaoke.py для того же id.

  <python проекта> scripts/make_dxv3.py <id> <трек> [--minus файл] [--out папка]

Рендерит мастер без потерь (ProRes 4444) и из него до трёх .mov DXV3 (DXT1, «Normal Quality»), звук PCM.
Мастер потом удаляется. Размер ~310 МБ на минуту видео 1080p — это нормально для DXV3.
"""
import argparse, pathlib, sys
import common as c


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("id"); p.add_argument("track"); p.add_argument("--minus"); p.add_argument("--out")
    a = p.parse_args()
    track = pathlib.Path(a.track).expanduser().resolve()
    minus = pathlib.Path(a.minus).expanduser().resolve() if a.minus else None
    props = c.K / f"songs/{a.id}/props.json"
    if not props.exists():
        sys.exit(f"сначала scripts/make_karaoke.py для {a.id}")
    for f in filter(None, (track, minus)):
        if not f.exists():
            sys.exit(f"нет файла: {f}")
    out, master = c.out_dir(a.out, a.id), c.K / f"work/{a.id}_master.mov"
    dur = c.duration(c.K / f"public/audio/{a.id}.mp3")
    dxv = ["-pix_fmt", "rgba", "-c:v", "dxv", "-format", "dxt1"]
    sound = ["-map", "0:v", "-map", "1:a", *dxv, "-c:a", "pcm_s16le"]
    print("1/2 мастер ProRes 4444")
    try:
        c.remotion("render", "src/index.ts", "Karaoke", master, f"--props={props}", "--codec=prores", "--prores-profile=4444", "--muted", "--log=error")
        print("2/2 DXV3")
        c.ffmpeg("-i", master, "-i", track, *sound, "-t", dur, out / f"karaoke_{a.id}_full_DXV3.mov")
        c.ffmpeg("-i", master, "-map", "0:v", *dxv, out / f"karaoke_{a.id}_full_no_audio_DXV3.mov")
        if minus:                                          # минус выравнивается так же, как в mp4
            sys.path.insert(0, str(c.K / "tools"))
            from add_instrumental import align_filter, offset
            lag = offset(c.K / f"work/sep/htdemucs/{a.id}/no_vocals.wav", minus)
            c.ffmpeg("-i", master, "-i", minus, *sound, "-af", align_filter(lag), "-t", dur, out / f"karaoke_{a.id}_instrumental_DXV3.mov")
    finally:
        master.unlink(missing_ok=True)
    print("готово:", out)
    for f in sorted(out.glob("*DXV3.mov")):
        print("  ", f.name)


if __name__ == "__main__":
    c.main(main)
