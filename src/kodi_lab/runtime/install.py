"""Durable installation of a wheel-owned binary-package runtime recipe."""

from __future__ import annotations

import fcntl
import json
import os
import re
import stat
import sys
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager, suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy.orm import Session, sessionmaker

from kodi_lab import __version__
from kodi_lab.application.runtime_eligibility import (
    RuntimeRevisionEligibilityPolicy,
    RuntimeSelectionPolicy,
)
from kodi_lab.config import Settings
from kodi_lab.domain import (
    RuntimeContainerArtifact,
    RuntimeDefinition,
    RuntimeExecutionProfile,
    RuntimeRecipeInstallationState,
    RuntimeRevision,
    RuntimeSupportTier,
    RuntimeValidationEvidence,
    RuntimeValidationResult,
)
from kodi_lab.managed import reviewed_image_file
from kodi_lab.managed.runtime import atomic
from kodi_lab.remote_lifecycle import validate as remote_validate
from kodi_lab.runtime.assembly import AssemblyResult, assemble_reviewed_image
from kodi_lab.runtime.attestation_integrity import (
    canonical_json,
    installed_package_digest,
    seal_attestation,
)
from kodi_lab.runtime.ostree_installation import (
    OstreeInstallationAssembly,
    ostree_attestation,
)
from kodi_lab.runtime.recipes import (
    NOVNC_PHASE1_DIGEST,
    REVIEWED_OSTREE_SOURCE_KIND,
    REVIEWED_SIGNED_DISTRO_SOURCE_KIND,
    FlathubOstreeProvider,
    MatrixCandidateRecipe,
    ReviewedRecipe,
    SignedDistroAptProvider,
    load_display_candidate_recipe,
    load_inactive_ostree_recipe,
    load_installation_recipe,
    load_novnc_phase1_recipe,
)
from kodi_lab.runtime.recipes import recipe_target_id as recipe_target_id
from kodi_lab.runtime.temporary_networks import (
    TemporaryNetworkError,
    preflight_temporary_networks,
    reclaim_terminal_orphans,
)
from kodi_lab.runtime.validation import ValidationResult, validate_reviewed_image
from kodi_lab.storage.engine import create_database_engine, create_session_factory
from kodi_lab.storage.inventory_snapshot import read_file
from kodi_lab.storage.models import RuntimeRecipeInstallationRow
from kodi_lab.storage.repositories import (
    RuntimeContainerArtifactRepository,
    RuntimeDefinitionRepository,
    RuntimeExecutionProfileRepository,
    RuntimeRecipeInstallationRepository,
    RuntimeRevisionRepository,
    RuntimeValidationEvidenceRepository,
)


class RecipeInstallationError(RuntimeError):
    """The reviewed installation cannot safely proceed or be committed."""


@dataclass(frozen=True, slots=True)
class InstallOutcome:
    operation_id: UUID
    runtime_revision_id: UUID
    image_id: str
    reused: bool


def _canonical_json(value: object, *, maximum: int) -> str:
    serialized = canonical_json(value)
    if len(serialized) > maximum:
        raise RecipeInstallationError("recipe evidence exceeded its bound")
    return serialized


def acquisition_attestation(
    reviewed: ReviewedRecipe, assembly: AssemblyResult | OstreeInstallationAssembly
) -> str:
    recipe = reviewed.recipe
    if isinstance(assembly, OstreeInstallationAssembly):
        return ostree_attestation(reviewed, assembly)
    if not isinstance(recipe.provider, SignedDistroAptProvider):
        raise RecipeInstallationError("provider/assembly mismatch")
    return _canonical_json(
        {
            "schema": "kodi-binary-recipe-acquisition-v1",
            "recipe_id": recipe.recipe_id,
            "recipe_revision": recipe.recipe_revision,
            "recipe_digest": reviewed.digest,
            "generation": recipe.generation,
            "kodi_version": recipe.kodi_version,
            "platform": recipe.platform,
            "base_image_reference": recipe.base_image_reference,
            "provider": recipe.provider.model_dump(),
            "critical_packages": [
                item.model_dump() for item in recipe.critical_packages
            ],
            "installed_packages": assembly.package_inventory,
            "installed_packages_digest": installed_package_digest(
                assembly.package_inventory
            ),
            "signed_metadata_digests": assembly.apt_metadata_digests,
            "image_id": assembly.image_id,
            "image_size": assembly.image_size,
            "assembly_elapsed_seconds": round(assembly.elapsed_seconds, 3),
            "build_log_digest": assembly.build_log_digest,
            "build_log_bytes": assembly.build_log_bytes,
            "apt_index_download": assembly.apt_index_download,
            "apt_package_download": assembly.apt_package_download,
            "kodi_lab_version": __version__,
            "validation_contract": recipe.validation_contract,
            "acquisition_result": "passed",
        },
        maximum=65536,
    )


