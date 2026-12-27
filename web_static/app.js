function t(key, vars) {
  return window.MangaI18n.t(key, vars);
}

function tRunStarted(n) {
  return window.MangaI18n.tRunStarted(n);
}

const messages = new Map();

function setMsg(el, key, kind, vars) {
  if (key) messages.set(el, { key, kind, vars });
  else messages.delete(el);
  el.textContent = key ? t(key, vars) : "";
  el.classList.toggle("error", kind === "error");
  el.classList.toggle("success", kind === "success");
}

let downloadTotalBooks = 1;
let downloadBookIndex = 0;
let lastProgressPercent = 0;
let lastProgressEvent = null;
let downloadUiPhase = "idle";
let downloadJobId = null;
let downloadEs = null;

function syncDownloadPrimaryButton() {
  const btn = document.getElementById("btn-start");
  const status = document.getElementById("run-status");
  status.dataset.state = downloadUiPhase === "disconnected" ? "error" : downloadUiPhase;
  status.textContent = t("run." + downloadUiPhase);
  const pending = downloadUiPhase === "starting" || downloadUiPhase === "stopping";
  const action = pending ? downloadUiPhase : downloadUiPhase === "running" ? "stop" : "start";
  btn.disabled = pending || (action === "start" && envBusy);
  btn.textContent = t("download." + action);
  btn.setAttribute("aria-busy", String(pending));
  btn.setAttribute("aria-label", btn.textContent);
}

function finishDownload(phase) {
  downloadEs?.close();
  downloadEs = null;
  downloadJobId = null;
  downloadUiPhase = phase;
  setMsg(startMsg, null);
  syncDownloadPrimaryButton();
}

function resetDownloadProgress() {
  lastProgressEvent = null;
  downloadTotalBooks = 1;
  downloadBookIndex = 0;
  lastProgressPercent = 0;
  setDownloadProgress(0, t("progress.wait"), { error: false });
}

function setDownloadProgress(percent, detail, opts) {
  const o = opts || {};
  if (percent != null && !Number.isNaN(Number(percent))) {
    lastProgressPercent = Math.max(0, Math.min(100, Math.round(Number(percent))));
  }
  const p = lastProgressPercent;
  const fill = document.getElementById("progress-fill");
  const root = document.getElementById("download-progress");
  const pctEl = document.getElementById("progress-pct");
  const lab = document.getElementById("progress-label");
  if (fill) fill.style.width = p + "%";
  if (pctEl) pctEl.textContent = p + "%";
  if (lab && detail != null) lab.textContent = detail;
  if (root) {
    root.setAttribute("aria-valuenow", String(p));
    root.setAttribute("aria-valuetext", p + "% — " + (detail != null ? detail : ""));
    const err = Boolean(o.error);
    root.classList.toggle("progress-meter--error", err);
    root.classList.toggle("progress-meter--active", !err && downloadUiPhase === "running" && p > 2 && p < 100);
  }
}

function overallDownloadPercent(bookIndex, page, totalPages) {
  const tb = Math.max(1, downloadTotalBooks);
  const tp = Math.max(1, Number(totalPages) || 1);
  const pg = Math.min(Math.max(Number(page) || 0, 0), tp);
  const bi = Math.max(0, Number(bookIndex) || 0);
  return Math.min(100, ((bi + pg / tp) / tb) * 100);
}

