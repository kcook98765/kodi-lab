import RFB from "./vendor/novnc/core/rfb.js";

"use strict";

const panel = document.querySelector("[data-managed-kodi]");
const base = "/api/managed-kodi/" + panel.dataset.managedKodi;
const statusLine = document.querySelector("#managed-status");
const networkAccess = document.querySelector("#managed-network-access");
const networkSave = panel.querySelector("[data-action=managed_network_access]");
const networkStatus = document.querySelector("#managed-network-status");
let networkSettingEdited = false;
const feedback = document.querySelector("#managed-feedback");
const sampleLibrary = document.querySelector("#managed-sample-library");
const sampleChoice = document.querySelector("#managed-sample-choice");
const sampleSetup = document.querySelector("#managed-sample-setup");
const sampleCheck = document.querySelector("#managed-sample-check");
const sampleFeedback = document.querySelector("#managed-sample-feedback");
let sampleIdentity = "";
let samplePack;
let sampleProfile;
let sampleCanSetup = false;
let refreshIssued = 0;
let refreshRendered = 0;
const saved = document.querySelector("#managed-snapshot");
const snapshotCapacity = document.querySelector("#managed-snapshot-capacity");
const viewer = document.querySelector("#managed-viewer");
const viewStatus = document.querySelector("#managed-view-status");
let client = null;
let sequence = 0;
let control = false;
const view = document.querySelector("#managed-view");
const takeControl = document.querySelector("#managed-take-control");
const releaseControl = document.querySelector("#managed-release-control");
const snapshotActions = panel.querySelectorAll('[data-action="snapshot_load"], [data-action="snapshot_delete"]');
const recover = panel.querySelector("[data-action=managed_recover]");
const releaseOwner = panel.querySelector("[data-action=managed_release]");
let busy = false;
let ready = false;
let watching = false;

function disconnect() {
  sequence++;
  if (client !== null) {
    client.viewOnly = true;
    client.disconnect();
    client = null;
  }
  viewer.hidden = true;
  control = false;
}

function updateViewerControls() {
  view.disabled = !ready && !watching;
  view.setAttribute("aria-expanded", String(watching));
  takeControl.disabled = !ready || control;
  releaseControl.disabled = !control;
}

function stopWatching() {
  disconnect();
  watching = false;
  view.textContent = "View";
  updateViewerControls();
}

function connect(interactive = false) {
  disconnect();
  if (!ready || !watching) return;
  const generation = sequence;
  control = interactive;
  const scheme = location.protocol === "https:" ? "wss:" : "ws:";
  const protocols = interactive ? ["novnc", "control." + panel.dataset.csrf] : ["novnc"];
  const url = scheme + "//" + location.host + base + "/view";
  viewer.hidden = false;
  updateViewerControls();
  viewStatus.textContent = "Connecting…";
  client = new RFB(viewer, url, {wsProtocols: protocols, shared: true});
  client.scaleViewport = true;
  client.viewOnly = !interactive;
  client.addEventListener("connect", () => {
    if (sequence === generation) viewStatus.textContent = interactive ? "In control" : "View only";
  });
  client.addEventListener("disconnect", () => {
    if (sequence !== generation) return;
    client = null;
    stopWatching();
    viewStatus.textContent = "Viewer disconnected. Select View to reconnect.";
  });
}

function renderNetwork(profile) {
  if (!Object.hasOwn(profile, "network_access_configured")) return;
  const configured = profile.network_access_configured;
  const effective = profile.network_access_effective;
  if (!networkSettingEdited) networkAccess.checked = configured === true;
  networkAccess.disabled = false;
  networkSave.disabled = false;
  const savedMode = configured === true ? "Allowed" : configured === false ? "Isolated" : "Unavailable";
  const effectiveMode = {
    outbound: "Allowed", isolated: "Isolated", public_test: "Disposable repository test", stopped: "Kodi is stopped", inactive: "Exited · no active connection",
  }[effective] ?? "Unavailable";
  networkStatus.textContent = `Saved policy: ${savedMode} · Current: ${effectiveMode}`;
}

function updateSampleSetup() {
  sampleSetup.disabled = busy || !sampleCanSetup || Boolean(sampleChoice.selectedOptions[0]?.disabled);
}

