"""Bounded validation of the raster and video formats used for owner review."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from io import BytesIO
from struct import unpack_from
from typing import BinaryIO, Literal

PNG_LIMIT = 8 * 1024**2
VIDEO_LIMIT = 64 * 1024**2
MAX_DURATION = 1800
Kind = Literal["screenshot", "video"]


class InvalidReviewMedia(ValueError):
    """The bytes are outside the supported review formats."""


@dataclass(frozen=True)
class MediaDetails:
    width: int
    height: int
    seconds: float | None = None


def _require(condition: bool) -> None:
    if not condition:
        raise InvalidReviewMedia


def _validate_png(payload: bytes) -> MediaDetails:
    from PIL import Image

    # Keep the exact bytes. Pillow accepts common PNG filter/chunk layouts
    # produced by Toolkit and FFmpeg as well as the managed native encoder.
    _require(
        payload.startswith(b"\x89PNG\r\n\x1a\n")
        and payload.endswith(b"\x00\x00\x00\x00IEND\xaeB\x60\x82")
    )
    offset = 8
    for _ in range(1024):
        _require(len(payload) - offset >= 12)
        length, chunk = unpack_from(">I4s", payload, offset)
        offset += length + 12
        _require(offset <= len(payload))
        if chunk == b"IEND":
            _require(length == 0 and offset == len(payload))
            break
    else:
        raise InvalidReviewMedia
    try:
        with Image.open(BytesIO(payload), formats=["PNG"]) as image:
            width, height = image.size
            _require(
                0 < width <= 4096
                and 0 < height <= 2160
                and getattr(image, "n_frames", 1) == 1
            )
            image.verify()
        with Image.open(BytesIO(payload), formats=["PNG"]) as image:
            image.load()
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as error:
        raise InvalidReviewMedia from error
    return MediaDetails(width, height)


@dataclass(frozen=True)
class Box:
    name: bytes
    content: int
    end: int


def _boxes(stream: BinaryIO, start: int, end: int) -> list[Box]:
    boxes: list[Box] = []
    while start < end:
        _require(len(boxes) < 128 and end - start >= 8)
        stream.seek(start)
        length, name = unpack_from(">I4s", stream.read(8))
        header = 8
        if length == 1:
            _require(end - start >= 16)
            length = unpack_from(">Q", stream.read(8))[0]
            header = 16
        _require(header <= length <= end - start)
        boxes.append(Box(name, start + header, start + length))
        start += length
    return boxes


def _one(boxes: Iterable[Box], name: bytes) -> Box:
    selected = [box for box in boxes if box.name == name]
    _require(len(selected) == 1)
    return selected[0]


def _child(stream: BinaryIO, parent: Box, name: bytes, skip: int = 0) -> Box:
    _require(parent.content + skip <= parent.end)
    return _one(_boxes(stream, parent.content + skip, parent.end), name)


def _read(stream: BinaryIO, box: Box, size: int, offset: int = 0) -> bytes:
    _require(box.content + offset + size <= box.end)
    stream.seek(box.content + offset)
    return stream.read(size)


def _timebase(stream: BinaryIO, box: Box) -> tuple[int, int]:
    version = _read(stream, box, 1)
    if version == b"\0":
        scale, duration = unpack_from(">II", _read(stream, box, 8, 12))
    elif version == b"\x01":
        scale, duration = unpack_from(">IQ", _read(stream, box, 12, 20))
    else:
        raise InvalidReviewMedia
    _require(scale > 0 and 0 < duration <= scale * MAX_DURATION)
    return scale, duration


def _sample_sizes(stream: BinaryIO, table: Box) -> tuple[int, ...]:
    flags, fixed, count = map(int, unpack_from(">III", _read(stream, table, 12)))
    _require(flags == 0 and 0 < count <= 108000)
    if fixed:
        _require(fixed >= 5 and table.end == table.content + 12)
        return (fixed,) * count
    _require(table.end - table.content == 12 + 4 * count)
    values = unpack_from(f">{count}I", _read(stream, table, 4 * count, 12))
    _require(all(value >= 5 for value in values))
    return tuple(int(value) for value in values)


def _sample_layout(
    stream: BinaryIO, table: Box, chunks: int
) -> list[tuple[int, int, int]]:
    flags, count = unpack_from(">II", _read(stream, table, 8))
    _require(
        flags == 0
        and 0 < count <= chunks
        and table.end - table.content == 8 + 12 * count
    )
    raw = _read(stream, table, count * 12, 8)
    entries = [unpack_from(">III", raw, offset) for offset in range(0, len(raw), 12)]
    _require(entries[0][0] == 1)
    prior = 0
    for first, samples, descriptor in entries:
        _require(prior < first <= chunks and samples > 0 and descriptor == 1)
        prior = first
    return entries


def _verify_timing(stream: BinaryIO, table: Box, samples: int, duration: int) -> int:
    flags, count = unpack_from(">II", _read(stream, table, 8))
    _require(flags == 0 and 0 < count <= samples)
    _require(table.end - table.content == 8 + 8 * count)
    timing = _read(stream, table, 8 * count, 8)
    recorded = total = longest = 0
    for offset in range(0, len(timing), 8):
        sample_count, delta = unpack_from(">II", timing, offset)
        _require(sample_count > 0 and delta > 0)
        recorded += sample_count
        total += sample_count * delta
        longest = max(longest, delta)
    _require(recorded == samples and total == duration)
    return longest


def _verify_sample_bytes(stream: BinaryIO, offset: int, end: int, budget: int) -> int:
    # The supported AVC writers use four-byte NAL lengths. Check the exact
    # stored sample extent and that it holds at least one coded video slice.
    slice_found = False
    while offset < end:
        budget -= 1
        _require(budget >= 0 and end - offset >= 5)
        stream.seek(offset)
        length, header = unpack_from(">IB", stream.read(5))
        kind = header & 31
        _require(1 <= length <= end - offset - 4 and header < 128 and 1 <= kind <= 23)
        slice_found |= kind <= 5
        offset += 4 + length
    _require(slice_found)
    return budget


def _verify_chunks(
    stream: BinaryIO,
    offsets: list[int],
    layout: list[tuple[int, int, int]],
    lengths: tuple[int, ...],
    media_data: Box,
) -> None:
    sample = 0
    section = 0
    previous_end = media_data.content
    budget = 500000
    for chunk, offset in enumerate(offsets, start=1):
        if section + 1 < len(layout) and chunk == layout[section + 1][0]:
            section += 1
        count = layout[section][1]
        _require(offset >= previous_end and sample + count <= len(lengths))
        for length in lengths[sample : sample + count]:
            _require(offset + length <= media_data.end)
            budget = _verify_sample_bytes(stream, offset, offset + length, budget)
            offset += length
        previous_end = offset
        sample += count
    _require(sample == len(lengths))


def _validate_video(stream: BinaryIO, start: int, count: int) -> MediaDetails:
    roots = _boxes(stream, start, start + count)
    _require(bool(roots) and roots[0].name == b"ftyp")
    _require(all(box.name in {b"ftyp", b"moov", b"mdat", b"free"} for box in roots))
    file_type = _one(roots, b"ftyp")
    _require(_read(stream, file_type, 4) in {b"isom", b"iso2", b"mp41", b"mp42"})
    movie = _one(roots, b"moov")
    _require(movie.end - movie.content <= 2 * 1024**2)
    media_data = _one(roots, b"mdat")
    _require(media_data.end > media_data.content)
    movie_scale, movie_duration = _timebase(stream, _child(stream, movie, b"mvhd"))
    seconds = movie_duration / movie_scale
    track = _child(stream, movie, b"trak")
    media = _child(stream, track, b"mdia")
    _require(_read(stream, _child(stream, media, b"hdlr"), 4, 8) == b"vide")
    track_scale, track_duration = _timebase(stream, _child(stream, media, b"mdhd"))
    info = _child(stream, media, b"minf")
    references = _child(stream, _child(stream, info, b"dinf"), b"dref")
    _require(_read(stream, references, 8) == b"\0\0\0\0\0\0\0\x01")
    local_entries = _boxes(stream, references.content + 8, references.end)
    _require(len(local_entries) == 1 and local_entries[0].name == b"url ")
    reference = local_entries[0]
    _require(reference.end == reference.content + 4)
    _require(_read(stream, reference, 4) == b"\0\0\0\x01")
    samples = _child(stream, info, b"stbl")
    description = _child(stream, samples, b"stsd")
    _require(_read(stream, description, 8) == b"\0\0\0\0\0\0\0\x01")
    entries = _boxes(stream, description.content + 8, description.end)
    _require(len(entries) == 1 and entries[0].name == b"avc1")
    sample = entries[0]
    _require(_read(stream, sample, 2, 6) == b"\0\x01")
    width, height = unpack_from(">HH", _read(stream, sample, 4, 24))
    _require(0 < width <= 1920 and 0 < height <= 1080)
    avc = _child(stream, sample, b"avcC", 78)
    avc_prefix = _read(stream, avc, 7)
    _require(avc_prefix[0] == 1 and avc_prefix[4] & 3 == 3 and avc_prefix[5] & 31 > 0)
    offsets = [
        box
        for box in _boxes(stream, samples.content, samples.end)
        if box.name in {b"stco", b"co64"}
    ]
    _require(len(offsets) == 1)
    offset = offsets[0]
    size = 4 if offset.name == b"stco" else 8
    chunks = unpack_from(">I", _read(stream, offset, 4, 4))[0]
    _require(0 < chunks <= 108000 and offset.end - offset.content == 8 + chunks * size)
    contents = _read(stream, offset, chunks * size, 8)
    positions = [
        start + int.from_bytes(contents[position : position + size])
        for position in range(0, len(contents), size)
    ]
    layout = _sample_layout(stream, _child(stream, samples, b"stsc"), chunks)
    lengths = _sample_sizes(stream, _child(stream, samples, b"stsz"))
    longest = _verify_timing(
        stream, _child(stream, samples, b"stts"), len(lengths), track_duration
    )
    # Allow one frame and one movie tick of edit-list or timebase rounding.
    _require(
        abs(seconds - track_duration / track_scale)
        <= longest / track_scale + 1 / movie_scale
    )
    _verify_chunks(stream, positions, layout, lengths, media_data)
    return MediaDetails(width, height, seconds)


def validate(stream: BinaryIO, start: int, length: int, kind: Kind) -> MediaDetails:
    if kind == "screenshot":
        _require(0 < length <= PNG_LIMIT)
        stream.seek(start)
        return _validate_png(stream.read(length))
    _require(0 < length <= VIDEO_LIMIT)
    return _validate_video(stream, start, length)
