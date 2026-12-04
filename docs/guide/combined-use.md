# Combined Use

Use one Kodi Lab site to test an add-on or skin in managed Kodi and check the
Kodi devices you already use. You can manage both paths manually without an AI
client or Vault entry. [Manual capabilities and walkthroughs](using-kodi-lab-without-ai.md) For example, try a new skin build in managed
Kodi while keeping the living room device available for normal viewing.

[![One Lab site connects to a managed test runtime and separately to a Kodi device you already run.](../images/kodi-lab-visuals/architecture/v05-combined-use.webp)](../images/kodi-lab-visuals/architecture/v05-combined-use.svg)

## Before you start

Complete [Getting Started](getting-started.md). Have space for a managed
runtime and its profile, a test package and repository, and access to the
settings on the existing Kodi device. Use the trusted network and device
requirements in [Production Integration](production-integration.md#before-you-start).

## Set up both paths

1. Follow [Development Only](development-only.md#work-manually-in-web-and-kodi)
   to approve Omega 21.3, prepare its working profile and open **View** to try
   a test build. One managed Kodi can run at a time.
2. Open **External Production Kodi → Connect** and follow the
   [connection steps](production-integration.md#connect-in-web-without-a-managed-runtime).
   Give the device a recognizable label such as **Living room**. Verify its
   native device identity and, if paired, its Bridge trust. Begin with
   read-only inspection.
3. If you use clients, give the test client the required managed access. Use
   a separate production inspection credential with a grant for your
   specific living room device and its current inspection scope. Check the
   target type and identity before assigning a task.

In Web you should see the test runtime under **Managed Kodi** and your
existing device under **External Production Kodi**. Each has its own state
and permissions. A display name or a reachable address grants no access.

<a id="check-separation-with-a-bounded-task"></a>

## Test a skin and check the living room device

Open **Managed Kodi → View**, try your test skin, then **Stop** the managed
runtime. The managed profile retains your test settings. Open the existing
device's record and check its status. It'll still be available if its
connection and inspection permissions are current. Stopping the test runtime
leaves your living room Kodi running.

<a id="review-and-distribute-deliberately"></a>

## Keep test builds in your test environment

Use the test repository to iterate on packages. When you're ready to update
your everyday device, use that device's own Kodi install and update process.
For another test device, register and verify it separately in Web as
[External Development Kodi](../EXTERNAL-DEVELOPMENT-UI.md). Lab-mediated
deployment requires an authorized MCP client, reviewed Bridge capabilities,
source and target grants, workspace binding and package provenance.

## Recover without disrupting the other path

- **Managed Start or View fails.** Check the intended runtime, its owner and
  free space. Follow [managed troubleshooting](development-only.md#what-if-an-install-test-or-snapshot-fails).
  Confirm runtime and sample pack compatibility before loading a snapshot
  that will replace your test profile.
- **An existing device stops responding.** Follow
  [external connection recovery](production-integration.md#maintain-or-disconnect-a-target).
  Suspend controls if the identity is uncertain.
- **You need to restore a backup.** Use
  [site recovery](getting-started.md#maintenance-and-recovery) for Lab and
  managed state, and the device's own backup for your existing Kodi. Recheck
  device grants after a site restore. Export any private media you need to
  retain before changing Lab storage.

[How Kodi Lab Works](architecture.md) ·
[Technical and Contributor Resources](technical-resources.md)