function renderProgress(data) {
  if (!data) {
    resetDownloadProgress();
    return;
  }
  const typ = data.type;
  if (typ === "run_started") {
    downloadTotalBooks = Math.max(1, parseInt(data.total_books, 10) || 1);
    downloadBookIndex = 0;
    setDownloadProgress(0, tRunStarted(downloadTotalBooks), { error: false });
    return;
  }
  if (typ === "book_started") {
    downloadBookIndex = Number(data.index);
    if (Number.isNaN(downloadBookIndex)) downloadBookIndex = 0;
    const tit = data.title ? String(data.title).slice(0, 42) : data.viewer_id ? String(data.viewer_id) : "";
    const atStart = (downloadBookIndex / Math.max(1, downloadTotalBooks)) * 100;
    const suffix = tit ? t("progress.title_sep") + tit : "";
    setDownloadProgress(
      atStart,
      t("progress.book", {
        i: downloadBookIndex + 1,
        total: downloadTotalBooks,
        suffix,
      }),
      { error: false },
    );
    return;
  }
  if (typ === "page_progress") {
    const pct = overallDownloadPercent(downloadBookIndex, data.page, data.total_pages);
    const tp = Math.max(1, Number(data.total_pages) || 1);
    const pg = Number(data.page) || 0;
    setDownloadProgress(
      pct,
      t("progress.page", { page: pg, tp, pct: Math.round(pct) }),
      { error: false },
    );
    return;
  }
  if (typ === "run_finished" && data.ok !== false) {
    setDownloadProgress(100, t("progress.done"));
  } else if (typ === "run_cancelled") {
    setDownloadProgress(undefined, t("progress.cancelled"));
  } else if (typ === "run_error" || typ === "run_finished") {
    const m = data.message ? String(data.message).slice(0, 140) : t("error.generic");
    setDownloadProgress(undefined, t("progress.error_prefix") + m, { error: true });
  } else if (typ === "disconnected") {
    setDownloadProgress(undefined, t("error.stream"), { error: true });
  }
}

function applyDownloadProgressEvent(data) {
  if (!data || typeof data !== "object") return;
  switch (data.type) {
    case "run_finished":
      finishDownload(data.ok === false ? "error" : "completed");
      break;
    case "run_cancelled":
      finishDownload("cancelled");
      break;
    case "run_error":
      finishDownload("error");
      break;
    case "run_started":
    case "book_started":
    case "page_progress":
      break;
    default:
      return;
  }
  lastProgressEvent = data;
  renderProgress(data);
}

const THEME_KEY = "manga_web_theme";
const THEME_VALUES = new Set(["light", "dark", "system"]);

function applyTheme(value) {
  const v = THEME_VALUES.has(value) ? value : "system";
  document.documentElement.dataset.theme = v;
  const sel = document.getElementById("theme-select");
  if (sel) sel.value = v;
}

function readPreference(key) {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function initTheme() {
  applyTheme(readPreference(THEME_KEY));

  const sel = document.getElementById("theme-select");
  if (!sel) return;

  sel.addEventListener("change", () => {
    const v = sel.value;
    applyTheme(v);
    try {
      localStorage.setItem(THEME_KEY, v);
    } catch {
      // 瀏覽器禁止儲存偏好時，仍套用本頁主題。
    }
  });
}

function initI18n() {
  const stored = readPreference("manga_web_lang");
  let initial = "zh-Hant";
  if (stored === "en" || stored === "zh-Hant") {
    initial = stored;
  } else {
    const nav = (navigator.language || "").toLowerCase();
    if (nav.startsWith("zh")) initial = "zh-Hant";
    else initial = "en";
  }
  window.MangaI18n.setLang(initial);
  const sel = document.getElementById("lang-select");
  if (sel) {
    sel.value = initial;
    sel.addEventListener("change", () => {
      window.MangaI18n.setLang(sel.value);
      window.MangaI18n.applyDom();
      for (const [el, { key, kind, vars }] of messages) setMsg(el, key, kind, vars);
      syncDraft();
      renderProgress(lastProgressEvent);
      syncDownloadPrimaryButton();
    });
  }
  window.MangaI18n.applyDom();
}

function detailFromErrorBody(body) {
  const d = body && body.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d)) {
    return d
      .map((item) => {
        if (item && typeof item === "object" && item.msg != null) return String(item.msg);
        return JSON.stringify(item);
      })
      .join(window.MangaI18n.getLang() === "en" ? "; " : "；");
  }
  if (d && typeof d === "object") {
    if (d.message != null) return String(d.message);
    return JSON.stringify(d);
  }
  return t("error.request_failed");
}

const form = document.getElementById("env-form");
const advanced = document.getElementById("advanced");
const envMsg = document.getElementById("env-msg");
const startMsg = document.getElementById("start-msg");
const urlEl = document.getElementById("viewer-url-paste");
const appendBtn = document.getElementById("btn-append-id");
const fields = Array.from(form.elements).filter((field) => field.name.startsWith("MANGA_"));
let savedEnv = null;
let envBusy = false;