async function refresh() {
  const request = ++refreshIssued;
  const response = await fetch(base, {cache: "no-store"});
  if (response.status === 401) {
    if (request < refreshRendered) return;
    refreshRendered = request;
    sampleCanSetup = false;
    updateSampleSetup();
    ready = false;
    if (watching) stopWatching();
    updateViewerControls();
    statusLine.textContent = "Sign in to check Kodi.";
    viewStatus.textContent = "Sign in to view Kodi.";
    return;
  }
  const data = await response.json();
  if (request < refreshRendered) return;
  refreshRendered = request;
  if (!response.ok) {
    if (data.code === "managed_busy") {
      if (!watching) statusLine.textContent = "Waiting for Kodi Lab to finish another operation…";
    } else {
      ready = false;
      if (watching) stopWatching();
      statusLine.textContent = "Could not check Kodi status.";
      viewStatus.textContent = "Could not check whether the screen is available.";
      updateViewerControls();
    }
    return;
  }
  const {state, owner, operation, profile_version, public_repository_test, retired} = data.profile;
  renderNetwork(data.profile);
  const sample = data.profile.sample_library;
  const profile = data.profile.sample_setup_profile;
  const identity = `${state}:${sample?.pack ?? ""}:${sample?.state ?? ""}:${profile ?? ""}:${operation?.id ?? ""}`;
  if (identity !== sampleIdentity) sampleFeedback.textContent = "";
  sampleIdentity = identity;
  if (samplePack !== sample?.pack || sampleProfile !== profile) {
    samplePack = sample?.pack;
    sampleProfile = profile;
    sampleChoice.querySelector("[data-current-sample]")?.remove();
    if (samplePack && ![...sampleChoice.options].some(option => option.value === samplePack)) {
      const current = new Option(samplePack, samplePack);
      current.dataset.currentSample = "";
      current.disabled = true;
      sampleChoice.add(current);
    }
    sampleChoice.value = samplePack ?? "none";
  }
  const label = [...sampleChoice.options].find(option => option.value === samplePack)?.text ?? samplePack;
  const libraryStatus = ({
    unavailable: "The selected library could not be verified.",
    mount_unconfirmed: "The media mount could not be verified.",
    selected: "Library available · Selected for next Start",
    mounted: "Library available · Media mounted",
  })[sample?.state] ?? "No sample library selected.";
  sampleLibrary.textContent = label ? `${label} · ${libraryStatus}` : libraryStatus;
  sampleCanSetup = state === "stopped" && Boolean(sampleProfile) && (!owner || owner === "admin");
  updateSampleSetup();
  sampleCheck.disabled = busy || state !== "ready" || sample?.state !== "mounted";

  ready = state === "ready";
  if (!ready && watching) stopWatching();
  const recoveryPending = operation?.state === "pending"
    && (operation.generation || "omega") === panel.dataset.managedKodi;
  const preservesProfile = data.profile.abnormal_exit_recovery
    || (recoveryPending && operation.event === "abnormal_exit_recorded");
  recover.hidden = !recoveryPending && !preservesProfile;
  recover.textContent = preservesProfile ? "Recover working profile" : "Recover";
  if (!watching) {
    viewStatus.textContent = ({
      ready: "View opens Kodi in passive mode.",
      unprepared: "Prepare a working profile, then start Kodi to enable viewing.",
      stopped: "Start Kodi to enable viewing and input.",
      starting: "Viewing will be available when Kodi and its Bridge are ready.",
      stopping: "Kodi is stopping.",
      retired: "Review runtime retirement to re-enable viewing.",
      running_unconfirmed: "Kodi is running. Native Kodi and Bridge readiness could not be verified.",
      exited_unconfirmed: "Kodi exited unexpectedly. Review recovery before starting it again.",
    })[state] ?? "Screen availability could not be verified.";
  }
  updateViewerControls();
  releaseOwner.hidden = owner !== "admin" || data.profile.view_control || public_repository_test;
  const phase = {
    unprepared: "Working profile not prepared",
    stopped: "Stopped",
    ready: "Running · Ready",
    starting: "Starting",
    stopping: "Stopping",
    retired: "Runtime retired",
    running_unconfirmed: "Running · Readiness unconfirmed",
    exited_unconfirmed: "Exited · Shutdown unconfirmed",
  }[state] ?? "Kodi state unavailable";
  let summary = `${phase} · Owner: ${owner === "admin" ? "Administrator" : owner ? "Agent" : "None"}`;
  if (data.profile.recovery_required) {
    summary += recoveryPending ? " · Recovery required" : " · Another managed version requires recovery";
  }
  if (retired) summary += " · Review retirement to re-enable this runtime.";
  if (profile_version) summary += ` · Working profile: Kodi ${profile_version}`;
  if (public_repository_test) summary += " · Disposable public repository test";
  if (statusLine.textContent !== summary) statusLine.textContent = summary;
  if (data.snapshot_capacity) {
    const {used, capacity, remaining} = data.snapshot_capacity;
    const summary = `${used} of ${capacity} snapshot slots used · ${remaining} remaining`;
    if (snapshotCapacity.textContent !== summary) snapshotCapacity.textContent = summary;
  }
  if (Array.isArray(data.snapshots)) {
    const selected = saved.value;
    const names = data.snapshots.map(({name}) => name);
    const values = names.length ? names : [""];
    if (
      saved.options.length !== values.length ||
      values.some((name, index) => saved.options[index].value !== name)
    ) {
      saved.replaceChildren(...values.map(name => new Option(name || "No saved snapshots", name)));
      if (names.includes(selected)) saved.value = selected;
    }
    saved.disabled = !names.length;
    for (const action of snapshotActions) action.disabled = saved.disabled;
  } else if (data.snapshot_unavailable) {
    saved.replaceChildren(new Option("Snapshot list unavailable", ""));
    saved.disabled = true;
    for (const action of snapshotActions) action.disabled = true;
    snapshotCapacity.textContent = "Snapshot inventory could not be verified.";
  }
  return true;
}

