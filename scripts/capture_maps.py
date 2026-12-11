#!/usr/bin/env python3
"""Take PNG screenshots of the MapX maps listed in config/report.yml, so the
PDF / Word versions of the report get static maps.

    pip install playwright && playwright install --with-deps chromium
    python scripts/capture_maps.py --edition 2026-12
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reportkit import CFG, ROOT, all_maps, mapx_url  # noqa: E402

from playwright.sync_api import sync_playwright  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--edition", default=CFG["report"].get("edition") or dt.date.today().strftime("%Y-%m"))
    ap.add_argument("--wait", type=int, default=12, help="seconds to let tiles load")
    args = ap.parse_args()

    out = ROOT / "data" / args.edition / "maps"
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1400, "height": 760}, device_scale_factor=1.5)
        for m in all_maps():
            print(f"- {m['id']}  {m['title']}")
            page.goto(mapx_url(m["id"]), wait_until="networkidle", timeout=90_000)
            page.wait_for_timeout(args.wait * 1000)
            page.screenshot(path=str(out / f"{m['id']}.png"))
        browser.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
