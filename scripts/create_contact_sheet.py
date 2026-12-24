#!/usr/bin/env python3
"""Build a labelled contact sheet from local images.

With Pillow installed the sheet is a PNG. Without it, a self-contained SVG with the
images embedded is written instead (open it in a browser; nothing to install).
"""
from __future__ import annotations

import argparse
import base64
from pathlib import Path
from typing import List, Tuple
from xml.sax.saxutils import escape

import vdw_common as c
from vdw_images import IMAGE_EXTS, image_size

MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
        ".gif": "image/gif", ".svg": "image/svg+xml", ".ico": "image/x-icon"}
MAX_EMBED = 15 * 1024 * 1024
LABEL, PAD = 28, 12


def collect(source: Path) -> List[Path]:
    return [p for p in c.iter_files(source) if p.suffix.lower() in IMAGE_EXTS]


def _short(name: str, width: int) -> str:
    limit = max(8, width // 7)
    return name if len(name) <= limit else "…" + name[-(limit - 1):]


def svg_sheet(images: List[Path], source: Path, columns: int, tw: int, th: int) -> Tuple[str, int]:
    cell_w, cell_h = tw + PAD, th + LABEL + PAD
    rows = (len(images) + columns - 1) // columns
    width, height = columns * cell_w + PAD, rows * cell_h + PAD
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
             f'viewBox="0 0 {width} {height}" font-family="sans-serif" font-size="12">',
             f'<rect width="{width}" height="{height}" fill="#e5e5e5"/>']
    failed = 0
    for i, path in enumerate(images):
        x, y = PAD + (i % columns) * cell_w, PAD + (i // columns) * cell_h
        name = escape(path.relative_to(source).as_posix())
        parts.append(f'<rect x="{x}" y="{y}" width="{tw}" height="{th}" fill="#ffffff"/>')
        if image_size(path) and path.stat().st_size <= MAX_EMBED:
            data = base64.b64encode(path.read_bytes()).decode("ascii")
            parts.append(f'<image x="{x}" y="{y}" width="{tw}" height="{th}" preserveAspectRatio="xMidYMid meet" '
                         f'href="data:{MIME[path.suffix.lower()]};base64,{data}"/>')
        else:
            failed += 1
            parts.append(f'<text x="{x + 8}" y="{y + th // 2}" fill="#a00">unreadable or too large</text>')
        parts.append(f'<text x="{x}" y="{y + th + 18}" fill="#111"><title>{name}</title>'
                     f'{escape(_short(path.relative_to(source).as_posix(), tw))}</text>')
    return "\n".join(parts + ["</svg>"]) + "\n", failed


def png_sheet(images: List[Path], source: Path, output: Path, columns: int, tw: int, th: int) -> int:
    from PIL import Image, ImageDraw  # optional dependency

    cell_w, cell_h = tw + PAD, th + LABEL + PAD
    rows = (len(images) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * cell_w + PAD, rows * cell_h + PAD), "#e5e5e5")
    draw = ImageDraw.Draw(sheet)
    failed = 0
    for i, path in enumerate(images):
        x, y = PAD + (i % columns) * cell_w, PAD + (i // columns) * cell_h
        draw.rectangle([x, y, x + tw - 1, y + th - 1], fill="white")
        try:
            with Image.open(path) as image:
                thumb = image.convert("RGBA")
                thumb.thumbnail((tw, th))
                sheet.paste(thumb, (x + (tw - thumb.width) // 2, y + (th - thumb.height) // 2), thumb)
        except Exception:  # corrupted or unsupported (e.g. SVG): keep a placeholder
            failed += 1
            draw.text((x + 8, y + th // 2), "cannot render", fill="#aa0000")
        label = _short(path.relative_to(source).as_posix(), tw)
        draw.text((x, y + th + 6), label.encode("ascii", "replace").decode(), fill="#111111")
    sheet.save(output, "PNG")
    return failed


def pillow_available() -> bool:
    try:
        import PIL  # noqa: F401
        return True
    except ImportError:
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", help="directory of images")
    parser.add_argument("--output", required=True, help="output path without extension")
    parser.add_argument("--columns", type=int, default=4)
    parser.add_argument("--thumb-width", type=int, default=320)
    parser.add_argument("--thumb-height", type=int, default=320)
    parser.add_argument("--format", choices=["auto", "png", "svg"], default="auto")
    args = parser.parse_args()
    if min(args.columns, args.thumb_width, args.thumb_height) < 1 or args.columns > 12 \
            or max(args.thumb_width, args.thumb_height) > 1600:
        raise c.VDWError("columns must be 1-12 and thumbnail sides 1-1600", c.EXIT_USAGE)
    source = Path(args.source).expanduser().resolve()
    images = collect(source)
    if not images:
        raise c.VDWError(f"no images found in {source}")
    fmt = args.format if args.format != "auto" else ("png" if pillow_available() else "svg")
    if fmt == "png" and not pillow_available():
        raise c.VDWError("PNG output needs Pillow, which is not installed; use --format svg")
    output = c.assert_writable_location(Path(args.output + "." + fmt))
    output.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "png":
        failed = png_sheet(images, source, output, args.columns, args.thumb_width, args.thumb_height)
    else:
        text, failed = svg_sheet(images, source, args.columns, args.thumb_width, args.thumb_height)
        c.atomic_write_text(output, text)
        if args.format == "auto":
            print("Note: Pillow is not installed; wrote an SVG sheet (view it in a browser).")
    print(f"Contact sheet: {output} ({len(images)} image(s), {failed} not rendered)")
    return c.EXIT_OK


if __name__ == "__main__":
    c.run_cli(main)
