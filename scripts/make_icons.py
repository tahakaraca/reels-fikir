"""Writes the PNG home-screen icons (camera on pink) with stdlib only. Run once at setup."""
import struct
import zlib
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"
PINK, WHITE = (214, 51, 108), (255, 255, 255)


def rounded(x, y, x0, y0, x1, y1, r):
    if not (x0 <= x <= x1 and y0 <= y <= y1):
        return False
    cx = min(max(x, x0 + r), x1 - r)
    cy = min(max(y, y0 + r), y1 - r)
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def pixel(u, v):  # u, v in 0..100 (same geometry as icon.svg, full-bleed background)
    d = (u - 50) ** 2 + (v - 54) ** 2
    if d <= 36:
        return WHITE
    if d <= 144:
        return PINK
    if rounded(u, v, 20, 34, 80, 74, 8) or rounded(u, v, 38, 26, 62, 36, 3):
        return WHITE
    return PINK


def png(size, path):
    rows = b""
    for y in range(size):
        rows += b"\x00" + b"".join(bytes(pixel(x * 100 / size, y * 100 / size)) for x in range(size))

    def chunk(t, data):
        return struct.pack(">I", len(data)) + t + data + struct.pack(">I", zlib.crc32(t + data) & 0xFFFFFFFF)
    raw = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
    raw += chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b"")
    path.write_bytes(raw)


for s in (180, 192, 512):
    png(s, DOCS / f"icon-{s}.png")
print("icons written")