function syncDraft() {
  const status = document.getElementById("draft-status");
  const dirty = savedEnv && fields.some((field) => field.value !== savedEnv[field.name]);
  const state = savedEnv ? (dirty ? "dirty" : "saved") : envBusy ? "loading" : "unknown";
  status.dataset.state = state;
  const label = t("draft." + state);
  if (status.textContent !== label) status.textContent = label;
}

function setEnvBusy(busy) {
  envBusy = busy;
  for (const field of fields) field.disabled = busy;
  urlEl.disabled = busy;
  appendBtn.disabled = busy;
  for (const el of form.elements) {
    if (el.type === "submit") el.disabled = busy;
  }
  syncDraft();
  syncDownloadPrimaryButton();
}

function editEnv() {
  setMsg(envMsg, null);
  syncDraft();
}

form.addEventListener("input", editEnv);
form.addEventListener("change", syncDraft);
form.addEventListener("invalid", (event) => {
  if (advanced.contains(event.target)) advanced.open = true;
}, true);

async function loadEnv() {
  const res = await fetch("/api/env");
  if (!res.ok) throw new Error(t("error.get_env", { status: res.status }));
  const data = await res.json();
  if (!data || typeof data !== "object" || Array.isArray(data)) throw new Error(t("error.request_failed"));
  savedEnv = {};
  for (const field of fields) {
    const value = data[field.name] ?? "";
    field.value = field.name === "MANGA_COOKIES" && value ? "***masked***" : value;
    savedEnv[field.name] = field.value;
  }
}

// .env 逐行讀取設定，網址比對與儲存都需使用單行清單。
function idsForApi(value) {
  if (!/[\r\n]/.test(value)) return value;
  return value.split(/[,\r\n]/).map((id) => id.trim()).filter(Boolean).join(",");
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (envBusy) return;
  const body = {};
  for (const { name, value } of fields) {
    if (!value.trim() || (name === "MANGA_COOKIES" && value === "***masked***")) continue;
    body[name] = name === "MANGA_IDS" ? idsForApi(value) : value;
  }
  const focus = document.activeElement;
  setEnvBusy(true);
  setMsg(envMsg, "msg.saving");
  let written = false;
  try {
    const res = await fetch("/api/env", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!res.ok) {
      const error = await res.json().catch(() => ({}));
      if (res.status === 400 || res.status === 422) advanced.open = true;
      throw new Error(error.detail ? detailFromErrorBody(error) : "HTTP " + res.status);
    }
    written = true;
    if (body.MANGA_COOKIES) form.elements.namedItem("MANGA_COOKIES").value = "***masked***";
    await loadEnv();
    setMsg(envMsg, "msg.saved", "success");
  } catch (err) {
    if (written) savedEnv = null;
    setMsg(envMsg, written ? "error.reload" : "error.save", "error", { reason: err.message });
  } finally {
    setEnvBusy(false);
    if (document.activeElement === document.body) focus?.focus();
  }
});

async function stopDownload() {
  const jobId = downloadJobId;
  downloadUiPhase = "stopping";
  setMsg(startMsg, "msg.stopping");
  syncDownloadPrimaryButton();
  try {
    const res = await fetch("/api/download/stop", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ job_id: jobId }),
    });
    if (res.ok || downloadJobId !== jobId || !downloadEs) return;
    setMsg(startMsg, "error.stop_failed", "error", { status: res.status });
  } catch (err) {
    // 結束事件可能比停止請求更早抵達。
    if (downloadJobId !== jobId || !downloadEs) return;
    setMsg(startMsg, "error.reason", "error", { reason: err.message });
  }
  downloadUiPhase = "running";
  syncDownloadPrimaryButton();
}

function streamFailed() {
  // 斷線時無法確認背景工作是否結束，收尾期間仍須防止重複啟動。
  if (downloadUiPhase === "stopping") {
    downloadEs?.close();
    downloadEs = null;
  } else {
    finishDownload("disconnected");
  }
  lastProgressEvent = { type: "disconnected" };
  renderProgress(lastProgressEvent);
  setMsg(startMsg, "error.stream_hint", "error");
}

