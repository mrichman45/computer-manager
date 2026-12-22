# Legion Control

A Lenovo Vantage replacement for the Legion Pro 7 16IRX8H on Linux (KDE Plasma 6): a small settings app, a panel
widget and a command line tool. It uses the Legion driver (`lenovolegionlinux-dkms`) and the kernel's `ideapad_acpi`,
and never wakes the RTX just to read something.

| Setting | Driver file |
|---|---|
| Power mode (as Fn+Q) | `PNP0C09:00/powermode` |
| Fans at full speed | `PNP0C09:00/fan_fullspeed`, `fan_unlock` |
| Charge limit | `PNP0C09:00/battery_conservation`, else `VPC2004:00/conservation_mode` |
| Rapid charging | `PNP0C09:00/rapidcharge` |
| Display overdrive | `PNP0C09:00/overdrive` |
| Fn lock | `VPC2004:00/fn_lock` |
| Windows key lock | `PNP0C09:00/winkey` |
| Touchpad | `PNP0C09:00/touchpad`, and KDE's own switch to match |
| USB charging while off | `VPC2004:00/usb_charging` |
| Graphics mode, hybrid or RTX only (after a restart) | `PNP0C09:00/gsync` |

Overclocking and power limits are left out on purpose: `legion-system` manages those.

**Other Lenovo laptops**, such as the V14 G5 IRL (83HD), show only the settings their drivers offer.

## Install

```
git clone https://github.com/mrichman45/legion-control ~/.local/src/legion-control
cd ~/.local/src/legion-control
makepkg -si
sudo systemctl enable --now legion-control.service
```

Your user has to be in the `wheel` group. Open **Legion Control** from the app menu; for the panel icon, right-click
the panel, Add Widgets, Legion Control.

Remove the hand-installed Lenovo Vantage and its GPU patch (`--dry-run` lists the files first; a backup goes to
`/var/lib/legion-control/`):

```
sudo legionctl remove-vantage
```

## Command line

`legionctl status`, `legionctl mode performance`, `legionctl set charge_limit off`, `legionctl graphics hybrid`;
`legionctl --help` lists everything.

## The RTX stays asleep

- The service has no access to device files (`PrivateDevices=yes`), so it can't open `/dev/nvidia*`.
- Of the card itself it only reads the vendor, class and `runtime_status`, which the kernel answers without touching it.
- While the card sleeps, its temperature isn't asked for. The graphics mode is read once per start of the service.
- `legionctl check` reads every value one at a time and reports any that wakes the card. Run it on battery with the
  RTX asleep.

## Good to know

- The firmware of this model only allows full-speed fans in Custom mode. Switching them on goes to Custom, and
  switching them off goes back. Fn+Q, another mode or stopping the service also ends it.
- `legion-system` sets the fan switches again every 30 seconds. The version in stability-tester leaves them alone
  while `/run/legion-control/fan-full` exists; with an older one, the fans dip for up to 2 seconds each time.
- Charge limit and rapid charging exclude each other, so turning one on turns the other off.

GPL-3.0-or-later. See `LICENSE`.
