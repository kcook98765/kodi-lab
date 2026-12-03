# Development Only

Use this configuration to build and test add-ons or skins in a separate
Lab-managed Kodi environment. Start with [shared installation](getting-started.md).
You can do the manual workflow without an agent, a model or an existing Kodi
device.

[![Development Only shows Web access, managed Kodi, the private package feed and optional MCP.](../images/kodi-lab-visuals/architecture/v03-development-only.webp)](../images/kodi-lab-visuals/architecture/v03-development-only.svg)

## Work manually in Web and Kodi

1. Follow [first login and next task](getting-started.md#first-login-and-next-task)
   to approve the reviewed Omega 21.3 runtime in **Kodi Runtimes**. After
   **Ready**, open **Managed Kodi**, select Omega and choose
   **Prepare profile** once. Prepare binds the reviewed runtime and creates a
   stopped working profile. Choose **Start** and wait for Kodi readiness.
2. Choose **View**. Use **Take Control** when you want to drive Kodi, and
   **Release Control** when finished and wait for **View only**. The shared
   runtime owner separately controls lifecycle and profile mutations.
3. Use a reviewed and reachable test repository. Approve required dependency
   artifacts in advance, and obtain consent before any package can activate
   service code. In Kodi, open **Add-ons**,
   select the package icon and choose **Install from repository**. Select
   the reviewed package and run it from its native add-on category. The Lab
   repository used for external Bridge onboarding is a separate delivery path.
   If you need to install a repository descriptor ZIP, verify its bytes and
   review Kodi’s **Unknown sources** prompt before proceeding. After
   publishing a reviewed update to your test repository, use **Options →
   Check for updates**, then select the intended repository and version
   under **Versions** in the add-on information screen. Keep source in a
   separate worktree.
4. Use a disposable program, video plug-in or skin. The MIT-licensed
   [Toolkit sample](https://github.com/kcook98765/kodi-agent-toolkit/tree/02fe628e9eda01a04892ad1f78a5efb7ec1ae334/fixtures/valid/script.toolkit.sample)
   is a minimal Program root for a test repository managed by the operator.
   Its run writes `Toolkit sample ready` to the Kodi log at INFO. Package
   the complete add-on root with its license and use the approved package
   path. For an iteration, change only the message, package a reviewed
   revision, update in Kodi and look for the new message. Configure
   appropriate Kodi logging if INFO is filtered.
5. Choose **Stop** in Web to retain the profile. Use **Release managed
   ownership** if you hold the owner and intend to hand it to someone else.
   Keep a named snapshot if you need a stopped checkpoint.

A manually managed repository must be reachable from the selected managed
network. Default managed egress is off. Enable outbound access only when
needed for reviewed content, then Stop and Start to apply it. The special
[public repository qualification lane](../MANAGED-PUBLIC-REPOSITORY.md) uses
a separately approved disposable site. The ordinary broker-local package feed
and catalog are the controlled managed agent path. Web **View** exposes native
Kodi input. Direct edit and deploy from a private MCP workspace is a separate
workflow.

[Manual development poster](../images/kodi-lab-visuals/architecture/v08-manual-development.svg) ·
[Managed install contracts](../MANAGED-V2-FRESH-INSTALL.md#approve-dependencies-for-native-installs)

## Optional client-assisted development

The administrator creates a client in **Agents**, grants **Trusted Managed
Lab** for this managed environment, and issues a private bearer token. Configure
your MCP client against the configured listener. The default local endpoint
is `http://127.0.0.1:18100/mcp`. Discover tools with that credential. Use the
[client setup and role reference](../DEVELOPMENT-SETUP.md#when-someone-needs-to-act).
The independent
[Kodi Agent Toolkit](https://github.com/kcook98765/kodi-agent-toolkit/tree/02fe628e9eda01a04892ad1f78a5efb7ec1ae334)
offers optional validation, ZIP transfer, recording export and OpenCode presets.
An MCP client can operate without AI. A model, if used, serves the client.

1. Identify the intended managed generation and release conflicting Web
   ownership. Authorize the task around the exact sample, runtime and intended
   changes. The agent calls `managed_acquire`, checks `managed_status`,
   prepares on first use with `managed_prepare`, then calls `managed_start`.
2. Admit the exact ZIP with its digest before requesting a native
   `managed_addon_install`. Kodi installs through the private feed. A host
   operator reviews and approves any missing dependency ZIPs. Obtain explicit
   task consent before activating service code. Standalone service roots are
   outside the managed native root install contract.
3. Run the sample and observe a fresh native log entry. For a source-only
   iteration, open a bound private workspace, edit the message, Stop Kodi
   and use `managed_workspace_deploy` against the verified installed
   baseline. Resolve any exact-file review request before deployment.
4. Restart, run and verify the new message. Use passive Web **View** for
   observation. **Take Control** temporarily reserves native input. Choose
   **Release Control** to hand it back. Ask the agent for selected private
   evidence and a short readback of install and execution.
5. Have the agent Stop and release managed ownership. Recover an unconfirmed
   exit with the administrator workflow before another mutation.

[Agent-assisted poster](../images/kodi-lab-visuals/architecture/v09-agent-assisted-development.svg) ·
[Exact tool contracts](../MCP-TOOLS-AND-PERMISSIONS.md#managed-kodi) ·
[Toolkit and Lab responsibilities](../DEVELOPMENT-SETUP.md#project-responsibilities)

## Profiles, sample media and review

Each runtime version has one retained working profile. Stop the active runtime
before starting another. Save or load snapshots while stopped. Load replaces
the working profile and requires the original compatible runtime and referenced
sample pack. Runtime containers can be replaced within that reviewed contract.
See [managed state and recovery](../MANAGED-V2-FRESH-INSTALL.md#state-and-recovery)
and [runtime and storage planning](getting-started.md#prepare-the-host).

Select an [optional sample library](../MANAGED-SAMPLE-LIBRARIES.md) for the
stopped profile, then scan it natively after Start. Use the offline fictional
pack to keep test media controlled. Use appropriate
[Kodi logs](../KODI-LOGS.md), supported screenshots and
[recording](../MANAGED-RECORDING.md) to verify actual behavior. Recordings stay
with their issuing session or credential. [Media Review](../MEDIA-REVIEW.md)
holds selected copies for authorized Web review. If the operator configured a
[host archive](../HOST-INSTALLER.md#optional-media-archive-on-ubuntu), authorized
exports sit outside Lab access controls. They remain under the operator's
storage and retention policy.

## Can I use a Kodi I already have for tests?

Yes, as a separate **External Development Kodi** target. Use its own verified
Bridge capabilities, exact target and source grants, workspace binding and
provenance checks. The device retains its own lifecycle. See
[external development](../EXTERNAL-DEVELOPMENT-UI.md) and the
[paired workflow](../LINUX-V1-INSTALL.md#paired-development-target-and-narrow-mcp-administration).
Use [Production Integration](production-integration.md) for everyday Kodi.

## What if an install, test or snapshot fails?

Check your exact runtime status, package digest and native Kodi dialog before
retrying. Read the [common troubleshooting steps](reference.md#troubleshooting-and-reporting).
The [qualification record](status.md) identifies the exact candidate and
what was exercised. Native Omega 21.3 accepted an install and a deliberate
update from an operator-owned test repository. An independent MCP client
qualified the private-feed install and the stopped source-edit workflow.
