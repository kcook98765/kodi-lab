# Production Integration

Connect Kodi that already runs on a device you own. The device keeps its
process, filesystem, settings, library and lifecycle. Lab can verify the
connection and exercise supported, separately authorized operations. You keep
control of add-on installation, update, restart and backup on that device.

[![The production target keeps its native JSON-RPC interface and the Bridge on the Kodi device.](../images/kodi-lab-visuals/architecture/v04-production-integration.webp)](../images/kodi-lab-visuals/architecture/v04-production-integration.svg)

## Connect in Web without a managed runtime

1. Complete [shared setup](getting-started.md) and skip runtime acquisition.
   Keep both systems on a trusted network. The Lab host must reach Kodi's
   native HTTP JSON-RPC and Bridge ports. For repository delivery, Kodi must
   also reach the repository origin shown in Web. Inspect the exact intended
   target and keep remote controls suspended during setup.
2. In Lab Web, choose **External Production Kodi → Connect**. Open **Install
   Kodi Lab Bridge** for the actual repository URL and instructions. Verify
   the compatible installed bundle and compare the reviewed Bridge package
   SHA-256 with its provenance. The [reviewed stable Bridge record](status.md)
   identifies the baseline. Use the full
   [operator procedure](../PRODUCTION-OPERATIONS.md#manual-production-bridge-installation-and-onboarding)
   for explicit trust establishment or the exact local ZIP path. For private
   repository delivery, fetch and verify the descriptor ZIP from your site,
   install it in Kodi, then select **Kodi Lab → Services → Kodi Lab Narrow
   Bridge** under **Install from repository**.
3. On the Kodi device, enable native HTTP control under **Settings → Services
   → Control** with authentication where supported. Install and enable the
   reviewed **Kodi Lab Narrow Bridge** service add-on locally, turn on
   **Enable bridge**, and restart Kodi locally for service startup. In its
   **Configure** screen choose **Pair Kodi Lab** for the temporary code.
4. In Web, choose **External Production Kodi** and submit the connection
   details and current code. Review the observed native device identity,
   exact HTTP risks where requested, and Bridge trust. Compare Kodi version,
   site identity and expected device. Enter current credentials and codes
   only in the approved interface. Use validated HTTPS where supported.
5. Open the target detail and confirm initial read-only posture. The native
   connection, verified Bridge and current grants are distinct. Native
   read-only verification can work without Bridge pairing through the
   documented advanced route. Pairing unlocks no agent permission on its own.

The deployed device and exact Bridge build determine available operations.
See [Bridge compatibility](../BRIDGE.md#version-and-capability-matrix),
[external setup](../LINUX-V1-INSTALL.md#install-and-pair-a-remote-kodi-bridge)
and the [qualification record](status.md). The exact candidate paired with a
controlled external Omega 21.3 installation with Bridge 1.1.35 before
managed Prepare or Start. A separate fresh Omega fixture installed the same
Bridge through the Lab site’s private repository. The private repository
comes from your verified local installation. Public package delivery remains
held with the software release.

![Kodi’s Services list on a controlled Omega fixture confirms installation of Kodi Lab Narrow Bridge 1.1.35.](../images/qualification/bridge-repository-omega-21.3.webp)

## Inspection and operation permissions

| Operation | Required authority or setting |
| --- | --- |
| Native read-only inspection | Current verified native identity, enabled production registration and applicable inspection authority. An MCP credential needs the Production Inspection preset, exact target grant and current `inspect` scope. |
| Bridge-backed inspection | Current pairing, verified capability and target permissions. Native fallback is available for some observations. |
| Screenshots | Default Off. Enable **Allow screenshots** on the device record if needed. Current inspection scope, exact grant, verified Bridge support and applicable HTTP acknowledgement still apply. |
| Remote navigation | Default Off. Enable **Allow remote navigation** for the documented seven actions (Up, Down, Left, Right, Back, Home and Info). Current inspection authority and support apply. Target suspension overrides it. |
| Playback and volume | Separate Production Remote Kodi authority, current `request_transient_control` scope and exact one-shot Web approval, with native-control HTTP acknowledgement where required. |

To use an optional client, create a separate scoped credential and authorize
the exact production target. Begin with read-only inspection of an explicitly
authorized controlled device. For example, discover the permitted tools,
verify the exact target and use `target_status` and `inspect_ui_state`
without requesting capture or mutation. Stop if the identity no longer
matches. Keep a development client separate from production access. A model
is optional and connects only to the external client.
[Authorization diagram](../images/kodi-lab-visuals/architecture/v10-authorization-and-trust.svg) ·
[Production operation rules](../PRODUCTION-OPERATIONS.md#least-authority-onboarding-checklist)

## Maintain or disconnect a target

Use the target's connection details to inspect its last verification and
current trust. In **Agents**, remove the exact target grant, revoke a scope,
or revoke the credential according to the access you intend to withdraw. Follow the [recovery and troubleshooting table](../PRODUCTION-OPERATIONS.md#recovery-and-troubleshooting)
for changed identity, credentials or address, pairing failure, suspension
and rollback. Review a changed device before reconnecting. Suspend controls
before fixing uncertain state. Revoke the affected grant or token when access
is no longer needed. Disable or retire the registration using the Web
administrator flow after checking its identity. The Kodi device continues
under local administration.

**Can I restart Kodi or deploy a test package from here?** Restart and
production software changes belong to the device operator. For add-on testing,
use managed Kodi or a separately enrolled **External Development Kodi**.

**Can traffic or screenshots leave my device?** Authorized inspection and
capture transfer data to Lab. Bridge HTTP authentication provides message
integrity where supported. HTTP can expose traffic in transit. Authorized
clients can retrieve data and may pass it to a model they operate. Keep
secrets, household media, private screenshots and pairing data out of shared
evidence. See [privacy and reporting](reference.md#privacy-and-security).
