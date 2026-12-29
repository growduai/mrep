#!/bin/bash
set -euo pipefail
base=$(cd "$(dirname "$0")/.." && pwd -P)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
if [[ -n ${NATIVE_PACKAGE:-} ]]; then
    video_dir="$NATIVE_PACKAGE/extensions/aiv"
    doc_dir="$NATIVE_PACKAGE/extensions/aik"
    adapter="$video_dir/bin/render.py"
    font="$video_dir/bin/subtitle.otf"
else
    video_dir="$base/repo/aiv"
    doc_dir="$base/repo/aik"
    adapter="$video_dir/adapters/render.py"
    font="$video_dir/video/pipeline/assets/fonts/AIVSansCJKSC-Regular.otf"
fi
cap="$tmp/extension"
mkdir -p "$cap/bin"
cp "$2" "$cap/bin/aiv"
cp "$video_dir/capability.toml" "$cap/"
app=$1
core() { PATH='' "$app" --workspace "$tmp/ws" --json "$@"; }
core workspace init --path "$tmp/ws" >/dev/null
core person create --name Teacher --bio Fixture >/dev/null
core capability install "$cap" >/dev/null
for p in input.read output.write; do core capability grant aiv "$p" >/dev/null; done
core capability enable aiv >/dev/null
core capability person Teacher load aiv >/dev/null
if [[ -n ${TEST_IDENTITY_CLIP:-} ]]; then
    cp "$TEST_IDENTITY_CLIP" "$tmp/clip.mp4"
    python3 - "$tmp" <<'END'
from PIL import Image
import sys
for role,color in [('portrait','red'),('logo','yellow')]:
    Image.new('RGB',(64,64),color).save(sys.argv[1]+'/'+role+'.png')
END
    echo '{"schema":3,"voice":{"voice_id":"fixture"},"assets":{"mascot":"portrait.png"},"brand":{"name":"Demo","clips":{"intro":"clip.mp4","outro":"clip.mp4"}}}' > "$tmp/model.json"
    core presentation configure Teacher --channel voice --provider local --model fixture >/dev/null
    core presentation configure Teacher --channel video --provider local >/dev/null
    if core presentation import-model Teacher "$tmp/model.json" >/dev/null 2>&1; then exit 1; fi
    core presentation import-model Teacher "$tmp/model.json" --logo "$tmp/logo.png" | jq -e '.data.assets | length==4' >/dev/null
    core person commit Teacher -m identity >/dev/null
