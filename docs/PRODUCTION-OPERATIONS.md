# Production Kodi operator guide

## Authority boundary

Kodi Lab V1 manages registration, trust, least-authority presets/grants/scopes,
semantic inspection, screenshots and closed semantic remote actions. It does
not install or update production software, restart Kodi or its host, use SSH,
manage files, issue raw JSON-RPC, deploy user workspaces to production or own
production/host lifecycle.

The operator obtains, verifies, installs, upgrades, rolls back and restarts the
production Kodi bridge through ordinary operator/Kodi procedures. Kodi Lab then
proves and records which exact reviewed package is present. Operator action is
not evidence of Kodi Lab trust, and Kodi Lab trust is not installation
authority.

The bridge supports identity, capability proof, screenshots, protected UI
observations, bounded log reads/scans and optional system snapshots. It is
not an arbitrary control channel. Production control uses fixed server-owned
native semantic calls. Bridge mismatch suspends bridge-dependent screenshot and
control authority; native read-only inspection remains independent when its own
production identity/generation remains coherent.

## Required production artifact

A candidate built from this source contains `bridge/service.kodi_lab_bridge-1.1.35.zip`
and `bridge/BRIDGE.json`. Verify the full source-free bundle and compare the
exact ZIP hash with both provenance and `BUNDLE.json`. A hosted Kodi repository
and automatic updater are
not required or authorized.

Do not use a source tree, locally rebuilt archive or filename/version alone.
Obtain the exact reviewed ZIP and compare its complete lowercase
SHA-256 with the value in its reviewed provenance. The reviewed record must
also identify add-on ID/version, protocol, semantic fingerprint, capabilities,
supported Kodi versions and source reference.

