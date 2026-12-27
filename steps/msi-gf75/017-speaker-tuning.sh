# title: MSI's own speaker tuning (Nahimic's correction for this model, run by PipeWire)
# section: Speaker tuning (from MSI's Nahimic)
# default: off
# after: Play something you know well. Compare: msi-speaker-tuning off, then msi-speaker-tuning on.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  need_pkgs 7zip jq || return 1
  same_as "$(F msi-speaker-ir)" ~/.local/bin/msi-speaker-ir || return
  same_as "$(F msi-speaker-tuning)" ~/.local/bin/msi-speaker-tuning || return
  same_as "$(F msi-speaker-tuning.service)" ~/.config/systemd/user/msi-speaker-tuning.service || return
  [ -s ~/.local/share/msi-speakers/speakers.wav ] || { echo "MSI's speaker correction for this model isn't on this laptop yet"; return 1; }
  same_as "$(F 70-msi-speakers.conf)" ~/.config/pipewire/pipewire.conf.d/70-msi-speakers.conf || return
  need_user_on msi-speaker-tuning.service
}

apply() {
sudo pacman -S --needed 7zip jq
install -Dm755 $R/msi-speaker-ir ~/.local/bin/msi-speaker-ir
install -Dm755 $R/msi-speaker-tuning ~/.local/bin/msi-speaker-tuning
# MSI's own download (7 MB), checked against the SHA-256 on its support page; a copy in Downloads is used if that doesn't work.
[ -s ~/.local/share/msi-speakers/speakers.wav ] || { curl -fL --no-progress-meter --retry 2 -o $R/nahimic.zip https://download.msi.com/nb_drivers/ad/ad_Nahimic3RestoreExe-APO3-SWCv1.6.3.0-EXTv1.1.31.62243-x64_1.6.3.0_0x1d3dbf50.zip && echo "409b7c2151f73cc66c0865ad715d0eb581075ef96fafabe30f2640ab77593e52  $R/nahimic.zip" | sha256sum -c && ~/.local/bin/msi-speaker-ir $R/nahimic.zip; } || ~/.local/bin/msi-speaker-ir
install -Dm644 $R/70-msi-speakers.conf ~/.config/pipewire/pipewire.conf.d/70-msi-speakers.conf
install -Dm644 $R/msi-speaker-tuning.service ~/.config/systemd/user/msi-speaker-tuning.service
systemctl --user daemon-reload
systemctl --user restart pipewire pipewire-pulse wireplumber
systemctl --user enable msi-speaker-tuning.service
systemctl --user restart msi-speaker-tuning.service
}
