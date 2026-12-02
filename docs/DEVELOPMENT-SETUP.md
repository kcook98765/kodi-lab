# Choosing a Kodi development setup

Start with the tools you need today. You can keep the same add-on source,
static checks and portable skills when you add a Kodi Lab connection later.
[Toolkit standalone setup](https://github.com/kcook98765/kodi-agent-toolkit/blob/main/docs/installation.md)

| Workflow | Required components and one-time setup | Everyday work | Platforms and limits | Optional components |
| --- | --- | --- | --- | --- |
| Manual add-on development with Toolkit | Add-on source and Python 3.12 for the CLI. Install a matching static lock and acquire the official indexes once for full validation. | Discover the add-on, edit in your editor, run static checks and review the official checker diagnostics. | Native Windows 11 and Linux. Static checks cover source and submission preflight. Native execution needs a separate Kodi test environment. | Editor stubs, local Kodi for manual testing. |
| Agent-assisted source development with Toolkit | A compatible coding agent and its model/provider. Copy the relevant skills and references when using Agent Skills. Install the same Python tools and index cache if the agent will run validation. | Give the agent the project and target version. Ask it to edit and report actual checker results. | Same CLI platforms. OpenCode references were exercised on Linux/WSL2. Other agent clients and native Windows agent execution need their own qualification. | OpenCode presets, Lab for native tests. |
| Manual Kodi Lab | A Lab site, Web administrator login and one acquired runtime. | In Managed Kodi, Prepare on first use, Start, View or Take Control, then Stop. | Ubuntu 24.04 amd64 and the documented Windows 11/WSL2 Linux-container scope. One active managed runtime per site. | Agent credentials, Toolkit, named snapshots and optional runtime features. |
| Kodi Lab and Toolkit with an agent | A Lab site and one acquired runtime, a Trusted Managed Lab client/token, a compatible authenticated MCP agent and its configured model/provider. Copy the relevant Toolkit skills. Install its CLI for binary ZIP transfer and static validation tools for the checks you want. | Ask for normal development work. The agent acquires, prepares if needed, starts, installs or deploys, verifies native behavior, stops and releases. | Same Lab server scope. Repository-first native install covers supported Program, Video plug-in and skin roots. Exact dependency and service approval still applies. | Passive viewing, human input, more runtimes and advanced features. |
| External Kodi integration | Your Kodi device, an accessible Lab connection, registered target, Bridge pairing, and separate per-target grants for an agent. External development also needs the bound source/workspace. | Inspect the explicitly granted device or use authorized external operations. | Device, Bridge and grant determine capability. Managed lifecycle and snapshots apply to Lab-managed profiles. Production and development use distinct target policies. | Toolkit guidance or manual device interaction. [External setup](LINUX-V1-INSTALL.md#install-and-pair-a-remote-kodi-bridge) |
| Media and publication | Local media and Python. Use FFmpeg/ffprobe for video composition and optional Pillow for screenshot/image processing or publication packages. Capture inside Lab only if you want to use its managed display. | Compose and review privately, then prepare checksummed packages or forum text when requested. | Linux is the reference for media and owner upload tooling. The composer accepts bounded silent H.264 MP4s. Actual platform publication needs separate approval and account setup. | Managed capture, captions, mock publication receipts, owner-run upload. [Toolkit media guide](https://github.com/kcook98765/kodi-agent-toolkit/blob/main/docs/recording.md) |

## First use in the Web interface

After signing in to a fresh site, the **Essential** home offers a short,
dismissible checklist. Acquire one reviewed runtime, review the existing
maintenance settings and choose a starter prompt if you want to use an agent.
If you are driving Kodi yourself, open **Managed Kodi** and prepare its
working profile once. An authorized agent can prepare and start Kodi as part
of its ordinary work.

**Home view** is a browser preference. Existing sites and sites without
a supported initialization marker default to **Advanced**. Both home views
lead to the same Managed Kodi, Agents, storage, repository, recovery and
direct administration routes. Mode changes grant no authority.

A credential can be issued before the client successfully authenticates.
The home page reports the last verified authentication of a current
credential when available. Input and lifecycle ownership come from a
separate managed runtime observation. Ask the agent to submit selected
evidence to **Media Review** and include the private Lab link in its report.
A Web recording remains available to its originating browser session.
[Media Review and private handoff](MEDIA-REVIEW.md)
For agent-managed recording, allow the authorized recording commands in
the external client's policy when you need them. Use the issuing credential
for private export. [Toolkit recording workflow](https://github.com/kcook98765/kodi-agent-toolkit/blob/main/docs/recording.md)

**Storage & Maintenance** contains the existing policies, quotas and exact
retirement reviews. Essential summarizes freshness, advisory and recent
verified automatic feed cleanup. Start, package publication and recording
each check the capacity they need. Kodi Lab completes its own verified
operation cleanup. Ask the administrator to review protected or unclassified
storage if space is still insufficient.

## When someone needs to act

| When | Who acts |
| --- | --- |
| Once per site | Host operator installs Lab and sets up administrator access. The default Web and MCP listener is local. |
| For each desired runtime image | Administrator reviews and approves acquisition in Kodi Runtimes. Lab handles download, verification and assembly. Retry and reacquisition require fresh approval. |
| For each working profile | The authorized agent can Prepare an acquired runtime on first use. Prepare sets up the persistent profile and Narrow Bridge and leaves Kodi stopped. Use Web Prepare if working manually. Routine Stop and later Start reuse the profile. |
| For each agent connection | Administrator issues the scoped client credential and grants Trusted Managed Lab. Configure the agent's endpoint, bearer token and client permissions once, then verify discovery. Rotated credentials must be updated in the client. |
| During a development task | The agent checks the generation, acquires the shared owner, starts or stops Kodi, admits an exact ZIP when needed and asks Kodi to install from the private repository. It can use digest-guarded workspace edits, deploy into stopped Kodi, restart, run and gather evidence. It may save or load a named snapshot with task authority and a compatible stopped profile. |
| When approval is needed | The host approves missing or changed dependency catalog inputs. Obtain explicit consent before enabling service code. Follow client prompts for actions such as OpenCode shell commands. Recovery after an unconfirmed exit uses the administrator workflow. Network changes, sample-library selection, Vault entry and grants, and enrolled external target permissions are deliberate administrator actions. |
| When a person wants to watch or drive Kodi | Passive View can run alongside the agent. Take Control reserves input and Release Control hands it back. A human who independently acquired managed ownership should release that claim before the agent starts. |

See the [managed MCP contracts](MCP-TOOLS-AND-PERMISSIONS.md) and [managed
development and recovery guide](MANAGED-V2-FRESH-INSTALL.md).

## Kodi walkthroughs

For a private captioned walkthrough, use a dedicated managed working profile
and select **Kodi Walkthrough** in OpenCode after installing the Toolkit role
and skill. Describe the procedure, desired Kodi version, skin, add-ons or
saved baseline in ordinary language. Lab supplies managed environment and
capture. Toolkit turns verified GUI observations into a walkthrough and
companion files. [Managed capture for walkthroughs](MANAGED-RECORDING.md#instructional-walkthroughs)
 · [Private owner review](MEDIA-REVIEW.md#walkthrough-companions)

## Project responsibilities

| Kodi Lab server | Kodi Agent Toolkit |
| --- | --- |
| Acquires, verifies and runs managed Kodi runtimes. Owns lifecycle, native execution, native installation and Kodi dependency resolution. | Provides portable Kodi development skills, source analysis and validation, version compatibility guidance, official Kodi repository submission checks and general add-on packaging guidance. |
| Owns the Web administrator and viewer, target and MCP authorization, private workspace deployment, snapshots and recovery. | Provides agent configuration examples and optional clients for Lab's published contracts. The installed Lab decides authority and runtime state. |
| Implements native capture, managed sample-library integration, and runtime credential storage and application. | Composes and reviews local media, including verified Lab exports. Generates optional publication packages and forum text. Owner-controlled YouTube authorization and upload run outside Lab. |

The Lab’s private development feed handles managed package admission and
installation. [kcook-lab-repo](https://github.com/kcook98765/kcook-lab-repo)
independently distributes selected public Kodi add-ons.

The Toolkit can reuse Lab receipts when checking exported originals. Independently
supplied local media can use its own hashes and probed stream metadata.
