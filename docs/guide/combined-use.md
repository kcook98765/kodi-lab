# Combined Use

Use one Lab site for native add-on or skin testing and separately authorized
connections to existing Kodi devices. Begin with [shared installation](getting-started.md).
The managed runtime and external devices have separate lifecycle and permissions.

[![Combined Use branches from Lab policy into managed development and an independently authorized production device.](../images/kodi-lab-visuals/architecture/v05-combined-use.webp)](../images/kodi-lab-visuals/architecture/v05-combined-use.svg)

## Set up both paths

1. Create the [managed development environment](development-only.md). Select
   reviewed Omega 21.3, prepare its working profile and exercise a native
   sample. The Lab site runs one managed Kodi at a time. Take a stopped
   snapshot only when you intend to retain a compatible checkpoint.
2. Connect a distinct [External Production Kodi](production-integration.md)
   installation. A descriptive label such as **Living room read-only**
   helps a human distinguish it. Verify actual device and Bridge identity
   independently. The target remains read-only during first inspection.
3. If another Kodi device is for test deployments, enroll it independently
   as [External Development Kodi](../EXTERNAL-DEVELOPMENT-UI.md). Verify
   its capabilities, explicit target and source grants, workspace binding and
   provenance before deployment.
4. If using MCP, grant a development client only the managed capability it
   needs. Give a separate inspection client an exact production target grant
   and current production scope. Confirm the target class and identity before
   any call. Shared display names or network reachability confer no access.

## Check separation with a bounded task

Manually, confirm the expected managed generation in **Managed Kodi** before
opening **View**. Use the external record and its independently verified
identity when inspecting the existing device. Stop the managed runtime and
verify the separately authorized external registration is still available.
A stopped runtime does not stop or reset the external device.

With optional MCP clients, discover capabilities separately and confirm the
intended target identity. Give the managed client a bounded task like this.

> Test the reviewed fixture on managed Omega 21.3. Confirm you hold managed
> ownership and use only this generation. Report native evidence, then Stop
> and release ownership. Leave the external targets untouched.

For an inspection-only client, name the exact registered production target
and request read-only status. In a controlled fixture, confirm that a client
with only managed authority is denied access to the external target and
that a production inspection client cannot mutate the managed profile.
An unexpected grant or mismatched identity is a stop condition. In the
controlled native qualification, the managed client was denied external
status, the production client was denied managed Start and external
navigation was refused while production mutations were suspended. The same
authorized external fixture returned status before and after managed Stop.
[Application evidence and limits](status.md)

## Review and distribute deliberately

Treat native test results, owner review, packaging and distribution as separate
decisions. Keep approved test packages in the private development feed while
iterating. Review exact bytes and evidence before packaging for distribution.
The separate [public add-on distribution repository](https://github.com/kcook98765/kcook-lab-repo)
is independently maintained. Neither a successful managed test nor a production
connection changes an external installation.

## Recover without disrupting the other path

Back up compatible application and managed state through
[shared maintenance and recovery](getting-started.md#maintenance-and-recovery).
A managed profile snapshot does not back up the external Kodi device. Use the
device's own backup and maintenance process. Pause before loading a managed
snapshot or resetting a profile because either can replace working state.
For changed external identity or credentials, follow
[external reconnection and recovery](production-integration.md#maintain-or-disconnect-a-target).
Recheck exact grants after a site restore. Protect or export selected private
media before planned internal cleanup. External archives are operator-owned.

For stronger operational separation, an advanced layout can use an
independently installed test site and a separate site for production
integration, each with its own supported host context, credentials, private
listeners and backup plan. This is a topology option. Cross-site operation and
shared-host network layouts require their own qualification.

[System architecture](../images/kodi-lab-visuals/architecture/v06-system-architecture.svg) ·
[Trust boundaries](../images/kodi-lab-visuals/architecture/v10-authorization-and-trust.svg) ·
[Common troubleshooting](reference.md#troubleshooting-and-reporting)
