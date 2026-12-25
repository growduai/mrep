#!/bin/bash
set -euo pipefail
base=$(cd "$(dirname "$0")" && pwd -P)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
archive=$(cd "$(dirname "$1")" && pwd -P)/$(basename "$1")
(cd "$(dirname "$archive")" && shasum -a 256 -c "$(basename "$archive").sha256")
NATIVE_ARCHIVE_SHA256=$(shasum -a 256 "$archive" | cut -d' ' -f1)
export NATIVE_ARCHIVE_SHA256
tar -xzf "$archive" -C "$tmp"
export NATIVE_PACKAGE="$tmp/$(basename "$archive" .tar.gz)"
report_dir=${NATIVE_REPORT_DIR:-}
if [[ -n "$report_dir" ]]; then
    mkdir -p "$report_dir"
    report_dir=$(cd "$report_dir" && pwd -P)
fi
cd "$tmp"
[[ -s "$NATIVE_PACKAGE/studio.md" ]]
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
bash "$base/check_native_macos.sh" "$NATIVE_PACKAGE/bin/aip" \
    "$NATIVE_PACKAGE/extensions/aik/bin/aik" "$NATIVE_PACKAGE/extensions/aik/capability.toml"
PREVIEW_OUTPUT="$tmp/fixture.mp4" CHECK_RENDER=1 bash "$base/check_script_native.sh" "$NATIVE_PACKAGE/bin/aip" "$NATIVE_PACKAGE/extensions/aiv/bin/aiv"
echo "PASS: standalone video delivery without installing aik"
python3 "$base/check_provider_wizard.py" "$NATIVE_PACKAGE/bin/aip" "$tmp/fixture.mp4"
python3 "$base/check_studio.py" "$NATIVE_PACKAGE/bin/aip" "$tmp/fixture.mp4"
TEST_IDENTITY_CLIP="$tmp/fixture.mp4" CHECK_RENDER=1 bash "$base/check_script_native.sh" \
    "$NATIVE_PACKAGE/bin/aip" "$NATIVE_PACKAGE/extensions/aiv/bin/aiv"
NATIVE_REPORT_FILE="$tmp/report.json" bash "$base/check_script_native.sh" "$NATIVE_PACKAGE/bin/aip" \
    "$NATIVE_PACKAGE/extensions/aiv/bin/aiv" "$NATIVE_PACKAGE/extensions/aik/bin/aik"
if [[ -n "$report_dir" ]]; then
    jq -e --arg digest "$NATIVE_ARCHIVE_SHA256" '
        .fixture == true and .package.sha256 == $digest and .package.edition == "standard"
        and .recovery.verified_restores == 2 and .recovery.state == "Failed"
    ' "$tmp/report.json" >/dev/null
    mv "$tmp/report.json" "$report_dir/$(basename "$archive" .tar.gz).report.json"
fi
