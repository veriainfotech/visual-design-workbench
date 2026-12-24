"""Image metadata and a small PNG decoder. Standard library only."""
from __future__ import annotations

import re
import struct
import zlib
from pathlib import Path
from typing import List, Optional, Tuple

Size = Tuple[int, int]
RASTER = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
IMAGE_EXTS = RASTER | {".svg", ".ico"}
MAX_PIXELS = 40_000_000


def _jpeg_size(data: bytes) -> Optional[Size]:
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            return None
        marker = data[i + 1]
        if marker == 0xFF:
            i += 1
            continue
        if marker in (0x01, *range(0xD0, 0xDA)):
            i += 2
            continue
        length = struct.unpack(">H", data[i + 2:i + 4])[0]
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            height, width = struct.unpack(">HH", data[i + 5:i + 9])
            return width, height
        i += 2 + length
    return None


def _webp_size(data: bytes) -> Optional[Size]:
    kind = data[12:16]
    if kind == b"VP8 " and data[23:26] == b"\x9d\x01\x2a":
        width, height = struct.unpack("<HH", data[26:30])
        return width & 0x3FFF, height & 0x3FFF
    if kind == b"VP8L" and data[20:21] == b"\x2f":
        bits = struct.unpack("<I", data[21:25])[0]
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    if kind == b"VP8X" and len(data) >= 30:
        return (int.from_bytes(data[24:27], "little") + 1,
                int.from_bytes(data[27:30], "little") + 1)
    return None


def _svg_size(data: bytes) -> Optional[Size]:
    tag = re.search(r"<svg\b[^>]*>", data.decode("utf-8", "replace"), re.S)
    if not tag:
        return None
    attrs = dict(re.findall(r'\b(width|height|viewBox)\s*=\s*["\']([^"\']*)["\']', tag.group(0)))
    try:
        if all(re.fullmatch(r"[\d.]+(px)?", attrs.get(k, "")) for k in ("width", "height")):
            return (round(float(attrs["width"].rstrip("px"))), round(float(attrs["height"].rstrip("px"))))
        box = [float(v) for v in re.split(r"[\s,]+", attrs["viewBox"].strip())]
        return round(box[2]), round(box[3])
    except (KeyError, ValueError, IndexError, OverflowError):
        return None


def image_size(path: Path) -> Optional[Size]:
    """Pixel dimensions, or None if the file is corrupted or unsupported."""
    ext = path.suffix.lower()
    try:
        with open(path, "rb") as handle:
            data = handle.read(2_000_000)
        if ext == ".png" and data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
            return struct.unpack(">II", data[16:24])
        if ext in (".jpg", ".jpeg") and data[:2] == b"\xff\xd8":
            return _jpeg_size(data)
        if ext == ".webp" and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            return _webp_size(data)
        if ext == ".gif" and data[:6] in (b"GIF87a", b"GIF89a"):
            return struct.unpack("<HH", data[6:10])
        if ext == ".ico" and data[:4] == b"\x00\x00\x01\x00":
            return data[6] or 256, data[7] or 256
        if ext == ".svg":
            return _svg_size(data)
    except (OSError, struct.error, IndexError):
        return None
    return None


def decode_png(path: Path) -> Tuple[int, int, int, bytes, List[Tuple[int, ...]]]:
    """Decode an 8-bit non-interlaced PNG: (width, height, color_type, pixel bytes, palette)."""
    data = Path(path).read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG file")
    pos, idat, palette, header, alpha = 8, [], [], None, b""
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        kind, body = data[pos + 4:pos + 8], data[pos + 8:pos + 8 + length]
        if kind == b"IHDR":
            header = struct.unpack(">IIBBBBB", body)
        elif kind == b"PLTE":
            palette = [tuple(body[i:i + 3]) for i in range(0, len(body), 3)]
        elif kind == b"tRNS":
            alpha = body
        elif kind == b"IDAT":
            idat.append(body)
        elif kind == b"IEND":
            break
        pos += 12 + length
    if header is None:
        raise ValueError("PNG header missing")
    width, height, depth, color_type, _, _, interlace = header
    if depth != 8 or interlace or color_type not in (0, 2, 3, 4, 6):
        raise ValueError("unsupported PNG variant (needs 8-bit, non-interlaced)")
    if width * height > MAX_PIXELS:
        raise ValueError("image too large")
    if color_type == 3:
        palette = [rgb + ((alpha[i],) if i < len(alpha) else (255,)) for i, rgb in enumerate(palette)]
    bpp = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color_type]
    stride = width * bpp
    expected = (stride + 1) * height
    raw = zlib.decompressobj().decompress(b"".join(idat), expected)
    if len(raw) < expected:
        raise ValueError("truncated PNG data")
    out = bytearray(stride * height)
    prev = bytearray(stride)
    for y in range(height):
        start = y * (stride + 1)
        mode, row = raw[start], bytearray(raw[start + 1:start + 1 + stride])
        if mode == 1:
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 255
        elif mode == 2:
            row = bytearray((a + b) & 255 for a, b in zip(row, prev))
        elif mode == 3:
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((left + prev[i]) >> 1)) & 255
        elif mode == 4:
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                row[i] = (row[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        elif mode != 0:
            raise ValueError("invalid PNG filter")
        out[y * stride:(y + 1) * stride] = row
        prev = row
    return width, height, color_type, bytes(out), palette
