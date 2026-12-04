<a id="shared-installation-and-getting-started"></a>

# Getting Started

Install Kodi Lab on a host you control and sign in to its Web interface. The
same installation supports [testing add-ons and skins](development-only.md),
[connecting a Kodi device](production-integration.md), or [both](combined-use.md).
You can complete setup manually without an AI provider, MCP client, Toolkit
or [Credential Vault](security-and-privacy.md#the-credential-vault-is-optional).
You can also connect an existing Kodi device without downloading a managed
runtime. [Using Kodi Lab Without AI](using-kodi-lab-without-ai.md)

## Supported hosts and runtimes

Ubuntu 24.04 amd64 is the reference host. Windows 11 amd64 with Ubuntu 24.04
under WSL2 has a tested fresh setup using Docker Desktop in Linux-container
mode. Check [the compatibility table](status.md#tested-hosts) for the limits of
that path and [the Kodi version table](status.md#reviewed-managed-kodi-versions)
before choosing a test runtime. Start with Omega 21.3 for managed development.

## Prepare the host

On Ubuntu, install Git, Python 3.12 with venv support, Bash, coreutils,
`iproute2`, `uv`, rootful Docker Engine and Compose 2.24.4 or newer. Use an
ordinary account with access to the intended Docker engine. You need Internet
access for initial dependencies and for downloading a managed runtime. On WSL2,
keep the checkout and managed state on the Linux filesystem and use the Docker
Desktop engine. [Installer prerequisites](../HOST-INSTALLER.md#prerequisites) ·
[Windows setup](../WINDOWS-WSL2-INSTALL.md#install)

Budget about 20 GiB for an initial runtime, 32 GiB for regular use of one
runtime, or 48 GiB for four retained runtime images. Set aside extra space for
downloads, staged images, backups and media. The installer checks for at least
8 GiB free at the destination. **Prepare profile** and **Start** require
8.125 GiB available on the managed-state filesystem. There is no established
minimum RAM figure for all workloads.
[Storage planning](../LINUX-SOURCE-INSTALL.md#prerequisites-and-capacity)

## Install from a reviewed source revision

Use a fresh destination with empty application and managed volumes. Inspect
the checkout and installer before running it.

```sh
git clone https://github.com/kcook98765/kodi-lab.git
cd kodi-lab
git checkout --detach c528051126110ee7a426e7fe76623a3224df3747
git rev-parse HEAD
python3 scripts/install.py bootstrap --revision c528051126110ee7a426e7fe76623a3224df3747
```

Check that `git rev-parse HEAD` prints the full commit above. When prompted,
choose the intended private repository address and enter an administrator
password. The installer builds and verifies a local bundle and checks the Web,
broker and repository services. Keep the bundle and the private
`INSTALLATION.json` receipt so you can identify and recover the installation.

- [Ubuntu installer options](../HOST-INSTALLER.md#fresh-ubuntu-installation)
- [Windows/WSL2 steps and PowerShell commands](../WINDOWS-WSL2-INSTALL.md#install)
- [Advanced Linux setup using a verified bundle](../LINUX-SOURCE-INSTALL.md#clone-and-stage-the-application)

For a bundle provided by an authorized operator, compare its SHA-256 with the
operator's record and run the bundle verifier to check the included packages
and Bridge add-on. [Build and verification records](status.md#evidence-baseline)

## First login and next task

1. On the installation computer, open `http://127.0.0.1:18100/login` and
   sign in with the password entered during setup.
2. Use the installation helper's [status command](../HOST-INSTALLER.md#start-stop-and-diagnose)
   to confirm that **Web**, **broker** and **repository** are healthy.
3. To run Kodi for add-on or skin testing, follow [Development Only](development-only.md).
   To connect a Kodi device you already use, follow [Production Integration](production-integration.md).
   You can do both from one site with [Combined Use](combined-use.md).

Web and MCP listen locally by default. For access from another device, use the
[trusted LAN or HTTPS setup](../WEB-NETWORKING.md).
[Security and Privacy](security-and-privacy.md) explains how to protect Web,
optional client access and the private package feeds.

## Maintenance and recovery

Use the installation helper to start, stop and diagnose the saved Docker
engine and Compose project. Stopping the site retains its state. If setup
fails, keep the destination and the last completed receipt stage, then use
[installation troubleshooting](reference.md#troubleshooting-and-reporting).

Before a compatible [site update](../MANAGED-V2-FRESH-INSTALL.md#update-a-managed-v2-site),
stop workloads and preserve the verified bundle, receipt, application backup,
runtime images, snapshots and related media. Match the source, bundle and
state when restoring. Follow the [upgrade and rollback procedure](../LINUX-V1-UPGRADE-ROLLBACK.md).
Check the applicable [Windows limits](status.md#tested-hosts) before updating
a WSL2 site.

If you retire a site, stop managed Kodi and then the site. Verify your
recovery copies and exports first. Use the installer help for your version to
identify and select the site's resources for removal. Keep external media
exports and recovery copies.
