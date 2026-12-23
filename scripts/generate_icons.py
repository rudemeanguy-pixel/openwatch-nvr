#!/usr/bin/env python3
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1] / "frontend" / "public"


def make_icon(size: int, dest: Path) -> None:
    img = Image.new("RGB", (size, size), (9, 11, 14))
    draw = ImageDraw.Draw(img)
    margin = size // 8
    draw.rounded_rectangle([margin, margin, size - margin, size - margin], radius=size // 8, fill=(18, 28, 38))
    cx, cy = size // 2, size // 2
    r = size // 4
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(61, 156, 240), width=max(4, size // 32))
    draw.ellipse([cx - r // 3, cy - r // 3, cx + r // 3, cy + r // 3], fill=(61, 156, 240))
    img.save(dest)


def main() -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    make_icon(192, ROOT / "icon-192.png")
    make_icon(512, ROOT / "icon-512.png")


if __name__ == "__main__":
    main()
