"""Материалы для автоматической проверки на GitHub: заглушка архива бренда и сгенерированный звук вместо песни.
Настоящие шрифт, логотип и треки туда не попадают. usage: python ci_fixtures.py <папка>"""
import math, pathlib, random, struct, sys, urllib.request, wave, zlib

out = pathlib.Path(sys.argv[1])
brand = out / "brand"
(brand / "fonts").mkdir(parents=True, exist_ok=True)
urllib.request.urlretrieve("https://cdn.jsdelivr.net/npm/@fontsource/inter@5.2.5/files/inter-cyrillic-900-normal.woff2",  # Inter, лицензия OFL
                           brand / "fonts/ys-music-headline-black.woff2")


def png(w, h):
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    row = b"\0" + b"\xff\xff\x1a\x40" * w
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(row * h, 9)) + chunk(b"IEND", b"")


for name, size in (("intro", (2000, 1500)), ("intro_wide", (3840, 1920))):
    data = png(*size)
    for sfx in ("", "_ru"):
        (brand / (name + sfx)).mkdir(exist_ok=True)
        for i in range(90):
            (brand / (name + sfx) / f"i_{i:03d}.png").write_bytes(data)

# 45 секунд: ритм (шум каждые полсекунды) и «голос» — тон с обертонами, фразами по 3 секунды
random.seed(0); SR = 44100
for file, voice in (("трек.wav", 1), ("минус.wav", 0)):
    s = bytearray()
    for n in range(45 * SR):
        t = n / SR
        beat = (t * 2 % 1 + 0.35 * (t * 0.7 % 1))
        v = 0.25 * random.uniform(-1, 1) * math.exp(-beat * 12)
        if voice and t > 5 and t % 4 < 3:
            f = 180 + 40 * int(t * 3 % 5)
            v += 0.2 * sum(math.sin(2 * math.pi * f * k * t) / k for k in (1, 2, 3))
        s += struct.pack("<h", int(max(-1, min(1, v)) * 32000))
    with wave.open(str(out / file), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(bytes(s))
(out / "текст.txt").write_bytes("Первая строка песни\r\nВторая строка, она длиннее\r\nТретья строка\r\n".encode("cp1251"))
