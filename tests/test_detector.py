from adapters.demo_render import render_jpeg
from ai.detector import detect_objects, detector_backend


def test_detector_backend_available() -> None:
    assert detector_backend() in {"yolov8n", "opencv", "pillow"}


def test_demo_person_hint_tags_person() -> None:
    jpeg, hint = render_jpeg(
        scene="farm_gate",
        camera_name="Farm Gate — Arlo Pro 6",
        model="VMC4070",
        scenario="person",
        width=640,
        height=360,
    )
    detection = detect_objects(jpeg, hint=hint)
    assert detection.tag == "person"
    assert detection.confidence > 0.3


def test_motion_fallback_without_hint() -> None:
    first, _ = render_jpeg(scene="driveway", camera_name="Driveway", model="RTSP", scenario="motion", t=1.0)
    second, _ = render_jpeg(scene="driveway", camera_name="Driveway", model="RTSP", scenario="vehicle", t=2.0)
    detection = detect_objects(second, first)
    assert detection.tag in {"person", "vehicle", "animal", "package", "motion"}
