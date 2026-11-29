"""Fixed entry point for an isolated encoder with one mounted output file."""

import signal
import subprocess
import sys

from .x11_recording import MAX_HD_SECONDS, MAX_SECONDS, SETTINGS

OUTPUT = "/recording.mp4"


def encode(rate: str, seconds: int, byte_limit: str, display: str = "640x360") -> None:
    _, rates = SETTINGS[display]
    hd = display == "1280x720"
    if int(rate) not in rates or not 1 <= seconds <= (
        MAX_HD_SECONDS if hd else MAX_SECONDS
    ):
        raise ValueError("unsupported recording settings")
    # The container also exits if an interrupted broker never closes stdin.
    signal.signal(signal.SIGALRM, lambda *_: sys.exit(1))
    signal.alarm(seconds + 15)
    subprocess.run(
        [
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
        ],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    subprocess.run(
        [
            "/usr/bin/ffprobe",
            "-v",
            "error",
            "-f",
            "mov",
            "-show_entries",
            "stream=codec_type,codec_name,width,height,avg_frame_rate:format=duration",
            "-of",
            "json",
            OUTPUT,
        ],
        check=True,
        timeout=3,
    )


if __name__ == "__main__":
    encode(
        sys.argv[1],
        int(sys.argv[2]),
        sys.argv[3],
        sys.argv[4] if len(sys.argv) == 5 else "640x360",
    )