def _validation_json(result: ValidationResult) -> str:
    return _canonical_json(result.report, maximum=8192)


def _create_operation(
    factory: sessionmaker[Session], reviewed: ReviewedRecipe, operation_id: UUID
) -> dict[str, str]:
    with factory.begin() as session:
        repo = RuntimeRecipeInstallationRepository(session)
        stale = repo.active(reviewed.recipe.generation)
        if stale is not None and stale.id == str(operation_id):
            if stale.recipe_digest != reviewed.digest or stale.state.value != "pending":
                raise RecipeInstallationError("accepted operation identity differs")
            return {"operation_id": str(operation_id)}
        if stale is not None:
            repo.fail(UUID(stale.id), code="interrupted", now=datetime.now(UTC))
        repo.create(
            operation_id=operation_id,
            recipe_id=reviewed.recipe.recipe_id,
            recipe_revision=reviewed.recipe.recipe_revision,
            recipe_digest=reviewed.digest,
            generation=reviewed.recipe.generation,
            now=datetime.now(UTC),
        )
    return {"operation_id": str(operation_id)}


def _advance(
    factory: sessionmaker[Session],
    operation_id: UUID,
    *,
    expected: RuntimeRecipeInstallationState,
    image_id: str | None = None,
    attestation_json: str | None = None,
) -> dict[str, str]:
    with factory.begin() as session:
        repository = RuntimeRecipeInstallationRepository(session)
        previous_installation = repository.get(operation_id)
        previous_time = (
            previous_installation.updated_at
            if previous_installation is not None
            else None
        )
        repository.advance(
            operation_id,
            expected=expected,
            image_id=image_id,
            attestation_json=attestation_json,
            now=datetime.now(UTC),
        )
        row = repository.get(operation_id)
        event = _phase_timing(row, previous_time)
    if event is not None:
        print(json.dumps(event, sort_keys=True, separators=(",", ":")), file=sys.stderr)
    return {"state": RuntimeRecipeInstallationRepository._NEXT[expected].value}


def _phase_timing(
    row: RuntimeRecipeInstallationRow | None, previous_time: str | None
) -> dict[str, object] | None:
    """Record committed RC1 transitions without changing attestations or schema."""
    if row is None or row.generation != "piers" or previous_time is None:
        return None
    seconds = (
        datetime.fromisoformat(row.updated_at) - datetime.fromisoformat(previous_time)
    ).total_seconds()
    return {
        "event": "runtime_installation_phase",
        "operation_id": row.id,
        "state": row.state.value,
        "at": row.updated_at,
        "previous_phase_seconds": round(max(0, seconds), 3),
    }


def _fail(
    factory: sessionmaker[Session], operation_id: UUID, *, code: str
) -> dict[str, str]:
    with factory.begin() as session:
        repository = RuntimeRecipeInstallationRepository(session)
        previous_installation = repository.get(operation_id)
        previous_time = (
            previous_installation.updated_at
            if previous_installation is not None
            else None
        )
        repository.fail(operation_id, code=code, now=datetime.now(UTC))
        event = _phase_timing(repository.get(operation_id), previous_time)
    if event is not None:
        print(json.dumps(event, sort_keys=True, separators=(",", ":")), file=sys.stderr)
    return {"state": "failed"}


def _installation_failure_code(error: BaseException) -> str:
    from kodi_lab.runtime.ostree import OstreeAcquisitionError

    current: BaseException | None = error
    for _ in range(5):
        if isinstance(current, TemporaryNetworkError):
            return current.code
        if isinstance(current, OstreeAcquisitionError) and str(current) in {
            "pinned_support_unavailable",
            "support_artifact_mismatch",
            "support_download_bound",
        }:
            return str(current)
        current = current.__cause__ if current is not None else None
    return (
        "validation_failed"
        if type(error).__name__ == "RecipeValidationError"
        else "installation_failed"
    )


