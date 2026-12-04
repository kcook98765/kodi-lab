<a id="kodi-lab-architecture-and-workflow-graphics"></a>

# How Kodi Lab Works

Kodi Lab is a site you run on your own host. Open its Web interface to run
a separate Kodi for development, check a Kodi device you already use, or do
both. Select any illustration to open a full-size version.

<a id="v02a-configuration-overview-illustrated"></a>

## Three ways to use Kodi Lab

[![Three setups show a managed test environment, a connection to a Kodi device, and a site with both.](../images/kodi-lab-visuals/architecture/v02a-configurations-illustrated.webp)](../images/kodi-lab-visuals/architecture/v02a-configurations-illustrated.svg)

- [Development Only](development-only.md) gives you a Kodi test environment
  with its own settings, add-ons and media.
- [Production Integration](production-integration.md) connects the Kodi
  installation you already use. Begin with read-only status and inspection.
- [Combined Use](combined-use.md) puts both in one Web interface, with
  separate controls and permissions for each.

<a id="v02b-configuration-overview-technical"></a>

[![Web and optional MCP enter Lab through separate connections. Managed Kodi runs at the Lab site, and external Kodi runs on its own device.](../images/kodi-lab-visuals/architecture/v02b-configurations-technical.webp)](../images/kodi-lab-visuals/architecture/v02b-configurations-technical.svg)

<a id="v05-combined-use"></a>

[![A single site can run a managed test environment and separately inspect a registered Kodi device.](../images/kodi-lab-visuals/architecture/v05-combined-use.webp)](../images/kodi-lab-visuals/architecture/v05-combined-use.svg)

<a id="v06-system-architecture"></a>

## What runs on the Lab host

[![Web, API and MCP use Lab policy. Separate paths reach the runtime broker, managed Kodi, storage and external devices.](../images/kodi-lab-visuals/architecture/v06-system-architecture.webp)](../images/kodi-lab-visuals/architecture/v06-system-architecture.svg)

Web, its API and the optional MCP listener check who is connecting and
what they're allowed to do. A restricted service called the broker downloads
reviewed runtimes and starts and stops managed Kodi. The broker has privileged
access to the Docker daemon. Web and MCP have no direct Docker socket.

The site repository can deliver bootstrap and Bridge packages to devices.
Managed Kodi also has a separate private feed for approved add-on ZIPs and
their dependencies. Each existing Kodi device keeps its own software and
connects through its own verified endpoints.

<a id="v03-development-only"></a>

## Managed Kodi

[![Managed Kodi has its own working profile, private package feed and a viewer you can open from Web.](../images/kodi-lab-visuals/architecture/v03-development-only.webp)](../images/kodi-lab-visuals/architecture/v03-development-only.svg)

A managed runtime is a reviewed Kodi version Lab can run for you. Its working
profile stores settings, installed add-ons and library data. Managed Kodi
has its own built-in Kodi interface and an authenticated Narrow Bridge. In
**View**, you can watch Kodi or temporarily take control of keyboard and
pointer input. Starting, stopping or changing the profile requires separate
managed ownership. Add-ons install through Kodi's own package system, with
approved dependencies and explicit consent for service activation.

<a id="v04-production-integration"></a>

## Existing Kodi installations

[![Lab reaches the Kodi device over its built-in HTTP interface and its installed Narrow Bridge.](../images/kodi-lab-visuals/architecture/v04-production-integration.webp)](../images/kodi-lab-visuals/architecture/v04-production-integration.svg)

Kodi's built-in HTTP interface can provide native identity and some
read-only observations. The optional Narrow Bridge is a service add-on that
runs inside Kodi on the device. Pairing verifies trust and makes supported
Bridge capabilities available to separately authorized users and clients.
You still manage the device's add-ons, library, files and restarts locally.

A device used for deployments has a separate **External Development Kodi**
enrollment with its own target and source grants, workspace binding and
deployment checks. [External development setup](../EXTERNAL-DEVELOPMENT-UI.md)

<a id="v08-manual-development"></a>

## Manual development

[![Manual testing runs from preparing Kodi through installing, testing and updating an add-on, then stopping to keep the profile.](../images/kodi-lab-visuals/architecture/v08-manual-development.webp)](../images/kodi-lab-visuals/architecture/v08-manual-development.svg)

