# MCP tools and permissions

For generation-scoped managed calls, `generation=matrix` selects the single
managed Matrix slot. New Matrix profiles use the reviewed Kodi 19.5 Team Kodi
Jammy runtime on Linux amd64. `managed_status` gives the authenticated native
version when running and the pinned Matrix profile version when available.
Snapshot Load requires the original runtime image. Windows/WSL 2 acceptance
for Matrix 19.5 is pending.

Connect through the configured MCP endpoint with a current bearer token. Call
`tools/list` with that token to discover the operations the agent may use.
Managed operations use a shared managed environment. External target operations
use exact target UUIDs and independent per-target grants.

For approved managed add-on API keys, use `managed_credential_list` and
`managed_credential_apply` with an exact owner-approved alias and destination.
See [Credential Vault](CREDENTIAL-VAULT.md).

## Managed Kodi

An administrator enables **Trusted Managed Lab** for the agent. The agent uses
`managed_acquire` before mutating the environment and `managed_release` when
finished. An administrator acquires reviewed runtime files in **Kodi Runtimes**.
The agent then calls `managed_prepare` for an acquired generation on first
use, `managed_start` when it needs native Kodi, and `managed_stop` before
stopped-profile work or closeout. Web preparation and startup are available
for manual use. A conflicting human or agent owner blocks mutation. Before saving,
loading or resetting a profile, stop Kodi through the managed lifecycle.

Check `managed_status` for the available generations. Runtime-scoped tools
accept `generation` (`matrix`, `nexus`, `omega`, or `piers`) and default
to `omega`. Stop the current runtime before starting another. The working
profiles are independent. Ownership and the private workspace namespace span
versions. Load snapshots only into their original reviewed image identity.

Call `managed_snapshot_list` with `include_capacity="true"` to return
`snapshots` and `snapshot_capacity` (`used`, `capacity`, `remaining`) for
the authenticated scope across all versions. The default call returns the
existing array of snapshots. Remaining slots are zero at or above capacity.
Saves report `snapshot_name_exists` for an existing name and
`snapshot_quota_exhausted` for a new name when the scope has no slots.
Administrators configure limits in Storage & Maintenance.

| Task | MCP tools |
| --- | --- |
| Lifecycle and authority | `managed_status`, `managed_prepare`, `managed_start`, `managed_stop`, `managed_reset`, `managed_acquire`, `managed_release` |
| Private profile snapshots | `managed_snapshot_list`, `managed_snapshot_save`, `managed_snapshot_load`, `managed_snapshot_delete` |
| Private workspaces | `managed_workspace_open`, `managed_workspace_tree`, `managed_workspace_read`, `managed_workspace_edit`, `managed_workspace_package`, `managed_workspace_deploy` |
| Native package workflow | `managed_package_import`, `managed_addon_install`, `managed_addon_inventory`, `managed_addon_launch`, `managed_addon_setting` |
| Private video recording | `managed_recording_start`, `managed_recording_status`, `managed_recording_stop`, `managed_recording_delete` |
| Inspection and control | `managed_logs`, `managed_gui`, `managed_screen`, `managed_navigate`, `managed_skin` |

