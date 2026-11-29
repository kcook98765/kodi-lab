"""Fixed entry point for an isolated encoder with one mounted output file."""

import json
import signal
import subprocess
import sys
from typing import IO

from .x11_recording import (
    END_OF_CAPTURE,
    FRAME_HEADER,
    MAX_HD_SECONDS,
    MAX_SECONDS,
    SETTINGS,
)

OUTPUT = "/recording.mp4"


def fill_cadence(
    source: IO[bytes], output: IO[bytes], frame_bytes: int, limit: int
) -> dict[str, int]:
    """Forward each source frame once, filling skipped slots from adjacent frames."""
    previous = b""
    written = source_frames = 0
    while header := source.read(FRAME_HEADER.size):
        if len(header) != FRAME_HEADER.size:
            break
        (slot,) = FRAME_HEADER.unpack(header)
        if slot & END_OF_CAPTURE:
            total = slot ^ END_OF_CAPTURE
            if not previous or not written <= total <= limit or source.read(1):
                break
            for _ in range(written, total):
                output.write(previous)
            return {
                "source_frames": source_frames,
                "repeated_frames": total - source_frames,
                "dropped_frames": 0,
            }
        if not written <= slot < limit:
            break
        frame = source.read(frame_bytes)
        if len(frame) != frame_bytes:
            break
        for _ in range(written, slot):
            output.write(previous or frame)
        output.write(frame)
        previous, written = frame, slot + 1
        source_frames += 1
    raise ValueError("incomplete or invalid HD capture timeline")


def encode(rate: str, seconds: int, byte_limit: str, display: str = "640x360") -> None:
    (width, height), rates = SETTINGS[display]
    hd = display == "1280x720"
    if int(rate) not in rates or not 1 <= seconds <= (
        MAX_HD_SECONDS if hd else MAX_SECONDS
    ):
        raise ValueError("unsupported recording settings")
    # The container also exits if an interrupted broker never closes stdin.
    signal.signal(signal.SIGALRM, lambda *_: sys.exit(1))
    signal.alarm(seconds + 15)
    command = [
        "/usr/bin/ffmpeg",
        "-y",
        "-nostdin",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-pixel_format",
        "bgr0",
        "-video_size",
        display,
        "-framerate",
        rate,
        "-i",
        "pipe:0",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-threads",
        "1",
        "-filter_threads",
        "1",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        "21",
        "-maxrate",
        "720k" if hd else "240k",
        "-bufsize",
        "1440k" if hd else "480k",
        "-fs",
        byte_limit,
        "-movflags",
        "+faststart",
        "-f",
        "mp4",
        OUTPUT,
    ]
    timing = None
    if hd:
        with subprocess.Popen(command, stdin=subprocess.PIPE) as child:
            assert child.stdin is not None
            try:
                timing = fill_cadence(
                    sys.stdin.buffer,
                    child.stdin,
                    width * height * 4,
                    seconds * int(rate),
                )
                child.stdin.close()
                if child.wait():
                    raise ValueError("HD recording encode failed")
            except BaseException:
                child.kill()
                raise
    else:
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL)
    metadata = subprocess.check_output(
        [
            "/usr/bin/ffprobe",
            "-v",
            "error",
            "-f",
            "mov",
            "-show_entries",
            "stream=codec_type,codec_name,width,height,avg_frame_rate,nb_frames:format=duration",
            "-of",
            "json",
            OUTPUT,
        ],
        timeout=3,
    )
    report = json.loads(metadata)
    if timing is not None:
        frames = int(report["streams"][0]["nb_frames"])
        if frames != timing["source_frames"] + timing["repeated_frames"]:
            raise ValueError("HD encoder truncated the capture timeline")
        report["timing"] = timing
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    encode(
        sys.argv[1],
        int(sys.argv[2]),
        sys.argv[3],
        sys.argv[4] if len(sys.argv) == 5 else "640x360",
    )
