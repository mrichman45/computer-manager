"""Capture a few frames from a camera through the kernel's V4L2 calls (what `v4l2-ctl --stream-mmap` did), without v4l-utils.

Uses the camera's current picture format; the frames are thrown away.
"""

import errno
import fcntl
import mmap
import os
import select
import struct
from pathlib import Path

QUERYCAP, REQBUFS = 0x80685600, 0xC0145608
QUERYBUF, QBUF, DQBUF = 0xC0585609, 0xC058560F, 0xC0585611
STREAMON, STREAMOFF = 0x40045612, 0x40045613
CAPTURE, MMAP = 1, 1
CAP_VIDEO_CAPTURE, CAP_STREAMING, CAP_DEVICE_CAPS = 0x1, 0x04000000, 0x80000000
BUF = "<IIIII4x16x16xIIQIIi4x"         # struct v4l2_buffer on 64-bit: 88 bytes
REQ = "<IIIIB3x"                       # struct v4l2_requestbuffers: 20 bytes


def caps(fd):
    """(card name, can capture video by streaming)"""
    raw = bytearray(104)
    fcntl.ioctl(fd, QUERYCAP, raw, True)
    card = raw[16:48].split(b"\0")[0].decode(errors="replace")
    everything, device = struct.unpack_from("<II", raw, 84)
    c = device if everything & CAP_DEVICE_CAPS else everything
    return card, bool(c & CAP_VIDEO_CAPTURE) and bool(c & CAP_STREAMING)


def cameras():
    """/dev/videoN nodes that capture video (a camera usually also has a metadata node, which doesn't)"""
    out = []
    for node in sorted(Path("/sys/class/video4linux").glob("video*"), key=lambda p: int(p.name[5:] or 0)):
        dev = f"/dev/{node.name}"
        try:
            fd = os.open(dev, os.O_RDWR | os.O_NONBLOCK)
        except OSError:
            continue
        try:
            if caps(fd)[1]:
                out.append(dev)
        except OSError:
            pass
        finally:
            os.close(fd)
    return out


def _buf(index):
    return bytearray(struct.pack(BUF, index, CAPTURE, 0, 0, 0, 0, MMAP, 0, 0, 0, 0))


def capture(dev, frames=3, timeout=10):
    """(True, "") when `frames` frames arrived; (False, why) otherwise. why is "busy" when another app has the camera."""
    try:
        fd = os.open(dev, os.O_RDWR | os.O_NONBLOCK)
    except OSError as e:
        return False, "busy" if e.errno == errno.EBUSY else e.strerror
    maps = []
    try:
        req = bytearray(struct.pack(REQ, 4, CAPTURE, MMAP, 0, 0))
        fcntl.ioctl(fd, REQBUFS, req, True)
        count = struct.unpack_from("<I", req)[0]
        if not count:
            return False, "the camera gave no buffers"
        for i in range(count):
            b = _buf(i)
            fcntl.ioctl(fd, QUERYBUF, b, True)
            fields = struct.unpack(BUF, b)
            offset, length = fields[7], fields[8]
            maps.append(mmap.mmap(fd, length, mmap.MAP_SHARED, mmap.PROT_READ, offset=offset))
            fcntl.ioctl(fd, QBUF, _buf(i), True)
        fcntl.ioctl(fd, STREAMON, struct.pack("<i", CAPTURE))
        got = 0
        while got < frames:
            ready, _, _ = select.select([fd], [], [], timeout)
            if not ready:
                return False, f"no picture came within {timeout} seconds"
            b = _buf(0)
            try:
                fcntl.ioctl(fd, DQBUF, b, True)
            except BlockingIOError:
                continue
            index, _, used = struct.unpack(BUF, b)[:3]
            if used:
                got += 1
            fcntl.ioctl(fd, QBUF, _buf(index), True)
        return True, ""
    except OSError as e:
        return False, "busy" if e.errno == errno.EBUSY else (e.strerror or str(e))
    finally:
        try:
            fcntl.ioctl(fd, STREAMOFF, struct.pack("<i", CAPTURE))
        except OSError:
            pass
        for m in maps:
            m.close()
        try:
            fcntl.ioctl(fd, REQBUFS, bytearray(struct.pack(REQ, 0, CAPTURE, MMAP, 0, 0)), True)
        except OSError:
            pass
        os.close(fd)
