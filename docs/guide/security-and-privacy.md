# Security and Privacy

Run Kodi Lab on a host you control, on a trusted network. If you open Kodi
to another application, that application can see or do whatever its access
permits. The same trust decision applies to a remote-control app, a script
or an AI-assisted client. Start with the access you actually need. You can
use Lab manually without AI, client registration or a Credential Vault
entry. [Using Kodi Lab Without AI](using-kodi-lab-without-ai.md)

## What Kodi Lab protects

- **Access to Lab.** Web requires an administrator sign-in. An optional MCP
  client uses its own revocable credential, tool scopes and target grants.
  Grant a client access to a specific Kodi and review what it can do there.
  An approval for one action can be narrower than permission to reach the
  device. Keep test and everyday device credentials separate.
- **Managed development state.** Reviewed runtime recipes, separate working
  profiles, restricted control interfaces and outbound network access off by
  default help keep experiments away from everyday Kodi. The privileged
  broker handles the managed runtime and Docker operations. Web and MCP
  have no direct Docker socket. A host or Docker administrator can access
  the underlying state.
- **Existing devices.** Lab can verify native identity and begin with
  read-only inspection. Pairing the optional Narrow Bridge establishes
  device trust. Client access requires its own authorization. Screenshots
  and navigation start off. Separate, one-shot approvals govern supported
  playback and volume actions. You can suspend remote controls or revoke
  access. [Production permissions](production-integration.md#inspection-and-operation-permissions)

[![Web and MCP use separate credentials. Target grants and operation approvals control access to managed and external Kodi.](../images/kodi-lab-visuals/architecture/v10-authorization-and-trust.webp)](../images/kodi-lab-visuals/architecture/v10-authorization-and-trust.svg)

## What you still need to trust

**Managed Kodi** runs on the Lab host. It has its own Kodi profile, add-ons
and library state. Use reviewed add-ons and dependencies, and only give the
runtime the data and network access the test needs. Native Kodi add-ons run
as code inside Kodi. They can read their own settings and may share access
to files, memory, media or network resources with other code in the runtime.
An add-on can display, log or transmit information it can read. Profile and
network separation reduce exposure. Treat the runtime as a shared trust
boundary for its add-ons, not a sandbox for untrusted code.

**External Production Kodi** stays on its own device with its own files,
accounts, add-ons, media and lifecycle. Enabling Kodi's HTTP interface or
installing a Bridge increases the number of ways software can reach it.
Use Kodi authentication where supported, limit network reachability and
install only the reviewed Bridge for that device if the extra capabilities
are needed. Read-only access can still disclose library, playback, screen
or log details wherever those observations are authorized. Remote control
can change what a viewer sees or hears. Lab's permissions govern requests
through Lab. Other software with direct access to Kodi is governed by the
device and network configuration. Suspending access prevents future
authorized actions within that scope, while a command Kodi already received
may finish.

## Network access

Default Web and MCP access is local. Keep Web, MCP, private package feeds
and Kodi control ports off the public Internet. For remote access, use a
trusted private network and the [supported HTTPS/WSS or protected access setup](../WEB-NETWORKING.md).
The Ubuntu private-LAN HTTP option leaves traffic unencrypted. It separates
the LAN Web listener from the local MCP listener. A protected Web connection
does not encrypt the separate connection between Lab and Kodi. Signed Bridge
requests can authenticate messages and verify integrity over HTTP, but HTTP
does not keep content private. Native JSON-RPC uses its own transport.
[Web, MCP and device connections](../WEB-NETWORKING.md#web-mcp-and-external-kodi-are-different-connections)

## Accounts and credentials

**View** lets an administrator watch managed Kodi. **Take Control** grants
temporary keyboard and pointer access, separate from permission to Start,
Stop or change a profile. Check for viewers or active recordings before
opening private settings. Keep administrator sessions, bearer credentials,
passwords and pairing codes private. Use **Agents** to remove a client's
grants or revoke its credential when access is no longer needed.

## The Credential Vault is optional

Ordinary installation, manual operation, skin and add-on development,
sample-library testing, supported native library operations and production
integration need no Vault entries or personal metadata API keys. Provide
a personal OMDb, TMDb or other service key only when the specific feature
requires it. For example, a test of Skin Info Service using a custom key
needs a key for that provider. Stock Kodi scraping and the offline sample
library need no personal key. If a key is needed, use a separate limited-scope
development credential where the provider supports it. Keep it out of
chat, source, logs and screenshots.

The Vault encrypts its stored entries and keeps its encryption key
separately in restricted broker storage. An administrator enters the key
through supported HTTPS or protected literal-loopback Web access. The
administrator can authorize an exact named entry for a supported setting
on a specific managed Kodi profile and reviewed installed add-on build,
with a grant tied to the current MCP client and credential. The dedicated
MCP credential tools expose the alias and result without returning the
secret value. Supported destinations are limited to reviewed settings.
For external Kodi and other settings, use the relevant native setup.
A Vault grant does not open the managed network for a provider call.

Once delivered, Kodi and the add-on can keep the value in ordinary
settings or memory. An add-on or dependency can use it, including
sending it to a service if network access allows. The Vault's encryption
protects its own stored document. Keep anyone with privileged host or
Docker access within your trust boundary. Revoking a grant or removing a
Vault entry ends future Vault use under that grant or entry. Clear any
already applied value in Kodi separately and rotate the key with the
provider when needed. Old snapshots and backups can retain prior values.
Manual entry directly in a trusted add-on is also an option. Stop capture
and close viewers before entry. [Vault destinations, grants and recovery](../CREDENTIAL-VAULT.md)

## Recordings and exports

Screenshots and recordings can show media titles, accounts, settings or
people's private content. Logs may contain paths, device details or secrets
printed by add-ons. Profiles can contain library history, settings and
applied keys. Snapshots and backups can preserve that information long
after a test ends. Keep these files private, restrict recovery access, and
review individual files before sharing them. Treat redaction of recognized
values as partial protection.

The originating Web login can retrieve its own managed recording. An MCP
recording requires the original issuing credential and current authority.
Web administrators can manage recording storage. Access to the inventory
does not unlock another session's or client's original media. An authorized
client can deliberately submit a selected copy to **Media Review** for Web
administrators. Exported or downloaded files are outside Lab's access controls.
Check who can read the [optional host archive](../HOST-INSTALLER.md#optional-media-archive-on-ubuntu)
before enabling export. Automatic export is off by default. The archive
operator manages the exported files and their retention.
[Managed recordings](../MANAGED-RECORDING.md) · [Media Review](../MEDIA-REVIEW.md)

## Optional external AI providers

You choose whether a separate client uses a local model or an external
provider. If you choose an external one, prompts, tool results and attached
files may leave your host. Depending on the client and task, that can include
source code, log excerpts, screenshots or video, library names, device
details or other information from Kodi. The client's configuration determines
what it sends. Consult the provider's retention, access and data-use terms,
and avoid giving the client data you would not want to send. Lab's local
access checks control what a client can obtain through Lab. They cannot recall
copies or govern what the recipient transmits.

## Report a vulnerability

Use the [private security reporting process](../../SECURITY.md) for a
suspected vulnerability. See [Troubleshooting and Support](reference.md) for
routine issues and what to omit from a public report.
