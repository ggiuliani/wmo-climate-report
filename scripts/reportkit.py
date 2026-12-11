"""Helpers used inside the Quarto report (charts, key figures, maps).

Kept outside the .qmd so that editors only see short, readable calls such as
    show_indicator("co2")
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import yaml
from IPython.display import HTML, Markdown, display

ROOT = Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((ROOT / "config" / "report.yml").read_text(encoding="utf-8"))

# Neutral, colour-blind-safe palette (Okabe-Ito + greys)
PALETTE = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00",
           "#56B4E9", "#F0E442", "#000000", "#999999", "#7F3C8D"]

plt.rcParams.update({
    "figure.figsize": (8, 3.8), "figure.dpi": 150, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.alpha": .25,
    "font.size": 9, "legend.frameon": False, "legend.fontsize": 7.5,
})


# --------------------------------------------------------------------------- data
@dataclass
class Indicator:
    slug: str
    meta: dict
    df: pd.DataFrame            # index = date, one column per dataset
    lower: pd.DataFrame         # lower bound of uncertainty (if any)
    upper: pd.DataFrame         # upper bound of uncertainty (if any)

    @property
    def series(self) -> list[str]:
        return list(self.df.columns)

    @property
    def ensemble(self) -> pd.Series:
        """Mean across datasets (simple, unweighted)."""
        return self.df.mean(axis=1, skipna=True).dropna()


def _parse_dates(values: pd.Series, frequency: str) -> pd.Index:
    v = values.astype(str)
    if frequency == "annual" and v.str.fullmatch(r"\d{4}").all():
        return pd.Index(v.astype(int), name="year")
    try:
        return pd.DatetimeIndex(pd.to_datetime(v), name="date")
    except (ValueError, TypeError):
        return pd.Index(v, name="date")


def load(edition: str, slug: str) -> Indicator:
    raw = json.loads((ROOT / "data" / edition / f"{slug}.json").read_text(encoding="utf-8"))
    src = raw["option"]["dataset"]["source"]
    table = pd.DataFrame(src[1:], columns=src[0])
    xcol = table.columns[0]
    table.index = _parse_dates(table.pop(xcol), raw.get("frequency", ""))
    table = table.apply(pd.to_numeric, errors="coerce")
    base = [c for c in table.columns if "__" not in c]
    lower = pd.DataFrame(index=table.index)
    upper = pd.DataFrame(index=table.index)
    for c in base:
        if f"{c}__lower" in table and f"{c}__band" in table:
            lower[c] = table[f"{c}__lower"]
            upper[c] = table[f"{c}__lower"] + table[f"{c}__band"]
    meta = {k: v for k, v in raw.items() if k != "option"}
    return Indicator(slug, meta, table[base], lower, upper)


def manifest(edition: str) -> dict:
    return json.loads((ROOT / "data" / edition / "manifest.json").read_text(encoding="utf-8"))


def previous_edition(edition: str) -> str | None:
    eds = sorted(p.name for p in (ROOT / "data").iterdir() if p.is_dir() and p.name < edition)
    return eds[-1] if eds else None


# --------------------------------------------------------------------------- figures
def key_figures(ind: Indicator) -> dict:
    s = ind.ensemble
    if s.empty:
        return {}
    last_x, last = s.index[-1], s.iloc[-1]
    prev = s.iloc[-2] if len(s) > 1 else None
    rank = int((s >= last).sum())  # 1 = highest on record
    return {
        "indicator": ind.meta.get("title", ind.slug),
        "latest period": str(last_x.date() if hasattr(last_x, "date") else last_x),
        "value": f"{last:,.2f} {ind.meta.get('unit', '')}".strip(),
        "change vs previous": "" if prev is None else f"{last - prev:+,.2f}",
        "rank (1 = highest)": f"{rank} of {len(s)}",
        "datasets": len(ind.series),
    }


def headline_table(edition: str) -> pd.DataFrame:
    """One row per topic that declares a `headline` chart (Summary table)."""
    rows = []
    for tp in CFG["topics"]:
        if tp.get("headline"):
            try:
                kf = key_figures(load(edition, tp["headline"]))
            except FileNotFoundError:
                continue
            rows.append({"topic": tp["title"], **{k: v for k, v in kf.items() if k != "indicator"}})
    return pd.DataFrame(rows)


def topic(topic_id: str) -> dict:
    return next(tp for tp in CFG["topics"] if tp["id"] == topic_id)


def plot(ind: Indicator, ax=None):
    ax = ax or plt.subplots()[1]
    for i, col in enumerate(ind.series):
        color = PALETTE[i % len(PALETTE)]
        s = ind.df[col].dropna()
        ax.plot(s.index, s.values, lw=1.2, color=color, label=col)
        if col in ind.lower:
            lo, hi = ind.lower[col], ind.upper[col]
            ok = lo.notna() & hi.notna()
            ax.fill_between(lo.index[ok], lo[ok], hi[ok], color=color, alpha=.15, lw=0)
    ax.set_ylabel(ind.meta.get("unit", ""))
    if ind.df.index.dtype.kind == "i":           # annual: whole years on the axis
        from matplotlib.ticker import MaxNLocator
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.set_title(f"{ind.meta.get('description', '')}\n"
                 f"Source: {ind.meta.get('source', '')} · WMO State of the Climate Hub",
                 loc="left", fontsize=8, color="#444")
    if len(ind.series) > 1:
        ax.legend(ncol=min(5, len(ind.series)), loc="upper left", bbox_to_anchor=(0, -0.08))
    return ax


def show_indicator(edition: str, slug: str, interactive: bool = False) -> None:
    """Static chart (all formats) + optional official interactive chart (HTML)."""
    try:
        ind = load(edition, slug)
    except FileNotFoundError:
        display(Markdown(f"> **Data for `{slug}` not available in edition {edition}.**"))
        return
    try:
        plot(ind)
        plt.show()
    except Exception as exc:  # unusual chart types (annual cycles, forecasts…)
        display(Markdown(f"> Chart could not be drawn ({exc}); see the official chart below."))
    page = f"{CFG['services']['chart_page']}/{slug}"
    if interactive:
        display(HTML(f'<iframe src="{page}" width="100%" height="460" '
                     f'style="border:0" loading="lazy" title="{ind.meta.get("title")}"></iframe>'))
    kf = key_figures(ind)
    if kf:
        display(Markdown(
            f"**Latest ({kf['latest period']}):** {kf['value']} · change {kf['change vs previous']} · "
            f"rank {kf['rank (1 = highest)']} · [interactive chart]({page}) · "
            f"[download data]({ind.meta.get('data_url')})"))


def show_topic(edition: str, topic_id: str) -> None:
    """All charts of one topic (e.g. "co2"), each with a figure caption."""
    tp = topic(topic_id)
    for slug in tp["charts"]:
        try:
            title = load(edition, slug).meta.get("title", slug)
        except FileNotFoundError:
            title = slug
        display(Markdown(f"**{title}**"))
        show_indicator(edition, slug, interactive=tp.get("interactive", False))


# --------------------------------------------------------------------------- maps
def mapx_url(view_id: str) -> str:
    s = CFG["services"]
    return (f"{s['mapx_static']}?project={s['mapx_project']}&views={view_id}"
            "&closePanels=true&hidePrivacyModal=true&theme=classic_light"
            "&n=85&s=-60&e=180&w=-180&language=en")


def show_map(view_id: str, title: str, height: int = 480) -> None:
    """Interactive MapX map (HTML output only)."""
    display(HTML(f'<iframe src="{mapx_url(view_id)}" width="100%" height="{height}" '
                 f'style="border:0" loading="lazy" title="{title}"></iframe>'))


def show_map_static(edition: str, view_id: str, title: str) -> None:
    """Screenshot taken by scripts/capture_maps.py (PDF / Word output)."""
    png = ROOT / "data" / edition / "maps" / f"{view_id}.png"
    if png.exists():
        # path relative to reports/<edition>/index.qmd
        display(Markdown(f"![{title}](../../{png.relative_to(ROOT).as_posix()})"))
    else:
        display(Markdown(f"*Static map not captured — [open the interactive map]({mapx_url(view_id)}).*"))


def show_maps(edition: str, group: str, static: bool = False) -> None:
    """All maps of a group in config/report.yml (`patterns`, `events`)."""
    for mp in CFG.get("maps", {}).get(group, []):
        display(Markdown(f"**{mp['title']}**"))
        if static:
            show_map_static(edition, mp["id"], mp["title"])
        else:
            show_map(mp["id"], mp["title"])


def all_maps() -> list[dict]:
    return [mp for group in CFG.get("maps", {}).values() for mp in group]


def contributors_md() -> str:
    c = CFG.get("contributors", {})
    out = []
    for key, label in [("lead_authors", "Lead authors"), ("contributing_authors", "Contributing authors"),
                       ("data_providers", "Data providers")]:
        if c.get(key):
            out.append(f"**{label}:** " + "; ".join(c[key]))
    return "\n\n".join(out)