fi
printf '# 几何\n三角形有三条边。正方形有四条边。\n' > "$tmp/doc.md"
if [[ -n ${3:-} ]]; then
    CHECK_RENDER=1
    core presentation configure Teacher --channel voice --provider local --model fixture >/dev/null
    core model configure --id math --provider ollama --model geometry --endpoint http://127.0.0.1:1/v1 >/dev/null
    core presentation configure Teacher --channel dialogue --provider math >/dev/null
    commit=$(core person commit Teacher -m fixture | jq -er .data.commit_id)
    mkdir -p "$tmp/aik/bin" "$tmp/knowledge/content/"{series,documents} "$tmp/docs"
    cp "$3" "$tmp/aik/bin/aik"
    cp "$doc_dir/capability.toml" "$tmp/aik/"
    core capability install "$tmp/aik" >/dev/null
    for permission in input.read output.write; do core capability grant aik "$permission" >/dev/null; done
    core capability enable aik >/dev/null
    core capability person Teacher load aik >/dev/null
    echo '{"items":[{"id":"math","file":"math.json"}]}' > "$tmp/knowledge/content/collections.json"
    echo '{"id":"math","title":"数学","series_order":["g"]}' > "$tmp/knowledge/content/math.json"
    echo '{"id":"g","collection_id":"math","title":"几何"}' > "$tmp/knowledge/content/series/math-g.json"
    echo '{"series_id":"g","collection_id":"math","items":[{"id":"b","order":2},{"id":"a","order":1}]}' > "$tmp/knowledge/content/documents/math-g.json"
    catalog() { "$tmp/aik/bin/aik" --knowledge "$tmp/knowledge" --collection math "$@"; }
    catalog --queue > "$tmp/queue.json"
    next_id() { core task next --person Teacher --queue "$tmp/queue.json" | jq -er .data.next.id; }
    [[ $(next_id) == a ]]
    mkdir "$tmp/legacy-runs"
    echo '{"after":"a","history":[]}' > "$tmp/legacy.json"
    import_history() {
        core workspace import-history --person Teacher --queue "$tmp/queue.json" \
            --progress "$tmp/legacy.json" --runs "$tmp/legacy-runs" "$@"
    }
    import_history | jq -e '.data | .legacy_next=="b" and .current_next=="a" and .matches==false and .inserted==false' >/dev/null
    # Synthetic v0.1 article only. Never read or write a user's reviews.
    run_dir="$tmp/legacy-runs/fixture"
    mkdir "$run_dir"
    echo '[]' > "$run_dir/catalog.json"
    echo 'Fixture' > "$run_dir/article.md"
    echo '{"run_id":"fixture","status":"local_preview"}' > "$run_dir/run.json"
    legacy_digest() { openssl dgst -sha256 -r "$run_dir/$1" | cut -d' ' -f1; }
    jq -n --arg article "$(legacy_digest article.md)" --arg catalog "$(legacy_digest catalog.json)" '
        {schema_version:2,run_id:"fixture",user:"demo",instance:"fixture",status:"local_preview",
         task:{collection:"math",document:"a",variant:"test",include_video:false},
         stages:["article"],article:"article.md",checksums:{"article.md":$article,"catalog.json":$catalog}}' > "$run_dir/manifest.json"
    revision=$(legacy_digest manifest.json)
    jq -n --arg revision "$revision" '
        {after:"a",history:[{action:"advance",before:null,after:"a",run_id:"fixture",revision:$revision}]}' > "$tmp/legacy.json"
    jq -n --arg revision "$revision" '
        [{product:"article",reviewer:"fixture",decision:"approved",revision:$revision}]' > "$tmp/reviews.json"
    jq '. + [ (.[0] | .decision="returned") ]' "$tmp/reviews.json" > "$run_dir/product-reviews.json"
    if import_history --apply >/dev/null 2>&1; then echo "accepted superseded review" >&2; exit 1; fi
    cp "$tmp/reviews.json" "$run_dir/product-reviews.json"
    echo changed > "$run_dir/article.md"
    if import_history --apply >/dev/null 2>&1; then echo "accepted changed article" >&2; exit 1; fi
    echo 'Fixture' > "$run_dir/article.md"
    import_history | jq -e '.data | .events==1 and .scope==["demo","fixture","test",false] and .inserted==false' >/dev/null
    snapshot=$(import_history --apply | jq -er '.data | select(.inserted and .live_progress_changed==false) | .snapshot_sha256')
    [[ $(next_id) == a ]]
    # Simulate a separate legacy video queue with a completed rollback.
    cp "$tmp/legacy.json" "$tmp/article-progress.json"
    cp -R "$run_dir" "$tmp/article-run"
    echo 'video checksum fixture' > "$run_dir/video.mp4"
    jq --arg digest "$(legacy_digest video.mp4)" '
        .task.include_video=true | .stages+=["video"] | .video="video.mp4" |
        .checksums["video.mp4"]=$digest' "$tmp/article-run/manifest.json" > "$run_dir/manifest.json"
    revision=$(legacy_digest manifest.json)
    jq --arg revision "$revision" '
        .history[0].revision=$revision | .after=null |
        .history+=[{action:"rollback",run_id:"fixture",before:"a",after:null}]' \
        "$tmp/article-progress.json" > "$tmp/legacy.json"
    jq --arg revision "$revision" '.[0].revision=$revision' "$tmp/reviews.json" > "$run_dir/product-reviews.json"
    if import_history --apply >/dev/null 2>&1; then echo "accepted missing video review" >&2; exit 1; fi
    jq '. + [(.[0] | .product="video")]' "$run_dir/product-reviews.json" > "$tmp/video-reviews.json"
    mv "$tmp/video-reviews.json" "$run_dir/product-reviews.json"
    import_history --apply | jq -e '.data | .inserted and .events==2 and .scope[3] and .matches and .legacy_next=="a"' >/dev/null
    [[ $(next_id) == a ]]
    mv "$run_dir" "$tmp/video-run"
    mv "$tmp/article-run" "$run_dir"
    mv "$tmp/article-progress.json" "$tmp/legacy.json"
    echo "PASS: legacy video requires both reviews and respects rollback"
    echo "PASS: legacy cursor mismatch does not advance live queue"
    digest=$(openssl dgst -sha256 -r "$tmp/doc.md" | cut -d' ' -f1)
    jq -n --slurpfile queue "$tmp/queue.json" --arg hash "$digest" '
        [{kind:"tool",name:"aik",content:({operation:"document.propose",document_queue:$queue[0],item_id:"a",
          inputs:[{kind:"document",path:"in/body.md",sha256:$hash}],output_dir:"out",options:{title:"几何"}}|tojson)},
          {kind:"review"},{kind:"deliver"}]' > "$tmp/document.json"
    doc_task=$(core task create --person Teacher --title geometry --goal fixture --steps "$tmp/document.json" | jq -er .data.task_id)
    doc_step=$(core task show "$doc_task" | jq -er .data.steps[0].step_id)
    core task stage "$doc_task" "$doc_step" in/body.md "$tmp/doc.md" >/dev/null
    core task run "$doc_task" | jq -e '.data.state=="ReviewRequired"' >/dev/null
    [[ $(next_id) == a ]]
    # Same display name and queue in two workspaces, with conflicting environment defaults.
    database_user() { AIP_WORKSPACE="$tmp/ws" PATH='' "$app" --workspace "$tmp/database" --json "$@"; }
    database_user workspace init --path "$tmp/database" >/dev/null
    database_user person create --name Teacher --bio Database >/dev/null
    database_user presentation configure Teacher --channel voice --provider local --model database >/dev/null
    database_user model configure --id database --provider ollama --model sql --endpoint http://127.0.0.1:1/v1 >/dev/null
    database_user presentation configure Teacher --channel dialogue --provider database >/dev/null
    check_model_scope() {
        "$1" model list | jq -e --arg id "$2" '(.data | map(.id))==[$id]' >/dev/null
        "$1" presentation show Teacher | jq -e --arg id "$2" '.data | any(.channel=="dialogue" and .binding.provider==$id)' >/dev/null
        if "$1" model test "$3" > "$tmp/missing.json" 2>&1; then exit 1; fi
        jq -e '.error.code=="E_CONFIG_MISSING"' "$tmp/missing.json" >/dev/null
    }
    check_model_scope database_user database math
    AIP_WORKSPACE="$tmp/database" check_model_scope core math database
    database_user person commit Teacher -m database >/dev/null
    if database_user task show "$doc_task" >/dev/null 2>&1; then echo "foreign draft visible" >&2; exit 1; fi
    if database_user task accept "$doc_task" >/dev/null 2>&1; then echo "foreign review accepted" >&2; exit 1; fi
    core task show "$doc_task" | jq -e '.data.state=="ReviewRequired"' >/dev/null
    core task accept "$doc_task" >/dev/null
    core task export-master "$doc_task" --person Teacher --output "$tmp/docs/a.md" > "$tmp/receipt.json"
    catalog --root "$tmp" --register "$tmp/receipt.json" | jq -e '.id=="a" and .status=="approved"' >/dev/null
    cp "$tmp/docs/a.md" "$tmp/doc.md"
