# Kodi Lab

Kodi Lab gives Kodi add-on and skin developers managed Kodi runtimes for native
testing. Use the Web interface to run, view and control Kodi, keep recovery
snapshots, and review private screenshots and recordings. An authorized coding
agent can also test add-ons and edit a private development workspace. Manual
operation needs only Kodi Lab, an administrator login and one acquired runtime.

**Kodi Forum:** [Project discussion](https://forum.kodi.tv/showthread.php?tid=388999) for community questions and feedback.
Use [GitHub Issues](https://github.com/kcook98765/kodi-lab/issues) for reproducible defects and development tracking.

## Release status

Kodi Lab is available as source. There is no published GitHub software release
or official public Alpha package. The `v1.0.0rc2` release is a draft. The
`1.0.0rc2` package version also appears in development builds, so use the
source commit and installation receipt to identify an exact candidate. See the
[release readiness and qualification record](https://github.com/kcook98765/kodi-lab/issues/499).

## Install from source

| Host | Install and qualification |
| --- | --- |
| **Ubuntu 24.04 amd64** | Use the downloaded Python bootstrap or a reviewed Git checkout with rootful Docker Engine and Compose V2. [Ubuntu installation](docs/HOST-INSTALLER.md) |
| **Windows 11 amd64** | Use Ubuntu 24.04 under WSL2, Docker Desktop in Linux-container mode with WSL integration, and the documented PowerShell bootstrap. Keep checkout and Lab data on the Linux filesystem. Fresh bootstrap and managed Omega 21.3 workflows were qualified. Matrix, Nexus and Piers had catalog checks in that qualification. In-place updates and recording have separate Windows qualification limits. [Windows 11/WSL2 installation](docs/WINDOWS-WSL2-INSTALL.md) |

The host needs Git, Python 3.12 with venv support, Bash, `iproute2`, coreutils,
`uv`, Docker Compose 2.24.4 or newer, internet access for the initial downloads,
and free space for images, profiles and recovery copies. Use a fresh
destination and empty volumes. See the
[prerequisites and capacity guidance](docs/HOST-INSTALLER.md#prerequisites).
Existing managed-v2 installations use the
[in-place update procedure](docs/MANAGED-V2-FRESH-INSTALL.md#update-a-managed-v2-site).
Native Windows server operation, macOS and ARM64 are outside the qualified scope.

## First run

1. Sign in with the administrator password chosen during installation. The
   default Web address is `http://127.0.0.1:18100/login`.
2. From **Essential** or **Kodi Runtimes**, review and approve one runtime, then
   wait for **Ready**. Start with **Kodi 21.3 Omega**. Kodi Lab downloads and
   verifies the selected runtime after approval.
3. To work manually, open **Managed Kodi**, select the runtime, then
   **Prepare** on first use and **Start**. Use **View** for passive watching,
   **Take Control** for exclusive input, and **Release Control** to hand back
   input. **Stop** retains your working profile. Before handing work to an
   agent, use **Release managed ownership** if the administrator holds it.
   [Managed Kodi and recovery](docs/MANAGED-V2-FRESH-INSTALL.md)

**Essential** is the default home view for new sites. It shows your runtime,
ownership, private review results, storage notices and an optional first-run
checklist. Switch **Home view** to **Advanced** for the full overview and
administration links. Existing sites start in Advanced until you select a
preference. Both views use the same permissions.

## Optional coding agent setup

In **Agents**, the administrator creates a client, grants **Trusted Managed
Lab** to a trusted agent for development, and issues a private bearer token.
Configure a compatible authenticated MCP client with the default local
endpoint `http://127.0.0.1:18100/mcp`. Use your own agent and model. Keep the
token in private client configuration. [Agent setup and permissions](docs/DEVELOPMENT-SETUP.md#when-someone-needs-to-act)

During ordinary work the authorized agent can acquire ownership, prepare,
start and stop Kodi, install an admitted package, deploy edits from its private
workspace while Kodi is stopped, verify the result, and release ownership.
Missing dependency approvals belong to the host operator. Service activation
requires explicit consent. The
[managed workflows](docs/MCP-TOOLS-AND-PERMISSIONS.md#managed-kodi) define the
operations permitted by the credential and target.

[Kodi Agent Toolkit](https://github.com/kcook98765/kodi-agent-toolkit) is
independently usable. It adds source validation, portable skills, packaging
guidance and optional OpenCode presets. Kodi Lab's Web and MCP workflows can
operate without the Toolkit. The documented Toolkit ZIP transfer, recording
export and media handoff commands use its CLI. See the
[project setup comparison](docs/DEVELOPMENT-SETUP.md).

For routine managed installs, Kodi Lab uses its own private development package feed.
[kcook-lab-repo](https://github.com/kcook98765/kcook-lab-repo) is a separate
public distribution repository. Each works independently.

## Optional features and support

- **Other runtimes** for version-specific testing. Review the scope for Nexus
  20.5, legacy Matrix 19.5 and development-preview Piers 22.0 RC2.
  [Reviewed runtime matrix](docs/MANAGED-V2-FRESH-INSTALL.md#reviewed-runtimes)
- **Sample libraries** for controlled media fixtures.
  [Sample-library setup](docs/MANAGED-SAMPLE-LIBRARIES.md)
- **Credential Vault** for administrator-approved use of scoped aliases.
  [Vault and manual Kodi entry](docs/CREDENTIAL-VAULT.md)
- **Snapshots and backups** for stopped profiles and recovery.
  [State and recovery](docs/MANAGED-V2-FRESH-INSTALL.md#state-and-recovery)
- **Screenshots, recording and Media Review** for private handoff. Keep
  originals within their issuing credential or session. Review media before
  sharing it. [Managed recording](docs/MANAGED-RECORDING.md) ·
  [Media Review](docs/MEDIA-REVIEW.md)
- **Managed network access** when a task needs it. Routine development uses an
  isolated network. Keep Web, MCP and the private feed off the public Internet.
  [Managed network policy](docs/MANAGED-V2-FRESH-INSTALL.md#managed-kodi-network-access) ·
  [Web networking](docs/WEB-NETWORKING.md)
- **External Kodi targets** with separate Bridge pairing and per-target grants.
  [External setup](docs/LINUX-V1-INSTALL.md#install-and-pair-a-remote-kodi-bridge)

Use controlled media and add-ons you trust. Managed isolation is for
development. See the [first-run and troubleshooting guide](docs/ALPHA.md).
