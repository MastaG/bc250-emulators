#!/usr/bin/env bash
# Resolve which KytyLink release the kytylink package builds: the highest
# vX.Y.Z tag. Prints an env file: the tag, the version and the full commit.
# Set KYTYLINK_TAG to build a specific release instead.
set -Eeuo pipefail

REPOSITORY="https://git.positron.app/Etisare/KytyLink.git"
TAG="${KYTYLINK_TAG:-}"

# As in resolve-kytyps5-native.sh: a transient failure must not resolve to
# something else, so retry, then give up loudly.
attempts=5
refs=""
for attempt in $(seq 1 "$attempts"); do
    if refs="$(git ls-remote --tags "$REPOSITORY" 2>/dev/null)" && [[ -n "$refs" ]]; then break; fi
    refs=""
    printf 'WARN: could not query the KytyLink tags (attempt %d/%d)\n' "$attempt" "$attempts" >&2
    if (( attempt < attempts )); then sleep $(( attempt * 5 )); fi
done
[[ -n "$refs" ]] || { printf 'ERROR: gave up querying the KytyLink tags\n' >&2; exit 1; }

if [[ -z "$TAG" ]]; then
    TAG="$(awk '{ print $2 }' <<<"$refs" | sed -n 's#^refs/tags/\(v[0-9]\+\.[0-9]\+\.[0-9]\+\)$#\1#p' | sort -V | tail -n1)"
fi
[[ "$TAG" =~ ^v([0-9]+\.[0-9]+\.[0-9]+)$ ]] || { printf 'ERROR: unexpected KytyLink tag: %s\n' "$TAG" >&2; exit 1; }
version="${BASH_REMATCH[1]}"

commit="$(awk -v ref="refs/tags/${TAG}^{}" '$2 == ref { print $1 }' <<<"$refs")"
[[ -n "$commit" ]] || commit="$(awk -v ref="refs/tags/${TAG}" '$2 == ref { print $1 }' <<<"$refs")"
[[ "$commit" =~ ^[0-9a-f]{40}$ ]] || { printf 'ERROR: tag %s resolved to %q, not a commit\n' "$TAG" "$commit" >&2; exit 1; }

cat <<EOF_INFO
KYTYLINK_TAG=${TAG}
KYTYLINK_PKGVER=${version}
KYTYLINK_COMMIT=${commit}
EOF_INFO
