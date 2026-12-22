#!/usr/bin/env python3
"""Caption-anchored high-DPI figure extractor for semiconductor datasheet PDFs.

- Finds every `Figure N. <title>` caption using PyMuPDF word/span geometry
  (splits side-by-side captions on the same row cleanly).
- Computes dynamic left/right/full-width bounds per caption from nearby text,
  drawings, and adjacent captions (never uses hardcoded page grids).
- Trims trailing blank margins while keeping a small padding around both the
  graphic and its full wrapped caption.
- Writes figures/figure_XX.png and figures/figures_manifest.json.
"""

import argparse
import json
import re
from pathlib import Path

import fitz  # PyMuPDF
import numpy as np
from PIL import Image

FIG_CAP_START = re.compile(r"^Figure$")
NUM_DOT = re.compile(r"^(\d+)\.$")


def cluster_lines(words: list, y_tol: float = 4.0) -> list[list]:
    """Group words into visual horizontal lines."""
    words_sorted = sorted(words, key=lambda w: (round(w[1], 1), w[0]))
    lines: list[list] = []
    for w in words_sorted:
        if not lines or abs(w[1] - lines[-1][0][1]) > y_tol:
            lines.append([w])
        else:
            lines[-1].append(w)
    for ln in lines:
        ln.sort(key=lambda w: w[0])
    return lines


def find_figure_captions(page: fitz.Page) -> list[dict]:
    """Find every `Figure N.` caption with exact bbox and full wrapped title."""
    pw = page.rect.width
    mid = pw / 2.0
    words = page.get_text("words")
    lines = cluster_lines(words, y_tol=4.5)

    raw_caps = []
    for li, ln in enumerate(lines):
        # Find all indices in this line where "Figure" is followed by "<N>."
        starts = []
        for i in range(len(ln) - 1):
            if ln[i][4] == "Figure" and NUM_DOT.match(ln[i + 1][4]):
                # Skip inline prose references by checking if bold/caption-like
                # TI captions always have x0 > 50 and no punctuation immediately before
                prev_word = ln[i - 1][4] if i > 0 else ""
                if prev_word.endswith(("see", "See", "in", "In", "and", "to", "from", "of", "by", "as", "(see")):
                    continue
                starts.append(i)
        if not starts:
            continue
        for si, s_idx in enumerate(starts):
            end_idx = starts[si + 1] if si + 1 < len(starts) else len(ln)
            chunk = ln[s_idx:end_idx]
            num = int(NUM_DOT.match(chunk[1][4]).group(1))
            cx0 = min(w[0] for w in chunk)
            cy0 = min(w[1] for w in chunk)
            cx1 = max(w[2] for w in chunk)
            cy1 = max(w[3] for w in chunk)
            title_words = [w[4] for w in chunk[2:]]

            # Append wrapped caption continuation line(s) ONLY if they sit right below the caption
            # center and are not axis tick labels (numbers/units like 1.05, 2100, 0.5)
            cap_mid = (cx0 + cx1) / 2.0
            cur_y1 = cy1
            for nl in lines[li + 1 : li + 3]:
                ny0 = min(w[1] for w in nl)
                if ny0 - cur_y1 > 4.5:
                    break
                # Keep words near the caption's horizontal center & ignore pure numeric tick labels
                sub = [
                    w for w in nl
                    if abs(((w[0] + w[2]) / 2.0) - cap_mid) <= max(75.0, (cx1 - cx0) / 2.0 - 5.0)
                    and not re.match(r"^[+-–]?\d+(?:\.\d+)?[kM]?$", w[4])
                ]
                if any(sub[j][4] == "Figure" and j + 1 < len(sub) and NUM_DOT.match(sub[j + 1][4]) for j in range(len(sub))):
                    break
                txt_sub = " ".join(w[4] for w in sub).strip()
                if sub and len(txt_sub) <= 65 and not re.match(r"^[CD]\d{3}$", txt_sub):
                    # Require continuation to actually be centered under caption (prevents grabbing left-axis tick labels)
                    sub_mid = (min(w[0] for w in sub) + max(w[2] for w in sub)) / 2.0
                    if abs(sub_mid - cap_mid) > 35.0:
                        continue
                    title_words.extend(w[4] for w in sub)
                    cx0 = min(cx0, min(w[0] for w in sub))
                    cx1 = max(cx1, max(w[2] for w in sub))
                    cy1 = max(cy1, max(w[3] for w in sub))
                    cur_y1 = cy1

            # Determine column slot (left, right, full)
            center = (cx0 + cx1) / 2.0
            span_w = cx1 - cx0
            if len(starts) == 1 and (span_w > 230 or (cx0 < mid - 30 and cx1 > mid + 30)):
                col = "full"
                x_band = (36.0, pw - 36.0)
            elif center < mid:
                col = "left"
                x_band = (36.0, mid - 2.0)
            else:
                col = "right"
                x_band = (mid + 2.0, pw - 36.0)

            raw_caps.append({
                "num": num,
                "label": f"Figure {num}",
                "title": " ".join(title_words).strip(),
                "cap_bbox": [cx0, cy0, cx1, cy1],
                "col": col,
                "x_band": x_band,
            })

    # If two captions share roughly the same Y and different columns, force left/right bands
    for c in raw_caps:
        same_row = [o for o in raw_caps if o is not c and abs(o["cap_bbox"][1] - c["cap_bbox"][1]) < 15.0]
        if same_row:
            mid_x = pw / 2.0
            if (c["cap_bbox"][0] + c["cap_bbox"][2]) / 2.0 < mid_x:
                c["col"] = "left"
                c["x_band"] = (36.0, mid_x - 2.0)
            else:
                c["col"] = "right"
                c["x_band"] = (mid_x + 2.0, pw - 36.0)

    return raw_caps


