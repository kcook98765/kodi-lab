# Kodi Lab

**Build. Test. Observe. Automate.**

Open-source, self-hosted Kodi development and integration. Test add-ons and
skins in managed Kodi, or connect an existing Kodi device with explicit
permissions. Use the Web interface and Kodi directly. An independently chosen
MCP client is optional and can work without AI. If the client uses a model,
you choose and configure it separately.

<a href="docs/guide/index.md"><img src="docs/images/kodi-lab-visuals/brand/v01-project-banner.webp" width="560" alt="Kodi Lab flask and play symbol on an orange and violet banner"></a>

## Choose a configuration

- [**Development Only**](docs/guide/development-only.md) — Run, test and review
  add-ons or skins in Lab-managed Kodi with a retained profile.
- [**Production Integration**](docs/guide/production-integration.md) — Connect
  Kodi you already run. Keep its process, files and lifecycle under your control.
- [**Combined Use**](docs/guide/combined-use.md) — Test in managed Kodi and
  separately authorize access to your existing devices.

[Illustration of the three configurations](docs/images/kodi-lab-visuals/architecture/v02a-configurations-illustrated.svg)

## Release status

The project is available as source. The public Alpha and its software packages
have yet to launch. Use the source commit and installation receipt to identify
your build. [Status and exact qualification evidence](docs/guide/status.md)
The [public documentation website](https://kcook98765.github.io/kodi-lab/)
is published separately from the software.

## Install from source

Follow [shared installation and getting started](docs/guide/getting-started.md)
for reviewed Ubuntu 24.04 amd64 and limited Windows 11/WSL2 Linux-container
paths. Confirm the [host and runtime limits](docs/guide/getting-started.md#supported-hosts-and-runtimes)
before installing. The documented managed starting runtime is Omega 21.3.
Managed runtime acquisition is optional for external-only use.

## First run

Sign in to Web and follow your [configuration guide](docs/guide/index.md#choose-a-configuration).
Managed testing uses **Prepare profile**, **Start**, **View** and **Stop**.
External integration starts from **External Production Kodi → Connect** and
keeps device permissions separate from managed access.

<a id="connect-your-ai-agent"></a>

## Optional coding agent setup

[Connect an optional MCP client](docs/guide/development-only.md#optional-client-assisted-development)
with a scoped credential and the appropriate target permissions.
[Kodi Agent Toolkit](https://github.com/kcook98765/kodi-agent-toolkit) also
works independently and provides static checks, portable skills and
optional client and media tooling. The private development feed serves
controlled tests. [kcook-lab-repo](https://github.com/kcook98765/kcook-lab-repo)
is a separate public add-on distribution repository.

## Optional features and support

See [technical references, privacy and troubleshooting](docs/guide/reference.md)
for profiles and snapshots, sample media, capture and Media Review, networking
and external target policy. Keep Web, MCP and private feeds off the public
Internet. Use trusted add-ons and controlled media.

[Community discussion](https://forum.kodi.tv/showthread.php?tid=388999) ·
[Report an issue](https://github.com/kcook98765/kodi-lab/issues) ·
[Contribute](CONTRIBUTING.md) · [Security](SECURITY.md) · [License](LICENSE)

Kodi Lab is an independent project. Kodi is a trademark of the XBMC Foundation.
