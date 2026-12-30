#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

PYTHON_BIN="${PYTHON_BIN:-python3}"
VENV_DIR="${LUNA_VENV_DIR:-${TMPDIR:-/tmp}/nba-totals-lab-luna-venv}"
OUTPUT_DIR="${TMPDIR:-/tmp}/luna-shadow-check"
mkdir -p "$OUTPUT_DIR"

# Use the current Python if it already meets requirements.txt (works offline).
has_requirements() {
  "$1" - <<'PY' >/dev/null 2>&1
from importlib.metadata import version
major, minor = (int(part) for part in version("jsonschema").split(".")[:2])
raise SystemExit(0 if (4, 21) <= (major, minor) < (5, 0) else 1)
PY
}

if has_requirements "$PYTHON_BIN"; then
  VENV_DIR="(none, current Python already meets requirements)"
else
  if [[ ! -x "$VENV_DIR/bin/python" ]]; then
    "$PYTHON_BIN" -m venv "$VENV_DIR"
  fi
  PYTHON_BIN="$VENV_DIR/bin/python"
fi

echo "== LUNA 0.7 / 0.8 local verification =="
echo "Repository: $ROOT"
echo "Virtual environment: $VENV_DIR"
echo "Python: $("$PYTHON_BIN" --version)"

has_requirements "$PYTHON_BIN" || "$PYTHON_BIN" -m pip install -r LUNA/LUNA-0.7/requirements.txt

echo
echo "== 1/4 Validate LUNA 0.6 reference package =="
"$PYTHON_BIN" LUNA/LUNA-0.7/validate_handoff.py

echo
echo "== 2/4 Build local-only JUPITER shadow envelope =="
"$PYTHON_BIN" LUNA/LUNA-0.8/build_shadow_handoff.py \
  --output "$OUTPUT_DIR/example-jupiter-shadow-envelope.json"

echo
echo "== 3/4 Run LUNA 0.7 tests =="
"$PYTHON_BIN" -m unittest discover -s LUNA/LUNA-0.7/tests -v

echo
echo "== 4/4 Run LUNA 0.8 tests =="
"$PYTHON_BIN" -m unittest discover -s LUNA/LUNA-0.8/tests -v

echo
echo "ALL CHECKS PASSED."
echo "Shadow envelope: $OUTPUT_DIR/example-jupiter-shadow-envelope.json"
echo "This is a local dry-run artifact only; no network delivery or model mutation occurred."
