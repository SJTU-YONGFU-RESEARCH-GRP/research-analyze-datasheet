# Datasheet Bundle — File Usage Guide

Every folder under `datasheets/<slug>/` is designed to serve **five audiences** from a single verified extraction:
- **Engineers (reading & review)** → Markdown docs + high-DPI figures
- **PCB / Hardware / EDA** → Pinout, packaging, BOM, layout, mechanical & design-rule exports
- **Firmware / FPGA / Modeling** → Timing bounds, modes/truth tables, registers, equations, transfer functions
- **Dataset / Analytics / QA** → Flat CSVs, JSON manifests, digitized plot datapoints, provenance
- **RAG / LLM Evaluation** → Section-aware chunks and grounded Q&A pairs

Below is what each file contains, whether it is always generated (**Core**) or added when applicable (**Extended / Optional**), how to use it, and the **model/tool type** used to produce it.

---

## 0. Model & Tool Matrix (Processing Engine)

Each artifact in a datasheet bundle uses the lightest reliable tool for the job — combining deterministic Python scripts with LLM reasoning/vision only where needed:

| Engine / Model Type | Examples | Used For |
| --- | --- | --- |
| **Deterministic Script** (no LLM) | `fitz` (PyMuPDF), `pdfplumber`, `Pillow`, `numpy`, `audit_datasheet.py`, `render_page_clip.py`, `validate_datasheet.py` | Copying PDF, raw text extraction, high-DPI figure/table crops, glyph-warning detection, CSV/JSON/link validation, `chunks.jsonl` splitting. |
| **Vision / Multimodal LLM** | e.g., Gemini Helium (used for the `ads8588s` run) | Reading broken math equations from rendered pages, inspecting cropped figures/layouts/schematics, verifying `plot_data/*_verify.png` overlays, correcting corrupted symbols (`Ω`, `µ`, `°C`). |
| **High-Accuracy Reasoning LLM** | e.g., Gemini Helium / Pro-class model | Structured transcription of dense tables with footnotes & global conditions (`specs.csv`, `specs.json`, `pins.csv`, `modes.csv`, `registers.*`), rule extraction (`design_rules.json`), and Pass 2 page-by-page auditing. |
| **Fast / Lightweight Text LLM** | Flash / Flash-Lite class model | Condensing `summary.md`, organizing `application.md` / `layout.md` prose from verified text, drafting `qa_pairs.jsonl`, classifying `related_docs.csv`. |
| **Image-Processing Digitizer** (+ Vision QA) | `digitize_plot.py` (`Pillow` + `numpy`) | Tracing `(x, y)` datapoints from quantitative plots (`plot_data/*.csv`) with axis-frame cropping and RGB color masking, followed by multimodal visual QA on `*_verify.png`. |

> **Provenance note:** Record the exact model and tool versions used for each run (for the `ads8588s` bundle: **Gemini Helium** multimodal agent + deterministic Python scripts `fitz`, `Pillow`, `numpy`, `matplotlib`).

---

## 1. Core Markdown Docs (Human-Readable)

| File | Tier | Contains | Best Used For |
| --- | --- | --- | --- |
| `datasheet.pdf` | Core | Original vendor PDF (regular file, not symlink). | Ground-truth source for auditing and legal/compliance checks. |
| `datasheet.md` | Core | Exact verbatim extraction in original section order: text, tables, footnotes, conditions, LaTeX equations, embedded `figures/*.png`, and Pass 2/3 audit logs. | Full-text search, diffing revisions, exact wording lookup, and authoritative reading. |
| `summary.md` | Core | Concise engineering digest: headline specs, pros/trade-offs, device family comparison, quick-start checklist, and links to all sibling files. | Fast part selection and onboarding before diving into 60+ pages. |
| `application.md` | Core | Typical application circuits, design requirements, worked sizing equations, external component summary, and reference/protection notes. | System architecture design, front-end sizing, and BOM review. |
| `functional.md` | Core | Block diagrams, operating modes, pin-strap/truth tables, digital interface protocols (parallel/serial/byte/SPI/I2C), data formats, and register map notes. | Behavioral modeling, software architecture, and protocol debugging. |
| `timing.md` | Core | All timing requirements and switching characteristics grouped by mode, linked to timing diagram PNGs. | MCU/FPGA interface bring-up and bus timing closure. |
| `layout.md` | Core | Power-supply recommendations, decoupling matrix, grounding/partitioning rules, and top/bottom PCB layout examples. | Schematic capture, PCB placement/routing, and DFM review. |
| `equations.md` | Extended | Every inline and numbered formula rendered in LaTeX with variable definitions, units, and worked examples. | Quick formula lookup, Python modeling, and design calculations. |

