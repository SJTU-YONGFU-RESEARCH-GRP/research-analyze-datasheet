#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <path/to/datasheet.pdf> [datasheets_dir]" >&2
  exit 1
fi

PDF_PATH="$1"
BASE_DIR="${2:-datasheets}"
BASENAME="$(basename "$PDF_PATH" .pdf)"
SLUG="$(echo "$BASENAME" | tr '[:upper:]' '[:lower:]' | sed 's/[^a-z0-9_-]/-/g')"
TARGET="$BASE_DIR/$SLUG"

mkdir -p "$TARGET/figures/audit_pages" "$TARGET/plot_data" "$TARGET/tables"

if [[ -f "$PDF_PATH" && ! -e "$TARGET/datasheet.pdf" ]]; then
  cp "$PDF_PATH" "$TARGET/datasheet.pdf"
  echo "Copied PDF to $TARGET/datasheet.pdf"
elif [[ -f "$TARGET/datasheet.pdf" ]]; then
  echo "PDF already present at $TARGET/datasheet.pdf"
else
  echo "Error: source PDF not found: $PDF_PATH" >&2
  exit 1
fi

echo "Scaffolded datasheet bundle at: $TARGET"
