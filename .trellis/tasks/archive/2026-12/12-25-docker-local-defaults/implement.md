# 執行清單

- [x] 主對話取得計畫核准後檢查工作區，從 fix/validate-env-before-save 建立 fix/docker-local-defaults，登記基底與分支、驗證、啟動並核對任務。
- [x] trellis-implement 依 plan.md 一至二逐項先驗證失敗再修改，記錄成功結果。僅修改 .dockerignore、Dockerfile、docker-compose.yml、README.md、README.zh-TW.md。
- [x] 執行第三項。保存假資料排除、映像檔案、兩組埠、兩個掛載、匯入及完整 pytest 結果，註明未驗證部分。
- [x] 獨立唯讀審查，核對需求、私密資料、文件和相容性。修正後重跑受影響驗證。
- [x] trellis-check 檢查最終全範圍，主對話對最終差異執行一次 check-report，重驗、撰寫 delivery.md、判斷規範更新。
- [x] 已取得提交核准，保留父任務與延後任務，無遠端操作。
