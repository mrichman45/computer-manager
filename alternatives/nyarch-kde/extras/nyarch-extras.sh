#!/usr/bin/env bash
# The rest of Nyarch's desktop touches, for KDE Plasma. Each part turns on and off on its own,
# and "off" puts back exactly what was there before. Run as yourself, not with sudo.
#
#   nyarch-extras.sh status
#   nyarch-extras.sh fastfetch on|off   Nyarch's logo in your fastfetch (text logo, works in Alacritty); your info stays
#   nyarch-extras.sh terminal on|off    see-through Alacritty with colours that follow the wallpaper (via pywal)
#   nyarch-extras.sh icons on|off       Tela circle icons recoloured to your accent colour on every change
#   nyarch-extras.sh wallpapers on|off  Nyarch's five wallpapers in ~/Pictures/Nyarch
#   nyarch-extras.sh launcher on|off    Nyarch's mascot as the application launcher icon
#   nyarch-extras.sh anime on|off       NekoPlay's anime extras in KDE's Haruna player: Anime4K upscaling
#                                       (Alt+1 1080p, Alt+2 720p, Alt+3 480p anime, Alt+0 off), Alt+Right skips 90 s
set -euo pipefail

HERE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
PY=(python3 -I "$HERE/nyarch_extras.py")
CFG="${XDG_CONFIG_HOME:-$HOME/.config}"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
STATE="$DATA/nyarch-kde/extras"
MYOU="$CFG/kde-material-you-colors/config.conf"

NYARCH=https://raw.githubusercontent.com/NyarchLinux/NyarchLinux/5088f5cbd80131176cdb2a669e8cfb7ce580312a/Gnome/etc/skel/.config/fastfetch
FF_ASCII_SHA=cb40cd1eb8c9e34846613be75fd0f82783b073303d3ff411f20b81ce896ba170
TELA_URL=https://github.com/vinceliuice/Tela-circle-icon-theme.git
TELA_COMMIT=ee3cf47bcb05c3d99a0860b54254d2ff3d1d2c69
TELA="$DATA/nyarch-kde/Tela-circle-icon-theme"
HOOK="$DATA/nyarch-kde/bin/nyarch-icons-hook"
ALA="$CFG/alacritty/alacritty.toml"
ALA_OURS="$CFG/alacritty/nyarch.toml"
ALA_IMPORT="~/.config/alacritty/nyarch.toml"
LOGO_SHA=da3e518a7984b9dbace1c3de8c2ccdda0b7750558e4650ffbc45a50ebbb33072
LOGO="$DATA/icons/nyarch-launcher.png"
A4K_URL=https://github.com/bloc97/Anime4K/releases/download/v4.0.1/Anime4K_v4.0.zip
A4K_SHA=139cd282086457c5adc79caf7b75b8b825091d71c9b54958c18745fea62d7ed7
A4K="$DATA/nyarch-kde/anime4k"
HCC="$CFG/haruna/custom-commands.conf"
HSC="$CFG/haruna/shortcuts.conf"

say()  { printf '\033[1;36m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m!!\033[0m %s\n' "$*" >&2; }
die()  { printf '\033[1;31mxx\033[0m %s\n' "$*" >&2; exit 1; }
usage() { sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }

[ "$EUID" -ne 0 ] || die "Run this as yourself, not with sudo: it changes your own settings."
mkdir -p "$STATE"
WORK=$(mktemp -d); trap 'rm -rf "$WORK"' EXIT

# Write a file only through a temp copy, so a failure never leaves half a file.
put() { local dest=$1 tmp; tmp=$(mktemp "$dest.XXXX"); cat > "$tmp"; mv "$tmp" "$dest"; }

