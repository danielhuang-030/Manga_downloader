# Web 設定儲存前驗證實作計畫

> **執行者** 依 sp-flow 的 Codex 派工規則採用 Superpowers subagent-driven-development，使用 `- [ ]` 追蹤步驟。

**目標**　Web 驗證失敗時完整保留檔案及行程設定，讓使用者仍能用舊設定啟動下載。

**架構**　`env_store.py` 先產生待寫文字，`config.py` 在行程環境副本上驗證，`web_app.py` 依序完成驗證、原子替換和環境更新。只有一個行為變更，三層共同實現同一次儲存。

**技術**　Python 3.12、python-dotenv 1.0.1、FastAPI、pytest、TestClient。

## 共通限制

- 不新增依賴、API、欄位或格式規則。維持 `merge_write_dotenv()` 可單獨合併局部設定的用途。
- 測試使用 implement.md 的斷網副本和測試專用假資料。禁止讀取實際設定、登入站點或顯示機密。
- 先看見行為失敗再改產品。只在測試通過後整理程式碼。提交依 sp-flow 第 3.4 階段另行確認。

## 1. 驗證通過才儲存（R1、R2）

**檔案**　先修改 `tests/test_web_app.py`，再修改 `config.py`、`env_store.py` 與 `web_app.py`。保留 `PUT /api/env` 的 JSON 物件、Cookie 遮罩、400 與 200 回應。

- [x] 先只加入以下測試。使用既有 `_write_minimal_env()`、`pytest`、`TestClient`。環境隔離要涵蓋整個請求，避免先前測試留下的設定讓首次儲存意外通過。

```python
import os
from unittest.mock import patch


@pytest.fixture
def env_file(tmp_path, monkeypatch):
    import web_app

    path = tmp_path / ".env"
    monkeypatch.setattr(web_app, "ENV_PATH", path)
    with patch.dict(os.environ, {}, clear=True):
        yield path


@pytest.mark.parametrize("existing", [True, False])
def test_invalid_save_preserves_state(env_file, existing):
    import web_app

    if existing:
        _write_minimal_env(env_file)
        old = web_app.load_manga_config(str(env_file))
        original = env_file.read_bytes()
    body = {"MANGA_IDS": "2"}
    if existing:
        body["MANGA_RES"] = "bad"
    before = dict(os.environ)
    with TestClient(web_app.app) as client:
        result = client.put("/api/env", json=body)
    assert result.status_code == 400
    if existing:
        assert env_file.read_bytes() == original
    else:
        assert not env_file.exists()
    assert not env_file.with_name(".env.tmp").exists()
    assert dict(os.environ) == before
    if existing:
        assert web_app.load_manga_config(str(env_file)) == old
```

- [x] 在隔離副本執行 `python -m pytest -q tests/test_web_app.py -k invalid_save_preserves_state --tb=short`。預期已存在的檔案遭覆寫，首次設定產生無效檔案。若只因測試配置失敗，先修正測試原因。保留 RED 證據。
- [x] 在 `config.py` 引入 `Mapping`、`StringIO` 與 `dotenv_values`。把現有 `env = os.environ` 後從取得 Cookie 到回傳 MangaConfig 的整段原樣移至 `parse_manga_config(env: Mapping[str, str]) -> MangaConfig`。原載入函式保留兩條 `load_dotenv` 分支，以 `return parse_manga_config(os.environ)` 取代原解析段落。新增只解析候選文字的函式。

```python
def validated_dotenv_values(text: str) -> dict[str, str]:
    values = dotenv_values(stream=StringIO(text))
    updates = {key: value for key, value in values.items() if value is not None}
    parse_manga_config({**os.environ, **updates})
    return updates
```

- [x] 在 `env_store.py` 將原合併函式拆成兩段。前段改名 `render_merged_dotenv(path: str | Path, updates: dict[str, str], *, managed_keys: frozenset[str] | None = None) -> str`，沿用原有鍵檢查、行合併與引號邏輯，最後 `return "".join(lines)`。後段為 `replace_dotenv_text(path: str | Path, data: str) -> None`，先 `path = Path(path)`，沿用從建立暫存路徑至 chown 的原有寫入程式，移除重複組字串。保留原介面供其他呼叫端使用。

