# 執行與交付清單

## 啟動前

- [x] 確認 PRD、design.md、plan.md 和本清單經使用者審閱，取得最新規劃摘要之後的實作核准。
- [x] 依工作分支指引核對主工作區、父任務、基底及目標分支。目前父任務在 `feat/full-project-review`，子任務預設基底為 `master`。以父分支作為整合目標時，先明確記錄子任務基底，再建立獨立修正分支。保留父任務與其他子任務的未追蹤文件。
- [x] 執行 `python3 .trellis/scripts/task.py validate .trellis/tasks/12-25-download-outcome`，核對分支後才執行 `task.py start`，核對 current 與 task.json。

## 隔離驗證

在專案根目錄建立僅含測試所需程式的暫存副本。每輪在同一 shell 重新同步修改，含新增測試。以下函式不掛載原始專案，使用本機既有測試映像。

```bash
review_dir="$(mktemp -d /tmp/download-outcome.XXXXXX)"
run_outcome_check() {
    cp -- *.py pytest.ini "$review_dir/" || return 1
    cp -R -- website_actions tests web_static "$review_dir/" || return 1
    docker run --rm -i --pull never --network none -u "$(id -u):$(id -g)" \
        -e HOME=/app -v "$review_dir:/app" -w /app manga_downloader-python:latest "$@"
}
```

plan.md 的 `python` 命令以 `run_outcome_check python` 執行，含 CLI 驗證的標準輸入。主機上的 Git 指令直接在原工作區執行。

## 實作與複核

- [x] 由 trellis-implement 依 Superpowers test-driven-development 執行 plan.md 第 1 至 3 項。每項留存 RED 的命令、失敗原因與 GREEN 結果，綠燈後才整理。遇非預期失敗先用 systematic-debugging 找原因。
- [x] 執行 `run_outcome_check python -m pytest -q tests/test_download_outcome.py tests/test_downloader_cancel.py tests/test_web_app.py tests/test_download_runner.py` 及計畫中的兩條 CLI 路徑驗證。核對 R1 至 R4，特別是失敗時已完成頁面仍在、通知前已釋放工作。
- [x] 使用 requesting-code-review 審閱完整差異，若有發現則先依 receiving-code-review 查證，再修正並重跑相關檢查。
- [x] 完成最後一次全範圍 trellis-check。執行 `run_outcome_check python -m pytest tests/ -q -rs`、`run_outcome_check python -m compileall -q downloader.py web_app.py tests` 及 `git diff --check`，另核對未追蹤新檔。專案未指定獨立 lint 或靜態型別檢查工具。

## 收尾與回復

- [x] 對最終差異執行一次 check-report，再依 verification-before-completion 重新驗證，將證據與剩餘風險寫入 delivery.md。
- [x] 已更新錯誤處理規範，提交清單已獲核准，依序提交與封存。GitHub #5 另有三項子任務，不在本次關閉。
- [ ] 若有回歸，先暫停交付，按 design.md 一併回復下載器與 Web 本次變更，重驗原先測試。不得刪除既有下載、設定或其他任務資料。
