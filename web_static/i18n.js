/**
 * Web UI strings — 正體中文 / English
 * Exposes window.MangaI18n: { getLang, setLang, t, applyDom }
 */
(function (global) {
  const STORAGE_KEY = "manga_web_lang";

  const STRINGS = {
    "zh-Hant": {
      "advanced": "進階設定",
      "ph.ids": "多個 ID 請以逗號或換行分隔",
      "log.empty": "開始下載後，事件會顯示在這裡。",
      "app.title": "Manga_downloader",
      "skip.main": "跳至主要內容",
      "site.tagline": "本機漫畫下載控制台",
      "nav.lang": "介面語言",
      "nav.lang.aria": "介面語言",
      "nav.theme": "主題",
      "nav.theme.aria": "介面主題",
      "theme.light": "淺色",
      "theme.dark": "深色",
      "theme.system": "跟隨系統",
      "hint.env":
        "欄位留空會保留原設定。若不更換 Cookie，請保留遮罩。",
      "section.env": "下載清單",
      "section.download": "下載",
      "section.progress": "下載進度",
      "section.log": "執行紀錄",
      "env.cookies": "Cookie（MANGA_COOKIES）",
      "env.res": "視窗寬x高或 BookWalker auto（MANGA_RES）",
      "env.sleep": "翻頁間隔秒數（MANGA_SLEEP_TIME）",
      "env.ids": "漫畫 ID",
      "env.viewer_tpl": "Viewer 網址模板（MANGA_VIEWER_URL_TEMPLATE）",
      "env.headless": "Headless 模式（MANGA_HEADLESS）",
      "env.save": "儲存設定",
      "ph.masked": "***masked***",
      "ph.optional": "選填",
      "ph.optional_tpl": "選填，須含 {id}",
      "ph.optional_headless": "選填：new / old / 0",
      "ph.viewer_url": "貼上完整 viewer 網址",
      "paste.group.aria": "從 viewer 網址解析並附加至漫畫 ID 清單",
      "paste.title": "漫畫網址",
      "paste.hint": "選用，不影響儲存鈕",
      "paste.append": "加入 ID",
      "draft.loading": "讀取設定中…",
      "draft.unknown": "無法確認已儲存的設定",
      "draft.saved": "已儲存",
      "draft.dirty": "有未儲存的變更，下載會使用已儲存的設定。",
      "run.idle": "待命",
      "run.starting": "啟動中",
      "run.running": "下載中",
      "run.stopping": "停止中",
      "run.cancelled": "已取消",
      "run.completed": "已完成",
      "run.error": "失敗",
      "run.disconnected": "進度連線中斷",
      "download.starting": "啟動中…",
      "msg.saving": "儲存中…",
      "msg.stopping": "正在等待背景工作結束。",
      "msg.busy_id": "已有下載進行中（{id}）。",
      "error.reason": "請求失敗，{reason}",
      "error.save": "儲存失敗，{reason}",
      "error.reload": "已儲存，但無法重新讀取設定。{reason}",
      "error.stream": "進度連線中斷，無法確認下載結果。",
      "error.stream_hint": "背景工作可能仍在執行，請稍後重新整理頁面。",
      "manga_id.invalid": "無法解析 ID，請檢查完整網址與網址模板。",
      "download.start": "開始下載",
      "download.stop": "停止",
      "download.stopping": "停止中…",
      "progress.cancelled": "已停止下載",
      "error.stop_failed": "停止下載失敗（{status}）",
      "progress.subtitle": "多篇時依各書頁數加權估算整體完成度",
      "progress.aria.bar": "下載整體進度百分比",
      "progress.wait": "等待開始…",
      "log.aria": "下載事件與日誌（SSE JSON）",
      "error.request_failed": "請求失敗",
      "error.generic": "發生錯誤",
      "error.get_env": "讀取設定失敗：GET /api/env（{status}）",
      "error.start_failed": "啟動下載失敗（{status}）",
      "msg.saved": "已儲存。",
      "msg.job_started": "已啟動下載（{id}）",
      "msg.download_busy": "已有下載進行中。",
      "msg.job_id": "job_id：{id}",
      "manga_id.appended": "已加入 ID，請儲存設定後再下載。",
      "manga_id.duplicate": "清單已包含此 ID，未變更",
      "progress.run_started": "準備中…（共 {n} 本）",
      "progress.book": "第 {i} / {total} 本{suffix}",
      "progress.page": "第 {page} / {tp} 頁（整體約 {pct}%）",
      "progress.title_sep": " · ",
      "progress.done": "全部完成。",
      "progress.ended": "已結束。",
      "progress.error_prefix": "錯誤：",
    },
    en: {
      "advanced": "Advanced settings",
      "ph.ids": "Separate IDs with commas or line breaks",
      "log.empty": "Download events will appear here.",
      "app.title": "Manga_downloader",
      "skip.main": "Skip to main content",
      "site.tagline": "Local manga download console",
      "nav.lang": "Language",
      "nav.lang.aria": "Interface language",
      "nav.theme": "Theme",
      "nav.theme.aria": "Interface theme",
      "theme.light": "Light",
      "theme.dark": "Dark",
      "theme.system": "Match system",
      "hint.env":
        "Blank fields keep their saved values. Leave the cookie masked unless you want to replace it.",
      "section.env": "Download list",
      "section.download": "Download",
      "section.progress": "Download progress",
      "section.log": "Activity log",
      "env.cookies": "Cookie (MANGA_COOKIES)",
      "env.res": "Window WxH or BookWalker auto (MANGA_RES)",
      "env.sleep": "Page delay seconds (MANGA_SLEEP_TIME)",
      "env.ids": "Manga IDs",
      "env.viewer_tpl": "Viewer URL template (MANGA_VIEWER_URL_TEMPLATE)",
      "env.headless": "Headless mode (MANGA_HEADLESS)",
      "env.save": "Save settings",
      "ph.masked": "***masked***",
      "ph.optional": "Optional",
      "ph.optional_tpl": "Optional; must include {id}",
      "ph.optional_headless": "Optional: new / old / 0",
      "ph.viewer_url": "Paste full viewer URL",
      "paste.group.aria": "Parse viewer URL and append to manga ID list",
      "paste.title": "Viewer URL",
      "paste.hint": "Optional; does not affect Save",
      "paste.append": "Add ID",
      "draft.loading": "Loading settings…",
      "draft.unknown": "Could not verify saved settings",
      "draft.saved": "Saved",
      "draft.dirty": "Unsaved changes. Downloads use saved settings.",
      "run.idle": "Ready",
      "run.starting": "Starting",
      "run.running": "Downloading",
      "run.stopping": "Stopping",
      "run.cancelled": "Cancelled",
      "run.completed": "Completed",
      "run.error": "Failed",
      "run.disconnected": "Connection lost",
      "download.starting": "Starting…",
      "msg.saving": "Saving…",
      "msg.stopping": "Waiting for the background job to finish.",
      "msg.busy_id": "A download is already running ({id}).",
      "error.reason": "Request failed. {reason}",
      "error.save": "Could not save settings. {reason}",
      "error.reload": "Settings saved, but could not reload them. {reason}",
      "error.stream": "Progress connection lost. Download outcome unknown.",
      "error.stream_hint": "The download may still be running. Refresh the page later.",
      "manga_id.invalid": "Could not extract an ID. Check the full URL and the viewer URL template.",
      "download.start": "Start download",
      "download.stop": "Stop",
      "download.stopping": "Stopping…",
      "progress.cancelled": "Download stopped.",
      "error.stop_failed": "Failed to stop download ({status})",
      "progress.subtitle": "Multi-volume estimate weighted by page counts",
      "progress.aria.bar": "Overall download progress percent",
      "progress.wait": "Waiting to start…",
      "log.aria": "Download events and log (SSE JSON)",
      "error.request_failed": "Request failed",
      "error.generic": "Something went wrong",
      "error.get_env": "Failed to load settings: GET /api/env ({status})",
      "error.start_failed": "Failed to start download ({status})",
      "msg.saved": "Saved.",
      "msg.job_started": "Started job: {id}",
      "msg.download_busy": "A download is already running.",
      "msg.job_id": "job_id: {id}",
      "manga_id.appended": "ID added. Save settings before downloading.",
      "manga_id.duplicate": "List already contains this ID; unchanged",
      "progress.run_started": "Preparing… ({n} books)",
      "progress.run_started_one": "Preparing… (1 book)",
      "progress.run_started_many": "Preparing… ({n} books)",
      "progress.book": "Book {i} / {total}{suffix}",
      "progress.page": "Page {page} / {tp} (overall ~{pct}%)",
      "progress.title_sep": " — ",
      "progress.done": "All done.",
      "progress.ended": "Finished.",
      "progress.error_prefix": "Error: ",
    },
  };

  let lang = "zh-Hant";

  function normalizeLang(v) {
    return v === "en" ? "en" : "zh-Hant";
  }

  function getLang() {
    return lang;
  }

  function setLang(v) {
    lang = normalizeLang(v);
    try {
      localStorage.setItem(STORAGE_KEY, lang);
    } catch {
      /* ignore */
    }
    document.documentElement.setAttribute("lang", lang === "zh-Hant" ? "zh-Hant" : "en");
  }

  function pickTable() {
    return STRINGS[lang] || STRINGS.en;
  }

  function t(key, vars) {
    const table = pickTable();
    let s = table[key];
    if (s == null) s = STRINGS.en[key];
    if (s == null) return key;
    if (vars && typeof vars === "object") {
      Object.keys(vars).forEach(function (k) {
        s = s.split("{" + k + "}").join(String(vars[k]));
      });
    }
    return s;
  }

  function applyDom() {
    document.querySelectorAll("[data-i18n]").forEach(function (el) {
      const k = el.getAttribute("data-i18n");
      if (k) el.textContent = t(k);
    });
    document.querySelectorAll("[data-i18n-placeholder]").forEach(function (el) {
      const k = el.getAttribute("data-i18n-placeholder");
      if (k) el.setAttribute("placeholder", t(k));
    });
    document.querySelectorAll("[data-i18n-aria-label]").forEach(function (el) {
      const k = el.getAttribute("data-i18n-aria-label");
      if (k) el.setAttribute("aria-label", t(k));
    });
    document.querySelectorAll("option[data-i18n-opt]").forEach(function (opt) {
      const k = opt.getAttribute("data-i18n-opt");
      if (k) opt.textContent = t(k);
    });
    document.title = t("app.title");
  }

  function tRunStarted(n) {
    const num = Math.max(1, parseInt(n, 10) || 1);
    if (lang === "en") {
      return num === 1 ? t("progress.run_started_one") : t("progress.run_started_many", { n: num });
    }
    return t("progress.run_started", { n: num });
  }

  global.MangaI18n = {
    getLang,
    setLang,
    t,
    tRunStarted,
    applyDom,
    normalizeLang,
    STRINGS,
  };
})(typeof window !== "undefined" ? window : globalThis);
