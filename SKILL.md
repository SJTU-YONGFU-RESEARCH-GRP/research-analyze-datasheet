---
name: research-analyze-datasheet
description: >-
  Process one semiconductor/component PDF datasheet into a rich multi-artifact
  dataset bundle under datasheets/<slug>/: verbatim datasheet.md, structured
  CSV/JSON exports (pins.csv, package.csv, specs.csv, specs.json, bom.csv,
  metadata.json, revision_history.csv), topic-specific Markdown docs
  (summary.md, application.md, functional.md, timing.md, layout.md), high-DPI
  cropped figures/tables, digitized plot datapoints (plot_data/*.csv), and a
  DATASHEETS.md index row. Mandatory multi-pass page-by-page audit and strict
  validation.
---

# research-analyze-datasheet — Extract full structured datasheet bundle

Turn a component datasheet PDF (e.g. `datasheets/ads8588s.pdf`) into a verified, verbatim, multi-format dataset directory under `datasheets/<slug>/` suitable for both **human engineering reference** and **automated dataset/ML/EDA workflows**.

**Do not stop after Pass 1.** Pass 2 (page-by-page text/symbol/table audit), Pass 3 (visual figure & plot-digitization QA), and strict validation (`validate_datasheet.py --strict`) are mandatory before declaring a datasheet complete.

## Prerequisites

Uses `python3` with `pymupdf` (`fitz`), `pdfplumber`, `numpy`, `scipy`, `matplotlib`, `Pillow`, and `pandas`. Check availability before running scripts:

```bash
python3 -c "import fitz, pdfplumber, numpy, scipy, matplotlib, PIL, pandas; print('OK')"
```

## Output Layout

For a datasheet at `{repo}/datasheets/<slug>.pdf`:

```text
datasheets/
├── DATASHEETS.md                      # Master index (one row per analyzed datasheet)
└── <slug>/                            # Lowercase slug from part number / PDF basename
    ├── README.md                      # Default GitHub folder landing page (navigation, badges, fidelity status)
    ├── datasheet.pdf                  # Original PDF (regular file, not symlink)
    ├── datasheet.md                   # Exact verbatim wording + section hierarchy + tables + figures + LaTeX equations
    ├── summary.md                     # Quick-start engineering digest, headline specs, family comparison
    ├── application.md                 # Typical applications, worked design equations, external circuits, BOM
    ├── functional.md                  # Architecture, functional modes, pin-strap/truth tables, protocols, registers
    ├── timing.md                      # Timing requirements & switching specs linked to timing diagrams
    ├── layout.md                      # Power-supply recommendations, decoupling rules, PCB layout guidelines
    ├── metadata.json                  # Part metadata, doc ID, revision, status, vendor, package, key specs
    ├── specs.json                     # Structured electrical/thermal/ESD/timing specs w/ conditions & footnotes
    ├── specs.csv                      # Flattened parametric spec table (one row per spec condition)
    ├── pins.csv                       # Complete pinout & packaging table (multifunction, type, domain, desc)
    ├── package.csv                    # Orderable part numbers, package code, body size, temp range, reel/MSL
    ├── bom.csv                        # Recommended external/decoupling/filter components (value, dielectric, role)
    ├── revision_history.csv           # Structured revision log (rev, date, page, change_summary)
    ├── audit_manifest.json            # Per-page inventory (text, tables, figures, equations, warnings)
    ├── figures/
    │   ├── figure_XX.png              # Clean high-DPI crops (pinout, block diagrams, timing, plots, layouts, mechanical)
    │   ├── figures_manifest.json      # Figure ID, title, page, type, bbox, global_conditions, annotations
    │   └── audit_pages/               # Optional full-page renders for visual QA
    ├── plot_data/
    │   ├── figure_XX_data.csv         # Digitized datapoints (x, y, series) from quantitative curves/histograms
    │   ├── figure_XX_verify.png       # Overlay image verifying digitized points lie on source curve
    │   └── plot_data_manifest.json    # Axes, units, limits, scale, digitization uncertainty, source figure
    └── tables/
        ├── table_XX.png               # Caption-aligned table crop for visual QA
        ├── table_XX.csv               # Structured cells
        ├── table_XX.md                # Markdown table + attached conditions & footnotes
        └── tables_manifest.json       # Table ID, title, page span, continued_from, needs_manual_review
```

Detailed column schemas and JSON formats live in [reference.md](reference.md), and the usage guide explaining every file (including extended packaging, equation, design-rule, and ML/RAG exports) lives in [README.md](README.md).

## Helper Scripts

All helper scripts live under `.agents/skills/research-analyze-datasheet/scripts/`:

```bash
SKILL=.agents/skills/research-analyze-datasheet

# One-shot pipeline runner (scaffold -> audit -> extract_figures -> build_datasheet_md -> verify_fidelity -> validate -> check_backfill -> scorecard)
bash "$SKILL/scripts/run_pipeline.sh" datasheets/<slug>.pdf datasheets

# Build clean human-readable datasheet.md from structured bundle exports (zero raw page dumps)
python3 "$SKILL/scripts/build_datasheet_md.py" datasheets/<slug>

# Note: if running scripts manually (outside run_pipeline.sh), run build_bundle_docs.py AFTER verify_fidelity.py
# so README.md badges show real verified metrics instead of "pending", and ensure tables/tables_manifest.json exists.

# Pass 0: Scaffold directory tree + move/copy PDF + generate audit_manifest.json
bash "$SKILL/scripts/scaffold_datasheet.sh" datasheets/<slug>.pdf datasheets
python3 "$SKILL/scripts/audit_datasheet.py" datasheets/<slug>/datasheet.pdf \
  --out datasheets/<slug>/audit_manifest.json

# Pass 1: Caption-anchored extraction of ALL numbered & key structural figures (never hardcoded grids)
python3 "$SKILL/scripts/extract_figures.py" datasheets/<slug>/datasheet.pdf datasheets/<slug>

# Optional: Render specific pages or high-DPI crops for visual QA / vector figures
python3 "$SKILL/scripts/render_page_clip.py" datasheets/<slug>/datasheet.pdf \
  --page 18 --dpi 250 --out datasheets/<slug>/figures/audit_pages/page_018.png

# Digitize a single-curve quantitative plot into CSV + verification overlay
python3 "$SKILL/scripts/digitize_plot.py" \
  datasheets/<slug>/figures/figure_15.png \
  --xlim -32768 32767 --ylim -0.5 0.5 \
  --xlabel "Codes (LSB) 2's Complement" \
  --ylabel "Differential Nonlinearity (LSB)" \
  --series "DNL" \
  --out datasheets/<slug>/plot_data/figure_15_data.csv \
  --verify-img datasheets/<slug>/plot_data/figure_15_verify.png

# Validation gate (run --strict before finishing)
python3 "$SKILL/scripts/validate_datasheet.py" datasheets/<slug> --strict

# Pass 4: Automated fidelity verification (cell-to-PDF reconciliation, pin count, crop edges, plot bounds)
python3 "$SKILL/scripts/verify_fidelity.py" datasheets/<slug>

# Pass 5: Check which prior datasheet bundles need backfill after a skill upgrade
python3 "$SKILL/scripts/check_backfill.py" datasheets
```

## Multi-Pass Workflow Checklist

Track every step before finishing:

- [ ] **Pass 0 — Scaffold & PDF Audit**: Create `datasheets/<slug>/`, run `audit_datasheet.py`, review page count, table/figure density, and TOC.
- [ ] **Pass 1 — Verbatim `datasheet.md` + Figures/Tables Capture**:
  - Extract section-by-section verbatim text preserving exact headings, conditions, test levels, and footnotes.
  - Crop all figures (pinout, block diagrams, timing diagrams, schematics, typical characteristic plots, PCB layouts, mechanical drawings) at high DPI from vector renders (never rely only on raw PDF raster xrefs).
  - Stitch multi-page continuation tables (`Electrical Characteristics (continued)`, `Pin Functions (continued)`) and record every table as `table_XX.png` + `.csv` + `.md`.
- [ ] **Pass 1b — Structured Exports & Topic Markdown Bundle**:
  - Populate `metadata.json`, `specs.json`, `specs.csv`, `pins.csv`, `package.csv`, `bom.csv`, `revision_history.csv`.
  - Write `summary.md`, `application.md`, `functional.md`, `timing.md`, `layout.md` following the templates in `templates/`.
  - Add/update the index row in `datasheets/DATASHEETS.md`.
- [ ] **Pass 1c — Quantitative Plot Digitization (`plot_data/`)**:
  - For every quantitative curve/histogram in Typical Characteristics (or performance curves elsewhere in the datasheet), digitize `(x, y, series)` datapoints into `plot_data/figure_XX_data.csv` with a `figure_XX_verify.png` overlay.
  - For multi-series plots, extract each series separately (color masking or manual/scripted segmentation) and log `xlim`, `ylim`, `scale`, `axes/units`, and estimated pixel digitization uncertainty in `plot_data_manifest.json`.
- [ ] **Pass 2 — Page-by-Page Text, Symbol & Table Audit (mandatory)**:
  - Walk every page of `datasheet.pdf` against `datasheet.md` and `tables/`.
  - Fix PDF glyph/font corruption common in vendor datasheets:
    - `1 M:` / `kü` → `1 MΩ` / `kΩ`
    - `qC` / `°C` corrupted axis labels → `°C`
    - `P F` / `uF` → `µF`
    - Broken math equations (fractions, subscripts, superscripts, `×`, `π`) → verify visually on rendered page and transcribe as clean LaTeX.
  - Confirm global test-condition headers (e.g. `TA = –40°C to +125°C, AVDD = 4.75 V to 5.25 V`) and footnotes `(1)…(N)` stay attached to every spec table and JSON/CSV export.
  - Log one bullet per page in the `Pass 2 Audit Log` section of `datasheet.md`.
- [ ] **Pass 3 — Visual QA for Figures, Layouts & Plot Overlays (mandatory)**:
  - Open cropped PNGs in `figures/` to ensure multi-panel pages (e.g. 6 curves/page) are cleanly split and matched to the exact caption below/above each plot.
  - Visually inspect every `plot_data/*_verify.png` overlay to confirm digitized points track the source curve (no legend boxes, gridlines, or border strokes traced as data).
  - Run `python3 "$SKILL/scripts/validate_datasheet.py" datasheets/<slug> --strict` and resolve all errors.
- [ ] **Pass 4 — Automated Fidelity Verification (mandatory)**:
  - Run `python3 "$SKILL/scripts/verify_fidelity.py" datasheets/<slug>` to emit `fidelity_report.json`.
  - Confirm `pins.csv` count == package pin count (0 duplicates, 0 unmatched names), `specs.csv` numeric cells reconcile against their cited PDF pages, `figures/*.png` have no clipped dark axis edges, and all `plot_data/*.csv` values lie inside `[xlim, ylim]` with matching `*_verify.png` overlays.
- [ ] **Pass 5 — Skill Evolution & Backfill (RSI Loop)**:
  - Record `"skill_version"` in `datasheets/<slug>/metadata.json` matching the current version in [CHANGELOG.md](CHANGELOG.md).
  - If this datasheet revealed a **new output type** (e.g. `registers.json`, `mechanical_dims.csv`, `timing_constraints.csv`), a new **glyph-corruption pattern**, a **table quirk**, or a **script bug**:
    1. Update `SKILL.md`, `reference.md`, `README.md`, templates, and scripts/validators (`audit_datasheet.py`, `validate_datasheet.py`, `verify_fidelity.py`).
    2. Bump `Current version` and append a row to [CHANGELOG.md](CHANGELOG.md) noting the triggering datasheet and whether backfill is required.
    3. Run `python3 "$SKILL/scripts/scorecard.py" datasheets --baseline datasheets/scorecard.json --out datasheets/scorecard.json` as a regression gate (keep only if score improves or stays flat with zero regressions).
    4. Run `python3 "$SKILL/scripts/check_backfill.py" datasheets` and **reprocess stale prior datasheets** (re-running validation + `verify_fidelity.py`, then updating their `skill_version`).

## Datasheet Extraction Principles

1. **Verbatim first, structured second:** `datasheet.md` is the authoritative exact transcription of wording, units, conditions, and footnotes. Structured files (`specs.csv`, `specs.json`, `pins.csv`, `bom.csv`, `plot_data/*.csv`) derive strictly from verified values — never invent or silently drop missing cells (use empty string or `null`, never fabricate).
2. **Preserve test conditions & test levels:** A spec value without `test_conditions`, `test_level` (e.g., TI `A` / `B` / `C`), and `footnotes` is incomplete.
3. **Never drop vector content or use hardcoded figure grids:** Block diagrams, pinouts, timing diagrams, schematics, and PCB layouts are frequently vector paths — always run `scripts/extract_figures.py` (caption-anchored) rather than ad-hoc grid coordinates. Pass 4 verifies both `extracted_numbered == pdf_numbered` and caption identity inside each crop bbox.
4. **Separate datasheet facts from engineering notes:** In `summary.md` and `application.md`, clearly mark any derived calculation or checklist item that is not verbatim from the vendor PDF.
5. **UTF-8 & clean GFM:** All Markdown and CSV files must be valid UTF-8. Use Unicode symbols (`Ω`, `µ`, `°C`, `±`, `→`, `×`) in prose/tables and reserve `$...$` / `$$...$$` for multi-term equations.
6. **Optional sections / legal boilerplate:** Retain Sections such as `Mechanical, Packaging, and Orderable Information` in `package.csv` + cropped mechanical outline PNGs in `figures/`, and preserve key disclaimers/ESD cautions verbatim at the end of `datasheet.md`.

## Templates & Reference

- Schemas for every CSV/JSON/Markdown deliverable: [reference.md](reference.md)
- Templates:
  - [templates/datasheet.md](templates/datasheet.md)
  - [templates/application.md](templates/application.md)
  - [templates/timing.md](templates/timing.md)
  - [templates/layout.md](templates/layout.md)
  - [templates/DATASHEETS.md](templates/DATASHEETS.md)