def _terminal_operation(factory: sessionmaker[Session], operation_id: UUID) -> bool:
    with factory() as session:
        row = RuntimeRecipeInstallationRepository(session).get(operation_id)
        return row is not None and row.state in (
            RuntimeRecipeInstallationState.READY,
            RuntimeRecipeInstallationState.FAILED,
        )


def _record_early_failure(
    factory: sessionmaker[Session], reviewed: ReviewedRecipe, operation_id: UUID
) -> dict[str, str]:
    """Keep a broker-accepted attempt visible if startup fails before pending."""

    with factory.begin() as session:
        repo = RuntimeRecipeInstallationRepository(session)
        existing = repo.get(operation_id)
        now = datetime.now(UTC)
        if existing is None:
            repo.create_failed_before_start(
                operation_id=operation_id,
                recipe_id=reviewed.recipe.recipe_id,
                recipe_revision=reviewed.recipe.recipe_revision,
                recipe_digest=reviewed.digest,
                generation=reviewed.recipe.generation,
                code="installation_failed",
                now=now,
            )
        elif existing.state not in (
            RuntimeRecipeInstallationState.READY,
            RuntimeRecipeInstallationState.FAILED,
        ):
            repo.fail(operation_id, code="installation_failed", now=now)
    return {"state": "failed"}


@contextmanager
def _record_worker_start_failure(
    settings: Settings, reviewed: ReviewedRecipe, operation_id: UUID | None
) -> Iterator[None]:
    try:
        yield
    except Exception:
        if operation_id is not None:
            with suppress(Exception):
                _database_call(
                    settings,
                    lambda factory: _record_early_failure(
                        factory, reviewed, operation_id
                    ),
                )
        raise


def _ready_installation(
    factory: sessionmaker[Session],
    reviewed: ReviewedRecipe,
    *,
    data_root: Path | None = None,
) -> dict[str, str]:
    with factory() as session:
        row = RuntimeRecipeInstallationRepository(session).latest_ready(
            reviewed.recipe.generation
        )
        if (
            row is None
            or row.recipe_id != reviewed.recipe.recipe_id
            or row.recipe_revision != reviewed.recipe.recipe_revision
            or row.recipe_digest != reviewed.digest
            or row.runtime_revision_id is None
            or row.image_id is None
        ):
            return {}
        revision = RuntimeRevisionRepository(session).get(UUID(row.runtime_revision_id))
        definition = RuntimeDefinitionRepository(session).get(
            reviewed.recipe.definition_id
        )
        if (
            revision is None
            or definition is None
            or not RuntimeRevisionEligibilityPolicy(data_root=data_root)
            .evaluate_for_release(
                session,
                required_release=definition.kodi_release,
                definition=definition,
                revision=revision,
                policy=RuntimeSelectionPolicy(
                    novnc_phase1=reviewed.digest == NOVNC_PHASE1_DIGEST,
                    include_legacy=True,
                    include_prerelease=reviewed.recipe.generation == "piers",
                    preview_recipe_digest=reviewed.digest
                    if reviewed.recipe.generation == "piers"
                    else None,
                    validation_contract=reviewed.recipe.validation_contract,
                ),
            )
            .eligible
        ):
            return {}
        return {
            "operation_id": row.id,
            "runtime_revision_id": row.runtime_revision_id,
            "image_id": row.image_id,
        }


