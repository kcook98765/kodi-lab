const home = document.querySelector("[data-essential-home]");
const base = "/api/managed-kodi/" + home.dataset.generation;
const readiness = home.querySelector("[data-readiness]");
const stateLine = home.querySelector("[data-state]");
const ownerLine = home.querySelector("[data-owner]");
const notice = home.querySelector("[data-notice]");
const noticeText = notice.querySelector("[data-notice-text]");
const noticeLink = notice.querySelector("[data-notice-link]");
const versions = new Set(["matrix", "nexus", "omega", "piers"]);
const feedback = home.querySelector("[data-feedback]");
const buttons = Array.from(home.querySelectorAll("[data-lifecycle]"));
const view = home.querySelector("[data-open-view]");
const installation = home.querySelector("[data-installation]")?.dataset.installation;
const recordingStatus = home.querySelector("[data-recording-status]");
const download = home.querySelector("[data-recording-download]");
const capture = home.querySelector("[data-capture]");
const captureStatus = home.querySelector("[data-capture-status]");
const image = home.querySelector("[data-capture-image]");
const saveImage = home.querySelector("[data-capture-save]");
let imageUrl = null;
let busy = false;
let pending = null;

const stateText = {
  unprepared: "Working profile needs preparation",
  stopped: "Stopped",
  ready: "Running · Ready",
  running_unconfirmed: "Running · Readiness unconfirmed",
  starting: "Starting",
  stopping: "Stopping",
  exited_unconfirmed: "Shutdown unconfirmed",
  retired: "Runtime retired",
};
const messages = {
  managed_owned: "Another owner controls the managed runtime.",
  managed_input_in_use: "A viewer currently controls Kodi.",
  another_managed_runtime_running: "Another Kodi version is running. Open Managed Kodi to check the running version.",
  managed_recovery_required: "Review recovery in Managed Kodi before making another change.",
  reviewed_image_required: "Review the selected runtime in Kodi Runtimes.",
  dependency_outside_approved_catalog: "A dependency needs administrator review before installation can continue.",
  package_not_approved: "Submit the exact package through the private repository workflow.",
  service_activation_consent_required: "Review and approve service activation for this exact add-on before retrying.",
  disk_headroom: "This operation needs more free space.",
  disk_headroom_unavailable: "Kodi Lab could not verify the space this operation needs.",
  managed_busy: "Waiting for another Kodi operation to finish.",
  unclean_native_exit: "Kodi exited unexpectedly. Review the working profile in Managed Kodi.",
};

function show(node, text) {
  node.hidden = !text;
  if (node.textContent !== text) node.textContent = text;
}

function render(profile, error = "") {
  const state = profile?.state;
  const running = state === "ready" || state === "running_unconfirmed";
  const hasForeignOwner = Boolean(profile?.owner && profile.owner !== "admin");
  const recovery = profile?.recovery_required || profile?.abnormal_exit_recovery
    || state === "exited_unconfirmed";
  const operation = profile?.operation;
  const active = installation && ["pending", "acquiring", "assembling", "validating"].includes(installation);
  const acquired = profile?.runtime_acquired === true;
  const reviewSetup = state === "unprepared" && !acquired && !active;
  show(stateLine, stateText[state] || error || "Kodi state could not be verified.");
  show(readiness, recovery ? "Lab needs recovery"
    : reviewSetup ? "Runtime setup needed"
      : active && state === "unprepared" ? "Runtime setup in progress"
        : state === "ready" || state === "stopped" || (state === "unprepared" && acquired)
          ? "Lab ready" : state === "starting" || state === "stopping"
            ? "Lab is changing state" : "Lab readiness unconfirmed");
  const lifecycleOwner = profile?.owner === "admin" ? "Administrator" : hasForeignOwner ? "Agent" : "None";
  show(ownerLine, profile
    ? `Lifecycle owner: ${lifecycleOwner} · Input: ${running && profile.view_control
      ? "Browser viewer" : running && hasForeignOwner ? "Agent" : "No viewer holds control"}`
    : "Input ownership could not be verified.");
  const errorCode = operation?.generation === home.dataset.generation ? operation.error : null;
  let detail = "";
  let label = "";
  let destination = "";
  if (recovery) {
    const generation = operation?.state === "pending" && versions.has(operation.generation)
      ? operation.generation : home.dataset.generation;
    detail = "Review recovery before starting again.";
    label = `Review ${generation[0].toUpperCase() + generation.slice(1)} recovery`;
    destination = "/managed-kodi?generation=" + generation;
  } else if (reviewSetup) {
    detail = "Verify this runtime before preparing a profile.";
    label = "Review Kodi Runtimes";
    destination = "/runtimes";
  } else if (profile?.retired || ["disk_headroom", "disk_headroom_unavailable"].includes(errorCode)) {
    detail = profile?.retired ? "This runtime was retired." : messages[errorCode];
    label = "Storage & Maintenance";
    destination = "/storage-maintenance";
  } else if (errorCode) {
    detail = messages[errorCode] || "The previous operation failed.";
    label = "Open Managed Kodi";
    destination = "/managed-kodi?generation=" + home.dataset.generation;
  }
  notice.hidden = !detail;
  show(noticeText, detail);
  show(noticeLink, label);
  if (destination) noticeLink.href = destination;
  else noticeLink.removeAttribute("href");
  const writable = !hasForeignOwner && !profile?.view_control && !profile?.public_repository_test;
  const allowed = {
    managed_prepare: writable && state === "unprepared" && acquired && !recovery,
    managed_start: writable && state === "stopped" && !recovery,
    // Stop remains available while recovery is required if Kodi is still running.
    managed_stop: running && (!hasForeignOwner || profile?.public_repository_test),
  };
  for (const button of buttons) {
    button.hidden = !allowed[button.dataset.lifecycle];
    button.disabled = busy;
  }
  view.hidden = state !== "ready";
  capture.hidden = state !== "ready";
}

