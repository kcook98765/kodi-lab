"""Standalone stdlib probe for the HTTP-only managed repository helper."""

import hashlib
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from xml.etree import ElementTree as ET

INDEX_LIMIT = 8 * 1024**2


def probe(port: int = 8090, directory: Path = Path("/feed")) -> str:
    http = HTTPConnection("127.0.0.1", port, timeout=1)

    def read(method: str, path: str, limit: int) -> tuple[int, bytes]:
        try:
            http.request(method, path)
            with http.getresponse() as response:
                return response.status, response.read(limit + 1)
        finally:
            http.close()

    try:
        listener, _ = read("HEAD", "/", 0)
        if listener != 200:
            return "listener_failed"
        index_status, index = read("GET", "/addons.xml", INDEX_LIMIT)
        digest_status, digest = read("GET", "/addons.xml.sha256", 65)
    except (OSError, HTTPException):
        return "listener_failed"
    if index_status == digest_status == 404:
        try:
            if next(directory.iterdir(), None) is None:
                return "empty"
        except OSError:
            pass
    if (
        index_status != 200
        or digest_status != 200
        or len(index) > INDEX_LIMIT
        or len(digest) > 65
        or digest.strip() != hashlib.sha256(index).hexdigest().encode("ascii")
    ):
        return "invalid_catalog"
    try:
        # Kodi Lab's published indexes contain plain UTF-8 XML.
        xml = index.decode("utf-8")
        if "<!DOCTYPE" in xml:
            return "invalid_catalog"
        root = ET.fromstring(xml)
    except (UnicodeError, ET.ParseError, ValueError):
        return "invalid_catalog"
    if (
        root.tag != "addons"
        or not len(root)
        or any(
            entry.tag != "addon" or not entry.get("id") or not entry.get("version")
            for entry in root
        )
    ):
        return "invalid_catalog"
    return "published"


if __name__ == "__main__":
    status = probe()
    print(status)
    raise SystemExit(status == "listener_failed")
