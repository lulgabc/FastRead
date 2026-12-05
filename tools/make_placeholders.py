#!/usr/bin/env python3
"""Generate typographic placeholder covers for books without an online cover.

Deterministic palette + wrapped title + author, saved as covers/<slug>.jpg.
Never overwrites an existing cover. Records entries in covers.json with
source="generated" so they are easy to replace later.

Usage:
    python3 tools/make_placeholders.py
    python3 tools/make_placeholders.py --force-generated   # regenerate only generated
"""
import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
COVERS = ROOT / "covers"
INDEX = ROOT / "covers.json"
W, H = 420, 600

PALETTE = [
    ("#1f3a5f", "#f4efe4"), ("#4a2c2a", "#f7f1e3"), ("#1f4d46", "#f2efe6"),
    ("#3d2f52", "#f5efe8"), ("#6b3f23", "#fbf3e4"), ("#253746", "#eef2f4"),
    ("#5a1f2b", "#f7ecec"), ("#2f4858", "#eef3f2"),
]
FONTS = [
    "/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
    "/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
]


def font(size):
    for path in FONTS:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def wrap(draw, text, fnt, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if draw.textlength(trial, font=fnt) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force-generated", action="store_true")
    args = ap.parse_args()

    COVERS.mkdir(exist_ok=True)
    rows = json.load(open(INDEX, encoding="utf-8")) if INDEX.exists() else []
    by_file = {r["file"]: r for r in rows}

    made = 0
    for book in json.load(open(ROOT / "catalog.json", encoding="utf-8")):
        slug = book["file"].removesuffix("-Tutorial.html")
        dest = COVERS / f"{slug}.jpg"
        rec = by_file.get(book["file"], {})
        if dest.exists() and not (args.force_generated and rec.get("source") == "generated"):
            continue

        h = int(hashlib.sha1(book["title"].encode()).hexdigest(), 16)
        bg, fg = PALETTE[h % len(PALETTE)]
        im = Image.new("RGB", (W, H), bg)
        d = ImageDraw.Draw(im)
        d.rectangle([26, 26, W - 26, H - 26], outline=fg, width=2)

        d.text((48, 48), "FASTREAD", font=font(20), fill=fg)
        d.line([48, 78, W - 48, 78], fill=fg, width=1)

        title_font = font(46)
        lines = []
        for para in book["title"].split(":"):
            lines += wrap(d, para.strip(), title_font, W - 96)
        y = 110
        for line in lines[:7]:
            d.text((48, y), line, font=title_font, fill=fg)
            y += 54
        if len(lines) > 7:
            d.text((48, y), "…", font=title_font, fill=fg)

        sub = (book.get("subtitle") or "").strip()
        y = min(H - 190, y + 24)
        if sub:
            for line in wrap(d, sub, font(20), W - 96)[:3]:
                d.text((48, y), line, font=font(20), fill=fg)
                y += 28

        d.line([48, H - 112, W - 48, H - 112], fill=fg, width=1)
        author = (book.get("author") or "").strip()
        ay = H - 92
        for line in wrap(d, author, font(19), W - 96)[:2]:
            d.text((48, ay), line, font=font(19), fill=fg)
            ay += 26
        d.text((48, H - 52), f"{book.get('pages','')} pages", font=font(15), fill=fg)

        im.save(dest, "JPEG", quality=84, optimize=True)
        by_file[book["file"]] = {
            "file": book["file"], "image": f"covers/{slug}.jpg",
            "source": "generated", "source_url": "", "matched": book["title"],
            "width": W, "height": H,
        }
        made += 1

    INDEX.write_text(json.dumps(sorted(by_file.values(), key=lambda r: r["file"]),
                                 ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"placeholders: {made} generated, {len(by_file)} covers indexed")


if __name__ == "__main__":
    main()
