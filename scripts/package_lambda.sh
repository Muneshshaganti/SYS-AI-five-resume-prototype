#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3}"
PACKAGE_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/sys-ai-ats-lambda.XXXXXX")"
PACKAGE_DIR="$PACKAGE_ROOT/package"
mkdir -p "$PACKAGE_DIR/app/schemas" "$PACKAGE_DIR/app/services"

"$PYTHON_BIN" -m pip install \
  --disable-pip-version-check \
  --no-compile \
  --requirement "$ROOT_DIR/backend/requirements_s3.txt" \
  --target "$PACKAGE_DIR"

cp "$ROOT_DIR/lambda_function.py" "$ROOT_DIR/ats_scoring_core.py" "$PACKAGE_DIR/"
cp "$ROOT_DIR/backend/jd_versioning.py" "$PACKAGE_DIR/"
cp "$ROOT_DIR/backend/app/__init__.py" "$PACKAGE_DIR/app/__init__.py"
cp "$ROOT_DIR/backend/app/schemas/__init__.py" "$PACKAGE_DIR/app/schemas/__init__.py"
cp "$ROOT_DIR/backend/app/schemas/ats.py" "$PACKAGE_DIR/app/schemas/ats.py"
cp "$ROOT_DIR/backend/app/services/__init__.py" "$PACKAGE_DIR/app/services/__init__.py"
cp "$ROOT_DIR/backend/app/services/ats_scoring.py" "$PACKAGE_DIR/app/services/ats_scoring.py"

(
  cd "$PACKAGE_DIR"
  zip -qr "$PACKAGE_ROOT/sys-ai-ats-lambda.zip" .
)

printf 'Lambda package created at %s\n' "$PACKAGE_ROOT/sys-ai-ats-lambda.zip"
