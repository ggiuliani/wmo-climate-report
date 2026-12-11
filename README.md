# Automated climate indicator report (Quarto + GitHub)

Monthly report populated automatically from the data services behind the
[WMO State of the Climate Hub](https://climatedata.wmo.unepgrid.ch):

| What | Service used | In the report |
|---|---|---|
| Indicator charts (36 series: GHGs, temperature, ocean, sea ice, glaciers, ENSO, EEI…) | `https://graphs.wmo.unepgrid.ch/api/charts` (catalogue) and `/api/charts/<slug>` (data + metadata, JSON) | static charts (HTML + PDF), key figures, link to the official interactive chart |
| Maps (temperature anomaly & rank, precipitation, extreme events) | MapX project `MX-HLV-NCE-TIW-OFT-AC0`, embedded via `app.mapx.org/static.html?project=…&views=<view id>` | interactive map (HTML), screenshot (PDF) |

> These endpoints are what the Hub's own pages use; they are not (yet) documented as a public
> API, so they may change. `fetch_data.py` reports any indicator that disappears.

## Repository layout

```
config/report.yml              ← what goes in the report (indicators, maps, title)
templates/report-template.qmd  ← structure of every edition (sections + EDITOR text blocks)
reports/<YYYY-MM>/index.qmd    ← one folder per edition (created automatically, then edited)
data/<YYYY-MM>/                ← frozen data snapshot of that edition (+ manifest with hashes)
scripts/fetch_data.py          ← downloads the snapshot
scripts/new_edition.py         ← creates a new edition from the template
scripts/capture_maps.py        ← PNG screenshots of the maps for the PDF
scripts/reportkit.py           ← chart / table / map helpers used by the template
scripts/build_archive.py       ← packages all editions of a year into one zip
templates/reference.docx       ← Word styles (fonts, colours, headings) for the .docx export
index.qmd                      ← archive page listing all editions
.github/workflows/             ← quarto-publish.yml, draft-edition.yml (monthly), archive-year.yml
```

## Report structure (template)

Follows the WMO **State of the Global Climate 2025** (WMO-No. 1391,
<https://library.wmo.int/idurl/4/69807>):

| Chapter | Content in this template |
|---|---|
| Scope | editor text + automatic data-snapshot note |
| Summary | editor key messages + automatic key-indicators table (latest value, change, rank) |
| 1 Key indicators | 1.1 Atmospheric carbon dioxide · 1.2 Global mean near-surface temperature · 1.3 Ocean heat content · 1.4 Global mean sea level · 1.5 Ocean pH · 1.6 Glacier mass balance · 1.7 Sea-ice extent · 1.8 Earth's energy imbalance — each with an editor *headline* box, narrative and automatic charts |
| 2 Climate drivers | 2.1 El Niño-Southern Oscillation · 2.2 Indian Ocean Dipole |
| 3 Global patterns of temperature and precipitation | MapX maps (temperature anomaly & rank, precipitation anomaly) + editor text |
| 4 High-impact weather and climate events | editor text by hazard + MapX extreme-events maps |
| 5 Case study | editor chapter (WMO 2025: climate and heat impacts on health) |
| Datasets and methods | automatic table of series, download and API links |
| Contributors | from `contributors:` in `config/report.yml` + data credits and map disclaimer |
| Endnotes | footnotes written as `^[...]` anywhere in the text |

Which charts appear in each sub-chapter is set under `topics:` in `config/report.yml`;
maps under `maps: patterns / events`. Editions can be monthly (`2026-12`) or annual (`2026`).

## Monthly workflow

1. **1st of the month** — *Draft new edition* runs: fetches data, captures maps, creates
   `reports/<edition>/index.qmd` and opens a **pull request**.
2. **Authors** fill in the blocks marked `EDITOR` (on github.com or in a browser editor).
   Every push renders a preview, downloadable from the PR checks.
3. **Reviewer** approves → merge.
4. *Quarto Publish* renders HTML, PDF and Word, pushes the site to the **gh-pages** branch, and creates the
   release **`edition-<YYYY-MM>`** with the PDF and a zip of the data snapshot.

Archiving guarantees: data snapshots and `_freeze/` are committed (past editions are never
recomputed), releases are never overwritten, and git history keeps every text change.

## Export formats

Every edition is rendered in three formats from the same source:

| Format | Engine | Where to get it |
|---|---|---|
| HTML | Quarto | the website (interactive charts and maps) |
| PDF | Quarto + Typst | **Download PDF** button on each report page, and the edition's release |
| Word (.docx) | Quarto + Pandoc | **Download Word** button on each report page, and the edition's release |

In PDF and Word, maps are the PNG screenshots taken by `capture_maps.py`. To change the
look of the Word file, open `templates/reference.docx` in Word, modify the *styles* (Heading 1,
Body Text, Title…), save, and commit. Word fills in the table of contents when the file is
opened (accept the "update fields" prompt).

## Yearly archive

On the website's archive page, **Create a yearly archive** opens the *Create yearly archive*
workflow on GitHub (maintainers only): **Run workflow** → enter the year → run. It renders all
editions of that year and publishes `climate-reports-<year>.zip` as the release
`archive-<year>`, which the **Download archive <year>** button then serves. Contents:

```
climate-reports-2026/
  README.txt  MANIFEST.csv  SHA256SUMS.txt
  pdf/2026-11.pdf …      word/2026-11.docx …
  html/index.html        (offline copy of the web version)
  data/2026-11/ …        (exact data snapshots)
  source/2026-11/index.qmd …
```

The workflow also runs automatically every 15 January for the previous year. An existing
archive is not overwritten unless *replace* is ticked. Locally:
`quarto render && python scripts/build_archive.py --year 2026`.

For long-term preservation with a DOI, switch on the Zenodo–GitHub integration for this
repository: each release (edition or yearly archive) is then deposited on Zenodo.

## Setup (once)

Publishing follows the same approach as
[LivingEarthLab/le_handbook](https://github.com/LivingEarthLab/le_handbook): the
*Quarto Publish* workflow renders the site and pushes it to the `gh-pages` branch.

1. *Settings → Pages → Build and deployment*: Source **Deploy from a branch**,
   branch **gh-pages**, folder **/ (root)**.
2. *Settings → Actions → General → Workflow permissions*: **Read and write permissions**, and
   tick **Allow GitHub Actions to create and approve pull requests** (for monthly drafts).
3. *Actions → Draft new edition → Run workflow* to create the first edition; merge its pull
   request and the site is published at <https://ggiuliani.github.io/wmo-climate-report/>.

Workflows: `quarto-publish.yml` (every push to `main`; render-only preview on pull requests),
`draft-edition.yml` (monthly), `archive-year.yml` (yearly archive button).

Pull requests opened by the *Draft new edition* bot do not start other workflows (a GitHub
rule); the preview runs as soon as an author pushes an edit to the pull request.

## Local use

```bash
pip install -r requirements.txt          # + Quarto ≥ 1.4 (https://quarto.org)
python scripts/fetch_data.py --list      # available indicators
python scripts/fetch_data.py --edition 2026-12
python scripts/new_edition.py --edition 2026-12
quarto preview reports/2026-12/index.qmd
```

## Adding content

- **Another chart in a sub-chapter**: add its slug to that topic's `charts:` list in
  `config/report.yml` (`headline:` sets the chart used in the Summary table;
  `interactive: true` also embeds the official interactive chart in the HTML).
- **Another map**: add a MapX view id under `maps: patterns` or `maps: events`. Map layers
  whose title contains a year may get new ids each year — check the MapX project.
- **New sub-chapter**: add a topic to `config/report.yml`, then a heading and
  `show_topic(edition, "<id>")` to the template.
- **Figure in the case study**: put the image next to the edition's `index.qmd` and write
  `![Caption](figure.png)`.

## Notes

- Key figures use the unweighted mean of the datasets available for an indicator; the last
  year can be partial (e.g. January–September) exactly as published by the Hub.
- Reuse of the data is subject to [WMO's copyright terms](https://wmo.int/copyright) and to
  each original dataset's licence.