def _commit_ready(
    factory: sessionmaker[Session],
    reviewed: ReviewedRecipe,
    operation_id: UUID,
    assembly: AssemblyResult | OstreeInstallationAssembly,
    validation: ValidationResult,
    *,
    data_root: Path,
) -> dict[str, str]:
    recipe = reviewed.recipe
    attestation = acquisition_attestation(reviewed, assembly)
    validation_data = _validation_json(validation)
    if isinstance(recipe.provider, FlathubOstreeProvider):
        from kodi_lab.application.runtime_eligibility import (
            _reviewed_validation_matches,
        )

        if (
            not isinstance(assembly, OstreeInstallationAssembly)
            or assembly.assembly.operation_id != operation_id.hex
            or not _reviewed_validation_matches(
                validation.report, reviewed, assembly.image_id
            )
        ):
            raise RecipeInstallationError("Preview validation/operation differs")
    with factory.begin() as session:
        definitions = RuntimeDefinitionRepository(session)
        expected_definition = RuntimeDefinition(
            id=recipe.definition_id,
            slug=recipe.definition_slug,
            kodi_version=recipe.kodi_version,
            support_tier=(
                RuntimeSupportTier.PREVIEW
                if isinstance(recipe.provider, FlathubOstreeProvider)
                else RuntimeSupportTier.LEGACY
                if isinstance(recipe, MatrixCandidateRecipe)
                else RuntimeSupportTier.CURRENT
            ),
        )
        existing_definition = definitions.get(recipe.definition_id)
        if existing_definition is None:
            if definitions.get_by_slug(recipe.definition_slug) is not None:
                raise RecipeInstallationError(
                    "reviewed recipe definition slug conflicts"
                )
            definitions.create(expected_definition)
        elif existing_definition != expected_definition:
            raise RecipeInstallationError("reviewed recipe definition conflicts")
        revisions = RuntimeRevisionRepository(session)
        previous = revisions.list_for_definition(recipe.definition_id)
        revision_id = uuid4()
        revision = RuntimeRevision(
            id=revision_id,
            runtime_definition_id=recipe.definition_id,
            revision_number=max((item.revision_number for item in previous), default=0)
            + 1,
            source_kind=(
                REVIEWED_OSTREE_SOURCE_KIND
                if isinstance(recipe.provider, FlathubOstreeProvider)
                else REVIEWED_SIGNED_DISTRO_SOURCE_KIND
            ),
            source_reference=(
                "Flathub signed immutable Piers closure"
                if isinstance(recipe.provider, FlathubOstreeProvider)
                else (
                    f"{recipe.provider.distribution} "
                    f"{recipe.provider.suite} signed archive"
                )
            ),
            content_digest=assembly.image_id,
            manifest_reference=reviewed.reference,
            manifest_digest=reviewed.digest,
            built_at=validation.started_at,
            build_log_reference=(
                f"kodi-lab-db:runtime-recipe-installation/{operation_id}"
                f"#build-log-{assembly.build_log_digest}"
            ),
        )
        revisions.create(revision)
        RuntimeContainerArtifactRepository(session).create(
            RuntimeContainerArtifact(revision_id, assembly.image_id)
        )
        RuntimeExecutionProfileRepository(session).create(
            RuntimeExecutionProfile(
                runtime_revision_id=revision_id,
                **recipe.execution_profile.model_dump(),
            )
        )
        evidence = RuntimeValidationEvidence(
            id=uuid4(),
            runtime_revision_id=revision_id,
            contract_version=recipe.validation_contract,
            result=RuntimeValidationResult.PASSED,
            started_at=validation.started_at,
            completed_at=validation.completed_at,
            recorded_at=validation.completed_at,
            evidence_reference=(
                f"kodi-lab-db:runtime-recipe-installation/{operation_id}#validation"
            ),
            summary="Reviewed package image passed fixed two-cycle validation",
        )
        RuntimeValidationEvidenceRepository(session).create(evidence)
        bound_attestation = seal_attestation(
            attestation,
            validation_data,
            data_root=data_root,
            operation_id=operation_id,
            revision_id=revision_id,
            image_id=assembly.image_id,
            evidence=evidence,
        )
        repository = RuntimeRecipeInstallationRepository(session)
        previous_installation = repository.get(operation_id)
        previous_time = (
            previous_installation.updated_at
            if previous_installation is not None
            else None
        )
        repository.ready(
            operation_id,
            revision_id=revision_id,
            image_id=assembly.image_id,
            attestation_json=bound_attestation,
            validation_json=validation_data,
            now=datetime.now(UTC),
        )
        event = _phase_timing(repository.get(operation_id), previous_time)
        revisions.approve(revision_id, approved_at=datetime.now(UTC))
    if event is not None:
        print(json.dumps(event, sort_keys=True, separators=(",", ":")), file=sys.stderr)
    return {"runtime_revision_id": str(revision_id)}


