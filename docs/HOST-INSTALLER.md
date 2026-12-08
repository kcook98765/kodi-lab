# Install Kodi Lab with one entry point

Install from a reviewed source revision using the downloaded bootstrap or a clean
Git checkout. To install [Kodi Lab v1.0.0rc2 Alpha](https://github.com/kcook98765/kodi-lab/releases/tag/v1.0.0rc2),
use the [release-pinned installer instructions](guide/getting-started.md#choose-an-installation-path).
The unpinned development installer below follows current main.

The installer builds and verifies the application bundle and runs the same
initialization commands as the manual installation. It does not install Docker,
change firewall rules, download Kodi automatically, create agent credentials or
enable Windows sign-in startup.

Ubuntu 24.04 amd64 and Windows 11 through Ubuntu 24.04 WSL2 with Docker
Desktop are qualified within their tested scopes. Use the [Windows guide](WINDOWS-WSL2-INSTALL.md)
for its installer and Docker integration. Use empty volumes for a fresh site.
Existing managed-v2 sites use the [in-place update](MANAGED-V2-FRESH-INSTALL.md#update-a-managed-v2-site).
Migration from the retired pre-alpha architecture is unsupported.

## Prerequisites

On Ubuntu 24.04 x86_64, install Git, Python 3.12 with venv support, Bash,
`iproute2`, coreutils, curl, trusted CA certificates,
[uv](https://docs.astral.sh/uv/getting-started/installation/) and rootful
[Docker Engine with Compose](https://docs.docker.com/engine/install/ubuntu/).
Compose must be **2.24.4 or newer**. Configure Docker access for your ordinary
user and sign out and in again if group membership changed. Do not run the
installer with `sudo`. Windows users install Docker Desktop with WSL integration
instead of a second Docker daemon in Ubuntu.

```sh
git --version
python3 --version
uv --version
docker context inspect --format '{{.Endpoints.docker.Host}}'
docker info --format '{{.OSType}} {{.Architecture}}'
docker compose version --short
```

The Docker endpoint must be `unix:///var/run/docker.sock`; the server must be
Linux amd64 and rootful. The installer records its engine ID so later commands
cannot silently manage a different daemon. The CLI must see the same daemon
whose fixed socket the broker mounts.

Reserve at least **8 GiB free** in the destination filesystem before starting,
plus additional space in Docker's storage for application/runtime images and
profiles. Managed Start and Prepare require at least **8.125 GiB available**
on the managed-state filesystem. This check is a starting floor, not a total capacity estimate. There
is no qualified universal RAM minimum; begin with one Kodi instance. See
[capacity planning](LINUX-SOURCE-INSTALL.md#prerequisites-and-capacity).
Internet access is required for locked Python dependencies, container images
and later reviewed Kodi acquisition. Node is needed for development tests, not
for installation.

## Reviewed source install

For the reproducible Ubuntu route, follow the [fresh-host preparation](guide/getting-started.md#prepare-the-host)
and [reviewed source install](guide/getting-started.md#install-from-a-reviewed-source-revision).
Use the same full commit to check out and bootstrap from the reviewed source.

## Fresh Ubuntu installation

Download [the Python installer](https://raw.githubusercontent.com/kcook98765/kodi-lab/main/scripts/install.py),
then run it from an ordinary-user terminal:

```sh
python3 install.py bootstrap
```

No source checkout or path arguments are required. `bootstrap` defaults to
`~/kodi-lab-install`, obtains a fresh detached checkout under
`${XDG_DATA_HOME:-~/.local/share}/kodi-lab/sources`, and runs the existing installer
from it. By default it resolves `main` once and records the exact source commit.
Use this path to evaluate current development. To select a commit explicitly,
pass `--revision` with a full lowercase 40-character commit ID. To review the
launcher itself at the same commit, use the checkout route above. Windows'
downloaded PowerShell launcher resolves that commit before
retrieving the Python script, so both downloads use the same revision.
Downloaded scripts require the same host prerequisites as checkout installation.
Source checkouts are retained for diagnosis; failures do not delete state or
silently reuse an existing installation directory.

Choose a private-LAN IPv4 address on this server, preferably reserved in DHCP.
Ensure the selected Web and repository bindings are unused. The default ports
are `18100` for Web and `18120` for the repository. For managed runtime use,
check [Docker bridge capacity](LINUX-V1-INSTALL.md#temporary-runtime-network-capacity).
Check Windows routes as well when configuring an optional subnet under WSL2.

```sh
python3 install.py bootstrap --directory "$HOME/kodi-lab-install"
```

Enter this server's private LAN address when prompted, then choose the Web
administrator password at the existing password prompt. No password or token
belongs in a command argument. To supply network choices explicitly:

```sh
python3 install.py bootstrap --directory "$HOME/kodi-lab-install" \
  --repository-bind 192.168.1.50 --repository-port 18120 --web-port 18100
```

Replace the example address. Default repository HTTP needs no certificates or
proxy. For optional owner-managed HTTPS, see [repository networking](REPOSITORY-NETWORKING.md).
`--repository-base-url` accepts an explicit
credential-free origin if devices use a durable hostname or configured HTTPS
proxy; otherwise it defaults to `http://ADDRESS:18120`. It must identify the
actual reachable repository. The installer does not create DNS or TLS services.
Prefer a stable LAN DNS name or DHCP reservation before generating packages.
See [repository address recovery](REPOSITORY-ADDRESS-RECOVERY.md) before changing
an existing origin; regenerating with a new address is not a migration.

Use a new destination outside the checkout, with an existing parent. Choose
paths on the Linux filesystem outside `/mnt`. Bootstrap initializes fresh
site volumes. Keep another site's volumes and networks with its own project.

The installer builds and verifies the binary-free bundle, loads its exact
application images, configures them by image ID, initializes/verifies the
repository, initializes the database, prompts for your password and starts
Web, broker and repository with health checks. It
also verifies that the login page responds and anonymous MCP access returns
`401 Bearer` on the retained loopback MCP endpoint in every mode. LAN HTTP
also checks its browser-only listener rejects MCP. Authorized inspection is a
separate first-run check below.

## First run and authorized inspection

The hidden administrator password step allows three total attempts. A mismatch
or a policy rejection lets you enter both fields again in the same install run.
Ctrl+C, EOF, unavailable hidden input or three unsuccessful attempts stop setup
without changing credentials. The installer preserves the database and its
`database_initialized` receipt stage; follow the partial-install guidance below
rather than deleting state or rerunning initialization.

Open **http://127.0.0.1:18100/login** on the installation computer and use your
chosen password. Fresh installation records `local-http`; no certificate or
proxy is needed. Standard noVNC works over HTTP/WebSocket. Cookies retain
HttpOnly and SameSite=Strict; HTTP does not encrypt network traffic.

In **Kodi Runtimes**, review and approve Omega 21.3, then wait for **Ready**.
Install one version to get started.

For agent-driven development, grant **Trusted Managed Lab** in **Agents** and
issue a private bearer token. Follow the
[Toolkit connection and role setup](https://github.com/kcook98765/kodi-agent-toolkit/blob/main/docs/opencode-agents.md).
The agent can acquire ownership, Prepare the working profile and Start it.
If the package needs a dependency missing from the catalog, use the
[host approval procedure](MANAGED-V2-FRESH-INSTALL.md#approve-dependencies-for-native-installs).
The local MCP endpoint remains available in LAN Web mode.

For manual use, open **Managed Kodi**, select the generation, then use
**Prepare** and **Start**. Use **View** for passive noVNC and **Take Control**
for human input. **Release Control** hands input back. **Stop** retains the
profile. A named snapshot can keep a checkpoint before a deliberate Reset.

To connect an existing Kodi instead, choose **External Production Kodi** for a
household device or **External Development Kodi** for another development device
from Overview, then use its **Connect** action and normal pairing process. This
includes native Windows Kodi and is separate from the Lab host platform. See
[external setup](LINUX-V1-INSTALL.md#install-and-pair-a-remote-kodi-bridge).

### Optional Web networking

For Ubuntu access from another computer on a trusted LAN, add
`--web-lan-ip YOUR_PRIVATE_IPV4` to `bootstrap` or `install`. The installer warns
about unencrypted passwords, sessions and screen/control traffic, then asks you
to type that exact IP to confirm. It binds only that address, shows the LAN login
URL and preserves local MCP at `http://127.0.0.1:18100/mcp`. A separate socket
serves LAN browsers and rejects MCP independently of request headers. This
option is unavailable on WSL2; its existing Windows networking path remains separate. See
[advanced networking](WEB-NETWORKING.md) for examples and limitations.

To require a user-managed HTTPS proxy, select `--web-access-mode https` when
installing. Windows users can instead opt into
[local Caddy HTTPS/WSS](WINDOWS-WSL2-INSTALL.md#optional-local-httpswss-ingress),
which selects HTTPS automatically. Configure and trust the proxy before login;
direct HTTP login is disabled in HTTPS mode. Restart reads the saved mode/bind
and refuses drift. Compatibility defaults are documented in the
[operator reference](LINUX-V1-UPGRADE-ROLLBACK.md#preserve-web-security-mode).
Do not rerun fresh initialization or edit historical receipts to change modes.

## Start, stop and diagnose

The destination contains an unchanged verified `bundle/`, a private
`INSTALLATION.json` receipt, and a copy of the management helper, `kodi-lab.py`.
The receipt pins the Compose project, Docker engine and bundle identity. Named
Docker volumes hold durable application/repository state; deleting the checkout
does not constitute a backup. Keep the receipt and destination together.

Stop managed Kodi in Web and wait for **Stopped** before stopping the site.
To restart the site, run Stop, Start and Status in order. After a host reboot,
wait for Docker and the configured repository address, then run Start and
Status. Verify healthy Web, broker and repository before starting Kodi in Web.

```sh
site="$HOME/kodi-lab-install"
python3 "$site/kodi-lab.py" stop --directory "$site"
python3 "$site/kodi-lab.py" start --directory "$site"
python3 "$site/kodi-lab.py" status --directory "$site"
python3 "$site/kodi-lab.py" compose --directory "$site" \
  -- logs --tail 100 web broker repository
```

**Stop** stops application services and retains containers, volumes and
networks. **Start** reuses existing state without initialization, password reset,
image builds or updates. Ambient `COMPOSE_*` and `KODI_LAB_*` variables cannot
override the helper's explicit project/configuration. The helper permits the
service commands `config`, `exec`, `logs`, `ps`, `run`, `stop` and `up`; global
project/file/profile overrides are refused.

The stock services use Docker restart policy `no` and the installer ships
no boot service. For unattended operation, qualify a separate host service
manager configuration around the receipt-bound helper. Test cold boot,
shutdown and unavailable dependencies before relying on it. If testing
multiple revisions on one Engine, see [exact image retention](LINUX-V1-UPGRADE-ROLLBACK.md#keep-exact-application-images-before-successor-staging).
Older installed helpers may lack `retain-images`. Use the reviewed source
launcher that provides the action.

Use **Managed Kodi**, **External Production Kodi** or **External Development Kodi**
for the relevant environment, and the existing
[Kodi log tool](KODI-LOGS.md) for supported target diagnostics. Application logs
and Kodi logs may contain private information; sanitize excerpts before sharing.

## Failure and recovery

The installer retains the destination and last completed stage. Inspect its
error and actual state before resuming with the documented command. Use a newly
allocated directory and volumes for another independent installation. For
backups and current-schema recovery see [managed-v2 recovery](MANAGED-V2-FRESH-INSTALL.md).

### Optional media archive on Ubuntu

The application normally uses its private recording and Media Review volumes.
To enable a separate archive, choose an existing physical destination and
create its `recordings`, `screenshots` and `walkthroughs` subdirectories.
Give the Web service write access to the categories it exports and the Toolkit
process write access to `walkthroughs` if used.

**Exported media is outside Kodi Lab's access controls.** Other host or
network users may be able to read or change exported media, including data
in progress. The operator is responsible for permissions, security, backups,
retention and cleanup. Check who can access the destination before exporting
sensitive media.

```bash
python3 ~/kodi-lab-install/kodi-lab.py archive-configure \
  --directory ~/kodi-lab-install --archive-path /srv/kodi-media
python3 ~/kodi-lab-install/kodi-lab.py start --directory ~/kodi-lab-install
```

**Storage & Maintenance** shows the path, availability, category policy and
most recent export outcome. The managed recording action uses the originating
Web session. Media Review provides an explicit export action for selected
review copies. Copy failures leave the internal source available for ordinary
retention, playback and download.

Automatic export defaults off. Add one or more `--archive-auto` flags with
`recordings`, `screenshots` or `walkthroughs`, and pass
`--confirm-archive-audience` once the operator has authorized the archive
readers for those categories. This archives new Web recordings under their
current issuing session. The recording option leaves MCP-issued recordings
private. The screenshot option applies to screenshots deliberately submitted
for owner Media Review. The Toolkit walkthrough option requires enrollment
in the operator-owned project registry and approval for each verified
complete package.
The site uses one archive path with `recordings/`, `screenshots/` and
`walkthroughs/`.

Use `archive-disable --directory SITE` and the normal start command to turn
off the mount. Reconfigure explicitly when changing the path, moving to a
different filesystem, or configuring a new compatible installation
directory. Stop the site before detaching an in-use archive filesystem. An
unavailable or changed destination at activation leaves internal operation
available and reports the archive as unavailable. For a network destination,
verify the expected mount with `findmnt --target ARCHIVE_PATH` before
configuring or applying the archive. Create the archive directory only on
the mounted filesystem. Leave the underlying local mount directory without
an archive directory. The Compose bind configuration disables implicit
creation of its source path. The operator manages mounting and credentials.

Export requires exclusive staging-file creation, file and directory sync, and
same-directory hard links that fail when the final name already exists.
Filesystems that cannot perform these operations report export failures.
Test these operations on the intended destination before relying on it.
A hard NFS mount can delay a write until the server responds. A sudden
process or connection failure can leave a hidden
`.kodi-lab-export-*.part` file. The operator can remove abandoned staging
files after confirming the relevant export is no longer running. If
publication cannot be confirmed, check the destination before retrying.

The user owns archive backup, renames, moves and removal. Site upgrade,
rollback, disablement, uninstall and internal cleanup leave published files
in place. Existing copies are never imported or exported automatically on
upgrade. The archive configuration and its one-line Toolkit status receipt
live in the installation directory, outside all published media.

#### Existing Ubuntu sites managed directly with Compose

Use the [verified release-bundle upgrade and rollback procedure](LINUX-V1-UPGRADE-ROLLBACK.md)
for application version changes. Once the Web, broker and repository
containers exist for the verified bundle, the standalone host installer can
prepare the media archive overlay for that exact Compose project. This
requires neither an installer receipt nor a second installation. The command
verifies the local engine, bundle and exact existing Compose service image and
configuration paths before writing the overlay. It leaves services, volumes,
credentials, and existing Compose files and environment settings in place.
It stores the overlay in a private directory beside the bundle, so the
bundle's verified file inventory remains intact.

```bash
python3 /path/to/kodi-lab.py archive-configure \
  --directory /path/to/active-verified-bundle --compose-project EXISTING_PROJECT \
  --archive-path /srv/kodi-media
overlay=$(python3 /path/to/kodi-lab.py archive-compose-file \
  --directory /path/to/active-verified-bundle --compose-project EXISTING_PROJECT) || exit
```

Use the exact existing Compose project, project directory, environment file
and ordered Compose files for **Web**. Append `--file "$overlay"` if the
command printed a path, then apply by running `up -d --no-deps --wait
--no-build web` with those same options. Preserve existing ingress overlays
and continue to use the existing broker and repository commands. The path
command reports a mount-free fallback overlay if the configured directory
identity changed. The Web UI then shows the archive as unavailable while
internal storage stays usable. If the project's containers were removed, start
the verified bundle with the ordinary Compose files first to establish
identity, then validate and apply the archive overlay.

To disable the archive use `archive-disable` with the same bundle and project,
then apply Web with the original Compose files and no archive file. After an
upgrade or rollback, configure the archive against the active bundle, if that
bundle supports the feature. Keep the archive path separate from any bundle
or backed-up application state.
