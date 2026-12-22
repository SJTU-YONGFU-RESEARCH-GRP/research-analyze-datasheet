#!/usr/bin/env python3
"""Validate a datasheets/<slug>/ bundle produced by research-analyze-datasheet."""

import argparse
import csv
import json
import re
import sys
from pathlib import Path

REQUIRED_MD = ["README.md", "datasheet.md", "summary.md", "application.md", "functional.md", "timing.md", "layout.md"]
REQUIRED_JSON = ["metadata.json", "specs.json", "audit_manifest.json"]
REQUIRED_CSV = ["specs.csv", "pins.csv", "package.csv", "bom.csv", "revision_history.csv"]
LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)#\s]+)(?:#[^)]*)?\)")


def check_links(md_path: Path) -> list[str]:
    errors = []
    text = md_path.read_text(encoding="utf-8")
    for target in LINK_RE.findall(text):
        if target.startswith(("http://", "https://", "mailto:")):
            continue
        resolved = (md_path.parent / target).resolve()
        if not resolved.exists():
            errors.append(f"{md_path.name}: broken link -> {target}")
    return errors


def validate(bundle_dir: Path, strict: bool) -> list[str]:
    errors: list[str] = []
    pdf = bundle_dir / "datasheet.pdf"
    if not pdf.is_file() or pdf.is_symlink():
        errors.append("datasheet.pdf missing or is a symlink")

    for name in REQUIRED_MD:
        p = bundle_dir / name
        if not p.is_file():
            if strict or name == "datasheet.md":
                errors.append(f"missing markdown file: {name}")
            continue
        try:
            content = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            errors.append(f"invalid UTF-8: {name}")
            continue
        if name == "datasheet.md" and re.search(r"^### Page \d+\s*$\n+(?:>.*\n+)*```text", content, re.MULTILINE):
            errors.append("datasheet.md contains raw '### Page N' code-fence dumps; format as human-readable Markdown")
        errors.extend(check_links(p))

    for name in REQUIRED_JSON:
        p = bundle_dir / name
        if not p.is_file():
            if strict or name == "audit_manifest.json":
                errors.append(f"missing JSON file: {name}")
            continue
        try:
            json.loads(p.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"invalid JSON {name}: {exc}")

    for name in REQUIRED_CSV:
        p = bundle_dir / name
        if not p.is_file():
            if strict:
                errors.append(f"missing CSV file: {name}")
            continue
        try:
            with p.open("r", encoding="utf-8", newline="") as f:
                rows = list(csv.reader(f))
            if not rows:
                errors.append(f"empty CSV file: {name}")
        except Exception as exc:
            errors.append(f"invalid CSV {name}: {exc}")

    if strict:
        for sub in ["figures/figures_manifest.json", "tables/tables_manifest.json", "plot_data/plot_data_manifest.json"]:
            p = bundle_dir / sub
            if not p.is_file():
                errors.append(f"missing manifest: {sub}")
            else:
                try:
                    json.loads(p.read_text(encoding="utf-8"))
                except Exception as exc:
                    errors.append(f"invalid JSON {sub}: {exc}")

    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate a datasheet output bundle.")
    parser.add_argument("bundle", type=Path, help="Path to datasheets/<slug>")
    parser.add_argument("--strict", action="store_true", help="Require all structured exports and manifests")
    args = parser.parse_args()

    errors = validate(args.bundle, args.strict)
    if errors:
        print(f"VALIDATION FAILED ({len(errors)} issue(s)):")
        for err in errors:
            print(f"  - {err}")
        sys.exit(1)
    print(f"VALIDATION OK: {args.bundle} (strict={args.strict})")


if __name__ == "__main__":
    main()
