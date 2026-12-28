#!/usr/bin/env bash
# Checks the packages installed from outside the official repos and reports which are out of date.
#
#   ./check-updates.sh           report only (changes nothing)
#   ./check-updates.sh --build   also rebuild out-of-date local packages into a local pacman repo
#
# Installing is left to `paru -Syu` afterwards, so this script never runs sudo.
# One-time setup for --build (the repo lives in /srv because pacman's download user cannot read
# a home folder that is closed to others):
#   sudo mkdir -p /srv/nyarch-local && sudo chown "$USER" /srv/nyarch-local
# and add this to /etc/pacman.conf above the first [section] header:
#   [nyarch-local]
#   SigLevel = Optional TrustAll
#   Server = file:///srv/nyarch-local
# No -e: one failed build reports its error and the rest of the run still happens.
set -uo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REPO="${NYARCH_REPO:-/srv/nyarch-local}"
BUILD=0
[ "${1:-}" = "--build" ] && BUILD=1

# Packages built from this repo: "name|folder that holds its PKGBUILD"
LOCAL=(
  "nyarch-customize-kde|$ROOT/alternatives/nyarch-kde/customize"
  "plasma-splash-nyarch|$ROOT/alternatives/nyarch-kde/plasma-splash"
  "plymouth-theme-nyarch-logo|$ROOT/alternatives/nyarch-kde/plymouth"
)

# Packages built from GitHub: "name|folder of the PKGBUILD|upstream URL|kind"
#   kind=version: the PKGBUILD's pkgver-pkgrel is compared with the installed version.
#                 The folder is a clone that the script creates and pulls itself.
#   kind=git:     a -git package; it is out of date when the upstream has a new commit
#                 since the last build (recorded in $REPO/.NAME.commit).
SRC="$HOME/.local/src"
GITHUB=(
  "kcm-webcam|$SRC/kcm-webcam|https://github.com/mrichman45/kcm-webcam|version"
  "catgirldownloaderqt-git|$ROOT/alternatives/nyarch-kde/catgirl-downloader|https://github.com/NyarchLinux/CatgirlDownloaderQT|git"
)

ensure_clone() {   # ensure_clone URL DIR : clone once, then fast-forward
  if [ -d "$2/.git" ]; then
    git -C "$2" pull -q --ff-only
  else
    mkdir -p "$(dirname "$2")"
    git clone -q "$1" "$2"
  fi
}

installed_ver() { pacman -Q "$1" 2>/dev/null | awk '{print $2}' || true; }

build_local() {   # build_local NAME DIR
  local name="$1" dir="$2" work
  work="$(mktemp -d)"
  cp -r "$dir"/. "$work"/
  if ! (cd "$work" && makepkg -f --noconfirm); then
    echo "   build failed for $name (see the error above; install any missing build tools, then run again)"
    rm -rf "$work"
    return 1
  fi
  mkdir -p "$REPO"
  cp "$work"/"$name"-*.pkg.tar.* "$REPO"/
  repo-add -q "$REPO/nyarch-local.db.tar.zst" "$REPO/$name"-*.pkg.tar.*
  # pacman reads nyarch-local.db and nyarch-local.files, which must link to the .tar.zst files
  ln -sf nyarch-local.db.tar.zst "$REPO/nyarch-local.db"
  ln -sf nyarch-local.files.tar.zst "$REPO/nyarch-local.files"
  rm -rf "$work"
  echo "   built into $REPO"
}

echo "== Local packages (built from stability-tester) =="
for entry in "${LOCAL[@]}"; do
  name="${entry%%|*}"
  dir="${entry#*|}"
  want="$(bash -c "cd '$dir' && source ./PKGBUILD && echo \"\$pkgver-\$pkgrel\"")"
  have="$(installed_ver "$name")"
  if [ -z "$have" ]; then
    echo "  $name: not installed (PKGBUILD says $want)"
  elif [ "$have" = "$want" ]; then
    echo "  $name: up to date ($have)"
  else
    echo "  $name: OUT OF DATE  installed $have, PKGBUILD $want"
    [ "$BUILD" = 1 ] && build_local "$name" "$dir"
  fi
done

echo
echo "== AUR packages =="
if command -v paru >/dev/null 2>&1; then
  paru -Qua || echo "  (none out of date)"
else
  echo "  paru isn't installed"
fi

echo
echo "== GitHub packages =="
for entry in "${GITHUB[@]}"; do
  IFS='|' read -r name dir url kind <<< "$entry"
  have="$(installed_ver "$name")"
  if [ "$kind" = version ] && [ -z "$have" ]; then
    echo "  $name: not installed"
  elif [ "$kind" = version ]; then
    ensure_clone "$url" "$dir"
    want="$(bash -c "cd '$dir' && source ./PKGBUILD && echo \"\$pkgver-\$pkgrel\"")"
    if [ "$have" = "$want" ]; then
      echo "  $name: up to date ($have)"
    else
      echo "  $name: OUT OF DATE  installed $have, repo $want"
      [ "$BUILD" = 1 ] && build_local "$name" "$dir"
    fi
  else
    upstream="$(git ls-remote "$url" HEAD | cut -f1)"
    recorded="$(cat "$REPO/.$name.commit" 2>/dev/null || true)"
    if [ "$upstream" = "$recorded" ]; then
      echo "  $name: up to date (upstream ${upstream:0:7}, installed ${have:-none})"
    else
      echo "  $name: OUT OF DATE  upstream ${upstream:0:7}, last built ${recorded:+${recorded:0:7}}${recorded:-none}"
      if [ "$BUILD" = 1 ] && build_local "$name" "$dir"; then
        echo "$upstream" > "$REPO/.$name.commit"
      fi
    fi
  fi
done
echo "  er-save-manager: not checked yet (its GitHub repo address is needed)"

echo
echo "== Elden Ring Save Manager (AppImage from its GitHub releases) =="
ERSM="$HOME/.local/bin/er-save-manager-update"
if [ -x "$ERSM" ]; then
  # --check only reports; with --build the updater downloads and installs the newest AppImage.
  # Its own rollback copy is kept, and it doesn't need sudo.
  if [ "$BUILD" = 1 ]; then "$ERSM" || echo "  update failed"; else "$ERSM" --check || echo "  check failed"; fi
else
  echo "  not installed (updater missing at $ERSM)"
fi

echo
if [ "$BUILD" = 1 ]; then
  echo "Next: sudo pacman -Syu (or paru -Syu) to install the rebuilt packages."
else
  echo "Next: ./check-updates.sh --build to rebuild the out-of-date local packages, then paru -Syu."
fi
