"""Put the instrumental (minus) under the silent karaoke video, aligned to the original song.

usage: python add_instrumental.py <no_vocals.wav from Demucs> <instrumental audio> <video_no_audio.mp4> <out.mp4>

Instrumentals from the label often start earlier/later than the song (seen: +1.07 s / -1.48 s).
The offset is found by correlating spectral-flux envelopes (rhythm) of the instrumental with the
Demucs music stem of the original at several points of the song; the median is used.
"""
import pathlib, subprocess, sys
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "scripts"))
import common as c

SR, HOP = 16000, 160  # 100 Hz envelope


def load(path):
    raw = c.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", SR, "-f", "f32le", "-"], stdout=subprocess.PIPE).stdout
    return np.frombuffer(raw, dtype=np.float32)


def onset_env(x):
    n = (len(x) - 1024) // HOP
    win = np.hanning(1024)
    frames = np.stack([x[i * HOP:i * HOP + 1024] * win for i in range(n)])
    S = np.log1p(np.abs(np.fft.rfft(frames, axis=1)))
    f = np.maximum(0, np.diff(S, axis=0)).sum(1)
    return (f - f.mean()) / (f.std() + 1e-9)


def offset(ref_path, inst_path, search=5.0):
    a, b = onset_env(load(ref_path)), onset_env(load(inst_path))
    dur = min(len(a), len(b)) / 100
    lags = []
    for t0 in np.linspace(10, dur - 30, 8):
        i0 = int(t0 * 100)
        seg = a[i0:i0 + 1500]
        lo = max(0, i0 - int(search * 100))
        win = b[lo:i0 + 1500 + int(search * 100)]
        if len(win) <= len(seg):
            continue
        c = np.correlate(win, seg, "valid")
        lags.append((lo + int(np.argmax(c)) - i0) / 100)
    lag = float(np.median(lags))  # >0: the instrumental is later than the song
    print(f"instrumental offset vs song: {lag:+.3f} s (points: {[round(x, 2) for x in lags]})")
    return lag


def align_filter(lag):
    if lag > 0:
        return f"atrim=start={lag:.4f},asetpts=PTS-STARTPTS,apad"
    return f"adelay={int(-lag * 1000)}|{int(-lag * 1000)},apad"


def main():
    ref, inst, video, out = sys.argv[1:5]
    lag = offset(ref, inst)
    c.ffmpeg("-i", video, "-i", inst, "-map", "0:v", "-map", "1:a", "-af", align_filter(lag),
             "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", "-t", c.duration(video), out)
    print("written", out)


if __name__ == "__main__":
    main()
