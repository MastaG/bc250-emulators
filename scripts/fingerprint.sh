#!/usr/bin/env bash
# Fingerprint of one component: the upstream commit it builds plus its own
# packaging files (not the shared CI scripts: a change there would rebuild
# every component for output that stays the same). CI rebuilds a component only when its fingerprint differs from the
# one the release recorded (<component>-info.env), or when forced.
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
COMPONENT="${1:?component name is required}"

hash_files() {
    local file
    for file in "$@"; do
        [[ -f "$file" ]] || { printf 'ERROR: missing %s\n' "$file" >&2; exit 1; }
        printf '%s  %s\n' "$(sha256sum < "$file" | awk '{print $1}')" "${file#"$ROOT_DIR"/}"
    done
}

case "$COMPONENT" in
    lichii)
        # Upstream publishes several builds a day; this rebuilds at most once
        # per CI run, with whichever release is newest then.
        if [[ -z "${LICHII_COMMIT:-}" ]]; then
            eval "$("$ROOT_DIR/scripts/resolve-lichii.sh")"
        fi
        [[ "$LICHII_COMMIT" =~ ^[0-9a-f]{40}$ ]] || {
            printf 'ERROR: invalid LICHII_COMMIT: %s\n' "$LICHII_COMMIT" >&2
            exit 1
        }
        {
            printf 'lichii-commit  %s\n' "$LICHII_COMMIT"
            hash_files "$ROOT_DIR"/packages/lichii/PKGBUILD.in \
                "$ROOT_DIR"/packages/lichii/lichii-steam-sync \
                "$ROOT_DIR"/packages/lichii/lichii-steam-sync.install \
                "$ROOT_DIR"/packages/lichii/lichii-syncer.service \
                "$ROOT_DIR"/packages/lichii/lichii-wrapper \
                "$ROOT_DIR"/scripts/build-lichii-package.sh \
                "$ROOT_DIR"/scripts/resolve-lichii.sh
        } | sha256sum | awk '{print $1}'
        ;;
    lichii-bc250)
        # The fork's main branch: a rebuild for every push there.
        if [[ -z "${LICHII_BC250_COMMIT:-}" ]]; then
            eval "$("$ROOT_DIR/scripts/resolve-lichii-bc250.sh")"
        fi
        [[ "$LICHII_BC250_COMMIT" =~ ^[0-9a-f]{40}$ ]] || {
            printf 'ERROR: invalid LICHII_BC250_COMMIT: %s\n' "$LICHII_BC250_COMMIT" >&2
            exit 1
        }
        pkg_dir="$ROOT_DIR/packages/lichii-bc250"
        {
            printf 'lichii-bc250-commit  %s\n' "$LICHII_BC250_COMMIT"
            hash_files "$pkg_dir"/PKGBUILD.in "$pkg_dir"/lichii-bc250-env "$pkg_dir"/lichii-bc250-wrapper \
                "$ROOT_DIR"/scripts/build-lichii-bc250-package.sh \
                "$ROOT_DIR"/scripts/resolve-lichii-bc250.sh
        } | sha256sum | awk '{print $1}'
        ;;
    kytyps5-native-git)
        # Upstream releases most pushes to main, so this changes most days.
        if [[ -z "${KYTY_COMMIT:-}" ]]; then
            eval "$("$ROOT_DIR/scripts/resolve-kytyps5-native.sh")"
        fi
        [[ "$KYTY_COMMIT" =~ ^[0-9a-f]{40}$ ]] || {
            printf 'ERROR: invalid KYTY_COMMIT: %s\n' "$KYTY_COMMIT" >&2
            exit 1
        }
        pkg_dir="$ROOT_DIR/packages/kytyps5-native-git"
        {
            printf 'kyty-commit  %s\n' "$KYTY_COMMIT"
            # The preinstalled PS Patch System pack is built from its main branch: a new commit rebuilds too.
            printf 'ps-patches  %s\n' "$(git ls-remote https://github.com/deFIATer/ps-patch-miami-complete-edition.git refs/heads/main | cut -f1)"
            hash_files "$pkg_dir"/PKGBUILD.in "$pkg_dir"/kyty-lodhw.service "$pkg_dir"/kytyps5-native-syncer.service "$pkg_dir"/kytyps5-native-decky.service \
                "$pkg_dir"/kytyps5-native-git.install "$pkg_dir"/kytyps5-native-wrapper.sh \
                "$pkg_dir"/kytyps5-native.desktop "$pkg_dir"/kytyps5-steam-sync \
                "$pkg_dir"/kytyps5-run-addcont.patch "$pkg_dir"/kytyps5-run-env.patch "$pkg_dir"/kytyps5-run-zar-addcont.patch \
                "$ROOT_DIR"/scripts/build-kytyps5-native-git-package.sh \
                "$ROOT_DIR"/scripts/resolve-kytyps5-native.sh
        } | sha256sum | awk '{print $1}'
        ;;
    helixsr)
        # A pinned release: changes only with its packaging.
        hash_files "$ROOT_DIR"/packages/helixsr/PKGBUILD.in "$ROOT_DIR"/scripts/build-helixsr-package.sh \
            | sha256sum | awk '{print $1}'
        ;;
    kytylink)
        # KytyLink's main branch: a rebuild for every push there.
        if [[ -z "${KYTYLINK_COMMIT:-}" ]]; then
            eval "$("$ROOT_DIR/scripts/resolve-kytylink.sh")"
        fi
        [[ "$KYTYLINK_COMMIT" =~ ^[0-9a-f]{40}$ ]] || {
            printf 'ERROR: invalid KYTYLINK_COMMIT: %s\n' "$KYTYLINK_COMMIT" >&2
            exit 1
        }
        {
            printf 'kytylink-commit  %s\n' "$KYTYLINK_COMMIT"
            hash_files "$ROOT_DIR"/packages/kytylink/PKGBUILD.in "$ROOT_DIR"/scripts/build-kytylink-package.sh \
                "$ROOT_DIR"/scripts/resolve-kytylink.sh
        } | sha256sum | awk '{print $1}'
        ;;
    *)
        printf 'ERROR: unknown component: %s\n' "$COMPONENT" >&2
        exit 1
        ;;
esac
