# Docker 執行環境與區網發布實作計畫

> 依 sp-flow 由主對話協調 Trellis 子代理逐項執行，核准實作後才開始。

**目標**　以最小建置內容支援原有 Compose 工作方式與全區網連線。
**架構**　建置端採白名單與明確 COPY，執行端沿用掛載。由 Compose 管理主機埠。
**技術**　Docker、Compose v2、Bash、Python 3.12、pytest。

## 共用限制

不改 Python 程式、套件版本、既有啟動腳本或主機網路。不使用真實設定。下列驗證在同一 Bash 工作階段從專案根目錄操作，以暫存副本執行，不對外啟動 Web。每次預期失敗均記錄實際原因，工具故障不算行為失敗。

### 一、建置內容

新增 .dockerignore，修改 Dockerfile。驗證使用暫存的 scratch 映像，直接檢查建置器可複製的檔案。

- [ ] 建立隔離副本及可重跑的驗證函式。

~~~bash
set -u
tmp=$(mktemp -d)
ctx="$tmp/context"
mkdir "$ctx"
git archive HEAD Dockerfile requirements.txt requirements-dev.txt docker-compose.yml scripts/compose.sh compose.env | tar -x -C "$ctx"
mkdir -p "$ctx"/{.git,downloads,__pycache__}
for f in .env .env.tmp main.py downloads/page .git/config __pycache__/cache error.html error.png debug_bookwalker_nfbr_timeout.html; do
  echo FAKE > "$ctx/$f"
done
check_context() {
  out=$(mktemp -d "$tmp/out.XXXXXX")
  printf 'FROM scratch\nCOPY . /app/\n' | docker build --network none -f - --output "type=local,dest=$out" "$ctx" || return 1
  diff -u <(printf '%s\n' requirements-dev.txt requirements.txt) <(cd "$out/app" && find . -type f -printf '%P\n' | LC_ALL=C sort)
}
check_context
~~~

- [ ] 確認差異含假 .env 和 main.py。另以以下指令確認舊 Dockerfile 的 COPY 過寬。

~~~bash
check_copy() {
  test "$(grep '^COPY ' "$ctx/Dockerfile")" = 'COPY requirements.txt requirements-dev.txt /app/'
}
check_copy
~~~

- [ ] 新增 .dockerignore 如下，將 Dockerfile 原有 COPY 行改成上方斷言中的明確清單，保留工作目錄及安裝順序。

~~~text
**
!requirements.txt
!requirements-dev.txt
~~~

- [ ] 重跑兩個驗證，預期皆成功。再從隔離目錄實際建置及檢查未掛載映像，預期 /app 僅有兩份清單。網路下載受阻時分開記錄建置限制與離線檢查結果。

~~~bash
cp .dockerignore Dockerfile "$ctx/"
check_context
check_copy
docker build --iidfile "$tmp/image" "$ctx"
docker run --rm --network none "$(cat "$tmp/image")" python -c 'import os; assert sorted(os.listdir("/app")) == ["requirements-dev.txt", "requirements.txt"]'
~~~

### 二、區網發布與文件

修改 docker-compose.yml、README.md、README.zh-TW.md。沿用第一項隔離副本。

- [ ] 建立預設及自訂埠檢查，先確認舊設定缺少明確 host_ip。舊設定已能讓區網連入，失敗僅代表未指定 IPv4 綁定。

~~~bash
check_ports() {
  (cd "$ctx" && MANGA_WEB_PORT="$1" ./scripts/compose.sh config --format json) |
  python3 -c 'import json,sys
s=json.load(sys.stdin)["services"]
w=s["web"]
p,=w["ports"]
assert p.get("host_ip")=="0.0.0.0",p
assert str(p["published"])==sys.argv[1] and p["target"]==8765
assert w["command"][-4:]==["--host","0.0.0.0","--port","8765"]
for name in ("python","web"):
    assert any(v["type"]=="bind" and v["target"]=="/app" for v in s[name]["volumes"])' "$2"
}
check_ports '' 8765
~~~

- [ ] 將 web.ports 的唯一項目改為下列映射，同步修正檔首註解。

~~~yaml
      - "0.0.0.0:${MANGA_WEB_PORT:-8765}:8765"
~~~

- [ ] 重跑下列指令，兩次均應成功。

~~~bash
cp docker-compose.yml "$ctx/"
check_ports '' 8765
check_ports 9000 9000
~~~

- [ ] 兩份 README 的 Docker 測試及 Web 段落說明需掛載程式碼、全 IPv4 發布、無驗證及防火牆限制。用 MANGA_WEB_PORT=9000 ./scripts/compose.sh up web 和 http://192.168.1.10:9000/ 示範，說明範例 IP 需替換，wrapper 使用 compose.env，移除僅改 .env 即生效的誤導。

### 三、回歸與交付

- [ ] 使用隔離的已追蹤程式副本驗證掛載，確認 CLI、Web 匯入與 pytest 全部通過。若新映像無法建置，使用本機 manga_downloader-python:latest 驗證程式，標明差異。

~~~bash
mkdir "$tmp/app"
git archive HEAD | tar -x -C "$tmp/app"
cp Dockerfile .dockerignore docker-compose.yml README.md README.zh-TW.md "$tmp/app/"
run_mounted() {
  docker run --pull never --network none --rm -u "$(id -u):$(id -g)" -e HOME=/app -v "$tmp/app:/app" -w /app "$image" "$@"
}
image=$(cat "$tmp/image")
run_mounted python -c 'import main, main_env, web_app'
run_mounted python -m pytest tests/ -q -rs
git diff --check
~~~

- [ ] 完成獨立審查與最終檢查後重驗，清理本次暫存目錄。提交前另取核准，僅納入本任務範圍，不推送。
