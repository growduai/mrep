#!/bin/bash
# Synthetic lifecycle test. Never accepts a user workspace.
set -euo pipefail
base=$(cd "$(dirname "$0")/.." && pwd -P)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
root=$(cd "$tmp" && pwd -P)
cap="$root/extension"
mkdir -p "$cap/bin" "$root/docs" "$root/knowledge/content/"{series,documents}
cp "$1" "$root/aip"
cp "$2" "$cap/bin/aik"
cp "${3:-$base/repo/aik/capability.toml}" "$cap/"
cd "$root"
if [[ -z ${3:-} ]]; then
    policy='(version 1)(allow default)(deny network*)(deny process-exec)(allow process-exec (literal (param "CORE")) (literal (param "DOC")))'
    isolated() {
        PATH='' /usr/bin/sandbox-exec -p "$policy" -D "CORE=$root/aip" -D "DOC=$cap/bin/aik" "$@"
    }
    if isolated /usr/bin/true 2>/dev/null; then echo "exec isolation failed" >&2; exit 1; fi
else
    isolated() { PATH='' "$@"; }
fi
core() { isolated "$root/aip" --workspace "$root/ws" --json "$@"; }
catalog() { isolated "$cap/bin/aik" --knowledge "$root/knowledge" --collection math "$@"; }
printf '%s\n' '{"items":[{"id":"math","file":"math.json"}]}' >knowledge/content/collections.json
printf '%s\n' '{"id":"math","title":"数学","series_order":["g"]}' >knowledge/content/math.json
printf '%s\n' '{"id":"g","collection_id":"math","title":"几何"}' >knowledge/content/series/math-g.json
printf '%s\n' '{"series_id":"g","collection_id":"math","items":[{"id":"b","order":2},{"id":"a","order":1}]}' >knowledge/content/documents/math-g.json
catalog --queue > queue.json
core workspace init --path "$root/ws" >/dev/null
core person create --name Teacher --bio Fixture >/dev/null
core capability install "$cap" >/dev/null
for p in input.read output.write; do core capability grant aik "$p" >/dev/null; done
core capability enable aik >/dev/null
core capability person Teacher load aik >/dev/null
next_item() { core task next --person Teacher --queue queue.json | jq -r .data.next.id; }
for item in a b; do
    [[ $(next_item) == "$item" ]]
    if [[ $item == a ]]; then echo 三角形有三条边。; else echo 正方形有四条边。; fi > body.md
    digest=$(openssl dgst -sha256 -r body.md | cut -d' ' -f1)
    jq -n --slurpfile queue queue.json --arg id "$item" --arg hash "$digest" '
    [{kind:"tool",name:"aik",content:({operation:"document.propose",document_queue:$queue[0],item_id:$id,
    inputs:[{kind:"document",path:"in/body.md",sha256:$hash}],output_dir:"out",options:{title:$id}}|tojson)},
    {kind:"review"},{kind:"deliver"}]' >steps.json
    task=$(core task create --person Teacher --title "$item" --goal fixture --steps steps.json | jq -er .data.task_id)
    step=$(core task show "$task" | jq -er .data.steps[0].step_id)
    core task stage "$task" "$step" in/body.md body.md >/dev/null
    core task run "$task" | jq -e '.data.state=="ReviewRequired"' >/dev/null
    [[ $(next_item) == "$item" ]]
    core task accept "$task" >/dev/null
    core task export-master "$task" --person Teacher --output "$root/docs/$item.md" > receipt.json
    catalog --root "$root" --register receipt.json | jq -e '.status=="approved"' >/dev/null
    grep -Fxf body.md "docs/$item.md" >/dev/null
done
[[ $(next_item) == null ]]
catalog --queue | jq -e 'map(.id)==["a","b"] and all(.status=="approved")' >/dev/null
echo "PASS: two native documents, aip/aik only, empty PATH"
