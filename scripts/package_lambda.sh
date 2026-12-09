#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3}"

# Defaults match the last recorded deployment snapshot. Verify the live
# Lambda runtime and architecture before packaging; override either value
# when AWS reports a different configuration.
LAMBDA_PYTHON_VERSION="${LAMBDA_PYTHON_VERSION:-3.14}"
LAMBDA_ARCH="${LAMBDA_ARCH:-x86_64}"

case "$LAMBDA_ARCH" in
  x86_64)
    PIP_PLATFORM="manylinux2014_x86_64"
    ;;
  arm64|aarch64)
    LAMBDA_ARCH="arm64"
    PIP_PLATFORM="manylinux2014_aarch64"
    ;;
  *)
    echo "Unsupported LAMBDA_ARCH: $LAMBDA_ARCH (use x86_64 or arm64)." >&2
    exit 2
    ;;
esac

if ! [[ "$LAMBDA_PYTHON_VERSION" =~ ^3\.[0-9]+$ ]]; then
  echo "LAMBDA_PYTHON_VERSION must look like 3.14." >&2
  exit 2
fi

PYTHON_ABI="cp$(printf '%s' "$LAMBDA_PYTHON_VERSION" | tr -d '.')"
PACKAGE_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/sys-ai-ats-lambda.XXXXXX")"
PACKAGE_DIR="$PACKAGE_ROOT/package"
mkdir -p "$PACKAGE_DIR/app/schemas" "$PACKAGE_DIR/app/services"

# Resolve binary wheels for the Lambda CPU architecture and CPython ABI.
# This prevents an Apple Silicon Mac from accidentally bundling arm64
# native extensions for an x86_64 Lambda (or the reverse).
"$PYTHON_BIN" -m pip install \
  --disable-pip-version-check \
  --no-compile \
  --platform "$PIP_PLATFORM" \
  --python-version "$LAMBDA_PYTHON_VERSION" \
  --implementation cp \
  --abi "$PYTHON_ABI" \
  --abi abi3 \
  --abi none \
  --only-binary=:all: \
  --requirement "$ROOT_DIR/backend/requirements_s3.txt" \
  --target "$PACKAGE_DIR"

cp "$ROOT_DIR/lambda_function.py" "$ROOT_DIR/ats_scoring_core.py" "$PACKAGE_DIR/"
cp "$ROOT_DIR/backend/jd_versioning.py" "$PACKAGE_DIR/"
cp "$ROOT_DIR/backend/app/__init__.py" "$PACKAGE_DIR/app/__init__.py"
cp "$ROOT_DIR/backend/app/schemas/__init__.py" "$PACKAGE_DIR/app/schemas/__init__.py"
cp "$ROOT_DIR/backend/app/schemas/ats.py" "$PACKAGE_DIR/app/schemas/ats.py"
cp "$ROOT_DIR/backend/app/services/__init__.py" "$PACKAGE_DIR/app/services/__init__.py"
cp "$ROOT_DIR/backend/app/services/ats_scoring.py" "$PACKAGE_DIR/app/services/ats_scoring.py"

ZIP_PATH="$PACKAGE_ROOT/sys-ai-ats-lambda.zip"
(
  cd "$PACKAGE_DIR"
  zip -qr "$ZIP_PATH" .
)

ZIP_SIZE_BYTES="$(wc -c < "$ZIP_PATH" | tr -d ' ')"
ZIP_SHA256="$("$PYTHON_BIN" -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$ZIP_PATH")"
ZIP_SHA256_BASE64="$("$PYTHON_BIN" -c 'import base64,hashlib,sys; print(base64.b64encode(hashlib.sha256(open(sys.argv[1],"rb").read()).digest()).decode())' "$ZIP_PATH")"

printf 'Lambda runtime target: python%s (%s)\n' "$LAMBDA_PYTHON_VERSION" "$LAMBDA_ARCH"
printf 'ZIP_SIZE_BYTES=%s\n' "$ZIP_SIZE_BYTES"
printf 'ZIP_SHA256=%s\n' "$ZIP_SHA256"
printf 'ZIP_SHA256_BASE64=%s\n' "$ZIP_SHA256_BASE64"
printf 'ZIP_PATH=%s\n' "$ZIP_PATH"
