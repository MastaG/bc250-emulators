#!/usr/bin/env bash
# Puts out/repo into the GitHub release that serves as the pacman repository.
#
#   publish-release.sh seed <folder>      the release's files into the folder, all or an error
#   publish-release.sh upload <folder>    the folder's files into the release
#
# An upload replaces an asset by deleting it first, so an error of GitHub's in
# the middle leaves the release without it (2026-12-31: HTTP 500; the database
# named a package that was not there, and helixsr was gone). Therefore:
# - a file that the release has already, byte for byte, is not touched;
# - each upload is tried again;
# - the database goes up after everything it names, and what the repository no
#   longer has is deleted last. An error before that leaves the old state usable.
set -Eeuo pipefail

mode="${1:?seed or upload}"
folder="${2:?folder is required}"
: "${RELEASE_TAG:?}" "${REPO_NAME:?}"
attempts="${PUBLISH_ATTEMPTS:-5}"
pause="${PUBLISH_PAUSE:-10}"

retry() {
    local attempt
    for attempt in $(seq 1 "$attempts"); do
        if "$@"; then return 0; fi
        printf 'WARN: attempt %d/%d failed: %s\n' "$attempt" "$attempts" "$*" >&2
        if (( attempt < attempts )); then sleep $(( attempt * pause )); fi
    done
    printf 'ERROR: gave up: %s\n' "$*" >&2
    return 1
}

# name<TAB>sha256:... of each asset
list_assets() { gh release view "$RELEASE_TAG" --json assets -q '.assets[]|[.name,(.digest//"")]|@tsv' > "$assets"; }
# GitHub can answer a delete with an error and still do it (2027-01-01: HTTP 500,
# then "not found" four times): what the release no longer lists is deleted.
delete_asset() {
    gh release delete-asset "$RELEASE_TAG" "$1" --yes && return 0
    list_assets || return 1
    NAME="$1" awk -F '\t' '$1 == ENVIRON["NAME"] { found = 1 } END { exit found }' "$assets"
}
assets="$(mktemp)"
trap 'rm -f "$assets"' EXIT

case "$mode" in
    seed)
        retry list_assets
        [[ -s "$assets" ]] || { echo "The release has no files yet"; exit 0; }
        retry gh release download "$RELEASE_TAG" -D "$folder" --clobber
        while IFS=$'\t' read -r name digest; do
            [[ -f "$folder/$name" ]] || { printf 'ERROR: %s was not downloaded\n' "$name" >&2; exit 1; }
            [[ -z "$digest" || "$digest" == "sha256:$(sha256sum < "$folder/$name" | cut -d' ' -f1)" ]] ||
                { printf 'ERROR: %s is damaged\n' "$name" >&2; exit 1; }
        done < "$assets"
        ;;
    upload)
        retry list_assets
        declare -A published=()
        while IFS=$'\t' read -r name digest; do published["$name"]="$digest"; done < "$assets"
        first=() last=()
        for file in "$folder"/*; do
            [[ -f "$file" ]] || continue
            name="${file##*/}"
            if [[ "${published[$name]:-}" == "sha256:$(sha256sum < "$file" | cut -d' ' -f1)" ]]; then
                continue
            fi
            case "$name" in
                "$REPO_NAME".db*|"$REPO_NAME".files*|*-info.env) last+=("$file") ;;
                *) first+=("$file") ;;
            esac
        done
        for file in "${first[@]}" "${last[@]}"; do
            echo "Uploading ${file##*/}"
            retry gh release upload "$RELEASE_TAG" "$file" --clobber
        done
        for name in "${!published[@]}"; do
            [[ -e "$folder/$name" ]] && continue
            echo "Removing stale asset: $name"
            retry delete_asset "$name"
        done
        ;;
    *) printf 'ERROR: unknown mode: %s\n' "$mode" >&2; exit 1 ;;
esac
