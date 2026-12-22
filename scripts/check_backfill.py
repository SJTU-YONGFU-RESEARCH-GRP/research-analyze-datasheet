#!/usr/bin/env python3
"""Scan datasheets/*/metadata.json and report bundles older than current SKILL_VERSION."""

import argparse
import json
import re
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
CHANGELOG = SKILL_DIR / "CHANGELOG.md"


def current_skill_version() -> str:
    if CHANGELOG.is_file():
        m = re.search(r"Current version:\s*\*\*`([^`]+)`\*\*", CHANGELOG.read_text(encoding="utf-8"))
        if m:
            return m.group(1)
    return "1.0.0"


def main() -> None:
    parser = argparse.ArgumentParser(description="Check which datasheet bundles need backfill/reprocessing.")
    parser.add_argument("datasheets_dir", type=Path, nargs="?", default=Path("datasheets"))
    parser.add_argument("--expected-version", help="Override target skill version")
    args = parser.parse_args()

    target = args.expected_version or current_skill_version()
    stale = []
    up_to_date = []

    for meta_path in sorted(args.datasheets_dir.glob("*/metadata.json")):
        bundle = meta_path.parent
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        ver = meta.get("skill_version", "unknown")
        has_fidelity = (bundle / "fidelity_report.json").is_file()
        if ver != target or not has_fidelity:
            stale.append((bundle.name, ver, has_fidelity))
        else:
            up_to_date.append((bundle.name, ver))

    print(f"Target skill version: {target}")
    print(f"Up-to-date ({len(up_to_date)}): {', '.join(n for n, _ in up_to_date) or 'none'}")
    if stale:
        print(f"Needs backfill ({len(stale)}):")
        for name, ver, has_fid in stale:
            print(f"  - {name} (skill_version={ver}, fidelity_report={has_fid})")
        sys.exit(1)
    print("All analyzed datasheets are up-to-date.")


if __name__ == "__main__":
    main()