def _database_call(
    settings: Settings, action: Callable[[sessionmaker[Session]], dict[str, str]]
) -> dict[str, str]:
    """Root Docker worker forks a state-owner child for each SQLite transaction."""

    def execute() -> dict[str, str]:
        remote_validate(
            settings.data_root,
            settings.database_url,
            require_head=True,
            require_marker=True,
        )
        engine = create_database_engine(settings.database_url)
        try:
            return action(create_session_factory(engine))
        finally:
            engine.dispose()

    if os.geteuid() != 0:
        return execute()
    owner = settings.data_root.lstat()
    if (
        not stat.S_ISDIR(owner.st_mode)
        or owner.st_uid == 0
        or owner.st_uid != owner.st_gid
        or stat.S_IMODE(owner.st_mode) != 0o700
    ):
        raise RecipeInstallationError("state root owner is unsafe for installation")
    read_fd, write_fd = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.close(read_fd)
        try:
            os.setgroups([])
            os.setgid(owner.st_gid)
            os.setuid(owner.st_uid)
            output = {"ok": True, "result": execute()}
        except Exception as error:
            output = {"ok": False, "error": type(error).__name__}
        payload = json.dumps(output, separators=(",", ":")).encode()
        os.write(write_fd, payload[:4096])
        os.close(write_fd)
        os._exit(0)
    os.close(write_fd)
    try:
        payload = os.read(read_fd, 4097)
    finally:
        os.close(read_fd)
    _, status = os.waitpid(pid, 0)
    if len(payload) > 4096 or not os.WIFEXITED(status) or os.WEXITSTATUS(status) != 0:
        raise RecipeInstallationError("state-owner transaction did not complete")
    try:
        result = json.loads(payload)
    except ValueError as error:
        raise RecipeInstallationError(
            "state-owner transaction response is invalid"
        ) from error
    if not isinstance(result, dict) or result.get("ok") is not True:
        raise RecipeInstallationError(
            "state-owner transaction failed ("
            + str(result.get("error", "unknown"))
            + ")"
        )
    value = result.get("result")
    if not isinstance(value, dict) or any(
        not isinstance(key, str) or not isinstance(item, str)
        for key, item in value.items()
    ):
        raise RecipeInstallationError("state-owner transaction result is invalid")
    return value


@contextmanager
def _runtime_lock(runtime_root: Path, name: str, flags: int) -> Iterator[None]:
    root = runtime_root.lstat()
    if not stat.S_ISDIR(root.st_mode) or stat.S_IMODE(root.st_mode) not in (
        0o700,
        0o750,
    ):
        raise RecipeInstallationError("runtime lock directory is unsafe")
    path = runtime_root / name
    descriptor = os.open(
        path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600
    )
    try:
        item = os.fstat(descriptor)
        if (
            not stat.S_ISREG(item.st_mode)
            or item.st_uid != os.geteuid()
            or item.st_nlink != 1
            or stat.S_IMODE(item.st_mode) != 0o600
        ):
            raise RecipeInstallationError("runtime installation lock is unsafe")
        try:
            fcntl.flock(descriptor, flags)
        except BlockingIOError as error:
            raise RecipeInstallationError(
                "another runtime installation is active"
            ) from error
        yield
    finally:
        os.close(descriptor)


def _installation_lock(runtime_root: Path) -> AbstractContextManager[None]:
    return _runtime_lock(
        runtime_root, "recipe-install.lock", fcntl.LOCK_EX | fcntl.LOCK_NB
    )


def _maintenance_gate(
    runtime_root: Path, *, maintenance: bool
) -> AbstractContextManager[None]:
    # Installers can wait for a maintenance pass already in progress. Maintenance
    # never queues behind installers, which still contend on the acquisition lock.
    flags = fcntl.LOCK_EX | fcntl.LOCK_NB if maintenance else fcntl.LOCK_SH
    return _runtime_lock(runtime_root, "recipe-install-maintenance.lock", flags)


def _exact_existing_image(reviewed: ReviewedRecipe, image_id: str) -> bool:
    import docker  # type: ignore[import-untyped]

    client = docker.from_env(timeout=15)
    try:
        inspected = client.api.inspect_image(image_id)
        config = inspected.get("Config")
        labels = config.get("Labels") if isinstance(config, dict) else None
        return (
            inspected.get("Id") == image_id
            and inspected.get("Os") == "linux"
            and inspected.get("Architecture") == "amd64"
            and isinstance(labels, dict)
            and labels.get("io.kodi-lab.recipe-digest")
            == (
                load_inactive_ostree_recipe(reviewed.recipe.kodi_version).digest
                if reviewed.recipe.generation == "piers"
                else reviewed.digest
            )
        )
    except Exception:
        return False
    finally:
        client.close()


