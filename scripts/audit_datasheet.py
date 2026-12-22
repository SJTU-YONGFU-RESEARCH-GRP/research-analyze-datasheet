#!/usr/bin/env python3
"""Scan a datasheet PDF and emit a per-page audit_manifest.json."""

import argparse
import json
import re
from pathlib import Path

import fitz  # PyMuPDF

FIG_RE = re.compile(r"^\s*(Figure\s+\d+(?:[-.]\d+)?)\b[:.]?\s*(.*)$", re.IGNORECASE)
TBL_RE = re.compile(r"^\s*((?:Table\s+\d+(?:[-.]\d+)?)|(?:7\.\d+\s+(?:Absolute|ESD|Recommended|Thermal|Electrical|Timing|Switching)))\b[:.]?\s*(.*)$", re.IGNORECASE)
GLYPH_PATTERNS = {
    "colon_ohm": re.compile(r"\b\d+\s*[kM]?:"),
    "q_degC": re.compile(r"\(qC\)"),
    "split_uF": re.compile(r"\bP\s*F\b"),
    "ku_ohm": re.compile(r"\bkü\b"),
    "formfeed_math": re.compile(r"\x0c"),
}


def audit_pdf(pdf_path: Path) -> dict:
    doc = fitz.open(str(pdf_path))
    pages = []
    total_figures = 0
    total_tables = 0
    total_warnings = 0

    for idx in range(len(doc)):
        page = doc[idx]
        text = page.get_text("text")
        lines = text.splitlines()

        fig_hits = []
        tbl_hits = []
        for line in lines:
            m_fig = FIG_RE.match(line)
            if m_fig:
                fig_hits.append(f"{m_fig.group(1)}: {m_fig.group(2).strip()}"[:140])
            m_tbl = TBL_RE.match(line)
            if m_tbl:
                tbl_hits.append(f"{m_tbl.group(1)}: {m_tbl.group(2).strip()}"[:140])

        warnings = []
        for name, pat in GLYPH_PATTERNS.items():
            hits = pat.findall(text)
            if hits:
                warnings.append({"type": name, "count": len(hits)})

        total_figures += len(fig_hits)
        total_tables += len(tbl_hits)
        total_warnings += len(warnings)

        pages.append(
            {
                "page": idx + 1,
                "char_count": len(text),
                "image_count": len(page.get_images()),
                "drawing_count": len(page.get_drawings()),
                "figure_captions": fig_hits,
                "table_headers": tbl_hits,
                "glyph_warnings": warnings,
            }
        )

    return {
        "source_pdf": pdf_path.name,
        "page_count": len(doc),
        "total_figure_captions": total_figures,
        "total_table_headers": total_tables,
        "pages_with_glyph_warnings": sum(1 for p in pages if p["glyph_warnings"]),
        "total_glyph_warning_groups": total_warnings,
        "pages": pages,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit a datasheet PDF page by page.")
    parser.add_argument("pdf", type=Path, help="Path to datasheet PDF")
    parser.add_argument("--out", type=Path, required=True, help="Output JSON manifest path")
    args = parser.parse_args()

    manifest = audit_pdf(args.pdf)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"Audited {manifest['page_count']} pages -> {args.out} "
        f"(figures={manifest['total_figure_captions']}, tables={manifest['total_table_headers']}, "
        f"glyph_warning_pages={manifest['pages_with_glyph_warnings']})"
    )


if __name__ == "__main__":
    main()