The current stable candidate is **1.1.35**, with exact-release preview **1.1.36**
for managed Piers. These source candidates are distinct from published release
assets and from any target's installed version. See the [version/capability
matrix](https://github.com/kcook98765/kodi-lab/blob/main/docs/BRIDGE.md#version-and-capability-matrix). Bridge 1.1.7, 1.1.8 and 1.1.15
references in older reports describe those historical bytes. The current
artifact uses `otp-1`; its exact hash and source identity are in the candidate's
`bridge/BRIDGE.json`. Neither this document nor a filename alone approves a ZIP.
Updating Lab does not install or upgrade external Bridges.

## Manual production bridge installation and onboarding

Keep remote controls suspended on this Kodi while onboarding.
The current reviewed candidate uses the shared `otp-1` protocol. The bridge
displays a temporary four-character code; Kodi Lab creates a separate protected 32-byte credential.
Use the candidate's exact reviewed ZIP and provenance for pairing.

1. Obtain the exact bridge ZIP and provenance from the verified local bundle.
2. Compute SHA-256 locally and compare the entire value with the recorded
   checksum. Stop on any mismatch.
3. As the operator, manually install the ZIP through the normal local Kodi
   add-on procedure. This is not a Kodi Lab operation. Do not present SSH as the
   normal workflow.
4. In Kodi Lab Web administration, register the native production target with
   its literal private address, structured HTTP/HTTPS mode, port and protected
   credential.
5. Run native verification, inspect the bounded observed identity and explicitly
   confirm it.
6. Explicitly designate the target as production, then enable it read-only.
7. Register the exact reviewed bridge build in Web administration using its ZIP
   SHA-256, semantic fingerprint, add-on/protocol versions, capabilities,
   supported Kodi versions and source provenance.
8. For private HTTP, acknowledge the exact native/bridge address and bridge
   port risk in Web before pairing.
9. Enable the bridge on Kodi and obtain its four-character code. Enter the code
   and allowlisted bridge port in the production target's Web pairing form.
   Do not record the code in evidence.
10. Kodi Lab stages an authenticated provisional identity using `otp-1`.
    Refresh the page if the response is lost; a pending pairing can be resumed
    without entering another code.
11. Inspect the observed bridge UUID/build/protocol/Kodi identity and explicitly
    confirm installed production provenance. Pairing alone grants no scope.
12. Assign only the intended exact built-in preset, generic target grant and
    current revision-bound scopes. Leave both mutation vetoes set unless the
    exact validation or operator task deliberately needs control.

For private HTTP, record the exact Web risk acknowledgements required for
screenshot and native control configurations. HMAC authenticates bridge
messages but does not encrypt screenshot pixels; native HTTP control has no
bridge HMAC protection. Prefer normally validated HTTPS when available.

## Least-authority onboarding checklist

- Native registration is disabled/unverified initially.
- Native identity is observed and explicitly confirmed.
- Production designation is separately confirmed.
- Read-only enablement does not grant MCP authority.
- `Production Inspection` plus a generic grant and current `inspect` scope is
  the narrow starting point.
- Install/pair the reviewed bridge when associated container/selected-item UI
  observations, screenshots or production control are needed. Native UI
  observation fallback remains available without it.
- Enable Allow screenshots on the individual external Kodi when screenshots are
  intended. It defaults Off; no visual preset or scope is required. Legacy
  Production Visual Inspection assignments remain compatible.
- For Up, Down, Left, Right, Back, Home and Info, turn on **Allow remote
  navigation** on that Kodi. It defaults Off and uses the same exact-target
  inspection access. No control preset, navigation scope or native-control HTTP
  acknowledgement is needed for these seven actions.
- Suspending remote controls on this Kodi overrides navigation and prevents
  turning it On. Review the recorded navigation preference before resuming
  controls. Resuming leaves the preference at its saved value.
- Only separately approved playback/volume controls require the `Production
  Remote Kodi` preset, `request_transient_control` scope, exact one-shot Web
  approval and, over HTTP, the native-control risk acknowledgement.
- Record the HTTP screenshot risk acknowledgement when using HTTP for pixels;
  prefer HTTPS. HTTP does not encrypt navigation or screenshots.
- New production connections start disabled and unverified, with controls
  suspended and navigation Off. Resume controls only on the reviewed Kodi
  for which they are needed.

Screenshots and the seven navigation actions use inspection authority plus their
individual per-Kodi settings. Both settings default Off. Playback and volume
retain their separate permission and approval protections.

## Trust reviewed updates installed by the owner

On the connection page, **Trust updates from Kodi Lab's reviewed Bridge releases**
is Off for existing and newly registered targets. Enable it once for a currently
paired, approved External Production Kodi. This authorizes trusting eligible
installed software; it never installs, refreshes repositories, restarts Kodi,
changes settings, pairs a device or grants an agent a tool.

After you install a reviewed successor through Kodi, an authorized `log_read` or
`log_scan` request, or **Reverify bridge**, can recognize it. Lab requires the same
Bridge UUID and HMAC credential, native identity, unchanged network/transport
binding and exact current compiled reviewed release. The immutable review must
be active and support the native Kodi version. Only read-only observation additions
(`log_read`, `log_scan`, `ui_observation`, `system_snapshot`) can extend the
declared capability set; configured maxima, client/target permissions and
production protections still apply independently. A matching add-on version
alone is insufficient. `system_info` may consume
`system_snapshot` only under already-current trust: that diagnostic read does
not trigger adoption. Use the authorized log observation or explicit reverification
path first when adoption is needed.

Each adoption advances the software trust revision and records previous/new
reviewed build IDs (which retain exact version, fingerprint and ZIP digest),
persistent identity/transport binding, policy revision, actor, time and original
HTTP acknowledgement. The page shows the last accepted version and receipt ID.
Unchanged HTTP consent and navigation preference remain valid through this receipt;
stale in-flight operations, captures and transient-control approvals do not.
Existing revision-specific transient-control scopes can become stale; no new scope
or permission is issued. Target suspension and inspection grants remain unchanged. Viewing the page performs no Kodi probe.

Turn the setting Off to stop future adoption. Already accepted builds and valid
retained consent remain. Off is available even if the Bridge becomes unreachable,
revoked or needs manual verification. For changed identity/credentials/endpoints,
unknown or retired builds, incompatible versions, downgrades or security capability
changes, leave the target blocked, turn this policy Off and follow **Manual upgrade**
below. Re-pair only if actual UUID/credential continuity was lost. Never lower a
revision or edit stored trust/acknowledgement history to force acceptance.

The fingerprint is an authenticated Bridge self-report checked against pinned
reviewed artifacts, not a remote checksum of every installed byte. Updating Lab's
compiled release pins/provenance is a separate qualified release process; an older
Lab does not automatically trust a future advertised version.

Migration `0016_reviewed_bridge_updates` preserves existing registrations, secrets,
grants, policies, reviewed builds and acknowledgement rows without opting anyone
in. Once policy/receipt history exists, a lossy schema downgrade is refused. Use
supported retained-state backup/recovery procedures instead of deleting history.

## Manual upgrade

This remains the fallback when reviewed-update trust is Off or admission fails.
There is no automatic software installer.

1. Independently review and Web-register the exact new build before use.
2. Suspend remote controls on the Kodi being upgraded.
3. As the operator, verify the new ZIP checksum and manually install it through
   ordinary Kodi procedures.
4. Kodi Lab must observe drift and keep bridge-dependent authority inert. Do
   not edit stored identity to make it match.
5. Explicitly reverify native/bridge identity and confirm exact new provenance
   in Web administration.
6. Re-pair with a fresh bridge-generated four-character code if bridge UUID or secret continuity
   changed.
7. Revoke stale authority and issue fresh scopes bound to current native
   generation and bridge revision.
8. Restore only the intended preset/grant/scopes; clear mutation vetoes only
   for a deliberate bounded action.

On failed upgrade, keep mutations blocked and control suspended. The operator
may manually reinstall the exact prior reviewed ZIP after verifying its
checksum. Treat rollback or reinstall as drift: reverify, re-pair if identity
or secret continuity changed, confirm prior provenance again, and issue fresh
revision-bound scopes. Never restore authority by lowering a generation or
revision, editing evidence, or retrying an ambiguous mutation.

## Transient approval behavior

Standing actions needing no one-shot approval are `up`, `down`, `left`,
`right`, `back`, `home` and `info`. Approval-required actions are
`play_pause`, `stop`, `previous`, `next`, `volume_up`, `volume_down` and
`mute_toggle`. `context_menu` and `select` are always prohibited.

A new transient `remote_action` request creates one pending exact intent after
current authority and veto checks. Pending lifetime is at most fifteen minutes.
Web approval is one-shot and dispatchable for at most five minutes from
approval; neither deadline extends. MCP cannot approve its own request and
receives no bearer approval token.

After Web approval, retry the same client request UUID with the exact same
target and action. Consumption and receipt claim are atomic before at most one
native send. Replaying the same request returns history and cannot send again.
A changed request conflicts. Crash or uncertain response after claim is a stop
condition: do not invent a new request UUID to “try again.”

## Screenshot and privacy

Production screenshots require ordinary `target.inspect` authorization, the exact
target grant, current production inspect scope, Allow screenshots set to On and
the complete native/Bridge trust and transport intersection. Screenshot must
also be present in the configured capability maximum and verified Bridge support.
The setting adds no technical support or control authority; no visual scope or
additional visual preset is required.

Kodi Lab does not durably retain production screenshot pixels, base64,
thumbnail, preview or raw bridge response. It retains only bounded metadata
such as UUIDs, generations/revisions, dimensions, encoded size, digest, outcome
and timing. The receiving MCP client may display, log, cache or otherwise
persist pixels outside Kodi Lab; its privacy policy is a separate boundary.

HTTP HMAC supplies integrity/authentication, not confidentiality, so LAN
observers may see PNG bytes. Prefer certificate-validated HTTPS. For validation
Stage B, put Kodi on a benign, non-sensitive screen before taking the single
authorized screenshot.

## Upgrade from the former global production block

The target control migration translates an enabled predecessor block into
suspension and navigation Off for every existing production registration.
If the predecessor block was clear, each target keeps its saved suspension
and navigation values. Each target revision advances once, so old navigation
requests and stale Web changes cannot use pre-upgrade authority. Pending and
approved one-shot requests are cancelled with audit events in both cases.
The migration preserves scopes, grants, credentials, exact trust bindings,
and consumed, terminal and ambiguous dispatch records. Older native HTTP
acknowledgements for playback and volume become stale because they bind
the target revision. Review and record a fresh acknowledgement before
requesting those controls over HTTP. The navigation and screenshot settings
retain their separate consent paths. Historic epoch
columns remain for receipt integrity and older backup formats.

The old control provided one atomic fleet-wide action, including protection
for targets later resumed while the global block stayed on. Operate
controls individually after upgrade. Suspension applies before dispatch and
cannot cancel a command Kodi has already received. Read-only inspection
remains available under its own authorization.

Before taking a rollback backup, quiesce external mutation callers and
finish classifying any in-flight work. Cancel pending or approved requests
through the predecessor Web queue and verify it is empty while making the
backup. The packaged transition refuses a rollback backup with either live
approval state. Retain consumed and ambiguous receipts, including any
created after the predecessor backup. Keep mutation callers quiesced through
upgrade and rollback. Before resuming external callers after rollback,
reconcile denials, revocations and ambiguous work recorded after the backup.
Use the supported matching predecessor restore and preserve a separate
stopped, approval-drained successor backup with its verified ancestry for
clean recovery. Before reopening the recovered site to callers, reconcile
denials, revocations and uncertain requests made after that backup too.

## Recovery and troubleshooting

| Condition | Kodi Lab behavior | Operator response |
|---|---|---|
| Native reachable, bridge missing | Native inspection may remain available; visual/control authority is unavailable. | Install the exact reviewed ZIP manually if those capabilities are intended, then pair and confirm provenance. |
| Bridge unreachable | Bridge-dependent work is denied; native inspection remains independent. | Check Kodi/add-on/network state under operator authority. Do not bypass trust or automatically retry a mutation. |
| Bridge identity mismatch | Bridge authority is suspended and its revision advances as designed. | Stop, inspect the installed package/identity, then explicitly reverify or reinstall/re-pair. |
| Unreviewed build | Pairing/provenance confirmation cannot authorize it. | Remove or retain it under operator control; install an exact registered reviewed build. |
| Bridge UUID reset | Prior secret and revision-bound authority are unusable. | Generate a fresh four-character code on the bridge, re-pair, confirm provenance and issue fresh scopes. |
| Native generation changed | Old native and dependent scopes remain stale. | Reverify native identity, reconfirm production designation, then issue fresh current-generation scopes. |
| Target reinstalled | Treat identity/build continuity as unproved. | Keep mutations blocked; redo native verification/designation and bridge pairing/provenance as applicable. |
| HTTP acknowledgement stale | Exact configuration-bound visual/control authority is denied. | Review the current HTTP risk in Web and create a new exact acknowledgement, or migrate to validated HTTPS. |
| Remote controls suspended | New dispatch to this Kodi is denied. | Keep controls suspended until this Kodi needs them. Review the saved navigation preference before resuming. |
| Approval expired | The old request cannot dispatch. | Reassess intent and authority; only then create a genuinely new request. Never relabel an ambiguous claimed request. |
| Ambiguous action receipt | Receipt identity remains protected and no redispatch occurs. | Stop and reconcile evidence. Do not retry with a new UUID. |
| Failed upgrade/rollback | Bridge-dependent authority remains inert. | Manually install an exact reviewed package, reverify/re-pair and issue fresh scopes; do not downgrade revisions. |
| Kodi restart needed | Kodi Lab has no production lifecycle authority. | The operator restarts Kodi/host through normal operational procedures, then rechecks trust and reachability. |

Unknown, contradictory or incomplete evidence fails closed. Do not recover by
overwriting reviewed identity, lowering revisions, deleting receipts, repeating
an uncertain mutation, or adopting an unreviewed package.
