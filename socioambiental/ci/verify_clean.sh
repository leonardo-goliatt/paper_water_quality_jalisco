#!/usr/bin/env bash
# Run on a genuinely clean machine; requires network to install packages,
# Python version from .python-version, and the frozen source feature files.
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
python_bin="${PYTHON_BIN:-python3}"
run_id="${1:-clean-$(date -u +%Y%m%dT%H%M%SZ)}"
venv="$(mktemp -d)"
trap 'rm -rf -- "$venv"' EXIT
"$python_bin" -m venv "$venv"
"$venv/bin/python" -m pip install -r "$root/requirements.txt"
"$venv/bin/python" -m pip check
"$venv/bin/python" "$root/tests/verify_environment.py"
"$venv/bin/python" "$root/run_all.py" --profile core --run-id "$run_id"
echo "Clean core acceptance: $root/runs/$run_id/manifest.json"
