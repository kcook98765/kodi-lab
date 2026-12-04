# Production Integration

Connect a Kodi device you already use, such as the Kodi box in your living
room. Start by checking its identity and status in Lab. The device keeps its
own Kodi process, settings, files and library. Continue to install add-ons,
restart Kodi and make backups on the device itself. Basic Web verification
needs no AI, MCP client or Vault entry. For the native-only path, see
[Using Kodi Lab Without AI](using-kodi-lab-without-ai.md#5-check-an-everyday-kodi-device-without-installing-a-managed-runtime).

[![Kodi Lab connects to the device's native Kodi interface and its on-device Narrow Bridge.](../images/kodi-lab-visuals/architecture/v04-production-integration.webp)](../images/kodi-lab-visuals/architecture/v04-production-integration.svg)

## Before you start

Complete [Getting Started](getting-started.md). You can skip downloading a
managed runtime. Use a Kodi device you administer and a trusted network.
The Lab host must reach Kodi's native HTTP JSON-RPC port and, if used, the
Bridge port. For repository installation, Kodi must also reach the repository
address shown in Web. Keep remote controls suspended during setup.

Kodi's built-in HTTP interface supplies native status. The **Kodi Lab Narrow
Bridge** is a service add-on that runs on the device and enables additional
supported operations. Check the
[Bridge version and capabilities](../BRIDGE.md#version-and-capability-matrix)
before choosing how to connect.

## Connect in Web without a managed runtime

1. In Web, go to **External Production Kodi → Connect** and open **Install
   Kodi Lab Bridge** for your site's repository address and instructions.
   Verify bundle compatibility and compare the Bridge package SHA-256 with
   its recorded provenance. Use the
   [on-device install and trust procedure](../PRODUCTION-OPERATIONS.md#manual-production-bridge-installation-and-onboarding)
   for a private repository or verified local ZIP. For repository delivery,
   verify and install the descriptor ZIP from your site, then in Kodi use
   **Install from repository → Kodi Lab → Services → Kodi Lab Narrow Bridge**.
2. On the device, enable native HTTP control in **Settings → Services →
   Control** and configure authentication where supported. Turn on **Enable
   bridge** in the reviewed Narrow Bridge add-on and restart Kodi locally. In
   the add-on's **Configure** screen, choose **Pair Kodi Lab** for a temporary
   pairing code.
3. Return to **External Production Kodi** in Web. Enter the device connection
   details and the current code. Compare the reported device and Kodi version
   with the device intended for pairing. Check the site identity and Bridge
   trust details, review any plain-HTTP acknowledgement, and use validated
   HTTPS where supported. Enter credentials and codes only in the approved
   interface.
4. Open the device details. Check that the native identity is verified, Bridge
   trust is established if you paired it, and access starts with read-only
   inspection. Screenshots and remote navigation start off. Pairing alone
   does not grant access to a client.

![Kodi's Services list shows Kodi Lab Narrow Bridge installed and enabled.](../images/qualification/bridge-repository-omega-21.3.webp)

After installation, look for **Kodi Lab Narrow Bridge** in Kodi's **Services**
list. The version shown depends on the verified bundle you installed.

## Check an everyday device

After restarting your living room Kodi locally, open its device record in
Lab and check that the reported identity and verification match what you
expect. Keep screenshots and navigation off if you only need status. Basic
native read-only verification can also work without Bridge pairing. See
[the advanced connection procedure](../LINUX-V1-INSTALL.md#install-and-pair-a-remote-kodi-bridge).

## Inspection and operation permissions

| Task | What you can do in Web | What an authorized client can do |
| --- | --- | --- |
| Read native status | Run **Check Kodi connection** on a disabled registration to record native identity. View saved verification and status. | With an enabled, verified target, use **Production Inspection**, an exact target grant and the current `inspect` scope for supported live observations. |
| Read Bridge-backed information | Pair or reverify the reviewed Bridge and view its recorded trust and status. | Run supported read-only tools with verified capability and target authority. Some observations use native Kodi directly. |
| Take a screenshot | Set **Allow screenshots** on the device record. | Capture with current inspection authority, the exact target grant, a trusted Bridge, approved and verified screenshot support, and any required HTTP acknowledgement. |
| Navigate remotely | Set **Allow remote navigation** and manage suspension. | Send Up, Down, Left, Right, Back, Home or Info with current inspection authority and verified support. Suspension overrides navigation. |
| Control playback or volume | Approve or deny the client’s exact one-shot request. Acknowledge native-control HTTP risk where required. | With **Production Remote Kodi** authority and the current `request_transient_control` scope, request approval and then execute the approved action. |

If you connect an optional MCP client, use its own scoped credential and grant
access to the specific device. Start with read-only status and stop if the
reported identity changes. Keep its credential separate from any development
client. [Production permissions and onboarding checklist](../PRODUCTION-OPERATIONS.md#least-authority-onboarding-checklist)

## Maintain or disconnect a target

- **Connection failed or identity changed.** Check native HTTP reachability,
  the device address, credentials and expected identity. Suspend controls
  while investigating. Recheck Bridge trust before resuming access.
- **Pairing failed.** Check that Narrow Bridge is enabled and running, verify
  its listener and package compatibility, then use a current pairing code.
- **A client no longer needs access.** In **Agents**, remove its device grant,
  revoke the relevant scope or revoke the credential. You can disable or
  retire the device registration in Web after verifying its identity. You can
  still use Kodi locally.

[Detailed recovery steps](../PRODUCTION-OPERATIONS.md#recovery-and-troubleshooting) ·
[Security and Privacy](security-and-privacy.md) ·
[Bridge build records](status.md#evidence-baseline)
