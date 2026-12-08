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

On fresh Ubuntu 24.04 amd64, install the host tools from Ubuntu's package
repository. Internet access and working certificate validation are required
for the initial downloads and any later runtime acquisition.

```sh
sudo apt update
sudo apt install git python3 python3.12-venv bash coreutils iproute2 curl ca-certificates
```

Install [Astral uv](https://docs.astral.sh/uv/getting-started/installation/) for
your regular user. Reopen the shell if needed so `uv` is on your `PATH`.
Set up [Docker's Ubuntu apt repository](https://docs.docker.com/engine/install/ubuntu/#install-using-the-apt-repository)
and install rootful Docker Engine and the Compose plugin.

```sh
sudo apt install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
```

Follow [Docker's Linux post-installation steps](https://docs.docker.com/engine/install/linux-postinstall/#manage-docker-as-a-non-root-user)
for ordinary-user access to the local daemon. Membership in the `docker` group
grants root-equivalent control of the daemon. If membership changed, sign out
and back in. Run these checks as the user who will run the installer.

```sh
git --version
python3 --version
venv_check=$(mktemp -d)
python3 -m venv "$venv_check/venv" && rm -r -- "$venv_check"
uv --version
docker context inspect --format '{{.Endpoints.docker.Host}}'
docker info --format '{{.OSType}}/{{.Architecture}}'
docker compose version --short
```

Expect Python 3.12, a successful venv check, `unix:///var/run/docker.sock`,
a Linux amd64 or x86_64 engine and Compose 2.24.4 or newer. Docker Engine
29.10.1 and Compose 5.8.1 were used in the reviewed Ubuntu installation.
Use the [Windows setup](../WINDOWS-WSL2-INSTALL.md#install) for WSL2. It
uses Docker Desktop and keeps the checkout and managed state on the Linux
filesystem.

Budget about 20 GiB for an initial runtime, 32 GiB for regular use of one
runtime, or 48 GiB for four retained runtime images. Set aside extra space for
downloads, staged images, backups and media. The installer checks for at least
8 GiB free at the destination. **Prepare profile** and **Start** require
8.125 GiB available on the managed-state filesystem. There is no established
minimum RAM figure for all workloads. Check that the Web and repository
ports are free. If you plan to install managed Kodi, check that Docker has
free bridge subnets. [Installer network defaults](../HOST-INSTALLER.md#fresh-ubuntu-installation) ·
[Storage planning](../LINUX-SOURCE-INSTALL.md#prerequisites-and-capacity)

## Choose an installation path

For [Kodi Lab v1.0.0rc2 Alpha](https://github.com/kcook98765/kodi-lab/releases/tag/v1.0.0rc2), download
[install.py](https://github.com/kcook98765/kodi-lab/releases/download/v1.0.0rc2/install.py) and
[SHA256SUMS](https://github.com/kcook98765/kodi-lab/releases/download/v1.0.0rc2/SHA256SUMS) into the same directory.
After preparing the host above, inspect the script and run this as your
ordinary user:

```sh
sha256sum -c SHA256SUMS &&
  python3 install.py bootstrap --revision 36f7706e498b8eaa772db7c798f23caf1ef69a3e
```

The installer fetches the exact release source, builds the application bundle
locally, and prompts you to set an administrator password. No prebuilt image
download is required.

You can inspect and install from a checkout using the steps below. For
explicit build and configuration steps, see the
[manual Linux source build](../LINUX-SOURCE-INSTALL.md#clone-and-stage-the-application).
All routes lead to the same Web setup, with manual development or optional
OpenCode.

## Install from a reviewed source revision

Start in an empty parent directory on a Linux filesystem. Choose a fresh,
writable installation destination outside the checkout with empty application,
repository and managed state. Inspect the detached checkout and installer
before running bootstrap. Use the same full commit for checkout and bootstrap.

```sh
git clone https://github.com/kcook98765/kodi-lab.git
cd kodi-lab
git checkout --detach 36f7706e498b8eaa772db7c798f23caf1ef69a3e
git rev-parse HEAD
python3 scripts/install.py bootstrap --revision 36f7706e498b8eaa772db7c798f23caf1ef69a3e
```

Check that `git rev-parse HEAD` prints the full commit above. When prompted,
choose a stable private IPv4 address assigned to the installation host and set
an administrator password at the hidden prompt. Leave the Web listener on its
default loopback address. The installer builds and verifies a local bundle and
checks Web, broker and repository health. Keep the verified bundle, its
application image archive and the private `INSTALLATION.json` receipt.

The downloaded installer without a revision selects current main. Main can
produce different bundles even when their package version is the same. Use
the full commit above to repeat the reviewed install.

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
3. To run Kodi for add-on or skin testing, start under **Advanced → Kodi Runtimes**
   with Omega 21.3 and follow [Development Only](development-only.md).
   To connect a Kodi device you already use, follow [Production Integration](production-integration.md).
   You can do both from one site with [Combined Use](combined-use.md).

The loopback address points to the computer running the browser. If the
installation host is headless and you already administer it over SSH, run
this on your client. Substitute your SSH account and host, keep the SSH
session open, then open `http://127.0.0.1:18100/login` in the client browser.

```sh
ssh -o ExitOnForwardFailure=yes -N -L 127.0.0.1:18100:127.0.0.1:18100 operator@lab-host.example
```

If client port 18100 is busy, change the first port in the forwarding
argument and the port in the client browser URL. Use the configured Web
port on the target side if you chose a different installer port. Web and
MCP listen locally by default. See [optional LAN and HTTPS access](../WEB-NETWORKING.md)
if you need a different access mode.
[Security and Privacy](security-and-privacy.md) explains how to protect Web,
optional client access and the private package feeds.

## Maintenance and recovery

Stop managed Kodi in Web and wait for **Stopped** before stopping the site.
The receipt-bound helper stops the saved Compose project and retains its
containers and volumes. To restart the site, run Stop then Start. After a
host reboot, wait for Docker and the configured repository address to be
ready, then run Start and Status. The stock installer has no boot service.

```sh
site="$HOME/kodi-lab-install"
python3 "$site/kodi-lab.py" stop --directory "$site"
python3 "$site/kodi-lab.py" start --directory "$site"
python3 "$site/kodi-lab.py" status --directory "$site"
```

Confirm all three services are healthy. Start managed Kodi separately in
Web when you need it. If setup fails, keep the destination and the last
completed receipt stage, then use
[installation troubleshooting](reference.md#troubleshooting-and-reporting).

Before a compatible [site update](../MANAGED-V2-FRESH-INSTALL.md#update-a-managed-v2-site),
stop workloads and preserve the verified bundle, receipt, application backup,
runtime images and reviewed selectors, managed state, snapshots and related
media. Keep private copies outside the source volumes and verify an isolated
restore. Use the [recovery inventory](../MANAGED-V2-FRESH-INSTALL.md#state-and-recovery)
and the [upgrade and rollback procedure](../LINUX-V1-UPGRADE-ROLLBACK.md).
Check the applicable [Windows limits](status.md#tested-hosts) before updating
a WSL2 site.

If you retire a site, stop managed Kodi and then the site. Verify your
recovery copies and exports first. Use the installer help for your version to
identify and select the site's resources for removal. Keep external media
exports and recovery copies.
