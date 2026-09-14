#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"

BUILD_DIR="dist/lambda"
ARTIFACT="dist/api.zip"

rm -rf "$BUILD_DIR" "$ARTIFACT"
mkdir -p "$BUILD_DIR"

uv export --no-dev --format requirements-txt -o dist/requirements.txt >/dev/null
# Amazon Linux 2023 (the Lambda runtime) ships glibc 2.34, so manylinux_2_28 wheels are safe and
# newer binary wheels (for example argon2-cffi-bindings) are only published for that baseline.
uv pip install \
  --target "$BUILD_DIR" \
  --python-platform aarch64-manylinux_2_28 \
  --python-version 3.14 \
  --no-compile \
  -r dist/requirements.txt

cp -R src/app "$BUILD_DIR/app"
cp -R templates "$BUILD_DIR/templates"

find "$BUILD_DIR" -name '__pycache__' -type d -prune -exec rm -rf {} +
# Keep *.dist-info: importlib.metadata (used by email-validator and others) needs it at runtime.

(
  cd "$BUILD_DIR"
  zip -qr "../$(basename "$ARTIFACT")" .
)

echo "Artefacto generado en $ARTIFACT"
