#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"

BUILD_DIR="dist/lambda"
ARTIFACT="dist/api.zip"

rm -rf "$BUILD_DIR" "$ARTIFACT"
mkdir -p "$BUILD_DIR"

uv export --no-dev --format requirements-txt -o dist/requirements.txt >/dev/null
uv pip install \
  --target "$BUILD_DIR" \
  --python-platform aarch64-manylinux2014 \
  --python-version 3.14 \
  --no-compile \
  -r dist/requirements.txt

cp -R src/app "$BUILD_DIR/app"
cp -R templates "$BUILD_DIR/templates"

find "$BUILD_DIR" -name '__pycache__' -type d -prune -exec rm -rf {} +
find "$BUILD_DIR" -name '*.dist-info' -type d -prune -exec rm -rf {} +

(
  cd "$BUILD_DIR"
  zip -qr "../$(basename "$ARTIFACT")" .
)

echo "Artefacto generado en $ARTIFACT"
