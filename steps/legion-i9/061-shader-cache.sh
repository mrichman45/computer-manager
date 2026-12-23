# title: Bigger NVIDIA shader cache
# section: 6. Gaming
# after: Log out and back in (or restart) for the shader cache size to apply.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

# Its own file: gaming.conf has been rewritten before and lost this line (2026-12-15).
check() {
  grep -qs '^__GL_SHADER_DISK_CACHE_SIZE=' ~/.config/environment.d/zz-shader-cache.conf || { echo "NVIDIA's shader cache is at its small default (zz-shader-cache.conf is missing)"; return 1; }
}

apply() {
mkdir -p ~/.config/environment.d
echo '__GL_SHADER_DISK_CACHE_SIZE=12000000000' > ~/.config/environment.d/zz-shader-cache.conf
}
