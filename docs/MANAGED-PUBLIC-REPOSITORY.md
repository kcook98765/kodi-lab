# Test an external repository on disposable managed Omega

Kodi Lab works without an external repository. Its internal managed feed
installs reviewed development packages and dependencies. Kodi's official
repository remains part of Kodi.

The optional reviewed external test uses a separate disposable Linux Lab site
with no working profiles, Omega 21.3, and Docker IPv4 isolated gateway mode.
For ordinary manual work in Kodi, use the
[native package workflow](guide/development-only.md#work-manually-in-web-and-kodi).

## Approve the test on the host

Review a passive repository installer ZIP, the exact target ZIP and the original
uncompressed Omega catalog. The repository must declare one applicable Omega
directory, SHA-256 verification for the catalog and ZIPs, and one HTTPS hostname
for its catalog, checksum, package and artwork URLs. The installer may contain
repository metadata and passive artwork or documentation. A functional service
or another executable extension cannot be part of the installer. Review the
host's routable IPv4 address separately. These examples use placeholders for
operator-reviewed inputs.

```sh
docker compose -f compose.release.yaml --profile lab run --rm -T --no-deps --pull never \
  --user 1000:1000 --volume /path/to/reviewed:/reviewed:ro \
  --entrypoint kodi-lab-public-repository broker approve \
  /reviewed/repository.zip /reviewed/target-addon.zip /reviewed/addons.xml \
  --address "$REVIEWED_IPV4"
```

Use the site's Compose project and environment file. Repeat approval for each
repository you want to offer in the selector. Each ID has one reviewed test
package at a time, and one approval can be active in the disposable site.
Use `inspect` to list approvals, `inspect REPOSITORY_ID` to verify the exact
stored bytes, and `revoke REPOSITORY_ID` to withdraw approval. Stop the test
before changing or revoking approval. The CLI is a host-operator capability.
A Web administrator or trusted MCP client can select an existing approval.

## Run the test in Web or through MCP

In **Managed Kodi → Omega → Disposable external repository test**, choose and
select an approved repository. Prepare the profile and Start Kodi. For
non-system prerequisites, have the operator install the reviewed packages
through the private feed before bootstrapping the external repository. Use **Install
repository**, **Verify catalog**, then **Install approved add-on**. Confirm
service activation only if authorized. Release native viewer control before
running a reviewed install so Kodi Lab has exclusive input. Use **View** to
inspect the native result.

For an agent-assisted run, discover the credential-filtered MCP tools using
`tools/list`. Acquire the managed lease before using the repository tools.

1. Read `managed_public_repository_status`. Contract version 2 returns
   `approvals`, `selected_repository`, and `active`. The compatibility
   `approval` field is the active approval or the sole eligible idle approval.
   Choose the repository explicitly and pass its ID to
   `managed_public_repository_select`, with `approval_digest` when the server
   advertises it. Discovery and selection carry no new trust.
2. Prepare and Start Omega. For private baselines and prerequisites, ask the
   host operator to include the exact ZIPs in the
   [reviewed private catalog](MANAGED-V2-FRESH-INSTALL.md#approve-dependencies-for-native-installs).
   The agent may install only those exact private ZIPs while the test is active.
   The same profile supports passive agent inspection. Raw Kodi navigation and
   direct workspace deployment require the administrator during the test.
3. Use `managed_public_install` with the reviewed repository ID, version and
   digest. Use `managed_public_catalog` to refresh and check Kodi's native
   catalog. Use `managed_public_install` with the exact add-on ID, version and
   digest, supplying `allow_services="true"` only with consent. Check native
   origin, enabled version and byte verification in the response.

Kodi Lab uses the Versions dialog for the exact source and version. An
ambiguous repository label or native version choice causes a refusal. The
bootstrap also refuses an identity already installed in Kodi. Stop
playback before Stop. Stop removes the temporary relay and feed. If an
operation is interrupted, use Recover and inspect the receipt. A stopped
disposable profile is retained and requires an explicit Reset before an
ordinary Start. Named snapshots are protected from disposable test save/load.

## Network boundary

The relay allows CONNECT to the selected hostname on port 443, checks the same
TLS server name and uses the approved IPv4 address without runtime DNS. Kodi
still verifies the original HTTPS certificate. The isolated Kodi network has
no direct route to the host, LAN or internet. The private managed feed remains
local to the test. The relay has a 15-minute limit, also expires after Kodi
disappears, and has no restart policy.

Selection authorizes a narrow HTTPS path for the disposable test. The separate
general network setting for ordinary managed Kodi profiles keeps its existing
value. HTTPS paths and encrypted authority headers on the approved host are
outside the relay's visibility. The host operator must trust that endpoint for
the test window. Kodi verifies the catalog and package against the repository's
hashes. Kodi Lab checks the reviewed catalog, exact version, original repository
and installed bytes. The host may change content after review, and Kodi can
start a service before post-install readback. Use the private feed when
installation must be sourced from an exact locally reviewed archive.

## Upgrade and legacy approvals

Stop any active external test before upgrading the site. Previously installed
repositories and add-ons stay in their profiles. Legacy approvals have no
explicitly bound route and are shown as requiring fresh host approval. Their
records and artifacts are retained. A legacy selection cannot start a new
relay. If a legacy test still shows as active, use Stop or Recover. The existing
disposable-profile Reset rule applies after Stop. Reapprove reviewed inputs
using the current CLI on a fresh disposable site.