async function apply(button) {
  const operation = button.dataset.action;
  const args = {};
  const display = document.querySelector("#managed-start-display");
  if (operation === "managed_start" && display) args.display = display.value;
  if (operation === "managed_network_access") args.enabled = String(networkAccess.checked);
  if (operation === "managed_navigate") args.action = button.dataset.key;
  if (operation === "snapshot_save") args.name = document.querySelector("#managed-snapshot-name").value.trim();
  if (operation === "snapshot_load" || operation === "snapshot_delete") args.name = saved.value;
  if ("name" in args && !args.name) {
    feedback.textContent = "Choose or enter a snapshot name.";
    return;
  }
  const confirms = {
    managed_reset: "Replace the working profile with a clean profile?",
    snapshot_load: `Replace the working profile with “${args.name}”?`,
    snapshot_delete: `Delete the snapshot “${args.name}”?`,
  };
  if (confirms[operation] && !window.confirm(confirms[operation])) return;
  busy = true;
  button.disabled = true;
  if (operation === "managed_network_access") networkAccess.disabled = true;
  try {
    const response = await fetch(`${base}/actions`, {
      method: "POST",
      headers: {"Content-Type": "application/json", "X-Kodi-Lab-CSRF": panel.dataset.csrf},
      body: JSON.stringify({operation, arguments: args}),
    });
    const body = await response.json();
    const errors = {
      managed_display_stop_required: "Stop Kodi before changing its display.",
      managed_display_unsupported: "HD is unavailable for this runtime image.",
      managed_profile_not_prepared: "Select Prepare profile for this version before starting Kodi.",
      snapshot_identity_mismatch: "This snapshot requires its original runtime image and verified archive.",
      managed_runtime_retired: "Review runtime retirement to re-enable this runtime.",
      managed_network_policy_invalid: "Save the network setting again before starting Kodi.",
      managed_network_change_unavailable: "Kodi Lab could not safely replace the stopped runtime’s bridge. Check the managed network and retry.",
      unclean_native_exit: "Kodi exited abnormally. Use Recover working profile when available.",
      disk_headroom: "There is too little free space for this operation. Open Storage & Maintenance for details.",
      disk_headroom_unavailable: "Kodi Lab could not verify available space. Open Storage & Maintenance for details.",
    };
    const errorText = body.message ?? errors[body.code] ?? (body.code || "Kodi action failed.").replaceAll("_", " ");
    if (response.ok && operation === "managed_network_access") networkSettingEdited = false;
    const result = body.result;
    let success = "Done.";
    if (operation === "managed_network_access") success = "Network setting saved for the next Start.";
    if (operation === "managed_release") success = "Managed ownership released.";
    if (result?.state === "profile_preserved") {
      success = `Working profile preserved. Kodi exit code ${result.native_exit_code}. Receipt ${result.recovery_receipt}. Select Start to resume.`;
    }
    feedback.textContent = response.ok ? success : errorText;

    await refresh();
  } catch {
    feedback.textContent = "Kodi action outcome is unconfirmed.";
  } finally {
    busy = false;
    button.disabled = (operation === "snapshot_load" || operation === "snapshot_delete") && saved.disabled;
    if (operation === "managed_network_access") networkAccess.disabled = false;
  }
}

