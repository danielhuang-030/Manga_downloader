# 保護 Docker 建置資料與 Web 預設監聽範圍

來源為[專案審查第 4 項](../12-25-full-project-review/review.md)與 [GitHub #5](https://github.com/danielhuang-030/Manga_downloader/issues/5)。MVP 設計已核准，待實作計畫審查。

## 已確認現況

- Dockerfile 使用 `COPY . /app`，兩個服務都以根目錄建置，尚無 `.dockerignore`。本機設定、下載、除錯資料及 Git 歷史可能隨建置進入映像，未確認有外洩。
- Compose 的 Web 主機埠預設 8765，未指定主機 IP。容器內 Uvicorn 監聽 `0.0.0.0:8765`。直接使用 `run_web_ui.py` 則只監聽本機。Web 沒有使用者驗證。
- `scripts/compose.sh` 使用 `--env-file compose.env`。隔離副本解析確認可由 shell 設定 `MANGA_WEB_PORT=9000`，容器埠仍為 8765。兩個服務在執行時均掛載專案目錄。

## MVP 驗收條件

- [ ] 以假資料驗證建置排除私人設定、暫存設定、下載、除錯檔、快取和 Git 歷史。僅允許兩份套件清單進入映像，含 Cookie 的 main.py 僅由執行時掛載提供。
- [ ] Compose Web 預設讓整個區網的裝置連入，保留容器內監聽與主機自訂埠。發布至所有 IPv4 介面並不限制來源，文件需說明透過防火牆限制可信任區網，避免公網暴露。直接執行 run_web_ui.py 維持原行為。
- [ ] 保留原有 Compose 的測試、CLI 與 Web 啟動方式。同步更新中英文 README。使用隔離資料確認，不讀真實 Cookie、不部署對外服務。

## 已確認需求

使用者已指定對全部區網開放，取代原先預設僅限本機的提案。本輪不新增帳號系統。映像只打包執行環境，兩個 Compose 服務均於執行時掛載專案，不要求映像獨立執行應用程式。已核對兩份 requirements 清單均無本機原始碼相依。
