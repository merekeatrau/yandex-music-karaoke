"""Balanced line breaks for karaoke lines, measured with the real font (HarfBuzz shaping, kerning included).

usage: python break_lines.py props.json <layout id>
Adds "rows" to every line of props.json: the fewest rows that fit layout.textWidth at layout.fontSize,
and among those the split with the most even row widths (like a designer's manual breaks).
fontSize / textWidth are read from src/layouts.ts.
"""
import sys, json, re, itertools, pathlib
import uharfbuzz as hb
from fontTools.ttLib import TTFont

ROOT = pathlib.Path(__file__).resolve().parents[1]
FONT = ROOT / "public/fonts/ys-music-headline-black.woff2"


def layout_params(layout_id):
    src = (ROOT / "src/layouts.ts").read_text(encoding="utf-8")
    block = re.search(rf"\n  {layout_id}: \{{(.*?)\n  \}},", src, re.S).group(1)
    get = lambda key: float(re.search(rf"\n    {key}: ([\d.]+)", block).group(1))
    return get("fontSize"), get("textWidth")


def make_measure(size):
    tt = TTFont(str(FONT)); tt.flavor = None
    import io
    buf = io.BytesIO(); tt.save(buf)
    face = hb.Face(buf.getvalue()); font = hb.Font(face)
    upem = face.upem
    feats = {"liga": False, "calt": False, "kern": True}

    def width(s):
        b = hb.Buffer(); b.add_str(s); b.guess_segment_properties()
        hb.shape(font, b, feats)
        return sum(p.x_advance for p in b.glyph_positions) * size / upem
    return width


# words that must not end a row (prepositions, conjunctions, particles, short pronouns) — RU / UZ
HANGING = set("""а в во и к ко о об от по с со у за на не ни но да же ли бы из до для без под над при про через
я ты мы вы он она оно они ну как что чтобы если то так уже ещё""".split()) | {"va", "bu", "u", "men", "sen"}


def best_rows(text, width, box):
    words = text.split()
    for r in range(1, len(words) + 1):
        best = None
        for cuts in itertools.combinations(range(1, len(words)), r - 1):
            rows = [" ".join(words[a:b]) for a, b in zip((0,) + cuts, cuts + (len(words),))]
            ws = [width(x) for x in rows]
            if max(ws) > box:
                continue
            ends = [words[c - 1] for c in cuts]
            hanging = sum(1 for w in ends if w.lower().strip(".,!?…") in HANGING and not w[-1] in ",.!?…")
            after_punct = sum(1 for w in ends if w[-1] in ",.!?…;:")
            # no hanging short words, prefer breaks after punctuation, then even rows, then a narrower block
            score = (hanging, -after_punct, round((max(ws) - min(ws)) / 50), max(ws))
            if best is None or score < best[0]:
                best = (score, rows)
        if best:
            return best[1]
    return [text]


def fit_size(texts, box, max_rows, lo=60, hi=400):
    """Largest font size (px) at which every line fits in max_rows rows."""
    for size in range(hi, lo - 1, -1):
        w = make_measure(size)
        if all(len(best_rows(t, w, box)) <= max_rows for t in texts):
            return size
    return lo


def main():
    props_path, layout_id = sys.argv[1], sys.argv[2]
    max_size, box = layout_params(layout_id)
    props = json.load(open(props_path, encoding="utf-8"))
    # one font size for the whole video: the layout size, or smaller if some line would need > 2 rows
    size = fit_size([l["text"] for l in props["lines"]], box, 2, lo=40, hi=int(max_size))
    props["fontSize"] = size
    width = make_measure(size)
    for l in props["lines"]:
        l["rows"] = best_rows(l["text"], width, box)
    json.dump(props, open(props_path, "w", encoding="utf-8"), ensure_ascii=False)
    n = [len(l["rows"]) for l in props["lines"]]
    print(f"font {size:.0f}px (max for this format {max_size:.0f}), box {box:.0f}px: rows per line {dict((k, n.count(k)) for k in sorted(set(n)))}")
    for l in props["lines"]:
        if len(l["rows"]) > 1:
            print("   " + " / ".join(l["rows"]))


if __name__ == "__main__":
    main()
