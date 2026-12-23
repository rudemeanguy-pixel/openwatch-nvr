from __future__ import annotations

import io
import math
import random
from datetime import datetime
from typing import Any

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

WIDTH = 960
HEIGHT = 540
PTZ_WORLD_W = 1680
PTZ_WORLD_H = 980

_FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/Library/Fonts/Arial.ttf",
    "C:\\Windows\\Fonts\\arial.ttf",
]
_FONT_BOLD = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "C:\\Windows\\Fonts\\arialbd.ttf",
]


def _font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    for path in _FONT_BOLD if bold else _FONT_CANDIDATES:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _is_night(now: datetime | None = None) -> bool:
    hour = (now or datetime.now()).hour
    return hour < 6 or hour >= 19


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _sky(draw: ImageDraw.ImageDraw, w: int, h: int, night: bool) -> None:
    if night:
        top, bot = (8, 12, 22), (18, 24, 36)
    else:
        top, bot = (92, 138, 186), (186, 206, 214)
    for y in range(h):
        t = y / max(h - 1, 1)
        color = tuple(int(_lerp(top[i], bot[i], t)) for i in range(3))
        draw.line([(0, y), (w, y)], fill=color)


def _ground(draw: ImageDraw.ImageDraw, w: int, h: int, y0: int, night: bool, kind: str) -> None:
    if kind == "gravel":
        base = (62, 58, 52) if night else (118, 108, 92)
    elif kind == "dirt":
        base = (48, 38, 28) if night else (112, 86, 58)
    else:
        base = (28, 42, 28) if night else (62, 92, 52)
    draw.rectangle([0, y0, w, h], fill=base)
    rng = random.Random(17 + y0)
    for _ in range(180):
        x = rng.randint(0, w - 1)
        y = rng.randint(y0, h - 1)
        shade = rng.randint(-18, 18)
        c = tuple(max(0, min(255, base[i] + shade)) for i in range(3))
        draw.point((x, y), fill=c)


def _fence(draw: ImageDraw.ImageDraw, w: int, y: int, night: bool) -> None:
    post = (42, 32, 24) if night else (92, 68, 42)
    rail = (56, 42, 30) if night else (118, 88, 54)
    for x in range(20, w, 70):
        draw.rectangle([x, y - 46, x + 8, y + 18], fill=post)
    draw.rectangle([0, y - 28, w, y - 22], fill=rail)
    draw.rectangle([0, y - 8, w, y - 2], fill=rail)


def _barn(draw: ImageDraw.ImageDraw, x: int, y: int, night: bool) -> None:
    wall = (78, 28, 24) if night else (142, 48, 38)
    roof = (36, 28, 26) if night else (72, 52, 44)
    trim = (28, 22, 20) if night else (58, 42, 36)
    draw.polygon([(x, y), (x + 220, y), (x + 250, y + 70), (x - 30, y + 70)], fill=roof)
    draw.rectangle([x, y + 70, x + 220, y + 250], fill=wall)
    draw.rectangle([x + 88, y + 140, x + 132, y + 250], fill=trim)
    draw.rectangle([x + 28, y + 110, x + 62, y + 148], fill=(18, 22, 28) if night else (48, 62, 78))
    draw.rectangle([x + 158, y + 110, x + 192, y + 148], fill=(18, 22, 28) if night else (48, 62, 78))


def _gate(draw: ImageDraw.ImageDraw, x: int, y: int, night: bool) -> None:
    metal = (70, 74, 78) if night else (128, 132, 136)
    draw.rectangle([x, y - 70, x + 10, y + 20], fill=metal)
    draw.rectangle([x + 150, y - 70, x + 160, y + 20], fill=metal)
    for i in range(6):
        yy = y - 62 + i * 12
        draw.line([(x + 10, yy), (x + 150, yy)], fill=metal, width=2)
    draw.line([(x + 10, y - 62), (x + 150, y + 8)], fill=metal, width=2)


