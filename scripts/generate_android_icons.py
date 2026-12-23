#!/usr/bin/env python3
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1] / "frontend" / "android" / "app" / "src" / "main" / "res"
SIZES = {
    "mipmap-mdpi": 48,
    "mipmap-hdpi": 72,
    "mipmap-xhdpi": 96,
    "mipmap-xxhdpi": 144,
    "mipmap-xxxhdpi": 192,
}


def make_icon(size: int) -> Image.Image:
    img = Image.new("RGB", (size, size), (9, 11, 14))
    draw = ImageDraw.Draw(img)
    margin = size // 8
    draw.rounded_rectangle([margin, margin, size - margin, size - margin], radius=size // 8, fill=(18, 28, 38))
    cx, cy = size // 2, size // 2
    r = size // 4
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(61, 156, 240), width=max(3, size // 32))
    draw.ellipse([cx - r // 3, cy - r // 3, cx + r // 3, cy + r // 3], fill=(61, 156, 240))
    return img


def main() -> None:
    for folder, size in SIZES.items():
        dest = ROOT / folder
        dest.mkdir(parents=True, exist_ok=True)
        icon = make_icon(size)
        icon.save(dest / "ic_launcher.png")
        icon.save(dest / "ic_launcher_round.png")
        icon.save(dest / "ic_launcher_foreground.png")


if __name__ == "__main__":
    main()
