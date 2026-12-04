<a id="reference-privacy-and-support"></a>

# Troubleshooting and Support

Start with the symptoms you see. Keep your installation receipt and any
sanitized diagnostic details so you can identify the affected build.

## Troubleshooting and reporting

| Symptom | What to check |
| --- | --- |
| The installer fails or you can't sign in | Keep the destination and the last completed stage in the receipt. Check the saved Docker engine and service health using the [installer recovery procedure](../HOST-INSTALLER.md#failure-and-recovery). |
| Managed Kodi won't start | Check that the runtime is **Ready**, that you have space and that the intended user or client holds managed ownership. If Kodi closed unexpectedly, keep the exit details and [recover the working profile](../MANAGED-V2-FRESH-INSTALL.md#recover-a-working-profile-after-an-abnormal-exit) before changing it again. |
| You can see Kodi but can't use the keyboard or pointer | In **View**, check if you're in **View only**. Use **Take Control** if you have access, then **Release Control** when you're done. Start and Stop use separate managed ownership. |
| Kodi won't install a package or load a snapshot | Check the Kodi dialog, package and dependency approval, or the original runtime and sample pack. See [managed development troubleshooting](development-only.md#what-if-an-install-test-or-snapshot-fails). |
| Lab can't connect to a Kodi device, or an operation is refused | Verify the address and native identity, then check Bridge trust, permissions, and whether controls are suspended. See [device recovery](production-integration.md#maintain-or-disconnect-a-target). |

When filing an issue, include the source commit or bundle identity, host
platform, Kodi version, managed or external target type, and Bridge version
if relevant. Give reproduction steps and say what you expected and what
happened. Share only relevant sanitized [Kodi logs](../KODI-LOGS.md) or screen
captures. Remove addresses, tokens, pairing codes, local paths and private
media names.

[Community discussion](https://forum.kodi.tv/showthread.php?tid=388999) ·
[File an issue](https://github.com/kcook98765/kodi-lab/issues) ·
[Report a vulnerability privately](../../SECURITY.md)

<a id="privacy-and-security"></a>

## Related resources

[Security and Privacy](security-and-privacy.md) covers network exposure,
credential handling, recordings and exports.
[Technical and Contributor Resources](technical-resources.md) includes
administrator procedures, MCP tool contracts and development references.