async function sampleAction(setup) {
  if (busy) return;
  busy = true;
  sampleSetup.disabled = true;
  sampleCheck.disabled = true;
  sampleFeedback.textContent = setup ? "Preparing the selected library…" : "Checking Kodi…";
  let message = "";
  const checkedIdentity = sampleIdentity;
  try {
    const options = setup ? {
      method: "POST",
      headers: {"Content-Type": "application/json", "X-Kodi-Lab-CSRF": panel.dataset.csrf},
      body: JSON.stringify({pack: sampleChoice.value, profile: sampleProfile}),
    } : {cache: "no-store"};
    const response = await fetch(base + "/sample-library", options);
    const data = await response.json();
    if (!response.ok) {
      message = ({
        sample_pack_profile_reset_required: "Save any profile you want to keep, then use Reset before switching libraries.",
        sample_pack_working_profile_changed: "The working profile changed. Review it before choosing a library.",
        sample_pack_storage_limit: "There is too little free space to generate this library.",
        sample_pack_identity_mismatch: "A different pack uses this library name. Review the stored pack.",
        sample_pack_generation_failed: "Kodi Lab could not generate this library. Verify storage and retry.",
        sample_pack_managed_owner: "Release the current managed owner before selecting a library.",
        operation_outcome_unconfirmed: "Check the working profile before retrying this operation.",
      })[data.code] ?? "Library setup or verification failed.";
    } else if (setup) {
      message = data.result.state === "none"
        ? "No sample library selected."
        : "Library available. Start Kodi and follow the native setup steps.";
    } else {
      const result = data.result;
      const population = ({
        populated: `Library populated · ${result.observed} sample videos`,
        incomplete: `Library incomplete · ${result.observed} of ${result.expected} sample videos`,
        mismatch: "Sample videos were found, but some provider identities did not match. Review the source settings.",
        scanning: "Kodi is scanning. Check again when it finishes.",
      })[result.population] ?? "Start Kodi with the selected media before checking.";
      const art = ({
        representative_cached: "Representative artwork is cached",
        incomplete: "Some representative artwork is missing",
        not_cached: "Browse the movie and episode views to load artwork",
        unconfirmed: "Artwork cache verification is unavailable",
        optional: "Artwork is optional for the offline test library",
      })[result.artwork];
      message = art ? `${population} · ${art}` : population;
    }
  } catch {
    message = "Library setup or verification outcome is unconfirmed.";
  } finally {
    busy = false;
    const refreshed = await refresh().catch(() => false);
    if (setup || (refreshed && ready && sampleIdentity === checkedIdentity)) {
      sampleFeedback.textContent = message;
    }
  }
}

sampleSetup.addEventListener("click", () => { void sampleAction(true); });
sampleChoice.addEventListener("change", updateSampleSetup);
sampleCheck.addEventListener("click", () => { void sampleAction(false); });
panel.addEventListener("click", event => {
  const button = event.target.closest("button[data-action]");
  if (button && !busy) void apply(button);
});
networkAccess.addEventListener("change", () => { networkSettingEdited = true; });
view.addEventListener("click", () => {
  if (!watching && !ready) return;
  if (watching) {
    stopWatching();
    viewStatus.textContent = "View opens Kodi in passive mode.";
  } else {
    watching = true;
    view.textContent = "Close View";
    connect();
  }
});
takeControl.addEventListener("click", () => {
  if (!ready || control) return;
  watching = true;
  view.textContent = "Close View";
  disconnect();
  const handoff = sequence;
  window.setTimeout(() => { if (sequence === handoff && watching) connect(true); }, 600);
});
releaseControl.addEventListener("click", () => {
  if (!control) return;
  disconnect();
  const handoff = sequence;
  window.setTimeout(() => { if (sequence === handoff && watching) connect(); }, 600);
});
window.addEventListener("pagehide", () => {
  stopWatching();
  viewStatus.textContent = "";
});
void refresh().then(() => {
  if (ready && !watching && new URLSearchParams(window.location.search).get("watch") === "passive") {
    view.click();
  }
}).catch(() => { statusLine.textContent = "Kodi state unavailable."; });
window.setInterval(() => { if (!busy && !watching) void refresh().catch(() => {}); }, 4500);
