#!/usr/bin/env bash
# Resolve which KytyLink the kytylink package builds: the newest commit of
# erewego's main branch on GitHub, so every change there is built. Prints an env
# file: the version (what the source says itself) and the full commit. Set
# KYTYLINK_COMMIT to build a specific commit instead.
set -Eeuo pipefail

REPOSITORY="erewego/KytyLink"

# As in resolve-kytyps5-native.sh: a transient failure must not resolve to
# something else, so retry, then give up loudly.
attempts=5
retry() {
    local what="$1" out attempt
    shift
    for attempt in $(seq 1 "$attempts"); do
        if out="$("$@" 2>/dev/null)" && [[ -n "$out" ]]; then printf '%s\n' "$out"; return 0; fi
        printf 'WARN: could not query %s (attempt %d/%d)\n' "$what" "$attempt" "$attempts" >&2
        if (( attempt < attempts )); then sleep $(( attempt * 5 )); fi
    done
    printf 'ERROR: gave up querying %s\n' "$what" >&2
    return 1
}

commit="${KYTYLINK_COMMIT:-}"
[[ -n "$commit" ]] || commit="$(retry "KytyLink's main branch" git ls-remote "https://github.com/${REPOSITORY}.git" refs/heads/main | cut -f1)"
[[ "$commit" =~ ^[0-9a-f]{40}$ ]] || { printf 'ERROR: main resolved to %q, not a commit\n' "$commit" >&2; exit 1; }

# The version is what the source itself says.
cmake="$(retry "KytyLink's version" curl -fsSL "https://raw.githubusercontent.com/${REPOSITORY}/${commit}/CMakeLists.txt")"
version="$(sed -n 's/^project(KytyLink VERSION \([0-9.]*\).*/\1/p' <<<"$cmake" | head -n1)"
[[ "$version" =~ ^[0-9]+(\.[0-9]+)+$ ]] || { printf 'ERROR: unexpected KytyLink version: %q\n' "$version" >&2; exit 1; }

cat <<EOF_INFO
KYTYLINK_PKGVER=${version}
KYTYLINK_COMMIT=${commit}
EOF_INFO
