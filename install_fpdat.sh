#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SDK_LIB_DIR="${SCRIPT_DIR}/fpsdk/lib"
TARGET_DIR="${1:-/usr/local/lib}"
LIB_NAME="libFpDat_64.so"

print_usage() {
    cat <<EOF
Usage: $(basename "$0") [target_dir]

Detect the current CPU architecture and install the matching ${LIB_NAME}
from fpsdk/lib/<arch>/ into the target dynamic library directory.

Examples:
  $(basename "$0")
  $(basename "$0") /usr/lib
EOF
}

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
    print_usage
    exit 0
fi

ARCH="$(uname -m)"
case "${ARCH}" in
    x86_64|amd64)
        SDK_ARCH_DIR="${SDK_LIB_DIR}/x86_64"
        ;;
    aarch64|arm64)
        SDK_ARCH_DIR="${SDK_LIB_DIR}/arm64"
        ;;
    *)
        echo "Unsupported architecture: ${ARCH}" >&2
        exit 1
        ;;
esac

SOURCE_LIB="${SDK_ARCH_DIR}/${LIB_NAME}"
TARGET_LIB="${TARGET_DIR}/${LIB_NAME}"

if [[ ! -f "${SOURCE_LIB}" ]]; then
    echo "SDK data library not found: ${SOURCE_LIB}" >&2
    exit 1
fi

if [[ ! -d "${TARGET_DIR}" ]]; then
    echo "Target directory does not exist: ${TARGET_DIR}" >&2
    exit 1
fi

echo "Detected architecture: ${ARCH}"
echo "Installing ${SOURCE_LIB} -> ${TARGET_LIB}"

install -m 0644 "${SOURCE_LIB}" "${TARGET_LIB}"
ldconfig

echo "Installed successfully."
ldconfig -p | grep "${LIB_NAME}" || true
