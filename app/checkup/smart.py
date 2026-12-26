"""Drive health without smartmontools: the same answers smartctl gave, asked of the drive through the kernel.

NVMe drives: the admin command passthrough (Identify, and the SMART / Health Information log page).
SATA drives, and USB drives whose bridge passes them on: SCSI's ATA PASS-THROUGH (16) with IDENTIFY DEVICE,
SMART RETURN STATUS and SMART READ DATA.
Needs root. Standard library only, because the administrator helper (checkup-root) uses it.
The result uses smartctl's JSON names for what the stability test reads, so its reports look the same.
"""

import ctypes
import fcntl
import os
import struct

NVME_ADMIN = 0xC0484E41          # _IOWR('N', 0x41, struct nvme_admin_cmd), 72 bytes
SG_IO = 0x2285
ATTRS = {1: "read_errors", 5: "reallocated_sectors", 9: "power_on_hours", 194: "temperature",
         197: "pending_sectors", 198: "uncorrectable_sectors"}


def _text(b):
    return b.decode("ascii", "replace").strip().strip("\x00").strip()


# ---------------------------------------------------------------- NVMe

def _nvme(fd, opcode, nsid, cdw10, size):
    buf = ctypes.create_string_buffer(size)
    cmd = bytearray(struct.pack("<BBHIIIQQII6III", opcode, 0, 0, nsid, 0, 0, 0, ctypes.addressof(buf), 0, size,
                                cdw10, 0, 0, 0, 0, 0, 5000, 0))
    fcntl.ioctl(fd, NVME_ADMIN, cmd, True)
    return buf.raw


def parse_nvme(identify, log):
    """Identify Controller (4096 bytes) and the SMART / Health log (512 bytes) -> smartctl's names"""
    le = lambda b: int.from_bytes(b, "little")
    warning = log[0]
    return {
        "model_name": _text(identify[24:64]),
        "firmware_version": _text(identify[64:72]),
        "smart_status": {"passed": warning == 0},
        "nvme_smart_health_information_log": {
            "critical_warning": warning,
            "temperature": le(log[1:3]) - 273 if le(log[1:3]) else None,
            "available_spare": log[3],
            "available_spare_threshold": log[4],
            "percentage_used": log[5],
            "power_on_hours": le(log[128:144]),
            "unsafe_shutdowns": le(log[144:160]),
            "media_errors": le(log[160:176]),
            "num_err_log_entries": le(log[176:192]),
        },
    }


