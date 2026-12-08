# Kodi Lab development first run

[Kodi Lab v1.0.0rc2](https://github.com/kcook98765/kodi-lab/releases/tag/v1.0.0rc2) is the first public Alpha.
See the [current qualification and approval tracker](https://github.com/kcook98765/kodi-lab/issues/552)
and the [historical stabilization record](https://github.com/kcook98765/kodi-lab/issues/499).

This guide is for developers evaluating add-ons, services, plug-ins and skins
in managed Kodi. Start with Ubuntu 24.04 amd64 and reviewed Kodi Omega 21.3.
Use the Web interface for manual development or connect OpenCode for
AI-assisted development. AI is optional; both paths use the same installation.
Keep source in your project repository and use controlled media and add-ons
you trust. Managed Kodi isolation is designed for development.

## Install and sign in

Follow the [Ubuntu installation guide](HOST-INSTALLER.md) with its
prerequisites and exact source revision, or use the
[Windows 11/WSL2 guide](WINDOWS-WSL2-INSTALL.md) within its qualified scope.
The default Web and agent listener binds to loopback. Access it on the host or through a protected connection. Keep
the Lab and its repository off the public Internet. If your devices need LAN
access, review the [networking guide](WEB-NETWORKING.md) and
[repository settings](REPOSITORY-NETWORKING.md).

Use the [capacity guide](LINUX-SOURCE-INSTALL.md#prerequisites-and-capacity).
The 8 GiB installer guard is a free-space floor. Allow additional space for
application images, runtime acquisition, optional media and recovery copies.
For protected container loopback credential entry, use Docker Engine 28 or
newer. Keep application and managed state on local Linux storage.

Plan for at least 20 GiB of free local space for a small single-runtime
site. Allow 32 GiB for regular development with retention and rollback, or
48 GiB if keeping all four reviewed runtime images. These estimates account
for the measured Ubuntu application and Omega installation, retained image
sizes, and documented storage reserves. Allow extra temporary space for a
cold acquisition or application upgrade alongside normal operating usage.

1. Open the configured Web login and sign in with the installer-created
   administrator password. Confirm healthy Web, broker and repository
   services.
2. In **Kodi Runtimes**, select the reviewed Omega recipe. Read the source
   details, start acquisition, and wait for **Ready**.
3. For agent-driven work, open **Agents**, create a client, grant **Trusted
   Managed Lab**, and issue a bearer token. Configure your agent using the
   [Toolkit's OpenCode setup](https://github.com/kcook98765/kodi-agent-toolkit/blob/main/docs/opencode-agents.md)
   or a compatible authenticated MCP client. Verify skill and tool discovery.
   Keep the token in private configuration.

## First add-on task

Choose a project or use a small Python Program add-on that writes a distinctive
log message. Ask the agent to test it on Omega, make one change, confirm the
change inside Kodi, then Stop and release ownership. The agent can acquire the
shared owner, Prepare the acquired runtime if needed, and Start it. Use the
Toolkit's matching static lane to check source and Kodi API use. For repository
submission, review the official checker diagnostics separately from native tests.

The agent admits the exact ZIP and requests native repository installation.
A host operator approves missing dependencies, and service activation requires
explicit consent. The agent can then edit and deploy from its private workspace
while Kodi is stopped, Start, and check a fresh log or UI result.
[Tool contracts](MCP-TOOLS-AND-PERMISSIONS.md) ·
[Dependency approval](MANAGED-V2-FRESH-INSTALL.md#approve-dependencies-for-native-installs)

For manual testing, open **Managed Kodi**, select Omega, then use **Prepare**
and **Start**. To watch a running agent session, use passive **View**. Use
**Take Control** for exclusive input and **Release Control** to return it.
[Setup comparison](DEVELOPMENT-SETUP.md)

## Operator workflows

| Task | Procedure |
| --- | --- |
| Use another Kodi release | Acquire the reviewed version. The agent or Web administrator stops the current runtime, prepares the new profile on first use and starts it. [Runtime matrix and sources](MANAGED-V2-FRESH-INSTALL.md#reviewed-runtimes) |
| Retain or restore a profile | Save a named snapshot after Stop. Load with the exact reviewed runtime image and referenced optional sample pack. [Snapshots and recovery](MANAGED-V2-FRESH-INSTALL.md#state-and-recovery) |
| Allow Kodi outbound access | Enable **Allow network access** explicitly, then Stop and Start. The default is isolated. [Network policy](MANAGED-V2-FRESH-INSTALL.md#managed-kodi-network-access) |
| Review storage | Use **Storage & Maintenance** for inventory, feed retirement, recording storage, snapshot quotas and sample-pack references. Retain rollback inputs. [Feed retirement](qualification/MANAGED-FEED-RETIREMENT.md) |
| Record Kodi | The Web viewer records under the issuing login. Agents record and retrieve under their issuing credential. Use HD 1280×720/5 FPS on a supported image. [Recording and download checks](MANAGED-RECORDING.md) |
| Populate the video library | Generate or import an optional pack. Select it for the stopped profile and scan with Kodi. [Sample libraries](MANAGED-SAMPLE-LIBRARIES.md) |
| Configure add-on credentials | Begin with the empty Credential Vault. Enter an authorized key using protected Web access and approve a narrow alias use. Manual Kodi entry remains available. Kodi and its add-ons can store readable settings in profiles and snapshots. [Vault and manual entry](CREDENTIAL-VAULT.md) |
| Prepare optional publication | Compose and review private exports with Toolkit. External media publication needs its own approval and reviewed artifacts. [Toolkit recording workflow](https://github.com/kcook98765/kodi-agent-toolkit/blob/main/docs/recording.md) |

## Limits and diagnostics

- Piers 22.0 RC2 is a development preview. Live viewing and navigation are
  available. The reviewed image's native screenshot path can return no pixels.
  Use private viewing or standard recording to inspect its display.
- Matrix 19.5 is a legacy runtime. Earlier Windows 11/WSL2 evaluations covered
  [native Matrix](https://github.com/kcook98765/kodi-lab/issues/435)
  and [managed recording](https://github.com/kcook98765/kodi-lab/issues/472)
  on documented builds. They do not establish full Windows/WSL2 qualification
  for the first Alpha. Native Windows Kodi was also tested separately as an
  external target for one scoped navigation action, not as a Lab host or the
  full combined workflow.
- The [offline official-repository dialog exit on Omega 21.3](https://github.com/kcook98765/kodi-lab/issues/564)
  remains open. Treat an abnormal exit as distinct from a clean Stop.
- Managed native installation supports program, video plug-in and skin roots.
  Review mixed program and service packages before allowing their service
  code to execute. A standalone service is outside the managed root install
  contract.
- A reported abnormal exit is distinct from a clean Stop. Keep the operation
  ID, exact generation, error and image identity. [Operator recovery](MANAGED-V2-FRESH-INSTALL.md#state-and-recovery)
- If installation fails, check the native receipt, dependency approval and
  any Kodi dialog before retrying. If an agent tool is missing, check the
  current credential, role, grant and target.
- Collect the Lab commit, platform, reviewed recipe/image identity and
  sanitized observations. Keep private logs, media and profiles out of bug
  reports. [Security reporting](../SECURITY.md)

## Upgrade, roll back or remove

Keep a verified application backup, separate managed-state copy, exact runtime
and bundle identities, installation receipt, and vault recovery inputs.
Durable operation state can affect rollback eligibility.
[Current update and recovery workflow](MANAGED-V2-FRESH-INSTALL.md#update-a-managed-v2-site)

To retire a site, stop its configured services with the saved installer.
Keep the application and broker data, runtime pins and required images,
sample packs, snapshots, repository configuration and credentials together
until recovery copies have been verified. Retire exact site-owned resources
after reviewing their references.
