#!/usr/bin/env python3
"""Fail CI if any assembled, in-BOM component is missing an LCSC Part number.

The BOM's `LCSC Part` field is JLCPCB's assembly key — without it a part
can't be ordered/placed, so a missing value here is a hard production
blocker, not a style nit.

Three schematic-level exclusions are honored, rather than a hardcoded
reference allowlist:
  * DNP (Do-Not-Populate)     -> handled by kicad-cli's --exclude-dnp.
  * Exclude from bill of materials (in_bom=no, e.g. test points) -> kicad-cli
    drops these rows from the export entirely; nothing to do here.
  * Exclude from board (on_board=no, e.g. bare test pads with no placed
    part) -> still appears in the BOM export, so skipped explicitly below.

The root schematic is auto-detected from the single .kicad_pro file in the
current directory, or can be specified explicitly as a positional argument.

Usage (from repo root):
    python3 scripts/check-lcsc-parts.py
    python3 scripts/check-lcsc-parts.py path/to/project.kicad_sch
    python3 scripts/check-lcsc-parts.py --bom /path/to/already-exported-bom.csv

Exit codes: 0 = OK, 1 = missing LCSC part(s) found, 2 = tooling/usage error.
"""
import argparse
import csv
import glob
import subprocess
import sys
import tempfile


def find_root_schematic():
    """Auto-detect the root .kicad_sch from the single .kicad_pro in cwd."""
    pros = glob.glob("*.kicad_pro")
    if len(pros) == 0:
        sys.exit("error: no .kicad_pro file found in current directory")
    if len(pros) > 1:
        sys.exit(f"error: multiple .kicad_pro files found: {', '.join(sorted(pros))}")
    base = pros[0].removesuffix(".kicad_pro")
    sch = f"{base}.kicad_sch"
    return sch


def export_bom(schematic):
    """Export the non-DNP BOM to a temp CSV and return its path."""
    tmp = tempfile.NamedTemporaryFile(suffix=".csv", delete=False)
    tmp.close()
    try:
        subprocess.run(
            ["kicad-cli", "sch", "export", "bom",
             "--exclude-dnp",
             "--fields", "Reference,Value,LCSC Part,EXCLUDE_FROM_BOARD",
             "--labels", "Reference,Value,LCSC,ExBoard",
             "--group-by", "Value,Footprint,LCSC Part",
             "--output", tmp.name,
             schematic],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except FileNotFoundError:
        sys.exit("error: kicad-cli not found on PATH")
    except subprocess.CalledProcessError as exc:
        sys.exit(f"error: kicad-cli bom export failed (exit {exc.returncode})")
    return tmp.name


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "schematic", nargs="?", default=None,
        help="root .kicad_sch to check (default: auto-detect from .kicad_pro)",
    )
    parser.add_argument(
        "--bom",
        help="use a pre-exported BOM CSV instead of running kicad-cli "
             "(must include Reference, LCSC and ExBoard columns)",
    )
    args = parser.parse_args()

    schematic = args.schematic or find_root_schematic()
    bom_path = args.bom or export_bom(schematic)

    with open(bom_path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    if not rows:
        sys.exit("error: BOM export is empty - check field/label names match "
                  "the schematic's symbol fields")

    missing = []
    excluded = []
    for row in rows:
        if row.get("LCSC", "").strip():
            continue
        if row.get("ExBoard", "").strip():
            excluded.append(row["Reference"])
            continue
        missing.append((row["Reference"], row.get("Value", "")))

    for refs in excluded:
        print(f"note: {refs} excluded from board - skipping LCSC check")

    if missing:
        print()
        for refs, value in missing:
            print(f"MISSING LCSC PART: {refs} ({value})")
        print(f"\nFAIL: {len(missing)} BOM group(s) missing an LCSC part number.")
        return 1

    print(f"OK: all {len(rows)} BOM group(s) have an LCSC part number "
          f"({len(excluded)} excluded from board).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