Admit a ZIP with its digest or package a workspace, then submit one install
intent for the add-on ID, version and approved digest. Kodi performs native
installation and dependency resolution. Use the same operation for updates
and same-version replacements. Direct source deployment updates the installed
tree while Kodi is stopped. Follow it with Start and execute the add-on.
An add-on may still need first-run configuration after native installation.
Missing dependency ZIPs need [host catalog approval](MANAGED-V2-FRESH-INSTALL.md#approve-dependencies-for-native-installs).
Service activation needs explicit task consent. Reset and Snapshot Load replace
the working profile and require task authorization. The administrator manages
runtime acquisition, network policy, abnormal-exit recovery and Vault grants.
See the [setup comparison](DEVELOPMENT-SETUP.md#when-someone-needs-to-act).

### Managed package transfer

The Toolkit's `managed-package-import` command sends the exact ZIP as one
authenticated binary POST to the configured MCP URL. It returns the add-on ID,
version and digest for `managed_addon_install` or `managed_workspace_open`.
The server validates SHA-256, manifest, archive paths and expanded content.
The binary upload accepts up to 32 MiB, with a 64 MiB expanded-tree limit,
3,000 archive entries and a 30-second receive deadline. The 64 KiB MCP JSON
limit remains in place. Transfer needs Trusted Managed Lab and is private to
the credential's agent. Upload does not install or deploy.

For a skin or any ZIP too large for an inline MCP request, do not paste Base64
into `managed_package_import`. Read the local file on the authorized
development host and send it through the existing binary path:

```sh
kodi-toolkit managed-package-import ./skin.example.zip \
  --url "$KODI_LAB_MANAGED_URL" --token-file "$KODI_LAB_MANAGED_TOKEN_FILE"
```

Use the operator-approved MCP URL and private credential file. Keep the
credential out of chat and logs. The 64 KiB limit covers the entire JSON
request, so the usable inline ZIP limit is below 48 KiB. If a binary transfer
also exceeds 32 MiB, use the reviewed repository or development workflow
appropriate to that package instead of increasing the shared JSON limit.
Use Web Prepare/Start for lifecycle operations, not as a substitute for agent
ZIP admission. Proceed to the authorized native install only with the digest
from the successful response.

Open a first source package with `managed_workspace_open`. For an intentional
bulk refresh of your existing workspace, upload the complete updated ZIP, then
supply its admitted digest and `replace="true"`. This replaces the private
workspace tree without changing installed Kodi files. Keep unpublished edits
you want to retain. For ordinary text changes retain the digest-guarded
`managed_workspace_edit` and direct deploy workflow.

### Private managed video

Use the [managed recording workflow](MANAGED-RECORDING.md) for bounded silent
Kodi display capture. The issuing Trusted Managed Lab credential controls
and retrieves its own artifacts through the authenticated MCP endpoint.

### Approved disposable external repository testing

The four `managed_public_*` tools are available to trusted managed clients.
They use the existing managed owner and require a separate operator-approved
disposable Linux site with an unprepared Omega profile. An agent selects an
existing exact approval and uses native install and catalog operations. The
host operator owns approval and revocation. During the disposable test, agents
can install exact ZIPs from the reviewed private catalog alongside the selected
external approval. Administrators retain direct native input and deployment.
Ordinary package admission refuses repository add-ons. See the
[supported workflow and network boundary](MANAGED-PUBLIC-REPOSITORY.md).

## External Kodi

| Task | MCP tools |
| --- | --- |
| Discover and inspect granted targets | `target_list`, `target_status`, `addon_list`, `system_info`, `inspect_ui_state` |
| Read diagnostics | `log_read`, `log_scan`, `screenshot_capture` |
| Authorized input | `remote_action` |
| External development | `workspace_validate`, `workspace_deploy_preflight`, `workspace_deploy`, `workspace_execute` |

External registration and Narrow Bridge pairing establish the target's
capabilities. A separate client preset, target preset and exact grant authorize
access. Household production visual and navigation authority are separately
enabled and scoped. External development requires a bound workspace and source
grant, matching validation and eligible external target. Repository mode uses
human approval and exact installed-tree verification. See the [external setup](LINUX-V1-INSTALL.md).

Use the [fresh-install guide](MANAGED-V2-FRESH-INSTALL.md) for configuration,
managed profile recovery and backup boundaries.

### Observe managed Kodi playback

With the same managed authority as window and focus inspection, call
`managed_gui` with the explicit generation and `include_player: "true"`.
The default call still returns window, focus and skin. The optional `player`
object reports `idle`, `playing`, `paused`, `uncertain` or `unavailable`.
Idle means the running Kodi reported no active players in consecutive reads.
A stable active sample can include the player ID and audio, video or picture
type, together with an opaque `incarnation` and a `media_key` when the native
item has a file identity. Compare keys only within the same incarnation.
The reply carries no raw paths, URLs, titles or credentials.

For a known local absolute path, pass its lowercase SHA-256 in
`expected_local_media_sha256` to receive `matches_expected_local_media` if
Kodi reports an ordinary absolute file path. Hash the exact path string Kodi
will open using UTF-8, with no trailing newline. Missing comparison or a
missing key means the native identity is unavailable. Picture players and
items that expose incomplete native properties can report uncertain. Confirm
the intended item before reporting playback success, and confirm idle after
an explicit Stop while Kodi remains running.
