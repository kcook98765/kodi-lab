"""Closed canonical Alembic templates; every case owns its database copy."""

from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Connection, text


def target_policy_rows(connection: Connection) -> dict[str, dict[str, Any]]:
    return {
        row["target_id"]: dict(row)
        for row in connection.execute(
            text("SELECT * FROM external_production_policies")
        ).mappings()
    }


def assert_suspended_policies_fenced(
    connection: Connection, before: dict[str, dict[str, Any]]
) -> None:
    """Compare every policy column for fixtures already suspended before cutover."""
    after = target_policy_rows(connection)
    assert before.keys() == after.keys()
    for target, original in before.items():
        observed = after[target]
        assert original["mutations_suspended"] == 1
        assert original["remote_navigation_enabled"] == 0
        assert original["navigation_binding_digest"] is None
        assert observed["updated_at"] > original["updated_at"]
        assert observed == {
            **original,
            "policy_revision": original["policy_revision"] + 1,
            "updated_at": observed["updated_at"],
        }
    assert dict(
        connection.execute(
            text(
                "SELECT target_id,maximum_policy_revision "
                "FROM external_production_policy_revision_guards"
            )
        )
        .tuples()
        .all()
    ) == {target: row["policy_revision"] + 1 for target, row in before.items()}


class MigrationTemplateStore:
    """Closed, hashed SQLite templates with exact revision verification."""

    def __init__(
        self, root: Path, templates: dict[str, Path], *, head_revision: str
    ) -> None:
        self.root = root
        self._templates = templates
        self._head_revision = head_revision
        self._digests = {
            revision: hashlib.sha256(path.read_bytes()).digest()
            for revision, path in templates.items()
        }

    def clone(self, revision: str, destination: Path) -> None:
        exact = self._head_revision if revision == "head" else revision
        source = self._templates[exact]
        if source.is_symlink() or any(
            Path(f"{source}{suffix}").exists()
            for suffix in ("-wal", "-shm", "-journal")
        ):
            raise RuntimeError("migration template must be closed without sidecars")
        data = source.read_bytes()
        if hashlib.sha256(data).digest() != self._digests[exact]:
            raise RuntimeError("migration template changed")
        with destination.open("xb") as output:
            output.write(data)
        with closing(sqlite3.connect(destination)) as connection:
            assert connection.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
            assert connection.execute(
                "SELECT version_num FROM alembic_version"
            ).fetchall() == [(exact,)]


_active_migration_templates: MigrationTemplateStore | None = None
_SESSION_TEMPLATES: pytest.StashKey[MigrationTemplateStore] = pytest.StashKey()


def migration_config(database: Path) -> Config:
    config = Config()
    config.set_main_option(
        "script_location", str(Path(__file__).parents[1] / "migrations")
    )
    config.set_main_option("sqlalchemy.url", f"sqlite:///{database}")
    return config


def assert_worker_replay_trigger_delta(
    before: dict[str, str], after: dict[str, str]
) -> None:
    """Verify the recorded replay trigger additions and every prior trigger."""
    fixture = Path(__file__).parent / "fixtures" / "worker-replay-schema.json"
    expected = {
        name: definition["sql_sha256"]
        for name, definition in json.loads(fixture.read_text())["objects"].items()
        if definition["type"] == "trigger"
    }
    assert before.keys().isdisjoint(expected)
    assert after.keys() == before.keys() | expected.keys()
    assert {name: after[name] for name in before} == before
    assert {
        name: hashlib.sha256(after[name].encode()).hexdigest() for name in expected
    } == expected


@pytest.fixture(scope="session", autouse=True)
def migration_templates(
    tmp_path_factory: pytest.TempPathFactory, request: pytest.FixtureRequest
) -> MigrationTemplateStore:
    """Build each current revision once, including the upgrade predecessor."""
    global _active_migration_templates
    cached = request.config.stash.get(_SESSION_TEMPLATES, None)
    if cached is not None:
        _active_migration_templates = cached
        return cached
    root = tmp_path_factory.mktemp("migration-template")
    root.mkdir(parents=True, exist_ok=True)
    database = root / "building.db"
    config = migration_config(database)
    scripts = ScriptDirectory.from_config(config)
    head = scripts.get_current_head()
    assert head is not None
    templates: dict[str, Path] = {}
    for revision in reversed(list(scripts.walk_revisions())):
        command.upgrade(config, revision.revision)
        with closing(sqlite3.connect(database)) as connection:
            assert connection.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
            assert connection.execute(
                "SELECT version_num FROM alembic_version"
            ).fetchall() == [(revision.revision,)]
        assert not any(
            Path(f"{database}{suffix}").exists()
            for suffix in ("-wal", "-shm", "-journal")
        )
        template = root / f"{revision.revision}.db"
        shutil.copyfile(database, template)
        template.chmod(0o400)
        templates[revision.revision] = template
    store = MigrationTemplateStore(root, templates, head_revision=head)
    request.config.stash[_SESSION_TEMPLATES] = store
    _active_migration_templates = store
    return store


def migration_setup(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    *,
    start_revision: str | None = "head",
) -> tuple[Config, str]:
    """Clone current schema, or request a truly empty database with None."""
    data_root = tmp_path / "data"
    database = data_root / "database" / "kodi-lab.db"
    database.parent.mkdir(parents=True)
    monkeypatch.setenv("KODI_LAB_DATA_ROOT", str(data_root))
    monkeypatch.delenv("KODI_LAB_RUNTIME_ROOT", raising=False)
    if start_revision is not None:
        assert _active_migration_templates is not None
        _active_migration_templates.clone(start_revision, database)
    return migration_config(database), f"sqlite:///{database}"
