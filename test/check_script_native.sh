#!/bin/bash
set -euo pipefail
base=$(cd "$(dirname "$0")/.." && pwd -P)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cap="$tmp/extension"
mkdir -p "$cap/bin"
cp "$2" "$cap/bin/aiv"
cp "$base/repo/aiv/capability.toml" "$cap/"
app=$1
core() { PATH='' "$app" --workspace "$tmp/ws" --json "$@"; }
core workspace init --path "$tmp/ws" >/dev/null
core person create --name Teacher --bio Fixture >/dev/null
core capability install "$cap" >/dev/null
for p in input.read output.write; do core capability grant aiv "$p" >/dev/null; done
core capability enable aiv >/dev/null
printf '# 几何\n三角形有三条边。正方形有四条边。\n' > "$tmp/doc.md"
hash=$(openssl dgst -sha256 -r "$tmp/doc.md" | cut -d' ' -f1)
jq -n --arg hash "$hash" '[{kind:"tool",name:"aiv",content:({operation:"script.propose",
    inputs:[{kind:"document",path:"in/doc.md",sha256:$hash}],output_dir:"out",options:{max_chars:9}}|tojson)},
    {kind:"review"},{kind:"deliver"}]' > "$tmp/steps.json"
create_task() { core task create --person Teacher --title geometry --goal fixture --steps "$1"; }
jq 'del(.[1])' "$tmp/steps.json" > "$tmp/skip.json"
if create_task "$tmp/skip.json" > /dev/null 2>&1; then exit 1; fi
task=$(create_task "$tmp/steps.json" | jq -er .data.task_id)
step=$(core task show "$task" | jq -er .data.steps[0].step_id)
core task stage "$task" "$step" in/doc.md "$tmp/doc.md" >/dev/null
core task run "$task" | jq -e '.data.state=="ReviewRequired"' >/dev/null
[[ $(cat "$tmp/ws/staging/tasks/$task/$step/out/script.md") == 三角形有三条边。 ]]
core task show "$task" | jq -e '.data.steps[2].status=="pending"' >/dev/null
echo "PASS: standalone script awaiting review"
# Only synthetic fixtures in this temporary workspace.
reject_accept() {
    if core task accept "$task" "$@" >/dev/null 2>&1; then exit 1; fi
    core task show "$task" | jq -e '.data.state=="ReviewRequired"' >/dev/null
}
original=$(core task script-review "$task" | jq -er .data.sha256)
reject_accept
core task script-review "$task" --return-note "换用第二句" | jq -e '.data.status=="returned"' >/dev/null
reject_accept --script-sha256 "$original"
printf '正方形有四条边。' > "$tmp/revision.md"
revision=$(core task script-review "$task" --revision "$tmp/revision.md" | jq -er 'select(.data.revision==2) | .data.sha256')
reject_accept --script-sha256 "$original"
source_path="$tmp/ws/staging/tasks/$task/$step/in/doc.md"
echo changed > "$source_path"
reject_accept --script-sha256 "$revision"
cp "$tmp/doc.md" "$source_path"
core task accept "$task" --script-sha256 "$revision" | jq -e '.data.state=="Completed"' >/dev/null
echo "PASS: returned, revised, checked source and version"
echo changed > "$tmp/ws/staging/tasks/$task/$step/out/script.md"
core task script-review "$task" | jq -e '.data.status=="accepted" and .data.revision==2 and .data.body=="正方形有四条边。"' >/dev/null
if core task script-review "$task" --return-note late >/dev/null 2>&1; then exit 1; fi
echo "PASS: accepted snapshot survives staging edits"
