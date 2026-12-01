"""Broker-only credential storage and managed native settings policy."""

from __future__ import annotations

import hmac
import json
import os
import re
import stat
from datetime import UTC, datetime
from hashlib import file_digest, sha256
from pathlib import Path
from typing import cast
from uuid import uuid4
from xml.etree import ElementTree as ET

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .packages import workspace_files
from .protocol import Document, Refusal
from .runtime import atomic, sync_dir

DESTINATION = ("script.skin.info.service", "omdb_api_key")
TMDB_DESTINATION = (DESTINATION[0], "tmdb_api_key")
DESTINATIONS = {DESTINATION: "OMDb", TMDB_DESTINATION: "TMDb"}
KNOWN_SECRETS = {
    DESTINATION[0]: frozenset(
        {DESTINATION[1], "tmdb_api_key", "fanarttv_api_key", "mdblist_api_key"}
    ),
    "plugin.video.themoviedb.helper": frozenset(
        {"omdb_apikey", "fanarttv_clientkey", "mdblist_apikey"}
    ),
}
SECRET_WORD = re.compile(
    r"password|passwd|secret|token|credential|api[_.-]?key|client[_.-]?key", re.I
)
QUERY_SECRET = re.compile(
    r"([?&](?:api[_.-]?key|client[_.-]?key|access[_.-]?token)=)[^&\s\"'<>]+", re.I
)
ALIAS = re.compile(r"[a-z][a-z0-9-]{0,47}")
SERVICE = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._()/-]{0,63}")
DOCUMENT_LIMIT = 512 * 1024
AAD = b"kodi-lab-managed-credential-vault\x00v1"
ADMIN_OPERATIONS = {
    "vault_view": (),
    "vault_add": ("alias", "service", "secret"),
    "vault_replace": ("alias", "secret"),
    "vault_delete": ("alias",),
    "vault_revoke": ("grant",),
    "vault_revoke_all": (),
    "vault_review": (
        "alias",
        "generation",
        "setting",
        "client",
        "credential",
        "authority",
        "mode",
    ),
    "vault_grant": (
        "alias",
        "generation",
        "setting",
        "client",
        "credential",
        "authority",
        "mode",
        "review",
    ),
    "vault_clear_native": ("generation", "setting"),
}
ADMIN_DESTINATION_OPERATIONS = frozenset(
    {"vault_review", "vault_grant", "vault_clear_native"}
)
AGENT_OPERATIONS = frozenset({"managed_credential_list", "managed_credential_apply"})


def sensitive_setting(addon: str, key: str) -> bool:
    return key.lower() in KNOWN_SECRETS.get(addon.lower(), ()) or bool(
        SECRET_WORD.search(key)
    )


def private_file(path: Path, limit: int) -> bytes:
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as handle:
        st = os.fstat(handle.fileno())
        if (
            not stat.S_ISREG(st.st_mode)
            or stat.S_IMODE(st.st_mode) != 0o600
            or st.st_uid != os.geteuid()
            or st.st_nlink != 1
            or st.st_size > limit
        ):
            raise Refusal("credential_storage_unavailable")
        return handle.read(limit + 1)


def private_directory(path: Path) -> None:
    path.mkdir(mode=0o700, exist_ok=True)
    st = path.lstat()
    if (
        not stat.S_ISDIR(st.st_mode)
        or stat.S_IMODE(st.st_mode) != 0o700
        or st.st_uid != os.geteuid()
    ):
        raise Refusal("credential_storage_unavailable")