# Colour tool settings: remember a key's original line once, so "off" can put it back.
# The line is saved exactly as written (commented or not); empty means the key wasn't there.
myou_save() { [ -e "$STATE/myou.$1" ] || { "${PY[@]}" ini-raw "$MYOU" CUSTOM "$1" > "$STATE/myou.$1"; }; }
myou_set()  { myou_save "$1"; "${PY[@]}" ini-set "$MYOU" CUSTOM "$1" "$2" | put "$MYOU"; }
myou_restore() {
  [ -e "$STATE/myou.$1" ] || return 0
  local orig; orig=$(cat "$STATE/myou.$1")
  "${PY[@]}" ini-put "$MYOU" "$1" "${orig:--}" | put "$MYOU"
  rm -f "$STATE/myou.$1"
}
need_myou() {
  command -v kde-material-you-colors >/dev/null || die "KDE Material You Colors isn't installed: paru -S kde-material-you-colors"
  [ -f "$MYOU" ] || kde-material-you-colors -c >/dev/null 2>&1 || true
  [ -f "$MYOU" ] || die "No settings file for KDE Material You Colors at $MYOU"
}

fetch() {  # url dest sha256
  curl -fsSL --retry 5 --retry-all-errors --proto '=https' -o "$2" "$1" || die "Download failed: $1"
  echo "$3  $2" | sha256sum -c --quiet - || die "Download doesn't match what's expected: $1"
}

# ------------------------------------------------------------------------- fastfetch
fastfetch_on() {
  command -v fastfetch >/dev/null || die "fastfetch isn't installed: sudo pacman -S fastfetch"
  local tmp=$WORK
  fetch "$NYARCH/ascii60" "$tmp/ascii60" "$FF_ASCII_SHA"
  if [ -d "$CFG/fastfetch" ] && [ ! -e "$STATE/fastfetch.backup" ]; then
    cp -a "$CFG/fastfetch" "$STATE/fastfetch.backup"
  elif [ ! -d "$CFG/fastfetch" ] && [ ! -e "$STATE/fastfetch.backup" ]; then
    touch "$STATE/fastfetch.none"; mkdir -p "$STATE/fastfetch.backup"
  fi
  # Start from what fastfetch showed before: your own config (the copy taken the first time),
  # else a system-wide one, else fastfetch's built-in list. Only the logo is swapped.
  local base="$STATE/fastfetch.backup/config.jsonc" f
  if [ ! -s "$base" ]; then
    base=/dev/null
    for f in /etc/xdg/fastfetch/config.jsonc /usr/share/fastfetch/config.jsonc; do
      [ -s "$f" ] && { base=$f; break; }
    done
  fi
  local structure; structure=$(fastfetch --print-structure 2>/dev/null | tail -n1 || true)
  "${PY[@]}" ff-merge "$base" "~/.config/fastfetch/nyarch-ascii" "$structure" > "$tmp/config.new"
  mkdir -p "$CFG/fastfetch"
  install -m644 "$tmp/ascii60" "$CFG/fastfetch/nyarch-ascii"
  install -m644 "$tmp/config.new" "$CFG/fastfetch/config.jsonc"
  # Greeting: CachyOS's fish setup already runs fastfetch; only add one if nothing does.
  if ! fish -c 'functions fish_greeting' 2>/dev/null | grep -q fastfetch; then
    local f="$CFG/fish/functions/fish_greeting.fish"
    if [ -e "$f" ]; then
      warn "You have your own $f; add 'fastfetch' to it if you want the greeting."
    else
      mkdir -p "$(dirname "$f")"
      printf '# Added by nyarch-extras.sh fastfetch on\nfunction fish_greeting\n    fastfetch\nend\n' > "$f"
      touch "$STATE/fish_greeting.ours"
    fi
  fi
  fastfetch --config "$CFG/fastfetch/config.jsonc" >/dev/null 2>&1 || die "fastfetch rejected the new config; run: nyarch-extras.sh fastfetch off"
  say "Nyarch's fastfetch is on. Open a new terminal to see it."
}

fastfetch_off() {
  [ -e "$STATE/fastfetch.backup" ] || { say "Nyarch's fastfetch isn't on; nothing to undo."; return; }
  rm -rf "$CFG/fastfetch"
  if [ -e "$STATE/fastfetch.none" ]; then rm -rf "$STATE/fastfetch.backup" "$STATE/fastfetch.none"
  else mv "$STATE/fastfetch.backup" "$CFG/fastfetch"; fi
  if [ -e "$STATE/fish_greeting.ours" ]; then
    rm -f "$CFG/fish/functions/fish_greeting.fish" "$STATE/fish_greeting.ours"
  fi
  say "fastfetch is back to how it was."
}