async function checkRuntime() {
  try {
    const response = await fetch(base + "?include_snapshots=false", {cache: "no-store", signal: AbortSignal.timeout(8000)});
    const data = await response.json();
    if (response.ok && data.profile) render(data.profile);
    else render(null, messages[data.code] || "Kodi state could not be verified.");
  } catch {
    render(null, "Kodi state could not be verified.");
  }
}

async function checkRecording() {
  let previous;
  download.hidden = true;
  download.removeAttribute("href");
  try {
    previous = sessionStorage.getItem("managed-recording:" + home.dataset.generation);
  } catch {
    // The current issuer can still use the established recording endpoint.
  }
  try {
    const query = /^[0-9a-f]{32}$/.test(previous) ? "?recording=" + previous : "";
    const response = await fetch(base + "/recording" + query, {cache: "no-store"});
    if (!response.ok) {
      show(recordingStatus, "This session’s recording status could not be verified.");
      return;
    }
    const {own} = await response.json();
    if (own?.state === "ready" && /^[0-9a-f]{32}$/.test(own.recording)) {
      download.href = "/api/managed-recordings/" + own.recording + "/download";
      download.hidden = false;
      show(recordingStatus, "Recording ready. Download it from this login before it expires.");
    } else {
      const states = {starting: "Starting this session’s recording.", recording: "This session is recording.",
        finalizing: "Finalizing this session’s recording.", failed: "This session’s recording failed."};
      show(recordingStatus, states[own?.state] || "No recent downloadable recording for this session.");
    }
  } catch {
    show(recordingStatus, "This session’s recording status could not be verified.");
  }
}

let spacePending = false;
const storageBadge = home.querySelector("[data-health]");
const space = home.querySelector("[data-space]");
const spaceInstruction = home.querySelector("[data-space-instruction]");
const feedPolicy = home.querySelector("[data-feed-policy]");
const feedOutcome = home.querySelector("[data-feed-outcome]");
const heldStaging = home.querySelector("[data-held-staging]");

async function checkStorage() {
  if (spacePending || document.hidden) return;
  spacePending = true;
  try {
    const response = await fetch("/api/storage-maintenance?summary=true", {cache: "no-store", signal: AbortSignal.timeout(8000)});
    if (!response.ok) throw new Error();
    const summary = await response.json();
    storageBadge.dataset.health = summary.state;
    show(storageBadge, summary.state);
    show(space, Number.isInteger(summary.age) && summary.available !== "Unknown"
      ? `${summary.available} available on managed storage · measured ${summary.age} seconds ago${summary.stale ? " (stale)" : ""}.` : "");
    const instructions = {
      Healthy: "Ordinary development can continue. Operations check their own space needs.",
      Low: "Space is low. Check Storage & Maintenance if an operation needs more space."
        + (summary.incomplete ? " Some measurements are unavailable." : ""),
      Unknown: "Some available space could not be established. Each operation still checks the space it needs.",
    };
    show(spaceInstruction, instructions[summary.state] || instructions.Unknown);
    show(feedPolicy, typeof summary.auto_enabled === "boolean"
      ? `Automatic retirement of verified redundant private-feed copies is ${summary.auto_enabled ? "enabled" : "paused"}.` : "");
    show(feedOutcome, summary.last_cleanup
      ? `Last reported automatic feed cleanup completed ${summary.last_cleanup}.` : "");
    show(heldStaging, summary.held_staging
      ? `${summary.held_staging} staging ${summary.held_staging === 1 ? "entry is" : "entries are"} retained for review because their ownership is unconfirmed.` : "");
  } catch {
    storageBadge.dataset.health = "Unknown";
    show(storageBadge, "Unknown");
    for (const line of [space, feedPolicy, feedOutcome, heldStaging]) show(line, "");
    show(spaceInstruction, "Available space could not be checked. Each operation still checks the space it needs.");
  } finally {
    spacePending = false;
  }
}

