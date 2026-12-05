# Architecture

This is a chronological implementation map. Its phase sections preserve their
historical tool counts, design decisions, and qualification checkpoints; they
are not a current feature or network-port inventory. For the **installed** MCP
toolset, discover tools with your authenticated client: enabled tools depend on
server version, role, and exact grants. The
[V1 specification](V1-SPEC.md#21-current-normative-v1-mcp-and-production-contract)
records an earlier scoped baseline, while later work adds capabilities.

See [current project responsibilities](DEVELOPMENT-SETUP.md#project-responsibilities)
for the Lab server contract and independent Kodi Agent Toolkit.

The original stable V1 runtime scope covered Matrix 19.4, Nexus 20.5, and
Omega 21.3, with disposable managed instances. Current Kodi also supports
explicitly retained per-version development profiles and a reviewed
development-only Piers 22 RC1 option. Only one managed instance may run at a
time. See the [Current Kodi workflow](MANAGED-V2-FRESH-INSTALL.md) and
[exact standard viewing recipes](STANDARD-NOVNC.md). Historical
four-runtime/private-archive sections below are not installation instructions.

Kodi Lab uses Python, FastAPI, server-rendered HTML with minimal JavaScript,
SQLite metadata, filesystem artifact storage, Docker Compose, and a restricted
container-management broker. Fresh Web installations use local HTTP;
private-LAN HTTP or HTTPS ingress is separately selected. See
[Web networking](WEB-NETWORKING.md) and
[repository networking](REPOSITORY-NETWORKING.md) for the distinct connections.
Web and Kodi containers do not receive unrestricted Docker-socket access.

The shared application/service layer supports Web, API, and MCP adapters.
MCP operates and develops against authorized targets; the Web UI administers
the lab. Managed and remote Kodi implementations share a Target abstraction.
The [Bridge contract](BRIDGE.md) describes optional Kodi-side capabilities;
[log inspection](KODI-LOGS.md) records its own bounds and trust requirements.

## Core domain and storage

The Phase 1 core slice keeps immutable typed domain records separate from
SQLAlchemy rows. A managed instance is the managed subtype of a Target and uses
the Target ID as its own stable identity. Target deletion cascades to its
managed-instance subtype row; repositories expose domain records and leave
transaction boundaries to callers.

SQLite connections created by the application engine helper enable foreign-key
enforcement explicitly. Alembic owns schema creation and version transitions.

### Runtime catalog

Runtime definitions provide stable UUID identity plus a unique operator-facing
slug and Kodi-version metadata. Each finalized runtime revision has its own UUID
and a positive per-definition revision number; revision number is the only
newest-revision ordering authority.

The historical private Linux amd64 distribution keeps four exact build manifests
and bounded validation reports as wheel resources. Each manifest records a
separate SHA-256-pinned Docker-save archive, the reviewed image ID and the
archive-derived local `docker load` image ID, platform, catalog UUID/revision,
tier, and execution profile. Explicit `kodi-lab-runtime bootstrap` verifies an
approved immutable local image ID and platform before atomically seeding exact
catalog rows. It stores the verified local ID in the existing
`RuntimeContainerArtifact` mapping, so broker provisioning continues to use an
exact ID for those private pins. The current V1 release instead distributes
three reviewed recipes and no Kodi image archives. See D-0371,
`CURATED-IMAGE-DISTRIBUTION.md`, and `LINUX-V1-RELEASE.md`.

Revision source, manifest, SHA-256 content identity, and build timestamp are
immutable after creation. Approval and Trusted Custom Build confirmation are
separate lifecycle metadata changed through explicit repository operations.
There are no normal definition/revision deletion APIs, and restrictive foreign
keys preserve revision history. Managed instances reference exactly one runtime
revision UUID and may change that selection without changing the revision.

Each revision's create-only `RuntimeExecutionProfile` is also the authority for
numeric runtime filesystem ownership. Required `runtime_uid` and `runtime_gid`
values describe the owner Kodi-managed profile and add-on files require inside
that exact curated environment. They are bounded POSIX IDs and are resolved from
trusted catalog state, never accepted from a browser, application request, or
broker request and never inferred at operation time from a container, image,
archive, Dockerfile, or host identity. The profile is a frozen domain value and
one-to-one immutable row, so ownership changes require a new revision/profile.
Execution profiles are not folded into the separately recorded build-manifest
digest; their complete typed values, now including ownership, are the catalog
identity compared and persisted by the profile repository.

The profile also owns one required closed Python bytecode policy. Historical
profiles use Interpreter default; suppression profiles require Kodi Lab to add
exact `PYTHONDONTWRITEBYTECODE=1` to the managed container before Kodi starts.
This reserved environment key is not a generic environment surface. Provisioning
loads it only from the pinned profile, composes it after image-owned values, and
rejects duplicate/conflicting keys. Profile policy has final precedence for the
reserved key: suppression yields exactly one value of `1`, while Interpreter
default requires absence. Fresh provisioning and runtime observation both prove
the profile-derived state, so an equivalent caller-created environment is not
accepted. Changing this execution behavior requires a new profile and monotonic
RuntimeRevision even when the immutable image is reused.

## Managed-instance application service

V1 managed instances are disposable. Provision creates a stopped broker-owned
container from the exact pinned revision; stop retains that provisioned
container and its writable layer; deprovision removes them while retaining the
managed record and durable application state. Reset returns the runtime to its
assigned deterministic fixture, while Snapshots and the confirmed deletion
policy provide bounded preservation. External/production Kodi targets are
separate long-lived installations under their own registration and bridge
policies. Persistent managed-container storage remains post-V1 unless a
concrete use case and separate lifecycle/recovery decision justify it.

`kodi_lab.application` is the transaction and policy boundary above the explicit
repositories. Each create or runtime-reassignment operation opens one database
transaction, resolves stable UUID identities, selects an exact or newest-approved
revision, applies approval and Trusted Custom Build policy, validates Kodi-version
compatibility, and commits only the completed managed-instance change.

Managed runtime status observes Broker, Kodi process and bounded readiness
outside SQLite transactions. It captures the per-instance
`runtime_state_revision` and exact RuntimeRevision pin first, then uses a short
repository-owned compare-and-set transaction to converge both the managed
instance's running/stopped field and its managed target's availability, health
and connection fields. Mutation reservation and finalization advance the same
ordering revision, so an observation spanning a mutation cannot persist.
Reservation makes the current projection conservative until verified final
state or a fresh trusted status observation replaces it. The revision is not a
container identity, lifecycle event, or runtime artifact pin. External targets
retain their separate status model.

Broker runtime dispatch whose completion cannot be proven remains a durable
reconciliation blocker after lease expiry. Repository replacement's exact
pre-application ambiguity reason preserves the true `application_started=0`
history at Stop. Read-only status may report current live evidence, but stable
snapshots cannot remove the blocker. Administrative recovery is deferred.

The service exposes typed application errors instead of SQLAlchemy failures.
Outer CLI, web, and MCP adapters may translate those errors later without
duplicating selection policy. The service has no Docker, Kodi, transport, or
runtime-installation dependency.

## Runtime-catalog administration service

`RuntimeCatalogAdministrationService` owns atomic registration of logical
definitions and complete finalized revisions, plus the approval and per-revision
Trusted Custom Build confirmation lifecycles. New revisions are unapproved and
unconfirmed; the service never mutates intrinsic revision data.

Lifecycle administration and runtime usability remain separate concerns. The
administration service records approval/trust state, while
`ManagedInstanceService` applies that state plus injected global Trusted Custom
Build policy when selecting a revision. Existing instance references remain
historically valid after approval or trust is revoked.

## Restricted broker boundary

Linux V1 deployment foundation: the broker is a separate Compose `lab`-profile
container built from the same installed wheel as Web. Only that container mounts
`/var/run/docker.sock`; Web has a read-only mount of a private broker-socket
volume and no Docker socket. Both containers use numeric `kodi-lab` UID/GID
10001, while the broker runs as UID 0 with only CHOWN, DAC_OVERRIDE, and FOWNER
capabilities. The socket remains `/run/kodi-lab/broker.sock`, owned by
`0:10001` with mode `0660` inside a `0:10001` mode `0750` directory. Linux
`SO_PEERCRED` still authorizes only UID 10001. Access is consequently the
intersection of possession of the private socket volume and the exact UID;
Docker administrators can mount that volume and impersonate the UID because
they already possess daemon-level authority. See D-0369 and
`BROKER-CONTAINER.md`. Remote-only Compose startup omits the broker.

This placement does not sandbox the broker from Docker. A compromise of the
broker retains daemon-level power; the boundary protects Web/API/MCP callers.
The broker shares the private state volume to resolve trusted SQLite state and
write fixed artifacts. Phase 3.5 assigns application rollback to the exact
Web-owned state set and treats root-owned managed snapshots as separate
installation-recovery artifacts. Rollback preserves snapshot ownership and a
clean-volume recovery requires both sets. See [managed state recovery](MANAGED-V2-FRESH-INSTALL.md#state-and-recovery).

Phase 2 introduces `kodi_lab.broker` as a separate privileged-infrastructure
boundary. Unprivileged application code uses a typed client over
`/run/kodi-lab/broker.sock`; it does not receive Docker-group membership or
direct Docker-socket access. The production broker runs as root and authorizes
only the kernel-reported Unix peer UID resolved from the dedicated `kodi-lab`
account. Filesystem permissions restrict access first, but exact-UID
`SO_PEERCRED` authorization is still mandatory. No token or secondary secret is
part of this local protocol.

The broker uses one bounded, length-prefixed JSON request and response per Unix
stream connection. A closed operation registry validates operation-specific
parameters before invoking an explicit handler. It exposes `ping`, `broker_info`,
`capabilities`, the empty-parameter `managed_container_inventory`, UUID-only
`provision_managed_container`, and explicit semantic `start_managed_container`
and `stop_managed_container`, plus stopped-only
`deprovision_managed_container` and fixed-purpose
`observe_managed_kodi_runtime`; all require the authorized peer. Existing-container
mutations retain strict ownership, immutable-identity, and runtime-state
preconditions. There is no shell, path, environment, raw Docker, generic
execution/reconciliation/create/remove/restart/exec, or other lifecycle
operation.

The client/broker boundary is independent of Phase 1's service policy. A narrow
infrastructure adapter performs fixed read-only Docker list/inspect calls for
inventory and fixed semantic provision/start/stop/deprovision operations. It selects
containers by the
exact `io.kodi-lab.managed=true` and canonical
`io.kodi-lab.instance-id=<UUID>` ownership contract, then emits a bounded
Docker-independent schema. Names, legacy labels, images, networks, and Compose
metadata never establish ownership. Raw inspect data does not cross the broker
boundary. Start and stop resolve through both labels, freshly revalidate the
selected object against the caller's observed immutable container ID/state, and
verify the desired state afterward; stop alone uses a fixed 10-second timeout.
Already-converged containers succeed without mutation, while a required mutation
requires expected state to match fresh observed state. Transitional/unknown
states are never mutated, and no Kodi readiness is inferred. Future lifecycle
adapters likewise remain behind semantic allowlisted handlers rather than being
imported into Phase 1 services. See
`BROKER-SECURITY.md` for the protocol, threat model, path-safety, audit, and
deployment contracts.

Provisioning adds a read-only trusted-state resolver inside the privileged
boundary. Given only managed-instance UUID, it reads the Target, ManagedInstance,
exact pinned RuntimeRevision/RuntimeDefinition, and separate immutable
RuntimeContainerArtifact mapping. The resolved Docker specification never comes
from the client. The adapter may then create only a disposable, stopped container
with deterministic name, fixed ownership/revision labels, exact image ID, and the
validated `kodi-lab-managed-v1` prerequisite network. It publishes no ports and
adds no mounts, caller environment, command, entrypoint, privilege, devices,
capabilities, host namespaces, or resource limits. Creation, start, and stop
remain separate explicit operations. The sole trusted environment translation
is the pinned profile's closed Python bytecode policy.

Provisioning retries adopt nothing by name. Existing owned state is idempotent
only after full invariant validation. Post-create failures remove only the exact
new ID after fresh ownership proof; uncertain partial state is retained for
operator reconciliation. The broker never creates or rolls back images,
networks, or volumes. Persistent storage remains deferred.

Deprovision resolves the canonical persisted ManagedInstance revision pin before
Docker access, then discovers exactly one container through fixed ownership
labels. Fresh inspect must prove the caller-observed immutable ID, canonical
instance and revision labels, deterministic name, and stopped state. The adapter
uses only normal non-forced, non-volume removal and proves both exact-ID absence
and absence of any remaining owned container for the instance. It does not delete
application/catalog state, images, networks, or storage. Non-identity Docker
configuration drift is deliberately not an ownership substitute or a permanent
barrier to removing an otherwise exactly identified stopped container.

## Phase 3 single-runtime readiness

The first Phase 3 runtime is a dedicated Kodi 21.3 image whose immutable result
is registered separately from its logical revision. Repository-owned build
assets provide an internal Xvfb display, software rendering, a fixed signal-aware
entrypoint, a minimal disposable seeded profile, and a process-only Docker
healthcheck. Kodi runs as non-root user `kodi`; the container publishes no ports,
declares no volumes, and uses no host display, device, capability, or legacy
runtime resource.

Reviewed runtime revision 2 checks its private display-99 lock and Unix socket
before launching Xvfb. The fixed preflight rejects live or uncertain listener,
process, path, type, and owner evidence; it removes only proved-stale
`/tmp/.X99-lock` and `/tmp/.X11-unix/X99`. The entrypoint then requires its newly
launched Xvfb child and matching lock as well as display readiness before Kodi
starts. Historical revision 1 assets remain immutable for exact existing pins.
Application/candidate upgrades do not replace a provisioned container's pinned
runtime image or its writable profile.

Each Kodi revision used for execution has one immutable trusted execution
profile. The profile carries only bounded semantic expectations: exact Kodi
identity, fixed non-root runtime UID/GID, internal JSON-RPC endpoint, process
observation kind, readiness probe kind, and time bounds. It is persisted
separately from provenance and has no update API. Provisioning remains UUID-only,
sets the numeric Docker user from that trusted profile, and otherwise inherits
image defaults; it gains no caller-provided Docker fields.

The root broker performs only Docker-owned observation. Its fixed-purpose
runtime operation resolves the persisted revision/profile, proves the immutable
owned running container with fresh inspect, maps Docker health to Kodi process
state, and returns one address from the sole canonical managed-network
attachment plus the profile-owned port. It exposes neither raw inspect nor
caller-selected networking and performs no HTTP or exec.

Unprivileged Kodi code performs the application probes directly over the managed
bridge. Its adapter has explicit ping and identity operations only. The readiness
coordinator keeps container, process, JSON-RPC, and usability state separate and
uses a single 90-second monotonic deadline, one-second polling, and bounded
three-second HTTP attempts. Usability means a running container, healthy Kodi
process, valid JSON-RPC ping, and exact Kodi 21.3 stable application identity.
See `PHASE3-RUNTIME-READINESS.md` for the executable contract.

## Phase 2 closeout boundary

Phase 2 is complete at the repository and controlled-host-validation levels.
The implemented broker surface is limited to health/capability metadata,
managed inventory, disposable create-only provisioning, two-state start/stop
reconciliation, and stopped-only deprovision. Controlled development host validation used
the real Unix-socket authorization and Docker adapter paths for the full
provision/inventory/start/stop/idempotency/deprovision sequence and confirmed
legacy isolation. It left the canonical managed network and an unprovisioned
validation-state record, but no managed validation container.

This closeout does not make the broker a general runtime orchestrator. No
component at this Phase 2 checkpoint owned managed-network creation/removal;
provisioning only validates the prerequisite network. The later one-runtime
Compose integration added the trusted `kodi-lab-runtime network-ensure` setup
command and a lab-only Web network overlay, without changing broker RPCs.
Persistent-instance storage, production service installation/naming, and Kodi
process/JSON-RPC readiness remain outside the Phase 2 boundary. Phase 3
consumes the immutable runtime artifact, managed-instance pin, typed broker
client, ownership labels, and semantic lifecycle operations to establish one
real Kodi runtime end to end.

## Phase 4 authenticated Web slice

The first Web adapter is a localhost-only FastAPI application at
`127.0.0.1:8100`; `127.0.0.1:8180` is reserved for ephemeral validation. It uses
server-rendered Jinja2 templates, local CSS, and a small polling/action script.
Configuration rejects wildcard, LAN, and unapproved port values. There is no
Nginx, CORS, public API, production service, or LAN exposure in this slice.

Authentication uses one fixed local administrator provisioned only by the
hidden-input `kodi-lab-admin set-password` command. Argon2id protects the
password. Browser sessions are opaque 256-bit bearer tokens whose SHA-256
digests and expirations are stored in SQLite. Cookie-authenticated mutations
require a session-bound synchronizer token and same-origin validation; login is
also origin-checked and has bounded in-process throttling.

`ManagedRuntimeStatusService` is the sole display aggregation boundary. It joins
short-lived canonical repository reads with bounded typed broker inventory and
process observation plus ephemeral readiness results. A separate lifecycle
service reloads trusted immutable container/revision/state preconditions before
calling explicit BrokerClient methods. Browser requests never carry those
preconditions and no Web module imports or invokes the Docker SDK.

After broker start, a per-instance in-process registry runs the existing bounded
readiness coordinator without holding the HTTP action open. Generation and
cancellation state invalidate stale work. Results are never persisted; after a
Web restart, running runtime status is reconstructed and readiness is reported
as not checked until a new approved readiness run.

## Phase 5 curated runtime matrix contract

Target and RuntimeDefinition now share an exact typed Kodi release identity.
Stable releases use canonical `major.minor`; alpha, beta, and RC releases append
their channel and positive ordinal. Each RuntimeDefinition is one immutable
release identity and independently carries mutable product support policy:
Current, Legacy, Preview, or Retired. Support transitions are explicit,
validated, monotonic, and never rewrite release identity or historical pins.

Runtime validation is independent of approval and Trusted Custom Build
confirmation. Trusted administration appends immutable evidence to the exact
RuntimeRevision. Eligibility requires the newest applicable passing evidence for
`kodi-runtime-v1`; old-contract and earlier run records remain inspectable.
There is no durable validating state and evidence registration does not execute
Docker or Kodi work.

`RuntimeRevisionEligibilityPolicy` is the single new-pin policy boundary. It
combines exact release compatibility, permitted support tier, approval/trust,
artifact/profile existence, profile identity agreement, and validation. Normal
selection permits Current; explicit trusted flags add Legacy and/or Preview;
Retired is always excluded. Exact selection cannot bypass policy. Newest-eligible
selection stays within one definition and chooses the highest eligible revision,
allowing a valid older revision when a newer one is unapproved, incomplete, or
failed. Existing ManagedInstance pins are not reinterpreted through this policy.

New revision validation uses an isolated, privileged validation database. Its
orchestrator may bootstrap one exact stopped disposable pin after catalog,
artifact, profile, approval, and compatibility checks, because validation
evidence cannot exist before the runtime is exercised. This is not a product
selection path and is not exposed through Web or broker request fields; ordinary
creation and reassignment continue to require passing evidence.

Execution profiles retain immutable per-revision behavior but no longer encode
Kodi 21.3 as the only possible identity. The 21.3 values remain unchanged, while
prerelease ordinals and bounded future per-version endpoint/timing differences
are representable. Build assets remain in version-owned directories.

`RuntimeMatrixService` now projects that catalog into authenticated semantic
DTOs. It lists every curated definition, including retired history, and reports
exact release/channel/ordinal, support tier, effective validation, newest and
selected revision numbers, bounded availability/reason, opt-in requirements,
and existing-pin count. It returns neither revision UUIDs nor artifact, image,
evidence-path, provenance, or Docker details. Newest-eligible evaluation remains
owned by `RuntimeRevisionEligibilityPolicy`; templates do not reproduce it.

The Web adapter adds authenticated read-only matrix HTML/JSON and exact
Target-scoped resolution. Strict Include Legacy and Include Pre-release query
flags are request-local preferences. Global Trusted Custom Build enablement is
trusted deployment configuration and has no browser override. Resolution uses
the Target's immutable exact Kodi identity and cannot cross definitions. This
slice deliberately adds no instance creation/reassignment or catalog mutation:
those require a later Target administration contract. Existing pins continue to
be presented by status services without retroactive new-selection filtering.

## Phase 6 disposable reset and predefined fixture slice

`FixtureDefinition` is finalized create-only catalog metadata for trusted
package resources, not a binary store or scripting language. A ManagedInstance
may reference one exact definition through a restrictive nullable foreign key.
The first two immutable packages are `small-mixed-v1` and `small-mixed-v2`, both
compatible only with Kodi 21.3 stable. v1 is retained historical evidence;
because source visibility alone did not give the scanner content assignments,
v2 adds a Kodi-generated `MyVideos131.db` with only fixed Movies/TV path
configuration and no library or user rows. Kodi still scanner-creates all media
entities from NFO and synthetic media. Trusted application administration
registers either fixed manifest and assigns it only to a compatible disposable
exact pin. Runtime reassignment validates a retained assignment before changing
the pin.

`apply_assigned_fixture` adds one semantic operation to the restricted broker.
Its request carries only ManagedInstance UUID and expected container ID. Trusted
broker-side resolution joins persisted assignment and revision state to the
package-owned manifest, then the Docker adapter revalidates the exact canonical
archive before fixed-destination extraction into `/home/kodi/.kodi`. Archive
members have fixed Kodi uid/gid and permissions, and the operation requires one
exact owned stopped container whose revision label matches the persisted pin.
There is no generic Docker copy surface and no exec or caller-selected path,
payload, fixture, destination, method, or parameter. The v2 database uses the
same operation and fixed destination; there is no SQL or database broker API.

`DisposableInstanceResetService` owns stop/deprovision/provision and optional
fixture initialization as one application state machine. It takes only
ManagedInstance UUID, holds one process-local keyed lock, performs short catalog
reads without spanning infrastructure work, and provisions from the existing
exact RuntimeRevision pin. It never invokes runtime eligibility or revision
selection. Success always ends provisioned and stopped; no-fixture instances do
not temporarily start. Assigned fixtures are applied while stopped, initialized
through normal start/readiness plus a fixed unprivileged Kodi adapter, verified
semantically within 60 seconds, and normally stopped again.

Reset is bounded reconciliation, not a transaction over Docker. Failure before
old-container removal retains the proven old state; failure provisioning after
removal leaves the catalog pin intact and no container. Fixture application or
initialization failure retains the fresh container stopped if that state can be
proved, otherwise it returns reconciliation-required. Persistent reset,
transitional or ambiguous state, force removal, revision upgrade, distributed
locking, reset history, and Web reset are absent from this slice. See
`PHASE6-RESET-FIXTURES.md` for the executable contract.

`ResetStatusService` is the application-owned read projection for reset and
fixture state. It joins durable instance, exact pin, and fixture metadata with
fresh managed-container inventory and the injected process-local
`ResetActivityRegistry`. Eligibility and compatibility are computed once in the
application layer; templates do not reconstruct policy. The DTO contains only
semantic provision/container states, exact Kodi release and pinned revision,
bounded fixture metadata, current phase, last in-process result, and safe
failure/reconciliation fields. It excludes container/image identity, package or
evidence paths, and infrastructure exceptions.

The authenticated dashboard and one read-only JSON route consume that
projection. The registry is bounded memory, not durable history or a
multi-worker lease; a process restart truthfully returns to idle and rebuilds
current eligibility from persistence plus broker observation. Destructive Web
reset, confirmation UX, and cross-process coordination remain deferred.

Phase 6 Step 3 adds a reset-specific durable coordinator. `ResetOperation`
stores one bounded state/phase, timestamps, safe failure, reconciliation flag,
and opaque lease-token digest. A SQLite partial unique index permits at most one
queued or running operation per instance; conditional updates require the
matching digest and an unexpired lease. Queue, claim, heartbeat, and terminal
updates use short transactions and never span broker/readiness work. The newest
20 terminal rows per instance are retained.

Queued work is claimable after restart. Expired started work is never resumed:
it becomes reconciliation-required with its last phase retained. The local
registry improves same-process presentation but grants no ownership. Manual
acknowledgement is deferred until its durable audit/evidence semantics exist.

The localhost Web adapter adds an informational confirmation and strict POST
that creates a queue record and returns 202. Only the lease winner invokes the
existing reset service. Active reset blocks Web lifecycle and trusted
fixture/revision changes. Browser input cannot select revision, fixture,
container, image, phase, or operation authority; Web retains no Docker socket.

## Phase 7 disposable snapshot and instance lifecycle

Snapshot creation is a distinct typed workflow over mutable Kodi profile
state. It does not alter RuntimeRevision identity, FixtureDefinition assignment,
or reset semantics. Phase 7 Steps 2 through 6 support disposable
instances only and deliberately supply no import/export, download, automatic
retention, bulk deletion, or persistent-instance behavior.

The broker is the only snapshot byte writer. From a request containing only
snapshot UUID, ManagedInstance UUID, and expected immutable container ID, it
resolves canonical database identity and captures the fixed allowlist below
`/home/kodi/.kodi`. It performs two bounded streaming passes, rejects unknown or
unsafe state, writes deterministic uncompressed tar plus canonical manifest to
UUID-derived staging, and atomically publishes root-owned group-readable files
under `KODI_LAB_DATA_ROOT/snapshots`. The application then independently
validates storage identity, manifest form, all digests/member metadata, bounds,
and recognized Kodi video databases before marking the Snapshot available.

`SnapshotCreateOperation` remains operation-specific. Its ten-minute lease is
coupled transactionally to a per-instance typed mutation lease and a singleton
global-heavy lease. Reset uses the same per-instance exclusion while retaining
`ResetOperation`; lifecycle, fixture assignment, and revision reassignment use
short typed mutation leases. This adds mutual exclusion, not a generic job
system or general filesystem/Docker authority.

Capture starts only from one exact stopped or running owned container. Running
sources are normally stopped and proven stopped. After valid publication, the
application restores the prior running state and requires normal readiness;
stopped sources remain stopped. A valid available artifact survives a later
restart failure, while the operation records the source-state recovery failure
or reconciliation requirement.

Restore adds one equally narrow broker operation. The caller supplies only
Snapshot UUID, source ManagedInstance UUID, and expected fresh container ID;
the broker resolves and revalidates the immutable artifact, applies it only to
the fixed Kodi profile root, and reads the stopped container back to prove
manifest inventory, modes, hashes, and recognized database integrity. The
application validates before lifecycle mutation and revalidates the central
artifact afterward.

`SnapshotRestoreOperation` is distinct from create and reset. It uses the same
per-instance and singleton global-heavy leases, records the source's immediate
running/stopped state, and drives exact old-container removal, unchanged-pin
fresh provisioning, fixed snapshot application, verification, and optional
start/readiness. Any uncertainty after destructive removal is reconciliation
required; stale running restore is never automatically resumed.

Snapshot metadata is safe for authenticated list/status/restore-confirmation
presentation, but snapshot files and manifests are secret-bearing. Web has no
archive, manifest, member-list, path, preview, download, import, or deletion
route outside the exact per-Snapshot delete workflow. Restore confirmation
accepts no container, path, revision, fixture, or archive authority and warns
that there is no automatic backup.

Deletion is its own durable typed operation. Queueing atomically changes one
available, failed, or quarantined Snapshot to `deleting`, making it immediately
non-restorable, and reserves the singleton global-heavy lease without taking a
per-instance mutation lease. The broker accepts only the Snapshot UUID, resolves
the trusted root-owned path, and uses descriptor-relative no-follow removal for
that exact UUID subtree. The application independently proves artifact absence
before one transaction deletes Snapshot metadata and terminalizes retained
operation history. Stale or uncertain destructive work is never resumed or
represented as available; it remains reconciliation-required. Web exposes only
explicit confirmation, 202 queueing, bounded status, and list state, with no
retention policy, delete-all, or bulk authority. See
`PHASE7-SNAPSHOTS.md` for the executable contract.

Disposable ManagedInstance deletion is a separate container-first durable
workflow. Its strict Web request requires explicit confirmation and an explicit
preserve-or-destroy Boolean; the server, never the browser, reloads the complete
Snapshot set. Queueing atomically reserves the `INSTANCE_DELETE` per-instance
mutation kind and rejects any active reset, Snapshot operation, transitional
Snapshot, lifecycle, fixture, or revision mutation. The destroy branch also
reserves the singleton global-heavy lease; preservation does not.

After exact container absence is proven, preservation performs one final
transaction that changes each Snapshot source binding from `attached` to
`deleted_source`, clears only the live source FK, records immutable original
UUID/name/deletion time, removes ManagedInstance/Target metadata, copies the
bounded current note once into retained delete history, releases authority, and
terminalizes success. Artifact UUID-derived paths and bytes never move. Source
binding remains separate from artifact validity. Detached Snapshots are
archive-only and reject restore before any lease, Docker, or broker activity.

Destruction iterates the authoritative terminal Snapshot set in UUID order only
after container absence. Under both leases it marks one row deleting, invokes
the existing UUID-only broker removal, proves fixed artifact absence, then
removes that row and records progress. It creates no nested Snapshot delete
operations. Thus each artifact precedes its metadata, and final instance
metadata removal occurs only after all enumerated rows and artifacts are proven
absent. Stale destructive work is never automatically resumed; bounded
read-only reconciliation exposes state without repair authority.

Terminal reset and Snapshot operation histories keep immutable ManagedInstance
UUID identity without a mandatory live FK. The dedicated delete history also
retains revision/fixture identity, policy, counts, prior container state, and
safe reconciliation fields. ManagedInstance notes are exact nullable strings
bounded to 4,096 Unicode code points and copied once only at successful metadata
deletion. Global authenticated preserved browsing is metadata-only; its Delete
action reuses artifact-first Snapshot deletion and offers no restore, content,
path, export, import, or clone capability.

Phase 7 coordination recovery is cross-kind rather than coordinator-local.
One closed application dispatcher examines only current reservation rows and
their typed owners at startup and before reservations. It releases an expired
mutation/global-heavy lease only after matching kind, operation UUID, instance,
expiry, and token digest are all proven; dual-lease operations require both
halves to agree in the same SQLite transaction. Corrupt or orphaned ownership
is retained and fails closed. No stale path invokes destructive infrastructure
or resumes a job.

Released coordination does not imply safe mutation. Typed unresolved operation
records feed a central `ManagedInstanceReconciliationStatus` gate. Reset,
restore, and instance-delete uncertainty blocks all instance mutations. Create
reconciliation is phase/source-state aware: publication-only quarantine with a
proven recovered source does not over-block unrelated lifecycle, while unknown
source recovery does. Snapshot delete and create quarantine additionally use a
Snapshot-scoped status. Multiple records fail closed.

The Web uses these DTOs as read-only projections. Warnings expose bounded
semantic state and blocked actions, never raw database models, Docker identity,
lease material, paths, broker responses, or Snapshot contents. There is no
resolution mutation in this slice. Ordinary terminal operation history is
bounded to 20 per original instance and type; active and
reconciliation-required records are never pruned, and instance-delete history
remains unbounded.

## Typed lifecycle history and activity presentation

Provision, start, stop, and deprovision remain synchronous methods on the
existing runtime lifecycle service. Each request acquires the existing closed
`lifecycle` mutation authority and creates one
`ManagedInstanceLifecycleOperation` before broker mutation. While that exact
lease is held, trusted current inspection records the prior semantic state; the
service then uses its existing broker path and records the resulting semantic
state. Success requires stopped after provision, running-usable or
running-not-ready after start, stopped after stop, and unprovisioned after
deprovision. Known-safe failures and ambiguous outcomes remain distinct.

Lifecycle persistence contains only closed semantic kind/state values, UUIDs,
the immutable original instance identity, a nullable live FK, bounded name and
safe reason, and timestamps. The FK clears on ManagedInstance deletion while
the original UUID remains. Per original UUID, the newest 20 succeeded/failed
rows are retained; running and reconciliation-required rows are protected.
There is no generic activity table and no queued lifecycle worker.

Expired running lifecycle work joins the existing stale dispatcher. The
dispatcher proves exact row/lease ownership, obtains trusted inventory/process/
readiness observation, terminalizes reconciliation-required, and releases only
that lease without resuming work. For every lifecycle kind, the closed stable
observations unprovisioned, stopped, running-usable, and running-not-ready are
shown as warnings but are not independently mutation-blocking; normal action
preconditions still apply. Transitional or ambiguous observation blocks all
instance mutations.

`ManagedInstanceActivityItem` is an application-only merge over lifecycle,
reset, Snapshot create/restore/delete, and ManagedInstance-delete histories.
It orders by requested time descending, UUID descending, and a fixed source
tie-break and emits only bounded semantic summaries and optional typed
references. Live instance detail shows exact runtime/revision, fixture,
readiness, reconciliation, Snapshot summary, current escaped notes, and ten
recent items. Full live history returns the retained projection without that
ten-item cap.

Deleted-instance discovery is anchored by surviving instance-delete history,
not a tombstone. The authenticated global view groups by immutable original
UUID and exposes historical name, exact runtime/revision, fixture, explicit
Snapshot policy, deletion result, and reconciliation flag without notes.
Deleted detail projects all retained typed operations and links any detached
archive-only Snapshots back to their original history. These views add no edit,
restore, undelete, repair, retry, acknowledge, or finalization authority.

## Phase 8 local-directory development-source workflows

Phase 8 as a whole owns uploaded-ZIP installation, copied/synced local
DevelopmentSources, repository URL testing, protected replacement behavior,
and known add-on provenance. The supported v1 DevelopmentSource flow is:
registered source → attachment → explicit copy/sync materialization → inventory
→ optional enablement → optional smoke test. Each transition has independent
authority and evidence; no earlier state implies a later one. Step 1 implements
only the global reusable source catalog required before any ManagedInstance
association or deployment exists.

`DevelopmentSource` is a create-only registration-time observation. Its UUID,
logical name, `local_directory` kind, root-relative locator, parsed add-on ID,
observed name/version, deterministic extension points, and timestamps are
persisted independently of ManagedInstance, runtime, fixture, Snapshot, and
deployment state. Logical name, locator, and add-on ID are independently unique.
The application DTO omits the locator and every absolute host path.

There is no safe default development root. Explicit deployment configuration
supplies one normalized non-root absolute directory. The application validator
opens that root and locator components descriptor-relatively without following
links, then reads only a fixed root-level `addon.xml`. It admits one bounded
non-linked regular UTF-8 file, rejects DTD/entity declarations, parses identity
and observations without executing code, and performs no recursive tree walk.
Read-only revalidation reports current metadata but never changes the stored
observation.

Step 2 adds mode-neutral `ManagedInstanceDevelopmentSource` metadata for
disposable instances. One instance may attach multiple distinct add-on IDs and
one global source may be reused by multiple instances. The association proves
no deployed bytes or current Kodi state. Reset and Snapshot create/restore do
not read or rewrite it. Successful instance deletion explicitly removes its
association rows in the same metadata transaction while retaining the source
catalog and typed history.

Attach revalidates only the confined root and root `addon.xml`, then requires
the current parsed add-on ID to match registration identity. Mutable name and
version changes are accepted without rewriting the catalog. Attach/detach use
the existing per-instance mutation lease and central reconciliation gate but no
global-heavy authority. Their succeeded/failed terminal history is
operation-specific, survives instance deletion through immutable original UUID
plus nullable live FK, and joins the metadata-only activity projection.

Step 3 adds an authenticated read-only Web projection over the catalog and
current attachment metadata. Global list/detail HTML and JSON expose only the
path-free application DTO, registration-time observations, validation time,
and live attachment counts or instance links. Live instance detail lists its
attached sources and existing typed activity remains the only history source.
Deleted instances are absent from current source attachments while retained
instance history continues to show attachment operations.

Ordinary GET requests never open or revalidate a source tree. The UI labels
stored name, version, and extension metadata as observations and states that an
attachment is not deployment. The Web receives neither configured development
root nor relative locator, has no source content/download surface, and gains no
registration, attach/detach, deployment, filesystem, Docker, or broker
authority.

The administrator mutation slice exposes the already-approved catalog and
attachment application services without changing those core semantics.
Authenticated same-origin CSRF-protected `POST /api/development-sources`
accepts only bounded `logical_name` and `relative_locator`, rejects unknown
fields, and returns the existing path-free `DevelopmentSourceRead` observation
with safe registration/validation timestamps. The route never resolves a path
or reads `addon.xml`; the configured root, descriptor-relative validation,
parsed identity, normalization, and duplicate checks remain exclusively in
`DevelopmentSourceAdministrationService` and `DevelopmentSourceValidator`.
Validation and conflict responses expose only closed safe categories and never
echo a locator, configured root, OS/XML error, or source content.

Explicit strict-empty-body attach and detach POSTs accept only ManagedInstance
and DevelopmentSource UUIDs. They delegate to
`DevelopmentSourceAttachmentService`, which retains its descriptor identity
revalidation, disposable-instance restriction, one-add-on-ID rule,
reconciliation gate, and per-instance mutation lease. Attach creates only the
association; detach removes only the association. Neither action invokes the
broker, Docker, Kodi, copy/sync, enablement, smoke, lifecycle, artifact cleanup,
or catalog deletion. Instance detail offers metadata-only advisory attach
choices and detach controls; the POST always revalidates authority.

Registration history remains the create-only catalog row and its
`registered_at` timestamp; no duplicate global activity row is persisted.
Attach/detach continue using existing typed
`DevelopmentSourceAttachmentOperation` history and unified instance activity.
This product-boundary slice needs no schema migration and does not expose the
relative locator on any response or read presentation.

Step 4 adds one stopped-only copy/sync path. A strict empty-body authenticated
POST queues a typed durable operation only for an attached local directory and
an exactly stopped, provisioned disposable instance. It reserves both the
per-instance mutation and global-heavy leases. The semantic broker request
carries only instance, source, expected container, and operation UUIDs; the
broker independently resolves all filesystem, runtime, ownership, destination,
policy, and Docker authority.

For the opt-in Linux V1 development deployment, the administrator-selected host
source root is bound into Web for registration, scan, Capture, and approved
patch-back, and into broker read-only at the same fixed
`/mnt/kodi-lab-development` path. Broker requires that fixed read-only mount;
the base deployment has no source mount. Requests cannot select another host
root. Shared Linux `openat2` traversal begins beneath an opened root descriptor
and rejects symlinks and nested mount crossings. Repository and managed Kodi
containers receive no source bind. See D-0382.

The broker captures the tree twice descriptor-relatively and no-follow into a
root-private immutable stage. Only directories and single-link regular files
are admitted under fixed entry, byte, path, depth, component, and manifest
bounds. Exact VCS administration directories are excluded. Canonical source
manifests normalize modes and never preserve source ownership, ACLs, xattrs, or
mtimes. Destination ownership derives from the pinned RuntimeExecutionProfile.

An existing destination is eligible only when a fresh full readback exactly
matches retained successful full-destination evidence for the same trusted
instance/source/add-on/runtime/container context. New and changed files alone
enter the delta; unchanged paths do not, and nothing is deleted. A previously
verified destination entry later absent from source is preserved as
destination-only and remains in the next full destination evidence. Any entry
added or altered outside a verified deployment is unexplained drift and blocks
sync as a replacement conflict. Thus source and destination digests are
deliberately distinct and may differ after no-delete synchronization.

Deployment evidence is separate from attachment and carries explicit verified,
stale, or unknown confidence. Reset, restore, and runtime/container replacement
invalidate before destruction; Snapshot create does not. Typed deployment
history joins activity and survives instance deletion, while current evidence
does not. Partial application and expired work become reconciliation-required;
no operation resumes, repairs, recopies, or rolls back by deletion. Kodi is
never started and JSON-RPC, enablement, recognition, bind mounts, ZIPs,
repositories, watchers, and MCP authority remain outside Step 4.

Step 5 adds live read-only Kodi recognition inventory without changing Step 4.
The source of truth is the complete installed set returned by a fixed
`Addons.GetAddons` request: type unknown, installed true, enabled all, and only
name/version/enabled properties plus Kodi's addonid/type base fields. One
version-neutral adapter covers Kodi 19.5, 20.5, 21.3, and 22.0 Beta 2, strictly
validates the envelope, pagination, every field and Boolean, rejects duplicates
and partial results, and sorts by add-on ID. It uses 64-item pages, a 2,048-item
total bound, 64 KiB per response, three seconds per exchange, six seconds total,
and no redirects.

Inventory first resolves ManagedInstance to its pinned RuntimeExecutionProfile,
then uses existing managed-container inventory and runtime observation to prove
the exact owned container, runtime revision, managed-network endpoint, running
state, healthy process, and internal JSON-RPC port. Browser and DTOs contain no
endpoint, address, port, container/image identity, credentials, path, digest,
or raw Kodi payload/error. The unprivileged application performs the fixed HTTP
exchange; the broker gains no JSON-RPC operation. Current curated runtimes are
unauthenticated internally, while endpoint configuration remains trusted
runtime state rather than caller input.

The normalized live DTO records instance, observation time, Kodi release,
availability/completeness, safe unavailable reason, and bounded ID, name,
version, strict enabled Boolean, Kodi type, and conservative provenance for
each item. Unavailable inventory never prevents independent instance detail
from rendering and never triggers lifecycle or the 90-second readiness wait.
Observations are GET-only, no-store, non-durable, and absent from activity
history; no migration is needed.

Historical DevelopmentSource attribution is deliberately narrower than current
provenance. It requires exact recognized ID/version plus retained successful
same-instance/source/runtime/container evidence whose confidence remains
`verified_at_last_operation`. The UI says `Prior verified copy`; it does not
claim current byte equality or installation. Stale/unknown confidence or any
identity mismatch yields unknown provenance, with optional separate stale
historical wording. Attachment, Snapshot, fixture, repository guess, database,
and filesystem presence do not establish recognition or provenance. Copied,
recognized, enabled, and working remain separate states.

The Phase 8 runtime compatibility correction adds suppression revisions for all
four curated releases while retaining every Interpreter-default revision. They
reuse their predecessor images but carry distinct immutable execution profiles,
revision identities, approval, and validation evidence. Once eligible, ordinary
new-pin selection prefers the higher suppression revision; existing instances
and Snapshots retain their exact old pins. Normal embedded-Python imports on a
suppression revision do not create `.pyc` or `__pycache__` beneath copied source,
allowing a fresh unchanged Step 4 sync to retain exact provenance. Step 4 itself
has no runtime-artifact exemption or destination-adoption rule. Any future
live-source projection may benefit from the same policy, but it is outside v1
and requires a separate containment-safe design.

Copied-add-on enablement is the next narrow Phase 8 slice. It binds one
synchronous mutation to the exact ManagedInstance, attached DevelopmentSource,
retained successful copy identity/version, current RuntimeRevision/container,
and a new fresh complete destination readback. The broker exposes only semantic
instance/source/container identity and derives the fixed destination; it returns
bounded match and descriptor identity data without paths or digests.

Trusted source `addon.xml` supplies extension and dependency declarations.
Service/auto-start extension behavior is rejected. Python execution-capable
sources require the exact current suppression profile, while safe non-Python
sources do not. Source dependencies are cross-checked with fixed
`Addons.GetAddonDetails` data and current complete inventory. Required missing,
disabled, unknown, mismatched, or version-unverified dependencies block before
Kodi mutation; optional missing dependencies are allowed. No dependency is
installed or enabled. D-0432 permits bounded canonical numeric three-component
ordinary installed-version minima: at or above the minimum is present-enabled;
proved lower versions are incompatible. Explicit ranges and unsupported version
shapes remain version-unverified. This check proves the installed minimum,
not generic provider ABI compatibility. Exact reviewed system API intervals
cover the existing Python API table and Omega 21.3 GUI API/ABI 5.17.0; unknown
releases and contradictory system observations remain blocked. Kodi's exact
`0.0.0` unset-bound sentinel is treated as no declaration constraint during
cross-checking while the reported value remains preserved.

The only Kodi mutation adapter builds `Addons.SetAddonEnabled` internally with
the server-derived add-on ID and literal Boolean `true`. Exact live recognition
and version are mandatory. Already-enabled is an idempotent success after all
preconditions and sends no mutation. Otherwise exactly one enable request is
followed immediately by a fixed detail query requiring exact ID/version and
`enabled=true`. Success does not execute the plugin or prove function.

Migration `0022_dev_source_enablement` adds only typed enablement-operation
history plus the per-instance coordination kind. No enabled-state model or
dependency inventory is persisted. Pre-mutation interruption is ordinary
failure; post-mutation uncertainty is reconciliation-required, remains
historically ambiguous, and is never automatically retried or finalized.
Ordinary terminal retention is newest 20 per original instance; active and
unresolved rows survive.

The authenticated same-origin CSRF-protected empty-body enable POST is
synchronous HTTP 200. Instance presentation provides advisory copied,
recognized, enabled, dependency-blocked, provenance, runtime-policy, and
auto-start states, while POST remains authoritative. The explicit state ladder
is: attached; materialized; recognized; enabled; dependencies generally
unproven; working unproven; tested unproven. Disable/toggle, dependency install,
generic enablement, repository work, ZIP installation, bind mounts, and plugin
execution remain absent.

Copied-add-on smoke testing adds one bounded historical observation, not a
durable working-state field. Eligibility is one copied suppression-runtime
Python video plugin with exactly one executable extension, exact `video`
provides, a safe present library, and only passive metadata companions. Prefixes,
mixed executable types, services, scripts, binaries, and modules grant no
authority.

The asynchronous operation holds only the exact instance mutation lease. It
revalidates attachment, retained successful copy evidence, verified confidence,
revision/container, healthy already-running Kodi, recognition and enabled
state, dependencies, and a fresh full destination match. It records dispatch
before the one internally constructed `Files.GetDirectory` request for the
server-derived plugin root, video media, no properties, and one-item limit. No
caller execution parameter or generic JSON-RPC surface exists.

Operation state, overall result, execution result, and post provenance remain
separate. Correlated success or Kodi error always receives post-run exact
readback. Match preserves verified confidence; mismatch makes the source tree
stale; unavailable verification makes confidence unknown. Returned items are
validated in memory and discarded. A correlated Kodi error may therefore be an
execution failure while provenance remains matched.

Timeout or post-dispatch crash is ambiguous because execution may continue
after the 10-second client deadline. History remains reconciliation-required,
confidence becomes unknown, and no match, retry, restart, reset, or lifecycle
automation clears it. While the exact original container runs, conflicting
mutations are blocked except explicit ordinary stop. Once stopped or absent the
warning may be nonblocking, but history is never rewritten.

The strict authenticated mutation returns HTTP 202; bounded status exposes no
content, URI, path, endpoint, digest, raw response, log, or error text. The UI
warns that the managed network is not egress-isolated and plugin code inherits
existing network access. No network or repository control is added.

**Smoke passed is bounded historical evidence that one fixed plugin-directory
invocation completed and preserved deployed-source provenance. It is not a
general working/health guarantee.**

## Uploaded-ZIP enablement

ZIP enablement reuses lower-level Kodi/dependency/readback primitives but
remains authorized solely by the immutable uploaded artifact and its verified
ZIP installation evidence. Authority begins with ManagedInstance UUID plus
AddonZipArtifact UUID; the server resolves successful installation,
ID/version/type, revision/profile/container, normalized payload, ownership, and
fixed destination. DevelopmentSource evidence cannot grant this authority, and
there is no generic add-on-by-ID service.

The synchronous operation requires an already-running healthy disposable Kodi
on the exact suppression revision/container and repeats fresh identity,
recognition, inventory, immutable destination, and dependency checks. Its broker
verifier accepts only instance, artifact, enablement-operation, and exact
container identities and uses complete exact-tree comparison. Change makes the
target evidence stale; unavailable verification makes it unknown. Neither
outcome mutates or adopts bytes.

Artifact declarations and fixed Kodi details must agree. The pure evaluator
allows optional-missing only; required missing, disabled, unknown, mismatched,
or actually version-constrained dependencies block without dependency or
repository mutation. The target mutation is fixed enable-true followed by
exact ID/version/type/enabled readback. Already-enabled performs every check
and emits no mutation.

Migration `0025_addon_zip_enablement` adds separate bounded history and one
per-instance mutation kind, not an enabled-state table. Known pre-mutation
failure is ordinary; possible post-dispatch mutation is retained reconciliation
and makes only target installation evidence unknown. Existing
Snapshot/reset/runtime/container invalidation remains evidence-owned; history
never recreates authority. The strict empty-body HTTP-200 API and UI expose
  safe classifications only.

## Uploaded-ZIP smoke testing

ZIP smoke testing is a separate asynchronous operation rooted only in a
ManagedInstance UUID and accepted AddonZipArtifact UUID. It requires retained
verified installation lineage for the exact current suppression revision and
container, complete live inventory, exact enabled plugin recognition, immutable
dependency cross-check/evaluation, and fresh exact installed-tree verification.
The only invocation is the established bounded `Files.GetDirectory` adapter;
caller URI, route, query, timeout, media, properties, paths, and add-on ID are
unrepresentable.

Migration `0026_addon_zip_smoke_test` adds separate bounded history and the
per-instance `addon_zip_smoke_test` mutation kind without a global-heavy lease.
Correlated errors preserve verified evidence only after matched post-readback.
Tree change makes evidence stale. Timeout, post-dispatch crash, or unknown
post-readback makes evidence unknown and leaves permanent reconciliation history;
the exact running container blocks another smoke while explicit stop remains
allowed.

**ZIP smoke passed is bounded historical evidence that one fixed
plugin-directory invocation completed and the installed tree still exactly
matched the immutable ZIP payload. It is not a general correctness or health
guarantee.** Returned directory objects are discarded after bounded validation.

## Uploaded-ZIP installation first slice

Uploaded ZIPs are immutable `uploaded_zip` artifacts, never DevelopmentSources
or repository/publisher evidence. Authenticated multipart streaming writes only
to UUID-derived private staging. A bounded manual EOCD/central-directory parser
accepts stored/deflate members under D-0161, validates the one-root descriptor
policy, and atomically publishes an immutable original plus a canonical
normalized payload and manifest. Kodi never receives an unvalidated archive.

**ZIP installation in this first slice is Lab-controlled validated
materialization of an uploaded immutable ZIP artifact. It is not Kodi's native
Install-from-ZIP GUI/installer path.** No Kodi install method, repository,
generic JSON-RPC/builtin, GUI automation, caller path, or archive-extraction
authority exists.

The asynchronous import owns the global-heavy lease. Installation owns both
global-heavy and the exact instance mutation lease. It requires a healthy
running disposable suppression runtime, complete live inventory with the ID
absent, and an absent fixed destination. The same operation stops the exact
container, reproves absence, applies a broker-resolved normalized tree using
profile UID/GID, performs exact stopped readback, restarts and waits readiness,
requires exact disabled recognition and unchanged declared-dependency state,
performs exact final readback, and leaves Kodi running.

The authoritative normalized manifest includes every directory and file with
type, normalized mode, size and file digest. Both readbacks also require exact
runtime ownership and no extra entry. Archive modes, UID/GID, timestamps,
ACL/xattrs and special bits have no runtime authority. Any existing inventory
ID or destination blocks; replacement, upgrade, overwrite and byte reapply are
absent.

Uncertainty after the durable application marker leaves the instance stopped
and history reconciliation-required. Bounded observation may classify absent,
exact, partial, recognition, dependency, and container/revision states but
cannot retry, adopt, delete, restart, or mark success. Snapshot restore, reset,
deprovision and runtime reassignment stale current ZIP evidence; artifacts and
typed history survive. Inventory attribution is only historical `Prior verified
ZIP install` when every retained identity matches.

The Web surface is one bounded upload POST and one strict-empty install POST,
both authenticated, same-origin and CSRF-protected with HTTP 202 status. Safe
presentation omits upload filenames, archive members/content, internal paths,
descriptor XML and digests. Accepted artifacts are retained; no browse,
download, delete, enable, smoke, replacement, repository, or bind surface is
introduced.

### Rejected raw-bind design evidence

Raw direct Docker bind of mutable DevelopmentSource host paths is rejected, not
an active Phase 8 implementation TODO. The completed architecture gate showed
that Docker could re-resolve a replaced source-root path and expose outside-root
content; late hardlinks could expose outside-root files; late Unix sockets could
cross the intended host boundary; and VCS metadata became visible to Kodi,
add-on code, and Snapshot capture. Post-provision container recreation also
discarded writable-layer state. A read-only mount prevents container writes but
does not contain host-side namespace mutation. A bind-like workflow may be
revisited after v1 only through a policy-enforcing containment-safe projection
or equivalent mechanism.

## Phase 8 external HTTPS repository testing

Repository registration is global catalog state, while a separate many-to-many
attachment is required for each target instance. The application accepts only
canonical public HTTPS `addons.xml` or `addons.xml.gz` endpoints. Its dedicated
unprivileged fetcher resolves and explicitly classifies DNS answers immediately
before every connection, connects to one validated address, and preserves the
registered hostname for SNI, certificate verification, and Host. Same-host
redirects are bounded and revalidated. Ambient proxy variables, credentials,
caller headers, custom trust, and broker network requests are outside this
boundary.

Explicit refresh publishes an immutable digest-and-aggregate metadata snapshot
and bounded normalized candidates, never raw XML or caller package-URL
authority. Packages use only the server-derived same-origin
`<index-directory>/<id>/<id>-<version>.zip` location. Bounded fetch reuses the
single strict ZIP validator and publishes an immutable `repository_download`
artifact carrying exact source/snapshot/candidate lineage.

Repository installation has separate Web/application authority but shares the
low-level ZIP materializer. It requires attachment, exact lineage, complete
inventory and destination absence, no prior verified installation evidence,
and rechecks after stop. Any attached
same-ID DevelopmentSource blocks before lifecycle mutation and attachment
changes conflict with installation. Uploaded-ZIP enable/smoke APIs remain
closed to uploaded artifacts, so repository testing ends at exact disabled
recognition and historical repository provenance. Reset/restore stale evidence
without deleting repository records. Generic reinstall, update, force, and
collision override remain absent.

### Exact approved repository replacement test

Migration `0028_repository_replacement_override` adds the one non-generic
exception to same-ID DevelopmentSource protection. A server-prepared plan binds
one repository-download artifact to the current source and repository
attachments, candidate and metadata lineage, RuntimeRevision/container, live
incumbent state, and—when a copied destination exists—its exact successful
deployment evidence and a same-revision central Snapshot no more than 15
minutes old. The plan itself expires after 15 minutes. Immediate explicit
approval atomically binds one execution operation; it is consumed at the
application marker and is never reusable.

The only incumbents are an attached source with no destination or inventory
target, and a freshly verified copied source whose full destination and live
ID/version/type/enabled state still agree. Uploaded ZIPs, prior repository
installs, detached, manual, bundled, inventory-only, destination-only, stale,
and unknown state remain excluded. Versions are not semantically ordered and
byte-identical incoming payloads are no-ops, not replacement tests.

For a copied incumbent, every old path must remain in the normalized incoming
manifest with the same object class. The incoming artifact may add paths and
overwrite existing regular-file content, normalized ownership, and modes; it
may not delete an old path or change file/directory type. A dedicated broker
operation resolves the fixed add-on destination and immutable payload from the
approval. Its request has no path, payload, user/group, delete, overwrite,
Docker, or generic-execution authority.

Execution revalidates all persisted, runtime, attachment, inventory,
destination, Snapshot, and lineage preconditions before and after stopping.
The durable consume/application marker also changes copied-source evidence to
unknown. Success preserves the exact enabled Boolean and declared dependency
observations, publishes verified repository evidence, makes source evidence
stale, restarts, and retains the unchanged source attachment. Active override
is derived from the retained same-ID attachment plus exact current verified
replacement evidence, and copy/sync is explicitly blocked as
`repository_override_active`.

Pre-marker failure invalidates the approval and restores running state if the
container had stopped. Any uncertainty after the marker leaves the exact
container stopped, both evidence classes unknown, and the dedicated operation
reconciliation-required. No retry, adoption, continuation, automatic restart,
or automatic Snapshot restore occurs. Restoring the bound central Snapshot or
resetting the disposable instance and copying afresh are the only first-slice
exits; detach does not restore bytes. Snapshot restore stales repository
evidence and does not reattribute restored DevelopmentSource bytes.

The private Web flow prepares with a strict empty body and then accepts only
`{"confirmed": true}` for immediate approve-and-execute. Safe review/status
projects logical names, add-on identity, versions, class, enabled state,
Snapshot readiness, and bounded effect/rollback wording. Paths, manifests,
digests, URLs, container identities, internal Snapshot paths, and raw errors
remain outside Web output.

Central Snapshot capture canonicalizes Docker's unordered archive enumeration:
two passes must contain the same bounded approved inventory, regular-file bytes
are privately spooled under the artifact staging identity, and publication
emits sorted normalized members. The disk-reserve check accounts for spool plus
final archive. This preserves deterministic artifacts without treating Docker
member order as caller or filesystem authority.

## Phase 9 protected agent workspace foundation

Phase 9 Slice 1 adds an unprivileged application-only workspace catalog. The
only source is a registered `local_directory` DevelopmentSource. The original
source remains outside agent mutation authority; creation performs a bounded
read-only capture beneath the configured development root. There is no broker,
Docker, container, Kodi, Git, mount, ZIP, repository-artifact, or caller path
in the workflow.

The application derives
`KODI_LAB_DATA_ROOT/agent-workspaces/<workspace-uuid>/` and privately retains
`baseline/tree`, `baseline/manifest.json`, and mutable `tree`. The first
normalized no-follow capture is checked against a second source pass, its
captured `addon.xml` must retain the registered add-on ID, and generation zero
is made only from those captured bytes. Independent recapture proves baseline
and tree equality before the catalog becomes ready. Creation is a typed
global-heavy operation; exact pre-publication failure is cleaned, while any
post-publication uncertainty is retained for reconciliation.

Internal read services accept only workspace UUID plus normalized semantic
relative paths. Directory results are bounded to 2,000 safe entries. Content
authority is strict UTF-8 text only, at most 2 MiB per request. Every traversal
opens components descriptor-relatively with `O_NOFOLLOW` and rejects links,
hardlinks, and special objects, including unsafe entries injected after
creation. Safe Web DTOs omit storage/source paths, baseline identity/digest,
manifest, ownership, inode, and raw filesystem errors.

This slice intentionally has no file create/write/replace/patch/delete/rename,
no diff or promotion, no source mutation, no Kodi deployment/reload/test/log
operation, no MCP exposure, no cleanup mutation, and no Git operation.

## Phase 9 bounded workspace editing and derived changes

Slice 2 makes only the private workspace tree mutable. Semantic application
services create an absent UTF-8 file beneath an existing directory, replace an
existing safe UTF-8 regular file, apply an exact full-file preimage patch, and
derive added/modified changes against the immutable baseline. Inputs contain a
workspace UUID, normalized relative path, expected generation, and bounded text;
they contain no source/storage path or infrastructure/runtime parameter.

Every mutation takes a server-derived cross-process lock for that workspace,
requires ready state and exact generation/current-tree identity, then performs a
complete bounded descriptor-relative recapture. Workspace recapture rejects VCS
administration directories instead of applying source-capture exclusion, so an
injected `.git`, `.hg`, or `.svn` object cannot disappear from integrity
evidence. Only an absent target or existing single-link regular file is valid.
New files use 0644; replacements retain the current normalized file mode.

Complete UTF-8 content is capped at 2 MiB and fsynced to a private
same-directory temporary inode. Linux no-replace rename publishes creates;
ordinary atomic rename publishes replacements and patches. A private preimage
link remains outside the mutable tree until full post-write recapture and
conditional database publication complete. Known failure restores the exact
preimage (or removes only the exact just-created postimage) and proves the old
tree digest. Unprovable recovery makes the workspace
`reconciliation_required`; no unknown filesystem state is adopted.

The database compare-and-swap increments generation once and publishes the
server-captured current-tree identity together with content-free mutation
activity. The activity records only workspace/event UUIDs, generation,
create/replace/patch kind, normalized relative path, and time. It is synchronous
history, not an asynchronous operation or generic event payload.

Change derivation recaptures both baseline and current trees and requires their
durable identities. It omits unchanged entries and returns added/modified file
metadata plus at most 16 KiB of UTF-8 before/after preview per side. Missing
baseline entries, added directories, type transitions, invalid descriptor state,
changed binary files, or external current-tree drift are integrity failures.
A valid root `addon.xml` ID change is retained for experimentation but appears as
`identity_changed`; immutable source provenance is never rewritten and later
promotion must refuse it.

Authenticated same-origin CSRF-protected JSON create/replace/patch routes carry
paths in strict bodies, not URL path captures. Authenticated change and activity
GETs plus the administrator detail page expose bounded relative paths and text
previews but no host/source path, internal digest, ownership, inode, temporary
name, or raw error. There remains no promotion, DevelopmentSource mutation,
backup/apply workflow, Kodi integration, MCP exposure, cleanup, deletion,
  rename, mkdir, shell, Docker, broker, or Git capability.

## Phase 9 reviewed canonical-source promotion

Slice 3 adds a private, administrator-reviewed three-way transition from one
ready AgentWorkspace into its registered canonical DevelopmentSource. Planning
fully recaptures immutable baseline, current workspace, and current source. It
admits only added or byte-modified UTF-8 regular files, capped at 100 paths,
2 MiB per text file, and 4 MiB aggregate complete before/after review text. No
truncated preview can be approved. Modifications require exact source-baseline
agreement; additions require source absence and safe existing parents. A source
tree may have unrelated safe changes, but any unsafe object anywhere blocks.

Plans are private, expire 15 minutes after becoming reviewable, and bind exact
workspace generation/tree, baseline, source capture, immutable add-on ID,
affected pre/post identities, one eligible running disposable target, its
RuntimeRevision/container, and exact retained verified source deployment.
Managed-target eligibility proves the exact healthy running container, pinned
revision, Kodi process, and expected add-on through fresh broker-backed JSON-RPC
inventory at preparation, approval, and final source-success checks. The
persisted managed Target availability, health, and connection fields are not
current runtime authority; these checks do not reconcile or write them.
Browser projections expose only logical names, safe UUIDs, add-on/version
metadata, changed relative paths, full review text, bounds, and rollback/staging
notices. Approval accepts only `{"confirmed": true}` and creates exactly one
source operation. Workspace/source/path/runtime/postimage authority is never
caller-selectable.

The ordinary application account must have actual write/search permission on
the registered source root and affected parents. Registration grants nothing.
Any DevelopmentSource directory provisioned writable for promotion becomes part
of the Kodi Lab application trusted-computing base. Registration alone is read
trust; an administrator separately provisions promotion OS permissions. Kodi
Lab never chmods or chowns source trees. Compromise of the application service
account could modify any promotion-enabled source writable by that account, so
ownership and ACLs must be least-privilege and promotion enabled only where
intended.
Execution repeats complete no-follow source validation and workspace identity
checks, then publishes and verifies an operation-bound private exact backup.
After a durable application marker consumes approval, fixed paths apply in
UTF-8 lexical order. Linux `renameat2` no-replace publishes additions;
`RENAME_EXCHANGE` publishes modifications and exposes the displaced inode for
exact preimage proof. Lack of those primitives fails closed. No parent is
created and no Git, shell, broker, Docker, or Kodi facility participates.

A content-free durable journal records each path as not attempted, applied,
rolled back, or uncertain. Failure rolls applied paths back in reverse order,
conditional on exact operation postimages; operation-created additions have the
only narrowly scoped unlink. Full source recapture must prove the original
affected state. Unproven state becomes reconciliation-required and is neither
retried nor adopted. Startup closes a pre-marker interruption as failed and
marks every post-marker interruption unresolved.

Success writes a private exact selected-target sync handoff before making all
prior deployment confidence for the source stale. It then marks the workspace
`promoted`; only `ready` workspaces can mutate, so promoted, creating,
abandoned, and reconciliation-required trees are immutable. Historical
enablement/smoke/deployment rows are untouched. The handoff does not confer
generic deployment confidence or browser copy authority.

Migration `0031_agent_workspace_promotions` stores private plans/review paths,
single-use source operations, per-path journal, source lease, target handoff,
the promoted workspace state, and promotion coordination kinds. Per-workspace,
per-source, selected-target, and global-heavy coordination follows a fixed
plan/operation → target → global → source acquisition order.

## Phase 9 promotion-bound Kodi verification

Slice 4 implements D-0209 as a separate durable
`PromotionVerificationOperation`. Source terminal success, handoff publication,
verification-child creation, exact reservation, and queued coordination commit
as one database publication boundary. Source success therefore cannot commit
without its required child. The promotion service cannot be constructed
without the publication collaborator, and later dispatch only executes or
recovers the durable child; it never creates a missing child after success.
Execution starts afterward and never reopens
approval or rewrites `AgentWorkspacePromotionOperation`. Preflight binds the successful
promotion, promoted workspace, attached DevelopmentSource, disposable target,
RuntimeRevision, immutable container, prior destination proof, promoted
metadata, and live pre-stop enabled Boolean. Drift ends before target mutation.
The catalog `ManagedInstance.runtime_state` is not live Docker authority; the
exact broker inventory and immutable container precondition are.

Queueing durably reserves the handoff to the sole verification UUID but leaves
`consumed_at` and the operation's consumption marker unset. The reservation is
non-reusable across deterministic failure, ambiguity, or recovery. Preflight,
cursor capture, stop, and the promotion-bound broker sync all require that exact
reserved-but-unconsumed state.

The operation acquires the target mutation lease and global-heavy lease in the
existing order. A semantic broker cursor captures only fixed
`/home/kodi/.kodi/temp/kodi.log` and `kodi.old.log` identity, then the operation
stops the exact container. A handoff-only broker resolver feeds the existing
changed/new-only copy core with the prior verified destination proof despite
the intentional promotion staling transition. Exact sync publishes a new
ordinary verified deployment row and, in the same database transaction,
permanently consumes the handoff. Any earlier deterministic failure remains
reserved and unconsumed; mutation ambiguity remains reserved, unconsumed, and
reconciliation-required rather than becoming reusable. The same container
starts and uses normal readiness; no recreate, enable mutation,
shell, or arbitrary JSON-RPC occurs.

Inventory is authoritative for ID, promoted version, supported type, and exact
enabled preservation. Ten seconds after readiness, the broker correlates at
most 1 MiB of new data across append or normal `kodi.log` to `kodi.old.log`
rotation. Correlation ambiguity is `incomplete`. At most twenty sanitized
512-byte target snippets and 8 KiB total reach Web status. The complete
attributable raw buffer, bounded by the 1 MiB acquisition ceiling, is decoded
and deterministically redacted before control normalization, the 40 KiB
retained-evidence cut, and public output truncation, so truncation cannot expose
a token fragment that escaped matching. This covers common Bearer,
key/token/password,
URL-userinfo, and obvious token-prefix forms but is not general DLP. Raw bytes
are transient inside the private broker boundary; retained evidence and normal
DTO/history surfaces contain only redacted snippets. Target-correlated
Python/import/dependency/service failures fail verification; unrelated
DBus/VDPAU/Zeroconf warnings are counted separately. Logs never substitute for
inventory evidence.

Migration `0032_promotion_verification` stores stage markers, separate sync,
reload, inventory and log outcomes, single-use handoff binding, bounded counts,
a separate private bounded-snippet evidence row, and verification coordination
kinds. Filesystem or lifecycle
uncertainty after mutation is reconciliation-required and does not retry or
roll back the already promoted source. Canonical patch-back is complete; Phase
9 cleanup/abandon/retention remains separate work. MCP exposure remains its
later Phase 11/12 milestone and is not a Phase 9 completion blocker.

## Phase 9 explicit workspace abandonment and byte cleanup

Slice 5 completes D-0210 without conflating lifecycle with retained storage.
Ready workspaces may be explicitly abandoned only while promotion planning and
execution are inactive. Promoted workspaces remain promoted and cannot be
abandoned. Both outcomes are immutable; reconciliation-required workspaces are
protected from both actions. `AgentWorkspace.bytes_state` separately records
`present` or `cleaned`, with promoted, abandoned, and cleanup timestamps retained
for path-free list/detail projection.

Cleanup is an authenticated, confirmed, UUID-only durable operation and owns the
global-heavy lease. Eligibility requires abandoned or promoted lifecycle,
terminal creation and promotion, terminal verification for promoted workspaces,
no active plan or operation, and no reconciliation outcome. Expired leases do
not weaken those checks. There is no caller path, bulk selector, broker, Docker,
Kodi, Git, shell, root helper, source write, or automatic scheduler.

Before deletion, the operation records the no-follow device/inode identity of
the exact server-derived `agent-workspaces/<workspace-uuid>` root. A
descriptor-relative walk stays on that device, opens directories with
`O_NOFOLLOW`, and unlinks non-directory entries—including injected links,
hardlinks, FIFOs, sockets, or devices—without following them. It removes the
complete baseline and editable tree, retains the storage parent and sibling
workspaces, fsyncs deletion, and verifies exact subtree absence. A mount/device
boundary or root substitution fails closed.

Pre-marker interruption is an ordinary failure. Post-marker interruption may
resume only as the same operation against the persisted exact root identity;
absence is accepted only with that durable marker. Contradiction becomes
reconciliation-required. Successful repetition returns the one retained cleanup
operation and does no second deletion.

Migration `0033_agent_workspace_cleanup` adds independent byte state,
lifecycle timestamps, typed cleanup operations, content-free lifecycle events,
and the cleanup global-heavy kind. Workspace metadata, provenance, final
generation, mutation history, promotion plans/operations/journal/handoff,
verification and bounded log evidence, and private source-promotion backup are
not workspace bytes and are retained. V1 has no TTL, background or disk-pressure
pruning, cleanup-all, or automatic cleanup after abandonment or promotion.

Migration `0034_phase9_completion_remediation` makes the four Phase 9 live
ManagedInstance links (plan, source operation, handoff, and verification)
nullable while retaining immutable original target UUIDs and the plan's bounded
target-name snapshot. The centralized instance-deletion finalizer detaches only
terminal history. Active or reconciliation-required Phase 9 work still blocks
deletion, and workspace, source, backup, handoff, verification, and log history
survive target deletion.

**Phase 9 — Agent Working Copy: COMPLETE.** The final formal review closed Phase
9 at implementation HEAD `e25a502597b94ffa46f0710059f9a09cc0d6086b`, Alembic
head `0034_phase9_completion_remediation`, and 1770 collected tests. Mandatory
atomic verification publication, full-buffer secret redaction before retained
truncation, terminal target-history retention, source-promotion TCB disclosure,
and non-root validator hygiene are part of the completed boundary. MCP/Git
integration and the broader optional editing, execution, retention, and rollback
features remain later work rather than Phase 9 requirements. Phase 10 begins
below with the architecture-reviewed screenshot-only Slice 1 boundary.

## Phase 10 Slice 1 managed screenshots

Phase 10 is canonically **Browser remote/display**, but Slice 1 implements only
the mandatory screenshot foundation for exact Kodi 21.3 stable. The Web
administrator supplies one ManagedInstance UUID. Application status requires
the pinned release, exact healthy running container, usable Kodi readiness, and
absence of a reconciliation blocker. Capability remains distinct from this
momentary eligibility; capture never provisions or starts an instance.

The broker operation `capture_managed_kodi_screenshot` accepts only the
server-bound instance, expected container, expected RuntimeRevision, and capture
UUID. The pinned image's `x11-utils` package does not contain `xwd`, so its
implementation is a fixed isolated Python X11 `GetImage` operation against the
Xvfb `:99` root window.
Raw framebuffer data is too large for the 65,536-byte framed JSON protocol, so
the broker writes it to a capture-UUID-derived private staging file and returns
only path-free semantic metadata. Pre/post selection verifies exact labels,
revision, identity, running state, and Docker health. No generic exec or
caller-controlled process/path/display/format/timeout is present.

The unprivileged application parses only the expected bounded 1280x720 RGB
layout, converts it with the Python standard library, and validates a canonical
RGB8 PNG end to end. Slice-1 geometry is exactly 1280x720; PNG output is capped
at 8 MiB. The latest PNG is atomically placed in the private screenshot cache.
Migration `0035_managed_screenshots` persists only one current binding per live
instance plus last-attempt classification. Successful replacement publishes the
new binding before removing the old bytes. Failure never changes current
capture metadata or bytes. Missing bytes become safe unavailability without
automatic recreation.

Authenticated APIs provide visual status, CSRF/same-origin protected manual
capture, and authenticated latest-image delivery with `image/png`, `no-store`,
and `nosniff`. The instance detail page shows capability, availability, image,
UTC timestamp/server-derived age, dimensions, byte size, a manual Refresh
button, and bounded failure state. There is no automatic refresh. Centralized
instance deletion removes cache bytes and metadata; screenshots do not become
history. Bounded structured audit events retain only semantic identities,
timestamps, outcome, dimensions, and byte count.

Per-instance exclusion and a four-capture global semaphore bound observational
work. Lifecycle identity is revalidated immediately before publication. Slice 1
adds no durable operation handle, remote control, input, interactive display,
MCP, agent identity/authority, general logs, workspace exposure, source
promotion, Git, shell, or Docker surface.

## Phase 10 Slice 2 managed screenshot runtime parity

Slice 2 completed the then-required common screenshot abstraction across the
four private curated RuntimeRevisions: Kodi 19.5 revision
`51950000-0000-4000-8000-000000000005`, Kodi 20.5 revision
`52000000-0000-4000-8000-000000000005`, Kodi 21.3 revision
`3a000000-0000-4000-8000-000000000006`, and Kodi 22 Beta 2 revision
`52200000-0000-4000-8000-000000000005`. Capability resolution loads the exact
pinned revision and its immutable execution profile, then matches that closed
set. A version string, nearby revision, or lookalike profile is insufficient.

All four pinned images use the fixed non-network Xvfb `:99` root at 1280x720x24.
The broker-owned X11 program now reads the server setup's root depth, pixmap
format, image byte order, scanline padding, root visual class, bits-per-RGB and
channel masks. It accepts only TrueColor depth 24, 32 bits per pixel, 32-bit
scanline padding, RGB888 masks and a fully consistent row length. It writes a
private versioned raw-frame envelope containing those observed fields plus the
bounded framebuffer bytes. The unprivileged application independently parses
that envelope, supports the closed LSB/MSB byte-order variants, and creates the
same canonical RGB8 PNG. Unknown geometry or layout fails closed rather than
being guessed or rescaled.

Controlled sequential live validation proved all four exact revisions expose
the same 1280x720, LSB-first, TrueColor 24/32-bpp RGB888 layout. Each produced a
strictly valid, non-uniform initialized PNG, authenticated delivery, and atomic
latest-only replacement. Kodi 20.5 additionally proved that an injected refresh
failure retains the prior UUID, timestamp, metadata and bytes. No permitted
preexisting deterministic UI mutation exists, so freshness validation used two
independent captures without adding browser-remote authority; identical hashes
are expected for an unchanged static framebuffer.

There is no schema change: migration `0035_managed_screenshots`, cache,
coordination, deletion, Web routes and UI remain runtime-neutral. Slice 2 adds
no remote action, auto-refresh, interactive display, noVNC/VNC, keyboard input,
MCP, token, agent, workspace, general-log, lifecycle, shell, Git, or generic
Docker/X11/filesystem authority. The mandatory screenshot portion of Phase 10
is complete; browser remote and the optional mediated interactive display remain
separate later slices.

## Phase 10 Slice 3 fixed browser remote

Slice 3 implements D-0214, D-0215, and the remote subset of D-0218 for the four
exact curated Kodi revisions. The authenticated same-origin, CSRF-protected Web
route accepts a ManagedInstance UUID and one closed action enum. Browser code
never contacts Kodi, managed-network addresses, container ports, X11, or VNC
and has no method, params, player-ID, endpoint, timeout, key, text, path,
command, or shell authority.

`BrowserRemoteService` proves running/healthy/usable state, no reconciliation
blocker, a short per-instance `browser_remote` lease, exact revision/profile,
and unchanged container identity. It builds one fixed bounded JSON-RPC request.
Navigation maps to nine `Input.*` operations; volume/mute to fixed
`Application.SetVolume` increment/decrement and `Application.SetMute` toggle.
Player actions first use fixed `Player.GetActivePlayers`; video, audio, picture
priority and lowest-ID tie-breaking derive the player entirely server-side.

The control request is attempted once with no retry. Uncertain acknowledgement
is `remote_action_ambiguous`; Kodi rejection or an invalid operation-specific
acknowledgement is `remote_kodi_rejected`. Raw responses never escape. The Web
response contains only invocation/instance UUIDs, action, semantic result,
completion time, and a separate screenshot-refresh outcome.

Successful navigation immediately reuses `ManagedScreenshotService` while the
remote lease remains held. The fixed order is mutation lease, remote dispatch,
screenshot coordinator; screenshot capture never takes the mutation lease.
Refresh failure preserves the prior cache and remote success. Playback/volume
does not refresh because canonical V1 requires navigation refresh and capture
would add latency to rapid media controls.

The UI renders fixed controls only for a currently usable exact curated revision
and updates the image without a page reload. A per-session/per-instance
in-process token bucket enforces 10 actions/second, burst 20, before dispatch.
Buckets use monotonic activity, opportunistic 15-minute idle expiry, explicit
logout retirement, and a hard 4,096-bucket ceiling. A new key is rejected before
dispatch when the ceiling is full of non-idle buckets, so active enforcement is
not weakened. There is no migration or durable remote history.

Controlled sequential live validation proved the common mapping on Kodi 19.5,
20.5, 21.3, and 22 Beta 2. All 16 actions were accepted with no version-specific
mapping: the nine navigation actions succeeded and each caused exactly one fresh
screenshot UUID and timestamp; volume and mute succeeded; and all four
player-relative actions returned `remote_no_active_player` for the intentionally
idle fixture. PNG hashes changed for visible navigation transitions without OCR.
Each disposable instance was deleted, the managed network was left empty,
production roots remained absent, and protected fingerprints were unchanged.
Mediated interactive display remains unimplemented.

## Phase 10 Slice 4 mediated Kodi 21.3 live display

Slice 4 implements D-0217 and the display subset of D-0218 as one authenticated,
same-origin, view-only WebSocket carrying validated binary PNG frames. Capability
matches only exact RuntimeRevision `3a000000-0000-4000-8000-000000000006` and
its immutable Kodi 21.3 stable execution profile. Other curated runtimes return
`display_unsupported` even though their manual screenshot and semantic remote
capabilities remain complete. The visual projection exposes only
`display_supported`, `display_available_now`, and
`display_backend=live_screenshot_stream`.

`ManagedLiveDisplayService` binds the instance, revision, profile, and exact
managed container identity. It requires running, healthy, usable,
unreconciled state and revalidates those facts plus the authenticated server
session once per frame interval. A process-local registry admits one stream per
instance and two globally, assigns a non-credential display-session UUID,
enforces a 15-minute hard lifetime, and provides cancellation. Central mutation
reservation signals cancellation before lifecycle, reset/restore, deletion,
runtime reassignment, deployment/install/replacement, or promotion verification
proceeds. Display never holds a durable mutation lease and never causes a
lifecycle operation to wait. Once registry capacity is acquired, WebSocket
acceptance and every later exit share one cleanup scope; acceptance failure,
setup failure, normal close, stream failure, and cancellation release the slot
exactly once. Session-start audit is deferred until acceptance succeeds.

The display backend calls the existing `capture_managed_kodi_screenshot`
operation. `ManagedScreenshotService` now has one shared private capture path
that performs the broker handoff, reads the UUID-derived raw artifact, uses the
same X11 decoder and PNG encoder, strictly validates the 1280×720 RGB8 PNG, and
revalidates container identity. Durable manual refresh publishes that result as
before. Ephemeral display capture instead returns the validated bytes in memory
and always removes raw staging. It creates no screenshot row, durable PNG,
cache replacement, frame history, or per-frame audit event.

The WebSocket accepts no query options or credentials and no browser messages.
Only binary PNG travels server-to-browser. Capture, validation, one send with a
two-second timeout, and monotonic scheduling are sequential: at most one frame
is in flight, queued-frame capacity is zero, rate is at most one frame/second,
and slow work reduces the effective rate without catch-up. Logout, password
change, idle/absolute expiry, session deletion, reconciliation, lifecycle
cancellation, support/profile change, container replacement, or runtime
unavailability terminates the exact stream without retry or adoption.

The instance page continues to default to the independent latest durable
screenshot. Live display starts only by explicit action, is labeled
`Live · up to 1 fps`, leaves the existing semantic remote visible, and restores
the latest screenshot on stop/error. The frame has no keyboard focus, click, or
pointer behavior. Remote actions continue through the existing authenticated
HTTP route; navigation keeps its one durable post-action screenshot refresh and
later live frames reflect the changed Kodi framebuffer.

Session-level audit records only bounded UUIDs, Web/local-admin markers,
timestamps, safe end reason, frame count, and aggregate bytes. There is no
migration, new broker operation, VNC/noVNC, keyboard/pointer/text input, image or
runtime rebuild, MCP/token/agent authority, general log surface, higher-rate
video, or display parity beyond Kodi 21.3. With four-runtime screenshots,
four-runtime semantic remote, and this mediated display path implemented, the
historical Phase 10 scope reached implementation completion before formal review.

## Phase 10 formal completion

**Phase 10 — Browser remote/display: COMPLETE.** The final formal completion
review closed Phase 10 at implementation checkpoint
`9821463b22c1d03a619571455f24e22853c0134e`, Alembic head
`0035_managed_screenshots`, and 1884 collected tests. Managed screenshots and
the closed semantic browser remote are live-proven across Kodi 19.5, 20.5,
21.3, and 22 Beta 2. Exact curated Kodi 21.3 additionally provides the required
explicit, view-only, same-origin mediated live-display path.

The completed boundary includes a monotonic 15-minute idle TTL and hard
4,096-entry ceiling for session-plus-instance remote rate buckets, plus
exception-safe display capacity from acquisition through WebSocket acceptance
and teardown. The browser cannot reach Kodi JSON-RPC, X11, VNC, or a container
display directly; cannot choose Kodi methods, parameters, players, screenshot
commands, paths, display backends, rates, formats, or timeouts; and cannot send
keyboard, pointer, text, or control messages over the display WebSocket. Live
frames are validated PNG bytes held only in memory after private raw staging is
removed, and they neither queue nor alter the durable latest-screenshot cache.

Optional future visual features remain non-blocking: approximately three-second
screenshot auto-refresh, keyboard/full-text input, live-display parity for
additional runtimes, VNC/noVNC, and higher-frame-rate video. MCP transport,
tokens, client/agent identity, target selection, schemas/tools, and workspace
exposure remain Phase 11/12 work and were not introduced by Phase 10.

## Phase 11 Slice 1 modern authenticated read-only MCP foundation

Kodi Lab now hosts exact POST `/mcp` as an ASGI route in the existing FastAPI
lifespan and listener. The outer MCP adapter admits only protocol
`2026-07-28`, JSON request bodies up to 64 KiB, a valid Bearer credential, and
bounded request/concurrency capacity before entering the exact-pinned official
SDK. The SDK performs modern per-request envelope/header validation and
dispatch; Kodi Lab strips any session header defensively and creates no
transport-session or default-target state. `server/discover`, `tools/list`, and
`tools/call` are independent requests. SDK legacy auto-mode cannot bypass the
outer exact-version gate.

`mcp_administration` owns durable clients, verifier-only credentials, immutable
built-in presets, open-ended preset-permission strings, exact managed-target
grants, target preset assignments, and content-free security-administration
events. Browser routes are authenticated Web-admin-only mutations protected by
the existing Host, Origin, session, and CSRF controls. Token plaintext exists
only in the issue/rotation response and transient page DOM; list/detail and a
reload cannot recover it.

The transport-neutral MCP registry is static server code. Every definition
owns permission, effect, target-class eligibility, capability/state gates, rate
class, adapter identity, production eligibility, and target-scope metadata.
`McpAuthorizationService` recomputes durable authority and invokes an adapter
only after the full intersection passes. Consequently a later tool normally
adds one approved Kodi Lab service, compact schema, registry definition,
bounded output/error mapping, and tests; it does not add authentication,
transport, grant, or preset architecture.

The only adapters are `target_list` and `target_status`. Both call the existing
`ManagedRuntimeStatusService`; neither imports Docker, broker, X11, raw Kodi
HTTP/JSON-RPC, or host filesystem code. Discovery is private/immediately stale,
lexical, and filtered only by target-independent client permission. Target
grant/policy/capability/current-state checks occur at call time.

Current target grants and policy assignments reference `managed_instances`,
which deliberately makes unsupported external classes unrepresentable in
Slice 1. The existing `targets` table is already the stable supertype. Phase 13
can rebuild those association foreign keys to `targets.id`, retain every
existing managed UUID, add external-development subtype storage and authority
providers, and leave all MCP client/credential/preset identities unchanged.
Phase 14 can add external-production subtype and production-safe policy. Static
production definitions currently allow only `internal_lab`, and class is never
sufficient without an exact grant and both preset sides.

Structured per-call logs contain only client/credential/tool/optional target
UUIDs, timestamps, and a safe outcome. Durable administration events contain
only bounded semantic UUIDs and event kinds. Tokens, hashes, cookies, arbitrary
arguments/text, file/image content, raw Kodi data, endpoints, and paths are
excluded.

Slice 1 uses Kodi Lab MCP schema `1`, distinct from MCP protocol
`2026-07-28` and package version. It adds no stdio, `2025-11-25`
compatibility, screenshots, remote control, action receipts, lifecycle,
snapshots, logs/diagnostics, raw JSON-RPC, external targets, production
connectivity, or Phase 12 workspace/development tools. Phase 11 is not complete.

Protocol validation uses the official conformance runner pinned to
`@modelcontextprotocol/conformance@0.2.0-alpha.11`. A test-only ASGI wrapper
injects one issued bearer because that runner has no arbitrary-header option;
it does not bypass any MCP protocol/header/dispatch behavior and is not shipped
in the application package. Only Slice-1-relevant stateless, tool-list, cache,
header-routing, and DNS-rebinding checks are in scope. Fixture-only sampling,
subscription, prompt/resource, media-content, MRTR, OAuth-client, and later
catalog scenarios are reported as exclusions rather than implemented.

## Phase 11 Slice 2 canonical stdio proxy

Canonical stdio is installed as `kodi-lab-mcp-stdio`. It is an unprivileged,
ephemeral protocol adapter, not a second MCP server or authority implementation:

```text
MCP client -> stdio adapter -> authenticated loopback HTTP POST /mcp
           -> existing authentication -> authorization -> registry -> service
```

The adapter imports no Kodi Lab persistence, repository, application service,
broker, Docker, Kodi, or tool-definition module. It reads the same durable MCP
bearer from `KODI_LAB_MCP_TOKEN`, attaches it to every HTTP request, and neither
decodes authority from the token nor caches authentication or authorization.
The optional `KODI_LAB_MCP_URL` development override remains exact HTTP
loopback `/mcp`; remote forwarding, redirects, URL credentials, query tokens,
and arbitrary paths are rejected.

The public stdio wire is also exactly `2026-07-28`. Requests preserve their
modern envelope and are given only the matching HTTP routing headers needed by
the pinned SDK. There is no initialize/initialized exchange, legacy fallback,
`Mcp-Session-Id`, GET stream, selected/default target, or transport session.
Official pinned clients prove `server/discover`, `tools/list`, `target_list`,
and `target_status` through the subprocess path. HTTP remains the source of all
tool schemas, ordering, bounded tool results, and authorization errors.

Input framing is newline-delimited and bounded to the HTTP 64 KiB request
limit before JSON parsing. Four request workers consume an eight-item
backpressured queue and correlate replies by JSON-RPC ID. This small process
safety bound does not replace HTTP per-client/global admission. EOF cancels the
task group and active HTTP calls; no daemon, child, durable state, or background
process survives.

The server does not claim a distinct `mcp_stdio_proxy` audit classification:
there is no authenticated server-derived channel for it in this topology, and
a caller header would be spoofable. Existing server audit remains permission
neutral. Transport type does not imply internal-lab, external-development, or
external-production target class.

The independent Slice 1 review also made unknown well-formed credentials run
the constant-time digest comparison primitive against a dummy verifier and
enforced registry target/global scope metadata in common authorization. No
migration was added. Custom-preset creation remains deferred and is still a
Phase 11 completion requirement; the built-in Production Remote Kodi preset
remains unassignable and empty. Phase 11 remains partial.

## Phase 11 Slice 3 read-only target observation

The production registry now contains exactly lexical `addon_list`,
`screenshot_capture`, `target_list`, and `target_status`. Both new tools pass
through the same durable bearer, enabled-client, preset, exact grant, target
policy, static registry, target-class, capability and reconciliation-state
intersection. Discovery remains target-independent: `target.inspect` reveals
the inventory, target and screenshot tools. External screenshots additionally
require Allow screenshots set to On; no visual permission or scope is required.
Grants, target policy, exact runtime capability and state remain
invocation-time authority.

`addon_list` calls `ManagedInstanceAddonInventoryService`; the MCP adapter does
not construct Kodi JSON-RPC. It exposes only bounded add-on ID, name, version,
Kodi type, enabled state and trustworthy service-derived provenance class/status.
It defaults to 50 items, caps at 100, preserves deterministic service ordering,
uses the public semantic add-on ID as its cursor, and rejects a structured page
over 64 KiB with `response_too_large`. Paths, install directories, repository
URLs, package caches, raw Kodi documents, internal IDs and provenance inference
from paths remain absent.

`screenshot_capture` calls `ManagedScreenshotService.capture_image`, which is
the existing durable Phase 10 capture path: one capture attempt, the same exact
curated four-runtime capability check, per-instance exclusion, four-capture
global bound, private raw staging, strict PNG validation, atomic latest-cache
publication and old-cache removal. The added result form retains an in-memory
reference to the exact validated PNG published by that successful capture; it
does not reread a racy latest pointer or make an MCP-specific copy. Failure
retains the prior latest screenshot. MCP returns official SDK `ImageContent`
with exact `image/png` plus target/capture UUID, capture time, dimensions, MIME
type and byte size. No image, base64, hash, URL, path or broker identity enters
MCP audit output.

The 64 KiB bound remains an inbound request and ordinary structured-result
bound, not an image-response bound. Validated PNG bytes remain capped at 8 MiB;
the stdio proxy admits only the corresponding base64 maximum plus a fixed 64 KiB
JSON/metadata envelope (11,250,348 bytes). It incrementally reads the HTTP
response to that cap, keeps four active workers and an eight-request
backpressured input queue, serializes stdout writes behind a lock, and waits for
pipe backpressure. There is no unbounded response queue, temp image file, token
exposure or stdio-side screenshot authority.

Migration `0037_mcp_observation_permissions` adds `target.visual` to Add-on
Development, Read-only Inspection and Full Lab Control. All three retain
`target.inspect`; `target.control` is not yet recognized. Production Remote Kodi
remains empty and unassignable. Downgrade removes only the three deterministic
rows and refuses if an assigned client or target policy would lose visual
authority. Phase 11 remains partial: semantic remote control and durable action
receipts, custom presets, the compatibility decision, final client/conformance
matrix and formal closeout remain.

## Phase 11 Slice 4 replay-safe semantic remote control

The production registry now contains exactly lexical `addon_list`,
`remote_action`, `screenshot_capture`, `target_list`, and `target_status`.
`remote_action` is target-scoped, mutating, internal-lab-only, not
production-eligible, and requires `target.control`, exact grant and target
policy, the exact curated semantic-remote capability, running/ready state, and
no reconciliation blocker. Discovery remains target-independent: only clients
whose current preset contains `target.control` see the tool.

The strict input is exactly client-generated UUID `request_id`, explicit
`target_id`, and the existing `BrowserRemoteAction` enum. The MCP layer does not
define a second action vocabulary or accept Kodi methods, parameters, players,
endpoints, text, keys, paths, or timeouts. `BrowserRemoteService` now accepts a
server-created `RemoteActorContext` for Web local administrator or durable MCP
client UUID. Request JSON cannot provide actor identity. The service still owns
runtime proof, mutation coordination, fixed mappings, server-derived active
player selection, one-dispatch/no-retry transport behavior, and exactly one
durable screenshot refresh after a successful navigation action.

Migration `0038_mcp_remote_control` adds `target.control` only to Add-on
Development and Full Lab Control. Read-only Inspection retains inspection and
visual authority only. Production Remote Kodi remains empty and unassignable.
The migration also creates `mcp_remote_action_receipts`, whose UUID primary key
is the invocation identity and whose durable uniqueness is `(client_id,
request_id)`. It stores client, credential-at-first-attempt, target, request,
closed action, timestamps, `pending|completed|ambiguous`, a bounded safe result,
and bounded screenshot-refresh UUID/time/classification. It has deliberately no
client, credential, or target foreign key: deletion preserves replay history,
and a new target UUID cannot inherit old authority. It stores no token, prompt,
arbitrary text, raw Kodi document, pixel/path, endpoint, container, network, or
transport state.

Every call first re-evaluates current authentication and the complete target
authority intersection. A new key is committed `pending` in a short SQLite
transaction before rate admission and before Kodi work. The transaction ends;
the shared 10 actions/second, burst-20 limiter then uses server-derived MCP
client plus target. A second short transaction records the terminal semantic
result. No SQLite transaction spans broker, Kodi, network, coordination, or
screenshot work. A completed exact duplicate returns its stored result without
rate consumption, screenshot refresh, or Kodi dispatch. A pending or ambiguous
duplicate returns `remote_action_ambiguous`; parameter mismatch returns
`request_id_conflict`. Credential rotation does not open a new namespace because
the durable client UUID is primary replay identity.

The crash window is intentionally fail-closed. If the process stops after the
receipt commit and before terminal publication, restart observes `pending` and
never dispatches again. Stable pre-dispatch and acknowledged remote errors are
stored as completed classifications and replayed; uncertain dispatch is stored
ambiguous. An unexpected result-publication failure leaves `pending`. Concurrent
claimants are serialized by the database uniqueness constraint: exactly one may
enter rate admission and the remote service.

Coherent completed receipts are retained for 30 days. Opportunistic claim-time
cleanup removes only those terminal rows after the fixed window; pending or
ambiguous rows remain protected because age cannot prove that dispatch did not
occur. A hard ceiling of 10,000 rows per client and 100,000 globally rejects new
work as `remote_action_receipt_capacity` rather than dispatching without
protection. There is no cleanup daemon and neither MCP nor Web exposes receipt
deletion or a manual replay button.

HTTP and stdio share the same `/mcp` authority, database, client namespace, and
receipt service. Direct deterministic proof covers response-loss replay,
pending/ambiguous restart, concurrent identical and conflicting requests, and
both HTTP-first/stdio-duplicate and stdio-first/HTTP-duplicate directions with
explicit adapter dispatch counts. Phase 11 remains **PARTIAL**: custom presets,
the `2025-11-25` compatibility decision/implementation, final client and
conformance matrix, and formal closeout remain.

## Phase 11 Slice 5 presets and bounded compatibility

Custom presets are clone-only immutable permission snapshots. Web
administration supplies a trimmed 1–120 character unique display name and one
active immutable built-in UUID; the application creates a new random preset
UUID and copies only the built-in's server-known permission rows in one
transaction. The inactive Production Remote Kodi preset cannot be used as a
template. No endpoint can rename, delete, convert, or edit permission rows.
Later built-in permissions therefore do not silently broaden an older clone.
The existing `builtin`, `assignable`, permission, assignment, and content-free
event schema is sufficient, so Alembic remains `0038_mcp_remote_control`.

Custom presets use the existing client and internal-target assignment paths.
Authentication reloads the client preset and its permissions on every request;
target policy, exact grant, class, capability, state, and reconciliation proof
remain invocation-time checks. Reassignment records bounded unassignment and
assignment events containing UUIDs only. Creation records `preset_created` and
never stores form payloads. Custom rename, permission editing, and deletion are
deferred; there is no fallback preset.

Exact legacy `2025-11-25` is enabled only on authenticated stateless HTTP. The
same official SDK ASGI application runs both eras with `stateless_http=True`.
An initial headerless request selects legacy only when its valid JSON-RPC
initialize envelope explicitly offers `2025-11-25`; every later legacy request
carries that exact header. Explicit modern, explicit legacy, unsupported, and
malformed requests have disjoint deterministic handling. Modern malformed
traffic is never retried as legacy. `Mcp-Session-Id` is rejected and stripped,
and no negotiated target, identity, authority, or protocol session is stored.

Both eras enter the same bearer verifier, peer-keyed authentication-failure
limiter, client-keyed request limiter, client/global concurrency limiter,
principal context, registry, authorization service, tool schemas, adapters,
replay receipt namespace, and privacy mapping. Protocol revision is not an
authorization input. Canonical stdio stays exact modern `2026-07-28`; supporting
a handshake-era stdio client would require negotiation state in the proxy and
is not a V1 requirement. There is no second legacy stdio server.

The final matrix uses official Python SDK `mcp==2.1.1` for pinned modern,
modern auto-discovery, canonical stdio, and pinned legacy HTTP. OpenCode
`1.14.39` connects over legacy HTTP with no session identifier and receives its
currently authorized catalog; its legacy stdio handshake is intentionally
unsupported. Codex CLI `0.154.0` is tested but incompatible because it offers
unapproved `2025-06-18` over HTTP and performs a handshake over the modern-only
stdio proxy. No compatibility is claimed for untested Claude, Cline, LM Studio,
Open WebUI, or similar clients.

Official conformance runner `@modelcontextprotocol/conformance@0.2.0-alpha.11`
passes modern tools-list, DNS protection, and all header-validation checks, plus
the applicable tool-cache checks. Modern stateless passes 23/25; the two
remaining checks require the runner-only `test_missing_capability` diagnostic
tool. Cache failures are only unimplemented prompt/resource surfaces. Exact
legacy initialize, ping, tools-list, and DNS scenarios all pass. Fixture-only
tool-call names, prompts, resources, subscriptions, sampling, elicitation,
audio/embedded content, OAuth, tasks, and MRTR remain explicit exclusions, not
production defects or reasons to add tools.

The production registry remains exactly lexical `addon_list`, `remote_action`,
`screenshot_capture`, `target_list`, and `target_status`. Slice 5 adds no Kodi,
broker, Docker, lifecycle, filesystem, raw JSON-RPC, external-target, or Phase
12 authority. Phase 11 is **implementation-complete pending formal review**;
formal completion remains a separate independent task.

## Phase 11 formal completion

**Phase 11 — MCP core: COMPLETE.** Independent review closed the phase against
the canonical V1 boundary at implementation checkpoint
`3faeeb808ca1a86ab5b1a8a0038827fe9b76b57a`, Alembic head
`0038_mcp_remote_control`, and 1,928 collected tests. The prior Slice 5 status
above remains a historical checkpoint rather than the current project state.

The accepted protocol boundary is primary stateless `2026-07-28` over the
existing loopback HTTP listener and canonical modern-only stdio, plus exact
bounded stateless `2025-11-25` HTTP compatibility. Both revisions and both
transports share durable bearer identity, verifier-only credentials, preset and
grant policy, registry authorization, limits, privacy mapping and replay
receipts. Production discovery remains the five-tool catalog, including native
bounded screenshots and replay-safe semantic remote control.

Codex CLI `0.154.0` remains outside the supported two-revision boundary;
OpenCode `1.14.39` has only retained legacy-HTTP connection and authorized
discovery evidence. Phase 12 workflows, external and production target support,
broad diagnostics, and later Kodi tools remain later-phase work.

## Phase 12 Slice 1 MCP development inspection foundation

Phase 12 begins additively without changing the completed Phase 11 protocol,
transport, bearer, preset, admission, registry, replay, or five-tool behavior.
Migration `0039_mcp_development_inspection` adds `workspace.inspect` only to
Add-on Development and Full Lab Control, exact client-to-DevelopmentSource
grants, and single-owner client-to-AgentWorkspace bindings. Existing custom
presets remain snapshots. Read-only Inspection and Production Remote Kodi do not
gain source-code access.

The common authorization service resolves current client permission, exact
source grant, exact owner binding, and binding/workspace source consistency
before a development adapter runs. Revocation therefore denies an otherwise
durable binding on the next request; restoring the grant restores access when
the other conditions remain valid. Credential rotation preserves client
ownership and client disable denies access without deleting binding or bytes.

Four service-backed read-only tools extend the static registry:
`development_source_list`, `workspace_status`, `workspace_tree`, and
`workspace_read`. Source discovery projects persisted path-free registration
metadata without traversal. Status is durable-state-only. Tree/read call the
authoritative Phase 9 service and inherit exact path, descriptor-relative
no-follow, single-link regular-file, UTF-8, 2 MiB file, and integrity-state
rules. Development results are below 48 KiB; tree is non-recursive and at most
200 entries.

The tools share a bounded 10 request/second, burst-20 client-keyed rate class
beneath existing MCP request/concurrency admission and work identically over
modern HTTP, modern stdio, and legacy HTTP. Audit is content-free. The catalog
is now exactly nine lexical tools. Phase 12 remains **PARTIAL**: creation,
editing/CAS, validation, quota/retention, deployment, execution, and promotion
request remain later slices.

## Phase 12 Slice 2 MCP workspace creation and editing

Migration `0040_mcp_workspace_mutation` adds `workspace.edit` only to Add-on
Development and Full Lab Control and adds one bounded
`mcp_development_requests` replay table. Existing custom presets remain
creation-time snapshots. Read-only Inspection and Production Remote Kodi remain
unchanged. Two registry additions produce the exact eleven-tool catalog:
`workspace_create` and `workspace_edit`.

Creation accepts only client-generated request UUID and Web-registered source
UUID. Current enabled client, permission, exact source grant, supported
`local_directory` type, and quota are checked without target authority. The
Phase 9 allocation is extended by a persistence-only transaction hook: one
SQLite immediate transaction creates the workspace, durable creation operation,
global-heavy reservation, `mcp_created` binding, and client/request/operation
mapping. Executor submission occurs only after commit. The workspace is never
visible unowned, and restart between commit and submission leaves exactly one
queued operation for normal startup recovery.

The mapping is unique by `(client_uuid, request_uuid, operation_kind)`, contains
no arbitrary JSON, path, locator, or body, and binds the source through a
normalized SHA-256 fingerprint. Exact duplicate calls return the same workspace
and operation with current state; parameter conflict fails. Thirty-day
opportunistic request-key expiry plus 10,000-per-client and 100,000-global caps
bound the replay index. These bounds do not delete workspace bytes.

Quota counts every bound workspace whose byte state remains present, regardless
of whether the binding was Web-created or MCP-created and regardless of
creating, ready, promoted, abandoned, or reconciliation-required lifecycle.
Limits are four/client, 32/global, and one creating/client. Count and insert run
under the same immediate database write transaction; there is no eviction or
process-local-only reservation.

`workspace_edit` is a flat strict operation discriminator. Create/replace carry
one content field; exact patch carries exact expected and replacement text.
Aggregate text is at most 48 KiB and encoded arguments are conservatively capped
below the MCP 64 KiB body limit. Authorization requires current client,
`workspace.edit`, exact binding, current source grant, source agreement, present
ready state, and exact generation. No target participates.

The adapter invokes only Phase 9 create/replace/exact-patch methods. Existing
path parsing, descriptor-relative no-follow opens, regular-file/UTF-8 checks,
existing-parent requirement, VCS rejection, complete pre/post recapture,
same-directory atomic publication, exact rollback, reconciliation fallback, and
database generation CAS remain unchanged. One process-active edit per workspace
and the Phase 9 cross-process file lock ensure only one same-generation edit can
publish. The loser receives `workspace_generation_conflict`.

Mutation audit remains content-free and path-free. Edits use a client-keyed
two/second burst-four bounded rate class; creation is bounded by request mapping,
quota and the existing global-heavy coordinator. Modern HTTP, modern stdio and
legacy HTTP use the same schemas/services and client namespace. Slice 2 adds no
explicit validation, workspace cleanup/retention automation, deployment,
execution, promotion request, Kodi, broker, Docker, shell, Git, raw filesystem,
external target or production target authority. Phase 12 remains **PARTIAL**.

## Phase 12 Slice 3 structural validation and workspace retention

At the Slice 3 checkpoint, migration
`0041_mcp_workspace_validation_retention` added only durable
`mcp_clients.disabled_at` timing and content-free system retention audit events.
Validation evidence was synchronous and deliberately not persisted in that
slice; Slice 4 later adds the minimal latest successful eligibility row.
`workspace_validate` requires `workspace.inspect`, exact ownership, the current
source grant, byte-present ready state, and exact `expected_generation`; no
target grant participates. Its schema has only workspace UUID and generation.

The unprivileged Phase 9 workspace service remains the filesystem authority. It
recaptures baseline/current trees under shared workspace coordination, checks
durable identities, strict UTF-8 changes, authoritative `addon.xml` parsing,
baseline/current ID, version and extension types, and derives deterministic
added/modified relative paths. Deletion, binary change, type/mode transition,
unsafe objects, malformed or missing `addon.xml`, and unexplained digest drift
fail closed. Results contain no content, source locator, absolute path or raw
error, expose at most 64 relative changed paths, and remain below 48 KiB.
Validation is observational MCP authority, with one active call/client, one per
workspace, and two globally; it adds no edit, test, command or execution power.

Retention is system/Web-admin policy, never MCP permission. MCP-owned abandoned
or safely terminal promoted workspaces become eligible for the existing Phase 9
cleanup service after seven days. A disabled client's ready workspaces remain
quarantined for 30 days, then use the existing safe abandonment transition and
retain the ordinary seven-day byte grace. Re-enable clears `disabled_at` and
immediately restores active ready-workspace retention. Enabled-client ready,
creating, reconciliation-required, ambiguous promotion/verification and failed
cleanup states are retained for administrator attention.

An opportunistic application-activity sweep inspects at most 32 candidates,
performs at most two lifecycle transitions and queues at most two cleanups. It
uses deterministic UUID cursor ordering, rechecks classifications immediately,
shares Phase 9 workspace coordination with edit/validation, and submits only to
the existing cleanup executor. Cleaned bytes stop consuming present-byte quota;
bindings, history and 30-day request-ID retention remain. The exact twelve-tool
lexical catalog is shared by modern HTTP, modern stdio and legacy HTTP. Phase 12
remains **PARTIAL**: deployment, fixed execution and promotion request/human
approval integration are not implemented.

## Phase 12 Slice 4 exact-generation target development loop

Migration `0042_mcp_workspace_deployment_execution` extends the ordinary MCP
authority database with two permissions, latest successful workspace validation
evidence, semantic deployment/execution operations and two operation kinds in
the existing client request map. The data model deliberately contains no host
or container path, raw response, log, directory entry, file content or
container identifier.

The application service, not the transport, is the deployment authority. It
intersects current workspace/source identity with an exact internal disposable
target and its matching DevelopmentSource attachment. Eligibility requires
same-generation structural validation and either a verified canonical source
copy for the exact runtime/container or a prior successful workspace copy that
is still anchored to that canonical container evidence. Exact add-on ID is
stable; generation never floats.

Deployment reserves managed-target, workspace and global-heavy coordination,
then calls only two narrow broker semantics: copy the exact persisted workspace
generation to the server-derived attached-source destination, and verify that
completed workspace deployment's destination provenance. The existing Phase 8
copy engine retains stopped-only, no-follow, ownership, manifest and
overwrite/add behavior; no deletion of destination-only members occurs. MCP
cannot select either broker operation or any argument beneath the four semantic
tool inputs.

The fixed choreography is claim, recheck, mutation marker, stop, sync marker,
copy/readback, start, readiness, enabled inventory ID/version check and terminal
evidence. Unknown state after mutation is durable reconciliation-required and
best-effort stopped; it is not automatically replayed. Sync uncertainty marks
canonical source-copy confidence unknown. A workspace sync that changes bytes
makes that source confidence stale; an exact unchanged readback leaves it intact.
Stale copy confidence can be reaffirmed by stopped-target Copy/Sync only when
the broker freshly proves the complete retained destination and unchanged
source, with no destination write.

Execution composes only from successful deployment evidence. Fresh ready
runtime, enabled exact ID/version inventory and exact destination provenance are
checked before the existing copied Python video-plugin smoke adapter performs
one fixed directory invocation. A dispatch marker supplies conservative
at-most-once restart behavior. Results expose classification and at most one
item count, not media metadata or raw JSON.

Modern HTTP, modern stdio and bounded legacy HTTP enter one authorization,
service and replay namespace. Current deployment or unresolved operations block
automatic workspace cleanup. Existing workspace status and Web client binding
views show bounded latest validation/deployment/execution state, while Web
retains recovery authority. The exact fourteen-tool catalog still has no
promotion request, general test runner, repository publication, production or
external development target, generic add-on execution, raw JSON-RPC, shell,
Git or Docker surface.

## Phase 12 Slice 5 replay-safe promotion request and human review

Migration `0043_mcp_promotion_request` adds only
`development.request_promotion`, the `promotion_request` operation kind, and a
bounded optional MCP-origin link on the existing Phase 9 promotion plan. It
creates no second plan, apply, replay or verification table. Add-on Development
and Full Lab Control gain the permission; existing custom snapshots and the
read-only/production presets do not.

The tool accepts exactly request, workspace, expected-generation and target
UUIDs. Current authorization intersects enabled client, permission, exact
workspace owner, current source and target grants, internal-disposable target
policy and ready/reconciled target state. Preparation then requires present
ready bytes, exact successful structural validation, exact successful workspace
deployment and exact successful fixed execution for that generation/target.
Source, add-on identity/version and the complete changed-file summary are
server-derived.

The adapter calls the Phase 9 `AgentWorkspacePromotionService.prepare`
boundary. That service remains authoritative for complete change derivation,
conflict detection, source capture, expiry and active-plan uniqueness. The
request map and preparing plan commit together. Exact cross-transport replay
returns the same plan/current state; changed parameters conflict. A durable
mapping whose plan remains in the post-claim preparing state is ambiguous and
never causes another preparation. Active-plan request mappings survive the
ordinary 30-day pruning horizon.

One shared bounded, DB-only pruner applies to all four development mutation
kinds. It deletes expired mappings only when the exact creation, deployment,
execution, or complete review/apply/verification workflow is provably terminal
and replay-safe. Unknown, marker-bearing, ambiguous, active,
reconciliation-required, missing, or inconsistent state is retained and
continues counting toward request capacity.

The proof is deliberately field-complete: contradictory deployment lifecycle,
sync, inventory or digest markers; contradictory execution dispatch,
classification, result or count markers; and inconsistent creation or
promotion/apply/handoff/verification relationships all retain replay identity.
Promotion journal rows are authoritative source-mutation evidence: only an exact
all-`not_attempted` journal can prove pre-application failure, and successful
application requires an exact all-`applied` journal. Missing, extra, mismatched,
rolled-back or uncertain evidence retains identity.
Dependent promotion references are answered by a scalar SQL existence predicate
per candidate rather than loading historical plans. Thus the 256-candidate
outer bound also has finite query and application-object bounds under arbitrary
historical promotion fanout. The same consistency and bounded-reference rules
govern unreferenced terminal deployment/execution history cleanup.

MCP receives only semantic UUIDs, generation, counts, candidate version,
review/expiry and readiness/conflict classifications. Existing Web review
renders the complete exact diff and now identifies the originating client plus
validation/deployment/execution evidence. Approval and confirmed rejection are
session-authenticated, same-origin, CSRF-protected Web administrator actions;
MCP bearer authentication is not accepted there and the MCP registry has no
approval tool.

Client disable or source/target grant revocation immediately removes subsequent
MCP authority and status visibility without erasing the plan. It does not make
the human decision. Web may still inspect/reject and may approve only after the
ordinary exact Phase 9 source/workspace/target/evidence and source-conflict
recheck. The existing backup, atomic apply, rollback, target synchronization,
durable handoff and mandatory verification child remain unchanged. Source apply
success and later verification failure/incompleteness remain distinct durable
facts.

`workspace_status` exposes only bounded latest plan/review, promotion operation,
verification child and final semantic classification. Pending plans and
promotion/verification work retain workspace bytes. New preparation admission
is two per client per ten minutes with bounded keys and one active plan per
workspace. Modern HTTP, modern stdio and bounded legacy HTTP share the exact
fifteen-tool lexical catalog and replay state. Phase 12 is
**IMPLEMENTATION-COMPLETE PENDING FORMAL REVIEW**; this checkpoint does not
declare formal Phase 12 completion and adds no Git, repository, shell, generic
execution, external-target or production-target authority.

## Phase 12 formal completion

**Phase 12 — MCP development workflows: COMPLETE.** Independent review closed
the canonical V1 phase at implementation checkpoint
`dc6f7857b222aff31467222e8d9eff8b96df6328`, Alembic head
`0043_mcp_promotion_request`, and 2,020 collected tests. The Slice 1–5 status
statements above remain historical checkpoints.

The accepted design combines exact Web-managed source grants, one durable MCP
client owner per workspace, Phase 9 no-follow path authority, atomic replay-safe
creation, generation-CAS editing, closed validation, conservative bounded
retention, exact internal-disposable deployment, fixed copied video-plugin
execution, and MCP-only preparation of Web-reviewed Phase 9 promotion. Web human
approval, source-conflict recheck, source apply, handoff and mandatory
verification remain the sole canonical completion path.

D-0277 through D-0279 close replay-retention risk with one bounded central
pruner, coherent complete terminal evidence, bounded scalar historical-plan
references, and exact promotion-journal predicates. Applied, rolled-back,
uncertain, missing, extra, mismatched or otherwise contradictory source-mutation
evidence retains identity; only coherent all-`not_attempted` pre-application
failure or coherent all-`applied` terminal success may expire. Protected rows
remain inside the request caps and are never deleted to recover capacity.

The production registry is the exact fifteen-tool catalog documented in the
Phase 12 record and preserves the completed Phase 11 identity, transport,
permission, grant, registry and replay core. There is still no shell, Git,
repository/ZIP publication, arbitrary filesystem/test/command, generic
JSON-RPC/add-on execution, Docker/raw-broker, external-development target or
production-target authority. Phase 13 begins with external-development-target
architecture review, not implementation or production testing.

## Phase 13 Slice 1 external-development boundary

External Kodi registrations reuse `targets.id` and have exactly one
`external_kodi_targets` subtype row. The target type constraint admits only
`managed` and `external_development`; production is structurally absent. The
subtype separates disabled/enabled/deactivated administration,
unverified/verified/re-verification/identity-mismatch trust, and current
reachability/authentication/capability observation. Append-only bounded probe
observations and semantic events remain distinct from current projection.

Only authenticated Web administrators cross this boundary. Registration,
endpoint and credential changes, fixed read-only probe, exact observation
confirmation, enable/disable and durable deactivation are same-origin and
CSRF-protected. The MCP registry remains the exact fifteen tools and all
existing target adapters and grant/policy administration remain managed-only.

Slice 1 accepts canonical IP literals, not URLs or hostnames. Private RFC1918
IPv4 is allowed except the managed-lab network; IPv6 is allowed only inside
operator-configured ULA prefixes. Server-configured ports default to `8080`.
Loopback is unavailable unless an explicit test setting is enabled. The
verifier constructs the scheme and `/jsonrpc`, connects directly with no
ambient proxy, follows no redirects, and makes only bounded fixed read-only
calls. HTTPS uses normal CA and IP-name validation; there is no `verify=false`
or self-signed pin path in this slice.

Username/password credentials are AES-256-GCM files below the protected data
root, keyed by explicit deployment configuration. Database state holds only a
random opaque UUID reference and key-version-bound ciphertext metadata remains
outside SQLite. No-auth LAN mode is explicit. Password authentication over HTTP
is displayed with a warning because it is transport-visible on that LAN.

## Phase 13 Slice 2 external semantic target adapters

MCP target authorization now resolves one semantic `KodiTargetAdapterService`
after current client permission, exact common target grant and target preset
policy checks. Managed UUIDs select the existing runtime-status, inventory and
browser-remote services. External-development UUIDs select the fixed native
adapter only when the subtype is enabled, verified, not mismatched or awaiting
re-verification, the current structured endpoint still matches confirmed
address evidence, and the required capability is present in both configured
and verified sets.

The registry widens only `target_list`, `target_status`, `addon_list` and
`remote_action` to external development. Discovery uses confirmed stored state
and therefore does not hide a granted target solely because it is temporarily
unreachable. Status performs an on-demand Ping/application identity check;
inventory obtains current application identity and fixed paged
`Addons.GetAddons`; remote performs a fresh identity check immediately before
the existing closed semantic action mapping. There is no background polling.
All external requests construct `/jsonrpc`, ignore environment proxies, reject
redirects, use bounded body/JSON/time limits and send credentials only to the
validated IP-literal endpoint.

The verification probe establishes `addon_inventory` with one bounded
read-only inventory page. It establishes `semantic_remote` only when fixed
read-only `JSONRPC.Introspect` calls prove every method needed by the closed
action mapping. Missing methods leave the capability unverified; Kodi version
is not capability evidence. MCP never triggers capability establishment.

The Phase 11 receipt remains the remote replay authority. Its durable pending
claim precedes the fresh identity check. Current client permission, exact grant,
target policy, state and capability are re-authorized after that check and
immediately before mutation. Response loss after possible send becomes durable
ambiguity and duplicates never resend. Proven connect failure is a bounded
pre-send failure. Native work is limited to eight concurrent operations
globally and one operation per exact external target, with at most 1,024
retained target gates.

Screenshot, workspace deployment, workspace execution and promotion retain
internal managed target-class eligibility. No bridge, pairing, endpoint input,
raw JSON-RPC, lifecycle, filesystem, production or registration authority is
added to MCP. Modern HTTP, modern stdio and bounded legacy HTTP all enter the
same adapter, authorization and replay services.

## Phase 13 Slice 3 authenticated external screenshot bridge

Migration `0045_external_bridge_pairing` keeps optional bridge trust separate
from native target trust. It stores bridge lifecycle/reachability, observed and
pinned identity, opaque secret references, endpoint revision and verified
`screenshot` capability. Bounded request receipts and content-free semantic
events are separate tables. Pairing, native verification and MCP grants are
independent authorities; none implies another.

The new `service.kodi_lab_bridge` is a narrow ordinary Kodi Python add-on. On
first initialization it creates one persistent random instance UUID. Protocol
1 owns one fixed POST endpoint and only identity, capability and bounded GUI
screenshot operations plus the possession-proof pairing exchange. Its
identity includes bridge UUID, protocol, add-on ID/version, Kodi version,
closed capability and canonical build fingerprint. It exposes no generic
JSON-RPC, caller path, filesystem, log, add-on administration, deployment,
execution, restart, profile or lifecycle operation.

Web creates a random 256-bit, target/purpose-bound token with a ten-minute TTL
and returns it once. The operator enters it locally in the add-on. The bridge
first requires the Lab request to prove possession, then proves its own
possession; only then do both peers derive a long-lived secret from the token,
target, bridge and fresh nonces; the visible token is then cleared. Lab stores
only AES-GCM secret references and requires explicit administrator confirmation
of observed identity before activation. Re-pairing rotates authority;
revocation and target deactivation retire it. MCP has no bridge administration.

Separate version-labelled HMAC-SHA-256 request and response subkeys cover
canonical target/bridge identity, protocol, operation, request UUID, timestamp,
nonce, status where applicable and payload digest. Sixty-second time freshness
is combined with request/nonce uniqueness. The add-on durably caps replay
identity at 256 for 24 hours and caches four exact responses for 120 seconds.
Within that ledger, a live screenshot identity is non-evictable; protected
capacity exhaustion rejects new work. Read-only and content-addressed
deployment entries may be displaced only because their handlers independently
make exact replay idempotent and conflicting reuse fail closed. Legacy entries
without an operation classification are protected until expiry.
Lab caps screenshot receipts at 256 per target and 4,096 globally for 24 hours,
prunes only expired terminal rows and preserves pending/ambiguous identity.
Pairing is serialized per target with two global slots; screenshot capture is
serialized per target with four global slots.

`screenshot_capture` keeps its target-only schema and now permits an external-
development class. The adapter advertises `screenshot` only for an enabled,
native-verified target whose configured maximum includes it and whose bridge is
paired, reachable, identity-pinned, endpoint-current and capability-verified.
Exact MCP permission, target grant and target preset remain mandatory.
Unauthorized clients cannot distinguish pairing state. Native Slice 2 tools do
not require a bridge. Deployment, execution and promotion stay internal-only.

## Phase 13 Slice 4 bridge-backed external development

Migration `0046_external_bridge_development` keeps Phase 12 as the sole
workspace-development state machine. Its deployment evidence now has a closed
target-class union: managed operations bind exact runtime revision, while
external operations bind exact bridge, bridge request and terminal receipt.
The same workspace generation, structural validation, request map, global
heavy coordination, execution evidence and promotion request consume either
shape. No new MCP tool or input field exists.

External mutation begins with a Web-established association between one
approved DevelopmentSource and one paired external target. The association is
an exact add-on ID/version plus canonical tree digest/counts, not a version
claim. Deployment checks the baseline or last successful external deployment;
unexplained tree change marks it stale. Baseline establishment and ambiguity
reconciliation are authenticated Web operations only.
If the operator restores the target to the exact registered source, a newer
successful Web baseline supersedes older successful deployment lineage. This
timestamp ordering lets the existing Web trust ceremony recover from drift
without MCP adoption or direct state edits; only a later successful deployment
becomes the next expected tree.

The additive protocol-1 `workspace_deployment` capability is a content-addressed
transaction, not a file API. Lab sends a canonical manifest and referenced
256-KiB chunks under one authorized deployment UUID. The bridge locally derives
the destination, stages regular files, verifies hashes/descriptor, preserves
enablement, keeps one rollback tree, performs best-available directory rename,
and verifies tree plus Kodi inventory. Lab caps transfer bandwidth at 16 MiB/s
and each invocation at two hours in addition to the fixed body and concurrency
bounds. Commit-response loss is resolved only by
the durable receipt. Begin/chunk resume is idempotent and cannot activate a
partial tree; commit is not automatically repeated.

Fixed execution remains native. Native verification proves the exact
`Files.GetDirectory` method and the bridge proves current deployment bytes.
The existing Phase 12 copied-video-plugin invocation then runs behind its
pre-dispatch marker. Pre/post tree and inventory observations bind execution to
the deployment. Consequently the bridge gains no JSON-RPC or execution
mutation authority.

External Kodi may emit interpreter bytecode during that invocation even though
the exact deployed manifest contains none. Bridge readback applies the
canonical bytecode-cache exclusion only to a real, non-recursive
`__pycache__` directory whose direct children are bounded single-link regular
`.pyc` files. Links, subdirectories, other names, direct `.pyc` files and all
source-tree additions remain errors. The bridge neither reads those derived
bytes nor deletes them, and the request still supplies no path or filesystem
operation.

The authority intersection includes client/tool, workspace ownership, source
grant, target grant/policy, external-development class, enabled native identity,
paired bridge identity, configured and observed capabilities, exact generation,
successful validation and current source provenance. Target disablement,
deactivation or bridge revocation blocks new work without deleting history.
**Phase 13 — Remote targets: COMPLETE.** Independent formal review reproduced
and remediated one bridge replay-capacity defect, enforced the documented
native total deadline, and tightened screenshot hardlink rejection. Authorized
Kodi 20.5 LAN proof remains the sole live compatibility claim; deterministic
coverage supports 19.5, 20.5, 21.3 and the Kodi 22 line. Production external
targets and every external lifecycle authority remain deferred to Phase 14 or
later.

The add-on captures the full Kodi GUI with the cross-version
`TakeScreenshot(<path>,sync)` built-in. It generates the complete filename
under its fixed `special://temp/kodi-lab-bridge` namespace, performs bounded
readback and PNG normalization, and deletes the exact transient file in
`finally` before constructing the authenticated response. MCP and Lab provide
no path, filename, directory or URI. A bounded short-TTL scan touches only
strict bridge screenshot names after crash residue; it never recurses or
removes unknown files. The application authenticates response
identity/status/digest before applying the strict normalized PNG
signature/chunk/checksum/encoding/geometry/decoded-size validator and 8 MiB
maximum. External PNG bytes and native paths are not persisted. Audit holds
only UUIDs, outcome, dimensions, size and digest. An exact request UUID/nonce
retry returns the cached result or bounded replay/ambiguity and cannot perform
a second capture.

Bridge connection reuses the external IP-literal/address-class policy with a
separate allowed port, fixed path, no redirects and no ambient proxies. HTTPS
keeps normal certificate validation. HTTP HMAC prevents fabricated or modified
semantic results but does not provide confidentiality, so PNG bytes are
cleartext to LAN observers. Modern HTTP, modern stdio and bounded legacy HTTP
continue through the same registry, authorization, adapter and tool result.

## Phase 14 Slice 1 production foundation

Production is represented by the immutable `external_production` target class.
It reuses the external endpoint, encrypted credential and native-observation
subtype, while a mandatory one-to-one production policy records the independent
designation ceremony, exact confirmed observation, monotonic identity
generation, policy revision and per-target mutation suspension. Registration
creates the target, external subtype, policy and semantic event in explicit
parent-first flush order and starts disabled and unverified.

Native confirmation and production designation are distinct authenticated-Web
steps. A native observation can establish endpoint identity but cannot establish
production designation. The designation confirmation binds the administrator,
time and exact observation UUID/digest. Endpoint, credential or observed native
identity/version drift increments the production identity generation,
invalidates designation, disables the target and requires both explicit trust
steps again. Mere reachability never restores authority.

A migration-seeded singleton blocks production mutations by default and advances
a monotonic epoch on each state transition. Each production policy also carries
a deny-only target suspension. Clearing either veto grants no authority. Slice 1
has no production mutation operation, approval, bridge, screenshot, remote
action, workspace, deployment, execution or promotion surface.

One target-class veto is shared by direct MCP target authorization and indirect
workspace-target authorization. It denies `external_production` before adapter
dispatch. Consequently all fifteen existing tools remain unavailable or
non-applicable, the dormant Production Remote Kodi preset remains ineffective,
and managed plus external-development behavior is unchanged. Administration is
Web-only, uses the existing private-IP literal and protected-secret boundary,
and creates no broker operation, DNS/WAN/SSH, shell, generic filesystem, raw
JSON-RPC or lifecycle authority.

## Phase 14 Slice 2 read-only production inspection

Migration `0048_production_inspection_scopes` adds one immutable, revocable
`inspect` scope bound to client UUID, production target UUID and exact current
identity generation. It intersects with—not replaces—the ordinary target grant.
The exact immutable built-in `Production Inspection` preset carries only
`target.inspect`, is required on both client and target, and cannot be cloned.
Old-generation and revoked rows remain durable but are ineffective.

One centralized direct-target evaluator replaces the Slice 1 direct blanket
veto. It checks current credential/client, exact built-in identities and
permissions, generic grant, active current-generation scope, registry
eligibility, mandatory policy, enabled/verified native trust, confirmed
designation, confirmed-observation digest and internal coherence, plus the
configured/verified capability intersection. It evaluates stored state for
listing and both before and after each direct native read. The separate
workspace-target veto remains absolute, so production inspection cannot become
workspace, deployment, execution or promotion authority.

Only `target_list`, `target_status` and `addon_list` add
`external_production` registry eligibility. Listing is stored-only and omits
ineligible production targets without disclosing unavailable entries. Its
projection contains logical identity, trusted Kodi version, semantic
inspection readiness and a bounded tool-capability summary; process and JSON-RPC
freshness are explicitly unknown/not checked. Endpoint, port, authentication,
secret and observation material are absent.

Direct status performs exactly Ping, JSON-RPC protocol version and application
name/version reads with one-second connect, two-second response and four-second
aggregate deadlines. Inventory performs the same preamble, then fixed 64-item
`Addons.GetAddons` pages up to 2,048 records, requesting only name, version and
enabled properties plus Kodi's required ID/type response fields. MCP pagination
remains capped at 100 and the existing sub-64-KiB semantic response, raw-body,
JSON depth/node/string and path-free output bounds remain authoritative. There
is no bridge or filesystem dependency.

Live name, version or JSON-RPC protocol drift is local trust revocation only:
one bounded mismatch observation is committed, the target is disabled,
generation advances exactly once, designation is invalidated and target
mutations are suspended. Kodi is not repaired or mutated. Every successful
network result is withheld unless the post-read authority/generation evaluation
still succeeds.

Production listing admits two requests per second per client with burst two;
status one per five seconds per client-target; and inventory one per thirty
seconds per client-target. Bounded idle-expiring maps key server-derived UUIDs.
Native production work is one per target and four globally beneath the shared
eight-operation external ceiling, with immediate rejection and no queue or
server retry. Global and per-target mutation vetoes are intentionally absent
from this pure-read evaluator.

Preset, target-grant and generation-bound scope administration remains Web-only
behind the existing session, Host, Origin and CSRF controls. Modern HTTP,
modern stdio and compatibility HTTP continue through the same registry,
authorization, adapter and schemas. The catalog remains exactly fifteen;
screenshots, remote control, bridges, approvals and later Phase 14 work remain
out of scope.

## Phase 14 Slice 3 production bridge and screenshot authority

Production reuses the Phase 13 bridge v1 endpoint, possession exchange, HMAC
envelopes, protected secret store, replay ledger, GUI `TakeScreenshot` backend
and strict PNG validation. A Web-only reviewed-build registry is the provenance
root; package fingerprints embedded in source or migration data grant nothing.
The production pairing row binds exact active reviewed build, current native
identity generation, endpoint digest and an independent positive monotonic
bridge trust revision after explicit installed-target confirmation.

Native and bridge trust form two axes. Native generation drift invalidates
inspection and visual scopes, acknowledgement and pairing and retires the Lab
bridge secret. Bridge-only identity/capability/build drift advances only bridge
revision, suspends visual authority and leaves native inspection coherent.
Temporary unreachability denies screenshots without rewriting native trust.

Private HTTP acknowledgement is immutable exact history over target, native
generation, bridge revision, protocol, literal address, native/bridge ports,
endpoint digest and transport-policy revision. HTTPS uses ordinary certificate
validation. Direct connections keep redirects, DNS and ambient proxies absent;
HMAC authenticates/integrity-protects HTTP but supplies no confidentiality.

Production screenshots use ordinary inspection authorization and the individual
external preference. The current screenshot intersection is:

`credential ∩ enabled client ∩ production inspection policy ∩ exact target grant`
`∩ active inspect scope ∩ Allow screenshots On ∩ configured screenshot maximum`
`∩ current native generation ∩ current Bridge revision ∩ coherent native trust`
`∩ paired reachable reviewed Bridge ∩ verified screenshot support`
`∩ transport acknowledgement ∩ postcheck`.

Legacy Production Visual Inspection identities and visual scope history remain,
but separate visual permission/scopes are not required. Retired visual grant and
revoke administration cannot report success. Inspect revocation still blocks
screenshots and preserves dependent historical revocation records. Managed
screenshots have no preference; both external classes default Off.

Production `screenshot_capture` requires a client-scoped UUID. A durable
content-free receipt binds target and canonical parameter digest before rate or
concurrency admission. Exact replay consults current authority, then returns
the same process-memory pixels when available. Durable completion without live
pixels fails `screenshot_replay_unavailable`; pending/ambiguous identities and
protected bridge requests never become a fresh capture. New dispatch is one per
30 seconds per client-target, one production capture globally and one per
target, with immediate rejection and no queue.

Pixels cross only the authenticated bridge response and MCP response memory.
SQLite and the filesystem contain no production image, base64, thumbnail,
preview or raw response. Metadata-only audit may retain target/client/request/
bridge UUIDs, generations/revisions, dimensions, encoded size, digest, outcome
and timestamps. The existing managed durable screenshot cache and
external-development semantics are unchanged.

## Phase 14 Slice 4A constrained production navigation

Migration `0050_production_navigation` activates the exact immutable,
non-clonable Production Remote Kodi built-in as a production-only maximum with
`target.inspect`, `target.visual` and `target.control`. It extends immutable
production scopes with `navigate`, bound to current native generation and
reviewed bridge revision and effective only beside current inspect. Inspect
revocation terminates active visual and navigate dependents atomically.

The unchanged sixteen-action semantic vocabulary is classified centrally:
seven standing navigation actions, seven future approval actions and two V1-
prohibited actions. Only navigation reaches production adapter dispatch.
`remote_action` becomes the fifth production-eligible registry entry, but
registry status alone grants nothing and all transports share authorization.

New navigation intersects current credential/client, exact client and target
maximum, `target.control`, generic grant, inspect and navigate scopes, coherent
native and bridge trust, verified semantic capability, reviewed build, clear
mutation vetoes, admission, receipt/audit capacity and fresh identity. The
bridge performs one authenticated read-only identity proof as an anchor. Native
control then performs Ping, protocol and application identity, exact fixed-
method introspection, immediate durable-state reauthorization and one fixed
native send under one aggregate deadline.

The Phase 11 client/request receipt remains the replay barrier. A one-to-one
production row binds generations, revisions, policy/epoch, scopes, presets,
grant and applicable native-HTTP acknowledgement. Claim and required bounded
semantic audit commit before dispatch. Terminal replay checks current
authentication and the same enabled durable client only; pending/ambiguous work
never redispatches and protected evidence cannot be pruned into a duplicate.
Only mutually coherent completed base, binding and audit rows expire atomically
after 30 days; malformed or uncertain relationships remain capacity-consuming.

HTTP native control has separate exact immutable Web consent because bridge
HMAC does not protect native JSON-RPC and HTTP provides no transport security.
HTTPS uses normal certificate validation. New navigation is limited to two
actions/second/client-target with burst three, one in flight per target and four
globally below the eight-operation external ceiling, with no queue. Slice 4A
adds no Web dispatch, approval queue, playback/volume authority, broker action,
deployment, execution, lifecycle, shell, filesystem, SSH or arbitrary JSON-RPC.

## Phase 14 Slice 4B one-shot transient production approvals

Migration `0051_production_transient_approvals` adds immutable generic grant
UUIDs backed by a permanent one-use identity ledger, positive monotonic client
authority revision, the generation/revision-
bound `request_transient_control` scope, durable approvals and append-only
transition events, transient dispatch audit/rate state and a second closed
production receipt-binding shape. Existing navigation rows remain navigation
rows with their exact 4A fields and replay identity.

Migration `0052_production_policy_revision_binding` makes the target policy
revision one aggregate transition counter rather than a flush-order side
effect. Application publication advances it once before binding the native
row; direct native changes without that binding fail closed. Material policy
updates require the exact next revision, while a permanent high-water row
prevents deletion/recreation or SQLite conflict replacement from restoring an
earlier revision. Successful
reverification publishes the new pending observation and designation state in
one transaction without advancing the identity generation again. Application
updates use the previously read policy revision as an optimistic write
condition, so concurrent contenders cannot both claim the same next revision.

The approval is the immutable pre-dispatch intent record, while the Phase 11
receipt remains authoritative after consumption. Intent binds exact client,
initiating credential, target, action, canonical payload digest/revision,
request UUID, native and bridge revisions, the target policy revision,
client authority revision, generic grant UUID, exact presets, inspect
and transient scope UUIDs, applicable HTTP acknowledgement and reviewed build.
Client rename and credential administration do not perturb the client authority
revision; enablement and preset assignment do. Grant/scope/credential changes
are detected by their exact identities. Deleting a grant cannot delete its
identity ledger entry, so direct remove/reinsert cannot reuse an approval-bound
UUID.

MCP request processing classifies prohibited actions before any receipt or
approval work. It then resolves an existing base receipt, then an existing
client/request approval. Only genuinely new work evaluates current production
authority, target suspension and durable approval admission before atomically writing
one pending approval plus requested event. No receipt, native mutation or
dispatch preflight occurs at request creation. The additive result exposes only
approval/request/target UUIDs, exact semantic action, state and expiry.

Authenticated Web administration lists bounded target/client/action/request/
time/trust/veto projections and alone performs approve, deny and cancel.
Approval requires the exact displayed action and that target’s controls resumed;
deny and cancel remain available while blocked. Pending can become approved,
denied, cancelled or expired; approved can become consumed, cancelled or
expired. No terminal state reopens. Pending and approved deadlines are persisted
and never extended. Target suspension, disablement or deactivation advances its governing revision and cancels affected live
approvals in the same Web transaction.

An approved retry first authenticates the bridge identity and performs native
Ping, JSON-RPC version, application identity and action-specific method
introspection without mutation. Temporary reachability failure returns a
bounded error while preserving approval. Definitive identity, protocol, build,
capability or durable-authority mismatch cancels it. The original deadline
continues in both cases. A successful authenticated retry after transient bridge
unreachability restores only reachability state after revalidating the exact
pinned bridge identity and authority revisions.

One serialized SQLite claim transaction re-reads approval and all authority,
checks deadlines and vetoes, enforces durable admission, inserts the base
pending receipt and transient production binding/audit, records consumption and
commits. Native dispatch is permitted only afterward. Immediate pre-send
reauthorization can terminally classify definite non-dispatch; uncertainty
preserves pending/ambiguous evidence. Crash before claim is retryable. Crash
after commit is never redispatched and may intentionally lose the approved
action. There is no recovery dispatcher.

The fixed mappings remain server-owned: player selection is derived for
`Player.PlayPause`, `Player.Stop` and `Player.GoTo`; volume/mute use
`Application.SetVolume` and `Application.SetMute`. The bridge receives no
command. Approval creation is one new request/30 seconds/client-target with
eight live/client and 128 live/global caps. Dispatch is one/5 seconds/client-
target, burst one, one target and one global in flight. Coherent old terminal
bundles alone expire atomically; all live, pending, ambiguous, malformed or
incoherent relationships remain protected and capacity-consuming.

## Phase 14 production bridge distribution and bootstrap

The production bridge is an identity and screenshot support component, not a
control, lifecycle or generic deployment channel. Production commands continue
to use the native adapter's fixed server-owned semantic mappings. Production
accepts only an exact active Web-reviewed build, one-time possession pairing,
explicit installed provenance confirmation and current revision-bound scopes.
A current bridge 1.1.13 uses the shared `otp-1` provisional and idempotent commit
flow for both external development and production targets. Production retains
its own reviewed-build, HTTP acknowledgement and explicit confirmation policy.
A bridge identity/build mismatch suspends bridge-dependent visual and control
authority; native read-only inspection remains independent where its own trust
intersection is still coherent.

V1 distribution is a release ZIP plus a published checksum and provenance.
The operator obtains, verifies and manually installs the package through
ordinary Kodi procedures. Kodi Lab neither installs nor updates it and owns no
production or host lifecycle. Production support-addon deployment is deferred
post-V1 and is not a Phase 14 completion blocker. A hosted Kodi repository is
optional future distribution convenience. Any automatic or semantic bridge
updater/deployer requires a new architecture and security gate; generic
production deployment remains outside authority.

The deterministic builder includes every file under
`bridge/service.kodi_lab_bridge`, including README and `addon.xml`, in the ZIP
SHA-256. The semantic fingerprint is separately embedded from add-on version,
protocol and capability identity. A documentation/metadata-only package edit
therefore changes the ZIP digest even if the old semantic fingerprint formula
would not notice the wording. Reviewed-build identity binds both values.
Because 1.1.7's packaged wording excludes production, it remains historical
Phase 13 evidence and must not be relabelled as corrected production bytes.
The minimal recommended packaging successor is 1.1.8, requiring synchronized
version/fingerprint constants, a new deterministic checksum, independent
review and a new reviewed-build record before live Stage B. The local candidate
now has ZIP SHA-256
`20a14873a46969cd3f1f962875a3905caa56ce6f088e95f6d3b2b8de6e666762`
and semantic fingerprint
`4a055b9479aeb72d2f8fe16d317ed525f69991908b28580d8a071be33aa26e5a`.
It is not published, registered or installed; those boundaries remain outside
the packaging slice.

## Phase 14 Web-only screenshot capability amendment

Migration `0053_production_screenshot_capability_amendment` adds one immutable
audit table whose vocabulary is exactly screenshot add/remove. The Web request
accepts no other capability and uses optimistic comparison of the complete
configured set and current policy revision. A database guard rejects every
material production configured-set change without a matching valid amendment,
so direct SQL cannot widen that vocabulary. One successful transaction advances
the policy and high-water mark once, binds the native row to that new revision,
and leaves identity generation and native verified evidence unchanged. The
configured set remains an operator maximum rather than technical proof.

Addition creates no bridge row, trust, verified bridge capability, HTTP
acknowledgement, visual scope or screenshot receipt. Production effective
capability remains the existing intersection, so a reviewed bridge may advertise
`screenshot` plus `workspace_deployment` while only screenshot can intersect
production policy and deployment remains production-ineligible.

Removal first makes every bridge-derived authority inert inside the same
transaction: pending tokens and Lab secret references are cleared, the bridge
revision is created or advanced as a tombstone, current bridge trust is revoked,
visual/navigate/transient-request scopes are terminally revoked and pending or
approved transient operations are cancelled. The exact audit is inserted before
the configured set changes. A database trigger rejects removal if the audit or
any tombstone/revocation condition is missing. Protected secret files are
retired after commit; because all database references were committed absent,
an orphaned file cannot authenticate. Receipts, acknowledgements, generic grants,
native inspect scopes, target preset/enablement and reviewed-build registration
remain historical or independently effective as appropriate. Re-add changes
only the maximum and cannot revive any stale bridge-derived row.

The route is authenticated same-origin, CSRF-protected Web administration only.
There is no MCP tool, schema, grant or approval-administration equivalent and
the fifteen-tool catalog and five-tool production subset do not change.
## Remote-mode container lifecycle (Phase 2 development deployment)

The wheel-installed remote Web container uses the same SQLite, Alembic,
authentication, MCP, and encrypted external-secret implementation as the
standalone host. Its only writable persistent mount is the private data root.
The container entrypoint calls `kodi-lab-admin serve`, which validates that
root, its required key binding and database head, then holds an exclusive `flock` across
the entire Web process. It does not migrate on startup.

`kodi-lab-admin initialize`, `backup`, `upgrade`, `restore`, and `recover-clean` provide the
explicit lifecycle. Backup captures the SQLite database with the SQLite backup
API while Web is stopped and copies the exact key, secret directories, and
classified Web-owned durable files into a private manifest-verified directory
in the same volume. Upgrade records its matching backup before migration; an unfinished
marker blocks startup. Restore accepts only that matching backup, quarantines
newer state, and verifies restored revision/key identity. The prior application
artifact is required after rollback. D-0368 and `REMOTE-MODE-CONTAINER.md`
define the operator procedure and its Phase 1 compatibility boundary.

## Four-version managed lab workflow (historical private acceptance)

The installed `kodi-lab-lab` entrypoint prepares four canonical disposable
ManagedInstances. The broker-container one-shot `bootstrap` checks the reviewed
images, fixed managed network, installed state and catalog, then creates absent
Targets and exact revision pins through `ManagedInstanceService`. Kodi 22 needs
an explicit Preview acknowledgement plus invocation-scoped global Trusted
Custom Build opt-in; only its reviewed revision receives the persisted
per-revision confirmation. Repeat verifies current definitions and fills a
partial target-only or missing-instance result without reassignment.

Web-container `start`, `status`, and `stop` operate selected instances through
the existing restricted broker and application lifecycle service. A failure in
one selection leaves independent successes visible and returns nonzero. The
long-running Web process schedules its existing bounded readiness coordinator
when it first observes an already-running managed instance after control-plane
recreation or a CLI start. This restores Web screenshot/remote usability after
the task completes without trusting a stale process-local result. See
`MANAGED-LAB-WORKFLOW.md` for setup, exact identities, resource management,
cleanup, and capability status.

The four-runtime acceptance additionally proves exact image identity,
per-release deterministic fixture/reset, passive ZIP installation, snapshot
create/restore with source binding, simultaneous readiness, independent
stop/start, and reobservation after Web/broker recreation. Kodi 22 Beta 2 uses
an audited configuration-only `MyVideos149.db` fixture seed and an exact
fixture-adapter release gate; no generic Preview relaxation was added.

## Reviewed runtime Web installation

The `/runtimes` page offers only Matrix 19.4, Nexus 20.5, and Omega 21.3 for
local installation. The authenticated Web API accepts a generation with an
empty body and creates a semantic UUID. The broker alone derives and launches
the installed one-shot `kodi-lab-runtime install` worker. Its image is the
running broker's exact installed image, and its state and lock mounts are the
broker's named volumes. Only this temporary worker receives Docker socket
access and `SETUID`/`SETGID`; Web and the long-running broker capability sets
are unchanged. The worker has a fixed command, no own network, and no caller
Docker inputs.

The existing installation rows provide phases and terminal evidence. The
broker observes exact worker identity and the global installer lock to
reconcile interrupted rows without elapsed-time guesses. Ready presentation
also requires existing revision eligibility and broker-verified exact image
presence. Reacquisition may create a new revision but never rewrites a managed
instance's prior exact pin. The installer continues to bootstrap a stopped
managed instance without provisioning or starting Kodi. See D-0380.

## Linux amd64 V1 release artifact boundary

The local `1.0.0rc1` candidate packages installed Web and broker application
images, source-free Compose, three exact reviewed runtime recipes, a
verification helper, checksum inventory, and operator documentation. It
distributes no Kodi binaries. `BUNDLE.json` binds the committed `HEAD` tree and
distributed files. The installer selects exact loaded application image IDs
in `.env`; reviewed wheel recipes and validated acquisition evidence govern
runtime eligibility. Exact-candidate acceptance and publication remain
separate gates. See `LINUX-V1-RELEASE.md`.

## Stable Kodi repository distribution

The installed candidate carries the reviewed bridge ZIP, a fixed stable
manifest, a deterministic repository-add-on generator, and a dedicated static
server entry point. At install time the operator selects a persistent LAN URL;
the generator publishes a complete generation into a separate repository-data
volume and records per-install provenance. The static service mounts only that
volume read-only and serves the exact `/install/` and `/stable/` distribution
routes with GET/HEAD. Administrative Web stays on loopback and reads only the
public provenance/status view. The opt-in `repository.kodi-lab-dev` feed has
its own bootstrap ZIP and `/development/` index. Authenticated Web validates
bounded video-plugin packages, then requires exact identity/hash review before
an approved publication intent and atomic generation switch. SQLite stores
typed provenance, approval, status and retention references; the dedicated
repository volume stores immutable ZIPs and generations. The static process
runs under a separate UID with only read access to published bytes; its UID
cannot read private pending imports. Startup reconciliation compares SQLite
with the selected generation and package hashes. A development inconsistency
blocks only development routes. Quiescent backup binds the development subtree to one
SQLite snapshot; stable bytes remain reconstructible from the reviewed
candidate and URL. See D-0384 through D-0386.

A candidate transition keeps stable generations and its transition evidence
root-owned. Its networkless root job changes to the validated application state
owner when it creates a development generation or atomically replaces the
development `CURRENT`/`ACK` pointers. The standard packaged Web/state owner is
`10001:10001`, and repository initialization gives that owner the development
subtree. The transition checks the subtree with the unchanged backup metadata
validator; the later application upgrade independently checks it again. Root
authority in the transition job does not authorize root-owned Web state. See
D-0390.

An installation left by the reviewed pre-D-0390 A transition can have one
root-owned development `CURRENT` while every other development entry is
Web-owned. The backup rejects that state. A separate networkless compatibility
profile in a successor package verifies the exact A identity, completed prior
transition, DB/repository binding, and all other development metadata before
changing only that fixed pointer inode to `10001:10001`. It keeps a durable
pending/completed receipt in root-owned repository administration storage and
reruns the unchanged backup safety check before completion. The ordinary
transition profile gains no CHOWN authority. See D-0391.

## Repository workspace deployment linkage

Migration `0056_repository_workspace_deployment` retains the existing operation
table and adds a closed `deployment_mode`, target repository readiness, and an
exact publication/installed-evidence link. It also snapshots the exact
validation receipt because the existing workspace validation row retains only
the latest generation. Repository-mode preparation checks target preconditions
through read-only native inventory and paired-bridge inspection of the installed
development repository. The workspace service captures a source generation
under its coordination lock, packages normalized ZIP bytes, predicts the bridge
manifest, and creates the prepared, unpublished publication and target-bound
deployment before the `awaiting_approval` wait. Phase 2's publication lock and
immutable package/generation machinery remain the only feed writer. Exact human
Web approval is bound to the deployment operation and identity/hash; it advances
the publication into the served development feed and the deployment to
`awaiting_kodi_update`. Kodi installation or update remains manual. A later Web
recheck first observes native inventory, then the existing authenticated
`inspect_addon` tree; an exact match completes deployment. Startup preserves
linked pending operations instead of treating the user wait as an interrupted
mutation. Existing MCP status/deploy results report the pending phase and next
human action. Backup already carries the SQLite linkage and repository-data
generation together.
Promotion still requires exact successful deployment and execution evidence;
for repository mode its source proof is the verified publication/deployment
link, while direct mode retains the external source baseline requirement.

## Paired development target capability administration

Migration `0057_development_capability_amendments` adds immutable, typed receipts
for explicit Web changes to an existing paired external-development target's
configured maximum. Each receipt records canonical before/requested/resulting
sets, target and pinned bridge identity, live native and authenticated bridge
capability observations, and administrator/time. The receipt and maximum update
commit in one SQLite transaction. The target UUID, OTP pairing and protected
credential reference do not change. Expansion requires a fresh native probe and
authenticated bridge identity/capability check; reduction uses the same review
path. The production screenshot-removal guard applies only to production targets;
its pairing tombstone and scope protections remain unchanged. MCP custom presets
can freeze an explicit subset of a non-production built-in ceiling using the
existing preset tables. Exact target/source grants, workspace ownership,
technical capability, production veto, human publication approval, manual Kodi
update and Web installed-tree recheck remain separate checks.

## Explicit source capture into an existing workspace

The registered local DevelopmentSource is externally editable. Its registration
observation is historical; a fresh safe scan derives the current normalized tree
digest. The private workspace retains its creation baseline and one active
captured baseline. An internal capture operation stages an entire source tree in
UUID-derived application state, checks identity and a second scan, and switches
baseline/tree under the workspace lock. The workspace enters `capturing` before
filesystem mutation, so ordinary readers and mutations fail closed. Its durable
receipt records prior and resulting generation, source identity/version and
digests. Recovery compares staged, active and archived bytes before completing
or requiring reconciliation. One changed capture means one generation; equal
bytes mean no new generation. The 0058 migration backfills active identity for
existing 0057 workspaces without changing baseline files.

Validation, repository deployment, publication and exact installed-tree checks
remain generation-bound. Later source edits do not change a captured artifact.
Application backup contains the operation row, active and historical baselines,
and staging/recovery bytes. Capture history blocks existing whole-workspace
cleanup; reference-aware pruning is deferred. Gate 2 exposes fresh Web and MCP
source scan and explicit capture, both backed by the same Gate 1 service. Scan
evidence is returned per request and is not a claim that the externally editable
source remains unchanged later. Capture requires an expected workspace generation
and repeats safe source traversal. The Web action uses normal authentication and
CSRF protection. The MCP actions use distinct opt-in permissions plus exact source
grant and workspace binding. Existing built-in presets do not gain these rights.
Migration 0059 retains the exact digest of a successful validation for honest
current/stale presentation; older validation rows are backfilled only when their
generation still matches the workspace. Direct source writes remain outside V1
MCP authority.

Managed resident Bridge trust is distinct from external pairing.
`ManagedBridgeTrustService` owns prepare/confirm/activate and credential retirement,
backed by `ManagedBridgeTrustRow`. Its fixed broker provisioning operation derives
a prepared secret reference from canonical state and validates the exact managed
container/image/profile/network before local provisioning. Runtime start/readiness
is the automatic preparation trigger when an approved Bridge is already installed
and enabled. The observation service only consumes active pinned trust. No managed
OTP flow or arbitrary remote execution endpoint is introduced. Lifecycle
replacement, reset, restore and deletion invalidate trust; same-container restarts
reuse it. See [UI observation](UI-OBSERVATION.md) for fallback and snapshot semantics.

## Portable external direct installation

D-0431 keeps direct installation within the existing external-development
transaction. Bridge 1.1.17 uses mandatory checked Windows handles for ancestor,
file and directory replacement operations, rejects reparse/link and Win32 path
aliases, and retains source modes as logical NTFS manifest metadata. Linux
continues descriptor-relative no-follow access. Signed authenticated installer
errors are independent from credential failures and preserve reachable pairing
state only after response verification. New transfer metadata binds target and
Bridge; reconciliation also checks exact add-on/version/generation. The existing
best-available two-directory-move rollback/receipt model remains in force,
including explicit Windows directory-fsync limitations. The
[Windows recovery guide](WINDOWS-DIRECT-INSTALL.md) describes exact-source
re-baselining after manual installation and remaining native verification.
