# title: Every app starts on the Intel GPU; only games get the RTX
# section: Graphics: which GPU runs what
# after: Restart (logging out isn't enough).
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

# KWin has to see both cards, so it's left out.
check() {
  grep -qs '^VK_LOADER_DRIVERS_SELECT=' ~/.config/environment.d/intel-default.conf && grep -qs '^__EGL_VENDOR_LIBRARY_FILENAMES=' ~/.config/environment.d/intel-default.conf ||
    { echo "apps such as Discord can keep the RTX awake"; return 1; }
  grep -qs '^UnsetEnvironment=' ~/.config/systemd/user/plasma-kwin_wayland.service.d/gpu-env.conf || { echo "KWin can't see the RTX's ports"; return 1; }
}

apply() {
mkdir -p ~/.config/environment.d ~/.config/systemd/user/plasma-kwin_wayland.service.d
printf '%s\n' '# Every app starts on the Intel GPU; steam-gpu, game-gpu and gpu-run lift this for games' '__EGL_VENDOR_LIBRARY_FILENAMES=/usr/share/glvnd/egl_vendor.d/50_mesa.json' 'VK_LOADER_DRIVERS_SELECT=*intel*' > ~/.config/environment.d/intel-default.conf
printf '%s\n' '[Service]' 'UnsetEnvironment=__EGL_VENDOR_LIBRARY_FILENAMES VK_LOADER_DRIVERS_SELECT' > ~/.config/systemd/user/plasma-kwin_wayland.service.d/gpu-env.conf
}
