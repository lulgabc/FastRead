#!/usr/bin/env python3
"""Build a labelled contact sheet of all covers for manual auditing.

Usage:
    python3 tools/contact_sheet.py [--out /tmp/covers.jpg] [--cols 6]
"""
import argparse
import json
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONT = "/System/Library/Fonts/Supplemental/Arial.ttf"


def font(size):
    try:
        return ImageFont.truetype(FONT, size)
    except OSError:
        return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/tmp/covers-sheet.jpg")
    ap.add_argument("--cols", type=int, default=6)
    args = ap.parse_args()

    rows = json.load(open(ROOT / "catalog.json", encoding="utf-8"))
    covers = {r["file"]: r for r in json.load(open(ROOT / "covers.json", encoding="utf-8"))}
    cell_w, cell_h, pad = 160, 250, 10
    cols = args.cols
    nrows = (len(rows) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell_w, nrows * cell_h), "#f4efe4")
    d = ImageDraw.Draw(sheet)
    small, tiny = font(11), font(9)

    for i, book in enumerate(rows):
        cx, cy = (i % cols) * cell_w, (i // cols) * cell_h
        rec = covers.get(book["file"])
        img_path = ROOT / rec["image"] if rec else None
        if img_path and img_path.exists():
            im = Image.open(img_path).convert("RGB")
            im.thumbnail((140, 190))
            sheet.paste(im, (cx + (cell_w - im.width) // 2, cy + 8))
        else:
            d.rectangle([cx + 10, cy + 8, cx + 150, cy + 198], outline="#999")
            d.text((cx + 40, cy + 95), "NO COVER", font=small, fill="#666")
        title = textwrap.shorten(book["title"], width=38, placeholder="…")
        for j, line in enumerate(textwrap.wrap(title, 22)[:2]):
            d.text((cx + 6, cy + 204 + j * 13), line, font=small, fill="#222")
        src = (rec or {}).get("source", "-")
        d.text((cx + 6, cy + 232), f"#{i} {src}", font=tiny, fill="#777")

    sheet.save(args.out, quality=85)
    print(args.out, sheet.size)


if __name__ == "__main__":
    main()
