const panel = document.querySelector("[data-managed-kodi]");
const endpoint = "/api/managed-kodi/" + panel.dataset.managedKodi + "/recording";
const start = document.querySelector("#managed-recording-start");
const stop = document.querySelector("#managed-recording-stop");
const preset = document.querySelector("#managed-recording-preset");
const state = document.querySelector("#managed-recording-state");
const elapsed = document.querySelector("#managed-recording-elapsed");
const download = document.querySelector("#managed-recording-download");
const exportButton = document.querySelector("#managed-recording-export");
const messages = {
  managed_recording_busy: "A recording is already in progress.",
  managed_recording_artifact_limit: "Recording capacity is full. Review Storage & Maintenance.",
  managed_recording_storage_limit: "Available disk space is too low to record.",
  managed_recording_runtime_changed: "The managed Kodi runtime changed. Reconnect before recording.",
  managed_recording_authority_lost: "The recording session ended before the export was finalized.",
  managed_recording_unavailable: "The recording service is unavailable.",
  managed_recording_public_profile: "Recording is disabled during a public repository test.",
  managed_busy: "Waiting for the current Kodi operation to finish…",
  kodi_stopped: "Start Kodi to enable recording.",
};

const previousKey = "managed-recording:" + panel.dataset.managedKodi;
let observation = {};
let busy = false;
let error = "";
let observationError = "";
let ageAnchor = null;

function render() {
  const {own, active, incarnation, display} = observation;
  const hd = display === "1280x720";
  for (const option of preset.options) {
    option.hidden = option.value.startsWith("hd-") !== hd;
    option.disabled = option.hidden;
  }
  if (preset.selectedOptions[0]?.disabled) {
    preset.value = hd ? "hd-demonstration" : "development";
  }
  const recording = own && ["starting", "recording"].includes(own.state);
  start.disabled = busy || active || !incarnation;
  preset.disabled = start.disabled;
  stop.disabled = busy || !recording;
  const status = error || {
    starting: "Starting recording…",
    recording: "Recording",
    finalizing: "Finalizing recording…",
    ready: "Recording ready",
    failed: messages[own?.error] || "Recording failed.",
  }[own?.state] || observationError || (active ? "Recording in progress" : incarnation ? "Ready to record" :
    messages[observation.unavailable_reason] || "Recording readiness could not be verified.");
  if (state.textContent !== status) state.textContent = status;
  elapsed.hidden = own?.state !== "recording" || !own.started_at;
  ageAnchor = elapsed.hidden ? null : Date.parse(own.started_at);
  download.hidden = own?.state !== "ready";
  if (exportButton) {
    exportButton.hidden = download.hidden;
    exportButton.disabled = busy;
  }
  if (download.hidden) download.removeAttribute("href");
  else download.href = "/api/managed-recordings/" + own.recording + "/download";
}

function clock() {
  if (ageAnchor === null) return;
  const seconds = Math.floor(Math.max(0, Date.now() - ageAnchor) / 1000);
  elapsed.textContent = `Elapsed ${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}

async function refresh() {
  const previous = sessionStorage.getItem(previousKey);
  const path = previous ? endpoint + "?recording=" + encodeURIComponent(previous) : endpoint;
  try {
    const response = await fetch(path, {cache: "no-store"});
    const result = await response.json();
    if (response.ok) {
      observationError = "";
      observation = result;
      if (observation.own?.recording) sessionStorage.setItem(previousKey, observation.own.recording);
    } else {
      observation = {};
      observationError = response.status === 401 ? "Sign in to record or download." :
        messages[result.code] || "Recording status could not be confirmed.";
    }
  } catch {
    observation = {};
    observationError = "Recording status could not be confirmed.";
  }
  render();
  clock();
}

async function change(url, body) {
  if (busy) return;
  busy = true;
  error = "";
  render();
  try {
    const response = await fetch(url, {
      method: "POST",
      headers: {"Content-Type": "application/json", "X-Kodi-Lab-CSRF": panel.dataset.csrf},
      body: JSON.stringify(body),
    });
    if (response.ok && url.endsWith("/export")) {
      error = "Exported to the media archive.";
    } else if (!response.ok) {
      const result = await response.json();
      error = messages[result.code] || result.message || "Recording request could not be completed.";
    }
    await refresh();
  } catch {
    error = "Recording status could not be confirmed.";
  } finally {
    busy = false;
    render();
  }
}

start.addEventListener("click", () => {
  void change(endpoint, {preset: preset.value, incarnation: observation.incarnation});
});
stop.addEventListener("click", () => {
  if (observation.own) void change("/api/managed-recordings/" + observation.own.recording + "/stop", {});
});

exportButton?.addEventListener("click", () => {
  if (observation.own?.state === "ready") {
    void change(endpoint + "s/" + observation.own.recording + "/export", {});
  }
});

window.setInterval(() => {
  clock();
  if (!busy) void refresh().catch(() => {});
}, 2000);
void refresh().catch(() => {});
