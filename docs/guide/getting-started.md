# Shared installation and getting started

Install one site, then choose [Development Only](development-only.md),
[Production Integration](production-integration.md), or [Combined Use](combined-use.md).
You can sign in and configure the site without any coding agent, MCP client,
model subscription or API key. Production-only users can skip managed
runtime acquisition.

## Supported hosts and runtimes

| Platform | Recorded scope |
| --- | --- |
| Ubuntu 24.04 amd64 | Reference Linux host with rootful Docker Engine and Compose. The earlier clean install and the later archive-capable bundle have separate [exact qualification records](status.md#evidence-baseline). |
| Windows 11 amd64 with Ubuntu 24.04 WSL2 | Docker Desktop with WSL integration and Linux containers. Earlier scoped qualification covered fresh bootstrap and native Omega. See [qualified WSL2 scope](../WINDOWS-WSL2-INSTALL.md#qualified-managed-v2-scope). Native Matrix 19.5, current in-place update, recording and archive paths have separate open qualification. |
| Native Windows server, macOS, ARM64 | Outside the established Lab host qualification. A Windows device running Kodi can be a separate external target under [Production Integration](production-integration.md). |

| Reviewed Linux amd64 runtime | Notes |
| --- | --- |
| Omega 21.3 | Start here. Reviewed Ubuntu package recipe and native screenshots. |
| Nexus 20.5 | Reviewed Ubuntu package recipe and native screenshots. |
| Matrix 19.5 | Legacy. Reviewed Jammy binaries with dated embedded FFmpeg. Use trusted media and reviewed add-ons. Native Windows/WSL2 Matrix qualification remains open. |
| Piers 22.0 RC2 | Development preview requiring exact recipe approval. Live viewing and navigation are available. The reviewed X11/GLES native screenshot path may return no pixels. |

[Full runtime and recipe matrix](../MANAGED-V2-FRESH-INSTALL.md#reviewed-runtimes) ·
[Runtime lifecycle diagram](../images/kodi-lab-visuals/architecture/v11-managed-runtime-lifecycle.svg)

## Prepare the host

On Ubuntu, install Git, Python 3.12 with venv support, Bash, coreutils,
`iproute2`, `uv`, rootful Docker Engine and Compose 2.24.4 or newer. Use an
ordinary account with access to the intended Docker engine. Internet access is
needed for initial dependencies and reviewed runtime acquisition. Node is for
development checks. On WSL2, keep the source and managed state on the Linux
filesystem and use the Docker Desktop engine rather than a second WSL daemon.

Plan for about 20 GiB for one initial runtime, around 32 GiB for ordinary
single-runtime use, or around 48 GiB for four retained runtime images. Allow
extra space for staged images, acquisition, backups and media. These are
planning figures, separate from installer checks. The installer requires at
least 8 GiB free on its destination. Managed Prepare and Start also require
8.125 GiB available on the managed-state filesystem. The reference is one
managed Kodi at a time, and a universal minimum RAM figure has not been
qualified. [Installer prerequisites](../HOST-INSTALLER.md#prerequisites) ·
[Capacity and exact evidence](../LINUX-SOURCE-INSTALL.md#prerequisites-and-capacity)

## Install from a reviewed source revision

Use a fresh destination with empty application and managed volumes. The
command below selects the documented baseline. Inspect the checkout and
installer before running it.

```sh
git clone https://github.com/kcook98765/kodi-lab.git
cd kodi-lab
git checkout --detach c528051126110ee7a426e7fe76623a3224df3747
git rev-parse HEAD
python3 scripts/install.py bootstrap --revision c528051126110ee7a426e7fe76623a3224df3747
```

The version check must report the same full commit. Select the intended
private repository address and enter the administrator password when prompted.
The installer builds and verifies a local bundle, records its identity and
checks Web, broker and repository health. Retain the private
`INSTALLATION.json` and bundle. If an authorized operator supplies the retained bundle, start with the
[low-level Linux staging procedure](../LINUX-SOURCE-INSTALL.md#clone-and-stage-the-application).
Compare the bundle SHA-256 with the operator's record and run the bundle
verifier to check the included package and Bridge artifacts. The
[qualification record](status.md#evidence-baseline) distinguishes this route
from the source bootstrap and the historical WSL2 installation.

- [Ubuntu installer options and observed defaults](../HOST-INSTALLER.md#fresh-ubuntu-installation)
- [Windows/WSL2 checkout and PowerShell paths](../WINDOWS-WSL2-INSTALL.md#install)
- [Low-level Linux staging and verification](../LINUX-SOURCE-INSTALL.md#clone-and-stage-the-application)

## First login and next task

1. On the installation computer, open `http://127.0.0.1:18100/login` and
   sign in with the password entered during setup. Confirm a healthy
   **Web**, **broker** and **repository** using the installation helper's
   [status command](../HOST-INSTALLER.md#start-stop-and-diagnose).
2. For development, open **Kodi Runtimes**, select Omega 21.3 and choose
   **Show version and next step**. Review the exact recipe, select
   **I reviewed this runtime and action**, then choose **Approve this setup
   action**. Wait for the runtime to be **Ready**. In **Managed Kodi**, use **Prepare
   profile**, **Start**, **View**, then **Stop**. Continue with
   [Development Only](development-only.md) for the full no-agent and optional
   client workflows.
3. For an existing device, go to **External Production Kodi** and select
   **Connect**. Continue with [Production Integration](production-integration.md)
   before enabling any optional control. For both routes, use
   [Combined Use](combined-use.md).

The default Web and MCP endpoints are local. For another device, follow the
[explicit trusted LAN or HTTPS configuration](../WEB-NETWORKING.md).
LAN Web access and MCP authority are separate. Keep Web, MCP and private
feeds off public listeners. HTTP carries unencrypted traffic. Store credentials
privately and share only sanitized diagnostic excerpts.

## Maintenance and recovery

Start, stop and diagnose with the installation helper, which binds the saved
Docker engine and Compose project. A stopped site still retains its state.
Use the [managed-v2 update procedure](../MANAGED-V2-FRESH-INSTALL.md#update-a-managed-v2-site)
for a compatible existing site. Quiesce workloads and preserve the verified
bundle, receipt, application backup, runtime images, snapshots and related media
before applying the [upgrade and rollback procedure](../LINUX-V1-UPGRADE-ROLLBACK.md).
Restore compatibility depends on the exact source, bundle and state. WSL2
fresh installation is a separate lane from WSL2 upgrade acceptance.

For retirement, stop managed Kodi and then the site, verify recoverable
exports, and identify the exact project-owned resources before authorizing
their removal. Remove only resources deliberately selected for retirement.
Retain external media exports and recovery copies. The installer help lists
the supported lifecycle commands for its recorded version.

If a check fails, preserve the installation destination and last completed
receipt stage. Start with [diagnostics and safe reporting](reference.md#troubleshooting-and-reporting).
