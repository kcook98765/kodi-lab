"""Operator approvals for external repository tests in disposable managed Kodi."""

from __future__ import annotations

import argparse
import ipaddress
import json
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

from kodi_lab.repository.policy import DEVELOPMENT_REPOSITORY_ID
from kodi_lab.repository.stable import REPOSITORY_ID

from .packages import ADDON_ID, HEX, MAX_ZIP, Package, read_zip, sha
from .protocol import Refusal
from .runtime import REPO, Runtime, atomic

CATEGORY = "xbmc.addon.repository"
CATALOG_LIMIT = 512 * 1024
INSTALLER_LIMIT = 128 * 1024
OMEGA_ADDON_API = (21, 0, 0)
APPROVALS = "external-repository-approvals"
LEGACY = "public-approval.json"
RESERVED = {REPO, REPOSITORY_ID, DEVELOPMENT_REPOSITORY_ID, "repository.xbmc.org"}
HOSTNAME = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
URL_PATH = re.compile(r"/[a-zA-Z0-9._~/-]*")
API_VERSION = re.compile(r"[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}")
PASSIVE_ASSET = re.compile(
    r"(?i)(?:(?:resources/)?[a-z0-9][a-z0-9_.-]*\.(?:png|jpe?g|webp)"
    r"|(?:resources/)?(?:licen[sc]e|copying|notice|readme|changelog|icon-license)"
    r"(?:\.(?:txt|md))?)"
)


def repository_id(value: str) -> str:
    if (
        not ADDON_ID.fullmatch(value)
        or not value.startswith("repository.")
        or value == "repository."
        or value in RESERVED
    ):
        raise Refusal("public_repository_identity")
    return value


def endpoint_host(url: str) -> str:
    try:
        parts = urlsplit(url)
        hostname = parts.netloc
    except ValueError as error:
        raise Refusal("public_repository_origin") from error
    if (
        not url.startswith("https://" + hostname + "/")
        or parts.scheme != "https"
        or len(hostname) > 253
        or "." not in hostname
        or not all(HOSTNAME.fullmatch(label) for label in hostname.split("."))
        or hostname.rsplit(".", 1)[-1].isdigit()
        or not URL_PATH.fullmatch(parts.path)
        or any(segment in {".", ".."} for segment in parts.path.split("/"))
        or any(char.isspace() or ord(char) < 32 or char in "?#" for char in url)
    ):
        raise Refusal("public_repository_origin")
    return hostname


def route_address(value: str) -> str:
    try:
        address = ipaddress.IPv4Address(value)
    except ipaddress.AddressValueError as error:
        raise Refusal("public_repository_address") from error
    if not address.is_global or address.is_multicast or address.is_reserved:
        raise Refusal("public_repository_address")
    return str(address)


def api_version(value: str) -> tuple[int, ...]:
    if not API_VERSION.fullmatch(value):
        raise Refusal("public_repository_manifest")
    return tuple(int(part) for part in value.split("."))


def prerequisite_compatible(requirement: ET.Element, installed: Package) -> bool:
    """Prove the two Kodi dependency bounds for the exact installed manifest."""

    def at_least(value: str, bound: str) -> bool:
        if value == bound:
            return True
        return (
            API_VERSION.fullmatch(value) is not None
            and API_VERSION.fullmatch(bound) is not None
            and api_version(value) >= api_version(bound)
        )

    requested = requirement.get("version") or "0.0.0"
    minimum = requirement.get("minversion") or requested
    compatible = installed.node.find("backwards-compatibility")
    abi = (compatible.get("abi") if compatible is not None else None) or "0.0.0"
    return at_least(installed.version, minimum) and at_least(requested, abi)


def directory_hosts(directory: ET.Element) -> set[str]:
    endpoints = {child.tag: child for child in directory}
    roles = {"info", "checksum", "datadir", "hashes"}
    if (
        directory.tag != "dir"
        or directory.attrib.keys() - {"minversion", "maxversion"}
        or not roles <= endpoints.keys() <= roles | {"artdir"}
        or len(endpoints) != len(directory)
        or any(len(child) for child in directory)
        or endpoints["checksum"].attrib != {"verify": "sha256"}
        or any(child.attrib for child in directory if child.tag != "checksum")
        or endpoints["hashes"].text != "sha256"
        or not (endpoints["datadir"].text or "").endswith("/")
        or (endpoints["info"].text or "").endswith(".gz")
    ):
        raise Refusal("public_repository_origin")
    return {
        endpoint_host(child.text or "") for child in directory if child.tag != "hashes"
    }


