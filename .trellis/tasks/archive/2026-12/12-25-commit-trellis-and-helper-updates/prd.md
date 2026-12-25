# 提交 Trellis 0.7.0-beta.4 與 Trellis Helper 更新

## 目標與價值（Goal）

在 GitHub（`danielhuang-030/Manga_downloader`）建立對應追蹤 Issue，並於功能分支 `chore/commit-trellis-and-helper-updates` 將目前工作目錄中升級 Trellis（`0.6.7` → `0.7.0-beta.4`）與更新 Trellis Helper 所產生的變更驗證後以單一原子 commit 提交，同時清除本機定位檔 `.trellis/trellis-home` 的版控追蹤，確保專案開發工具鏈完整一致且版控索引乾淨。

## 背景與已確認事實（Background & Confirmed Facts）

- **工作區與遠端狀態**：目前位於主工作區 `master` 分支（無額外 linked worktree），`task.json` 的 `base_branch` 為 `master`；遠端 `origin` 為 GitHub fork `git@github.com:danielhuang-030/Manga_downloader.git`。本機未安裝 `gh` CLI 且環境變數未設 `GH_TOKEN`/`GITHUB_TOKEN`，建立 GitHub Issue 時需透過本機可用 GitHub 憑證呼叫 GitHub REST API（若本機無可用憑證或 fork 未啟用 Issues 功能，則在實作階段即時回報並協助完成認證或建立）。
- **變更檔案盤點**（排除本任務目錄外，共 68 個已追蹤檔案修改與 10 個未追蹤新增項目，無任何 `Manga_downloader` 業務程式碼變更）：
  - **Trellis 核心（`0.6.7` → `0.7.0-beta.4`）**：`.trellis/.version`、`.trellis/.template-hashes.json`、`.trellis/config.yaml`、`.trellis/workflow.md`、`.gitattributes`（新增 `journal-*.md` 的 `merge=union`）、`.trellis/scripts/`（更新 `task.py`、`add_session.py`、`common/*` 並新增 `common/spec_inject.py`、`common/spec_match.py`、`common/workflow_selection.py`）、`.agents/skills/trellis-*`、`.cursor/skills/trellis-*`、`.cursor/commands/trellis-continue.md`、`.cursor/hooks/*`、`.codex/agents/trellis-*.toml`、`.codex/config.toml`、`.codex/hooks.json`、`.codex/hooks/*`（含新增 `inject-spec-context.py`、`inject-subagent-context.py`）。
  - **Trellis Helper 整合**：`AGENTS.md` 與 `.trellis/spec/guides/index.md`（更新 `sp-flow` 為 `--workflow sp-flow` 並新增 `HELPER_PLUGINS` 區塊）、`.trellis/.gitignore`（新增忽略本機定位檔 `trellis-home`）、`.trellis-helper/bin/multica-start.py` 與 `.trellis-helper/bin/.multica-start.sha256`、新增兩筆指向本機 Helper 模板的符號連結 `.trellis/spec/guides/plugins` 與 `.trellis/workflows/sp-flow.md`（與既有已入庫的 `120000` 符號連結 `.trellis/spec/guides/superpowers-trellis-integration.md` 模式一致）。
  - **跨工具耦合與索引殘留**：`.trellis/workflow.md` 同步移除了舊版 `<!-- TRELLIS_HELPER_SP_FLOW:START -->` 內嵌區塊並交由 `.trellis/workflows/sp-flow.md` 接手；此外 `.trellis/trellis-home` 先前於 `efcd0e6` 已納入版控，需透過索引移除讓 `.trellis/.gitignore` 新規則生效。

## 需求規格（Requirements）

- **R1（GitHub Issue 建立）**：於 GitHub `danielhuang-030/Manga_downloader` 建立追蹤本次 Trellis `0.7.0-beta.4` 與 Trellis Helper 更新的 Issue，取得 Issue 編號與網址。
- **R2（功能分支切換與紀錄）**：實作啟動前依 `.trellis/spec/guides/plugins/task-branch.md` 建立並切換至功能分支 `chore/commit-trellis-and-helper-updates`，並將分支名稱寫入 `task.json` 的 `branch` 欄位。
- **R3（版控索引清理）**：執行 `git rm --cached .trellis/trellis-home`，停止 Git 追蹤該本機絕對路徑定位檔，同時保留磁碟上的 `.trellis/trellis-home` 檔案。
- **R4（腳本與 Hooks 驗證）**：對更新後的 `.trellis/scripts/`、`.trellis-helper/bin/`、`.cursor/hooks/` 與 `.codex/hooks/` Python 檔案執行語法編譯檢查（`py_compile`）與基本 CLI 檢查（`get_context.py`、`task.py validate`），並確認新增可執行腳本具備正確檔案權限。
- **R5（單一原子提交）**：將上述 Trellis `0.7.0-beta.4` 升級、Trellis Helper 新增／更新檔案與符號連結，以及 `.trellis/trellis-home` 索引移除合併為單一原子 commit（例如 `chore(trellis): upgrade to 0.7.0-beta.4 and update helper integration (#<issue>)`），不夾帶本任務目錄 `.trellis/tasks/12-25-commit-trellis-and-helper-updates/`（任務封存留待收尾階段獨立提交）。

## 驗收條件（Acceptance Criteria）

- [x] GitHub `danielhuang-030/Manga_downloader` 已建立對應 Issue，且 commit 訊息與任務紀錄可對應至該 Issue 編號。
- [x] 目前工作區位於 `chore/commit-trellis-and-helper-updates` 分支，且 `task.json` 的 `branch` 為 `chore/commit-trellis-and-helper-updates`、`base_branch` 為 `master`。
- [x] 所有更新後的 `.py` 腳本與 hooks 通過 `python3 -m py_compile`，且 `get_context.py` 與 `task.py validate` 執行成功（exit code 0）。
- [x] `.trellis/trellis-home` 已自 Git 索引移除（`git ls-files .trellis/trellis-home` 為空），但本機檔案 `.trellis/trellis-home` 仍存在且被 `.trellis/.gitignore` 忽略。
- [x] Trellis `0.7.0-beta.4` 與 Trellis Helper 的所有預定變更已在單一 commit 中完成提交；提交後除本任務目錄 `.trellis/tasks/12-25-commit-trellis-and-helper-updates/` 外，`git status --short` 無其他未提交變更。

## 範圍外（Out of Scope）

- 修改任何 `Manga_downloader` 下載器、Web UI、測試或 Docker 設定。
- 修改上游 `/home/danielhuang030/projects/trellis` 模板內容。
- 在實作提交步驟自動 `git push` 或自動合併回 `master`（依 Trellis Phase 3.4 規範，推送或建立 PR 於提交完成後依使用者指示另行處理）。
