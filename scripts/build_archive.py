#!/usr/bin/env python3
"""Package every edition of one year into a single archive (zip).

Run after `quarto render`. The zip contains, for each edition of the year:

    climate-reports-<YEAR>/
      README.txt                 what is inside and how to open it
      MANIFEST.csv               edition, title, date, files, data fetch time
      SHA256SUMS.txt             checksum of every file (integrity check)
      pdf/<edition>.pdf
      word/<edition>.docx
      html/                      browsable copy of the website for that year
        index.html               list of the year's editions
        reports/<edition>/…      HTML pages (open index.html in a browser)
        site_libs/…              styles and scripts needed offline
      data/<edition>/…           the exact data snapshot of each edition
      source/<edition>/index.qmd the edited source text of each edition

    python scripts/build_archive.py --year 2026        # -> climate-reports-2026.zip
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "_site"


def front_matter(qmd: Path) -> dict:
    text = qmd.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---", text, re.S)
    out = {}
    if m:
        for key in ("title", "subtitle", "date"):
            km = re.search(rf'^{key}:\s*"?(.*?)"?\s*$', m.group(1), re.M)
            if km:
                out[key] = km.group(1)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", default=str(dt.date.today().year))
    ap.add_argument("--out", default=None, help="output zip (default climate-reports-<year>.zip)")
    args = ap.parse_args()
    year = args.year

    editions = sorted(p.name for p in (ROOT / "reports").iterdir()
                      if p.is_dir() and p.name.startswith(year))
    if not editions:
        print(f"No edition found for {year} in reports/", file=sys.stderr)
        return 1
    if not SITE.exists():
        print("_site/ not found: run `quarto render` first", file=sys.stderr)
        return 1

    name = f"climate-reports-{year}"
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / name
        for sub in ("pdf", "word", "html/reports", "data", "source"):
            (base / sub).mkdir(parents=True, exist_ok=True)
        if (SITE / "site_libs").exists():
            shutil.copytree(SITE / "site_libs", base / "html" / "site_libs")

        rows, missing = [], []
        for ed in editions:
            rendered = SITE / "reports" / ed
            fm = front_matter(ROOT / "reports" / ed / "index.qmd")
            files = {}
            for ext, folder in (("pdf", "pdf"), ("docx", "word")):
                src = rendered / f"index.{ext}"
                if src.exists():
                    shutil.copy2(src, base / folder / f"{ed}.{ext}")
                    files[ext] = f"{folder}/{ed}.{ext}"
                else:
                    missing.append(f"{ed}.{ext}")
            if rendered.exists():
                shutil.copytree(rendered, base / "html" / "reports" / ed,
                                ignore=shutil.ignore_patterns("*.pdf", "*.docx"))
                files["html"] = f"html/reports/{ed}/index.html"
            if (ROOT / "data" / ed).exists():
                shutil.copytree(ROOT / "data" / ed, base / "data" / ed)
            (base / "source" / ed).mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / "reports" / ed / "index.qmd", base / "source" / ed / "index.qmd")
            fetched = ""
            mf = ROOT / "data" / ed / "manifest.json"
            if mf.exists():
                fetched = json.loads(mf.read_text(encoding="utf-8")).get("fetched_at", "")
            rows.append({"edition": ed, "title": fm.get("title", ""), "subtitle": fm.get("subtitle", ""),
                         "date": fm.get("date", ""), "data_fetched_at": fetched,
                         "pdf": files.get("pdf", ""), "word": files.get("docx", ""),
                         "html": files.get("html", "")})

        # Landing page for the offline HTML copy
        items = "\n".join(f'<li><a href="reports/{r["edition"]}/index.html">{r["edition"]}</a> — '
                          f'{r["title"]} {r["subtitle"]}</li>' for r in rows)
        (base / "html" / "index.html").write_text(
            f"<!doctype html><meta charset='utf-8'><title>{name}</title>"
            f"<h1>Climate reports {year}</h1><ul>{items}</ul>", encoding="utf-8")

        with (base / "MANIFEST.csv").open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)

        created = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        (base / "README.txt").write_text(
            f"Climate reports — archive {year}\nCreated {created}\n"
            f"Editions: {', '.join(editions)}\n\n"
            "pdf/ and word/: the reports as published\n"
            "html/index.html: open in a browser for the web version\n"
            "data/: exact data snapshot used by each edition (WMO State of the Climate Hub)\n"
            "source/: Quarto source of each edition\n"
            "MANIFEST.csv: list of editions; SHA256SUMS.txt: file checksums\n", encoding="utf-8")

        sums = []
        for f in sorted(base.rglob("*")):
            if f.is_file():
                sums.append(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.relative_to(base).as_posix()}")
        (base / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")

        out = Path(args.out) if args.out else ROOT / f"{name}.zip"
        shutil.make_archive(str(out.with_suffix("")), "zip", root_dir=tmp, base_dir=name)

    print(f"Created {out.name}: {len(editions)} editions ({', '.join(editions)})")
    if missing:
        print(f"Not rendered (skipped): {', '.join(missing)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
