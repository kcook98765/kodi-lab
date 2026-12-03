# Reference, privacy and support

Use the [configuration guides](index.md#choose-a-configuration) for first use.
The following references describe the implementation and limits behind those
workflows.

| Need | Reference |
| --- | --- |
| Install, verify or recover a site | [Host installer](../HOST-INSTALLER.md), [Windows/WSL2](../WINDOWS-WSL2-INSTALL.md), [Linux rollback](../LINUX-V1-UPGRADE-ROLLBACK.md) |
| Managed Kodi versions and retained profiles | [Reviewed runtime matrix and recovery](../MANAGED-V2-FRESH-INSTALL.md), [optional sample media](../MANAGED-SAMPLE-LIBRARIES.md) |
| Managed runtime, broker and network boundaries | [Architecture diagram and text equivalents](../images/kodi-lab-visuals/architecture/README.md), [Web and LAN access](../WEB-NETWORKING.md), [repository networks](../REPOSITORY-NETWORKING.md) |
| Optional MCP tools and permissions | [Connection and ownership](development-only.md#optional-client-assisted-development), [tool contracts](../MCP-TOOLS-AND-PERMISSIONS.md), [Tooling responsibilities](../DEVELOPMENT-SETUP.md) |
| External targets | [Production operator rules](../PRODUCTION-OPERATIONS.md), [External Development Kodi](../EXTERNAL-DEVELOPMENT-UI.md), [Bridge matrix](../BRIDGE.md#version-and-capability-matrix) |
| Logs and private evidence | [Kodi logs](../KODI-LOGS.md), [recording](../MANAGED-RECORDING.md), [Media Review](../MEDIA-REVIEW.md), [optional host archive](../HOST-INSTALLER.md#optional-media-archive-on-ubuntu) |
| Scope and build identity | [Supported hosts and runtimes](getting-started.md#supported-hosts-and-runtimes), [evidence and release status](status.md) |

## Privacy and security

Keep Lab Web, MCP and private package feeds on the intended local or trusted
private network. Browser authentication and scoped MCP credentials have
independent boundaries. Use least-authority grants for each exact target.
Managed network controls reduce access. The restricted runtime broker has
privileged Docker authority. Use controlled add-ons and media you trust.

Keep tokens and passwords out of commands saved in history, logs and project
files. The optional [Credential Vault](../CREDENTIAL-VAULT.md) protects its
own document and grants use of exact aliases. Kodi and add-ons can keep
readable settings after a secret is applied. Treat profiles, snapshots and
backups as sensitive.

Original recordings remain private to the issuing browser session or agent
credential. Use [Media Review](../MEDIA-REVIEW.md) to share selected copies
with authorized Web reviewers. Export to an operator-controlled archive only
when authorized. Client retrieval and export can move data outside Lab access
controls. A client may send retrieved data to an external model. Review
material and rights before sharing it beyond the authorized audience.

[Private security reports](../../SECURITY.md) · [Trust diagram](../images/kodi-lab-visuals/architecture/v10-authorization-and-trust.svg)

## Troubleshooting and reporting

1. Confirm the source commit and installation receipt. For installer failures,
   retain the destination and last receipt stage, then use the
   [host recovery procedure](../HOST-INSTALLER.md#failure-and-recovery).
2. Verify the intended target, runtime and capability. For managed startup,
   check acquisition, preparation, ownership and storage. Preserve the
   [abnormal exit details](../MANAGED-V2-FRESH-INSTALL.md#recover-a-working-profile-after-an-abnormal-exit)
   before attempting recovery. A conflicting owner or a stopped-only operation
   is an expected refusal in the wrong state.
3. For external connections, compare native identity, endpoint, trusted Bridge
   and exact grants. See [production recovery](../PRODUCTION-OPERATIONS.md#recovery-and-troubleshooting).
   A passing native connection alone does not prove trust or authorize control.
4. Report the full source commit or bundle identity, host platform, runtime
   or target class, Bridge version if relevant, reproduction steps, expected
   and actual behavior, and sanitized log excerpts. Exclude local addresses,
   tokens, pairing codes, profile paths and media names.

[Community discussion](https://forum.kodi.tv/showthread.php?tid=388999) ·
[File an issue](https://github.com/kcook98765/kodi-lab/issues) ·
[Contribute](../../CONTRIBUTING.md) · [License](../../LICENSE)
