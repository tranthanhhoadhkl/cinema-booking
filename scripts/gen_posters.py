"""
Tạo poster mẫu dạng SVG (chỉ chữ và khối màu) cho 8 phim trong dữ liệu mẫu.
Chạy:  python scripts/gen_posters.py
Poster thật có thể tải lên từ trang quản trị (Quản lý phim).
"""
import json
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "static" / "posters"
COLORS = [
    ("#1f2937", "#b45309"), ("#3f1d2e", "#e11d48"), ("#111827", "#6b7280"), ("#0c4a6e", "#38bdf8"),
    ("#14532d", "#84cc16"), ("#422006", "#f59e0b"), ("#1e1b4b", "#818cf8"), ("#292524", "#a8a29e"),
]


def wrap(title, width=12):
    words, lines, cur = title.split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > width:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    lines.append(cur)
    return lines


def main():
    data = json.loads((ROOT / "database" / "du_lieu_mau.json").read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    for i, m in enumerate(data["movies"]):
        bg, accent = COLORS[i % len(COLORS)]
        lines = wrap(m["title"])
        y0 = 250 - (len(lines) - 1) * 22
        title_svg = "".join(
            f'<text x="28" y="{y0 + k * 44}" font-size="36" font-weight="700" fill="#fff">{escape(t)}</text>'
            for k, t in enumerate(lines)
        )
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 450" width="300" height="450" font-family="Helvetica, Arial, sans-serif">
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{bg}"/><stop offset="1" stop-color="#0b0b0f"/></linearGradient></defs>
<rect width="300" height="450" fill="url(#g)"/>
<rect x="28" y="60" width="48" height="4" fill="{accent}"/>
<text x="28" y="100" font-size="13" letter-spacing="3" fill="{accent}">{escape(m["genre"].upper())}</text>
{title_svg}
<text x="28" y="400" font-size="14" fill="#d1d5db">{m["duration"]} phút</text>
<rect x="28" y="415" width="244" height="1" fill="#ffffff" opacity="0.25"/>
</svg>
'''
        (OUT / f"movie-{m['id']}.svg").write_text(svg, encoding="utf-8")
    print("Đã tạo", len(data["movies"]), "poster trong", OUT)


if __name__ == "__main__":
    main()
