#!/usr/bin/env python3
"""Capture a Pager LCD as a 480x222 PNG. Standard Python only; no writes to hardware."""
import argparse
import struct
import subprocess
import zlib
from pathlib import Path

NATIVE_WIDTH, NATIVE_HEIGHT = 222, 480
FRAME_SIZE = NATIVE_WIDTH * NATIVE_HEIGHT * 2


def _chunk(kind, data):
    return (struct.pack(">I", len(data)) + kind + data +
            struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff))


def framebuffer_png(raw, clockwise=False):
    """Decode native little-endian RGB565, rotate into landscape, encode PNG."""
    if len(raw) != FRAME_SIZE:
        raise ValueError(f"Expected {FRAME_SIZE} bytes, got {len(raw)}")
    pixels = struct.unpack(f"<{FRAME_SIZE // 2}H", raw)
    rows = bytearray()
    for y in range(NATIVE_WIDTH):
        rows.append(0)  # PNG filter: none
        for x in range(NATIVE_HEIGHT):
            if clockwise:
                index = (NATIVE_HEIGHT - 1 - x) * NATIVE_WIDTH + y
            else:
                index = x * NATIVE_WIDTH + (NATIVE_WIDTH - 1 - y)
            value = pixels[index]
            rows.extend((((value >> 11) & 31) * 255 // 31,
                         ((value >> 5) & 63) * 255 // 63,
                         (value & 31) * 255 // 31))
    header = struct.pack(">IIBBBBB", NATIVE_HEIGHT, NATIVE_WIDTH, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", header) +
            _chunk(b"IDAT", zlib.compress(rows)) + _chunk(b"IEND", b""))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--ssh", metavar="USER@HOST", help="use existing trusted SSH login")
    source.add_argument("--raw", type=Path, help="read one frame from a raw file")
    source.add_argument("--device", action="store_true", help="read local /dev/fb0 on Pager")
    parser.add_argument("--clockwise", action="store_true", help="opposite panel orientation")
    args = parser.parse_args()
    if args.ssh:
        if args.ssh.startswith("-"):
            parser.error("invalid SSH destination")
        raw = subprocess.check_output(["ssh", "-o", "ConnectTimeout=5", "-o",
                                       "StrictHostKeyChecking=yes", "--", args.ssh,
                                       "dd if=/dev/fb0 bs=213120 count=1 2>/dev/null"])
    else:
        source = Path("/dev/fb0") if args.device else args.raw
        with source.open("rb") as f:
            raw = f.read(FRAME_SIZE)
    args.output.write_bytes(framebuffer_png(raw, args.clockwise))
    print(f"Captured {NATIVE_HEIGHT}x{NATIVE_WIDTH}: {args.output}")


if __name__ == "__main__":
    main()
