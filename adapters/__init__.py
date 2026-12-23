from adapters.arlo import ArloAdapter
from adapters.arlo_direct import ArloDirectAdapter
from adapters.base import CameraAdapter
from adapters.demo import DemoAdapter
from adapters.ring import RingAdapter
from adapters.rtsp import RtspAdapter

ADAPTERS: dict[str, type[CameraAdapter]] = {
    "demo": DemoAdapter,
    "arlo": ArloAdapter,
    "arlo_direct": ArloDirectAdapter,
    "ring": RingAdapter,
    "rtsp": RtspAdapter,
}

__all__ = ["ADAPTERS", "CameraAdapter", "DemoAdapter", "ArloAdapter", "RingAdapter", "RtspAdapter"]
