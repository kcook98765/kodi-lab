<a id="source-status-and-qualification"></a>

# Release Status and Compatibility

Kodi Lab is available as source. The first public Alpha, including its
downloadable software packages, has yet to be released. The documentation
covers reviewed prerelease behavior. Kodi Lab is an independent project.
Kodi is a trademark of the XBMC Foundation.

## Tested hosts

| Host | What you can use |
| --- | --- |
| Ubuntu 24.04 amd64 | Reference platform. Use rootful Docker Engine and Compose for the [reviewed source setup](getting-started.md#install-from-a-reviewed-source-revision). |
| Windows 11 amd64 with Ubuntu 24.04 in WSL2 | A fresh setup and native Omega 21.3 were tested with Docker Desktop and Linux containers. Matrix 19.5 on WSL2, current in-place updates, recording and the media archive remain unverified on this path. [Windows instructions and scope](../WINDOWS-WSL2-INSTALL.md#qualified-managed-v2-scope) |
| Native Windows server, macOS, ARM64 | These platforms are outside the tested Lab host coverage. An existing Windows device running Kodi can connect separately as an [external device](production-integration.md). |

## Reviewed managed Kodi versions

The versions below are for managed Linux amd64 runtimes. On an existing
Kodi device, check the [Bridge compatibility and capabilities table](../BRIDGE.md#version-and-capability-matrix)
for the version you run.

| Kodi version | What to expect |
| --- | --- |
| Omega 21.3 | Recommended starting point. Reviewed Ubuntu package recipe and native screenshots. |
| Nexus 20.5 | Reviewed Ubuntu package recipe and native screenshots. |
| Matrix 19.5 | Legacy. Uses reviewed Jammy binaries with an older FFmpeg. Use trusted media and reviewed add-ons. |
| Piers 22.0 RC2 | Development preview that requires approval of the specific runtime recipe. Live viewing and navigation are available. The reviewed X11/GLES build may return a blank native screenshot. Use live viewing or supported standard recording. |

One managed Kodi can run at a time per site. See the
[full runtime and recipe table](../MANAGED-V2-FRESH-INSTALL.md#reviewed-runtimes)
for additional limits.

## Install and identify your build

Use the [Ubuntu source installer](getting-started.md#install-from-a-reviewed-source-revision)
or the [Windows/WSL2 source instructions](../WINDOWS-WSL2-INSTALL.md#install).
For a verified bundle from your operator, see
[advanced Linux setup](../LINUX-SOURCE-INSTALL.md#clone-and-stage-the-application).

<a id="evidence-baseline"></a>

The Ubuntu source instructions use commit
[`c528051126110ee7a426e7fe76623a3224df3747`](https://github.com/kcook98765/kodi-lab/tree/c528051126110ee7a426e7fe76623a3224df3747).
If you need support, use the source commit and private `INSTALLATION.json`
receipt to identify your build. More than one development build uses the
version `1.0.0rc2`. For an external device, also check your installed Narrow
Bridge version and bundle provenance. The documented Omega example used
Narrow Bridge 1.1.35.

## Release requirements and technical records

The XBMC Foundation trademark question, corresponding-source obligations
for distributed components and final release testing are still open.
[Release tracker](https://github.com/kcook98765/kodi-lab/issues/540) ·
[Detailed test coverage and build identities](../qualification/alpha-documentation-baseline.md)
