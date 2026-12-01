#!/usr/bin/env bash
# Regenerate this repository's own benign example. Never give this script a user pipeline.
set -euo pipefail
export LC_ALL=C
src=$(cd "$(dirname "$0")" && pwd -P)
if [[ $# != 1 || -z $1 || -e $1 || -L $1 ]]; then
    echo 'Usage: bash reproduce.sh NEW_OUTPUT_DIRECTORY (must not exist)' >&2; exit 2
fi
export NXF_VER=25.10.2 NXF_OFFLINE=true NXF_ANSI_LOG=false
version=$(nextflow -version)
grep -q 'version 25\.10\.2 build 10555' <<<"$version" || { echo 'Nextflow 25.10.2 build 10555 required' >&2; exit 2; }
mkdir -- "$1"
out=$(cd "$1" && pwd -P)
mkdir "$out/local"
cd "$out/local"
mkdir inputs
cp "$src/workflow/main.nf" "$src/workflow/nextflow.config" .
printf 'plum\napple\nplum\n' > inputs/amber.txt
printf 'lime\npear\n' > inputs/teal.txt
printf '%s\n' "$version" > "$out/runtime.txt"
java -version >> "$out/runtime.txt" 2>&1
uname -srmo >> "$out/runtime.txt"

run_case() {
    local case=$1 order=$2
    shift 2
    local dir="$out/$case"
    mkdir "$dir"
    echo "Run: $case"
    printf '%s\n' "$order" > "$dir/channel-order.txt"
    nextflow -C nextflow.config -log "$PWD/$case.nxf-log" run main.nf "$@" \
        -with-trace "$dir/trace.tsv" -dump-hashes json --order "$order" > "$case.stdout" 2>&1 || {
            cat "$case.stdout" >&2; return 1; }
    # Keep native hash JSON blocks, not the full log/environment.
    awk '/cache hash: .*; mode: .*; entries: \[$/{inside=1} inside{print} /^\]$/{inside=0}' "$case.stdout" > "$dir/hashes.log"
    test "$(grep -c 'cache hash:' "$dir/hashes.log")" = 4
    awk -f "$src/join.awk" "$dir/trace.tsv" "$dir/hashes.log" > "$dir/dump-links.tsv"
    { printf 'task_id\tkey\n'; awk -F '\t' 'NR>1{print $1 "\t" $5}' "$dir/trace.tsv"; } > "$dir/identities.tsv"
    # Schema is particular to this version AND workflow. See verify.py for shape checks.
    { printf 'task_id\tslot\tkind\n'; awk -F '\t' 'NR>1{print $1 "\t2\tscript\n" $1 "\t6\tinput"}' "$dir/trace.tsv"; } > "$dir/slots.tsv"
    printf 'upstream_id\tdownstream_id\n' > "$dir/edges.tsv"
    printf 'tag\tsorted_sha256\tcount\n' > "$dir/outputs.tsv"
    local tag parent child source staged digest count
    for tag in amber teal; do
        parent=$(awk -F '\t' -v t="$tag" '$4=="SORT_WORDS" && $5==t{print $1}' "$dir/trace.tsv")
        child=$(awk -F '\t' -v t="$tag" '$4=="COUNT_LINES" && $5==t{print $1}' "$dir/trace.tsv")
        source=$(awk -F '\t' -v id="$parent" '$1==id{print $11"/sorted.txt"}' "$dir/trace.tsv")
        staged=$(awk -F '\t' -v id="$child" '$1==id{print $11"/sorted.txt"}' "$dir/trace.tsv")
        # Match actual executed task output -> staged input link, not just matching labels.
        [[ -f $source && -L $staged && "$(realpath "$source")" == "$(realpath "$staged")" ]]
        printf '%s\t%s\n' "$parent" "$child" >> "$dir/edges.tsv"
        digest=$(sha256sum "$source" | cut -d' ' -f1)
        count=$(cat "$(dirname "$staged")/count.txt")
        printf '%s\t%s\t%s\n' "$tag" "$digest" "$count" >> "$dir/outputs.tsv"
    done
}

run_case base amber,teal
run_case resumed amber,teal -resume
run_case reordered teal,amber -resume
printf 'kiwi\n' >> inputs/amber.txt
run_case input-change amber,teal -resume
# Deep hash of first-stage input makes restoring bytes meaningful even after rewriting.
printf 'plum\napple\nplum\n' > inputs/amber.txt
sed -i 's/LC_ALL=C sort "/LC_ALL=C sort -r "/' main.nf
run_case script-change amber,teal -resume
cp "$src/workflow/main.nf" main.nf
# Only remove one verified fixture-owned leaf output in our fresh run directory.
victim_dir=$(awk -F '\t' '$4=="COUNT_LINES" && $5=="amber"{print $11}' "$out/base/trace.tsv")
victim=$(realpath -e "$victim_dir/count.txt")
[[ "$victim" == "$PWD/work/"*"/count.txt" && -f "$victim" && ! -L "$victim" ]]
sha256sum "$victim" > "$out/removed-output.txt"
rm -- "$victim"
run_case missing-output amber,teal -resume
run_case recovered amber,teal -resume
echo 'Seven captures complete. local/ contains private working state; do not share it.'
