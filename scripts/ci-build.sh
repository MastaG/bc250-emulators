#!/usr/bin/env bash
# Runs as root inside an archlinux:base-devel container with the checkout at
# /workspace: prepares the container, builds the given components as the
# unprivileged user `builder` (makepkg refuses root), then rebuilds the pacman
# database from every package in out/repo -- the ones the release already had
# (seeded by the workflow) plus this run's.
#
#   ci-build.sh [--no-database] <component>...
#   ci-build.sh --database-only
#
# One component failing does not stop the others: what did build still goes
# into the database (a failed component keeps its previous packages), and the
# script exits non-zero at the end so the run shows the failure.
#
# The workflow builds each component in its own job (--no-database), then its
# publish job merges what they changed into out/repo and writes the database
# (--database-only).
set -Eeuo pipefail

database=true
components=()
for arg in "$@"; do
    case "$arg" in
        --no-database) database=false ;;
        --database-only) database=only ;;
        -*) printf 'ERROR: unknown option: %s\n' "$arg" >&2; exit 1 ;;
        *) components+=("$arg") ;;
    esac
done
if [[ "$database" == only ]]; then
    (( ${#components[@]} == 0 )) || { printf 'ERROR: --database-only takes no component\n' >&2; exit 1; }
else
    (( ${#components[@]} )) || { printf 'ERROR: no component given\n' >&2; exit 1; }
    : "${PKGREL:?PKGREL is required}"
fi
REPO_NAME="${REPO_NAME:-bc250-emulators}"

# A local signing key first, so archlinux-keyring's post-install can sign the
# keys it imports instead of logging an error that looks like a failure.
pacman-key --init >/dev/null 2>&1
pacman -Sy --noconfirm --needed archlinux-keyring
pacman -Su --noconfirm --needed base-devel git curl libarchive sudo

id builder >/dev/null 2>&1 || useradd --create-home --shell /bin/bash builder
printf 'builder ALL=(ALL:ALL) NOPASSWD: ALL\n' > /etc/sudoers.d/builder
chmod 0440 /etc/sudoers.d/builder
mkdir -p /workspace/out/repo
chown -R builder:builder /workspace

as_builder() { runuser -u builder -- env HOME=/home/builder "$@"; }

failed=()
for component in "${components[@]}"; do
    printf '::group::build %s\n' "$component"
    case "$component" in
        lichii)
            as_builder \
                LICHII_TAG="${LICHII_TAG:?}" LICHII_BUILD="${LICHII_BUILD:?}" LICHII_COMMIT="${LICHII_COMMIT:?}" \
                LICHII_PKGREL="$PKGREL" \
                LICHII_FINGERPRINT="${LICHII_FINGERPRINT:-unknown}" \
                /workspace/scripts/build-lichii-package.sh || failed+=("$component")
            ;;
        lichii-bc250)
            as_builder \
                LICHII_BC250_COMMIT="${LICHII_BC250_COMMIT:?}" \
                LICHII_BC250_PKGREL="$PKGREL" \
                LICHII_BC250_FINGERPRINT="${LICHII_BC250_FINGERPRINT:-unknown}" \
                /workspace/scripts/build-lichii-bc250-package.sh || failed+=("$component")
            ;;
        kytyps5-native-git)
            as_builder \
                KYTY_TAG="${KYTY_TAG:?}" KYTY_COMMIT="${KYTY_COMMIT:?}" \
                KYTYPS5_NATIVE_GIT_PKGREL="$PKGREL" \
                KYTYPS5_NATIVE_GIT_FINGERPRINT="${KYTYPS5_NATIVE_GIT_FINGERPRINT:-unknown}" \
                /workspace/scripts/build-kytyps5-native-git-package.sh || failed+=("$component")
            ;;
        helixsr)
            as_builder \
                HELIXSR_PKGREL="$PKGREL" \
                HELIXSR_FINGERPRINT="${HELIXSR_FINGERPRINT:-unknown}" \
                /workspace/scripts/build-helixsr-package.sh || failed+=("$component")
            ;;
        kytylink)
            as_builder \
                KYTYLINK_COMMIT="${KYTYLINK_COMMIT:?}" KYTYLINK_PKGVER="${KYTYLINK_PKGVER:?}" \
                KYTYLINK_PKGREL="$PKGREL" \
                KYTYLINK_FINGERPRINT="${KYTYLINK_FINGERPRINT:-unknown}" \
                /workspace/scripts/build-kytylink-package.sh || failed+=("$component")
            ;;
        *)
            printf 'ERROR: unknown component: %s\n' "$component" >&2
            failed+=("$component")
            ;;
    esac
    printf '::endgroup::\n'
done

if [[ "$database" == false ]]; then
    chown -R builder:builder /workspace/out
    if (( ${#failed[@]} )); then
        printf '::error title=Build failed::%s\n' "${failed[*]}"
        exit 1
    fi
    exit 0
fi

# The database, rebuilt from scratch. GitHub release assets cannot be symlinks,
# so the .db/.files names repo-add links are replaced by real copies.
cd /workspace/out/repo
rm -f -- "$REPO_NAME".db* "$REPO_NAME".files*
shopt -s nullglob
packages=(*.pkg.tar.zst)
if (( ${#packages[@]} )); then
    as_builder repo-add "$REPO_NAME.db.tar.zst" "${packages[@]}"
    for kind in db files; do
        rm -f -- "$REPO_NAME.$kind"
        cp -- "$REPO_NAME.$kind.tar.zst" "$REPO_NAME.$kind"
    done
    printf '==> %s: %d package(s) in the database\n' "$REPO_NAME" "${#packages[@]}"
else
    printf 'WARN: no packages in out/repo, no database written\n' >&2
fi
chown -R builder:builder /workspace/out

if (( ${#failed[@]} )); then
    printf '::error title=Build failed::%s\n' "${failed[*]}"
    exit 1
fi
