# Kodi Lab architecture and workflow graphics

Use the short alternative text with each graphic and keep the corresponding
text equivalent adjacent. Link the image to the full-size SVG so labels can be
enlarged on narrow screens. Preserve the boundary labels and the direction of
each arrow when adapting a diagram. Violet, orange and neutral also have
textual labels. See the [brand guide](../brand/README.md) for color and icon use.

These graphics were reviewed against Lab source
[`c528051126110ee7a426e7fe76623a3224df3747`](https://github.com/kcook98765/kodi-lab/tree/c528051126110ee7a426e7fe76623a3224df3747)
and its exact tree `f1e169dda6cc6d0db319842c71e24a3e7fc89edc`. The same
tree was used for the archive-capable production package recorded in
[#532](https://github.com/kcook98765/kodi-lab/issues/532). Package and device
qualification are distinct from the visual review. For setup and exact platform
limits, use the [host installer](../../../HOST-INSTALLER.md), [Windows/WSL2
scope](../../../WINDOWS-WSL2-INSTALL.md), and [reviewed runtime matrix](../../../MANAGED-V2-FRESH-INSTALL.md#reviewed-runtimes).

## V02a · Configuration overview, illustrated

[![Three illustrated scenes show managed development, existing-device integration and both together.](v02a-configurations-illustrated.webp)](v02a-configurations-illustrated.svg)

Choose Development Only for a Lab-managed test runtime, Production Integration
to connect an existing Kodi device, or Combined Use to do both independently.
Use the Web interface without any agent or AI. You may connect an independently
chosen MCP client with or without AI. A local or cloud model, if used, serves
that client. The client operator controls provider setup, credentials and costs.
The device drawings illustrate the configurations.

**Evidence.** [Setup comparison](../../../DEVELOPMENT-SETUP.md),
[Web guided setup](../../../../src/kodi_lab/web/templates/managed-kodi.html),
[MCP transport](../../../../src/kodi_lab/mcp/transport.py),
[MCP credentials and permissions](../../../MCP-TOOLS-AND-PERMISSIONS.md).

## V02b · Configuration overview, technical

[![Web and optional MCP enter Lab policy. Managed Kodi stays at the Lab site, and external production Kodi stays on its device.](v02b-configurations-technical.webp)](v02b-configurations-technical.svg)

The same installation supports independent manual Web access and optional MCP
access. The optional model path terminates at the external client. Development
uses one active managed runtime with its working profile and private package
feed. Production uses a separately registered Kodi installation. Combined Use
uses both paths with independent authority. Device registration, verified
capabilities, pairing and grants each have their own checks.

**Evidence.** [Managed lifecycle](../../../MANAGED-V2-FRESH-INSTALL.md),
[Managed controller](../../../../src/kodi_lab/managed/controller.py),
[External target contracts](../../../MCP-TOOLS-AND-PERMISSIONS.md#external-kodi),
[Target authorization](../../../../src/kodi_lab/mcp/authorization.py).

## V03 · Development Only

[![Lab manages reviewed Kodi runtimes, a private package feed, retained profiles and private observation.](v03-development-only.webp)](v03-development-only.svg)

In **Kodi Runtimes**, the administrator reviews and approves acquisition.
Lab verifies and assembles the files. **Prepare profile** creates a retained
working profile and authenticates its resident Narrow Bridge. The site runs one
managed Kodi at a time and retains one working profile per version. Save or
load a compatible snapshot while stopped. Managed repository-first installation
uses approved packages and dependencies. Service activation requires explicit
consent. Use passive **View** or temporarily **Take Control** for native input.
Optional sample packs and capture depend on the installed runtime and workflow.
Program, video plug-in and skin roots are supported by the documented managed
install path. A service can be a reviewed part of those roots.

**Evidence.** [Reviewed acquisition worker](../../../../src/kodi_lab/broker/reviewed_installations.py),
[Prepare, lifecycle and private feed](../../../../src/kodi_lab/managed/runtime.py),
[Install and deploy](../../../../src/kodi_lab/managed/controller.py),
[Managed Web controls](../../../../src/kodi_lab/web/templates/managed-kodi.html),
[Sample libraries](../../../MANAGED-SAMPLE-LIBRARIES.md).

## V04 · Production Integration

[![Lab target policy reaches an existing Kodi device over native JSON-RPC and its installed Narrow Bridge.](v04-production-integration.webp)](v04-production-integration.svg)

Kodi runs on its own device. Lab can verify native identity or perform
supported read-only inspection over Kodi's HTTP JSON-RPC interface without
pairing. Narrow Bridge runs as a Kodi service add-on on that device. Pair with
the device's one-time code and verify trust and capabilities. Client and target
policies, exact grants, current scopes and operation checks establish authority
for agent calls. Production screenshot and navigation preferences start off.
Authorized navigation is limited to Up, Down, Left, Right, Back, Home and Info
and can be suspended. Playback and volume have separate one-shot approvals.
Revocation or stale trust can close individual paths. Bridge HTTP may protect
message integrity while leaving screenshots or navigation traffic unencrypted.
The device owner retains native lifecycle, configuration, files and library.

External development uses a different target category, exact grants, source
and workspace binding, verified capabilities, provenance and applicable
deployment checks.

**Evidence.** [Target-side Bridge add-on](../../../../bridge/service.kodi_lab_bridge/addon.xml),
[native access and pairing](../../../LINUX-V1-INSTALL.md#install-and-pair-a-remote-kodi-bridge),
[onboarding service](../../../../src/kodi_lab/application/household_onboarding.py),
[production navigation](../../../../src/kodi_lab/application/production_navigation.py),
[production screenshots](../../../../src/kodi_lab/application/production_screenshots.py),
[transient approvals](../../../../src/kodi_lab/application/production_transient_approvals.py),
[production policy and limits](../../../PRODUCTION-OPERATIONS.md).

## V05 · Combined Use

[![Lab policy branches into managed development and an independently authorized external production device.](v05-combined-use.webp)](v05-combined-use.svg)

Run managed Kodi for test work and separately register your existing Kodi for
authorized integration. The two target paths have separate policy and resource
authority. The managed profile, repository or workspace can support native
testing without changing the external Kodi. On-device Bridge pairing and
native JSON-RPC are distinct from permissions for production operations.
External development uses another enrollment and its own workspace and
deployment checks. Production add-on updates remain a separate owner action.

**Evidence.** [Managed/external setup](../../../DEVELOPMENT-SETUP.md),
[External development rules](../../../EXTERNAL-DEVELOPMENT-UI.md),
[External development preflight](../../../../src/kodi_lab/application/workspace_deployment_preflight.py),
[Production operations](../../../PRODUCTION-OPERATIONS.md),
[Target class checks](../../../../src/kodi_lab/mcp/authorization.py).

## V06 · System architecture

[![Web, API and MCP share policy. Separate routes reach the restricted broker, managed Kodi, media storage, and external devices.](v06-system-architecture.webp)](v06-system-architecture.svg)

Web, its API and the optional MCP listener enforce applicable authentication
and policy. Web reaches the restricted broker via a local Unix socket.
The broker runs allowlisted operations but holds privileged Docker-daemon
access. Web and MCP have no direct Docker socket. Reviewed acquisition and
managed lifecycle use the broker. The installed LAN repository distributes
bootstrap and Bridge artifacts and can serve its own development repository
path. The broker-local managed feed is a distinct route supplying Kodi with
approved ZIPs and dependencies for native installation. Managed Kodi contains
a resident Narrow Bridge and native interface. Its authenticated Web viewer
can observe and may grant temporary input authority. Recordings and review
copies have distinct storage and permissions.

The application, managed and repository stores retain profiles, snapshots,
approval and feed material, sample packs, Vault state and private media
according to their respective policies. An optional configured archive can
export ordinary media files to an operator-selected host directory, including
a suitable mounted destination. Manual export and separately configured
automatic categories are distinct. Individually approved complete walkthrough
exports are driven through the Toolkit contract. External devices are reached
from Lab policy over verified target-specific connections, with their own
native interface and on-device Bridge. They retain their own lifecycle.

**Evidence.** [Installed Compose services and mounts](../../../../compose.release.yaml),
[Managed Unix broker](../../../../src/kodi_lab/managed/broker.py),
[Acquisition worker](../../../../src/kodi_lab/broker/reviewed_installations.py),
[Managed runtime and private feed](../../../../src/kodi_lab/managed/runtime.py),
[Managed viewer](../../../../src/kodi_lab/web/managed_view.py),
[Vault design](../../../CREDENTIAL-VAULT.md), [Media Review](../../../MEDIA-REVIEW.md),
[Host archive](../../../HOST-INSTALLER.md), [Archive writer](../../../../src/kodi_lab/media_archive.py).

## V07 · Kodi Lab and Kodi Agent Toolkit

[![Kodi Lab provides native execution and authorization. Toolkit provides standalone source and media tools, with optional interoperability.](v07-lab-and-toolkit.webp)](v07-lab-and-toolkit.svg)

Kodi Lab runs managed native tests and provides authorized target integration,
lifecycle, storage and capture. Toolkit supports standalone static validation,
version-matched checks, portable skills, packaging/submission guidance and
local media. A client may optionally use Toolkit's authenticated binary ZIP
import, capture export or Media Review submission with Lab. Either project
can be used without AI. Lab's broker-local managed feed supports private
development. [kcook-lab-repo](https://github.com/kcook98765/kcook-lab-repo)
separately distributes selected public add-ons.

**Evidence.** [Lab responsibilities](../../../DEVELOPMENT-SETUP.md#project-responsibilities),
[managed MCP calls and package transfer](../../../MCP-TOOLS-AND-PERMISSIONS.md),
[Toolkit standalone tools](https://github.com/kcook98765/kodi-agent-toolkit/blob/02fe628e9eda01a04892ad1f78a5efb7ec1ae334/docs/installation.md),
[Toolkit native integration](https://github.com/kcook98765/kodi-agent-toolkit/blob/02fe628e9eda01a04892ad1f78a5efb7ec1ae334/docs/development-workflow.md),
[Toolkit media contract](https://github.com/kcook98765/kodi-agent-toolkit/blob/02fe628e9eda01a04892ad1f78a5efb7ec1ae334/docs/media.md).

## V08 · Manual development

[![Manual workflow: acquire, prepare, install in Kodi, test, iterate, review results, then stop or recover.](v08-manual-development.webp)](v08-manual-development.svg)

1. Approve acquisition in **Kodi Runtimes**, then **Prepare profile** and
   **Start** in **Managed Kodi**.
2. Use the native package flow for an approved reachable repository. Ensure
   required dependency artifacts are reviewed and obtain consent before
   activating service code. Repository reachability depends on the site.
3. Open **View**, use **Take Control** temporarily, test inside Kodi and
   **Release Control** when finished.
4. Edit and package in your own development environment. Use the supported
   native package update path appropriate to the tested repository. Direct
   stopped-profile workspace deployment is an authorized agent operation.
5. Observe results and capture private evidence where supported. The originating
   browser session retrieves its Web recording.
6. **Stop** to retain the working profile. Save or load a compatible snapshot
   while stopped when a checkpoint is needed. Release lifecycle ownership
   before handing the environment to an agent.

**Evidence.** [Exact Managed Kodi labels](../../../../src/kodi_lab/web/templates/managed-kodi.html),
[approved native installs and network prerequisites](../../../MANAGED-V2-FRESH-INSTALL.md),
[managed public repository qualification limits](../../../MANAGED-PUBLIC-REPOSITORY.md),
[recording and session rules](../../../MANAGED-RECORDING.md),
[setup and ownership](../../../DEVELOPMENT-SETUP.md).

## V09 · Agent-assisted development

[![Agent workflow: acquire ownership, install an exact package, stop to deploy edited source, restart and verify, then stop and release.](v09-agent-assisted-development.webp)](v09-agent-assisted-development.svg)

The owner chooses the task and target. An administrator approves acquisition,
enables Trusted Managed Lab and issues a scoped token. The client discovers
permitted tools. Release any conflicting managed owner, then the agent acquires
the shared owner, prepares an acquired runtime on first use and starts it.
Admit an exact ZIP and ask Kodi to install it natively from the private feed.
The host approves missing dependency artifacts. Explicit task consent is needed
for service activation. Authorized direct deployment updates a proven installed
baseline from the bound workspace while stopped. It checks provenance and can
require exact additional review for generated files. Restart, run and inspect
native evidence. Stop and release the managed owner at closeout. The owner can
watch passively and temporarily reserve input. The credential that issued an
original recording controls retrieval. Share selected evidence through private
Media Review for the owner's decision.

**Evidence.** [MCP tool contracts and ownership](../../../MCP-TOOLS-AND-PERMISSIONS.md),
[managed install and deploy implementation](../../../../src/kodi_lab/managed/controller.py),
[generated includes and stopped deploy](../../../MANAGED-V2-FRESH-INSTALL.md#direct-deployment-with-generated-skin-includes),
[private review upload](../../../../src/kodi_lab/mcp/review_upload.py),
[Media Review](../../../MEDIA-REVIEW.md).

## V10 · Authorization and trust boundaries

[![Web and scoped MCP credentials are checked against roles, target grants and operation approvals. Vault, network and media controls apply separately.](v10-authorization-and-trust.webp)](v10-authorization-and-trust.svg)

Default Web/MCP access is local. Private LAN/HTTPS and listener-specific
policies must be explicitly set. Protected Vault administration uses the
supported trusted HTTPS or literal loopback Web context. The optional Vault
encrypts its own document and supports narrowly granted aliases and destinations.
A Kodi profile or add-on can store readable values after use. The managed
outbound access policy is off by default and applies at the next start after
Stop. The restricted broker has privileged daemon access. Network and
permission controls reduce access and require trusted code and operators.

Managed ownership, viewer input, external development grants, production
grants and per-operation approvals are distinct. Captures and recordings have
different access boundaries. Web recordings belong to the originating session,
agent recordings to the issuing credential, and selected review copies to the
authorized Web audience. Exports are outside Lab's access controls. A client
can retrieve permitted data and may use it in an external model. Plain HTTP
may expose data in transit.

**Evidence.** [Web listener policies](../../../WEB-NETWORKING.md),
[MCP authorization](../../../../src/kodi_lab/mcp/authorization.py),
[production ceilings](../../../../src/kodi_lab/application/production_policy.py),
[managed network configuration](../../../../src/kodi_lab/managed/runtime.py),
[Credential Vault](../../../CREDENTIAL-VAULT.md), [Installed broker privileges](../../../../compose.release.yaml),
[recording and review](../../../MANAGED-RECORDING.md), [archive controls](../../../HOST-INSTALLER.md).

## V11 · Managed runtime and profile lifecycle

[![Four reviewed runtime cards and the acquire, prepare, start, stop and stopped-only snapshot sequence.](v11-managed-runtime-lifecycle.webp)](v11-managed-runtime-lifecycle.svg)

The reviewed Linux amd64 labels are **Omega 21.3**, **Nexus 20.5**,
**Matrix 19.5 (legacy)** and **Piers 22.0 RC2 (development preview)**.
Ubuntu 24.04 amd64 is the reference host. Earlier Windows 11/WSL2
Linux-container evidence has limited scope. Native Matrix 19.5 and recording
acceptance on Windows remain open. The reviewed Piers X11/GLES image can
return no pixels through native screenshots. Use live viewing, navigation or
supported standard recording. Matrix embeds dated FFmpeg. Use trusted media
and reviewed add-ons.

Approve the exact reviewed runtime acquisition, then Prepare the single
retained working profile for the selected version. Start one runtime per
site at a time. Stop before switching to another version. Containers are
replaceable within the reviewed image/profile contract. Stop retains the
working profile. Save and load snapshots while stopped with the exact reviewed
image and any referenced sample pack. Load replaces the working profile.
Select optional sample media for a stopped profile and scan natively.
Snapshot and profile retention are independent of captures and archives.

**Evidence.** [Reviewed recipe registry](../../../../src/kodi_lab/runtime/recipes.py),
[reviewed Linux matrix and Windows limits](../../../MANAGED-V2-FRESH-INSTALL.md#reviewed-runtimes),
[Alpha diagnostics](../../../ALPHA.md#limits-and-diagnostics),
[managed broker](../../../../src/kodi_lab/managed/broker.py),
[snapshot code](../../../../src/kodi_lab/managed/snapshots.py),
[sample library storage](../../../MANAGED-SAMPLE-LIBRARIES.md),
[Windows/WSL2 installation scope](../../../WINDOWS-WSL2-INSTALL.md).

## Edit and export

Edit `../build_architecture.py` and `../visual.py`. The SVG text, lines,
pictograms and scene illustrations are editable. Use the [brand tooling
environment](../brand/README.md#source-and-export) and run from
`docs/images/kodi-lab-visuals`:

```sh
scratch="$(mktemp -d)"
python3 build_architecture.py
node render.cjs "$scratch" architecture
python3 optimize.py "$scratch" architecture
(cd architecture && sha256sum -c SHA256SUMS)
```

See [brand provenance](../brand/README.md#provenance-and-licensing) for the
license proposal and drawing conventions. See [SHA256SUMS](SHA256SUMS)
for the final asset inventory.
