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
