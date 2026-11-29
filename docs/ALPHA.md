# Kodi Lab Alpha

The Alpha is for developers evaluating add-ons, services, plug-ins and skins
in managed Kodi. Start with a single Linux amd64 site and Kodi Omega 21.3.
Keep source in your project repository and use controlled media and add-ons
you trust. Managed Kodi isolation is designed for development.

## Install and sign in

Follow the [Ubuntu installation guide](HOST-INSTALLER.md) with its
prerequisites and exact source revision. The default Web and agent listener is
loopback. Access it on the host or through a protected connection. Keep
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
3. In **Managed Kodi**, select Omega, **Prepare**, and **Start**. Wait for
   native Kodi and the authenticated Bridge. Open **View Screen** to watch.
   Use **Take Control** for input and **Release Control** before agent input.

## First add-on task

1. Choose an inert Python program example or a new project. Give it its own
   add-on ID and a script that writes a distinctive benign log message inside
   Kodi. Keep the source and ZIP outside the runtime profile.
2. Set up the [Kodi Agent Toolkit](https://github.com/kcook98765/kodi-agent-toolkit).
   Use its locked static environment for the intended Kodi generation. Validate
   manifest, Python API use and package layout. For Kodi repository submission,
   include the official checker result and resolve or explain each diagnostic.
3. In **Agents**, create a client with **Trusted Managed Lab**. Connect
   OpenCode with the Toolkit's
   [managed profile](https://github.com/kcook98765/kodi-agent-toolkit/blob/main/docs/opencode-agents.md).
   Check skill discovery and the authenticated tool list. Keep the bearer
   credential out of project files, prompts, recordings and screenshots.
4. Ask the agent to select Omega, acquire ownership, and use the Toolkit's
   binary upload to obtain an admitted ZIP digest. Install by exact ID, version
   and digest through the native managed repository. Have the administrator
   approve dependency catalog inputs where needed. Check the receipt and
   confirm actual behavior with a launch and fresh log or UI observation.
5. Change the benign log message. Use the private workspace tools to edit
   and check the file digest. Stop Kodi, deploy, Start, and observe the new
   message. Stop and release ownership at the end.

[Tool contracts and permissions](MCP-TOOLS-AND-PERMISSIONS.md) ·
[Dependency approval](MANAGED-V2-FRESH-INSTALL.md#approve-dependencies-for-native-installs)

## Operator workflows

| Task | Procedure |
| --- | --- |
| Use another Kodi release | Stop the current runtime. Select the reviewed version, prepare it once and start it. [Runtime matrix and sources](MANAGED-V2-FRESH-INSTALL.md#reviewed-runtimes) |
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
- Matrix 19.5 is a legacy runtime. Windows 11/WSL2 results cover earlier
  profiles and features described in the Windows guide. Native Matrix 19.5
  and recording acceptance on Windows remain open.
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