fi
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
voice_config() { core presentation configure Teacher --channel voice --provider local --model "$1" >/dev/null; }
recording() { core task recording "$task" --person Teacher "$@"; }
reject_recording() { if recording "$@" >/dev/null 2>&1; then exit 1; fi; }
# Silent PCM fixture, 8000 Hz mono, 16000 frames.
printf 'RIFF\044\175\000\000WAVEfmt \020\000\000\000\001\000\001\000\100\037\000\000\200\076\000\000\002\000\020\000data\000\175\000\000' > "$tmp/test.wav"
dd if=/dev/zero bs=160 count=200 >> "$tmp/test.wav" 2>/dev/null
voice_config fixture
reject_recording --input "$tmp/test.wav" --script-sha256 "$original"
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
reject_recording
reject_recording --input "$tmp/missing.wav" --script-sha256 "$revision"
reject_recording --input "$tmp/doc.md" --script-sha256 "$revision"
reject_recording --input "$tmp/test.wav" --script-sha256 "$original"
for attempt in 1 2; do
    recording --input "$tmp/test.wav" --script-sha256 "$revision" | jq -e '.data.duration_ms==2000 and .data.voice.model=="fixture"' >/dev/null
done
core person create --name Other --bio Fixture >/dev/null
if core task recording "$task" --person Other >/dev/null 2>&1; then exit 1; fi
voice_config changed
reject_recording
voice_config fixture
recording_hash=$(recording | jq -er .data.recording_sha256)
jq -n --arg parent "$task" '[{kind:"tool",name:"aiv",content:({operation:"storyboard.plan",stage:"storyboard",from_task_id:$parent,options:{subtitle_chars:4},output_dir:"out"}|tojson)},{kind:"deliver"}]' > "$tmp/board.json"
board=$(create_task "$tmp/board.json" | jq -er .data.task_id)
core task run "$board" | jq -e '.data.state=="Completed"' >/dev/null
jq -e --arg hash "$recording_hash" '.recording.recording_sha256==$hash and (.scenes|map(.subtitle)|join(""))=="正方形有四条边。" and .scenes[0].start_ms==0 and .scenes[-1].end_ms==2000' "$tmp/ws/staging/tasks/$board/"*/out/storyboard.json >/dev/null
echo "PASS: storyboard uses reviewed revision and spans recording"
if [[ ${CHECK_RENDER:-0} == 1 ]]; then
    cp "$adapter" "$cap/bin/"
    jq '.[0].content |= (fromjson | .operation="video.render" | .stage="render" | tojson)' "$tmp/board.json" > "$tmp/render.json"
    render_task() {
        render_id=$(create_task "$tmp/render.json" | jq -er .data.task_id)
        "$app" --workspace "$tmp/ws" --json task run "$render_id" >/dev/null
        core task show "$render_id"
    }
    unset AIV_FONT
    render_task > "$tmp/missing.json"
    jq -e '.data.state=="Failed" and (.data.stop_reason|contains("缺少字幕字体"))' "$tmp/missing.json" >/dev/null || { cat "$tmp/missing.json"; exit 1; }
    cp "$font" "$cap/bin/subtitle.otf"
    python3 - "$cap/bin/subtitle.otf" "$tmp/missing.otf" <<'FONT'
