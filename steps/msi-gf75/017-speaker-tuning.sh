# title: MSI's own speaker tuning (Nahimic's correction for this model, run by PipeWire)
# section: Speaker tuning (from MSI's Nahimic)
# default: off
# needs: [ -s ~/.local/share/msi-speakers/speakers.wav ] || ls ~/Downloads/*Nahimic3Restore*.zip || ls ~/Downloads/*Nahimic3Restore*.exe
# needs-say: Optional. Put MSI's Nahimic 3 download (ad_Nahimic3RestoreExe....zip, from https://www.msi.com/Laptop/GF75-Thin-10SCXR/support, Driver) in Downloads, then check this computer again to be able to tick it.
# after: Play something you know well. Compare: msi-speaker-tuning off, then msi-speaker-tuning on.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  need_pkgs 7zip jq || return 1
  same_as "$(F msi-speaker-ir)" ~/.local/bin/msi-speaker-ir || return
  same_as "$(F msi-speaker-tuning)" ~/.local/bin/msi-speaker-tuning || return
  same_as "$(F msi-speaker-tuning.service)" ~/.config/systemd/user/msi-speaker-tuning.service || return
  [ -s ~/.local/share/msi-speakers/speakers.wav ] || { echo "put MSI's Nahimic download (ad_Nahimic3RestoreExe....zip) in Downloads, then apply this step"; return 1; }
  same_as "$(F 70-msi-speakers.conf)" ~/.config/pipewire/pipewire.conf.d/70-msi-speakers.conf || return
  need_user_on msi-speaker-tuning.service
}

apply() {
sudo pacman -S --needed 7zip jq
install -Dm755 $R/msi-speaker-ir ~/.local/bin/msi-speaker-ir
install -Dm755 $R/msi-speaker-tuning ~/.local/bin/msi-speaker-tuning
[ -s ~/.local/share/msi-speakers/speakers.wav ] || ~/.local/bin/msi-speaker-ir
install -Dm644 $R/70-msi-speakers.conf ~/.config/pipewire/pipewire.conf.d/70-msi-speakers.conf
install -Dm644 $R/msi-speaker-tuning.service ~/.config/systemd/user/msi-speaker-tuning.service
systemctl --user daemon-reload
systemctl --user restart pipewire pipewire-pulse wireplumber
systemctl --user enable msi-speaker-tuning.service
systemctl --user restart msi-speaker-tuning.service
}
