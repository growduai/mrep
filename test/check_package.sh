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
if [[ ${archive##*/} == aip-core-* ]]; then
    [[ ! -e "$NATIVE_PACKAGE/extensions" ]]
    mkdir "$tmp/empty" "$tmp/home"
    standalone() {
        env -i HOME="$tmp/home" PATH="$tmp/empty" "$NATIVE_PACKAGE/bin/aip" \
            --workspace "$tmp/独立 工作区" --json "$@"
    }
    standalone workspace init --path "$tmp/独立 工作区" >/dev/null
    standalone person create --name Teacher --bio Fixture >/dev/null
    revision=$(standalone person commit Teacher -m fixture | jq -er '.data.commit_id | strings | select(length>0)')
    standalone person history Teacher | jq -e --arg rev "$revision" '.data | .. | strings | select(.==$rev)' >/dev/null
    echo "PASS: core person revision persists with empty PATH and isolated HOME"
    exit 0
fi
CHECK_RENDER=1 bash "$base/check_script_native.sh" "$NATIVE_PACKAGE/bin/aip" "$NATIVE_PACKAGE/extensions/aiv/bin/aiv"
echo "PASS: standalone video delivery without installing aik"
bash "$base/check_script_native.sh" "$NATIVE_PACKAGE/bin/aip" \
    "$NATIVE_PACKAGE/extensions/aiv/bin/aiv" "$NATIVE_PACKAGE/extensions/aik/bin/aik"
