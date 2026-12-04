# Credential Vault

The Vault is entirely optional. Installation, ordinary manual use, native
library operations, sample-library tests, add-on and skin development, and
standalone Toolkit checks need no Vault entry or personal metadata API key.
Use a personal service key only when the feature under test requires it. You
can enter a key in the trusted add-on's native settings or use the Vault for
supported managed destinations. The Vault encrypts stored entries and gives
an exact authorized MCP credential access to apply an alias. External Kodi
settings are managed on the device. See [Security and Privacy](guide/security-and-privacy.md#the-credential-vault-is-optional)
for the user-facing explanation of native settings, revocation and backups.

## Source audit and design for #488

The managed-v2 broker owns one working profile per Kodi generation. The default
MCP role authorizes ordinary managed operations under a shared input and profile
lease. Web administration uses the single existing administrator account,
same-origin validation and a session CSRF token. The older retained-development
Bridge settings contract described in [Add-on settings](ADDON-SETTINGS.md) is a
separate path. The current managed runtime uses the resident Bridge’s signed
`managed_v2_setting` operation, which writes through `xbmcaddon.Addon.setSetting`
and returns only a comparison result. It has no generic native settings read
operation. The ordinary MCP setter must refuse recognized sensitive setting IDs.

The retained Aura 2.2.0 beta distribution declares Skin Info Service and TMDb
Helper dependencies. The reviewed fixture uses Skin Info Service 2.0.2 and TMDb
Helper 5.4.16. Aura’s Skin Info Service ratings route uses
`script.skin.info.service` / `omdb_api_key`. Skin Info Service separately
implements `tmdb_api_key` (also requires its custom-key toggle) and
`fanarttv_api_key`. TMDb Helper has distinct `omdb_apikey` and
`fanarttv_clientkey` settings with separate access controls. Start automated
application with the exact Skin Info Service OMDb and TMDb destinations.
Choose `script.skin.info.service` / `omdb_api_key` for OMDb or
`script.skin.info.service` / `tmdb_api_key` for TMDb. Keep the add-on's
**Use custom TMDb API key** option under native owner control.
Other settings remain native manual workflows pending separate qualification.

The broker stores a bounded installation-wide document under a mode-0700
managed state directory. AES-256-GCM authenticates and encrypts the document
with a per-write random nonce and a dedicated mode-0600 key in a separate
private directory. Atomic, fsynced file replacement serializes administration,
apply receipts and authorizations with the existing profile lock. Missing,
unsafe or mismatched key material fails closed. The Web frontend sends entry
only on the broker Unix socket. Agents see grant metadata and closed results.
There is neither a read-secret control nor a general file or environment setter.

Allow administration through explicitly configured HTTPS with its existing
Secure cookies, or the normal Web socket published on Claw’s IPv4 loopback
address. Require the literal `127.0.0.1` browser host for that HTTP case. The LAN
socket always refuses the vault. Validate transport, session, browser origin
and CSRF before forwarding an entry, bound form size, omit secrets from URLs
and responses and apply the existing no-store policy. Claw’s existing HTTPS
homepage is a separate service and did not serve the Lab login during audit.
Use the installed loopback publication from Claw or through an SSH tunnel.
Bundle configuration enables container loopback entry after identifying Docker
Engine 28 or newer. Older or unidentified Engines leave HTTP vault entry
disabled in the bundle. A custom deployment must preserve the protected
loopback mapping or use configured HTTPS. [Docker port publishing](https://docs.docker.com/engine/network/port-publishing/)

A grant binds a credential alias and the approved setting to a single managed
runtime target, working slot, pinned image, installed add-on tree, MCP client
and exact active bearer credential identity. The installed tree covers Aura,
its metadata dependency and other installed add-on code. An owner approves the
trusted installed tree while Kodi is running. Default to one use. A reusable
grant still requires exact identity and active managed ownership for each use.
Public repository test sessions are excluded. Replacement withdraws all grants
for the alias. A one-use grant is consumed durably before attempting the native
request. An interrupted or unconfirmed write requires review and explicit
reauthorization. Stop/Start keeps the working slot. Reset and snapshot Load
allocate a different slot, so a previous grant cannot authorize an application.
Managed networking stays under its existing administrator control.

## Threat model

| Boundary | Protection and residual exposure |
| --- | --- |
| Models and MCP | The supported credential tools accept aliases, never values. Discovery is scoped to the authenticated client and credential. Generic settings readback is absent and generic writes to recognized sensitive IDs are refused. |
| Web | Administrator session, same origin, CSRF, protected transport, bounded body, masked readback and no-store. A compromised browser or administrator session remains trusted. |
| At rest | Authenticated encryption and separately stored restricted key material protect copies of the ciphertext alone. The broker and host administrators can access both files. |
| Native Kodi | Kodi may keep the value in ordinary settings and process memory. An add-on or its dependencies may read, display, log or transmit it. Privileged shell and Docker access cross this trust boundary. |
| Diagnostics and evidence | Keep applied-profile logs private. Recognized manually configured settings receive targeted protection. Arbitrary add-on output, pictures and recordings require inspection before sharing. |
| Snapshot and recovery | Internal snapshots can retain native settings byte-for-byte. Treat snapshots, profile exports and host backups as sensitive. Keep vault recovery material separate from shareable artifacts. |
| Replacement and revocation | Withdrawing a grant or deleting a vault entry stops subsequent vault use. Clear the setting in Kodi and rotate with the provider if copies may have escaped. |

## Administrator and agent workflow

On the Lab host, open `http://127.0.0.1:18100/credential-vault`. For remote
access to a loopback installation, use your existing SSH account and verify
the host key. Replace `LAB_SSH_USER` and `LAB_HOST` below with that account
and the Lab host's address, then keep the command running.

```sh
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:18188:127.0.0.1:18100 LAB_SSH_USER@LAB_HOST
```

Open `http://127.0.0.1:18188/credential-vault` on that computer and sign in as
Lab administrator. In a Lab installation configured for HTTPS, instead use the
trusted HTTPS Web origin and verify the browser’s certificate. The ordinary
LAN Web page provides instructions and disables entry.

Choose an alias such as `omdb-development`, enter `OMDb` as the service and
enter a separate development key. Earlier OMDb entries may have a custom
service label and can still be reviewed for their original destination.
Use the service label `TMDb` for the TMDb destination.
Start the intended managed profile with the
reviewed Aura and Skin Info Service installed. Review the destination for the
trusted agent’s current MCP credential, then confirm the approval. Use one use
for a first test. The review expires after five minutes. Approvals are bound
also to the client’s current authority revision. The actor and destination
are recorded in **Recent credential activity**. The activity list retains its
latest 128 events. Withdrawal applies to future operations, including after
credential or client replacement. It cannot cancel an operation already in flight.

Ask the agent to use the alias. It can discover exact approved destinations
with `managed_credential_list` and apply after acquiring the relevant profile.
For example, with the resolved generation and approval:

```json
{"generation":"omega","alias":"omdb-development","addon":"script.skin.info.service","setting":"omdb_api_key"}
```

A verified `managed_credential_apply` result means Kodi confirmed the setting
and the broker matched its persisted value. Verify the provider behavior in
Aura separately. A response indicating an unconfirmed native write can mean
Kodi received it before the response was lost. Inspect safe add-on behavior or
check privately in Kodi. Approve another use only after deciding whether to
retry. The broker writes a durable `started` event before dispatch. A start
with no terminal result indicates a possible interrupted application.

For real movie ratings, enable Skin Info Service's OMDb ratings source and any
Aura online enrichment controls relevant to the chosen screen. Authorize
managed network access explicitly before allowing the provider test. Choose a
movie with a valid IMDb ID and verify only the ratings the provider returns.
For TMDb enrichment, enable **Use custom TMDb API key** in Skin Info
Service’s native API Keys settings. Check a fresh provider result
with custom mode enabled before claiming TMDb qualification.
Record after leaving configuration, with a safe library or movie detail
screen visible. Export the authorized HD capture privately and review the full
selected video, screenshots, captions and metadata before sharing.

## Manual configuration

1. Start the appropriate managed Kodi instance.
2. Open the Web viewer through a protected connection.
3. Stop and finalize any active recording, then use **Take Control**.
4. Open the native add-on settings. For Aura’s OMDb integration use **Skin Info Service**.
5. Enter the key and save the native settings.
6. Close the settings and move to a safe screen.
7. Use **Release Control** to hand input back to the agent.

Manual configuration avoids a separate vault copy and keeps the value out of
the model. Choose it for unsupported destinations, native configuration that
requires several settings, or a single use where you prefer to enter and clear
the value yourself. Native readability and add-on trust limitations still
apply. Agents should leave sensitive settings closed. Keep passive viewers and
all recordings out of the credential-entry session.

## Snapshots, recovery and upgrade

Stop/Start retains native settings. Reset creates a fresh profile. Snapshot
Load creates a new working identity and may bring back the readable settings
from that checkpoint. The vault stays independent of both operations. No
operation automatically injects an alias into a newly created or restored
profile. Approve explicit reapplication after verifying the new profile.
Replacement updates the vault only. To remove a copy, use **Clear a native credential setting** on the running profile after the agent releases it. Revoke the
associated grants separately. The native UI is an equivalent removal path.
Clear before switching to untrusted code or granting access to someone else.

Private managed snapshots preserve Kodi settings as needed for restore and
exclude Kodi's `temp` directory. The broker exposes snapshot metadata and
restore, without an agent download of the raw archive. Managed source workspaces
contain add-on packages and source files. Keep profile copies, native settings,
snapshots, native debug bundles and management volume backups out of source
sync, the LAN media gallery and publication packages. There is no sanitized
profile export. Treat any operator-created export as credential-bearing unless
every relevant source has been reviewed. Keep it in encrypted private storage
with access restricted to recovery operators.

For broker and application upgrades preserve the managed volume. The remote
application database backup alone does not cover it. For a protected vault-only
backup, quiesce the managed broker and copy these exact files from the root of
its managed volume:

- `credential-vault/vault.aead` to a private encrypted recovery location.
- `credential-vault-key/key` to separately protected encrypted storage or
  offline owner custody. Keep an integrity checksum with each backup. The
  contents and both file locations belong in private recovery records.

Restore both files together on a quiesced isolated Lab first. Preserve the
directory mode `0700`, file mode `0600`, and native broker service ownership.
Check that the two files provide masked readback and **Withdraw all approvals**
before exposing MCP or starting Kodi. Only then restore to the intended site.
An old backup contains old entries. Never treat backup restoration as provider
revocation. If the key is lost, the ciphertext cannot be recovered. For a
new vault interrupted before its first entry, recover the exact pair if any
backup exists. Starting over requires an administrator to retire both vault
paths from the quiesced broker state. Preserve previous encrypted recovery
copies under the same access restrictions until they can be retired safely.

Copies already applied to Kodi may still be present in snapshots, native
settings, provider logs or backups. Rotate with the provider when necessary.
A compromised host, privileged shell, or untrusted Kodi add-on can get values
available inside the relevant trusted boundary.