def graphic_bbox_above_caption(page: fitz.Page, cap: dict, all_caps: list[dict], prose_blocks: list[tuple]) -> list[float]:
    """Compute exact crop rectangle covering the graphic + caption without clipping or neighbor bleed."""
    bx0, bx1 = cap["x_band"]
    cap_y0 = cap["cap_bbox"][1]
    cap_y1 = cap["cap_bbox"][3]
    is_two_col = cap["col"] in ("left", "right")

    # Upper ceiling: previous caption in overlapping x_band, else top margin (64 pt)
    y_ceil = 64.0
    for o in all_caps:
        if o is cap:
            continue
        if o["cap_bbox"][3] < cap_y0 - 15.0:
            if not (o["x_band"][1] < bx0 or o["x_band"][0] > bx1):
                y_ceil = max(y_ceil, o["cap_bbox"][3] + 4.0)

    draw_rects = [
        d["rect"] for d in page.get_drawings()
        if d["rect"].width > 12 and d["rect"].height > 5
        and d["rect"].y1 <= cap_y0 + 2
        and d["rect"].y0 >= y_ceil - 4
        and not (d["rect"].x1 < bx0 or d["rect"].x0 > bx1)
    ]
    for img in page.get_images(full=True):
        for r in page.get_image_rects(img[0]):
            if r.y1 <= cap_y0 + 2 and r.y0 >= y_ceil - 4 and not (r.x1 < bx0 or r.x0 > bx1):
                draw_rects.append(r)

    if draw_rects:
        gy0 = max(y_ceil, min(r.y0 for r in draw_rects) - 10.0)
        # Only stop below real body-prose paragraphs (left margin, sentence punctuation)
        for pb in prose_blocks:
            px0, py0, px1, py1, ptxt = pb
            if (
                px0 < 65
                and py1 <= cap_y0 - 30
                and py0 >= y_ceil - 2
                and (px1 - px0) > 300
                and len(ptxt) > 100
                and ". " in ptxt
                and "Figure " not in ptxt
            ):
                if py1 <= gy0 + 18:
                    gy0 = max(gy0, py1 + 2.0)
        gx0 = max(bx0, min(r.x0 for r in draw_rects) - 34.0)
        gx1 = min(bx1, max(r.x1 for r in draw_rects) + 18.0)
    else:
        gy0 = y_ceil
        gx0, gx1 = bx0, bx1

    # Strictly stay inside x_band on 2-column pages so neighbor plots never bleed in
    if is_two_col:
        fx0 = max(bx0, min(gx0, cap["cap_bbox"][0] - 8.0))
        fx1 = min(bx1, max(gx1, cap["cap_bbox"][2] + 8.0))
        # Clamp strictly to caption bottom + 2pt so next row never peeks in
        fy1 = min(page.rect.height - 42.0, cap_y1 + 2.0)
    else:
        fx0 = max(24.0, min(gx0, cap["cap_bbox"][0] - 8.0))
        fx1 = min(page.rect.width - 24.0, max(gx1, cap["cap_bbox"][2] + 8.0))
        fy1 = min(page.rect.height - 42.0, cap_y1 + 5.0)

    fy0 = max(48.0, gy0)
    return [fx0, fy0, fx1, fy1]


