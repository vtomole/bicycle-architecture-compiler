#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$0")/.." || exit 1

if ! command -v python >/dev/null 2>&1; then
    echo "Error: python is required but was not found on PATH."
    exit 1
fi

if ! command -v cargo >/dev/null 2>&1; then
    echo "Error: cargo is required to build bicycle_compiler."
    echo "Install Rust with rustup, then rerun this script."
    exit 1
fi

if [ ! -d ".venv" ]; then
    python -m venv .venv
fi

. .venv/bin/activate

python -m pip install --upgrade pip
python -m pip install -r optional_dependencies.txt

cargo build --release -F rsgridsynth
./scripts/generate_measurement_tables.sh

echo
echo "Notebook setup complete."
echo "Open notebooks/qiskit_to_pbc.ipynb with the .venv Python interpreter."
