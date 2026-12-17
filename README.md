# Kodi Lab

Kodi Lab lets you test a Kodi add-on or skin in a separate Kodi environment,
or connect a Kodi device you already use and check its status. It's open
source and runs on your own host. Use the Web interface and Kodi directly,
with an optional automation client or coding agent.

<a href="docs/guide/index.md"><img src="docs/images/kodi-lab-visuals/brand/v01-project-banner.webp" width="560" alt="Kodi Lab flask and play symbol on an orange and violet banner"></a>

[Download the Alpha](https://github.com/kcook98765/kodi-lab/releases/tag/v1.0.0rc2) ·
[Read the user manual](https://kcook98765.github.io/kodi-lab/) ·
[Using Kodi Lab Without AI](docs/guide/using-kodi-lab-without-ai.md) ·
[How Kodi Lab works](docs/guide/architecture.md)

Manual use needs no AI account, MCP client, Toolkit installation or
Credential Vault entry. Personal service keys are only needed for features
that require them. [Security and Privacy](docs/guide/security-and-privacy.md#the-credential-vault-is-optional)

## Choose a configuration

| What you want to do | Guide |
| --- | --- |
| Install and try an add-on or skin in managed Kodi, then keep your test profile for next time | [Development Only](docs/guide/development-only.md) |
| Connect a Kodi device you already run and start with read-only inspection | [Production Integration](docs/guide/production-integration.md) |
| Test in managed Kodi and separately check your everyday device from the same site | [Combined Use](docs/guide/combined-use.md) |

## Real-device testing in the project lab

This diagram shows one Kodi Lab installation, not the hardware you need to run it.
Solid lines show the current setup, including managed Kodi instances and a
Fire TV Stick 4K used for bench testing. Dashed outlines mark planned work:
Vero V, Raspberry Pi 5, expanded physical testing on Windows laptops and
MacBooks, and a four-input HDMI encoder for capturing video evidence. The
diagram is not a compatibility matrix; see the release status below for
reviewed platforms and limits.

![Kodi Lab architecture: managed Kodi instances and Fire TV testing are in place; additional devices and HDMI capture are planned.](docs/images/kodi-lab-testing-architecture.png)

## Release status

[Kodi Lab v1.0.0rc2](https://github.com/kcook98765/kodi-lab/releases/tag/v1.0.0rc2) is the first public Alpha, not a stable release.
Ubuntu 24.04 amd64 and managed Kodi Omega 21.3 are the reference setup.
See [reviewed platforms, Kodi versions and limits](docs/guide/status.md).

## Install from source

Start with the [Alpha installer](https://github.com/kcook98765/kodi-lab/releases/download/v1.0.0rc2/install.py) and its
[SHA-256 checksum](https://github.com/kcook98765/kodi-lab/releases/download/v1.0.0rc2/SHA256SUMS). Follow
[Getting Started](docs/guide/getting-started.md) for prerequisites,
the release-pinned command and first login. Prefer a checkout? The guide also
covers [installing from the same source revision](docs/guide/getting-started.md#install-from-a-reviewed-source-revision).
Windows 11 with Ubuntu 24.04 under WSL2 has a more limited tested setup.

## First run

For managed development, install Omega 21.3 under **Advanced → Kodi Runtimes**.
Then open **Managed Kodi** and use **Prepare profile**, **Start** and **View**.
To use a device you already have, select **External Production Kodi → Connect**
and follow the device verification steps. This path needs no managed runtime.

<a id="connect-your-ai-agent"></a>

## Optional coding agent setup

[Connect an MCP client](docs/guide/development-only.md#optional-client-assisted-development)
with a scoped credential. If the client uses AI, you choose and configure
the model separately. [Kodi Agent Toolkit](https://github.com/kcook98765/kodi-agent-toolkit)
provides independent source checks, skills and optional package and media
tools.

The personal project `kcook-lab-repo` is separate from Kodi Lab. Installing
and using Kodi Lab requires no personal add-on repository.

## Optional features and support

See [Security and Privacy](docs/guide/security-and-privacy.md) for trusted
network access, client permissions and private media. Keep Web, MCP and
private feeds off the public Internet. For help with installation, profiles,
Kodi devices or diagnostics, start with
[Troubleshooting and Support](docs/guide/reference.md).

[Community discussion](https://forum.kodi.tv/showthread.php?tid=388999) ·
[Report an issue](https://github.com/kcook98765/kodi-lab/issues) ·
[Contribute](CONTRIBUTING.md) · [Security](SECURITY.md) · [License](LICENSE)

Kodi Lab is an independent project. Kodi is a trademark of the XBMC Foundation.