def passive_repository(data: bytes) -> tuple[Package, str]:
    package = read_zip(data, repository=True)
    repository_id(package.id)
    node = package.node
    repo = node.find(f"extension[@point='{CATEGORY}']")
    if (
        package.category != CATEGORY
        or repo is None
        or repo.attrib != {"point": CATEGORY}
        or not 1 <= len(repo) <= 12
        or [item.get("point") for item in node.findall("extension")]
        != [CATEGORY, "xbmc.addon.metadata"]
        or any(item.tag not in {"requires", "extension"} for item in node)
        or len(node.findall("requires")) > 1
        or any(
            item.tag != "import"
            or item.get("addon") != "xbmc.addon"
            or item.attrib.keys() != {"addon", "version"}
            or len(item)
            or api_version(item.get("version", "")) > OMEGA_ADDON_API
            for item in node.findall("requires/*")
        )
        or len(node.findall("requires/import")) > 1
        or any(
            name != "addon.xml" and not PASSIVE_ASSET.fullmatch(name)
            for name in package.members
        )
        or any(ord(char) < 32 for char in node.attrib["name"])
    ):
        raise Refusal("public_repository_manifest")

    hosts: set[str] = set()
    active = 0
    for directory in repo:
        hosts.update(directory_hosts(directory))
        minimum = api_version(directory.get("minversion", "0.0.0"))
        maximum = api_version(directory.get("maxversion", "9999.0.0"))
        if minimum > maximum:
            raise Refusal("public_repository_manifest")
        active += minimum <= OMEGA_ADDON_API <= maximum
    if active != 1 or len(hosts) != 1:
        raise Refusal("public_repository_origin")
    return package, hosts.pop()


@dataclass(frozen=True)
class Approval:
    repository: Package
    target: Package
    checksum: str
    host: str
    address: str
    catalog_ids: frozenset[str]

    def info(self) -> dict[str, str]:
        return {
            "repository": self.repository.id,
            "repository_name": self.repository.node.attrib["name"],
            "repository_version": self.repository.version,
            "repository_digest": self.repository.digest,
            "origin": "https://" + self.host,
            "address": self.address,
            "addon": self.target.id,
            "version": self.target.version,
            "digest": self.target.digest,
            "checksum": self.checksum,
        }

    def identity(self) -> str:
        return sha(json.dumps(self.info(), sort_keys=True).encode())


def check_inputs(
    installer: bytes, addon: bytes, index: bytes, address: str
) -> Approval:
    repo, host = passive_repository(installer)
    target = read_zip(addon)
    if (
        len(index) > CATALOG_LIMIT
        or b"\0" in index
        or b"<!DOCTYPE" in index.upper()
        or b"<!ENTITY" in index.upper()
    ):
        raise Refusal("public_catalog_invalid")
    try:
        catalog = ET.fromstring(index.decode("utf-8-sig"))
    except (ET.ParseError, UnicodeError) as error:
        raise Refusal("public_catalog_invalid") from error
    entries = [
        child
        for child in catalog
        if (child.get("id"), child.get("version")) == (target.id, target.version)
    ]
    if (
        catalog.tag != "addons"
        or any(child.tag != "addon" for child in catalog)
        or len(entries) != 1
        or entries[0].find("extension[@point='xbmc.addon.metadata']/path") is not None
        or ET.canonicalize(ET.tostring(entries[0]), strip_text=True)
        != ET.canonicalize(ET.tostring(target.node), strip_text=True)
        or target.category
        not in {"xbmc.python.script", "xbmc.python.pluginsource", "xbmc.gui.skin"}
    ):
        raise Refusal("public_catalog_package_mismatch")
    return Approval(
        repo,
        target,
        sha(index),
        host,
        route_address(address),
        frozenset(child.get("id", "") for child in catalog),
    )


