import struct
import sys
import zlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from capture_pager_frame import framebuffer_png, FRAME_SIZE


def test_rgb565_orientation():
    raw = bytearray(FRAME_SIZE)
    # Native top-right becomes landscape top-left (counterclockwise).
    for index, value in [(221, 0xf800), (479*222+221, 0x07e0), (0, 0x001f), (479*222, 0xffff)]:
        struct.pack_into("<H", raw, index*2, value)
    png = framebuffer_png(raw)
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack_from(">II", png, 16) == (480, 222)
    n = struct.unpack_from(">I", png, 33)[0]
    pixels = zlib.decompress(png[41:41+n])
    stride = 480*3+1
    assert pixels[1:4] == bytes((255,0,0))
    assert pixels[stride-3:stride] == bytes((0,255,0))
    assert pixels[221*stride+1:221*stride+4] == bytes((0,0,255))
    assert pixels[-3:] == bytes((255,255,255))
    try:
        framebuffer_png(b"")
    except ValueError:
        pass
    else:
        raise AssertionError("Accepted an incomplete frame")
