"""Fixed read-only display sampling program executed in a managed Kodi container.

Only the broker supplies this source and its arguments. Standard capture emits
packed BGR0. HD prefixes each frame with its monotonic cadence slot and ends
with the number of elapsed slots. Stdin is the broker's short lease.
"""

import ctypes as c
import os
import select
import signal
import sys
from struct import Struct
from time import monotonic_ns

WIDTH, HEIGHT = 640, 360
LEASE_SECONDS = 5
MAX_SECONDS = 1800
MAX_HD_SECONDS = 600
NANOSECONDS = 1_000_000_000
FRAME_HEADER = Struct("!I")
END_OF_CAPTURE = 1 << 31
SETTINGS = {
    "640x360": ((640, 360), frozenset({2, 5})),
    "1280x720": ((1280, 720), frozenset({5})),
}


class XImage(c.Structure):
    _fields_ = [
        ("width", c.c_int),
        ("height", c.c_int),
        ("xoffset", c.c_int),
        ("format", c.c_int),
        ("data", c.c_void_p),
        ("byte_order", c.c_int),
        ("bitmap_unit", c.c_int),
        ("bitmap_bit_order", c.c_int),
        ("bitmap_pad", c.c_int),
        ("depth", c.c_int),
        ("stride", c.c_int),
        ("bits_per_pixel", c.c_int),
        ("red", c.c_ulong),
        ("green", c.c_ulong),
        ("blue", c.c_ulong),
    ]


def capture(rate: int, seconds: int, geometry: str = "640x360") -> None:
    dimensions, rates = SETTINGS[geometry]
    limit = MAX_HD_SECONDS if geometry == "1280x720" else MAX_SECONDS
    if rate not in rates or not 1 <= seconds <= limit:
        raise ValueError("unsupported recording settings")
    signal.setitimer(signal.ITIMER_REAL, LEASE_SECONDS)
    x11 = c.CDLL("libX11.so.6")
    x11.XOpenDisplay.argtypes = [c.c_char_p]
    x11.XOpenDisplay.restype = c.c_void_p
    x11.XDefaultRootWindow.argtypes = [c.c_void_p]
    x11.XDefaultRootWindow.restype = c.c_ulong
    x11.XDefaultScreen.argtypes = [c.c_void_p]
    x11.XDisplayWidth.argtypes = [c.c_void_p, c.c_int]
    x11.XDisplayHeight.argtypes = [c.c_void_p, c.c_int]
    x11.XGetImage.argtypes = [
        c.c_void_p,
        c.c_ulong,
        c.c_int,
        c.c_int,
        c.c_uint,
        c.c_uint,
        c.c_ulong,
        c.c_int,
    ]
    x11.XGetImage.restype = c.POINTER(XImage)
    x11.XDestroyImage.argtypes = [c.POINTER(XImage)]
    x11.XCloseDisplay.argtypes = [c.c_void_p]
    display = x11.XOpenDisplay(b":99")
    if not display:
        raise RuntimeError("recording display unavailable")
    try:
        screen = x11.XDefaultScreen(display)
        if (
            x11.XDisplayWidth(display, screen),
            x11.XDisplayHeight(display, screen),
        ) != dimensions:
            raise RuntimeError("unsupported recording display size")
        root = x11.XDefaultRootWindow(display)
        pump(x11, display, root, rate, seconds, *dimensions)
    finally:
        x11.XCloseDisplay(display)


def pump(
    x11: c.CDLL,
    display: int,
    root: int,
    rate: int,
    seconds: int,
    width: int = WIDTH,
    height: int = HEIGHT,
) -> None:
    timestamped = (width, height) == SETTINGS["1280x720"][0]
    start = monotonic_ns()
    deadline = start + seconds * NANOSECONDS
    lease = start + LEASE_SECONDS * NANOSECONDS
    next_frame = start
    while (now := monotonic_ns()) < min(deadline, lease):
        readable, _, _ = select.select(
            [0], [], [], max(0, min(next_frame, deadline, lease) - now) / NANOSECONDS
        )
        if readable:
            if not os.read(0, 4096):
                break
            lease = monotonic_ns() + LEASE_SECONDS * NANOSECONDS
            signal.setitimer(signal.ITIMER_REAL, LEASE_SECONDS)
        now = monotonic_ns()
        if now < next_frame or now >= min(deadline, lease):
            continue
        slot = (now - start) * rate // NANOSECONDS
        image = x11.XGetImage(display, root, 0, 0, width, height, -1, 2)
        if not image:
            raise RuntimeError("recording frame unavailable")
        try:
            data = image.contents
            if (
                data.byte_order != 0
                or data.bits_per_pixel != 32
                or data.stride != 4 * width
                or (data.red, data.green, data.blue) != (0xFF0000, 0x00FF00, 0x0000FF)
                or (data.width, data.height) != (width, height)
                or not data.data
            ):
                raise RuntimeError("unsupported recording pixel format")
            if timestamped:
                sys.stdout.buffer.write(FRAME_HEADER.pack(slot))
            sys.stdout.buffer.write(c.string_at(data.data, data.stride * height))
            sys.stdout.buffer.flush()
        finally:
            x11.XDestroyImage(image)
        if timestamped:
            next_frame = start + ((slot + 1) * NANOSECONDS + rate - 1) // rate
        else:
            interval = NANOSECONDS // rate
            next_frame += interval
            if next_frame < now:
                next_frame = now + interval
    end = min(monotonic_ns(), deadline, lease)
    if timestamped and end < lease:
        frames = ((end - start) * rate + NANOSECONDS - 1) // NANOSECONDS
        sys.stdout.buffer.write(FRAME_HEADER.pack(END_OF_CAPTURE | frames))
        sys.stdout.buffer.flush()


if __name__ == "__main__":
    capture(
        int(sys.argv[1]),
        int(sys.argv[2]),
        sys.argv[3] if len(sys.argv) == 4 else "640x360",
    )
