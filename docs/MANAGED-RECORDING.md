# Private managed Kodi recordings

An authorized agent with the Trusted Managed Lab role can record the private Kodi display. The Linux application bundle includes FFmpeg. The broker starts a short-lived
encoder from its exact packaged image for each recording. That worker has a
private network namespace, an explicit resource budget and one writable output
file. Recording uses the selected native Xvfb display in managed Kodi and leaves the runtime image and profile pin unchanged. It produces a silent H.264 MP4. An issuing MCP credential is sufficient for recording.

Toolkit can compose compatible local media independently and can preserve
receipt provenance for verified Lab exports. See the
[Toolkit recording guide](https://github.com/kcook98765/kodi-agent-toolkit/blob/main/docs/recording.md).

See [Using Kodi Lab Without AI](guide/using-kodi-lab-without-ai.md#4-test-a-populated-library-and-record-a-demonstration)
for a demonstration recorded directly in Web.

## Record and retrieve

Discover the tools with the authorized MCP credential. Prepare and start the intended managed generation before recording. The recording API uses the same managed profile read authority as `managed_gui`.

| MCP tool | Arguments | Result |
| --- | --- | --- |
| `managed_recording_start` | Optional `generation`, `preset` (`"development"`, `"demonstration"` or `"hd-demonstration"`), `seconds` (1–1800 for standard or 1–600 for HD, as a decimal string) | A recording ID, exact runtime incarnation digest and state. The default is Development, with a five-minute limit. |
| `managed_recording_status` | Optional `recording` | Starting, recording, finalizing, ready or failed. Recording status includes a UTC `started_at` anchor for the first captured frame. |
| `managed_recording_stop` | `recording` | Requests finalization. Poll status for the final duration, size, stop reason and SHA-256. |
| `managed_recording_delete` | `recording` | Retires a finalized server copy. Verify the private download first if you want to keep it. |

Use the issuing credential for all operations, including retrieval. The Toolkit `video download` command streams the bytes into a private local MP4 and verifies the checksum and stream metadata. Clients implementing their own transfer can send an authenticated empty POST to the same `/mcp` endpoint with `Content-Type: application/vnd.kodi-lab.recording` and `X-Kodi-Lab-Recording: RECORDING_ID`. A successful response is a private `video/mp4` attachment with a fixed content length. The MCP tool result carries metadata only.

If a start response is interrupted, query status without an ID to recover the most recent recording from the issuing credential while the broker is still running.

After a successful Toolkit download, keep the original outside the add-on worktree and record its ID and SHA-256 with any composition manifest. Once you have verified the local copy and no longer need the broker copy, call `managed_recording_delete` with the exact ID and the same issuing credential. If a download fails verification, keep the broker copy so you can retry. Export and retirement are separate operations.

## Storage & Maintenance

The administrator can view usage and the capture admission status under **Recording storage**. The capacity is shared by all managed Kodi versions, defaults to eight slots and accepts whole numbers from 1 to 32. The broker persists the setting locally. Each recording has a 64 MiB limit and a 30-minute standard or 10-minute HD limit, so the default permits up to 512 MiB of retained video payload and the largest setting permits up to 2 GiB. Starting a recording requires space for its maximum file above the existing 2 GiB free-space reserve. One active capture reserves a slot. Lowering capacity preserves existing recordings and lets an active capture finish. New captures can start when usage falls below the limit.

Each retained row shows the exact recording ID, managed generation when known, age since finalization, size and state. Project names are omitted when the broker cannot verify attribution. Select one or more finalized recordings, review the estimated space and confirm deletion. The broker rejects changed or expired selections and protects active captures and transfers. A committed deletion resumes after a broker restart. Confirmation pages expire after five minutes and require a fresh review after restarting the broker.

Broker copies expire after 24 hours. A transfer already in progress can finish and the broker can then reclaim the expired copy. A broker restart retires interrupted capture state and preserves other committed recordings until their ordinary expiry or explicit deletion. The Web administrator can inspect storage metadata and retire broker copies. Viewing and downloading video still require the exact issuing MCP credential and its current permissions. Private exports, screenshots, composed videos and LAN gallery copies are independent files with their own lifecycle.

## Authority, lifecycle and troubleshooting

Recording reads display pixels independently of the agent lease and human input. Agent input still uses ordinary managed acquisition and navigation. A passive Web viewer may be open during capture. A credential expiry, revocation, client disablement or Trusted Managed Lab role loss ends capture after a short lease. Export also checks current authority and the exact issuing credential.

Stop capture before any private settings, authentication prompt or other sensitive screen. The Kodi display is recorded as shown. Review the entire artifact before sharing it. Toolkit commentary and composition take place locally.

A Kodi Stop, restart or profile replacement ends the segment. Inspect terminal status and verify any partial duration. Begin another segment after checking the new managed instance, and keep its ID, incarnation and UTC start separately. A stop requested too early, an unavailable display, a full recorder or encoder failure can leave no playable artifact. Wait for finalization and check the reported error before retrying.

Linux runtime qualification is recorded with the application release. Windows/WSL2 remains a separate qualification lane.

Development records the native 640×360 display at 2 FPS. Demonstration uses
the same display at 5 FPS when smoother movement matters. Existing clients
may still send `fps` as `"2"` or `"5"`. Send at most one of `preset` and
`fps`. Both presets share the same duration, storage and authority limits.

In the Managed Kodi viewer, an authenticated administrator can choose a
quality and start or stop a recording independently of input ownership.
The Web recording belongs to the issuing login session. A separate login,
including a login using the same administrator password, cannot retrieve it.
Download and verify a finalized recording while that login is valid.
Logout or expiration ends the capture authority. An administrator can still
inspect recording inventory and retire artifacts through Storage & Maintenance.

## Optional native HD display

Stop the intended managed Kodi runtime before changing its display. In Managed
Kodi, choose **HD · 1280×720** before selecting **Start**. An authorized MCP
client can use `managed_start` with `display="1280x720"` for the selected
generation. Another running incarnation stays in place. If your target image
does not have a reviewed HD contract, use its standard display.

Start recording with `preset="hd-demonstration"` for 5 FPS. An active native
HD display is required. Web recording picks the HD quality from the current
incarnation. HD limits each segment to 600 seconds and keeps the 64 MiB
per-file cap, recording-slot quota, retention time and disk reserve.
The sampler uses its monotonic clock to assign frames to 200 ms slots.
The encoder repeats the last available image across missed slots, including
a missed tail. The first available image covers any initial gap. Receipts
report actual source frames and repetitions separately. A manual Stop is
rounded up to the next frame boundary. An incomplete or truncated HD stream
fails finalization instead of producing a deceptively short ready file.

Stop Kodi and select **Standard · 640×360** to return to Development or
Demonstration. The selection applies to that Start. Snapshots preserve their
original reviewed image pins and Kodi profile state. Start the restored
profile with the desired display after verifying that the runtime supports it.
The older Matrix recovery images, Piers and unreviewed images retain their
standard display workflow.

The initial Linux HD roster uses the reviewed Matrix 19.5 r5, Nexus 20.5
r4 and Ubuntu Omega 21.3 r6 recipes. A matching Kodi generation label alone
does not establish compatibility. Piers RC2, the alternate Flathub Omega
pilot and old pinned recipes use standard resolution. Supported HD runs at
5 FPS. HD capture at 10 FPS and native 1080p remain deferred.

## Instructional walkthroughs

Use an assigned isolated working profile with the reviewed generation, skin
and sample library the procedure needs. Kodi Lab prepares and runs that
profile. Kodi Agent Toolkit supplies the **Kodi Walkthrough** OpenCode role,
the portable skill, checked GUI replay and caption processing. Select the
role and describe the intended Kodi version, audience and result.
[Toolkit setup and examples](https://github.com/kcook98765/kodi-agent-toolkit/blob/main/docs/walkthrough.md)

A named snapshot can restore a rehearsal baseline when it is visible to the
credential, compatible with the runtime, and the assigned working profile
is stopped. Restore replaces that working profile. Use a slot reserved for
the walkthrough and preserve the original snapshot. Sample library choice
and network access follow the existing Lab administrator workflow.
[Managed sample libraries](MANAGED-SAMPLE-LIBRARIES.md)

The approved public repository test profile has stricter lifecycle and capture
rules. Use its receipts to verify public package provenance, then install the
verified package using the native private repository in a recordable working
profile. Confirm that the current recorder supports the requested display and
cadence. Report the original capture geometry separately from any derived
canvas size. Use the first-frame `started_at` and the finalized receipt for
any instructional caption timeline. [Public repository test](MANAGED-PUBLIC-REPOSITORY.md)


### Instructional pacing and assigned sites

Toolkit can hold verified focus before activation and use the same
first-frame clock for the caption cue and the later action. Its standard
walkthrough preset provides a 1.75-second focus pause, checked keyboard
entry and confirmation pauses, and longer result holds. These timings
belong to the walkthrough plan. Kodi Lab continues to capture the
native display independently at its selected recording cadence.

For an unattended run, assign an isolated Lab slot and give the
walkthrough credential access to the exact reviewed named baseline.
Toolkit can select among those assignments and rehearse, restore,
capture and release. Use an administrator-prepared runtime, pack and
approved add-on catalog. Keep the walkthrough connection separate from
production managed profiles.

### Walkthrough capacity probes

An assigned walkthrough site needs a live capacity probe before Toolkit
prepares Kodi. Use the existing recording inventory in **Storage &
Maintenance** as the source for available slots and admission status. Keep
the probe in an operator-controlled process and return only the aggregate
`available` count and `blocked` reason to Toolkit.

On a Docker installation, an operator can bind a fixed helper to the exact
isolated site's Web container. Run this code under the Web service identity
using its existing managed broker mount. Bind the engine and container in the
helper's configuration and keep the helper behind the assigned launcher.

```python
import json
import os
from pathlib import Path

from kodi_lab.managed.broker import BrokerClient

socket = Path(os.environ["KODI_LAB_RUNTIME_ROOT"]) / "managed/control.sock"
inventory = BrokerClient(socket).request("admin", "storage_recordings", {})["result"]
print(json.dumps({key: inventory[key] for key in ("available", "blocked")}))
```

The existing recorder enforces admission again when capture starts.
Site operators review retained recordings and recording limits in Web.

**Recording storage** also sets broker-copy expiration in hours and whether
new captures can retire the oldest eligible recordings when capacity is full.
The defaults remain 24 hours and cleanup at capacity off. Enter 0 to keep
copies until manual deletion or explicitly enabled cleanup at capacity.
Saving applies to existing eligible recordings. Capture admission rechecks
available space and protects active captures and transfers.

When the host archive automatically exports Web recordings, finalization
reserves the source for that export attempt. The issuing session can
transfer it while the broker keeps it out of cleanup. A lost attempt
releases its reservation after 90 seconds.