# ------------------------------------------------------------------------- terminal
terminal_on() {
  command -v alacritty >/dev/null || die "Alacritty isn't installed."
  need_myou
  python3 -c 'import pywal' 2>/dev/null || die "pywal isn't installed: sudo pacman -S python-pywal16"
  mkdir -p "$CFG/alacritty"
  [ -f "$ALA" ] && [ ! -e "$STATE/alacritty.toml.backup" ] && cp -a "$ALA" "$STATE/alacritty.toml.backup"
  set +e; "${PY[@]}" ala-add "$ALA" "$ALA_IMPORT" > "$STATE/alacritty.new"; rc=$?; set -e
  if [ $rc -eq 3 ]; then
    rm -f "$STATE/alacritty.new"
    die "Your alacritty.toml already imports other files. Add \"$ALA_IMPORT\" to its import list by hand, then run this again."
  fi
  [ $rc -eq 0 ] || { rm -f "$STATE/alacritty.new"; die "Couldn't update alacritty.toml; nothing was changed."; }
  cat > "$ALA_OURS" <<'EOF'
# Written by nyarch-extras.sh; removed by "nyarch-extras.sh terminal off".
# Your own alacritty.toml wins over anything here.
[general]
import = ["~/.cache/wal/colors-alacritty.toml"]

[window]
opacity = 0.82
blur = true
EOF
  put "$ALA" < "$STATE/alacritty.new"; rm -f "$STATE/alacritty.new"
  myou_set pywal True
  say "Alacritty is see-through and its colours follow the wallpaper. Open a new Alacritty window."
  [ -f "$HOME/.cache/wal/colors-alacritty.toml" ] || warn "Colours appear once KDE Material You Colors next runs (it's on if wallpaper colours are on in Nyarch Customize)."
}

terminal_off() {
  [ -f "$ALA_OURS" ] || [ -e "$STATE/myou.pywal" ] || { say "The Nyarch terminal look isn't on; nothing to undo."; return; }
  if [ -f "$ALA" ]; then "${PY[@]}" ala-del "$ALA" "$ALA_IMPORT" | put "$ALA"; fi
  rm -f "$ALA_OURS" "$STATE/alacritty.toml.backup"
  myou_restore pywal
  say "Alacritty is back to how it was."
}

# ------------------------------------------------------------------------- icons
icons_on() {
  need_myou
  for c in git flock gtk-update-icon-cache kreadconfig6; do command -v "$c" >/dev/null || die "$c is missing."; done
  [ -x /usr/lib/plasma-changeicons ] || command -v plasma-changeicons >/dev/null || die "plasma-changeicons is missing (plasma-workspace)."
  local existing; existing=$("${PY[@]}" ini-get "$MYOU" CUSTOM on_change_hook)
  if [ -n "$existing" ] && [[ "$existing" != *"$HOOK"* ]]; then
    die "KDE Material You Colors already runs another command on colour changes ($existing). Nothing was changed."
  fi
  if [ ! -d "$TELA/.git" ]; then
    say "Downloading the Tela circle icon theme (about 50 MB)"
    rm -rf "$TELA"; mkdir -p "$TELA"
    git -C "$TELA" init -q
    git -C "$TELA" fetch -q --depth 1 "$TELA_URL" "$TELA_COMMIT" || { rm -rf "$TELA"; die "Download failed."; }
    git -C "$TELA" checkout -q FETCH_HEAD
  fi
  [ "$(git -C "$TELA" rev-parse HEAD)" = "$TELA_COMMIT" ] || die "The Tela download isn't the expected version."
  [ -e "$STATE/icon-theme" ] || kreadconfig6 --file kdeglobals --group Icons --key Theme > "$STATE/icon-theme"
  install -Dm755 "$HERE/nyarch-icons-hook" "$HOOK"
  myou_set on_change_hook "$HOOK"
  say "Building icons in your accent colour (about a minute the first time)"
  rm -f "${XDG_CACHE_HOME:-$HOME/.cache}/nyarch-icons.last"
  "$HOOK" || die "The icon build failed; see ~/.cache/nyarch-icons.log. Undo with: nyarch-extras.sh icons off"
  say "Icons now follow your accent colour: $(cat "${XDG_CACHE_HOME:-$HOME/.cache}/nyarch-icons.last")"
}

