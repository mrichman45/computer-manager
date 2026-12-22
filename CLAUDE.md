# Legion Control: notes for Claude

Lenovo Vantage replacement for the owner's Legion Pro 7 16IRX8H (CachyOS, KDE Plasma 6, fish), modelled on
`mrichman45/pad-control`. Owner: mrichman45. Also meant to work on his Lenovo V14 G5 IRL (83HD, no Legion driver,
Intel graphics only); drivers for that one are ported elsewhere, not here.

## Layout

- `app/hw.py`: all sysfs access. `SWITCHES` maps a setting to its driver files, first existing one wins. Reads go
  through `rd()`, which refuses anything that could wake the RTX.
- `app/legionctld`: root service, standard library only. One JSON question and answer per connection on
  `/run/legion-control/sock` (root:wheel 0660). Idle unless asked, except the 2 s check while the fans are held.
- `app/legionctl`: CLI, also what the app and widget run. Sets KDE's touchpad switch over D-Bus. `check`,
  `remove-vantage`.
- `app/qml/Main.qml` (app), `plasmoid/` (widget), `data/`, `PKGBUILD`, `Makefile`.

## Rules

- **Never wake the RTX to read something.** No nvidia-smi, no PCI config space, never `notify_dgpu`.
- No overclocking or power limits: his `legion-system` (stability-tester, `tools/legion/`) owns those, and CPU
  caps, fan boost and power-profiles-daemon per mode. `legion-fn` owns the Fn keys' on-screen display.
- Full-speed fans: KWCN firmware answers EBUSY outside Custom mode. `/run/legion-control/fan-full` tells
  `legion-system` to leave the fans alone.
- `winkey` is 1 while the key works; `gsync` is 1 for hybrid. The kernel's `platform_profile` never accepts
  `custom`, the driver's `powermode` (255) does.
- `igpumode` (disconnecting the RTX while running) is left out: `legion-system` wakes a missing card at boot, and
  removing it under the NVIDIA driver is untested.
- Run `make test` and `make qmltest` (needs PySide6) before every push. Bump `pkgver` for each change.
- Commit as `mrichman45 <mrichman45@gmail.com>`. Merge only when the owner says "merge it". He makes the releases.
- He uses fish: no heredocs in commands for him.

## Not yet tested on the real laptop

Everything: 0.1.0 was only run against the simulated laptop in `tests/`.