---

## 2. Core Structured Data (CSV & JSON)

| File | Tier | Contains | Best Used For |
| --- | --- | --- | --- |
| `metadata.json` | Core | Part number, family, vendor, doc ID, revision, dates, status, package list, headline specs, applications, and `skill_version` (used by `check_backfill.py`). | Dataset indexing, filtering parts by spec, catalog dashboards, and RSI backfill tracking. |
| `specs.json` | Core | Hierarchical electrical/thermal/ESD/timing specifications with global headers, per-row test conditions, test levels (`A/B/C`), and footnotes. | Programmatic spec checks, LLM tool use, and cross-vendor comparison. |
| `specs.csv` | Core | Flattened one-row-per-spec-condition table derived from `specs.json`. | Pandas/SQL analysis, spreadsheets, and multi-part spec comparison. |
| `pins.csv` | Core | Physical pin number, name, group, type (`AI/AO/DI/DO/DIO/P/NC`), domain, multifunction modes, description, and source section. | KiCad/Altium symbol generation, pin-mux checks, and netlist verification. |
| `package.csv` | Core | Orderable part numbers, lifecycle status, package code, pin count, body size, temp range, lead finish, MSL/reflow rating, RoHS, and part marking. | Procurement, BOM generation, and manufacturing/assembly checks. |
| `bom.csv` | Core | Recommended external/decoupling/filter components (pin/block, type, value, dielectric/part, quantity rule, purpose). | Starter schematic BOM and procurement estimates. |
| `revision_history.csv` | Core | Structured log of revision, date, affected page, and verbatim change bullet. | Errata tracking and auditing spec changes across revisions. |
| `audit_manifest.json` | Core | Per-page PDF inventory (char count, image/vector counts, figure/table captions, glyph-corruption warnings). | Automated QA, tracking Pass 2/3 completeness, and regression checks. |
| `fidelity_report.json` | Core | Pass 4 automated verification report: `pins.csv` count/name match, `specs.csv` cell-to-PDF reconciliation rate, figure edge-clipping flags, and `plot_data/*.csv` bounds checks. | Auditing extraction accuracy and catching silent crop/digitizer bugs. |

---

## 3. Extended Engineering & Packaging Exports