class Vault:
    """All operations are serialized by the existing managed controller lock."""

    def __init__(self, root: Path) -> None:
        self.data = root / "credential-vault" / "vault.aead"
        self.key = root / "credential-vault-key" / "key"

    def load(self) -> Document:
        try:
            return self._load()
        except (OSError, ValueError, TypeError, InvalidTag, RecursionError):
            raise Refusal("credential_storage_unavailable") from None

    def _load(self) -> Document:
        private_directory(self.data.parent)
        private_directory(self.key.parent)
        try:
            encoded = private_file(self.data, DOCUMENT_LIMIT)
        except FileNotFoundError:
            try:
                private_file(self.key, 32)
            except FileNotFoundError:
                return {"entries": {}, "grants": {}, "reviews": {}, "audit": []}
            raise Refusal("credential_storage_unavailable") from None
        key = private_file(self.key, 32)
        if len(key) != 32 or len(encoded) < 29:
            raise ValueError
        document = json.loads(AESGCM(key).decrypt(encoded[:12], encoded[12:], AAD))
        if (
            not isinstance(document, dict)
            or set(document) != {"entries", "grants", "reviews", "audit"}
            or not isinstance(document["entries"], dict)
            or not isinstance(document["grants"], dict)
            or not isinstance(document["reviews"], dict)
            or not isinstance(document["audit"], list)
        ):
            raise ValueError
        return cast(Document, document)

    def save(self, document: Document) -> None:
        try:
            try:
                key = private_file(self.key, 32)
            except FileNotFoundError:
                # Load has already rejected loss of a key for existing data.
                key = AESGCM.generate_key(bit_length=256)
                atomic(self.key, key)
                sync_dir(self.key.parent.parent)
            if len(key) != 32:
                raise ValueError
            nonce = os.urandom(12)
            encoded = nonce + AESGCM(key).encrypt(
                nonce, json.dumps(document, separators=(",", ":")).encode(), AAD
            )
            if len(encoded) > DOCUMENT_LIMIT:
                raise Refusal("credential_vault_capacity")
            atomic(self.data, encoded)
            sync_dir(self.data.parent.parent)
        except (OSError, ValueError, TypeError):
            raise Refusal("credential_storage_unavailable") from None

    def entry(self, document: Document, alias: str) -> Document:
        if not ALIAS.fullmatch(alias):
            raise Refusal("credential_alias_invalid")
        entry = document["entries"].get(alias)
        if entry is None:
            raise Refusal("credential_missing")
        return cast(Document, entry)

    def edit(self, document: Document, name: str, args: dict[str, str]) -> Document:
        alias = args.get("alias", "")
        if name == "vault_add":
            if not ALIAS.fullmatch(alias) or not SERVICE.fullmatch(args["service"]):
                raise Refusal("credential_metadata_invalid")
            if alias in document["entries"]:
                raise Refusal("credential_alias_exists")
            if len(document["entries"]) >= 64:
                raise Refusal("credential_vault_capacity")
            document["entries"][alias] = {
                "service": args["service"],
                "created": timestamp(),
            }
        else:
            self.entry(document, alias)
            document["grants"] = {
                key: grant
                for key, grant in document["grants"].items()
                if grant["alias"] != alias
            }
        if name == "vault_delete":
            del document["entries"][alias]
        else:
            secret = args["secret"]
            if not (
                1 <= len(secret) <= 256
                and secret.isascii()
                and all(33 <= ord(character) <= 126 for character in secret)
            ):
                raise Refusal("credential_value_invalid")
            document["entries"][alias].update(
                secret=secret, modified=timestamp(), revision=uuid4().hex
            )
        self.audit(document, "admin", name.removeprefix("vault_"), "complete", alias)
        return {"state": "complete"}

    def view(self, document: Document) -> Document:
        return {
            "entries": [
                {
                    "alias": alias,
                    "service": entry["service"],
                    "type": "API key",
                    "configured": True,
                    "created": entry["created"],
                    "modified": entry["modified"],
                }
                for alias, entry in sorted(document["entries"].items())
            ],
            "grants": list(document["grants"].values()),
            "audit": document["audit"],
        }

    def audit(
        self,
        document: Document,
        actor: str,
        operation: str,
        result: str,
        alias: str = "",
        destination: Document | None = None,
    ) -> None:
        event = {
            "time": timestamp(),
            "actor": actor,
            "operation": operation,
            "result": result,
            "alias": alias,
            "destination": {
                key: destination[key]
                for key in ("generation", "target", "addon", "setting")
                if destination is not None and key in destination
            },
        }
        document["audit"] = [event, *document["audit"][:127]]
        self.save(document)


def timestamp() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def code_fingerprint(profile: Path, addon: str, setting: str) -> str:
    addons = profile / "addons"
    schema = addons / addon / "resources/settings.xml"
    try:
        if addons.is_symlink() or not addons.is_dir():
            raise ValueError
        root = addons / addon
        files = workspace_files(root)
        if (
            "resources/settings.xml",
            schema,
        ) not in files or schema.stat().st_size > 262144:
            raise ValueError
        definitions = [
            entry
            for entry in ET.parse(schema).iter("setting")
            if entry.get("id") == setting
        ]
        if len(definitions) != 1 or definitions[0].get("type") not in {
            "string",
            "text",
        }:
            raise ValueError
        digest = sha256()
        size = 0
        for installed in sorted(addons.iterdir()):
            if installed.is_symlink() or not installed.is_dir():
                if installed.name == "packages" or installed.is_symlink():
                    raise ValueError
                continue
            if installed.name == "packages":
                continue
            for name, path in workspace_files(installed):
                if (
                    "__pycache__" in path.relative_to(installed).parts
                    and path.suffix == ".pyc"
                ):
                    continue
                size += path.stat().st_size
                if size > 256 * 1024 * 1024:
                    raise ValueError
                with path.open("rb") as stream:
                    checksum = file_digest(stream, "sha256").digest()
                digest.update(
                    installed.name.encode() + b"\0" + name.encode() + b"\0" + checksum
                )
        return digest.hexdigest()
    except (OSError, ValueError, ET.ParseError, Refusal):
        raise Refusal("credential_consumer_unavailable") from None


def native_setting(profile: Path, addon: str, key: str) -> str:
    path = profile / "userdata" / "addon_data" / addon / "settings.xml"
    relative = path.relative_to(profile)
    current = profile
    for name in relative.parts:
        current /= name
        if current.is_symlink():
            raise Refusal("credential_native_setting_unavailable")
    if not path.exists():
        return ""
    try:
        if not path.is_file() or path.stat().st_size > 1024 * 1024:
            raise ValueError
        return next(
            (
                node.get("value", node.text or "")
                for node in ET.parse(path).iter("setting")
                if node.get("id") == key
            ),
            "",
        )
    except (OSError, ValueError, ET.ParseError):
        raise Refusal("credential_native_setting_unavailable") from None


def protected_log(profile: Path, text: str) -> str:
    for addon, keys in KNOWN_SECRETS.items():
        if any(native_setting(profile, addon, key) for key in keys):
            return "Managed log withheld for a profile with a sensitive add-on setting."
    return QUERY_SECRET.sub(r"\1[redacted]", text)


def same_value(left: str, right: str) -> bool:
    return hmac.compare_digest(left.encode(), right.encode())