function watchDownload(jobId, log) {
  const es = new EventSource("/api/download/stream/" + encodeURIComponent(jobId));
  downloadEs = es;
  es.onmessage = (ev) => {
    if (downloadEs !== es) return;
    let line;
    try {
      line = JSON.parse(ev.data);
    } catch {
      line = ev.data;
    }
    applyDownloadProgressEvent(line);
    log.append(JSON.stringify(line, null, 2) + "\n");
    log.scrollTop = log.scrollHeight;
  };
  es.onerror = () => {
    if (downloadEs === es) streamFailed();
  };
}

document.getElementById("btn-start").addEventListener("click", async () => {
  if (downloadUiPhase === "running") return stopDownload();
  if (downloadUiPhase === "stopping" || downloadUiPhase === "starting" || envBusy) return;

  downloadUiPhase = "starting";
  syncDownloadPrimaryButton();
  setMsg(startMsg, null);
  resetDownloadProgress();
  try {
    const res = await fetch("/api/download/start", { method: "POST" });
    const data = await res.json().catch(() => ({}));
    if (res.status === 409) {
      finishDownload("error");
      const id = data.detail?.job_id;
      setMsg(startMsg, id ? "msg.busy_id" : "msg.download_busy", "error", { id });
      return;
    }
    if (!res.ok || !data.job_id) {
      finishDownload("error");
      if (data.detail) {
        lastProgressEvent = { type: "run_error", message: detailFromErrorBody(data) };
        renderProgress(lastProgressEvent);
      }
      setMsg(startMsg, "error.start_failed", "error", { status: res.status });
      return;
    }
    const log = document.getElementById("log");
    log.textContent = "";
    downloadJobId = data.job_id;
    downloadUiPhase = "running";
    syncDownloadPrimaryButton();
    setMsg(startMsg, "msg.job_started", "success", { id: downloadJobId });
    watchDownload(downloadJobId, log);
  } catch (err) {
    if (downloadJobId) return streamFailed();
    finishDownload("error");
    setMsg(startMsg, "error.reason", "error", { reason: err.message });
  }
});

urlEl.addEventListener("keydown", (event) => {
  if (event.key !== "Enter" || event.isComposing) return;
  event.preventDefault();
  appendBtn.click();
});

appendBtn.addEventListener("click", async () => {
  if (envBusy) return;
  const url = urlEl.value.trim();
  if (!url || !urlEl.validity.valid) {
    setMsg(envMsg, "manga_id.invalid", "error");
    urlEl.focus();
    return;
  }
  const idsField = form.elements.namedItem("MANGA_IDS");
  const payload = {
    url,
    MANGA_IDS: idsForApi(idsField.value),
    MANGA_VIEWER_URL_TEMPLATE: form.elements.namedItem("MANGA_VIEWER_URL_TEMPLATE").value.trim(),
  };
  setEnvBusy(true);
  try {
    const res = await fetch("/api/env/manga-id-from-url", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (res.status === 400) {
      if (String(data.detail).includes("MANGA_VIEWER_URL_TEMPLATE")) advanced.open = true;
      setMsg(envMsg, "manga_id.invalid", "error");
    } else if (!res.ok) {
      setMsg(envMsg, "error.request_failed", "error");
    } else if (data.result === "appended" && typeof data.manga_ids === "string") {
      idsField.value = data.manga_ids;
      urlEl.value = "";
      setMsg(envMsg, "manga_id.appended", "success");
    } else if (data.result === "duplicate") {
      setMsg(envMsg, "manga_id.duplicate");
    } else {
      setMsg(envMsg, "error.request_failed", "error");
    }
  } catch (err) {
    setMsg(envMsg, "error.reason", "error", { reason: err.message });
  } finally {
    setEnvBusy(false);
    if (document.activeElement === document.body) urlEl.focus();
  }
});

initI18n();
initTheme();
resetDownloadProgress();
setEnvBusy(true);
loadEnv().catch((err) => {
  setMsg(envMsg, "error.reason", "error", { reason: err.message });
}).finally(() => setEnvBusy(false));
