# Security and Privacy

Use this page when deciding who can connect to Kodi Lab, what they can do
and where recordings or credentials can go.

## Network access

Web and MCP default to local access. Keep Web, MCP and private package feeds
off the public Internet. Use the [trusted LAN and HTTPS instructions](../WEB-NETWORKING.md)
for private network access. Web sign-in and optional client access are
configured separately. HTTP carries traffic without encryption, even when
Bridge authentication provides message integrity.

Managed Kodi's outbound access defaults to off. Apply changes at the next
start after Stop. The restricted service that manages Kodi has privileged
access to the Docker daemon. Use trusted add-ons and media.

## Accounts and credentials

Give each client only the scopes and specific target grants it needs.
Managed lifecycle ownership, browser viewer control, device pairing and
external device grants are separate. You can revoke client grants, scopes
or credentials in **Agents**. For an existing Kodi device, review the
[operation permissions](production-integration.md#inspection-and-operation-permissions)
before enabling screenshots, navigation or playback control.

Keep tokens, passwords and pairing codes out of shell history, logs and
project files. The optional [Credential Vault](../CREDENTIAL-VAULT.md)
encrypts its own document and can grant use of named entries at approved
destinations. Administer it over supported trusted HTTPS or literal loopback
Web access. Kodi and add-ons can retain readable settings after a secret is
applied. Treat profiles, snapshots and backups as sensitive.

## Recordings and exports

The browser session that started an original Web recording can retrieve it.
For an agent recording, retrieval belongs to the credential that issued it.
Use [Media Review](../MEDIA-REVIEW.md) to share a selected copy with
authorized Web reviewers. [Managed capture and recording](../MANAGED-RECORDING.md)
describes the feature-specific access rules.

Authorized captures transfer data to Lab. A client can retrieve permitted
data and may send it to an external model. Exported files sit outside Lab
access controls. If your site uses an [optional host archive](../HOST-INSTALLER.md#optional-media-archive-on-ubuntu),
verify who can read it before exporting or enabling an automatic category.
Automatic export defaults to off. The archive owner manages exported files,
including backup and removal. Review the content and distribution rights
before sharing it.

## Report a vulnerability

Use the [private security reporting process](../../SECURITY.md) for a
suspected vulnerability. See [Troubleshooting and Support](reference.md) for
ordinary issues and what to omit from a public report.
