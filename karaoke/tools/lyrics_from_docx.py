"""Extract lyric lines from a .docx into a .txt: one paragraph (or soft line break) = one line."""
import sys, zipfile, re, html
x = zipfile.ZipFile(sys.argv[1]).read("word/document.xml").decode("utf-8")
lines = []
for p in re.findall(r"<w:p[ >].*?</w:p>", x, re.S):
    parts = re.findall(r"<w:t[^>]*>([^<]*)</w:t>|<w:br[^>]*/>", p)
    text = "".join(html.unescape(t) if t else "\n" for t in parts)
    lines.extend(text.split("\n"))
open(sys.argv[2], "w", encoding="utf-8").write("\n".join(l.strip() for l in lines).strip() + "\n")
