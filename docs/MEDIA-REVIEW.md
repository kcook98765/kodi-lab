# Media Review

Open **Media Review** from either Kodi Lab home view to review selected files
submitted by an authorized MCP client. The client can also give you a direct
review link. Submission uses the MCP listener. The Web page handles copies
already submitted. Sign in with the Lab administrator password to open
it. The page shows the latest submissions first. Filter to screenshots or
videos, open an image at full resolution, play a video, or download the exact
submitted file. The displayed date is when the copy was submitted. Lab
validates the file format and records its SHA-256. A local file does not
establish a capture time, Kodi runtime, session or project identity.

## Hand off selected evidence

An MCP client with a current **Trusted Managed Lab** credential can submit one
selected local PNG screenshot or silent H.264 MP4 at a time through the
authorized MCP listener. Use the Toolkit's
[Media Review command](https://github.com/kcook98765/kodi-agent-toolkit/blob/main/docs/media.md#submit-selected-evidence-to-kodi-lab)
with the credential's private token file. The agent can save a native
screenshot, export a native recording with its issuing credential, or prepare
a local derivative before choosing what to submit. Review the content for
credentials and private information before handing it off. Copy the returned
review link into the task report.

Submission creates an explicit copy for this Lab's Web administrator audience.
The submitting agent's bearer credential has no access to the owner listing
or review downloads. Existing recording retrieval still requires the original
issuer or originating Web session. The server never accepts a local path,
recording ID or workspace reference as a submission source.
[Managed recording and private export](MANAGED-RECORDING.md)

## Limits and removal

Review storage retains up to 32 copies and 256 MiB of media. In-progress
transfers use separately bounded temporary space and time. PNGs are limited
to 8 MiB and 4096 × 2160. MP4s are limited to 64 MiB, 30 minutes and
1920 × 1080. Use an ordinary non-fragmented silent H.264 MP4. Kodi Lab checks
available filesystem space before writing a copy. If space or the review quota
is exhausted, submission is refused and the local file remains available.
**Storage & Maintenance** shows current review usage and limits.

Use **Review deletion** for one copy or select copies on a page and choose
**Review selected for deletion**. Review the exact selection before confirming.
Deletion removes the owner-review copy and its link. It leaves the local file
and any original broker-retained recording in place. Review copies have no
automatic expiration. For a retry of an accepted submission, the same
credential and exact bytes return the existing link while the copy exists.

## Storage and recovery

The Linux Web service keeps review files and their provenance together in its
private database data directory. The supported whole-application backup
captures them while Web is stopped. Before restoring a pre-upgrade backup,
take and verify a stopped backup of the current generation if any review
copies were submitted after upgrade. Keep that backup private. Restoring the
earlier generation restores its earlier state. A compatible forward restore
can restore the later state and review links from the later backup. Preserve
both backups for as long as they are needed for recovery. Do not copy loose
internal files between live volumes. [Managed state and recovery](MANAGED-V2-FRESH-INSTALL.md#state-and-recovery)

## Walkthrough companions

Media Review accepts PNG and silent H.264 MP4. Submit the clean or captioned
copy selected for owner review. Keep the checksummed original and deliver SRT,
WebVTT, chapter timestamps, written instructions and the manifest through the
authorized private project workspace. The review link plays the submitted
pixels. Captions rendered into the video appear directly in that player.

An isolated walkthrough can export using its recording issuer and submit
the checked variants through the Toolkit to an operator-assigned
owner-facing Media Review site. The receiving site verifies the submitted
bytes and enforces its own quota. The Toolkit's private companion receipt
links the submitted checksums to the original recording receipt. The
submission process uses its own credential, while the viewer uses normal
Web authentication. [Toolkit walkthrough guide](https://github.com/kcook98765/kodi-agent-toolkit/blob/main/docs/walkthrough.md)

An administrator can set expiry in hours (0 disables expiry) and choose
whether admission can retire the oldest eligible copies at capacity. Both
settings default to off. Use **Protect this review copy** before relying on
a link that must remain available. Protected copies require an administrator
to remove protection before deletion. Playback, downloads and other active
transfers protect the copy while the server is serving it. Admission can
still refuse an upload when staging would consume the disk reserve.
