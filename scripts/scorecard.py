#!/usr/bin/env python3
"""Compute a repo-wide quantitative scorecard across datasheets/*/ bundles.

Acts as the evaluation & regression gate for Skill-Level RSI:
- Supports --baseline <scorecard.json> to fail (exit 1) if any bundle regresses.
- Writes machine-readable JSON scorecard with --out.
"""

import argparse
import json
import sys
from pathlib import Path

EXPECTED_ARTIFACTS = [
    "datasheet.pdf", "datasheet.md", "summary.md", "application.md",
    "functional.md", "timing.md", "layout.md", "equations.md",
    "metadata.json", "specs.json", "specs.csv", "pins.csv",
    "package.csv", "bom.csv", "revision_history.csv", "audit_manifest.json",
    "fidelity_report.json", "family.csv", "modes.csv", "plot_stats.csv",
    "equations.json", "design_rules.json", "transfer_function.json",
    "related_docs.csv", "chunks.jsonl",
]


def score_bundle(bundle: Path) -> dict:
    meta = json.loads((bundle / "metadata.json").read_text(encoding="utf-8"))
    fid_path = bundle / "fidelity_report.json"
    fid = json.loads(fid_path.read_text(encoding="utf-8")) if fid_path.is_file() else None

    present = sum(1 for f in EXPECTED_ARTIFACTS if (bundle / f).is_file())
    coverage_ratio = present / len(EXPECTED_ARTIFACTS)

    # Component scores (sum = 100)
    s_struct = 20.0 if fid is not None else 0.0
    if fid:
        pc = fid["pins_check"]
        s_pins = 20.0 if (pc["count_ok"] and not pc["duplicates"] and not pc["unmatched_pin_names"]) else 10.0
        s_specs = 25.0 * (fid["specs_check"]["match_rate_pct"] / 100.0)
        clipped = len(fid["figures_check"]["possible_clipped_edges"])
        s_figs = max(0.0, 15.0 - 3.0 * clipped)
        plot_issues = len(fid["plot_data_check"]["issues"])
        s_plots = 10.0 if plot_issues == 0 else max(0.0, 10.0 - 3.0 * plot_issues)
    else:
        s_pins = s_specs = s_figs = s_plots = 0.0
    s_cov = 10.0 * coverage_ratio

    total = round(s_struct + s_pins + s_specs + s_figs + s_plots + s_cov, 2)
    return {
        "slug": bundle.name,
        "skill_version": meta.get("skill_version", "unknown"),
        "artifact_coverage": f"{present}/{len(EXPECTED_ARTIFACTS)}",
        "specs_match_pct": fid["specs_check"]["match_rate_pct"] if fid else 0.0,
        "clipped_figures": len(fid["figures_check"]["possible_clipped_edges"]) if fid else None,
        "plot_issues": len(fid["plot_data_check"]["issues"]) if fid else None,
        "score": total,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Compute Skill-Level RSI scorecard across datasheets/.")
    parser.add_argument("datasheets_dir", type=Path, nargs="?", default=Path("datasheets"))
    parser.add_argument("--baseline", type=Path, help="Optional previous scorecard.json for regression gating")
    parser.add_argument("--out", type=Path, help="Write JSON scorecard to this path")
    args = parser.parse_args()

    bundles = [
        score_bundle(p.parent)
        for p in sorted(args.datasheets_dir.glob("*/metadata.json"))
    ]
    avg = round(sum(b["score"] for b in bundles) / max(len(bundles), 1), 2)
    result = {
        "bundle_count": len(bundles),
        "average_score": avg,
        "bundles": bundles,
    }

    print(f"Scorecard ({len(bundles)} bundle(s), avg={avg}/100):")
    for b in bundles:
        print(
            f"  - {b['slug']}: {b['score']}/100 "
            f"(skill={b['skill_version']}, specs={b['specs_match_pct']}%, "
            f"clipped={b['clipped_figures']}, plot_issues={b['plot_issues']}, "
            f"coverage={b['artifact_coverage']})"
        )

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Wrote scorecard -> {args.out}")

    if args.baseline and args.baseline.is_file():
        base = json.loads(args.baseline.read_text(encoding="utf-8"))
        base_map = {b["slug"]: b["score"] for b in base.get("bundles", [])}
        regressions = []
        for b in bundles:
            if b["slug"] in base_map and b["score"] < base_map[b["slug"]]:
                regressions.append((b["slug"], base_map[b["slug"]], b["score"]))
        if regressions:
            print("REGRESSION GATE FAILED:")
            for slug, old, new in regressions:
                print(f"  - {slug}: {old} -> {new}")
            sys.exit(1)
        print("Regression gate: PASS (no score drops)")


if __name__ == "__main__":
    main()