def nvme(path):
    fd = os.open(path, os.O_RDONLY)
    try:
        identify = _nvme(fd, 0x06, 0, 1, 4096)
        log = _nvme(fd, 0x02, 0xFFFFFFFF, 0x02 | ((512 // 4 - 1) << 16), 512)
    finally:
        os.close(fd)
    return parse_nvme(identify, log)


# ---------------------------------------------------------------- SATA (ATA through SCSI)

class SgIoHdr(ctypes.Structure):
    _fields_ = [("interface_id", ctypes.c_int), ("dxfer_direction", ctypes.c_int), ("cmd_len", ctypes.c_ubyte),
                ("mx_sb_len", ctypes.c_ubyte), ("iovec_count", ctypes.c_ushort), ("dxfer_len", ctypes.c_uint),
                ("dxferp", ctypes.c_void_p), ("cmdp", ctypes.c_void_p), ("sbp", ctypes.c_void_p), ("timeout", ctypes.c_uint),
                ("flags", ctypes.c_uint), ("pack_id", ctypes.c_int), ("usr_ptr", ctypes.c_void_p), ("status", ctypes.c_ubyte),
                ("masked_status", ctypes.c_ubyte), ("msg_status", ctypes.c_ubyte), ("sb_len_wr", ctypes.c_ubyte),
                ("host_status", ctypes.c_ushort), ("driver_status", ctypes.c_ushort), ("resid", ctypes.c_int),
                ("duration", ctypes.c_uint), ("info", ctypes.c_uint)]


def _ata(fd, command, features=0, lba_mid=0, lba_high=0, read512=False):
    """One ATA command; returns (data, sense)"""
    cdb = bytearray(16)
    cdb[0] = 0x85                                   # ATA PASS-THROUGH (16)
    if read512:
        cdb[1], cdb[2], cdb[6] = 4 << 1, 0x0E, 1    # PIO data-in, one 512-byte block
    else:
        cdb[1], cdb[2] = 3 << 1, 0x20               # non-data, return the registers (CK_COND)
    cdb[4], cdb[10], cdb[12], cdb[14] = features, lba_mid, lba_high, command
    data = ctypes.create_string_buffer(512)
    sense = ctypes.create_string_buffer(64)
    cdb_buf = ctypes.create_string_buffer(bytes(cdb), 16)
    hdr = SgIoHdr(interface_id=ord("S"), dxfer_direction=-3 if read512 else -1, cmd_len=16, mx_sb_len=64,
                  dxfer_len=512 if read512 else 0, dxferp=ctypes.addressof(data) if read512 else None,
                  cmdp=ctypes.addressof(cdb_buf), sbp=ctypes.addressof(sense), timeout=10000)
    fcntl.ioctl(fd, SG_IO, hdr)
    if read512 and (hdr.status or hdr.host_status or (hdr.driver_status & ~0x08)):
        raise OSError(f"the drive refused ATA command 0x{command:02x}")
    return data.raw, sense.raw[:hdr.sb_len_wr]


def status_from_sense(sense):
    """SMART RETURN STATUS: True = all right, False = failing, None = not readable. LBA mid/high 4F/C2 = all right, F4/2C = failing."""
    if len(sense) >= 22 and sense[0] & 0x7F == 0x72:          # descriptor format: look for the ATA status return descriptor
        i = 8
        while i + 1 < len(sense):
            if sense[i] == 0x09 and i + 13 < len(sense):
                mid, high = sense[i + 9], sense[i + 11]
                break
            i += 2 + sense[i + 1]
        else:
            return None
    elif len(sense) >= 12 and sense[0] & 0x7F == 0x70:         # fixed format
        mid, high = sense[10], sense[11]
    else:
        return None
    if (mid, high) == (0x4F, 0xC2):
        return True
    if (mid, high) == (0xF4, 0x2C):
        return False
    return None


def parse_attributes(data):
    """SMART READ DATA: the raw values of the attributes the test looks at"""
    out = {}
    for n in range(30):
        e = data[2 + 12 * n: 14 + 12 * n]
        if len(e) < 12 or e[0] == 0:
            continue
        if e[0] in ATTRS:
            raw = int.from_bytes(e[5:11], "little")
            out[ATTRS[e[0]]] = raw & 0xFF if e[0] == 194 else raw & 0xFFFFFFFF if e[0] == 9 else raw
    return out


def ata_model(identify):
    # IDENTIFY DEVICE words 27-46: the model, two characters to a word, each word's bytes swapped
    raw = identify[54:94]
    return _text(bytes(b for i in range(0, len(raw), 2) for b in (raw[i + 1], raw[i])))


def sata(path):
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    try:
        identify, _ = _ata(fd, 0xEC, read512=True)
        _, sense = _ata(fd, 0xB0, features=0xDA, lba_mid=0x4F, lba_high=0xC2)
        try:
            attrs, _ = _ata(fd, 0xB0, features=0xD0, lba_mid=0x4F, lba_high=0xC2, read512=True)
            attrs = parse_attributes(attrs)
        except OSError:
            attrs = {}
    finally:
        os.close(fd)
    passed = status_from_sense(sense)
    out = {"model_name": ata_model(identify), "ata_smart_attributes": attrs}
    if passed is not None:
        out["smart_status"] = {"passed": passed}
    bad = sum(attrs.get(k, 0) for k in ("reallocated_sectors", "pending_sectors", "uncorrectable_sectors"))
    if attrs:
        out["bad_sectors"] = bad
    return out


def health(disk):
    """smartctl -j -a /dev/DISK, the parts the stability test reads; {"error": ...} when the drive can't be asked"""
    path = f"/dev/{disk}"
    try:
        return nvme(path) if disk.startswith("nvme") else sata(path)
    except OSError as e:
        return {"error": f"{path}: {e.strerror or e}"}
