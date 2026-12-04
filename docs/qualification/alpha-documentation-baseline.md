# Technical evidence behind the prerelease guides

Kodi Lab is in development. This source documentation describes reviewed
behavior and recorded qualification. The public Alpha and its software
packages have yet to launch.

## Evidence baseline

| Item | Identity and scope |
| --- | --- |
| Application source used for these guides | [c528051126110ee7a426e7fe76623a3224df3747](https://github.com/kcook98765/kodi-lab/tree/c528051126110ee7a426e7fe76623a3224df3747), tree `f1e169dda6cc6d0db319842c71e24a3e7fc89edc` |
| Archive-capable Linux amd64 bundle from that application tree | Package version `1.0.0rc2`, source `cb6c4f8eb68ccf6333fe93b2a19b0c97584323e6`, bundle SHA-256 `8bde69610d699da644aa491700ff4c5dd7f7215d3273144352bf60f496ab8ff1`. [Exact transition, archive and adoption record](https://github.com/kcook98765/kodi-lab/issues/532) |
| Fresh exact-bundle qualification | Isolated Linux amd64 Docker engine with empty application and runtime state. Bundle verification, installation preflight, schema setup, Web administrator login and Web, broker and repository health passed. The source bootstrap was exercised separately. |
| Fresh Ubuntu source bootstrap | Ubuntu 24.04 amd64 with a separate rootful Docker Engine. The pinned source built and verified a local bundle, then reached `ready`. Bundle manifest SHA-256 `aad82a04094d48a34de8608234500250e04888ecd192feba83cbce5c09d3e999`. Administrator login, Web, broker and repository health, and unauthenticated MCP refusal passed. WSL2 retains its documented scope. |
| Fresh managed runtime | Omega 21.3, reviewed signed Ubuntu recipe `ubuntu-resolute-omega-21.3` revision 6, package `2:21.3+dfsg-1ubuntu1`. Acquisition, native validation, preparation, start, stop and stopped snapshot save and restore passed. |
| Earlier clean Linux install | Ubuntu 24.04 amd64, reviewed Omega 21.3, native sample and add-on workflows. This was an earlier candidate. [Historical qualification](https://github.com/kcook98765/kodi-lab/issues/499) |
| External stable Bridge candidate | Narrow Bridge 1.1.35, OTP protocol `otp-1`. The exact bundle's Bridge ZIP SHA-256 is `cf7bc763e8c5c15c82233d1904abd34d528ee65eee147317b288ccf3325a5a79`. Verify the exact bundle and Bridge ZIP against its bundled provenance before installing. [Bridge versions and capabilities](../BRIDGE.md#version-and-capability-matrix) |

The package version is shared by multiple development builds. Use the source
commit, verified bundle and installation receipt to identify your installation.
A site built from a later source commit can render these guides while running
a different application revision.

See [supported hosts and runtime limits](../guide/getting-started.md#supported-hosts-and-runtimes)
before choosing a platform. The site preview tests cover documentation and its
navigation. Fresh native checks on a controlled external Omega 21.3 fixture
covered pairing, default-off capture and navigation preferences, exact-target
status and UI inspection, rejection when the grant or scope was absent, and
credential revocation. No real household device was used in that lane. The
linked records describe their own hardware, runtime and scenarios.

An independent MCP client used Trusted Managed Lab on native Omega. It
admitted the licensed Toolkit fixture, installed it through the private
Kodi repository, launched it and observed the fresh program log entry.
The same site verified separate managed and external authority. The managed
client was denied external status, the production client was denied managed
Start, and external navigation was refused while production controls were
suspended. The authorized external client could read status before and after
managed Stop. Subsequent checks on
the same managed Omega exercised the operator-controlled native repository
install and update, and a digest-guarded MCP source edit. The running
deployment was refused. A clean Stop allowed the deploy, and the edited
program ran after restart. A fresh external Omega fixture installed Narrow
Bridge 1.1.35 from the authorized private Lab repository. Other Kodi
generations and public package delivery were outside this scope.

The project owner has authorized source branding and documentation while the
XBMC Foundation trademark question remains unresolved. Public Alpha and package
publication, including corresponding-source obligations for shipped system
components, are tracked separately.
[Program tracker](https://github.com/kcook98765/kodi-lab/issues/540) ·
[Historical release decision](https://github.com/kcook98765/kodi-lab/issues/499#issuecomment-7340856961)
