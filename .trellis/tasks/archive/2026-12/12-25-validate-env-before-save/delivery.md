# Web 設定儲存前驗證交付紀錄

[GitHub #5](https://github.com/danielhuang-030/Manga_downloader/issues/5) 第二項。基準 `a781b32`，分支 `fix/validate-env-before-save` 從 `fix/download-outcome` 分出，包含前一項下載結果修正。

## 驗收結果

| 需求 | 修正前 | 修正後 |
|---|---|---|
| R1 更新驗證失敗 | 錯誤解析度與新 ID 已寫入檔案和行程，接著啟動回 400 | PUT 回 400，檔案逐位元組相同，行程不變。用原設定啟動回 200 |
| R2 首次驗證失敗 | 產生無效設定檔並改動行程 | 回 400，不建立檔案，行程不變 |
| R3 局部更新 | 既有合併與遮罩行為 | 保留 Cookie、註解、非管理鍵及擁有者處理，更新 ID 和 Headless 設定 |
| R4 載入優先順序 | CLI 環境優先，明確指定檔案時檔案優先 | 保持既有順序，行程提供的 Cookie 不會被寫回設定檔 |
| R5 替換失敗 | 原檔未變，但可能留下含 Cookie 的固定暫存檔 | 模擬替換失敗回 500，原檔與行程不變，清除本次暫存檔，既有同名檔案保留 |

## 測試與審查

命令在隔離容器以 `python -m pytest -q` 執行。

- `tests/test_web_app.py -k invalid_save_preserves_state --tb=short` 先有 2 項失敗，分別確認原檔被覆寫與首次建立無效檔案。改為先驗證後寫入，2 項通過。
- 初次獨立審查未發現阻擋問題。依審查建議補上僅由行程提供 Cookie 的保留行為測試。
- 額外檢查發現 `os.replace` 失敗時留下含假 Cookie 的檔案。`tests/test_web_app.py -k replace_failure --tb=short` 加強斷言後 1 項失敗。改用同目錄專屬暫存檔並於失敗時清理後，1 項通過。補充審查確認權限差異，最終 trellis-check 未發現需修正項目。

## 最終差異影響檢查

- **直接影響**　`web_app.api_put_env` 由表單送入局部更新，經 `env_store.render_merged_dotenv` 產生完整文字，`config.validated_dotenv_values` 驗證後才交給 `replace_dotenv_text` 替換。成功後才更新行程。`load_manga_config` 與 Web 共用 `parse_manga_config`。原 `merge_write_dotenv` 仍可局部寫入，不強制驗證完整設定。
- **間接影響**　已掃描兩個 README、`web_static/app.js`、`download_runner.py` 與 `main_env.py` 的呼叫及說明。表單、下載入口、API 格式和檔案格式不變。沒有新增依賴、資料遷移、工作流程、腳本或範本變更。後端規範補充設定儲存順序。
- **相容性**　重複儲存仍按鍵合併，原子替換在同一目錄執行。Linux 驗證新檔、原 0644 及原 0600 檔案在儲存後均為 0600。預設 Compose 兩服務共用 UID。若自訂帳號不同，其他帳號可能失去讀取權限。回復程式時一併回復三個 Python 模組及測試，不覆寫實際設定。回復程式不會還原已儲存檔案的權限。

## 最終驗證

以 Git 匯出基準程式、測試與靜態資源，覆蓋四個修改檔案，在 `manga_downloader-python:latest`、Python 3.12.13、`--network none` 的副本執行。僅使用假設定，未掛載真實工作區。

- `python -m pytest -q tests/test_config.py tests/test_env_store.py tests/test_manga_env.py tests/test_web_app.py tests/test_download_runner.py` 通過 46 項。
- `python -m pytest tests/ -q -rs` 通過 94 項，無跳過。基準 89 項，新增 5 項。
- `python -m compileall -q config.py env_store.py web_app.py tests`、`git diff --check` 與 `task.py validate` 通過。專案沒有獨立 lint 或型別檢查指令。
- 額外以 TestClient 串接下載入口，僅替換實際下載器。除了錯誤解析度，還驗證無效等待秒數、缺少佔位符的網址模板及空 ID 均未污染設定。合法更新後啟動使用新 ID。模擬替換失敗後確認原始例外可追溯，重試可成功。

## 未驗證與剩餘風險

未執行外站登入、真實下載或跨帳號部署。不同 UID 的部署有讀取權限風險，應先確認檔案擁有者。作業系統拒絕刪除或行程被強制終止仍可能殘留暫存檔。本次沒有新增多使用者同時儲存的協調機制。
