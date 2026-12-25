# Docker 交付與影響檢查

## 直接影響
.dockerignore 與 Dockerfile 只允許兩份套件清單。docker-compose.yml 將未指定的主機 IP 明訂為 0.0.0.0，保留全區網 IPv4 存取與自訂埠。兩份 README 同步掛載、範例及無驗證風險。依使用者決定未採用原建議的本機限制。

## 間接影響與相容性
CLI、Web 與測試由兩個服務掛載原始碼，UID/GID、HOME、容器埠不變。直接 docker run 需掛載程式碼。未改 Python、API、工作流程、hooks、模板或資料格式，不需遷移。可重建映像，回復舊版限乾淨副本以免打包私人資料。

## 驗證證據
- plan.md 的 check_context 原有 15 個檔案含假 .env 與 main.py，check_copy 因 COPY . /app 失敗。修改後兩者皆通過。check_ports 原缺 host_ip，明訂後 8765 和 9000 均通過，核對容器 8765 和兩項掛載。文件同步無獨立行為。
- 唯讀審查及最終 trellis-check 無需修正，docker build --check 通過。最終差異已核對 README、Compose、腳本與建置檔。
- 隔離副本 docker build --iidfile 建置及重建成功。假 .git 導致 BuildKit 無法取得提交資訊的警告。Python 3.12.13、Chrome 159.0.8154.112。未掛載時 /app 僅 requirements-dev.txt 和 requirements.txt。掛載乾淨副本後斷網匯入 main、main_env、web_app 成功。新映像 python -m pytest tests/ -q -rs 為 94 passed，git diff --check 通過。

## 殘留風險
公網可連入時風險高，須使用適用於 Docker 發布埠的防火牆。未變更防火牆、未對外啟動或跨裝置測試，不保證 IPv6 發布。未讀取真實設定或執行站點下載。既有映像及快取未移除，可能仍有舊資料。執行中掛載仍可讀寫設定。

## 規範
更新 backend/directory-structure.md 的建置與掛載界線、主機埠替換及驗證方式。
