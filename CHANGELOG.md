# `research-analyze-datasheet` — Skill Changelog & Learnings (RSI Log)

Current version: **`1.5.0`**

Whenever a new datasheet reveals an uncaptured output type, recurring PDF glyph glitch, table layout quirk, or script bug:
1. Bump the version below (minor bump for new artifact/column, patch for bugfix/glyph rule).
2. Update `SKILL.md`, `reference.md`, `README.md`, and scripts/validators.
3. Mark `backfill_needed: yes` if prior `datasheets/<slug>/` bundles should be reprocessed.
4. Run `python3 scripts/check_backfill.py datasheets` to list stale bundles and backfill them.

| Version | Date | Source Datasheet | Learning / Change | Backfill Needed |
| --- | --- | --- | --- | --- |
| `1.5.0` | 2026-12-23 | `ref5025` | Hardened `build_bundle_docs.py` (filters dead optional links, uses `lightgrey` badge when `fidelity_report.json` is missing instead of `brightgreen` `pending`, counts section-numbered `Figure X-Y` captions, emits `Digitized Curves` table); tightened `digitize_plot.py` plot-box detection (`gray < 40`, `density > 0.55` before fallback) + 4 px border inset + vertical gridline suppression; prevented `extract_figures.py` `IndexError` on datasheets with only section-numbered `Figure X-Y` captions. | no (optional README refresh only) |
| `1.4.0` | 2026-12-22 | `ads8588s` | Added deterministic `scripts/build_bundle_docs.py` (eliminates run-to-run variance across `README.md` and topic Markdown docs), fixed unnumbered figure sort order to `(page, id)` in `extract_figures.py`, and wired both into `run_pipeline.sh`. | yes (for bundles < `1.4.0`) |
| `1.3.0` | 2026-12-22 | `ads8588s` | Added reusable `scripts/build_datasheet_md.py` (human-readable Markdown, zero raw page dumps) and one-shot `scripts/run_pipeline.sh` runner; banned raw `### Page N` code-fence dumps in `validate_datasheet.py`; fixed premature loop `break` skipping mechanical pages `pp. 59–61` in `extract_figures.py`. | yes (for bundles < `1.3.0`) |
| `1.2.2` | 2026-12-22 | `ads8588s` | Replaced remaining hardcoded bbox for `figure_00_simplified_block.png` (and `figure_functional_block.png`) in `extract_figures.py` with dynamic heading + vector drawing bounds. | yes (for bundles < `1.2.2`) |
| `1.2.1` | 2026-12-22 | `ads8588s` | Hardened `verify_fidelity.py` to assert exact figure completeness (`extracted_numbered == pdf_numbered`) and caption-identity inside every crop's PDF `bbox_pdf_pt`; banned hardcoded grid crops in `SKILL.md`. | no (re-run check only) |
| `1.2.0` | 2026-12-22 | `ads8588s` | Replaced hardcoded figure grid crops with caption-anchored `scripts/extract_figures.py` (`90/90` numbered figures extracted, restoring `Fig. 53–71` and fixing the `Fig. 34–36` numbering shift); made bundle `README.md` mandatory in `validate_datasheet.py`. | yes (for bundles < `1.2.0`) |
| `1.1.0` | 2026-12-22 | `ads8588s` | Added Pass 4 (`verify_fidelity.py` + `fidelity_report.json`), Pass 5 RSI loop (`CHANGELOG.md` + `check_backfill.py`), fixed `digitize_plot.py` inverted y-axis `map_coord` bug, added extended exports (`tape_reel.csv`, `tray.csv`, `family.csv`, `modes.csv`, `plot_stats.csv`, `equations.*`, `design_rules.json`, `transfer_function.json`, `related_docs.csv`, `chunks.jsonl`), and documented model matrix in `README.md`. | yes (for bundles < `1.1.0`) |
| `1.0.0` | 2026-12-22 | `ads8588s` | Initial skill release: multi-pass workflow, core markdown docs, CSV/JSON exports, high-DPI figure/table crops, `digitize_plot.py`, and `validate_datasheet.py`. | — |
