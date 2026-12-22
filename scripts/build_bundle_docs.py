#!/usr/bin/env python3
"""Deterministically generate consistent topic Markdown docs & README.md for a bundle.

Eliminates run-to-run prose variance across:
  README.md, summary.md, application.md, functional.md, timing.md, layout.md, equations.md
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


def md_table(csv_path: Path, cols: list[str] | None = None) -> str:
    if not csv_path.is_file():
        return ""
    rows = list(csv.reader(csv_path.open(encoding="utf-8")))
    if not rows:
        return ""
    hdr, body = rows[0], rows[1:]
    if cols:
        idxs = [hdr.index(c) for c in cols if c in hdr]
        hdr = [hdr[i] for i in idxs]
        body = [[r[i] for i in idxs] for r in body]
    lines = ["| " + " | ".join(hdr) + " |", "| " + " | ".join(["---"] * len(hdr)) + " |"]
    for r in body:
        lines.append("| " + " | ".join(str(c).replace("\n", " ").replace("|", "\\|") for c in r) + " |")
    return "\n".join(lines)


def build_docs(bundle: Path) -> None:
    meta = json.loads((bundle / "metadata.json").read_text(encoding="utf-8"))
    figs = json.loads((bundle / "figures/figures_manifest.json").read_text(encoding="utf-8")).get("figures", [])
    eqs = json.loads((bundle / "equations.json").read_text(encoding="utf-8")).get("equations", []) if (bundle / "equations.json").is_file() else []
    plots = json.loads((bundle / "plot_data/plot_data_manifest.json").read_text(encoding="utf-8")).get("plots", []) if (bundle / "plot_data/plot_data_manifest.json").is_file() else []
    fid = json.loads((bundle / "fidelity_report.json").read_text(encoding="utf-8")) if (bundle / "fidelity_report.json").is_file() else None
    tbls = json.loads((bundle / "tables/tables_manifest.json").read_text(encoding="utf-8")).get("tables", []) if (bundle / "tables/tables_manifest.json").is_file() else []

    part = meta.get("part_number", bundle.name.upper())
    title = meta.get("title", "")
    vendor = meta.get("vendor", "")
    doc_id = meta.get("document_id", "")
    skill_ver = meta.get("skill_version", "")

    specs_pct = f"{fid['specs_check']['match_rate_pct']}%" if fid else "pending"
    specs_matched = f"{fid['specs_check']['matched_cells']}/{fid['specs_check']['checked_numeric_cells']}" if fid else "pending"
    pins_ok = f"{fid['pins_check']['pin_count_actual']}/{fid['pins_check']['pin_count_expected']}" if fid else "pending"
    num_figs = f"{fid['figures_check']['extracted_numbered_figures']}/{fid['figures_check']['pdf_numbered_figures']}" if fid else str(sum(1 for f in figs if "num" in f))
    sbd = next((f for f in figs if f["id"] == "figure_00_simplified_block"), None)
    fbd = next((f for f in figs if f["id"] == "figure_functional_block"), None)

    # 1. README.md
    readme = [
        f"# {part} — Datasheet Bundle",
        "",
        f"[![Vendor](https://img.shields.io/badge/Vendor-{vendor.replace(' ', '_')}-CC0000.svg)](./datasheet.pdf)",
        f"[![Doc ID](https://img.shields.io/badge/Doc_ID-{doc_id}-blue.svg)](./datasheet.pdf)",
        f"[![Skill Version](https://img.shields.io/badge/skill-v{skill_ver}-blue.svg)](../../.agents/skills/research-analyze-datasheet/CHANGELOG.md)",
        f"[![Fidelity](https://img.shields.io/badge/fidelity-{specs_pct.replace('%', '%25')}-brightgreen.svg)](./fidelity_report.json)",
        "",
        f"**{title}**",
        "",
    ]
    if sbd:
        readme += [f"![{sbd['label']}](./{sbd['file']})", ""]
    readme += [
        "## Quick Navigation",
        "",
        "- **Markdown Docs:** [datasheet.md](./datasheet.md) · [summary.md](./summary.md) · [application.md](./application.md) · [functional.md](./functional.md) · [timing.md](./timing.md) · [layout.md](./layout.md) · [equations.md](./equations.md)",
        "- **Core CSV / JSON:** [specs.csv](./specs.csv) · [specs.json](./specs.json) · [pins.csv](./pins.csv) · [package.csv](./package.csv) · [bom.csv](./bom.csv) · [metadata.json](./metadata.json) · [revision_history.csv](./revision_history.csv)",
        "- **Extended Exports:** [family.csv](./family.csv) · [modes.csv](./modes.csv) · [tape_reel.csv](./tape_reel.csv) · [tray.csv](./tray.csv) · [plot_stats.csv](./plot_stats.csv) · [equations.json](./equations.json) · [design_rules.json](./design_rules.json) · [transfer_function.json](./transfer_function.json) · [related_docs.csv](./related_docs.csv) · [chunks.jsonl](./chunks.jsonl)",
        f"- **Assets:** [figures/](./figures/) (`{len(figs)}` crops, `{num_figs}` numbered) · [tables/](./tables/) (`{len(tbls)}` crops) · [plot_data/](./plot_data/) (`{len(plots)}` digitized) · [datasheet.pdf](./datasheet.pdf)",
        "",
        "## Verification Summary",
        "",
        "| Check | Result |",
        "| --- | --- |",
        f"| `pins.csv` | `{pins_ok}` pins |",
        f"| `specs.csv` | `{specs_matched}` numeric cells matched (`{specs_pct}`) |",
        f"| `figures/` | `{len(figs)}` total (`{num_figs}` numbered) |",
        f"| `plot_data/` | `{len(plots)}` digitized plots |",
        "",
    ]
    (bundle / "README.md").write_text("\n".join(readme), encoding="utf-8")

    # 2. summary.md
    summary = [
        f"# {part} — Engineering Summary",
        "",
        f"> **Source:** [datasheet.pdf](./datasheet.pdf) (`{doc_id}`, {vendor}) | **Bundle:** [README.md](./README.md) · [datasheet.md](./datasheet.md)",
        "",
        "## Headline Specifications",
        "",
        "| Key | Value |",
        "| --- | --- |",
    ]
    for k, v in meta.get("headline_specs", {}).items():
        summary.append(f"| `{k}` | `{v}` |")
    if (bundle / "family.csv").is_file():
        summary += ["", "## Device Family Comparison", "", md_table(bundle / "family.csv")]
    if sbd:
        summary += ["", f"![{sbd['label']}](./{sbd['file']})"]
    (bundle / "summary.md").write_text("\n".join(summary) + "\n", encoding="utf-8")

    # 3. application.md
    app = [
        f"# {part} — Application & Design Guide",
        "",
        "> See also [datasheet.md](./datasheet.md), [bom.csv](./bom.csv), [equations.md](./equations.md), and [layout.md](./layout.md).",
        "",
    ]
    if eqs:
        app += ["## Design Equations", ""]
        for e in eqs:
            app += [f"**{e['label']}** (p. {e['page']}):", "", "$$", e["latex"], "$$", ""]
    if (bundle / "bom.csv").is_file():
        app += ["## External Component / BOM Summary", "", md_table(bundle / "bom.csv"), ""]
    app_figs = [f for f in figs if f.get("type") in ("schematic", "plot") and f.get("num", 0) in range(84, 88)]
    if app_figs:
        app += ["## Typical Application Figures", ""]
        for f in app_figs:
            app += [f"### {f['label']} — {f['title']}", "", f"![{f['label']}](./{f['file']})", ""]
    (bundle / "application.md").write_text("\n".join(app), encoding="utf-8")

    # 4. functional.md
    func = [
        f"# {part} — Functional Architecture & Modes",
        "",
        "> See also [modes.csv](./modes.csv), [transfer_function.json](./transfer_function.json), and [design_rules.json](./design_rules.json).",
        "",
    ]
    if fbd:
        func += [f"![{fbd['label']}](./{fbd['file']})", ""]
    fe = next((f for f in figs if f.get("num") == 52), None)
    if fe:
        func += [f"![{fe['label']}](./{fe['file']})", ""]
    if (bundle / "modes.csv").is_file():
        func += ["## Operating Modes & Truth Tables", "", md_table(bundle / "modes.csv"), ""]
    if (bundle / "plot_stats.csv").is_file():
        func += ["## DC Histogram Statistics", "", md_table(bundle / "plot_stats.csv"), ""]
    (bundle / "functional.md").write_text("\n".join(func), encoding="utf-8")

    # 5. timing.md
    tim = [
        f"# {part} — Timing Specifications & Diagrams",
        "",
        "> Machine-readable rows: [specs.csv](./specs.csv) and [specs.json](./specs.json).",
        "",
    ]
    tim_figs = [f for f in figs if f.get("type") == "timing_diagram"]
    for f in tim_figs:
        tim += [f"### {f['label']} — {f['title']}", "", f"![{f['label']}](./{f['file']})", ""]
    (bundle / "timing.md").write_text("\n".join(tim), encoding="utf-8")

    # 6. layout.md
    lay = [
        f"# {part} — Power Supply & PCB Layout Guide",
        "",
        "> Component list mirrored in [bom.csv](./bom.csv).",
        "",
    ]
    lay_figs = [f for f in figs if f.get("type") == "layout" or f.get("num") == 88]
    for f in lay_figs:
        lay += [f"### {f['label']} — {f['title']}", "", f"![{f['label']}](./{f['file']})", ""]
    (bundle / "layout.md").write_text("\n".join(lay), encoding="utf-8")

    # 7. equations.md
    eq_lines = [
        f"# {part} — Equations & Formulas",
        "",
        "> Machine-readable JSON version: [equations.json](./equations.json).",
        "",
    ]
    for e in eqs:
        eq_lines += [f"## {e['label']} (p. {e['page']})", "", "$$", e["latex"], "$$", ""]
    (bundle / "equations.md").write_text("\n".join(eq_lines), encoding="utf-8")

    print(f"Generated deterministic Markdown docs in {bundle}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate deterministic topic Markdown docs & README.md.")
    parser.add_argument("bundle", type=Path, help="Path to datasheets/<slug>")
    args = parser.parse_args()
    build_docs(args.bundle)


if __name__ == "__main__":
    main()
