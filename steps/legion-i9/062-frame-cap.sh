# title: Games capped at 60 FPS (Shift+F1: 144, then no cap)
# section: Frame rate cap
# after: Log out and back in so the game wrappers' MangoHud setting applies.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

# MangoHud comes from the game wrappers (game-gpu, steam-gpu: Legion services), not
# environment.d: MANGOHUD=1 there loads it into every Vulkan app and keeps the RTX
# awake (section 6, 2026-12-05). zz-no-mangohud.conf turns it off for everything else.
# Any fps_limit counts as done, so a cap you change yourself (say to 144) is kept.
check() {
  grep -qs '^MANGOHUD=0' ~/.config/environment.d/zz-no-mangohud.conf || { echo "MangoHud can load into every app and wake the RTX (zz-no-mangohud.conf is missing)"; return 1; }
  grep -qs '^fps_limit=' ~/.config/MangoHud/MangoHud.conf || { echo "games aren't capped (no fps_limit in MangoHud.conf)"; return 1; }
}

apply() {
mkdir -p ~/.config/environment.d ~/.config/MangoHud
sed -i '/^MANGOHUD=1/d' ~/.config/environment.d/gaming.conf 2>/dev/null || true
printf '# Keep MangoHud out of non-game apps (it wakes the RTX). Games get MANGOHUD=1 from game-gpu / steam-gpu.\nMANGOHUD=0\n' > ~/.config/environment.d/zz-no-mangohud.conf
grep -qs '^fps_limit=' ~/.config/MangoHud/MangoHud.conf || echo 'fps_limit=60,144,0' >> ~/.config/MangoHud/MangoHud.conf
}
