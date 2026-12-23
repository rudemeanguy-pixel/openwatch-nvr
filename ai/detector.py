from __future__ import annotations

import io
from dataclasses import dataclass
from typing import Any

from PIL import Image, ImageChops, ImageStat

COCO_TO_TAG = {
    "person": "person",
    "bicycle": "vehicle",
    "car": "vehicle",
    "motorcycle": "vehicle",
    "bus": "vehicle",
    "truck": "vehicle",
    "bird": "animal",
    "cat": "animal",
    "dog": "animal",
    "horse": "animal",
    "sheep": "animal",
    "cow": "animal",
    "backpack": "package",
    "handbag": "package",
    "suitcase": "package",
}

TAG_PRIORITY = {"person": 5, "vehicle": 4, "animal": 3, "package": 2, "motion": 1}

_yolo_model = None
_yolo_failed = False


@dataclass
class Detection:
    tag: str
    confidence: float
    backend: str
    labels: list[str]


def detector_backend() -> str:
    if _load_yolo() is not None:
        return "yolov8n"
    try:
        import cv2  # noqa: F401

        return "opencv"
    except Exception:  # noqa: BLE001
        return "pillow"


def _load_yolo():
    global _yolo_model, _yolo_failed
    if _yolo_failed:
        return None
    if _yolo_model is not None:
        return _yolo_model
    try:
        from ultralytics import YOLO  # type: ignore

        _yolo_model = YOLO("yolov8n.pt")
        return _yolo_model
    except Exception:  # noqa: BLE001
        _yolo_failed = True
        return None


def _open_image(image_bytes: bytes) -> Image.Image:
    return Image.open(io.BytesIO(image_bytes)).convert("RGB")


def _motion_score(current: Image.Image, previous: Image.Image | None) -> float:
    if previous is None:
        return 0.35
    a = current.resize((160, 90)).convert("L")
    b = previous.resize((160, 90)).convert("L")
    diff = ImageChops.difference(a, b)
    stat = ImageStat.Stat(diff)
    return min(1.0, (stat.mean[0] / 48.0))


def _opencv_motion(current: Image.Image, previous: Image.Image | None) -> float:
    try:
        import cv2
        import numpy as np
    except Exception:  # noqa: BLE001
        return _motion_score(current, previous)
    cur = cv2.cvtColor(np.array(current.resize((160, 90))), cv2.COLOR_RGB2GRAY)
    if previous is None:
        return 0.35
    prev = cv2.cvtColor(np.array(previous.resize((160, 90))), cv2.COLOR_RGB2GRAY)
    delta = cv2.absdiff(cur, prev)
    _, thresh = cv2.threshold(delta, 22, 255, cv2.THRESH_BINARY)
    ratio = float(np.count_nonzero(thresh)) / float(thresh.size)
    return min(1.0, ratio * 6.0)


def _yolo_detect(image: Image.Image) -> Detection | None:
    model = _load_yolo()
    if model is None:
        return None
    try:
        results = model.predict(image, verbose=False, imgsz=320)
    except Exception:  # noqa: BLE001
        return None
    best_tag = "motion"
    best_conf = 0.0
    labels: list[str] = []
    for result in results:
        names = result.names
        if result.boxes is None:
            continue
        for box in result.boxes:
            cls_id = int(box.cls[0])
            conf = float(box.conf[0])
            label = str(names.get(cls_id, cls_id))
            labels.append(label)
            tag = COCO_TO_TAG.get(label)
            if tag and (TAG_PRIORITY[tag] > TAG_PRIORITY[best_tag] or (tag == best_tag and conf > best_conf)):
                best_tag = tag
                best_conf = conf
    if best_tag == "motion":
        return Detection(tag="motion", confidence=max(best_conf, 0.4), backend="yolov8n", labels=labels)
    return Detection(tag=best_tag, confidence=best_conf, backend="yolov8n", labels=labels)


def detect_objects(
    image_bytes: bytes,
    previous_bytes: bytes | None = None,
    hint: dict[str, Any] | None = None,
) -> Detection:
    image = _open_image(image_bytes)
    previous = _open_image(previous_bytes) if previous_bytes else None

    yolo = _yolo_detect(image)
    if yolo and yolo.tag != "motion" and yolo.confidence >= 0.35:
        return yolo

    motion = _opencv_motion(image, previous)
    backend = detector_backend()

    if hint and hint.get("tag") in TAG_PRIORITY:
        tag = str(hint["tag"])
        conf = 0.72 if tag != "motion" else max(0.45, motion)
        return Detection(tag=tag, confidence=round(conf, 3), backend=f"{backend}+scene", labels=list(hint.get("objects") or []))

    if yolo:
        return yolo

    tag = "motion"
    conf = max(0.4, min(0.9, motion if motion > 0 else 0.42))
    return Detection(tag=tag, confidence=round(conf, 3), backend=backend, labels=[])