def _person(draw: ImageDraw.ImageDraw, x: int, y: int, night: bool, scale: float = 1.0) -> None:
    body = (28, 32, 40) if night else (36, 48, 72)
    skin = (92, 74, 62) if night else (196, 154, 122)
    h = int(78 * scale)
    w = int(22 * scale)
    draw.ellipse([x - 8 * scale, y - h, x + 8 * scale, y - h + 16 * scale], fill=skin)
    draw.rectangle([x - w // 2, y - h + 16 * scale, x + w // 2, y - 22 * scale], fill=body)
    draw.rectangle([x - w // 2, y - 22 * scale, x - 4, y], fill=body)
    draw.rectangle([x + 4, y - 22 * scale, x + w // 2, y], fill=body)


def _vehicle(draw: ImageDraw.ImageDraw, x: int, y: int, night: bool, scale: float = 1.0) -> None:
    body = (28, 42, 68) if night else (42, 78, 128)
    glass = (18, 24, 32) if night else (120, 150, 176)
    w, h = int(150 * scale), int(52 * scale)
    draw.rounded_rectangle([x, y - h, x + w, y], radius=8, fill=body)
    draw.polygon(
        [(x + 28 * scale, y - h), (x + 52 * scale, y - h - 22 * scale), (x + 108 * scale, y - h - 22 * scale), (x + 128 * scale, y - h)],
        fill=body,
    )
    draw.rectangle([x + 56 * scale, y - h - 18 * scale, x + 104 * scale, y - h - 2], fill=glass)
    wheel = (16, 16, 16)
    draw.ellipse([x + 18 * scale, y - 16 * scale, x + 42 * scale, y + 8 * scale], fill=wheel)
    draw.ellipse([x + w - 46 * scale, y - 16 * scale, x + w - 22 * scale, y + 8 * scale], fill=wheel)
    if night:
        draw.ellipse([x + w - 10, y - 28 * scale, x + w + 8, y - 16 * scale], fill=(220, 210, 140))


def _animal(draw: ImageDraw.ImageDraw, x: int, y: int, night: bool, kind: str = "dog") -> None:
    if kind == "cow":
        body = (48, 42, 38) if night else (92, 78, 64)
        draw.ellipse([x, y - 36, x + 70, y], fill=body)
        draw.ellipse([x + 58, y - 48, x + 82, y - 22], fill=body)
        draw.rectangle([x + 10, y - 8, x + 16, y + 10], fill=body)
        draw.rectangle([x + 50, y - 8, x + 56, y + 10], fill=body)
    else:
        body = (54, 42, 30) if night else (128, 92, 58)
        draw.ellipse([x, y - 22, x + 46, y], fill=body)
        draw.ellipse([x + 36, y - 30, x + 54, y - 12], fill=body)
        draw.polygon([(x + 40, y - 28), (x + 38, y - 40), (x + 46, y - 28)], fill=body)
        draw.rectangle([x + 8, y - 4, x + 12, y + 8], fill=body)
        draw.rectangle([x + 30, y - 4, x + 34, y + 8], fill=body)


def _package(draw: ImageDraw.ImageDraw, x: int, y: int, night: bool) -> None:
    box = (92, 68, 38) if night else (176, 132, 72)
    tape = (70, 52, 28) if night else (140, 104, 52)
    draw.rectangle([x, y - 28, x + 36, y], fill=box)
    draw.rectangle([x + 16, y - 28, x + 20, y], fill=tape)
    draw.rectangle([x, y - 16, x + 36, y - 12], fill=tape)


def _apply_cctv(img: Image.Image, night: bool, seed: int) -> Image.Image:
    if night:
        gray = img.convert("L")
        img = Image.merge("RGB", (gray.point(lambda p: int(p * 0.55)), gray.point(lambda p: int(p * 0.95)), gray.point(lambda p: int(p * 0.62))))
        img = ImageEnhance.Contrast(img).enhance(1.25)
    noise = Image.effect_noise(img.size, 12 if night else 8).convert("L")
    noise_rgb = Image.merge("RGB", (noise, noise, noise))
    img = Image.blend(img, noise_rgb, 0.08 if night else 0.05)
    img = img.filter(ImageFilter.SMOOTH)
    return img


def _osd(img: Image.Image, camera_name: str, model: str, night: bool, extra: str = "") -> Image.Image:
    draw = ImageDraw.Draw(img)
    w, h = img.size
    stamp = datetime.now().strftime("%Y-%m-%d  %H:%M:%S")
    font = _font(16, bold=True)
    small = _font(13)
    draw.rectangle([0, 0, w, 34], fill=(0, 0, 0, 140))
    draw.rectangle([0, h - 30, w, h], fill=(0, 0, 0, 140))
    draw.text((12, 8), camera_name.upper(), font=font, fill=(236, 240, 244))
    draw.text((w - 210, 8), stamp, font=small, fill=(210, 216, 222))
    mode = "IR NIGHT" if night else "DAY"
    draw.text((12, h - 22), f"{model}   {mode}   {extra}".strip(), font=small, fill=(196, 204, 212))
    draw.ellipse([w - 28, h - 22, w - 16, h - 10], fill=(196, 48, 48))
    draw.text((w - 78, h - 24), "LIVE", font=small, fill=(220, 80, 80))
    return img


def _activity(t: float, period: float, duration: float) -> float | None:
    phase = t % period
    if phase <= duration:
        return phase / duration
    return None


def render_scene(
    scene: str,
    camera_name: str,
    model: str,
    t: float | None = None,
    pan: float = 0.0,
    tilt: float = 0.0,
    scenario: str | None = None,
    width: int = WIDTH,
    height: int = HEIGHT,
) -> tuple[Image.Image, dict[str, Any]]:
    now_t = t if t is not None else datetime.now().timestamp()
    night = _is_night()
    hint: dict[str, Any] = {"tag": "motion", "objects": []}

    if scene == "barn_ptz":
        world = Image.new("RGB", (PTZ_WORLD_W, PTZ_WORLD_H), (20, 24, 28))
        draw = ImageDraw.Draw(world)
        _sky(draw, PTZ_WORLD_W, PTZ_WORLD_H, night)
        _ground(draw, PTZ_WORLD_W, PTZ_WORLD_H, 430, night, "grass")
        _barn(draw, 620, 250, night)
        _fence(draw, PTZ_WORLD_W, 470, night)
        cow_x = 180 + int(40 * math.sin(now_t / 7))
        _animal(draw, cow_x, 560, night, "cow")
        _animal(draw, 980, 575, night, "cow")
        dog_prog = _activity(now_t, 18, 10) if scenario in {None, "animal"} else None
        if scenario == "animal" or dog_prog is not None:
            p = dog_prog if dog_prog is not None else ((now_t % 8) / 8)
            _animal(draw, 240 + int(p * 700), 620, night, "dog")
            hint = {"tag": "animal", "objects": ["animal"]}
        if scenario == "person":
            _person(draw, 700 + int((now_t % 6) * 20), 640, night, 1.15)
            hint = {"tag": "person", "objects": ["person"]}
        pan_px = int((pan / 180.0) * 360)
        tilt_px = int((tilt / 90.0) * 180)
        left = max(0, min(PTZ_WORLD_W - width, (PTZ_WORLD_W - width) // 2 + pan_px))
        top = max(0, min(PTZ_WORLD_H - height, (PTZ_WORLD_H - height) // 2 - tilt_px))
        img = world.crop((left, top, left + width, top + height))
        extra = f"PAN {pan:+.0f}  TILT {tilt:+.0f}"
    else:
        img = Image.new("RGB", (width, height), (20, 24, 28))
        draw = ImageDraw.Draw(img)
        _sky(draw, width, height, night)
        if scene == "driveway":
            _ground(draw, width, height, 250, night, "gravel")
            draw.polygon([(280, 250), (680, 250), (860, height), (80, height)], fill=(70, 66, 60) if night else (132, 122, 104))
            draw.rectangle([70, 210, 92, 310], fill=(48, 36, 28) if night else (96, 70, 46))
            draw.rectangle([48, 188, 114, 214], fill=(36, 48, 62) if night else (72, 92, 112))
            extra = "DRIVE"
        else:
            _ground(draw, width, height, 270, night, "dirt")
            draw.polygon([(300, 270), (660, 270), (820, height), (140, height)], fill=(58, 46, 34) if night else (124, 96, 64))
            _fence(draw, width, 300, night)
            _gate(draw, 400, 300, night)
            extra = "GATE"

        if scenario == "person" or (scenario is None and _activity(now_t, 22, 9) is not None):
            p = _activity(now_t, 22, 9) if scenario is None else ((now_t % 6) / 6)
            if p is not None:
                _person(draw, 160 + int(p * 620), 430, night)
                hint = {"tag": "person", "objects": ["person"]}
        if scenario == "vehicle" or (scenario is None and scene == "driveway" and _activity(now_t + 7, 28, 8) is not None):
            p = _activity(now_t + 7, 28, 8) if scenario is None else ((now_t % 6) / 6)
            if p is not None:
                _vehicle(draw, -80 + int(p * 900), 455, night)
                hint = {"tag": "vehicle", "objects": ["vehicle"]}
        if scenario == "animal" or (scenario is None and scene == "farm_gate" and _activity(now_t + 3, 26, 8) is not None):
            p = _activity(now_t + 3, 26, 8) if scenario is None else ((now_t % 6) / 6)
            if p is not None:
                _animal(draw, 80 + int(p * 700), 455, night, "dog")
                hint = {"tag": "animal", "objects": ["animal"]}
        if scenario == "package" or (scenario is None and scene == "farm_gate" and _activity(now_t + 11, 40, 12) is not None):
            _package(draw, 455, 392, night)
            if hint["tag"] == "motion":
                hint = {"tag": "package", "objects": ["package"]}
        if scenario == "motion":
            hint = {"tag": "motion", "objects": []}

    img = _apply_cctv(img, night, int(now_t))
    img = _osd(img, camera_name, model, night, extra)
    return img, hint


def render_jpeg(**kwargs: Any) -> tuple[bytes, dict[str, Any]]:
    img, hint = render_scene(**kwargs)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=82)
    return buf.getvalue(), hint
