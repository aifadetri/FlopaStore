"""Each number draws a 12-pixel row of the storefront artwork."""

import struct
import zlib

GLYPHS = {
    "switch": [0, 0x7FE, 0x801, 0x9F9, 0xDF9, 0x9F9, 0x9FB, 0x9F9, 0x801, 0x7FE, 0, 0],
    "bluetooth": [
        0x060,
        0x050,
        0x048,
        0x444,
        0x248,
        0x150,
        0x0E0,
        0x150,
        0x248,
        0x444,
        0x048,
        0x070,
    ],
    "shop": [
        0x3FC,
        0x402,
        0x402,
        0x999,
        0x999,
        0xFFF,
        0x666,
        0x402,
        0x4E2,
        0x4A2,
        0x4A2,
        0x7FE,
    ],
    "flopadrop": [
        0,
        0x01F,
        0x011,
        0x7FF,
        0x413,
        0xE26,
        0x542,
        0x492,
        0xF02,
        0x402,
        0x7FE,
        0,
    ],
    "pulse": [
        0,
        0xFFF,
        0x801,
        0x841,
        0x8A1,
        0x915,
        0xF1F,
        0x801,
        0xFFF,
        0x060,
        0x1F8,
        0,
    ],
    "focus": [
        0x1F8,
        0x060,
        0x1FB,
        0x204,
        0x462,
        0x462,
        0x47A,
        0x402,
        0x402,
        0x204,
        0x1F8,
        0,
    ],
    "dice": [
        0,
        0x3FC,
        0x402,
        0x58A,
        0x58A,
        0x462,
        0x462,
        0x51A,
        0x51A,
        0x402,
        0x3FC,
        0,
    ],
    "lights": [0, 0x736, 0x726, 0x736, 0, 0x777, 0x252, 0x777, 0, 0x737, 0x572, 0x737],
    "box": [
        0x060,
        0x198,
        0x606,
        0x999,
        0x867,
        0x861,
        0x861,
        0x861,
        0x861,
        0x666,
        0x198,
        0x060,
    ],
    "plus": [0, 0, 0x060, 0x060, 0x060, 0x7FE, 0x7FE, 0x060, 0x060, 0x060, 0, 0],
    "sync": [
        0,
        0x1F2,
        0x306,
        0x60E,
        0x41E,
        0x400,
        0x002,
        0x782,
        0x706,
        0x60C,
        0x4F8,
        0,
    ],
    "link": [
        0x01E,
        0x033,
        0x061,
        0x0C3,
        0x196,
        0x33C,
        0x780,
        0xCA0,
        0x830,
        0xC60,
        0x7C0,
        0,
    ],
}


def png(name, inverse=False, menu=False):
    def chunk(tag, raw):
        return (
            struct.pack(">I", len(raw))
            + tag
            + raw
            + struct.pack(">I", zlib.crc32(tag + raw))
        )

    raw = b"".join(
        b"\0"
        + bytes(
            255 if bool(row & (1 << bit)) == inverse else 0 for bit in range(11, -1, -1)
        )
        for row in GLYPHS[name]
    )
    if menu:
        raw = b"".join(
            b"\0"
            + b"".join(
                b"\0\0\0\xff" if bit >= 0 and row & (1 << bit) else b"\0\0\0\0"
                for bit in range(12, -2, -1)
            )
            for row in [0, *GLYPHS[name], 0]
        )
    n = 14 if menu else 12
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">2I5B", n, n, 8, 6 if menu else 0, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )
