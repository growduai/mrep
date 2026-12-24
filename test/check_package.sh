#!/bin/bash
set -euo pipefail
base=$(cd "$(dirname "$0")" && pwd -P)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
archive=$(cd "$(dirname "$1")" && pwd -P)/$(basename "$1")
(cd "$(dirname "$archive")" && shasum -a 256 -c "$(basename "$archive").sha256")
tar -xzf "$archive" -C "$tmp"
export NATIVE_PACKAGE="$tmp/$(basename "$archive" .tar.gz)"
cd "$tmp"
bash "$base/check_script_native.sh" "$NATIVE_PACKAGE/bin/aip" \
    "$NATIVE_PACKAGE/extensions/aiv/bin/aiv" "$NATIVE_PACKAGE/extensions/aik/bin/aik"
