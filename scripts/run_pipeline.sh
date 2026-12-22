#!/usr/bin/env bash
set -euo pipefail

# One-shot Skill-Level RSI pipeline runner for research-analyze-datasheet.
# Usage:
#   run_pipeline.sh <path/to/datasheet.pdf> [datasheets_dir]
#   (runs Pass 0 -> extract_figures -> build_datasheet_md if CSVs exist -> verify_fidelity -> validate -> check_backfill -> scorecard)

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <path/to/datasheet.pdf> [datasheets_dir]" >&2
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PDF_PATH="$1"
BASE_DIR="${2:-datasheets}"
BASENAME="$(basename "$PDF_PATH" .pdf)"
SLUG="$(echo "$BASENAME" | tr '[:upper:]' '[:lower:]' | sed 's/[^a-z0-9_-]/-/g')"
BUNDLE="$BASE_DIR/$SLUG"

echo "[1/7] Scaffold bundle -> $BUNDLE"
bash "$SCRIPT_DIR/scaffold_datasheet.sh" "$PDF_PATH" "$BASE_DIR"

echo "[2/7] Pass 0 audit manifest"
python3 "$SCRIPT_DIR/audit_datasheet.py" "$BUNDLE/datasheet.pdf" --out "$BUNDLE/audit_manifest.json"

echo "[3/7] Pass 1 caption-anchored figure extraction"
python3 "$SCRIPT_DIR/extract_figures.py" "$BUNDLE/datasheet.pdf" "$BUNDLE"

if [[ -f "$BUNDLE/metadata.json" && -f "$BUNDLE/pins.csv" && -f "$BUNDLE/specs.csv" ]]; then
  echo "[4/8] Build deterministic datasheet.md & topic Markdown docs"
  python3 "$SCRIPT_DIR/build_datasheet_md.py" "$BUNDLE"
  python3 "$SCRIPT_DIR/build_bundle_docs.py" "$BUNDLE"
else
  echo "[4/8] Skipping Markdown builders (populate metadata.json, pins.csv, specs.csv first)"
fi

echo "[5/8] Pass 4 fidelity verification"
python3 "$SCRIPT_DIR/verify_fidelity.py" "$BUNDLE"

echo "[6/8] Refresh README.md with verified fidelity badges"
if [[ -f "$BUNDLE/metadata.json" ]]; then
  python3 "$SCRIPT_DIR/build_bundle_docs.py" "$BUNDLE"
fi

echo "[7/8] Pass 3 strict structural & link validation"
python3 "$SCRIPT_DIR/validate_datasheet.py" "$BUNDLE" --strict

echo "[8/8] Pass 5 backfill check & regression scorecard"
python3 "$SCRIPT_DIR/check_backfill.py" "$BASE_DIR"
if [[ -f "$BASE_DIR/scorecard.json" ]]; then
  python3 "$SCRIPT_DIR/scorecard.py" "$BASE_DIR" --baseline "$BASE_DIR/scorecard.json" --out "$BASE_DIR/scorecard.json"
else
  python3 "$SCRIPT_DIR/scorecard.py" "$BASE_DIR" --out "$BASE_DIR/scorecard.json"
fi
