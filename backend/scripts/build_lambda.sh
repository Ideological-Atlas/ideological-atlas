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

# Lambda cannot store bytecode: without it, every cold start compiles all the code again, which took
# two thirds of the start. The dates inside the package are not reliable, so they are not checked.
# Only a final 3.14 writes the bytecode that Lambda reads (magic number 3627); previews do not.
PYTHON="${LAMBDA_PYTHON:-$(uv python find --no-project '>=3.14.0,<3.15' 2>/dev/null || true)}"
if [ -n "$PYTHON" ] && "$PYTHON" -c \
  'import importlib.util as u, sys; sys.exit(u.MAGIC_NUMBER[:2] != (3627).to_bytes(2, "little"))'
then
  "$PYTHON" -m compileall -q -j 0 --invalidation-mode unchecked-hash \
    -s "$BUILD_DIR" -p /var/task "$BUILD_DIR"
else
  echo "WARNING: no final Python 3.14 was found, so the package has no bytecode and starts slower." >&2
  echo "Run 'uv self update && uv python install 3.14' or set LAMBDA_PYTHON." >&2
fi

(
  cd "$BUILD_DIR"
  zip -qr "../$(basename "$ARTIFACT")" .
)

echo "Artefacto generado en $ARTIFACT"
