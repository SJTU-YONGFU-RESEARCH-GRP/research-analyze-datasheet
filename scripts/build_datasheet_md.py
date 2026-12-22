#!/usr/bin/env python3
"""Build a clean, human-readable datasheets/<slug>/datasheet.md from bundle artifacts.

Zero raw '### Page N' code-fence dumps. Works for any datasheet bundle that has
metadata.json, CSV exports, figures/figures_manifest.json, and audit_manifest.json.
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


def specs_section_table(specs_csv: Path, section_ids: list[str]) -> str:
    if not specs_csv.is_file():
        return ""
    rows = [r for r in csv.DictReader(specs_csv.open(encoding="utf-8")) if r.get("section_id") in section_ids]
    if not rows:
        return ""
    lines = [
        "| Section | Group | Symbol | Parameter | Test Conditions | Min | Typ | Max | Unit | Level |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        lines.append(
            f"| {r['section_id']} | {r['group']} | `{r['symbol']}` | {r['parameter']} | "
            f"{r['test_conditions']} | {r['min']} | {r['typ']} | {r['max']} | {r['unit']} | {r['test_level']} |"
        )
    return "\n".join(lines)


def build(bundle: Path) -> Path:
    meta = json.loads((bundle / "metadata.json").read_text(encoding="utf-8"))
    figs = json.loads((bundle / "figures/figures_manifest.json").read_text(encoding="utf-8")).get("figures", [])
    audit = json.loads((bundle / "audit_manifest.json").read_text(encoding="utf-8")) if (bundle / "audit_manifest.json").is_file() else {"pages": []}
    eqs = json.loads((bundle / "equations.json").read_text(encoding="utf-8")).get("equations", []) if (bundle / "equations.json").is_file() else []
    plots = json.loads((bundle / "plot_data/plot_data_manifest.json").read_text(encoding="utf-8")).get("plots", []) if (bundle / "plot_data/plot_data_manifest.json").is_file() else []

    part = meta.get("part_number", bundle.name.upper())
    title = meta.get("title", "")
    vendor = meta.get("vendor", "")
    doc_id = meta.get("document_id", "")
    rev = meta.get("revision", "")
    status = meta.get("status", "")
    skill_ver = meta.get("skill_version", "")

    lines = [
        f"# {part} — {title}",
        "",
        f"> **Source:** [datasheet.pdf](./datasheet.pdf) | **Vendor:** {vendor} | **Doc ID:** `{doc_id}` | **Rev:** `{rev}` | **Status:** `{status}` | **Skill:** `v{skill_ver}`",
        ">",
        "> **Sibling Files:** [README.md](./README.md) · [summary.md](./summary.md) · [application.md](./application.md) · [functional.md](./functional.md) · [timing.md](./timing.md) · [layout.md](./layout.md) · [specs.csv](./specs.csv) · [pins.csv](./pins.csv) · [package.csv](./package.csv) · [bom.csv](./bom.csv) · [plot_data/](./plot_data/)",
        "",
        "---",
        "",
    ]

    if meta.get("applications"):
        lines += ["## Applications", ""] + [f"- {a}" for a in meta["applications"]] + [""]

    # Embed simplified block diagram if present
    sbd = next((f for f in figs if f["id"] == "figure_00_simplified_block"), None)
    if sbd:
        lines += ["## Overview & Block Diagram", "", f"![{sbd['label']}](./{sbd['file']})", ""]

    # Revision History & Family
    if (bundle / "revision_history.csv").is_file():
        lines += ["## Revision History", "", md_table(bundle / "revision_history.csv", ["revision", "page", "change_summary"]), ""]
    if (bundle / "family.csv").is_file():
        lines += ["## Device Family Comparison", "", md_table(bundle / "family.csv"), ""]

    # Pinout & Pin Functions
    lines += ["## Pin Configuration and Functions", ""]
    pinout = next((f for f in figs if f["id"] == "figure_pinout"), None)
    if pinout:
        lines += [f"![Pinout](./{pinout['file']})", ""]
    lines += [md_table(bundle / "pins.csv", ["pin_no", "pin_name", "type", "domain", "is_multifunction", "description"]), ""]

    # Specifications
    specs_csv = bundle / "specs.csv"
    if specs_csv.is_file():
        all_sids = sorted({r["section_id"] for r in csv.DictReader(specs_csv.open(encoding="utf-8"))}, key=lambda s: [int(x) if x.isdigit() else 999 for x in s.split(".")])
        lines += ["## Specifications", "", specs_section_table(specs_csv, all_sids), ""]

    # Equations
    if eqs:
        lines += ["## Equations", ""]
        for e in eqs:
            lines += [f"### {e['label']} (p. {e['page']})", "", "$$", e["latex"], "$$", ""]

    # Modes & Plot stats & BOM
    if (bundle / "modes.csv").is_file():
        lines += ["## Operating Modes & Truth Tables", "", md_table(bundle / "modes.csv"), ""]
    if (bundle / "plot_stats.csv").is_file():
        lines += ["## Plot Summary Statistics", "", md_table(bundle / "plot_stats.csv"), ""]
    if (bundle / "bom.csv").is_file():
        lines += ["## Recommended External Components (BOM)", "", md_table(bundle / "bom.csv"), ""]

    # Digitized plots links
    if plots:
        lines += ["## Digitized Curve Data", ""]
        for p in plots:
            lines.append(f"- **{p['title']}** (`{p['figure_id']}`, {p['point_count']} pts): [CSV](./{p['csv']}) · [verify overlay](./{p['verify_image']})")
        lines.append("")

    # Figures gallery (excluding already-embedded unnumbered top diagrams)
    shown = {"figure_00_simplified_block", "figure_pinout"}
    gallery = [f for f in figs if f["id"] not in shown]
    if gallery:
        lines += ["## Figures", ""]
        for f in gallery:
            lines += [f"### {f['label']} — {f['title']} (p. {f['page']})", "", f"![{f['label']}](./{f['file']})", ""]

    # Packaging & Related Docs
    for fname, heading in [
        ("package.csv", "Orderable Part Numbers"),
        ("tape_reel.csv", "Tape and Reel Information"),
        ("tray.csv", "Tray Information"),
        ("related_docs.csv", "Related Documentation"),
    ]:
        if (bundle / fname).is_file():
            lines += [f"## {heading}", "", md_table(bundle / fname), ""]

    # Collapsible audit table
    if audit.get("pages"):
        lines += [
            "---",
            "",
            "## Appendix — Per-Page Audit Summary",
            "",
            "<details>",
            f"<summary>Pass 2 Audit Log ({len(audit['pages'])} pages)</summary>",
            "",
            "| Page | Chars | Images | Drawings | Fig Captions | Table Headers | Raw Glyph Warnings |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
        for p in audit["pages"]:
            w = ", ".join(x["type"] for x in p.get("glyph_warnings", [])) or "none"
            lines.append(f"| {p['page']} | {p['char_count']} | {p['image_count']} | {p['drawing_count']} | {len(p.get('figure_captions', []))} | {len(p.get('table_headers', []))} | {w} |")
        lines += ["", "</details>", ""]

    out_path = bundle / "datasheet.md"
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote clean human-readable {out_path} ({len(lines)} lines)")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Build human-readable datasheet.md from structured bundle artifacts.")
    parser.add_argument("bundle", type=Path, help="Path to datasheets/<slug>")
    args = parser.parse_args()
    build(args.bundle)


if __name__ == "__main__":
    main()
