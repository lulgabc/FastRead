#!/usr/bin/env python3
"""Fetch book covers for the FastRead library and store small local thumbnails.

Sources, in order:
  1. Open Library search API  -> covers.openlibrary.org (large JPEG)
  2. Google Books API         -> imageLinks.thumbnail

Only a small thumbnail is kept (max 420px wide, JPEG q82) in covers/<slug>.jpg,
and the source is recorded in covers.json. Covers are copyrighted by their
publishers; they are used here as identification thumbnails.

Usage:
    python3 tools/fetch_covers.py            # missing covers only
    python3 tools/fetch_covers.py --force    # refetch everything
    python3 tools/fetch_covers.py --only Computer-Architecture-Quantitative-Tutorial.html
"""
import argparse
import difflib
import io
import json
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
COVERS = ROOT / "covers"
INDEX = ROOT / "covers.json"
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"}

# Éditions dont la recherche automatique choisit souvent une autre couverture.
OVERRIDES = {
    "Computer-Architecture-Quantitative-Tutorial.html": "Computer Architecture A Quantitative Approach Hennessy Patterson",
    "RISC-V-SoC-Design-Tutorial.html": "RISC-V System-on-Chip Design",
    "Security-Engineering-Tutorial.html": "Security Engineering Ross Anderson",
    "Dream-Machine-Tutorial.html": "The Dream Machine Waldrop",
    "Digital-Design-RISC-V-Tutorial.html": "Digital Design and Computer Architecture Harris",
}


def norm(s):
    s = "".join(c for c in unicodedata.normalize("NFKD", str(s)) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", s.lower())).strip()


def toks(s):
    return {w for w in norm(s).split() if len(w) > 2}


def get_json(url, timeout=40):
    last = None
    for attempt in range(2):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except Exception as e:
            last = e
            code = getattr(e, "code", 0)
            if code in (429, 500, 502, 503):
                time.sleep(5)
                continue
            raise
    raise last


def fetch_bytes(url, timeout=60):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def surnames(values):
    out = set()
    if isinstance(values, str):
        values = [values]
    for value in values or []:
        for part in re.split(r"[,;&]|\band\b", str(value)):
            words = [w for w in norm(part).split() if len(w) > 2]
            if words:
                out.add(words[-1])
    return out


def openlibrary(book):
    full = book["title"]
    title = full.split(":")[0].strip()
    surname = (book.get("author", "").replace("&", ",").split(",")[0].split()[-1:]
               or [""])[0]
    queries = [OVERRIDES.get(book["file"]) or title]
    if surname:
        queries.append(f"{title} {surname}")
    want = toks(full)
    book_auth = surnames(book.get("author", ""))

    for q in queries:
        url = "https://openlibrary.org/search.json?" + urllib.parse.urlencode(
            {"q": q, "limit": 25, "fields": "title,author_name,cover_i,first_publish_year"})
        try:
            data = get_json(url, timeout=60)
        except Exception:
            continue
        best = None
        for doc in data.get("docs", []):
            if not doc.get("cover_i"):
                continue
            ctitle = re.sub(r"\s+", " ", doc.get("title", "")).strip()
            if not ctitle:
                continue
            ratio = difflib.SequenceMatcher(None, norm(full), norm(ctitle)).ratio()
            cw = toks(ctitle)
            contain = len(want & cw) / max(1, len(want))
            doc_auth = surnames(doc.get("author_name", []))
            author_ok = (bool(book_auth & doc_auth)
                         if (book_auth and doc_auth) else None)

            ok = False
            if ratio >= 0.85:
                ok = True
            elif contain >= 0.90 and len(want) >= 3 and author_ok is not False:
                ok = True
            elif contain >= 0.99 and len(want) <= 2 and author_ok is True:
                ok = True
            if author_ok is False and ratio < 0.95:
                ok = False
            if not ok:
                continue
            score = max(ratio, contain)
            if best is None or score > best[0]:
                best = (score, int(doc["cover_i"]), ctitle)
        if best:
            return (f"https://covers.openlibrary.org/b/id/{best[1]}-L.jpg",
                    "Open Library", best[2])
    return None


def google_books(book):
    q = OVERRIDES.get(book["file"]) or f"intitle:{book['title']} inauthor:{book.get('author','')}"
    url = "https://www.googleapis.com/books/v1/volumes?" + urllib.parse.urlencode(
        {"q": q, "maxResults": 8, "printType": "books"})
    data = get_json(url)
    want = toks(book["title"])
    for item in data.get("items", []):
        vi = item.get("volumeInfo", {})
        links = vi.get("imageLinks") or {}
        src = links.get("thumbnail") or links.get("smallThumbnail")
        if not src:
            continue
        score = len(want & toks(vi.get("title", ""))) / max(1, len(want))
        if score >= 0.45:
            return (src.replace("http:", "https:"), "Google Books", vi.get("title", ""))
    return None


def save_cover(raw, dest):
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    w, h = im.size
    if w > 420:
        im = im.resize((420, round(h * 420 / w)), Image.LANCZOS)
    im.save(dest, "JPEG", quality=82, optimize=True)
    return im.size


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--only", default="")
    args = ap.parse_args()

    books = json.load(open(ROOT / "catalog.json", encoding="utf-8"))
    if args.only:
        books = [b for b in books if b["file"] == args.only]
    COVERS.mkdir(exist_ok=True)
    index = {}
    if INDEX.exists():
        index = {r["file"]: r for r in json.load(open(INDEX, encoding="utf-8"))}

    found = missing = 0
    for i, book in enumerate(books, 1):
        slug = book["file"].removesuffix("-Tutorial.html")
        dest = COVERS / f"{slug}.jpg"
        if dest.exists() and not args.force:
            found += 1
            continue
        got = None
        # Google Books renvoie 429 sans clé depuis cette machine : Open Library seul.
        for source_fn, name in ((openlibrary, "Open Library"),):
            try:
                got = source_fn(book)
                if got:
                    break
            except Exception as e:
                print(f"  {slug}: {name} failed ({e})")
        if not got:
            missing += 1
            if args.force and dest.exists():
                dest.unlink()
            print(f"  {slug}: no cover")
            continue
        url, source, matched = got
        try:
            raw = fetch_bytes(url)
            size = save_cover(raw, dest)
        except Exception as e:
            missing += 1
            print(f"  {slug}: download failed ({e})")
            continue
        index[book["file"]] = {
            "file": book["file"], "image": f"covers/{slug}.jpg",
            "source": source, "source_url": url, "matched": matched,
            "width": size[0], "height": size[1],
        }
        found += 1
        print(f"[{i}/{len(books)}] {slug} <- {source} ({size[0]}x{size[1]})")
        time.sleep(1.5)

    INDEX.write_text(json.dumps(sorted(index.values(), key=lambda r: r["file"]),
                                 ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n{found} covers, {missing} missing, index covers.json")


if __name__ == "__main__":
    main()
