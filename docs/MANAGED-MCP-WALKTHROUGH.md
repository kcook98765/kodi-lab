# Advanced example: a managed MCP install and source edit

This example gives the tool-level sequence for a scoped client and a
disposable add-on. Set up access using the
[Development Only guide](guide/development-only.md#optional-client-assisted-development)
before following this example.

The administrator creates a client in **Agents**, grants **Trusted Managed
Lab** for this managed environment, and issues a private bearer token. Configure
your MCP client against the configured listener. The default local endpoint
is `http://127.0.0.1:18100/mcp`. Discover tools with that credential. Use the
[client setup and role reference](DEVELOPMENT-SETUP.md#when-someone-needs-to-act).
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

[Agent-assisted poster](images/kodi-lab-visuals/architecture/v09-agent-assisted-development.svg) ·
[Exact tool contracts](MCP-TOOLS-AND-PERMISSIONS.md#managed-kodi) ·
[Toolkit and Lab responsibilities](DEVELOPMENT-SETUP.md#project-responsibilities)
