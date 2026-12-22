#!/usr/bin/env python3
"""Digitize a single-curve plot PNG into (series, x, y, x_unit, y_unit) CSV + overlay PNG.

Pure Pillow + numpy implementation (no OpenCV dependency).
Supports linear or log axes and optional target RGB color filtering.
"""

import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image


def detect_plot_box(gray: np.ndarray) -> tuple[int, int, int, int]:
    """Detect the darkest thick rectangular axis frame inside an image.

    Prefers pure-black frame strokes (gray < 40, density > 0.55) so thin gray
    page column dividers next to plots are not mistaken for the plot border.
    """
    h, w = gray.shape
    for thresh, dens in ((40, 0.55), (120, 0.35)):
        dark = gray < thresh
        cand_rows = np.where(dark.mean(axis=1) > dens)[0]
        cand_cols = np.where(dark.mean(axis=0) > dens)[0]
        if len(cand_rows) >= 2 and len(cand_cols) >= 2:
            return int(cand_cols[0]), int(cand_rows[0]), int(cand_cols[-1]), int(cand_rows[-1])
    return int(0.12 * w), int(0.08 * h), int(0.95 * w), int(0.88 * h)


def map_coord(px: np.ndarray, p0: float, p1: float, v0: float, v1: float, log_scale: bool) -> np.ndarray:
    denom = p1 - p0
    if abs(denom) < 1e-9:
        denom = 1e-9 if denom >= 0 else -1e-9
    t = (px - p0) / denom
    if log_scale:
        return 10.0 ** (np.log10(v0) + t * (np.log10(v1) - np.log10(v0)))
    return v0 + t * (v1 - v0)


def main() -> None:
    parser = argparse.ArgumentParser(description="Digitize curve datapoints from a plot PNG.")
    parser.add_argument("image", type=Path, help="Input plot PNG")
    parser.add_argument("--xlim", type=float, nargs=2, required=True, metavar=("XMIN", "XMAX"))
    parser.add_argument("--ylim", type=float, nargs=2, required=True, metavar=("YMIN", "YMAX"))
    parser.add_argument("--bbox", type=int, nargs=4, metavar=("X0", "Y0", "X1", "Y1"))
    parser.add_argument("--xlog", action="store_true", help="Log10 x-axis")
    parser.add_argument("--ylog", action="store_true", help="Log10 y-axis")
    parser.add_argument("--color", type=int, nargs=3, metavar=("R", "G", "B"), help="Target RGB color")
    parser.add_argument("--color-tol", type=float, default=60.0, help="RGB Euclidean tolerance")
    parser.add_argument("--dark-thresh", type=int, default=160, help="Grayscale threshold if --color omitted")
    parser.add_argument("--series", default="curve_1", help="Series label for CSV")
    parser.add_argument("--xlabel", default="", help="Optional x unit/label metadata")
    parser.add_argument("--ylabel", default="", help="Optional y unit/label metadata")
    parser.add_argument("--x-unit", default="", help="x_unit column value")
    parser.add_argument("--y-unit", default="", help="y_unit column value")
    parser.add_argument("--step", type=int, default=2, help="Horizontal pixel sampling step")
    parser.add_argument("--out", type=Path, required=True, help="Output CSV path")
    parser.add_argument("--verify-img", type=Path, help="Optional verification overlay PNG")
    args = parser.parse_args()

    rgb = np.array(Image.open(args.image).convert("RGB"))
    gray = rgb.mean(axis=2)
    x0, y0, x1, y1 = args.bbox if args.bbox else detect_plot_box(gray)

    # Trim 4 px inside frame border to avoid tracing thick axis spines
    ix0, iy0, ix1, iy1 = x0 + 4, y0 + 4, x1 - 4, y1 - 4
    roi_rgb = rgb[iy0:iy1, ix0:ix1].astype(float)
    roi_gray = gray[iy0:iy1, ix0:ix1]

    if args.color:
        target = np.array(args.color, dtype=float)
        mask = np.linalg.norm(roi_rgb - target, axis=2) <= args.color_tol
    else:
        mask = roi_gray < args.dark_thresh

    xs_px = []
    ys_px = []
    for cx in range(0, mask.shape[1], max(1, args.step)):
        ys = np.where(mask[:, cx])[0]
        if len(ys) == 0 or len(ys) > 0.45 * mask.shape[0]:
            continue
        xs_px.append(ix0 + cx)
        ys_px.append(iy0 + float(np.median(ys)))

    if not xs_px:
        raise SystemExit("No curve pixels found. Try adjusting --bbox, --color/--color-tol, or --dark-thresh.")

    xs_px_arr = np.array(xs_px, dtype=float)
    ys_px_arr = np.array(ys_px, dtype=float)

    x_vals = map_coord(xs_px_arr, x0, x1, args.xlim[0], args.xlim[1], args.xlog)
    # Image y increases downward, so invert
    y_vals = map_coord(ys_px_arr, y1, y0, args.ylim[0], args.ylim[1], args.ylog)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["series", "x", "y", "x_unit", "y_unit"])
        for xv, yv in zip(x_vals, y_vals):
            writer.writerow([args.series, f"{xv:.6g}", f"{yv:.6g}", args.x_unit, args.y_unit])

    if args.verify_img:
        args.verify_img.parent.mkdir(parents=True, exist_ok=True)
        fig, ax = plt.subplots(figsize=(7, 5), dpi=150)
        ax.imshow(rgb)
        ax.plot([x0, x1, x1, x0, x0], [y0, y0, y1, y1, y0], "g--", lw=1.0, label="plot box")
        ax.scatter(xs_px_arr, ys_px_arr, s=10, c="#ff0044", alpha=0.85, label=f"{args.series} ({len(xs_px)} pts)")
        ax.legend(loc="best", fontsize=8)
        ax.set_title(f"Digitization verify: {args.image.name}", fontsize=10)
        ax.axis("off")
        fig.tight_layout()
        fig.savefig(args.verify_img, bbox_inches="tight")
        plt.close(fig)

    print(f"Extracted {len(xs_px)} points -> {args.out} (bbox={x0},{y0},{x1},{y1})")


if __name__ == "__main__":
    main()