Edit code in your usual tools and put a reviewed build in a test repository
Kodi can reach. Open the Lab viewer, take control, and use Kodi's own install
and update screens. Check what happened in Kodi and its logs. Stop the runtime
to keep your settings and pick up where you left off.
[Using Kodi Lab Without AI](using-kodi-lab-without-ai.md) shows where Web,
Kodi and local tools fit in the workflow.

<a id="v09-agent-assisted-development"></a>

## Optional agent-assisted development

[![An authorized client uses the managed runtime to install and test a package, stops to deploy approved edits, then restarts and verifies the result.](../images/kodi-lab-visuals/architecture/v09-agent-assisted-development.webp)](../images/kodi-lab-visuals/architecture/v09-agent-assisted-development.svg)

The Model Context Protocol (MCP) lets a separate client ask Lab to use
authorized tools. That client can be a regular program or an AI-assisted agent. You choose the task and runtime. An administrator issues a
scoped credential, and you approve the test package and any service
activation. You can watch the test in Web. Direct source deployment requires
a bound workspace and a stopped Kodi, with additional review where required.
If the client uses an AI model, you configure the model, provider and costs
in that client. [Client setup](development-only.md#optional-client-assisted-development)

<a id="v07-kodi-lab-and-kodi-agent-toolkit"></a>

## Kodi Lab and Kodi Agent Toolkit

[![Kodi Lab runs Kodi and checks device access. Kodi Agent Toolkit can independently check source and handle packages and media.](../images/kodi-lab-visuals/architecture/v07-lab-and-toolkit.webp)](../images/kodi-lab-visuals/architecture/v07-lab-and-toolkit.svg)

Kodi Lab runs native tests and controls access to managed and external Kodi.
[Kodi Agent Toolkit](https://github.com/kcook98765/kodi-agent-toolkit) is a
companion project for local source validation, packaging guidance, portable
skills and media tools. It can run independently or help transfer approved
ZIPs and media to or from Lab. Either project can be used without AI.
[kcook-lab-repo](https://github.com/kcook98765/kcook-lab-repo) separately
distributes selected public Kodi add-ons.

<a id="v10-authorization-and-trust-boundaries"></a>

## Authorization and trust boundaries

[![Web and MCP credentials use separate access checks. Target grants and operation approvals govern each request.](../images/kodi-lab-visuals/architecture/v10-authorization-and-trust.webp)](../images/kodi-lab-visuals/architecture/v10-authorization-and-trust.svg)

Think of a connection, a credential and permission to act as separate checks.
Pairing a device does not grant a client access. External screenshots and
navigation start off, and playback and volume use separate one-shot approvals.
Use trusted add-ons and media in managed Kodi, and keep Lab's listeners and
private feeds on trusted networks. See [Security and Privacy](security-and-privacy.md)
for network, Vault, client and media boundaries.

<a id="v11-managed-runtime-and-profile-lifecycle"></a>

## Runtime and profile lifecycle

[![One reviewed Kodi version can run at a time. Preparing creates a working profile. Stop before saving or loading a snapshot.](../images/kodi-lab-visuals/architecture/v11-managed-runtime-lifecycle.webp)](../images/kodi-lab-visuals/architecture/v11-managed-runtime-lifecycle.svg)

Approve the runtime in **Kodi Runtimes**, then use **Prepare profile**,
**Start** and **Stop** in **Managed Kodi**. Each version retains one working
profile, and only one managed Kodi runs at a time per site. Stop before
switching versions or saving or loading a snapshot. Loading a snapshot
replaces the working profile and requires its compatible runtime and any
referenced sample pack. [Reviewed Kodi versions](status.md#reviewed-managed-kodi-versions)

## Storage and media handling

The site keeps profiles, snapshots, sample libraries, package approvals,
credentials and private media under their respective access rules. Manage
snapshots and recordings separately. The browser session or client credential
that issued an original recording controls its retrieval. An authorized
client can submit a selected file for Web administrators to open in
**Media Review**.

An optional host archive exports files to storage you manage. Manual export,
configured automatic categories and individually approved complete Toolkit
walkthrough exports have separate requirements. Your exported files are
under your own storage and retention policy. See
[recordings and exports](security-and-privacy.md#recordings-and-exports).

<a id="edit-and-export"></a>

[Technical and Contributor Resources](technical-resources.md) links to
detailed setup, tool contracts and the original illustration sources.
