# Development Only

Use a Lab-managed copy of Kodi to try an add-on or skin without changing the
Kodi installation you use every day. You can write code in your usual editor,
install a test build in Kodi, and watch or control Kodi from the browser. A
coding agent is optional. See [Using Kodi Lab Without AI](using-kodi-lab-without-ai.md)
for hands-on examples and [when a service key is needed](security-and-privacy.md#the-credential-vault-is-optional).

[![The browser opens a managed Kodi test environment with its own profile and package feed. An MCP client can connect separately.](../images/kodi-lab-visuals/architecture/v03-development-only.webp)](../images/kodi-lab-visuals/architecture/v03-development-only.svg)

## Before you start

Complete [Getting Started](getting-started.md) and sign in as administrator.
Have a test add-on or skin and a reviewed repository that the managed Kodi
runtime can reach. Use a separate Git worktree for source and review the
package and its dependencies before installing. Obtain explicit consent
before activating service code.

## Work manually in Web and Kodi

1. In Web, open **Advanced → Kodi Runtimes**, select **Omega 21.3**, and choose **Show
   version and next step**. In the Omega card choose **Install**. Review the
   recipe, select **I reviewed this runtime and action**, then choose
   **Approve this setup action**. Wait for the runtime to show **Ready**.
2. In **Managed Kodi**, select Omega and choose **Prepare profile** on first
   use. This creates the folder where Kodi keeps its settings, add-ons and
   library. For an independent test repository, save a clean snapshot while
   stopped before installing its descriptor. If the reviewed origin requires
   outbound access, enable and save **Allow network access** while stopped.
   This setting applies to the whole Lab site. Choose **Start** and wait for
   Kodi to be ready.
3. Open **View**. Start in **View only** while you check that Kodi is on screen.
   Choose **Take Control** to use Kodi in the browser. When done, choose
   **Release Control** and wait for **View only**. The right to send keyboard
   and pointer input is separate from ownership of Start, Stop and profile
   changes.
4. If you need to add the repository, [verify the descriptor ZIP](#check-a-remote-repository-zip)
   and its package hashes. In Kodi, use **System → File manager → Add source**
   to add the reviewed origin. Under **System → Add-ons**, review the
   **Unknown sources** prompt and choose **Install from zip file**.
5. In Kodi, open **Add-ons**, select the package icon, then choose **Install
   from repository**. Select your reviewed test repository and package.
   Open a program or video add-on from its Kodi category, or select your
   installed skin in Kodi's interface settings. Check the
   [native install requirements](../MANAGED-V2-FRESH-INSTALL.md#approve-dependencies-for-native-installs)
   for dependency approval and the supported package types.
6. To test an update, edit the source locally and put the reviewed new package in
   your test repository. Use **Options → Check for updates**, then select the
   intended repository and version under **Versions** on the add-on information
   screen. Verify the change in Kodi.
7. Release control, close **View** and choose **Stop** in Web. To restore a
   clean test profile, load the earlier snapshot while stopped. If you enabled
   outbound access for the test, clear it, then Start to apply isolation and
   Stop when finished. Use **Release managed ownership** if handing the profile
   to someone else.

### Check a remote repository ZIP

For a descriptor opened from an HTTP or HTTPS file source, Kodi can seek
within the ZIP. Before opening a reviewed repository descriptor of at least
ten bytes, check a real ranged GET against its exact URL:

```sh
curl --disable --fail --silent --show-error --max-time 10 --max-filesize 1024 \
  --dump-header - --output /dev/null --range 0-9 \
  --write-out '\nDownloaded bytes: %{size_download}\n' \
  https://repository.example/fixtures/repository.example-1.0.0.zip
```

Expect HTTP 206, `Content-Range: bytes 0-9/TOTAL` (with a numeric total
matching the reviewed ZIP size), and ten downloaded bytes. The probe limits
transfer time and size if the server ignores the range. A HEAD response advertising
`Accept-Ranges` is not evidence that the GET returned the requested bytes.
Check the complete descriptor and package SHA-256 separately.

A 200 response or a mismatched partial response does not qualify the origin.
Correct the server before opening the ZIP in Kodi. If Kodi has already
exited, use [Recover working profile](../MANAGED-V2-FRESH-INSTALL.md#recover-a-working-profile-after-an-abnormal-exit).
This is an origin check, not a native recovery test. See [issue #566](https://github.com/kcook98765/kodi-lab/issues/566)
for the controlled comparison and remaining native qualification.

This is native Kodi installation from your reviewed source. Lab also offers
a [broker-owned private feed](../MANAGED-V2-FRESH-INSTALL.md#approve-dependencies-for-native-installs)
and a separate [disposable public repository test](../MANAGED-PUBLIC-REPOSITORY.md).

## Try a small change

The [Toolkit sample program](https://github.com/kcook98765/kodi-agent-toolkit/tree/02fe628e9eda01a04892ad1f78a5efb7ec1ae334/fixtures/valid/script.toolkit.sample)
is a minimal add-on you can put in your own test repository. Package the entire
add-on root with its license. Launch it in Kodi and look for
`Toolkit sample ready` at INFO in the [Kodi log](../KODI-LOGS.md#read-logs-without-an-mcp-client). If INFO is
filtered, configure Kodi logging for the test. Change the message in your
editor, publish a new test version and check that the new message appears
after the update.

## Optional client-assisted development

An MCP client is a separate app that can ask Lab to use permitted tools over
the Model Context Protocol. Choose the client and, if it uses AI, configure
its model independently. Decide which test package and runtime the client
can use and what you want it to verify.

1. In **Agents**, create a client, give it **Trusted Managed Lab** for the
   intended test environment and issue a private bearer token. Configure the
   token in the client using the configured MCP listener. The default local
   URL is `http://127.0.0.1:18100/mcp`.
2. Release a conflicting managed owner before the client takes ownership.
   Approve the exact ZIP and its digest for installation through the private
   managed feed, review missing dependency ZIPs, and give explicit consent
   for any service activation.
3. Give the client a task such as installing the sample and checking for its
   log message. You can watch with **View** and briefly **Take Control** if
   needed. If you authorize a direct source edit and deployment, the client
   needs a private workspace bound to the installed add-on. Kodi must be
   stopped for deployment. Review any additional file approval before
   restarting to verify the change.
4. Ask the client to **Stop** Kodi and release ownership when the task is
   complete. Use the recovery procedure below if the exit is unconfirmed.

[Client setup and roles](../DEVELOPMENT-SETUP.md#when-someone-needs-to-act) ·
[Advanced MCP walkthrough](../MANAGED-MCP-WALKTHROUGH.md) ·
[Tool and permission reference](../MCP-TOOLS-AND-PERMISSIONS.md#managed-kodi)

## Profiles, sample media and review

Each Kodi version keeps one working profile. Stop the active runtime before
switching versions. Save or load snapshots while stopped. Save the checkpoint
before installing a repository add-on, which the snapshot policy excludes.
Loading one replaces
the working profile and requires the compatible runtime and any sample pack
it references. [Profile storage and recovery](../MANAGED-V2-FRESH-INSTALL.md#state-and-recovery)

To test library views, select an [optional sample library](../MANAGED-SAMPLE-LIBRARIES.md)
on a stopped profile and scan it after Start. The fictional offline library is
useful when you want test results you can share without household media. See
[how captures, recordings and review copies are handled](security-and-privacy.md#recordings-and-exports).

## What if an install, test or snapshot fails?

- If a repository is unreachable, check the address from the managed network.
  Outbound access is off by default. Enable it only for reviewed content as
  needed, then Stop and Start to apply it. See
  [managed repository network rules](../MANAGED-PUBLIC-REPOSITORY.md) for the
  separate disposable-site procedure for public repositories.
- If Kodi refuses an install, read the Kodi dialog and check the intended
  version, ZIP digest, repository and approved dependencies before retrying.
- If Start is refused, verify the runtime is **Ready**, check free space and
  check who owns the runtime. If Kodi exits unexpectedly, keep the diagnostic
  details and [recover the working profile](../MANAGED-V2-FRESH-INSTALL.md#recover-a-working-profile-after-an-abnormal-exit)
  before changing it again.
- If a snapshot cannot load, verify the original runtime and any sample pack
  before replacing a working profile.

## Can I use a Kodi I already have for tests?

You can enroll a separate test device as **External Development Kodi**.
It keeps its own lifecycle. Verify Bridge capability, target and source
grants, workspace binding and package provenance before deploying to it.
[External development setup](../EXTERNAL-DEVELOPMENT-UI.md) ·
[Paired development and MCP administration](../LINUX-V1-INSTALL.md#paired-development-target-and-narrow-mcp-administration)

Use [Production Integration](production-integration.md) for everyday Kodi.
