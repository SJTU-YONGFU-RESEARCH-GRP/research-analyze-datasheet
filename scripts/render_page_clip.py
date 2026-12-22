#!/usr/bin/env python3
"""Render a full PDF page or cropped bounding box at high DPI."""

import argparse
from pathlib import Path

import fitz  # PyMuPDF


def main() -> None:
    parser = argparse.ArgumentParser(description="Render a PDF page or crop to PNG.")
    parser.add_argument("pdf", type=Path, help="Path to PDF")
    parser.add_argument("--page", type=int, required=True, help="1-indexed page number")
    parser.add_argument("--dpi", type=int, default=250, help="Render DPI (default: 250)")
    parser.add_argument(
        "--bbox",
        type=float,
        nargs=4,
        metavar=("X0", "Y0", "X1", "Y1"),
        help="Optional crop rectangle in PDF points",
    )
    parser.add_argument("--out", type=Path, required=True, help="Output PNG path")
    args = parser.parse_args()

    doc = fitz.open(str(args.pdf))
    if args.page < 1 or args.page > len(doc):
        raise SystemExit(f"Page {args.page} out of range (1..{len(doc)})")

    page = doc[args.page - 1]
    clip = fitz.Rect(*args.bbox) if args.bbox else None
    pix = page.get_pixmap(dpi=args.dpi, clip=clip, alpha=False)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    pix.save(str(args.out))
    print(f"Saved {args.out} ({pix.width}x{pix.height} px, page {args.page})")


if __name__ == "__main__":
    main()
