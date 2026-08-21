# KiCad Scripts

Shared CI and local-check scripts for [Cornucopia](https://github.com/cornucopia-machines)
KiCad hardware projects.

## Usage

Add as a Git submodule at `scripts/` in your hardware repo:

```bash
git submodule add https://github.com/cornucopia-machines/kicad-scripts.git scripts
```

Then run checks locally from the repo root:

```bash
scripts/kicad-check.sh
```

## Scripts

### `check-lcsc-parts.py`

Validates that every assembled, in-BOM component has an `LCSC Part` number (required for JLCPCB
PCBA). Auto-detects the root schematic from the single `.kicad_pro` file in the current directory.

### `kicad-check.sh`

Local runner that executes ERC, DRC, and the LCSC part check in parallel, then runs any
project-specific checks found in `checks/*.py` at the repo root.

## Project-specific checks

Place additional check scripts in a `checks/` directory at the repo root. Any `*.py` file found
there will be executed by `kicad-check.sh` after the standard checks. Each script should exit 0
on success, non-zero on failure.

Example: `checks/check-pin-capabilities.py` for ESP32 GPIO constraint validation.

## CI integration

In your GitHub Actions workflow, check out with submodules and call the scripts directly:

```yaml
- uses: actions/checkout@v6
  with:
    fetch-depth: 0
    submodules: true

- name: Check LCSC part numbers
  run: python3 scripts/check-lcsc-parts.py

- name: Run project-specific checks
  run: |
    for check in checks/*.py; do
      [ -f "$check" ] && python3 "$check"
    done
```
