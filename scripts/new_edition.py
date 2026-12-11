#!/usr/bin/env python3
"""Create reports/<edition>/index.qmd from templates/report-template.qmd.

An existing edition is never overwritten (its text may have been edited by
hand), unless --force is given.

    python scripts/new_edition.py --edition 2026-12
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    cfg = yaml.safe_load((ROOT / "config" / "report.yml").read_text(encoding="utf-8"))
    ap = argparse.ArgumentParser()
    ap.add_argument("--edition", default=cfg["report"].get("edition") or dt.date.today().strftime("%Y-%m"))
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    target = ROOT / "reports" / args.edition / "index.qmd"
    if target.exists() and not args.force:
        print(f"{target.relative_to(ROOT)} exists, keeping it")
        return 0
    parts = args.edition.split("-")
    if len(parts) == 2:          # monthly update: "2026-12" → "Update — December 2026"
        label = "Update — " + dt.date(int(parts[0]), int(parts[1]), 1).strftime("%B %Y")
    else:                        # annual statement: "2026"
        label = f"Annual statement {parts[0]}"
    text = (ROOT / "templates" / "report-template.qmd").read_text(encoding="utf-8")
    text = (text.replace("{{EDITION}}", args.edition)
                .replace("{{EDITION_LABEL}}", label)
                .replace("{{DATE}}", dt.date.today().isoformat())
                .replace("{{TITLE}}", cfg["report"]["title"])
                .replace("{{AUTHOR}}", cfg["report"]["author"]))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    print(f"created {target.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
