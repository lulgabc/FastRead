#!/usr/bin/env python3
"""Embed local cover thumbnails into the sidebar of each tutorial.

The image is inlined as a data URI so the HTML stays a single offline file.
Covers live in covers/<slug>.jpg and are described by covers.json.

Usage:
    python3 tools/apply_covers.py
    python3 tools/apply_covers.py --check
"""
import argparse
import base64
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
START = "<!-- fastread:cover:start -->"
END = "<!-- fastread:cover:end -->"


def block(image: Path, alt: str = "封面") -> str:
    b64 = base64.b64encode(image.read_bytes()).decode("ascii")
    return (START + "\n"
            f'<img class="fr-cover" src="data:image/jpeg;base64,{b64}" alt="{alt}" loading="lazy">\n'
            + END)


def apply(path: Path, image: Path) -> bool:
    text = path.read_text(encoding="utf-8")
    original = text
    # Ne pas absorber le saut de ligne qui suit : il appartient au bloc
    # suivant (sb-kicker), sinon la seconde passe modifie encore le fichier.
    text = re.sub(r"\n*" + re.escape(START) + r".*?" + re.escape(END), "",
                  text, flags=re.S)
    if '<div class="sb-head">' not in text:
        print(f"  ! sb-head introuvable : {path.name}")
        return False
    text = text.replace('<div class="sb-head">',
                        '<div class="sb-head">' + block(image), 1)
    if text == original:
        return False
    path.write_text(text, encoding="utf-8")
    return True


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    if not (ROOT / "covers.json").exists():
        print("covers.json absent")
        return
    rows = json.load(open(ROOT / "covers.json", encoding="utf-8"))
    by_file = {r["file"]: r for r in rows}

    changed = missing = 0
    for book in json.load(open(ROOT / "catalog.json", encoding="utf-8")):
        path = ROOT / "books" / book["file"]
        if not path.exists():
            continue
        rec = by_file.get(book["file"])
        if not rec:
            continue
        image = ROOT / rec["image"]
        if not image.exists():
            print(f"  ! image absente : {rec['image']}")
            continue
        if args.check:
            if START not in path.read_text(encoding="utf-8"):
                missing += 1
            continue
        if apply(path, image):
            changed += 1

    if args.check:
        if missing:
            print(f"{missing} livre(s) sans couverture")
            sys.exit(1)
        print(f"couvertures OK ({len(rows)} images)")
        return
    print(f"couvertures : {changed} fichier(s) mis à jour")


if __name__ == "__main__":
    main()
