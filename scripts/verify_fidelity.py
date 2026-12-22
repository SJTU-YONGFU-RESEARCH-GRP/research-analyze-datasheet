#!/usr/bin/env python3
"""Pass 4 — Automated Fidelity Verification for datasheets/<slug>/.

Checks:
1. pins.csv count == metadata.json package pin_count, no duplicate pin numbers, pin names on cited page.
2. specs.csv numeric min/typ/max values appear on their cited PDF page.
3. figures/*.png edge-clipping heuristic (dark axis lines touching the 1-px outer border).
4. plot_data/*.csv has matching *_verify.png and all (x, y) lie within manifest [xlim, ylim].

Writes <bundle>/fidelity_report.json.
"""

import argparse
import csv
import json
import math
import re
import sys
from pathlib import Path

import fitz
import numpy as np
from PIL import Image

NUM_RE = re.compile(r"^[+-–]?\d+(?:\.\d+)?$")


def norm_text(s: str) -> str:
    return (
        s.replace("–", "-")
        .replace("−", "-")
        .replace("—", "-")
        .replace(" ", "")
        .replace("\n", "")
        .replace("\t", "")
        .lower()
    )


def num_variants(val: str) -> list[str]:
    v = val.strip().replace("–", "-").replace("−", "-")
    if not v or not NUM_RE.match(v):
        return []
    out = {v, v.lstrip("+")}
    try:
        f = float(v)
        if f.is_integer():
            out.add(str(int(f)))
        # also unsigned magnitude (since some PDFs print ±X or separate signs)
        out.add(v.lstrip("+-"))
        if abs(f).is_integer():
            out.add(str(int(abs(f))))
    except ValueError:
        pass
    return list(out)


def check_pins(bundle: Path, page_norms: list[str], meta: dict) -> dict:
    path = bundle / "pins.csv"
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    expected = meta["packages"][0]["pin_count"] if meta.get("packages") else None
    pin_nos = [r["pin_no"].strip() for r in rows]
    duplicates = sorted({p for p in pin_nos if pin_nos.count(p) > 1})
    missing_names = []
    for r in rows:
        pg = int(r["page"]) - 1
        name_norm = norm_text(r["pin_name"])
        if 0 <= pg < len(page_norms) and name_norm not in page_norms[pg]:
            # Check pinout page 4 as fallback
            if name_norm not in page_norms[3]:
                missing_names.append({"pin_no": r["pin_no"], "pin_name": r["pin_name"], "page": r["page"]})
    return {
        "pin_count_actual": len(rows),
        "pin_count_expected": expected,
        "count_ok": (expected is None or len(rows) == expected),
        "duplicates": duplicates,
        "unmatched_pin_names": missing_names,
    }


def check_specs(bundle: Path, page_norms: list[str]) -> dict:
    path = bundle / "specs.csv"
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    checked_cells = 0
    mismatches = []
    for idx, r in enumerate(rows, start=2):
        pg = int(r["page"]) - 1
        if not (0 <= pg < len(page_norms)):
            mismatches.append({"row": idx, "symbol": r["symbol"], "field": "page", "value": r["page"], "reason": "out of range"})
            continue
        blob = page_norms[pg]
        for field in ("min", "typ", "max"):
            raw = r[field].strip()
            variants = num_variants(raw)
            if not variants:
                continue
            checked_cells += 1
            if not any(norm_text(v) in blob for v in variants):
                mismatches.append({
                    "row": idx,
                    "symbol": r["symbol"],
                    "parameter": r["parameter"][:50],
                    "field": field,
                    "value": raw,
                    "page": r["page"],
                })
    return {
        "total_rows": len(rows),
        "checked_numeric_cells": checked_cells,
        "matched_cells": checked_cells - len(mismatches),
        "match_rate_pct": round(100.0 * (checked_cells - len(mismatches)) / max(checked_cells, 1), 2),
        "unmatched_cells": mismatches,
    }