icons_off() {
  [ -e "$STATE/icon-theme" ] || [ -e "$STATE/myou.on_change_hook" ] || { say "Accent-coloured icons aren't on; nothing to undo."; return; }
  myou_restore on_change_hook
  local prev; prev=$(cat "$STATE/icon-theme" 2>/dev/null || true)
  # An empty saved value means Plasma's default for your global theme (Breeze Dark here).
  "$(command -v plasma-changeicons || echo /usr/lib/plasma-changeicons)" "${prev:-breeze-dark}" || true
  rm -rf "$DATA/icons"/Tela-circle-MaterialYou-* "$TELA" "$HOOK"
  rm -f "$STATE/icon-theme" "${XDG_CACHE_HOME:-$HOME/.cache}/nyarch-icons.last"
  say "Icons are back to ${prev:-breeze-dark}."
}

# ------------------------------------------------------------------------- anime (NekoPlay's extras in Haruna)
# NekoPlay's Anime4K v4.0.1 chains (its presets a, b, c) and its 90-second skip.
A4K_A="Anime4K_Clamp_Highlights Anime4K_Restore_CNN_M Anime4K_Upscale_CNN_x2_M Anime4K_AutoDownscalePre_x2 Anime4K_AutoDownscalePre_x4 Anime4K_Upscale_CNN_x2_S"
A4K_B="Anime4K_Clamp_Highlights Anime4K_Restore_CNN_Soft_M Anime4K_Upscale_CNN_x2_M Anime4K_AutoDownscalePre_x2 Anime4K_AutoDownscalePre_x4 Anime4K_Upscale_CNN_x2_S"
A4K_C="Anime4K_Clamp_Highlights Anime4K_Upscale_Denoise_CNN_x2_M Anime4K_AutoDownscalePre_x2 Anime4K_AutoDownscalePre_x4 Anime4K_Upscale_CNN_x2_S"
ANIME_IDS="Command_nyarch_upscale_off Command_nyarch_upscale_1080 Command_nyarch_upscale_720 Command_nyarch_upscale_480 Command_nyarch_skip90"

chain() { local s out=""; for s in $1; do out+="${out:+:}$A4K/$s.glsl"; done; printf '%s' "$out"; }

haruna_cmd() {  # id order key command osd
  local t
  for t in "Command=$4" "OsdMessage=$5" "Type=shortcut" "Order=$2" "SetOnStartup=true"; do
    "${PY[@]}" kc-set "$HCC" "$1" "${t%%=*}" "${t#*=}" | put "$HCC"
  done
  "${PY[@]}" kc-set "$HSC" Shortcuts "$1" "$3" | put "$HSC"
}

