# Web 設定儲存執行與交付清單

## 啟動

- [x] 核對最新 PRD、design.md、plan.md、本清單與使用者的實作核准。只操作 `12-25-validate-env-before-save`，保留其他任務文件。
- [x] 依工作分支指引重新核對工作區。前一項修正在 `fix/download-outcome`，規劃時尚未合併。預計以包含前一項的分支為基底，記錄正確基底後建立 `fix/validate-env-before-save`，不在規劃階段切換或合併分支。
- [x] 核對分支紀錄，執行 `python3 .trellis/scripts/task.py validate .trellis/tasks/12-25-validate-env-before-save`。通過才用 `task.py start` 啟動並複查 task.py current、status、branch 與 base_branch。

## 隔離副本

在專案根目錄以 Bash 執行。每次先同步程式與測試，僅掛載暫存副本，不讀取原始工作區的設定或下載資料。plan.md 的 Python 命令前加 `run_env_check`。

```bash
review_dir="$(mktemp -d /tmp/validate-env.XXXXXX)"
run_env_check() {
    cp -- *.py pytest.ini "$review_dir/" || return 1
    cp -R -- tests website_actions web_static "$review_dir/" || return 1
    docker run --rm -i --pull never --network none -u "$(id -u):$(id -g)" \
        -e HOME=/app -v "$review_dir:/app" -w /app manga_downloader-python:latest "$@"
}
```

## 實作及檢查

- [x] 由 trellis-implement 依 Superpowers test-driven-development 執行 plan.md。先留存 R1、R2 的 RED，再實作最小變更、確認 GREEN 後整理。非預期失敗先用 systematic-debugging。
- [x] 執行 R3 至 R5 的回歸驗證與相關測試。確認驗證失敗時檔案與行程均未改動，舊設定仍可載入。測試不得啟動真實瀏覽器或輸出機密。
- [x] 使用 requesting-code-review 複核完整差異。若有發現，用 receiving-code-review 查證再修正並重跑相關檢查。
- [x] 派送最後一次完整 trellis-check。檢查 `run_env_check python -m pytest tests/ -q -rs`、`run_env_check python -m compileall -q config.py env_store.py web_app.py tests`、`git diff --check` 及任何新檔。專案未指定獨立 lint 或型別檢查命令。

## 交付與回復

- [x] 對最終差異執行一次 check-report，再以 verification-before-completion 重跑最終驗證，將驗收、RED、審查、結果和風險記入 delivery.md。
- [x] 已同步設定讀寫規範並取得 3.4 提交與封存核准。GitHub #5 保持開啟。
- [ ] 若出現設定相容性回歸，先暫停交付。回復本次設定解析、合併、Web 呼叫與測試變更，保留使用者設定和前一項下載修正。