def _publish_managed_image(
    runtime_root: Path, reviewed: ReviewedRecipe, image_id: str
) -> None:
    """Pass only a current approved recipe's validated, immutable ID."""
    generation = reviewed.recipe.generation
    if reviewed.digest != load_installation_recipe(generation).digest:
        return
    if re.fullmatch(r"sha256:[0-9a-f]{64}", image_id) is None:
        raise RecipeInstallationError("validated managed image identity is invalid")
    atomic(
        runtime_root / reviewed_image_file(generation), image_id.encode(), mode=0o644
    )


def restore_reviewed_runtime_selector(
    generation: str, *, settings: Settings, operation_id: UUID, image_id: str
) -> None:
    """Restore one missing static selector from verified installed state."""
    reviewed = load_installation_recipe(generation)
    if not isinstance(reviewed.recipe.provider, SignedDistroAptProvider):
        raise RecipeInstallationError("selector recovery requires a standard runtime")
    if re.fullmatch(r"sha256:[0-9a-f]{64}", image_id) is None:
        raise RecipeInstallationError("selector recovery requires an exact image ID")
    with (
        _maintenance_gate(settings.runtime_root, maintenance=False),
        _installation_lock(settings.runtime_root),
    ):
        prior = _database_call(
            settings,
            lambda factory: _ready_installation(
                factory, reviewed, data_root=settings.data_root
            ),
        )
        if (
            prior.get("operation_id") != str(operation_id)
            or prior.get("image_id") != image_id
        ):
            raise RecipeInstallationError(
                "the current eligible installation does not match "
                "the supplied operation and image"
            )
        if not _exact_existing_image(reviewed, image_id):
            raise RecipeInstallationError(
                "the exact reviewed image is missing, mismatched or "
                "unavailable on this Engine"
            )
        path = settings.runtime_root / reviewed_image_file(generation)
        try:
            current = read_file(path, len(image_id))
        except FileNotFoundError:
            _publish_managed_image(settings.runtime_root, reviewed, image_id)
            return
        except (OSError, ValueError) as error:
            raise RecipeInstallationError(
                "existing runtime selector is unsafe"
            ) from error
        if current != image_id.encode():
            raise RecipeInstallationError(
                "existing runtime selector names a different image"
            )


