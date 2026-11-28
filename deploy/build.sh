#!/usr/bin/env bash
# Empacota o journal para a Lambda em build/: código, journal.toml e dependências.
# numpy tem código nativo: instala o wheel da Lambda (arm64, Python 3.12, glibc do
# Amazon Linux 2023), seja qual for a máquina que roda este script.
set -euo pipefail
cd "$(dirname "$0")/.."

rm -rf build
mkdir -p build
uv export --frozen --no-dev --no-hashes --no-emit-project -o build/requirements.txt >/dev/null
uv pip install --quiet --target build -r build/requirements.txt \
  --python-platform aarch64-manylinux_2_28 --python-version 3.12 --only-binary numpy
cp -r src/journal build/journal
cp journal.toml build/journal.toml
rm -rf build/bin build/numpy/*/tests build/numpy/tests  # só servem em desenvolvimento
find build -name __pycache__ -type d -prune -exec rm -rf {} +
echo "pacote pronto em build/ ($(du -sh build | cut -f1))"