def check_figures(bundle: Path, doc: fitz.Document) -> dict:
    fig_dir = bundle / "figures"
    flagged = []
    checked = 0
    for png in sorted(fig_dir.glob("*.png")):
        if "mechanical" in png.name or "land_pattern" in png.name or "stencil" in png.name:
            continue
        gray = np.array(Image.open(png).convert("L"))
        checked += 1
        edges = {
            "top": float((gray[0, :] < 80).mean()),
            "bottom": float((gray[-1, :] < 80).mean()),
            "left": float((gray[:, 0] < 80).mean()),
            "right": float((gray[:, -1] < 80).mean()),
        }
        hot = {k: round(v, 3) for k, v in edges.items() if v > 0.35}
        if hot:
            flagged.append({"file": png.name, "dark_edges": hot})

    # Completeness & caption-identity verification against PDF
    script_dir = str(Path(__file__).resolve().parent)
    if script_dir not in sys.path:
        sys.path.insert(0, script_dir)
    import extract_figures as ef  # noqa: E402

    pdf_nums = set()
    for i in range(len(doc)):
        for cap in ef.find_figure_captions(doc[i]):
            pdf_nums.add(cap["num"])

    manifest_path = fig_dir / "figures_manifest.json"
    extracted_nums = set()
    caption_mismatches = []
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for entry in manifest.get("figures", []):
            num = entry.get("num")
            if num is None:
                continue
            extracted_nums.add(num)
            pg = entry["page"] - 1
            bb = entry.get("bbox_pdf_pt")
            if 0 <= pg < len(doc) and bb and len(bb) == 4:
                clip_txt = doc[pg].get_text("text", clip=fitz.Rect(*bb))
                if f"Figure {num}." not in clip_txt and f"Figure {num} " not in clip_txt:
                    caption_mismatches.append({"file": entry["file"], "expected": f"Figure {num}", "page": entry["page"]})

    missing_nums = sorted(pdf_nums - extracted_nums)
    return {
        "checked_pngs": checked,
        "possible_clipped_edges": flagged,
        "pdf_numbered_figures": len(pdf_nums),
        "extracted_numbered_figures": len(extracted_nums),
        "missing_numbered_figures": missing_nums,
        "caption_mismatches": caption_mismatches,
    }


def check_plot_data(bundle: Path) -> dict:
    pd_dir = bundle / "plot_data"
    manifest_path = pd_dir / "plot_data_manifest.json"
    if not manifest_path.is_file():
        return {"plots_checked": 0, "issues": ["missing plot_data_manifest.json"]}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    issues = []
    for entry in manifest.get("plots", []):
        csv_p = bundle / entry["csv"]
        ver_p = bundle / entry["verify_image"]
        if not csv_p.is_file():
            issues.append(f"missing CSV: {entry['csv']}")
            continue
        if not ver_p.is_file():
            issues.append(f"missing verify overlay: {entry['verify_image']}")
        xmin, xmax = entry["xlim"]
        ymin, ymax = entry["ylim"]
        xtol = 0.02 * abs(xmax - xmin)
        ytol = 0.02 * abs(ymax - ymin)
        oob = 0
        with csv_p.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                x, y = float(r["x"]), float(r["y"])
                if not (math.isfinite(x) and math.isfinite(y)):
                    oob += 1
                elif x < xmin - xtol or x > xmax + xtol or y < ymin - ytol or y > ymax + ytol:
                    oob += 1
        if oob:
            issues.append(f"{entry['figure_id']}: {oob} out-of-bounds or non-finite points")
    return {"plots_checked": len(manifest.get("plots", [])), "issues": issues}


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Pass 4 automated fidelity verification.")
    parser.add_argument("bundle", type=Path, help="Path to datasheets/<slug>")
    parser.add_argument("--out", type=Path, help="Optional output path for JSON report")
    args = parser.parse_args()

    bundle = args.bundle
    doc = fitz.open(str(bundle / "datasheet.pdf"))
    page_norms = [norm_text(doc[i].get_text("text")) for i in range(len(doc))]
    meta = json.loads((bundle / "metadata.json").read_text(encoding="utf-8"))

    report = {
        "bundle": str(bundle),
        "page_count": len(doc),
        "pins_check": check_pins(bundle, page_norms, meta),
        "specs_check": check_specs(bundle, page_norms),
        "figures_check": check_figures(bundle, doc),
        "plot_data_check": check_plot_data(bundle),
    }

    out_path = args.out or (bundle / "fidelity_report.json")
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    pc = report["pins_check"]
    sc = report["specs_check"]
    fc = report["figures_check"]
    dc = report["plot_data_check"]
    print(f"Fidelity report -> {out_path}")
    print(f"  pins.csv:   {pc['pin_count_actual']}/{pc['pin_count_expected']} pins, dups={len(pc['duplicates'])}, unmatched_names={len(pc['unmatched_pin_names'])}")
    print(f"  specs.csv:  {sc['matched_cells']}/{sc['checked_numeric_cells']} numeric cells matched ({sc['match_rate_pct']}%), unmatched={len(sc['unmatched_cells'])}")
    print(
        f"  figures:    {fc['checked_pngs']} checked, "
        f"numbered={fc['extracted_numbered_figures']}/{fc['pdf_numbered_figures']}, "
        f"missing={len(fc['missing_numbered_figures'])}, "
        f"caption_mismatches={len(fc['caption_mismatches'])}, "
        f"possible_clipped_edges={len(fc['possible_clipped_edges'])}"
    )
    print(f"  plot_data:  {dc['plots_checked']} plots checked, issues={len(dc['issues'])}")

    if (
        not pc["count_ok"]
        or pc["duplicates"]
        or dc["issues"]
        or fc["missing_numbered_figures"]
        or fc["caption_mismatches"]
    ):
        sys.exit(1)


if __name__ == "__main__":
    main()