from fontTools.ttLib import TTFont
import sys
font = TTFont(sys.argv[1])
for table in font["cmap"].tables:
    table.cmap.pop(ord("正"), None)
font.save(sys.argv[2])
FONT
    export AIV_FONT="$tmp/missing.otf"
    render_task > "$tmp/glyph.json"
    jq -e '.data.state=="Failed" and (.data.stop_reason|contains("U+6B63"))' "$tmp/glyph.json" >/dev/null
    unset AIV_FONT
    render_task > "$tmp/result.json"
    jq -e '.data.state=="Completed"' "$tmp/result.json" >/dev/null || { cat "$tmp/result.json"; exit 1; }
    video=("$tmp/ws/staging/tasks/$render_id/"*/out/video.mp4)
    ffprobe -v error -show_entries stream=codec_name,duration -of json "$video"
    if [[ -n ${TEST_IDENTITY_CLIP:-} ]]; then
        jq -e '.identity.brand=="Demo"' "$(dirname "$video")/storyboard.json" >/dev/null
        ffprobe -v error -show_entries format=duration -of json "$video" | jq -e '.format.duration|tonumber|.>=6 and .<6.3' >/dev/null
        ffmpeg -loglevel error -ss 3 -i "$video" -frames:v 1 "$tmp/frame.png"
        python3 - "$tmp/frame.png" <<'FRAME'
from PIL import Image
import sys
im=Image.open(sys.argv[1])
assert im.getpixel((100,90))[1]>200 and im.getpixel((1020,70))[0]>200
FRAME
    else
    ffprobe -v error -show_streams -of json "$video" | jq -e '([.streams[].codec_name]|sort)==["aac","h264"] and (.streams[0].duration|tonumber)==2' >/dev/null
    fi
    if [[ -n ${PREVIEW_OUTPUT:-} ]]; then cp -n "$video" "$PREVIEW_OUTPUT"; fi
    if [[ -n ${3:-} ]]; then
        [[ $(next_id) == b ]]
        for pinned in "$doc_task" "$task" "$board" "$render_id"; do
            core task show "$pinned" | jq -e --arg rev "$commit" '.data.person_revision==$rev and .data.steps[0].input_version.person_revision==$rev' >/dev/null
        done
        [[ $(jq -er .data.sha256 "$tmp/receipt.json") == "$hash" ]]
        video_hash=$(openssl dgst -sha256 -r "$video" | cut -d' ' -f1)
        jq -e --arg digest "$video_hash" 'any(.data.steps[0].output_refs.artifacts[]; .kind=="video" and .sha256==$digest)' "$tmp/result.json" >/dev/null
        jq -e --arg src "$hash" --arg script "$revision" --arg recording "$recording_hash" '
          .source_sha256==$src and .recording.script_sha256==$script and .recording.recording_sha256==$recording' "$(dirname "$video")/storyboard.json" >/dev/null
    fi
    echo "PASS: font gate, H.264/AAC, duration"
