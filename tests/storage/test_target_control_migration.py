"""Qualification of the exact predecessor policy, migration and replay fence."""

from datetime import timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from sqlalchemy import select, text

from kodi_lab.application.production_navigation import (
    ProductionNavigationPreferenceService,
    current_native_control_acknowledgement,
)
from kodi_lab.application.production_transient_approvals import (
    ProductionApprovalRequiredResult,
)
from kodi_lab.host_bootstrap import HostBootstrapError
from kodi_lab.kodi.remote import BrowserRemoteAction
from kodi_lab.mcp.authorization import McpAuthorizationError
from kodi_lab.remote_lifecycle import require_drained_target_control_backup
from kodi_lab.storage.models import (
    ExternalProductionPolicyRow,
    ProductionApprovalTransitionEventRow,
    ProductionMutationControlRow,
)
from tests.application.test_production_navigation_opt_in import _tools
from tests.application.test_production_transient_approvals import _request, _service
from tests.migration_support import migration_setup
from tests.migration_support import migration_templates as migration_templates


@pytest.mark.parametrize("blocked", [False, True])
def test_cutover_preserves_exact_denials_and_blocks_legacy_replay(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, blocked: bool
) -> None:
    config, database_url = migration_setup(
        monkeypatch, tmp_path, start_revision="0002_worker_replay"
    )
    env, _scope, clock, remote, _proof, approvals = _service(
        tmp_path, database_url=database_url, navigation_enabled=True
    )
    preferences = ProductionNavigationPreferenceService(env.factory)
    original = preferences.read(env.target_id)
    tools = _tools(env, remote, transient=approvals)
    request_id = uuid4()
    tools.remote_action(
        env.principal,
        target_id=env.target_id,
        request_id=request_id,
        action=BrowserRemoteAction.HOME,
    )

    completed = _request(approvals, env, uuid4())
    assert isinstance(completed, ProductionApprovalRequiredResult)
    approvals.approve(completed.approval_id, action=BrowserRemoteAction.PLAY_PAUSE)
    _request(approvals, env, completed.request_id)
    clock.advance(timedelta(seconds=31))
    approved = _request(approvals, env, uuid4())
    assert isinstance(approved, ProductionApprovalRequiredResult)
    approvals.approve(approved.approval_id, action=BrowserRemoteAction.PLAY_PAUSE)
    clock.advance(timedelta(seconds=31))
    pending = _request(approvals, env, uuid4())
    assert isinstance(pending, ProductionApprovalRequiredResult)

    with env.factory.begin() as session:
        legacy = session.get(ProductionMutationControlRow, 1)
        policy = session.get(ExternalProductionPolicyRow, str(env.target_id))
        assert legacy is not None and policy is not None
        if not blocked:
            legacy.production_mutations_blocked = False
            legacy.policy_epoch += 1
        legacy_epoch = legacy.policy_epoch
        prior_binding = policy.navigation_binding_digest
        assert (
            current_native_control_acknowledgement(session, env.target_id) is not None
        )
        grant_count = session.scalar(
            text("SELECT count(*) FROM mcp_client_target_grants")
        )

    database = tmp_path / "data/database/kodi-lab.db"
    with pytest.raises(HostBootstrapError, match="approval-drained predecessor"):
        require_drained_target_control_backup(database)
    command.upgrade(config, "head")
    require_drained_target_control_backup(database)
    # Reopen state through fresh sessions after migration and repeat the upgrade.
    command.upgrade(config, "head")
    now = preferences.read(env.target_id)
    assert now.revision == original.revision + 1 and now.enabled is not blocked
    assert now.blocked_reason == (
        "production_target_mutations_suspended" if blocked else None
    )
    for item in (pending, approved):
        actual = approvals.get(item.approval_id)
        assert (
            actual.state == "cancelled"
            and actual.terminal_reason == "mutation_policy_changed"
        )
    assert approvals.get(completed.approval_id).state == "consumed"
    with env.factory() as session:
        legacy = session.get(ProductionMutationControlRow, 1)
        policy = session.get(ExternalProductionPolicyRow, str(env.target_id))
        assert legacy is not None and policy is not None
        assert (legacy.production_mutations_blocked, legacy.policy_epoch) == (
            blocked,
            legacy_epoch,
        )
        assert current_native_control_acknowledgement(session, env.target_id) is None
        assert policy.mutations_suspended is blocked
        assert policy.navigation_binding_digest == (None if blocked else prior_binding)
        assert grant_count == session.scalar(
            text("SELECT count(*) FROM mcp_client_target_grants")
        )
        cancelled = session.scalars(
            select(ProductionApprovalTransitionEventRow).where(
                ProductionApprovalTransitionEventRow.actor_reference
                == "target_control_migration"
            )
        ).all()
        assert {event.from_state for event in cancelled} == {"pending", "approved"}
        assert {event.approval_id for event in cancelled} == {
            str(pending.approval_id),
            str(approved.approval_id),
        }

    with pytest.raises(
        McpAuthorizationError,
        match="production_target_mutations_suspended"
        if blocked
        else "production_authority_changed",
    ):
        tools.remote_action(
            env.principal,
            target_id=env.target_id,
            request_id=request_id,
            action=BrowserRemoteAction.HOME,
        )
    assert remote.sends == 2
    with pytest.raises(RuntimeError, match="verified predecessor backup"):
        command.downgrade(config, "0002_worker_replay")
    assert preferences.read(env.target_id) == now