function releaseScreenshot() {
  if (imageUrl) URL.revokeObjectURL(imageUrl);
  imageUrl = null;
  image.hidden = true;
  image.removeAttribute("src");
  saveImage.hidden = true;
  saveImage.removeAttribute("href");
}

capture.addEventListener("click", async () => {
  capture.disabled = true;
  releaseScreenshot();
  show(captureStatus, "Capturing a current screenshot…");
  try {
    const response = await fetch(base + "/screen", {cache: "no-store"});
    if (!response.ok || response.headers.get("Content-Type") !== "image/png") throw new Error();
    imageUrl = URL.createObjectURL(await response.blob());
    image.src = imageUrl;
    image.hidden = false;
    saveImage.href = imageUrl;
    saveImage.download = "kodi-screenshot.png";
    saveImage.hidden = false;
    show(captureStatus, "Current screenshot captured.");
  } catch {
    show(captureStatus, "A current screenshot could not be captured. Open Managed Kodi to check the runtime.");
  } finally {
    capture.disabled = false;
  }
});
window.addEventListener("pagehide", releaseScreenshot);

function refresh() {
  if (busy || document.hidden || pending) return;
  pending = checkRuntime().finally(() => { pending = null; });
}

for (const button of buttons) {
  button.addEventListener("click", async () => {
    if (busy) return;
    busy = true;
    for (const control of buttons) control.disabled = true;
    await pending;
    const operation = button.dataset.lifecycle;
    show(feedback, `${button.textContent.trim()} requested…`);
    try {
      const response = await fetch(base + "/actions", {
        method: "POST",
        headers: {"Content-Type": "application/json", "X-Kodi-Lab-CSRF": home.dataset.csrf},
        body: JSON.stringify({operation, arguments: {}}),
      });
      const result = await response.json();
      show(feedback, response.ok ? "Action completed." :
        messages[result.code] || "Action could not complete. Open Managed Kodi for details.");
      if (["disk_headroom", "disk_headroom_unavailable"].includes(result.code)) {
        const details = document.createElement("a");
        details.href = "/storage-maintenance";
        details.textContent = " Review available space.";
        feedback.append(details);
      }
    } catch {
      show(feedback, "The action outcome is unconfirmed. Check Managed Kodi before retrying.");
    } finally {
      busy = false;
      // Refresh only, never repeat the mutation.
      refresh();
      void checkRecording();
    }
  });
}

for (const button of home.querySelectorAll("[data-copy-prompt]")) {
  button.addEventListener("click", async () => {
    const field = button.closest("details").querySelector("textarea");
    const status = home.querySelector("[data-copy-status]");
    try {
      await navigator.clipboard.writeText(field.value);
      show(status, "Prompt copied.");
    } catch {
      field.focus();
      field.select();
      show(status, "Prompt selected. Use your browser’s Copy command.");
    }
  });
}

const attributedTime = home.querySelector("[data-agent-time]");
if (attributedTime && Date.now() - Date.parse(attributedTime.dateTime) > 24 * 60 * 60 * 1000) {
  show(home.querySelector("[data-agent-age]"), "This authentication was more than a day ago. Current activity is unknown.");
}
refresh();
void checkRecording();
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) {
    refresh();
    void checkRecording();
    void checkStorage();
  }
});
window.addEventListener("pageshow", event => {
  if (event.persisted) {
    refresh();
    void checkRecording();
    void checkStorage();
  }
});
window.setInterval(refresh, 12000);
window.setInterval(checkStorage, 45000);
