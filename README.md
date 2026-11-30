# Kodi Lab

Kodi Lab gives Kodi add-on and skin developers a managed Kodi runtime to use
with a coding agent. The agent can install and run an add-on, edit a private
workspace, and check what happened in Kodi. The Web interface gives an
administrator control of the Lab and an optional live view of Kodi. Use your
own coding agent and model.

## Choose your home view

New installations open **Essential**, which shows the selected Kodi version,
its state and ownership, private review results, and storage
notices. Open the optional first-run checklist to review one runtime, connect
an external agent if desired, review maintenance and copy a starter prompt.
Select **Hide checklist** when you are ready to work.

Use **Home view** to switch to **Advanced** for the full overview and existing
administration routes. Existing installations default to Advanced until you
choose a view. The preference is kept by the browser. You can switch views
while Kodi is running. Use the dedicated **Managed Kodi** page for passive
viewing, Take Control and Release Control.

## Start developing with an agent

1. **Install Kodi Lab.** Follow the [Ubuntu installation guide](docs/HOST-INSTALLER.md)
   for Ubuntu 24.04 amd64, rootful Docker Engine, Compose V2 and Python 3.12.
   Start with a reviewed source revision and empty volumes. For existing
   managed-v2 sites, use the [in-place update guide](docs/MANAGED-V2-FRESH-INSTALL.md#update-a-managed-v2-site).
   See the [Windows 11/WSL2 guide](docs/WINDOWS-WSL2-INSTALL.md) for its separately
   qualified scope.
2. **Acquire one runtime.** Sign in as administrator at `http://127.0.0.1:18100/login`
   (the default). From **Essential** or **Kodi Runtimes**, review and approve one version, then wait
   for **Ready**. The reviewed Ubuntu Omega 21.3 runtime is the recommended first choice. Lab downloads, verifies and
   prepares the runtime files after approval.
3. **Issue an agent credential.** In **Agents**, create a client, grant
   **Trusted Managed Lab**, and issue a bearer token. Use this full development
   role with a trusted agent and a Lab intended for development.
4. **Connect your coding agent.** Use the default local endpoint
   `http://127.0.0.1:18100/mcp` and keep the token in private configuration.
   The [Toolkit's OpenCode setup](https://github.com/kcook98765/kodi-agent-toolkit/blob/main/docs/opencode-agents.md)
   provides skills, a managed role and a connection example. Use the
   [networking guide](docs/WEB-NETWORKING.md) for other listener configurations.
5. **Ask for an ordinary development task.** For example, “Use the Omega Lab
   runtime to test this add-on. Verify that it runs, make the requested change,
   check it in Kodi, then stop Kodi and release ownership.”

The authorized agent can acquire ownership, **Prepare** the working profile on
first use, and **Start** and **Stop** Kodi. It can submit a package for native
repository installation, verify execution, and deploy ordinary edits from its
workspace. Kodi resolves dependencies from the approved private feed. A
missing catalog entry needs host operator approval, and service activation
requires explicit consent. Client permissions can also prompt for local
validation or ZIP transfer. See the [managed development procedures](docs/MCP-TOOLS-AND-PERMISSIONS.md#managed-kodi)
and [setup comparison](docs/DEVELOPMENT-SETUP.md).

## Review an agent's results

Ask your agent to submit a selected screenshot or video and include its
private link in the task report. Open **Media Review** from either home view
to watch, download or delete review copies. Sign in to the Lab to use a link.
[Media Review and private handoff](docs/MEDIA-REVIEW.md)

## Use Kodi from the browser

In **Managed Kodi**, select **View** to watch a running profile without taking
input ownership from the agent. **Take Control** gives you exclusive input for
a limited time. **Release Control** returns to viewing and lets the agent
resume input when its claim is still valid. You can also develop manually
using **Prepare**, **Start** and **Stop** in the Web interface. Manual use needs
only the Lab, one acquired runtime and the administrator login.
[Viewer and lifecycle details](docs/MANAGED-V2-FRESH-INSTALL.md#watch-managed-kodi-during-development)

## Add features as needed

- **Additional runtimes** for version-specific testing. Acquire Nexus 20.5,
  legacy Matrix 19.5 or development-preview Piers 22.0 RC2 as needed.
  [Reviewed runtime matrix](docs/MANAGED-V2-FRESH-INSTALL.md#reviewed-runtimes)
- **Sample libraries** for add-ons and skins that need media fixtures.
  [Sample-library setup](docs/MANAGED-SAMPLE-LIBRARIES.md)
- **Credential Vault** for administrator-approved add-on credential use.
  [Vault and manual Kodi entry](docs/CREDENTIAL-VAULT.md)
- **Network access** for work that needs LAN or internet access inside Kodi.
  Ordinary development uses an isolated network and private feed.
  [Managed network policy](docs/MANAGED-V2-FRESH-INSTALL.md#managed-kodi-network-access)
- **Snapshots** for keeping and restoring stopped Kodi profiles.
  [Profile snapshots, backups and recovery](docs/MANAGED-V2-FRESH-INSTALL.md#state-and-recovery)
- **Recording and HD capture** for private review on supported runtime images.
  [Managed recording](docs/MANAGED-RECORDING.md)
- **External Kodi targets** with separate Bridge pairing and per-target grants.
  [External registration](docs/LINUX-V1-INSTALL.md#install-and-pair-a-remote-kodi-bridge)
- **Publication preparation** using the Toolkit with local media or private
  Lab exports. [Toolkit publication guide](https://github.com/kcook98765/kodi-agent-toolkit/blob/main/docs/publication.md)

See the [Alpha first-run guide](docs/ALPHA.md) for support and troubleshooting.
The [project responsibilities](docs/DEVELOPMENT-SETUP.md#project-responsibilities)
describe how Kodi Lab and the independently usable Toolkit fit together.
