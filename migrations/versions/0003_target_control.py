"""Retire the production veto while preserving the predecessor's denials."""

from datetime import UTC, datetime
from uuid import uuid4

from alembic import op
from sqlalchemy import text

revision = "0003_target_control"
down_revision = "0002_worker_replay"
branch_labels = None
depends_on = None


def upgrade() -> None:
    connection = op.get_bind()
    now = datetime.now(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")
    blocked = connection.execute(
        text(
            "SELECT production_mutations_blocked "
            "FROM production_mutation_control WHERE id=1"
        )
    ).scalar_one()

    if blocked:
        converted = connection.execute(
            text(
                "SELECT target_id, identity_generation "
                "FROM external_production_policies "
                "WHERE NOT mutations_suspended OR remote_navigation_enabled"
            )
        ).all()
        for target_id, identity_generation in converted:
            connection.execute(
                text(
                    "INSERT INTO mcp_security_events "
                    "(id,event_kind,actor,target_id,identity_generation,occurred_at) "
                    "VALUES (:id,'production_block_retirement_suspended','system',"
                    ":target,:generation,:now)"
                ),
                dict(
                    id=str(uuid4()),
                    target=target_id,
                    generation=identity_generation,
                    now=now,
                ),
            )

    # Advance every existing fence once, including targets at already-safe
    # values. Pre-cutover navigation receipts cannot replay under this revision.
    connection.execute(
        text(
            "UPDATE external_production_policies "
            "SET policy_revision=policy_revision+1, "
            "updated_at=:now, "
            "mutations_suspended=CASE WHEN :blocked THEN 1 "
            "ELSE mutations_suspended END, "
            "remote_navigation_enabled=CASE WHEN :blocked THEN 0 "
            "ELSE remote_navigation_enabled END, "
            "navigation_binding_digest=CASE WHEN :blocked THEN NULL "
            "ELSE navigation_binding_digest END"
        ),
        {"now": now, "blocked": bool(blocked)},
    )

    live = connection.execute(
        text(
            "SELECT id,state FROM production_operation_approvals "
            "WHERE state IN ('pending','approved')"
        )
    ).all()
    if live:
        connection.execute(
            text(
                "INSERT INTO production_approval_transition_events "
                "(id,approval_id,event_kind,from_state,to_state,terminal_reason,"
                "actor_kind,actor_reference,occurred_at) "
                "VALUES (:id,:approval,'cancelled',:prior,'cancelled',"
                "'mutation_policy_changed','system','target_control_migration',:now)"
            ),
            [
                dict(id=str(uuid4()), approval=approval, prior=prior, now=now)
                for approval, prior in live
            ],
        )
        connection.execute(
            text(
                "UPDATE production_operation_approvals "
                "SET state='cancelled',terminal_reason='mutation_policy_changed' "
                "WHERE state IN ('pending','approved')"
            )
        )


def downgrade() -> None:
    # An empty site has no converted policies or approvals to recover. Once
    # there is history, an exact predecessor backup is the reverse path.
    populated = (
        op.get_bind()
        .execute(
            text(
                "SELECT EXISTS (SELECT 1 FROM external_production_policies) "
                "OR EXISTS (SELECT 1 FROM production_operation_approvals)"
            )
        )
        .scalar_one()
    )
    if populated:
        raise RuntimeError(
            "restore the verified predecessor backup to reverse target control"
        )