def approval_records(root: Path) -> list[dict[str, str]]:
    return [
        read_record(path, path.stem)
        for path in sorted((root / APPROVALS).glob("*.json"))
    ]


def read_record(path: Path, repository: str) -> dict[str, str]:
    if path.is_symlink() or path.stat().st_size > 4096:
        raise Refusal("public_approval_mismatch")
    try:
        record = json.loads(path.read_bytes())
    except (ValueError, RecursionError) as error:
        raise Refusal("public_approval_mismatch") from error
    if (
        not isinstance(record, dict)
        or any(not isinstance(value, str) for value in record.values())
        or record.get("repository") != repository_id(repository)
    ):
        raise Refusal("public_approval_mismatch")
    return record


def approval(root: Path, repository: str) -> Approval | None:
    config = root / APPROVALS / (repository_id(repository) + ".json")
    try:
        record = read_record(config, repository)
    except FileNotFoundError:
        return None
    try:
        result = check_inputs(
            stored(root, record["repository_digest"]),
            stored(root, record["digest"]),
            stored(root, record["checksum"]),
            record["address"],
        )
    except KeyError as error:
        raise Refusal("public_approval_mismatch") from error
    if result.info() != record:
        raise Refusal("public_approval_mismatch")
    return result


def stored(root: Path, digest: str) -> bytes:
    if not HEX.fullmatch(digest):
        raise Refusal("public_approval_mismatch")
    path = root / "public-approved" / digest
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_ZIP:
        raise Refusal("public_approval_mismatch")
    data = path.read_bytes()
    if sha(data) != digest:
        raise Refusal("public_approval_mismatch")
    return data


def save(root: Path, selected: Approval, content: list[bytes]) -> None:
    directory = root / "public-approved"
    directory.mkdir(mode=0o700, exist_ok=True)
    for item in content:
        atomic(directory / sha(item), item)
    approvals = root / APPROVALS
    approvals.mkdir(mode=0o700, exist_ok=True)
    atomic(
        approvals / (selected.repository.id + ".json"),
        json.dumps(selected.info()).encode(),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    command = parser.add_subparsers(dest="action", required=True)
    add = command.add_parser("approve")
    add.add_argument("installer", type=Path)
    add.add_argument("target", type=Path)
    add.add_argument("catalog", type=Path)
    add.add_argument(
        "--address", required=True, help="Operator-reviewed HTTPS IPv4 address"
    )
    inspect = command.add_parser("inspect")
    inspect.add_argument("repository", nargs="?")
    revoke = command.add_parser("revoke")
    revoke.add_argument("repository")
    args = parser.parse_args()
    runtime = Runtime(Path("/var/lib/kodi-lab-managed"))
    root = runtime.root
    try:
        with runtime.exclusive():
            if args.action == "inspect":
                if args.repository:
                    selected = approval(root, args.repository)
                    result: object = selected.info() if selected else None
                else:
                    result = {
                        "approvals": approval_records(root),
                        "legacy_approval_requires_reapproval": (root / LEGACY).exists(),
                    }
            else:
                if runtime.public.session.exists():
                    raise Refusal("stop_public_test_first")
                if args.action == "revoke":
                    (
                        root / APPROVALS / (repository_id(args.repository) + ".json")
                    ).unlink(missing_ok=True)
                    result = None
                else:
                    data = []
                    for path, limit in (
                        (args.installer, INSTALLER_LIMIT),
                        (args.target, MAX_ZIP),
                        (args.catalog, CATALOG_LIMIT),
                    ):
                        if path.is_symlink() or not path.is_file():
                            raise Refusal("public_approval_input")
                        with path.open("rb") as stream:
                            data.append(stream.read(limit + 1))
                        if len(data[-1]) > limit:
                            raise Refusal("public_approval_input")
                    installer, target, catalog = data
                    selected = check_inputs(installer, target, catalog, args.address)
                    save(root, selected, data)
                    result = selected.info()
            print(json.dumps(result))
    except (OSError, Refusal) as error:
        parser.exit(1, f"External repository approval refused: {error}\n")
