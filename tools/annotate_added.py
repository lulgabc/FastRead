#!/usr/bin/env python3
"""Fill the `added` date of every book/paper from its first git commit.

Run once after adding books, before build_index.py:

    python3 tools/annotate_added.py

Existing dates are kept unless --force is given. If a file has no git history
(e.g. not committed yet), the commit date is left empty and the timeline falls
back to the file mtime.
"""
import argparse
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def first_commit(path: Path) -> str:
    rel = path.relative_to(ROOT)
    # Pas de --follow : git peut le rattacher à un ancien import et renvoyer
    # une date bien antérieure à l'ajout réel du fichier.
    for args in (["--diff-filter=A"], []):
        r = subprocess.run(["git", "log", *args, "--format=%aI", "-1", "--", str(rel)],
                           cwd=ROOT, capture_output=True, text=True)
        date = r.stdout.strip().splitlines()
        if date and date[0]:
            return date[0][:10]
    return ""


def update(json_path: Path, directory: str, force: bool) -> tuple:
    rows = json.load(open(json_path, encoding="utf-8"))
    filled = 0
    for row in rows:
        path = ROOT / directory / row["file"]
        if not path.exists():
            continue
        if row.get("added") and not force:
            continue
        date = first_commit(path)
        if not date:
            date = __import__("datetime").date.fromtimestamp(
                path.stat().st_mtime).isoformat()
        row["added"] = date
        filled += 1
    json_path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8")
    return rows, filled


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    books, nb = update(ROOT / "catalog.json", "books", args.force)
    papers, np_ = update(ROOT / "papers.json", "papers", args.force)
    print(f"books: {nb} dates filled, papers: {np_} dates filled")

    from collections import Counter
    c = Counter(r.get("added", "") for r in books + papers)
    for day, n in sorted(c.items(), reverse=True):
        print(f"  {day or '(unknown)'}: {n}")


if __name__ == "__main__":
    main()
