# Using Kodi Lab Without AI

Use Kodi Lab to try a skin before installing it on your everyday Kodi,
reproduce an add-on problem in a known environment, or check the status of
a Kodi device you already run. You can keep a test profile between sessions
or save a checkpoint before making changes. Start with [Getting Started](getting-started.md)
on a host you control.

Ordinary manual use needs a Web administrator login. You can leave out the
AI model and provider, AI key or subscription, OpenCode or any other coding
agent, MCP client registration, Kodi Agent Toolkit, and all Credential Vault
entries. Personal OMDb, TMDb and other service keys are needed only for
features that require them. See [Security and Privacy](security-and-privacy.md#the-credential-vault-is-optional).

## Choose how to work

1. **Manual.** Use Lab Web to manage the test runtime and open its screen.
   Use Kodi's own menus for installation and testing. An editor, ZIP utility
   and ordinary terminal commands are enough to build and iterate a test add-on.
2. **Scripted without AI.** Script local packaging and checks, use the host
   installation helper, or use a standalone tool such as Kodi Agent Toolkit.
   A non-AI program can also use an authorized Model Context Protocol (MCP)
   client when it needs Lab tools. The same credentials, scopes, target grants
   and approvals apply to scripted and agent clients.
3. **AI-assisted.** Connect an [optional coding agent](development-only.md#optional-client-assisted-development)
   with scoped access for tasks such as testing a package, inspecting Kodi or
   iterating on source. Configure any model or provider in the client.
   [What can leave your environment](security-and-privacy.md#optional-external-ai-providers)

[![Manual workflow from preparing managed Kodi through native installation, testing, updating and keeping the profile.](../images/kodi-lab-visuals/architecture/v08-manual-development.webp)](../images/kodi-lab-visuals/architecture/v08-manual-development.svg)

AI-free use can still need Internet access for installation, reviewed runtime
downloads, online repositories or metadata. After setup, the offline sample
library supports tests without provider access or personal media. Typical
managed Kodi outbound network access starts off and is a site-wide setting
applied at the next Start. Use a trusted network and enable access only as
needed. The private managed package feed remains a separate approved path.
[Managed network rules](../MANAGED-V2-FRESH-INSTALL.md#managed-kodi-network-access)

## Which interface does what?

Every row has an AI-free path. In this table, **native Kodi** means Kodi's own
menus, whether seen through the managed Web viewer or on a separate device.
The optional client column describes operations available to a suitably
authorized MCP client. A dash means that interface has no operator step in
the workflow. [MCP tools and permissions](../MCP-TOOLS-AND-PERMISSIONS.md)

| Task | Lab Web | Native Kodi | Local tools and host CLI | Optional MCP client |
| --- | --- | --- | --- | --- |
| [Install and configure Lab](getting-started.md) | Sign in and configure the site after bootstrap | — | Reviewed source installer, service status and network configuration | — |
| [Acquire and run a managed version](development-only.md#work-manually-in-web-and-kodi) | **Kodi Runtimes** reviews and starts acquisition. **Managed Kodi** selects a version, prepares its profile, starts, stops and releases managed ownership | Use the running version | Host installer and broker diagnostics | Inspect readiness, acquire managed ownership, prepare, start and stop an approved runtime |
| Watch or interact | **View** for passive viewing. **Take Control** and **Release Control** for temporary keyboard and pointer access. The viewer has no audio | Navigate menus, test dialogs and settings, or play test clips | — | Supported managed inspection and navigation tools |
| [Keep or restore a profile](../MANAGED-V2-FRESH-INSTALL.md#state-and-recovery) | **Stop** retains the working profile. **Save snapshot** and **Load snapshot** operate while stopped | Kodi writes settings, add-ons and library state during use | Back up the managed volume and matching image for site recovery | Save and load authorized snapshots under the client's own scope |
| [Install, update and test a skin or add-on](development-only.md#work-manually-in-web-and-kodi) | Open the viewer and operate Kodi there | Install and update from a reviewed test repository. Select the skin in interface settings or launch the add-on | Edit, package and serve reviewed ZIPs. A host operator can approve exact dependency packages | Approved native install, launch and testing. Direct source deployment requires a bound workspace and clean Stop |
| [Try different versions](status.md#reviewed-managed-kodi-versions) | Pick a reviewed version, stop the active runtime, and start the chosen one. Each has its own profile | Repeat the test using compatible packages | Keep the test inputs and record the recipe, package and results | Target the approved generation. Preview and ownership checks still apply |
| [Use sample media](../MANAGED-SAMPLE-LIBRARIES.md) | Choose a library with **Set up library** on a prepared, stopped profile. **Check library** checks setup after scanning. Extra sizes are under **Storage & Maintenance** | Set content, choose the scraper or local information, scan and test playback | Optional generation or verified pack import | Navigate Kodi for setup and inspect or test the resulting library |
| [Diagnose a problem](#2-reproduce-a-problem-and-restore-a-checkpoint) | Review runtime readiness, operation status and any recovery prompt. Capture a visible problem where supported | Enable Kodi debug logging if needed and reproduce the problem | Read Kodi logs on the host or device. Use the installer to inspect Lab service logs | Managed log tools, or supported log inspection on an explicitly granted external target |
| [Capture a screenshot or demonstration](#4-test-a-populated-library-and-record-a-demonstration) | **Recent results → Capture current screenshot → Save screenshot** in Essential view where supported. **Managed Kodi → Recording** records the managed display | Perform the interaction being captured. On a device you own, use Kodi's supported local screenshot path | Review the PNG or silent MP4 after download, and optionally edit, caption or compose locally | Supported native capture and managed recording for the authorized target |
| [Retrieve and manage media](security-and-privacy.md#recordings-and-exports) | Download your recording from its original login. **Media Review** plays and downloads submitted copies. **Storage & Maintenance** shows usage and controls retention and retirement. Export eligible recordings or review copies when a host archive is configured | — | Play files locally, copy approved exports, manage the optional Ubuntu archive, or use Toolkit media tools | Retrieve originals with the issuing credential. Submit an explicitly selected local file to Media Review with an authorized credential |
| [Connect and inspect an everyday device](production-integration.md) | Register, check native identity, enable read-only, optionally pair Narrow Bridge, and view recorded verification and permissions | Enable and protect HTTP control. Install and configure the reviewed Bridge only if needed | Verify package provenance and network reachability | Target-scoped live observations where supported, including installed add-ons, UI or logs as permitted |
| [Control an everyday device](production-integration.md#inspection-and-operation-permissions) | Set screenshot and navigation preferences, suspend controls and approve or deny exact one-shot playback or volume requests | Use the usual remote or local Kodi interface | — | Request an allowed screenshot or bounded navigation. For playback or volume, request approval and then execute the exact approved action |
| [Combine managed and everyday Kodi](combined-use.md) | Operate the managed runtime and separately check the external connection | Each Kodi has its own menus, settings and installed packages | Manage each host or device independently | Separate grants and credentials for the managed and production paths |
| [Register an external test device](../EXTERNAL-DEVELOPMENT-UI.md) | **External Development Kodi → Connect**. Verify recorded connection and Bridge capabilities and manage grants. Connection verification establishes reachability and identity | Manage lifecycle and native package installation on the device | Build a package locally and verify its provenance | Lab-mediated deployment requires reviewed Bridge capabilities, target and source grants, a bound workspace and provenance checks |
| [Maintain and recover the site](getting-started.md#maintenance-and-recovery) | Review health, storage, recording and snapshot quotas; manage optional client access in **Agents** | Keep external device backups and recovery under local control | Service start, stop and logs, compatible upgrades, private backup and restore | Inspect or recover authorized targets through the supported tools. Site backups and host administration belong to the operator |
| [Use optional Toolkit tools](architecture.md#kodi-lab-and-kodi-agent-toolkit) | — | Use the package or media you prepared | Standalone source checks, packaging guidance and local media editing, with optional transport commands | Needed only for operations that call Lab, such as approved Media Review submission |
| [Use an optional service credential](security-and-privacy.md#the-credential-vault-is-optional) | Optional protected Vault entry and approval for exact supported managed add-on settings | Set a service key manually in the add-on when needed | Keep private backups and rotate keys with the provider | Apply an explicitly approved alias without receiving its value through the credential tools |

**Web approval and execution are separate.** For example, enabling external
screenshots or navigation sets policy. An authorized client requests and
performs the supported action. Web's approval queue authorizes a specific
client request for playback or volume. Media Review's Web controls handle
copies already submitted through MCP. Direct workspace deployment, including
deployment to an external test device, also requires an authorized client.
Native package installation remains available through Kodi's own menus.

Use Ubuntu 24.04 amd64 as the reference host. Windows/WSL2 coverage is limited
to the [tested setup and runtime paths](status.md#tested-hosts). Start with
Omega 21.3. Nexus 20.5 and legacy Matrix 19.5 have reviewed Linux recipes.
Only one managed runtime runs per site at a time. Piers 22.0 RC2 is a
development preview that requires approval of the specific recipe. Its
native still capture may return blank, and it uses standard recording only.
HD recording requires a reviewed HD recipe on Matrix, Nexus or Omega.
A stopped snapshot belongs to its compatible runtime image and exact sample
pack, if used. Loading it replaces that version's current working profile.
[Reviewed versions and limits](status.md#reviewed-managed-kodi-versions) ·
[Recording formats and recipe requirements](../MANAGED-RECORDING.md#optional-native-hd-display)

## 1. Try a skin or add-on away from everyday Kodi

1. Sign in to Web. In **Advanced → Kodi Runtimes**, select **Omega 21.3 → Show version
   and next step**. In the Omega card choose **Install**. Review the recipe,
   select **I reviewed this runtime and action**, choose **Approve this setup
   action**, and wait for **Ready**.
2. In **Managed Kodi**, select Omega and choose **Prepare profile**. If you
   need to add a repository, save a clean checkpoint while stopped and
   [configure network access if needed](development-only.md#work-manually-in-web-and-kodi).
   Choose **Start**, wait for Kodi to be ready, open **View** and choose
   **Take Control**. Use an add-on or skin from a reviewed, reachable test
   repository. Review version compatibility, dependencies and any service
   code that starts automatically.
3. For a descriptor selected from an HTTP or HTTPS file source, verify
   [ranged GET and the ZIP checksums](development-only.md#check-a-remote-repository-zip)
   before choosing **Install from zip file**. Follow the
   [manual repository steps](development-only.md#work-manually-in-web-and-kodi)
   for network access and returning the profile to isolation.
4. In Kodi, choose **Add-ons → package icon → Install from repository**.
   Choose the repository and package. For a skin, use **Settings → Interface →
   Skin** to select it if Kodi has not offered to switch. For an add-on, open
   it from its Kodi category and try a test action.
5. To test an update, choose **Options → Check for updates** and select the
   intended repository and version under **Versions**.
6. Choose **Release Control**, close **View**, then choose **Stop** in Web.
   Your test settings stay with that working profile for the next Start.
   If you enabled outbound access, follow the
   [manual cleanup steps](development-only.md#work-manually-in-web-and-kodi).
   If a separate everyday device is connected, it continues to run independently.

Keep household sources out of the test profile unless the test requires them.

## 2. Reproduce a problem and restore a checkpoint

1. With the intended working profile stopped, open **Managed Kodi →
   Snapshots**, enter a **New snapshot name** such as `before-repro` and
   choose **Save snapshot** before installing a repository add-on. Start the
   same runtime.
2. Use **View → Take Control** to reproduce the problem. If more logging is
   needed, enable it in native Kodi under **Settings → System → Logging → Enable
   debug logging** and reproduce again. Note the Kodi version, steps and
   local time. If supported, capture the visible result from **Recent results**
   in Essential view or use **Start recording → Stop recording → Download
   recording** on the managed page.
3. Stop in Web. Before restarting or replacing the profile, read the
   current Kodi log in private host storage. Kodi rotates it to `kodi.old.log`
   on restart. Use the [diagnostic reference](../KODI-LOGS.md#read-logs-without-an-mcp-client)
   to distinguish the native Kodi log from Lab service logs. Review any
   excerpts, stills or clips before sharing.
4. Select `before-repro` under **Saved snapshot** and choose **Load snapshot**.
   Verify the runtime and pack still match before replacing the working
   profile. Start again and check that the expected settings returned.

## 3. Iterate an add-on with a conventional editor

1. Use your own editor and working copy. For a minimal example, use the
   [Toolkit sample program](https://github.com/kcook98765/kodi-agent-toolkit/tree/02fe628e9eda01a04892ad1f78a5efb7ec1ae334/fixtures/valid/script.toolkit.sample).
   Make a ZIP with the complete add-on root and its license, and put it in
   a reviewed test repository that managed Kodi can reach.
2. Install the first build using **Install from repository** in Kodi. Run it
   from its category and check the result or log. The sample logs
   `Toolkit sample ready` at INFO. Turn on debug logging if the configured
   log level filters out INFO.
3. Change the message in your editor, increment the version in `addon.xml`,
   rebuild the ZIP and refresh your repository's index and checksum.
   In Kodi choose **Options → Check for updates**, then open the add-on's
   information page and select the exact repository and version under
   **Versions**. Launch again and check for the changed message.
4. Stop to keep the working profile. To compare another Kodi version,
   start that version's own profile with a compatible package and repeat.

## 4. Test a populated library and record a demonstration

1. In a prepared, stopped Omega profile, go to **Managed Kodi → Sample
   library**, choose **Offline test library** under **Working profile library**
   and select **Set up library**. This uses fictional titles and generated
   playback clips. It requires neither an Internet scrape nor personal media.
2. **Start → View → Take Control**. In Kodi under **Videos → Files**, choose
   **Set content** for each Kodi Lab source. For Movies choose separate movie
   folders. For TV choose TV shows. Choose **Local information only** for both,
   scan them and then use **Check library** in Web.
3. Select your reviewed test skin and browse Movies and TV shows. Check
   navigation, detail screens and playback. On the managed Web page set
   **Recording quality** to **Demonstration**, choose **Start recording**,
   perform a short sequence, then choose **Stop recording**. Wait for
   **Download recording** and verify the silent MP4 in the same login session.
   For a tutorial, you can add captions or narration locally after downloading.
4. Stop Kodi and save a snapshot if you want a populated checkpoint. For
   provider-supplied art, use **Realistic Small** on a clean stopped profile
   and follow **Finish setup in Kodi**. That scan needs authorized network
   access and a supported native scraper. Stock scraping needs no personal
   metadata key. Check the [sample library guide](../MANAGED-SAMPLE-LIBRARIES.md)
   for size options, preview limitations and artwork rights before sharing.

## 5. Check an everyday Kodi device without installing a managed runtime

1. Use a device you administer on a trusted network. In native Kodi open
   **Settings → Services → Control**, enable **Allow remote control via HTTP**
   and set authentication where supported. Ensure the Lab host can reach the
   device on a permitted private address and port.
2. For basic native registration without Bridge, open **External Production
   Kodi → Advanced External Production Kodi registration** in Web. Enter a
   recognizable **Name**, the actual **Protocol**, **IP literal**, **Port** and
   authentication. Keep **target_inspect** selected and leave additional
   capabilities off. Choose **Create disabled, unverified production target**.
3. On that record choose **Check Kodi connection** while disabled. Compare
   the observed identity to your device. Under **Advanced options**, use
   **Confirm native identity**, **Confirm production designation** and
   **Enable read-only** when offered. Reopen **Advanced options** if it
   closes after a step. Open **Connection details** for the recorded Kodi
   version and verification time. In its **Advanced options**, check that
   **Administration** is enabled and **Native verification** is verified.
   Without a paired Bridge, the overview may still show **Needs attention**
   or **Inspection access required**. Refreshing shows saved checks.
   **Check Kodi connection** probes the disabled registration explicitly.
4. For additional supported observations, follow
   [Production Integration](production-integration.md#connect-in-web-without-a-managed-runtime)
   to install and pair the reviewed Narrow Bridge. Keep remote controls
   suspended and leave screenshots and navigation off if you only need
   identity and status. Optional client access needs a separate grant for
   that device and the permissions listed in the
   [operation table](production-integration.md#inspection-and-operation-permissions).

[Security and Privacy](security-and-privacy.md) ·
[Troubleshooting and Support](reference.md) ·
[How Kodi Lab Works](architecture.md)
