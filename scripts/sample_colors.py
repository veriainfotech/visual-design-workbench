#!/usr/bin/env python3
"""Measure colors in local images, CSS, SVG or HTML.

PNG is decoded with the standard library. JPEG/WebP/GIF use Pillow if installed, or
macOS 'sips'. Pixel values are reported as stored; embedded color profiles (for
example Display P3) are not converted.
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import vdw_common as c
from vdw_images import RASTER, decode_png

RGB = Tuple[int, int, int]


def _hex(rgb: RGB) -> str:
    return "#%02X%02X%02X" % rgb


class Pixels:
    def __init__(self, path: Path) -> None:
        self.method = "stdlib PNG decoder"
        if path.suffix.lower() == ".png":
            self._load(path)
            return
        try:
            from PIL import Image
        except ImportError:
            if not shutil.which("sips"):
                raise c.VDWError(f"cannot decode {path.suffix} without Pillow or sips: colors are Unknown")
            with tempfile.TemporaryDirectory() as tmp:
                converted = Path(tmp) / "converted.png"
                done = subprocess.run(["sips", "-s", "format", "png", str(path), "--out", str(converted)],
                                      capture_output=True, timeout=60)
                if done.returncode or not converted.is_file():
                    raise c.VDWError(f"sips could not convert {path.name}")
                self.method = "sips conversion to PNG"
                self._load(converted)
            return
        with tempfile.TemporaryDirectory() as tmp:
            converted = Path(tmp) / "converted.png"
            with Image.open(path) as image:
                image.convert("RGBA").save(converted)
            self.method = "Pillow conversion to PNG"
            self._load(converted)

    def _load(self, path: Path) -> None:
        self.width, self.height, self.kind, self.data, self.palette = decode_png(path)

    def get(self, x: int, y: int) -> Optional[RGB]:
        """Color at x,y, or None for a mostly transparent pixel."""
        bpp = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[self.kind]
        i = (y * self.width + x) * bpp
        d = self.data
        if self.kind == 3:
            r, g, b, a = self.palette[d[i]]
        elif self.kind in (0, 4):
            r = g = b = d[i]
            a = d[i + 1] if self.kind == 4 else 255
        else:
            r, g, b = d[i], d[i + 1], d[i + 2]
            a = d[i + 3] if self.kind == 6 else 255
        return (r, g, b) if a >= 128 else None


def dominant(pixels: Pixels, region: Optional[Tuple[int, int, int, int]] = None, top: int = 8) -> list:
    x0, y0, w, h = region or (0, 0, pixels.width, pixels.height)
    if x0 < 0 or y0 < 0 or w < 1 or h < 1 or x0 + w > pixels.width or y0 + h > pixels.height:
        raise c.VDWError(f"region outside image {pixels.width}x{pixels.height}", c.EXIT_USAGE)
    step = max(1, int((w * h / 200_000) ** 0.5))
    buckets: Dict[RGB, collections.Counter] = collections.defaultdict(collections.Counter)
    total = 0
    for y in range(y0, y0 + h, step):
        for x in range(x0, x0 + w, step):
            rgb = pixels.get(x, y)
            if rgb:
                buckets[(rgb[0] >> 3, rgb[1] >> 3, rgb[2] >> 3)][rgb] += 1
                total += 1
    ranked = sorted(buckets.values(), key=lambda counter: -sum(counter.values()))[:top]
    # Report the most frequent real pixel value of each bucket, not an average.
    return [{"hex": _hex(k.most_common(1)[0][0]), "share": round(sum(k.values()) / total, 4)} for k in ranked]


def declared(path: Path, top: int = 30) -> list:
    text = path.read_text(encoding="utf-8", errors="replace")
    found = re.findall(r"#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b|(?:rgba?|hsla?)\([^)]*\)", text)
    return [{"value": v, "count": n} for v, n in collections.Counter(x.lower() for x in found).most_common(top)]


def analyze(path: Path, region=None, points=(), top: int = 8) -> Dict[str, Any]:
    name = path.name[:-4] if path.name.endswith((".html.txt", ".svg.txt")) else path.name
    ext = Path(name).suffix.lower()
    if ext in (".css", ".svg", ".html", ".htm"):
        return {"file": str(path), "classification": "Measured (declared in source)", "colors": declared(path)}
    if ext not in RASTER:
        raise c.VDWError(f"unsupported file type: {path.name}", c.EXIT_USAGE)
    try:
        pixels = Pixels(path)
        result: Dict[str, Any] = {"file": str(path), "classification": "Measured (pixel sample)",
                                  "method": pixels.method, "size": [pixels.width, pixels.height]}
        if points:
            result["points"] = []
            for x, y in points:
                if not (0 <= x < pixels.width and 0 <= y < pixels.height):
                    raise c.VDWError(f"point {x},{y} outside image", c.EXIT_USAGE)
                rgb = pixels.get(x, y)
                result["points"].append({"x": x, "y": y, "hex": _hex(rgb) if rgb else "transparent"})
        else:
            result["colors"] = dominant(pixels, region, top)
    except (ValueError, IndexError, OSError) as exc:
        raise c.VDWError(f"cannot read {path.name}: {exc}")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="+")
    parser.add_argument("--region", help="x,y,width,height in pixels")
    parser.add_argument("--point", action="append", default=[], help="x,y (repeatable)")
    parser.add_argument("--top", type=int, default=8)
    args = parser.parse_args()
    try:
        region = tuple(int(v) for v in args.region.split(",")) if args.region else None
        points = [tuple(int(v) for v in p.split(",")) for p in args.point]
        assert (region is None or len(region) == 4) and all(len(p) == 2 for p in points)
    except (ValueError, AssertionError):
        raise c.VDWError("--region needs x,y,w,h and --point needs x,y", c.EXIT_USAGE)
    print(json.dumps([analyze(Path(f).expanduser(), region, points, args.top) for f in args.files], indent=2))
    return c.EXIT_OK


if __name__ == "__main__":
    c.run_cli(main)