def install_reviewed_runtime(
    generation: str,
    *,
    settings: Settings,
    report: Callable[[str], None] = print,
    operation_id: UUID | None = None,
    novnc_phase1: bool = False,
    display_candidate: bool = False,
) -> InstallOutcome:
    """Install or ensure one reviewed generation through exact local evidence."""

    if novnc_phase1 and display_candidate:
        raise RecipeInstallationError("display recipe selectors conflict")
    if novnc_phase1 and generation != "omega":
        raise RecipeInstallationError("Phase 1 is limited to Omega")
    reviewed = (
        load_novnc_phase1_recipe()
        if novnc_phase1
        else load_display_candidate_recipe(generation)
        if display_candidate
        else load_installation_recipe(generation)
    )
    preview_ack = None
    if isinstance(reviewed.recipe.provider, FlathubOstreeProvider):
        from kodi_lab.runtime.preview import recorded_acknowledgement

        if operation_id is None:
            raise RecipeInstallationError("Preview requires broker admission")
        preview_operation = operation_id
        result = _database_call(
            settings,
            lambda factory: {
                "ack": recorded_acknowledgement(
                    factory, preview_operation
                ).model_dump_json()
            },
        )
        from kodi_lab.runtime.preview import PreviewAcknowledgement

        preview_ack = PreviewAcknowledgement.model_validate_json(result["ack"])
        from kodi_lab.runtime.preview import reviewed_preview_recipe

        admitted = reviewed_preview_recipe(preview_ack)
        if display_candidate and admitted.digest != reviewed.digest:
            raise RecipeInstallationError("Preview display candidate consent differs")
        # The fixed broker command consumes its exact operation-owned consent.
        # Fresh installs select RC2 r4; recorded operations retain their exact consent.
        reviewed = admitted
    with (
        _record_worker_start_failure(settings, reviewed, operation_id),
        _maintenance_gate(settings.runtime_root, maintenance=False),
        _installation_lock(settings.runtime_root),
    ):
        import docker

        prior = _database_call(
            settings,
            lambda factory: _ready_installation(
                factory, reviewed, data_root=settings.data_root
            ),
        )
        if (
            prior
            and generation != "piers"
            and _exact_existing_image(reviewed, prior["image_id"])
        ):
            revision_id = UUID(prior["runtime_revision_id"])
            _publish_managed_image(settings.runtime_root, reviewed, prior["image_id"])
            return InstallOutcome(
                UUID(prior["operation_id"]), revision_id, prior["image_id"], True
            )
        operation_id = operation_id or uuid4()
        built_preview_image: str | None = None
        _database_call(
            settings,
            lambda factory: _create_operation(factory, reviewed, operation_id),
        )
        try:
            _database_call(
                settings,
                lambda factory: _advance(
                    factory,
                    operation_id,
                    expected=RuntimeRecipeInstallationState.PENDING,
                ),
            )
            preflight_client = docker.from_env(timeout=30)
            try:

                def terminal(prior_id: UUID) -> bool:
                    result = _database_call(
                        settings,
                        lambda factory: {
                            "terminal": (
                                "true"
                                if _terminal_operation(factory, prior_id)
                                else "false"
                            )
                        },
                    )
                    return result["terminal"] == "true"

                if generation != "piers":
                    reclaim_terminal_orphans(preflight_client, terminal=terminal)
                preflight_temporary_networks(preflight_client, settings)
            finally:
                preflight_client.close()
            report("acquiring")

            def on_base_ready() -> None:
                _database_call(
                    settings,
                    lambda factory: _advance(
                        factory,
                        operation_id,
                        expected=RuntimeRecipeInstallationState.ACQUIRING,
                    ),
                )
                report("assembling")

            assembly: AssemblyResult | OstreeInstallationAssembly
            if isinstance(reviewed.recipe.provider, FlathubOstreeProvider):
                from kodi_lab.runtime.ostree_worker import assemble_in_worker

                built, acquired = assemble_in_worker(
                    operation_id,
                    settings,
                    on_base_ready,
                    **(
                        {"support_revision": reviewed.recipe.recipe_revision}
                        if reviewed.recipe.recipe_revision in (3, 4)
                        else {}
                    ),
                )
                assert preview_ack is not None
                assembly = OstreeInstallationAssembly(built, acquired, preview_ack)
                built_preview_image = built.image_id
            else:
                assembly = assemble_reviewed_image(
                    reviewed,
                    operation_id=operation_id,
                    on_base_ready=on_base_ready,
                    settings=settings,
                )
            attestation = acquisition_attestation(reviewed, assembly)
            _database_call(
                settings,
                lambda factory: _advance(
                    factory,
                    operation_id,
                    expected=RuntimeRecipeInstallationState.ASSEMBLING,
                    image_id=assembly.image_id,
                    attestation_json=attestation,
                ),
            )
            report("validating")
            if isinstance(reviewed.recipe.provider, FlathubOstreeProvider):
                from kodi_lab.runtime.ostree_validation import validate_ostree_image

                validation = validate_ostree_image(
                    reviewed,
                    image_id=assembly.image_id,
                    operation_id=operation_id,
                    settings=settings,
                )
            else:
                validation = validate_reviewed_image(
                    reviewed,
                    image_id=assembly.image_id,
                    operation_id=operation_id,
                    settings=settings,
                )
            committed = _database_call(
                settings,
                lambda factory: _commit_ready(
                    factory,
                    reviewed,
                    operation_id,
                    assembly,
                    validation,
                    data_root=settings.data_root,
                ),
            )
        except BaseException as error:
            cleanup_error = None
            if built_preview_image is not None:
                cleanup_client = docker.from_env(timeout=30)
                try:
                    attrs = cleanup_client.api.inspect_image(built_preview_image)
                    labels = attrs.get("Config", {}).get("Labels", {})
                    if labels.get("io.kodi-lab.operation-id") != operation_id.hex:
                        raise RecipeInstallationError("failed image ownership differs")
                    cleanup_client.images.remove(built_preview_image, force=False)
                except Exception as exc:
                    cleanup_error = exc
                finally:
                    cleanup_client.close()
            code = (
                "installation_cleanup_failed"
                if cleanup_error
                else _installation_failure_code(error)
            )
            with suppress(Exception):
                _database_call(
                    settings,
                    lambda factory: _fail(factory, operation_id, code=code),
                )
            raise RecipeInstallationError(
                f"reviewed {generation} installation failed ({code})"
            ) from error
        revision_id = UUID(committed["runtime_revision_id"])
        _publish_managed_image(settings.runtime_root, reviewed, assembly.image_id)
        report("ready")
        return InstallOutcome(operation_id, revision_id, assembly.image_id, False)
