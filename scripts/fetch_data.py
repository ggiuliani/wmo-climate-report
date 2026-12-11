#!/usr/bin/env python3
"""Download a frozen snapshot of the WMO State of the Climate Hub indicators.

For each chart slug listed in config/report.yml this script saves, under
data/<edition>/:
    catalogue.json        full chart catalogue at fetch time
    <slug>.json           raw API answer (chart metadata + data)
    <slug>.csv            tidy table (date + one column per dataset)
    manifest.json         fetch time, source URLs and SHA-256 of every file

Snapshots are committed to git, so every past report can be rebuilt exactly.

Usage:
    python scripts/fetch_data.py                 # edition = config or current month
    python scripts/fetch_data.py --edition 2026-12
    python scripts/fetch_data.py --list          # print available chart slugs
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import sys
import time
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parents[1]
HEADERS = {"User-Agent": "quarto-climate-report (github actions)"}


def load_config() -> dict:
    return yaml.safe_load((ROOT / "config" / "report.yml").read_text(encoding="utf-8"))


def resolve_edition(cfg: dict, cli_edition: str | None) -> str:
    return cli_edition or cfg["report"].get("edition") or dt.date.today().strftime("%Y-%m")


def get_json(url: str, retries: int = 3) -> dict:
    for attempt in range(1, retries + 1):
        try:
            r = requests.get(url, headers=HEADERS, timeout=60)
            r.raise_for_status()
            return r.json()
        except requests.RequestException as exc:
            if attempt == retries:
                raise
            print(f"  retry {attempt} for {url}: {exc}", file=sys.stderr)
            time.sleep(5 * attempt)
    raise RuntimeError("unreachable")


def chart_to_rows(chart: dict) -> list[list]:
    """The API returns an ECharts option; data sits in option.dataset.source
    as [header, row, row, ...]. Columns ending in __lower / __band hold the
    uncertainty band (lower bound and band width)."""
    source = (chart.get("option") or {}).get("dataset", {}).get("source") or []
    return source if source and isinstance(source[0], list) else []


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--edition", help="YYYY-MM (default: config or current month)")
    ap.add_argument("--list", action="store_true", help="list available chart slugs and exit")
    args = ap.parse_args()

    cfg = load_config()
    api = cfg["services"]["charts_api"].rstrip("/")
    catalogue = get_json(api)

    if args.list:
        for c in catalogue["charts"]:
            print(f"{c['slug']:42s} {c['frequency']:9s} {c['unit']:14s} {c['title']}")
        return 0

    edition = resolve_edition(cfg, args.edition)
    out = ROOT / "data" / edition
    out.mkdir(parents=True, exist_ok=True)
    (out / "catalogue.json").write_text(json.dumps(catalogue, indent=1, ensure_ascii=False), encoding="utf-8")

    known = {c["slug"] for c in catalogue["charts"]}
    slugs = list(dict.fromkeys(slug for tp in cfg["topics"] for slug in tp["charts"]))
    manifest = {
        "edition": edition,
        "fetched_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "source": api,
        "files": {},
        "missing": [],
    }

    for slug in slugs:
        if slug not in known:
            print(f"! {slug}: not in catalogue (renamed or removed?)", file=sys.stderr)
            manifest["missing"].append(slug)
            continue
        print(f"- {slug}")
        chart = get_json(f"{api}/{slug}")
        jpath = out / f"{slug}.json"
        jpath.write_text(json.dumps(chart, ensure_ascii=False), encoding="utf-8")
        rows = chart_to_rows(chart)
        cpath = out / f"{slug}.csv"
        with cpath.open("w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows(rows)
        manifest["files"][slug] = {
            "title": chart.get("title"),
            "api_url": f"{api}/{slug}",
            "data_url": chart.get("data_url"),
            "rows": max(len(rows) - 1, 0),
            "sha256_json": sha256(jpath),
        }

    (out / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {len(manifest['files'])} indicators to {out.relative_to(ROOT)}")
    if manifest["missing"]:
        print(f"Missing: {', '.join(manifest['missing'])}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
