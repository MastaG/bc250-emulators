#!/usr/bin/env bash
# kytylink: the app that shows KytyPS5-Native on another device (packages/kytylink).
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
PKG_DIR="${ROOT_DIR}/packages/kytylink"
BUILD_DIR="${KYTYLINK_BUILD_DIR:-${ROOT_DIR}/build/kytylink}"
OUT_DIR="${ROOT_DIR}/out/repo"
PKGREL="${KYTYLINK_PKGREL:-1}"
[[ "$PKGREL" =~ ^[0-9]+$ ]] || {
    printf 'ERROR: invalid pkgrel: %s\n' "$PKGREL" >&2
    exit 1
}

if [[ -z "${KYTYLINK_COMMIT:-}" || -z "${KYTYLINK_PKGVER:-}" ]]; then
    eval "$("${ROOT_DIR}/scripts/resolve-kytylink.sh")"
fi

rm -rf -- "$BUILD_DIR"
mkdir -p -- "$BUILD_DIR"
sed -e "s/@PKGREL@/${PKGREL}/" -e "s/@KYTYLINK_COMMIT@/${KYTYLINK_COMMIT}/" -e "s/@KYTYLINK_PKGVER@/${KYTYLINK_PKGVER}/" "$PKG_DIR/PKGBUILD.in" > "$BUILD_DIR/PKGBUILD"
if grep -n '@[A-Z_]*@' "$BUILD_DIR/PKGBUILD"; then
    printf 'ERROR: unreplaced placeholder in the kytylink PKGBUILD\n' >&2
    exit 1
fi

cd -- "$BUILD_DIR"
makepkg --syncdeps --noconfirm --cleanbuild --clean

shopt -s nullglob
packages=("$BUILD_DIR"/*.pkg.tar.zst)
(( ${#packages[@]} == 1 )) || {
    printf 'ERROR: expected exactly one kytylink package; found %d\n' "${#packages[@]}" >&2
    exit 1
}
package="${packages[0]}"
pkginfo="$(bsdtar -xOf "$package" .PKGINFO)"
version="$(awk -F ' = ' '$1 == "pkgver" { print $2; exit }' <<<"$pkginfo")"
listing="$(bsdtar -tf "$package")"
for path in usr/bin/kytylink usr/share/applications/kytylink.desktop usr/share/licenses/kytylink/LICENSE; do
    grep -qx -- "$path" <<<"$listing" || {
        printf 'ERROR: kytylink is missing %s\n' "$path" >&2
        exit 1
    }
done

makepkg --printsrcinfo > .SRCINFO

mkdir -p -- "$OUT_DIR"
for old in "$OUT_DIR"/*.pkg.tar.zst; do
    [[ "$(bsdtar -xOf "$old" .PKGINFO 2>/dev/null | awk -F ' = ' '$1 == "pkgname" { print $2; exit }')" == kytylink ]] || continue
    printf '==> Removing previous package: %s\n' "$(basename -- "$old")"
    rm -f -- "$old"
done
cp -- "$package" "$OUT_DIR/"
cp -- "$BUILD_DIR/PKGBUILD" "$OUT_DIR/kytylink-PKGBUILD"
cp -- "$BUILD_DIR/.SRCINFO" "$OUT_DIR/kytylink.SRCINFO"
cat > "$OUT_DIR/kytylink-info.env" <<EOF_INFO
KYTYLINK_FINGERPRINT=${KYTYLINK_FINGERPRINT:-unknown}
KYTYLINK_COMMIT=${KYTYLINK_COMMIT}
KYTYLINK_PKGVER=${version%-*}
KYTYLINK_PKGREL=${PKGREL}
EOF_INFO

printf '==> kytylink staged in %s\n' "$OUT_DIR"
printf '    Version: %s\n' "$version"
