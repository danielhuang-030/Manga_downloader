# 下載錯誤與結束通知

## 適用範圍

清單模式與 Viewer 模式共用 `Downloader.download()`。首個下載失敗即停止批次，保留已完成的檔案。站點模組應把失敗傳回下載器，避免下一冊繼續執行而掩蓋錯誤。

## 呼叫入口

- `python main.py` 直接建構 `Downloader`。網址不符合任何已註冊站點時，`check_implementation()` 拋出 `NotImplementedError`。
- `python main_env.py` 和 Web 背景工作使用 `run_download_from_dotenv(dotenv_path=None, progress_reporter=None, cancel_event=None)`。新增入口時也要保留錯誤傳遞。
- Web 使用 `POST /api/download/start`、`POST /api/download/stop` 與 `GET /api/download/stream/{job_id}`。前端以第一筆結束事件關閉串流。

## 結果與清理契約

1. 單冊處理只送進度。頁面迴圈失敗時盡力寫入 `error.html`、`error.png`，除錯檔失敗要警告，不能覆蓋原始例外。Selenium 截圖可能回傳 False。除錯檔可能含個資，不要提交。確認取消時略過除錯輸出。
2. 下載器負責對已取得的驅動呼叫一次 `quit()`。建構途中失敗由建構子收尾。開始批次後由 `download()` 統一清理，完成清理嘗試後才通知。若已有下載錯誤或取消，清理失敗僅警告並保留原結果。
3. Web 立即轉送 `run_started`、`book_started`、`page_progress`，暫存結束事件。在鎖內釋放該工作與取消旗標後，才將唯一結束事件送進原工作佇列。每筆 SSE 都帶 `job_id`。若入口在送出事件前拋錯，Web 補送一次錯誤。串流讀完清除佇列。
4. 錯誤訊息上限 500 字元。不可將 Cookie、完整設定或頁面來源加入例外或進度訊息。截短字串不能遮罩機密。

## 驗證與錯誤對照

| 情境 | 下載器或 CLI | Web |
|---|---|---|
| 啟動前設定無效 | 設定載入拋出 ValueError | 啟動回 400，不建立工作 |
| 有效設定但前一批尚未清理完 | 舊批次仍在收尾 | 啟動回 409，附現有 job_id |
| 全批完成且清理成功 | 正常返回 | run_finished，ok 為 true |
| 檢查點收到停止要求 | DownloadCancelled 結束迴圈並清理 | 停止有效工作回 200，確認取消後送 run_cancelled，ok 為 false |
| 停止未知或非當前工作 | 無操作 | 回 404 |
| 列表網址與目錄數量不符、準備或取圖失敗、僅清理失敗 | 拋出例外，CLI 非零退出 | 對已建立的 Web 工作送 run_error，附 message |

## 常見情境

- 正常下載兩冊時，兩冊依序完成，使用者只收到一次成功。
- 使用者按下停止時，等待下一個合作式檢查點。停止請求成功只表示已設旗標。
- 首冊第二頁失敗時，保留第一頁，不啟動第二冊。網頁收到錯誤時，舊工作不得再阻擋重試。

## 回歸驗證

以隔離測試資料執行 `python -m pytest -q tests/test_download_outcome.py tests/test_downloader_cancel.py tests/test_web_app.py tests/test_download_runner.py`。檢查實際輸出、原始例外、清理次數、唯一結束事件及重試結果。使用同步事件暫停收尾，避免依賴固定睡眠推測事件順序。

## 常見錯誤與修正

在 `download_book()` 直接發出 `run_error` 後返回，會讓 SSE 提前關閉並讓外層繼續下一冊。應在單冊處理完除錯資訊後用 `raise` 傳遞原例外，由批次層清理與判定結果。Web 接到同一例外時，若已有錯誤事件就沿用，避免重複入列。

## Web 設定儲存失敗

### 適用介面

`PUT /api/env` 接收設定鍵的局部更新。沿用 `env_store.MANAGED_KEYS` 限制，`MANGA_COOKIES` 的遮罩字串 `***masked***` 表示保留原值。不得將行程中的其他設定或測試機密寫入檔案或紀錄。

### 驗證與寫入順序

1. 用 `render_merged_dotenv(path, updates)` 產生保留原有註解和非管理鍵的完整文字。
2. 以 `validated_dotenv_values(text)` 在記憶體中解析同一份文字。非 None 的值覆蓋環境副本，保留明確的空字串。交給與 CLI 共用的 `parse_manga_config(env)` 驗證。
3. 用 `replace_dotenv_text(path, text)` 寫入同目錄的專屬暫存檔，執行 `os.replace`，再盡力還原擁有者。Linux 下儲存後通常為 0600，跨帳號共用時須確認讀取權限。
4. 替換成功才將已解析的檔案值套用至 `os.environ`，包括 `MANGA_HEADLESS`。不得把環境副本反向存入檔案。

### 結果與回歸檢查

| 情境 | 回應 | 應驗證的狀態 |
|---|---|---|
| 局部更新有效 | 200 | 新值生效，遮罩保留 Cookie，僅來自行程的 Cookie 不寫回檔案 |
| 初次設定缺少必填值 | 400 | 不建立檔案，行程不變 |
| 新 ID 與無效解析度同時送出 | 400 | 原檔和行程均不變，可用舊設定啟動 |
| 寫入或替換發生 OSError | 500 | 不套用新行程值，盡力清除本次暫存檔並保留原始錯誤 |

不要先呼叫 `merge_write_dotenv()` 再用 `load_manga_config(path)` 驗證。前者立即寫檔，後者會先改動行程環境。儲存前應使用上述記憶體驗證流程。直接載入時仍維持無路徑的 CLI 以環境為優先、明確指定檔案時以檔案值為優先。

在隔離副本執行 `python -m pytest -q tests/test_config.py tests/test_env_store.py tests/test_web_app.py`。失敗案例須在重新載入舊設定前先檢查檔案內容與行程值，避免重新載入掩蓋污染。