```python
def merge_write_dotenv(
    path: str | Path,
    updates: dict[str, str],
    *,
    managed_keys: frozenset[str] | None = None,
) -> None:
    data = render_merged_dotenv(path, updates, managed_keys=managed_keys)
    replace_dotenv_text(path, data)
```

- [x] 在 `web_app.py` 引入 `os` 及上述新函式，保留啟動下載使用的 `load_manga_config`。在 `api_put_env` 移除遮罩值後，以這段取代原先兩個 try 區塊。只套用從已驗證文字取得的值，不能把整個行程環境存入檔案。

```python
@app.put("/api/env")
def api_put_env(body: dict):
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Body must be a JSON object")
    str_body = {str(k): str(v) for k, v in body.items()}
    if str_body.get("MANGA_COOKIES") == "***masked***":
        del str_body["MANGA_COOKIES"]
    try:
        text = render_merged_dotenv(ENV_PATH, str_body)
        values = validated_dotenv_values(text)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    replace_dotenv_text(ENV_PATH, text)
    os.environ.update(values)
    return {"ok": True}
```

- [x] 重跑本項 RED 命令，兩個案例均須通過。再跑 `python -m pytest -q tests/test_config.py tests/test_env_store.py tests/test_web_app.py`。在綠燈後整理 import、共用解析及正體中文說明，不改 CLI 設定來源順序。

## 2. 相容性與失敗路徑驗證（R3、R4、R5）

這些是既有行為的回歸檢查，與第 1 項同一變更交付。原本即可通過者記作基準，不虛報 RED。若發現回歸，先保留失敗輸出再修正。

- [x] 在 `tests/test_web_app.py` 使用第 1 項的 `env_file`，核對局部更新、未送出的欄位、行程覆寫順序和遮罩。再以 `os.replace` 失敗確認寫入成功前沒有套用新設定。

```python
def test_valid_partial_save_preserves_cookie_and_comments(env_file):
    import web_app

    _write_minimal_env(env_file)
    with env_file.open("a", encoding="utf-8") as f:
        f.write("# keep\nEXTRA_TEST_KEY=kept\n")
    os.environ["MANGA_IDS"] = "old"
    os.environ["ONLY_IN_PROCESS"] = "local"
    with TestClient(web_app.app) as client:
        result = client.put("/api/env", json={
            "MANGA_IDS": "2,3", "MANGA_COOKIES": "***masked***", "MANGA_HEADLESS": "old",
        })
        assert result.status_code == 200 and result.json() == {"ok": True}
        assert client.get("/api/env").json()["MANGA_COOKIES"] == "***masked***"
    text = env_file.read_text(encoding="utf-8")
    assert "# keep\nEXTRA_TEST_KEY=kept" in text
    assert "MANGA_COOKIES=a=b" in text and "ONLY_IN_PROCESS" not in text
    assert os.environ["MANGA_IDS"] == "2,3"
    assert os.environ["MANGA_HEADLESS"] == "old"
    assert web_app.load_manga_config(str(env_file)).viewer_ids == ["2", "3"]


def test_replace_failure_preserves_state(env_file, monkeypatch):
    import web_app

    _write_minimal_env(env_file)
    web_app.load_manga_config(str(env_file))
    original = env_file.read_bytes()
    before = dict(os.environ)

    def fail_replace(src, dst):
        raise OSError("test write failed")

    monkeypatch.setattr("env_store.os.replace", fail_replace)
    with TestClient(web_app.app, raise_server_exceptions=False) as client:
        result = client.put("/api/env", json={"MANGA_IDS": "2"})
    assert result.status_code == 500
    assert env_file.read_bytes() == original
    assert dict(os.environ) == before
```

- [x] 跑 `python -m pytest -q tests/test_web_app.py -k 'save or replace_failure'`，確認失敗與成功路徑。跑 `python -m pytest -q tests/test_config.py tests/test_env_store.py tests/test_manga_env.py tests/test_web_app.py tests/test_download_runner.py`，覆蓋既有設定檔優先、未設定鍵、檔案擁有者與下載入口。
- [x] 依 implement.md 進行完整驗證與審查。保留測試紀錄至 delivery.md，提交前單獨取得核准。
