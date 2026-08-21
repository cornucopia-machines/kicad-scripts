#!/usr/bin/env bash
# Run all KiCad checks (ERC, DRC, LCSC parts) for the project in the current
# directory, plus any project-specific checks found in checks/*.py.
#
# The project is auto-detected from the single .kicad_pro file in the repo root.
# This script is meant to live in a shared submodule (e.g. scripts/) and be
# invoked from the repo root:
#
#     scripts/kicad-check.sh          # from repo root
#     bash scripts/kicad-check.sh     # also fine
set -euo pipefail

# cd to repo root (one level up from this script's directory, i.e. the submodule)
cd "$(dirname "$0")/.."

# Auto-detect project files from the single .kicad_pro
mapfile -t pro_files < <(ls *.kicad_pro 2>/dev/null)
if [ "${#pro_files[@]}" -eq 0 ]; then
    echo "error: no .kicad_pro file found in $(pwd)" >&2
    exit 2
fi
if [ "${#pro_files[@]}" -gt 1 ]; then
    echo "error: multiple .kicad_pro files found: ${pro_files[*]}" >&2
    exit 2
fi

base="${pro_files[0]%.kicad_pro}"
sch="${base}.kicad_sch"
pcb="${base}.kicad_pcb"

echo "Project: ${base}"
echo "Running checks with KiCad $(kicad-cli version)"

# --- ERC & DRC in parallel ---

erc_report="${base}-erc.rpt"
drc_report="${base}-drc.rpt"

kicad-cli sch erc --exit-code-violations -o "$erc_report" "$sch" 2>/dev/null &
erc_pid=$!
kicad-cli pcb drc --exit-code-violations -o "$drc_report" "$pcb" 2>/dev/null &
drc_pid=$!

erc_rc=0; wait "$erc_pid" || erc_rc=$?
drc_rc=0; wait "$drc_pid" || drc_rc=$?

if [ "$erc_rc" -ne 0 ]; then
    printf "\n--- ERC violations (%s) ---\n" "$erc_report"
    cat "$erc_report"
fi
if [ "$drc_rc" -ne 0 ]; then
    printf "\n--- DRC violations (%s) ---\n" "$drc_report"
    cat "$drc_report"
fi

# --- LCSC part number check (from this scripts directory) ---

script_dir="$(cd "$(dirname "$0")" && pwd)"
lcsc_rc=0; python3 "$script_dir/check-lcsc-parts.py" || lcsc_rc=$?

# --- Project-specific checks (checks/*.py) ---

checks_rc=0
if compgen -G "checks/*.py" > /dev/null; then
    for check in checks/*.py; do
        printf "\n--- Running %s ---\n" "$check"
        rc=0; python3 "$check" || rc=$?
        if [ "$rc" -ne 0 ]; then
            checks_rc=1
        fi
    done
fi

# --- Summary ---

if [ "$erc_rc" -eq 0 ] && [ "$drc_rc" -eq 0 ] && [ "$lcsc_rc" -eq 0 ] && [ "$checks_rc" -eq 0 ]; then
    printf "\n✅ All KiCad checks passed!\n"
    # macOS sound feedback (silent fail if not available)
    afplay /System/Library/Sounds/Hero.aiff 2>/dev/null &
else
    printf "\n❌ Some KiCad checks failed!\n"
    afplay /System/Library/Sounds/Basso.aiff 2>/dev/null &
fi