fi
before=$(core task show "$task" | jq -r .data.person_revision)
new_commit=$(core person commit Teacher -m updated | jq -er .data.commit_id)
[[ "$before" != "$new_commit" ]]
[[ $(core task show "$task" | jq -r .data.person_revision) == "$before" ]]
mixed=$(create_task "$tmp/board.json" | jq -er .data.task_id)
core task run "$mixed" | jq -e '.data.state=="Failed"' >/dev/null
core task show "$mixed" | jq -e --arg rev "$new_commit" '.data.person_revision==$rev and (.data.stop_reason|contains("人物版本不一致"))' >/dev/null
echo "PASS: pinned person revision and mixed-version rejection"
core workspace backup --output "$tmp/snapshots" >/dev/null
echo damaged > "$tmp/ws/objects/${recording_hash:0:2}/$recording_hash"
reject_recording
echo "PASS: recording bound to approved text, person and voice"
snapshots=("$tmp/snapshots"/*)
[[ ${#snapshots[@]} == 1 && -d ${snapshots[0]} ]]
for attempt in 1 2; do
    core workspace restore "${snapshots[0]}" --yes >/dev/null
    [[ $(openssl dgst -sha256 -r "$tmp/ws/objects/${recording_hash:0:2}/$recording_hash" | cut -d' ' -f1) == "$recording_hash" ]]
    core task show "$mixed" | jq -e --arg rev "$new_commit" '.data.person_revision==$rev and .data.state=="Failed"' >/dev/null
    if [[ -n ${doc_task:-} ]]; then
        import_history --apply | jq -e --arg hash "$snapshot" \
            '.data | .snapshot_sha256==$hash and .inserted==false and .matches and .current_next=="b"' >/dev/null
        [[ $(next_id) == b ]]
    fi
done
echo "PASS: repeated restore preserves recording, task revision and queue"

if [[ -n ${doc_task:-} ]]; then
    check_model_scope database_user database math
    AIP_WORKSPACE="$tmp/database" check_model_scope core math database
    echo "PASS: workspace-specific dialogue profiles before and after restore"
    database_user presentation show Teacher | jq -e '.data | any(.channel=="voice" and .binding.model=="database")' >/dev/null
    database_user task next --person Teacher --queue "$tmp/queue.json" | jq -e '.data.next.id=="a"' >/dev/null
    AIP_WORKSPACE="$tmp/database" core presentation show Teacher | jq -e '.data | any(.channel=="voice" and .binding.model=="fixture")' >/dev/null
    [[ $(next_id) == b ]]
    echo "PASS: same-name workspace isolation for voice, draft, review and queue after restore"
    package=null
    if [[ -n ${NATIVE_PACKAGE:-} ]]; then
        package=$(jq -ce --arg digest "${NATIVE_ARCHIVE_SHA256:?}" \
            '{host,version,edition,components,sha256:$digest}' "$NATIVE_PACKAGE/manifest.json")
    fi
    jq -cn --argjson package "$package" --argjson restores "$attempt" \
        --arg person_revision "$commit" --arg document_task "$doc_task" --arg script_task "$task" \
        --arg storyboard_task "$board" --arg render_task "$render_id" --arg failed_task "$mixed" \
        --arg master "$hash" --arg script "$revision" --arg audio "$recording_hash" --arg video "$video_hash" \
        '{fixture:true,package:$package,person_revision:$person_revision,document_task:$document_task,
          script_task:$script_task,storyboard_task:$storyboard_task,render_task:$render_task,
          sha256:{master:$master,script:$script,audio:$audio,video:$video},next:"b",
          recovery:{verified_restores:$restores,failed_task:$failed_task,state:"Failed"}}' | tee "${NATIVE_REPORT_FILE:-/dev/null}"
fi