anime_on() {
  command -v haruna >/dev/null || die "Haruna isn't installed: sudo pacman -S haruna"
  ! pgrep -x haruna >/dev/null || die "Close Haruna first (it rewrites its settings when it quits)."
  command -v bsdtar >/dev/null || command -v unzip >/dev/null || die "Needs bsdtar (libarchive) or unzip to unpack the shaders."
  fetch "$A4K_URL" "$WORK/a4k.zip" "$A4K_SHA"
  mkdir -p "$WORK/a4k" "$A4K"
  if command -v bsdtar >/dev/null; then bsdtar -xf "$WORK/a4k.zip" -C "$WORK/a4k"; else unzip -q "$WORK/a4k.zip" -d "$WORK/a4k"; fi
  local s
  for s in $A4K_A $A4K_B $A4K_C; do
    [ -f "$WORK/a4k/$s.glsl" ] || die "The Anime4K download is missing $s.glsl; nothing was changed."
    install -m644 "$WORK/a4k/$s.glsl" "$A4K/$s.glsl"
  done
  mkdir -p "$CFG/haruna"; touch "$HCC" "$HSC"
  haruna_cmd Command_nyarch_upscale_off  90 Alt+0 'change-list glsl-shaders clr ""' "Upscale: Off"
  haruna_cmd Command_nyarch_upscale_1080 91 Alt+1 "change-list glsl-shaders set \"$(chain "$A4K_A")\"" "Upscale: 1080p Anime"
  haruna_cmd Command_nyarch_upscale_720  92 Alt+2 "change-list glsl-shaders set \"$(chain "$A4K_B")\"" "Upscale: 720p Anime"
  haruna_cmd Command_nyarch_upscale_480  93 Alt+3 "change-list glsl-shaders set \"$(chain "$A4K_C")\"" "Upscale: 480p Anime"
  haruna_cmd Command_nyarch_skip90       94 Alt+Right "seek 90 relative" "Skipped 90 seconds"
  touch "$STATE/anime.on"
  say "Haruna has NekoPlay's extras: Alt+1/2/3 upscale (1080p/720p/480p anime), Alt+0 off, Alt+Right skips 90 s."
}

anime_off() {
  [ -e "$STATE/anime.on" ] || { say "NekoPlay's extras aren't on; nothing to undo."; return; }
  ! pgrep -x haruna >/dev/null || die "Close Haruna first (it rewrites its settings when it quits)."
  local id
  for id in $ANIME_IDS; do
    [ -f "$HCC" ] && "${PY[@]}" kc-delg "$HCC" "$id" | put "$HCC"
    [ -f "$HSC" ] && "${PY[@]}" kc-delk "$HSC" Shortcuts "$id" | put "$HSC"
  done
  rm -rf "$A4K" "$STATE/anime.on"
  say "Haruna is back to how it was."
}

# ------------------------------------------------------------------------- wallpapers
WALLS="$HOME/Pictures/Nyarch"
WALL_BASE=https://raw.githubusercontent.com/NyarchLinux/NyarchLinux/5088f5cbd80131176cdb2a669e8cfb7ce580312a/Gnome/etc/skel/.local/share/backgrounds
# saved name | file in Nyarch's repo | SHA-256
WALL_LIST="nyarch-logo.png|Nyarch_Wallpaper.png|62fd1e2d2c40a776c5378acf8f45a55daa1b9981afb972696080b5f031d0e33c
nyarch-logo-name.png|Nyarch_Wallpaper_Name.png|7cbc21207cad84c1a7b30f205d5f858801f8b343d99cb1e98bce9020e9db5958
nyarch-blonde-catgirl.jpg|anime-girls-picture-in-picture-anime-cat-girl-blonde-hd-wallpaper-c876fd9810102c48e03c310e8822149a.jpg|f4d6878357a7e92d7f24fa66ff03163e0bd623aed7f4e8e322f0588eeee05273
nyarch-acchan.png|archlinux.png|53f2d290afec4dfeed2c20b25ba85b35131f3cfec1a1682b9517d0aeff5442b5
nyarch-nyaight-neko.png|nyaight-neko.png|8a973ea0f15a3089e3144e1ad34eb96f9cfbbb2e196ae7e0cdae4b0462f49401"

wallpapers_on() {
  local name src sha
  while IFS='|' read -r name src sha; do
    fetch "$WALL_BASE/$src" "$WORK/$name" "$sha"
  done <<< "$WALL_LIST"
  [ -d "$WALLS" ] || touch "$STATE/walls.created"
  mkdir -p "$WALLS"
  while IFS='|' read -r name src sha; do install -m644 "$WORK/$name" "$WALLS/$name"; done <<< "$WALL_LIST"
  touch "$STATE/walls.on"
  say "Nyarch's wallpapers are in $WALLS. Right-click the desktop > Desktop and Wallpaper > Add to use one."
}