| File | Tier | Contains | Best Used For |
| --- | --- | --- | --- |
| `family.csv` | Extended | Device family comparison table (sibling part numbers, resolution, channels, sample rate, package variants). | Selecting compatible/pin-compatible alternates in the same family. |
| `modes.csv` | Extended | Truth tables mapping pin-strap or config inputs to operating mode, OSR ratio, throughput, conversion time, or interface mode. | Firmware state machines, config validation, and hardware strapping. |
| `equations.json` | Extended | Machine-readable equations (ID, LaTeX, plain expression, variables, units, source page). | Symbolic/numeric scripts and automated calculation notebooks. |
| `plot_stats.csv` | Extended | Summary statistics printed on/below plots (e.g., histogram `Mean`, `sigma`, sample count `N`, test bias). | Fast noise/offset/drift benchmarking without re-digitizing bars. |
| `design_rules.json` | Extended | Machine-checkable electrical and layout constraints extracted from prose (`must`, `must not`, `avoid`, min/max limits). | Automated schematic/PCB DRC checklists and design-review bots. |
| `transfer_function.json` | Extended | Code format (2's complement / offset binary), LSB size, full-scale voltages, and code-to-voltage mapping per range. | ADC/DAC drivers, calibration routines, and behavioral models. |
| `related_docs.csv` | Extended | Referenced companion ICs, app notes, user guides, errata, and glossary links. | Follow-up literature discovery and system reference design lookup. |
| `tape_reel.csv` | Extended | Reel diameter/width, carrier cavity `A0/B0/K0/P1/W`, **Pin 1 quadrant**, SPQ, and outer box dimensions. | SMT pick-and-place feeder setup and logistics. |
| `tray.csv` | Extended | JEDEC tray matrix (`rows × cols`), max bake temp, outer `L/W/K0`, pocket pitch `P1`, and corner offsets `CL/CW`. | Automated assembly and baking/handling setup. |
| `mechanical_dims.csv` | Optional | Package outline dimensions (`A`, `A1`, `D`, `E`, `e`, `b`, `L`) and recommended PCB land-pattern measurements. | Footprint creation and 3D CAD / enclosure clearance checks. |
| `registers.csv` / `registers.json` | Optional | Register map (address, reset value, bitfields, access `R/W/RO/W1C`, enum meanings) for programmable parts. | Auto-generating C/Rust/Python register headers and SPI/I2C drivers. |
| `timing_constraints.csv` | Optional | Normalized numeric-only timing bounds in `ns`/`µs` (setup, hold, pulse width, delay). | FPGA constraints, HDL assertions, and driver wait-time checks. |
| `errata_notes.csv` | Optional | Footnotes, caveats, stress warnings, and special operating limitations pulled into one table. | Risk review and sign-off checklists. |

---

## 4. Visual, Table & Plot-Digitization Assets

| Path | Tier | Contains | Best Used For |
| --- | --- | --- | --- |
| `figures/figure_XX.png` | Core | Clean high-DPI crops of pinouts, block diagrams, timing diagrams, schematics, plots, PCB layouts, and mechanical outlines. | Embedding in docs, reports, slides, and visual QA. |
| `figures/figures_manifest.json` | Core | Figure ID, title, section, page, type, bbox, DPI, global conditions, and link to digitized CSV (if any). | Programmatic lookup and filtering figures by type. |
| `figures/audit_pages/*.png` | Optional | Full-page PDF renders used during Pass 2/3 visual auditing. | Spot-checking corrupted glyphs, multi-panel splits, and equations. |
| `tables/table_XX.png` | Core | Caption-aligned crop of each table from the PDF. | Visual ground-truth verification of extracted cells. |
| `tables/table_XX.csv` | Core | Structured table cells. | Direct import into Python/Excel/databases. |
| `tables/table_XX.md` | Core | Markdown table sidecar with attached conditions and footnotes. | Clean embedding into Markdown reports. |
| `tables/tables_manifest.json` | Core | Table ID, title, page span, continuation flag, and `needs_manual_review` status. | Tracking table extraction quality across the PDF. |
| `plot_data/figure_XX_data.csv` | Core | Digitized `(series, x, y, x_unit, y_unit)` datapoints traced from quantitative curves/histograms. | Re-plotting overlays, SPICE/Python model fitting, and cross-part benchmarks. |
| `plot_data/figure_XX_verify.png` | Core | Source plot overlaid with extracted points and detected plot box. | Mandatory visual QA confirming digitization accuracy. |
| `plot_data/plot_data_manifest.json` | Core | Axis limits, linear/log scale, series names, point count, method, and estimated uncertainty. | Automated re-use and error-bar reporting. |

---

## 5. ML / RAG / Dataset Exports (Optional)

| File | Tier | Contains | Best Used For |
| --- | --- | --- | --- |
| `chunks.jsonl` | Optional | Section-aware text chunks tagged with `part_number`, `page`, `section_id`, `figure_refs`, and `table_refs`. | Embedding into vector databases and RAG pipelines. |
| `qa_pairs.jsonl` | Optional | Grounded question–answer pairs verified against tables, pins, equations, and prose. | LLM evaluation benchmarks and fine-tuning datasets. |
| `provenance.json` | Optional | Exact PDF page and bounding-box references for extracted records. | Traceability, auditing, and hallucination checks. |

---

## Quick Usage Examples

### Load flattened specs in Python
```python
import pandas as pd

specs = pd.read_csv("datasheets/ads8588s/specs.csv")
print(specs[specs["symbol"].isin(["SNR", "THD", "INL", "DNL"])][["symbol", "test_conditions", "min", "typ", "max", "unit"]])
```

### Filter multifunction pins
```python
pins = pd.read_csv("datasheets/ads8588s/pins.csv")
print(pins[pins["is_multifunction"] == True][["pin_no", "pin_name", "functions"]])
```

### Plot digitized curve data
```python
import matplotlib.pyplot as plt
import pandas as pd

df = pd.read_csv("datasheets/ads8588s/plot_data/figure_15_data.csv")
for name, grp in df.groupby("series"):
    plt.plot(grp["x"], grp["y"], label=name)
plt.legend()
plt.show()
```

### Validate a completed bundle
```bash
python3 .agents/skills/research-analyze-datasheet/scripts/validate_datasheet.py datasheets/ads8588s --strict
```
