# Production Integration

Connect a Kodi device you already use, such as the Kodi box in your living
room. Start by checking its identity and status in Lab. The device keeps its
own Kodi process, settings, files and library. Continue to install add-ons,
restart Kodi and make backups on the device itself.

[![Kodi Lab connects to the device's native Kodi interface and its on-device Narrow Bridge.](../images/kodi-lab-visuals/architecture/v04-production-integration.webp)](../images/kodi-lab-visuals/architecture/v04-production-integration.svg)

## Before you start

Complete [Getting Started](getting-started.md). You can skip downloading a
managed runtime. Use a Kodi device you administer and a trusted network.
The Lab host must reach Kodi's native HTTP JSON-RPC and Bridge ports. To
install the Bridge from a repository, Kodi must also reach the repository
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

| What you want to do | What you need |
| --- | --- |
| Read native status | A verified native identity, an enabled production registration and inspection authority. An MCP client needs the **Production Inspection** preset, a grant for that specific device and the current `inspect` scope. |
| Read Bridge-backed information | Current pairing, verified capability and target permissions. Some observations can use the native Kodi connection. |
| Take a screenshot | Enable **Allow screenshots** on the device record when needed. Inspection scope, the specific target grant, verified Bridge support and any HTTP acknowledgement still apply. |
| Navigate remotely | Enable **Allow remote navigation** for Up, Down, Left, Right, Back, Home and Info. Inspection authority and support still apply. Suspension overrides navigation. |
| Control playback or volume | Separate **Production Remote Kodi** authority, the current `request_transient_control` scope and a one-shot approval in Web. A native-control HTTP acknowledgement applies where required. |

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
