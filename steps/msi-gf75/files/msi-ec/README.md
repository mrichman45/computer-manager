The full msi-ec driver (https://github.com/BeardOverflow/msi-ec), version 0.19, commit 92102fc, GPL-2.0-or-later.
`msi-ec.c`, `ec_memory_configuration.h` and `LICENSE` are unchanged copies. `Makefile` and `dkms.conf` are ours.

The kernel's own msi-ec only knows a few laptops and refuses the GF75 Thin 10SCXR (board MS-17F4, EC firmware
17F4EMS1.xxx). This version knows it. To update: copy the three files from a newer upstream version, change the
version in `dkms.conf` and `../../015-msi-ec.sh`, and check that 17F4EMS1.1 is still in the list in `msi-ec.c`.