def trim_whitespace(img_path: Path, pad: int = 10) -> None:
    arr = np.array(Image.open(img_path).convert("RGB"))
    non_white = np.any(arr < 248, axis=2)
    ys, xs = np.where(non_white)
    if len(ys) == 0:
        return
    h, w = arr.shape[:2]
    y0 = max(0, int(ys.min()) - pad)
    y1 = min(h, int(ys.max()) + pad + 1)
    x0 = max(0, int(xs.min()) - pad)
    x1 = min(w, int(xs.max()) + pad + 1)
    Image.fromarray(arr[y0:y1, x0:x1]).save(img_path)


def extract_all(pdf_path: Path, out_dir: Path, dpi: int = 220) -> list[dict]:
    doc = fitz.open(str(pdf_path))
    fig_dir = out_dir / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    # Remove stale numbered figure_XX.png before writing exact set
    for old in fig_dir.glob("figure_[0-9]*.png"):
        old.unlink()

    manifest = []
    seen_nums = set()

    # Key unnumbered structural figures (first page, pinout, functional block, mechanical)
    def add_special(fid, label, title, page_1idx, bbox, ftype):
        page = doc[page_1idx - 1]
        p = fig_dir / f"{fid}.png"
        page.get_pixmap(dpi=dpi, clip=fitz.Rect(*bbox), alpha=False).save(str(p))
        trim_whitespace(p, pad=12)
        manifest.append({
            "id": fid, "label": label, "title": title, "page": page_1idx,
            "type": ftype, "file": f"figures/{fid}.png", "bbox_pdf_pt": list(bbox), "dpi": dpi,
        })

    # Detect presence of standard unnumbered pages dynamically from heading + drawings union
    p1 = doc[0]
    sbd_hits = p1.search_for("Simplified Block Diagram")
    if sbd_hits:
        hy = sbd_hits[0].y0
        drs = [d["rect"] for d in p1.get_drawings() if d["rect"].y0 >= hy - 2 and d["rect"].y1 < p1.rect.height - 50]
        if drs:
            x0 = max(24.0, min(r.x0 for r in drs) - 42.0)
            y0 = max(48.0, hy - 6.0)
            x1 = min(p1.rect.width - 24.0, max(r.x1 for r in drs) + 58.0)
            y1 = min(p1.rect.height - 46.0, max(r.y1 for r in drs) + 18.0)
            add_special("figure_00_simplified_block", "Simplified Block Diagram", "Simplified Block Diagram", 1, (x0, y0, x1, y1), "block_diagram")
    for idx in range(min(10, len(doc))):
        t = doc[idx].get_text("text")
        if "Pin Configuration and Functions" in t and "Top View" in t:
            add_special("figure_pinout", "Pinout", "Package Pinout Top View", idx + 1, (36, 200, 576, 695), "pinout")
            break
    for idx in range(len(doc)):
        t = doc[idx].get_text("text")
        if "Table of Contents" in t or "............" in t:
            continue
        if "8.2 Functional Block Diagram" in t or ("Functional Block Diagram" in t and "Detailed Description" in t):
            pg = doc[idx]
            fbd_hits = pg.search_for("Functional Block Diagram")
            hy = fbd_hits[-1].y0 if fbd_hits else 295.0
            drs = [d["rect"] for d in pg.get_drawings() if d["rect"].y0 >= hy - 2 and d["rect"].y1 < pg.rect.height - 50]
            if drs:
                x0 = max(24.0, min(r.x0 for r in drs) - 45.0)
                y0 = max(48.0, hy - 6.0)
                x1 = min(pg.rect.width - 24.0, max(r.x1 for r in drs) + 60.0)
                y1 = min(pg.rect.height - 46.0, max(r.y1 for r in drs) + 18.0)
                add_special("figure_functional_block", "Functional Block Diagram", "Functional Block Diagram", idx + 1, (x0, y0, x1, y1), "block_diagram")
            else:
                add_special("figure_functional_block", "Functional Block Diagram", "Functional Block Diagram", idx + 1, (36, hy - 6, 576, 745), "block_diagram")
        if "PACKAGE OUTLINE" in t:
            add_special("figure_mechanical_outline", "Package Outline", "Package Mechanical Outline", idx + 1, (24, 24, 588, 768), "mechanical")
        elif "EXAMPLE BOARD LAYOUT" in t:
            add_special("figure_land_pattern", "Example Board Layout", "Recommended PCB Land Pattern", idx + 1, (24, 24, 588, 768), "mechanical")
        elif "EXAMPLE STENCIL DESIGN" in t:
            add_special("figure_stencil_design", "Example Stencil Design", "Example Stencil Design", idx + 1, (24, 24, 588, 768), "mechanical")

    # Numbered figures — 100% caption-anchored
    for idx in range(len(doc)):
        page = doc[idx]
        caps = find_figure_captions(page)
        if not caps:
            continue
        prose_blocks = [
            (b[0], b[1], b[2], b[3], " ".join(b[4].split()))
            for b in page.get_text("blocks")
            if b[6] == 0
        ]
        for cap in caps:
            num = cap["num"]
            if num in seen_nums:
                continue
            seen_nums.add(num)
            bb = graphic_bbox_above_caption(page, cap, caps, prose_blocks)
            fid = f"figure_{num:02d}"
            out_png = fig_dir / f"{fid}.png"
            page.get_pixmap(dpi=dpi, clip=fitz.Rect(*bb), alpha=False).save(str(out_png))
            trim_whitespace(out_png, pad=10)
            tl = cap["title"].lower()
            if "histogram" in tl:
                ftype = "histogram"
            elif "timing" in tl:
                ftype = "timing_diagram"
            elif "layout" in tl:
                ftype = "layout"
            elif "schematic" in tl or "circuit" in tl or "filter" in tl or "connections" in tl:
                ftype = "schematic"
            else:
                ftype = "plot"
            manifest.append({
                "id": fid, "num": num, "label": cap["label"], "title": cap["title"],
                "page": idx + 1, "type": ftype, "file": f"figures/{fid}.png",
                "bbox_pdf_pt": [round(x, 1) for x in bb], "dpi": dpi,
            })

    manifest.sort(key=lambda e: (e.get("num", -1 if "00" in e["id"] else 999), e.get("page", 999), e["id"]))
    (fig_dir / "figures_manifest.json").write_text(
        json.dumps({"figures": manifest, "numbered_count": len(seen_nums)}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return manifest, sorted(seen_nums)


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract all figures from a datasheet PDF using exact caption anchors.")
    parser.add_argument("pdf", type=Path, help="Path to datasheet PDF")
    parser.add_argument("out_dir", type=Path, help="Path to datasheets/<slug>")
    parser.add_argument("--dpi", type=int, default=220)
    args = parser.parse_args()

    manifest, nums = extract_all(args.pdf, args.out_dir, dpi=args.dpi)
    missing = [n for n in range(1, max(nums) + 1) if n not in nums] if nums else []
    if nums:
        print(f"Extracted {len(manifest)} total figures ({len(nums)} numbered: Figure {nums[0]}..{nums[-1]})")
    else:
        print(f"Extracted {len(manifest)} total figures (0 plain-numbered; check section-numbered Figure X-Y captions)")
    if missing:
        print(f"WARNING: missing numbered figures: {missing}")


if __name__ == "__main__":
    main()