wallpapers_off() {
  [ -e "$STATE/walls.on" ] || { say "Nyarch's wallpapers aren't added; nothing to undo."; return; }
  local name src sha
  while IFS='|' read -r name src sha; do rm -f "$WALLS/$name"; done <<< "$WALL_LIST"
  if [ -e "$STATE/walls.created" ]; then rmdir "$WALLS" 2>/dev/null || warn "$WALLS has other files in it, so it was kept."; fi
  rm -f "$STATE/walls.on" "$STATE/walls.created"
  say "Nyarch's wallpapers are removed. If one was your wallpaper, pick another (Plasma loses it at the next login)."
}

# ------------------------------------------------------------------------- launcher icon
LAUNCHERS="['org.kde.plasma.kickoff','org.kde.plasma.kicker','org.kde.plasma.kickerdash']"

plasma_js() {
  qdbus6 org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell.evaluateScript "$1"
}

launcher_on() {
  command -v qdbus6 >/dev/null || die "qdbus6 is missing (qt6-tools)."
  fetch "$NYARCH/logo.png" "$WORK/logo.png" "$LOGO_SHA"     # Nyarch's mascot, no lettering
  install -Dm644 "$WORK/logo.png" "$LOGO"
  local out
  out=$(plasma_js "var r={}; panels().forEach(function(p){ $LAUNCHERS.forEach(function(t){ p.widgets(t).forEach(function(w){ w.currentConfigGroup=['General']; r[w.id]=w.readConfig('icon',''); w.writeConfig('icon','$LOGO'); w.reloadConfig(); }); }); }); print(JSON.stringify(r));") \
    || die "Plasma refused the change: $out"
  [ "$out" != "{}" ] || { rm -f "$LOGO"; die "No application launcher found on your panels; nothing was changed."; }
  # Remember each launcher's old icon (only the first time), so "off" can put it back.
  [ -s "$STATE/launcher.json" ] || printf '%s\n' "$out" > "$STATE/launcher.json"
  say "The application launcher shows Nyarch's mascot."
}

launcher_off() {
  [ -s "$STATE/launcher.json" ] || { say "The Nyarch launcher icon isn't on; nothing to undo."; return; }
  local saved; saved=$(cat "$STATE/launcher.json")
  plasma_js "var s=$saved; panels().forEach(function(p){ $LAUNCHERS.forEach(function(t){ p.widgets(t).forEach(function(w){ if (s.hasOwnProperty(String(w.id))) { var v=s[String(w.id)]; if (!v || v=='$LOGO') v='start-here-kde-symbolic'; w.currentConfigGroup=['General']; w.writeConfig('icon', v); w.reloadConfig(); } }); }); });" >/dev/null \
    || die "Plasma refused the change; your icon is unchanged."
  rm -f "$STATE/launcher.json" "$LOGO"
  say "The application launcher icon is back to how it was."
}

# ------------------------------------------------------------------------- status
status() {
  local ff="off" term="off" ic="off" an="off" la="off" wa="off"
  [ -e "$STATE/walls.on" ] && wa="on"
  [ -s "$STATE/launcher.json" ] && la="on"
  [ -e "$STATE/anime.on" ] && an="on"
  [ -e "$STATE/fastfetch.backup" ] && ff="on"
  [ -f "$ALA_OURS" ] && term="on"
  [ -e "$STATE/icon-theme" ] && ic="on ($(cat "${XDG_CACHE_HOME:-$HOME/.cache}/nyarch-icons.last" 2>/dev/null || echo 'not built yet'))"
  echo "fastfetch: $ff"; echo "terminal:  $term"; echo "icons:     $ic"; echo "anime:     $an"; echo "launcher:  $la"; echo "wallpapers: $wa"
}

case "${1:-} ${2:-}" in
  "status ")          status ;;
  "fastfetch on")     fastfetch_on ;;
  "fastfetch off")    fastfetch_off ;;
  "terminal on")      terminal_on ;;
  "terminal off")     terminal_off ;;
  "icons on")         icons_on ;;
  "icons off")        icons_off ;;
  "wallpapers on")    wallpapers_on ;;
  "wallpapers off")   wallpapers_off ;;
  "launcher on")      launcher_on ;;
  "launcher off")     launcher_off ;;
  "anime on")         anime_on ;;
  "anime off")        anime_off ;;
  *) usage ;;
esac
