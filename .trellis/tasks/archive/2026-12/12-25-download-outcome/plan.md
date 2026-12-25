# 下載結果與清理實作計畫

> **執行者** 依 sp-flow 的 Codex 派工規則執行，採 Superpowers subagent-driven-development 的逐項驗收方式。使用 `- [ ]` 追蹤進度。

**目標** 任何一本失敗都停止整批，使用者看到結束通知時即可重試。

**架構** 下載器集中管理例外、瀏覽器清理與結果。Web 執行緒先暫存結束事件，釋放舊工作後才送進該工作的 SSE 佇列。

**技術** Python 3.12、Selenium、FastAPI、pytest、TestClient、unittest.mock。

## 共通限制

- 只改 `downloader.py`、`web_app.py` 與下列測試。保留兩個 CLI、`download_runner.py`、`progress_support.py` 和網頁目前的呼叫方式。
- 在不含真實設定及下載資料的副本內執行命令。每次同步本項改動後重跑。使用假驅動、暫存目錄與同步事件，不連外。
- 每一項先只加該項測試，保存預期失敗，再改產品程式。通過後才整理。提交統一留到 sp-flow 3.4 核准後。

---

## 1. 下載失敗即停止，清理後通知（R1、R2、R3）

新增 `tests/test_download_outcome.py`。修改 `downloader.py:269-340,383-455`。保留 `Downloader.download(self)` 成功和取消時的正常返回，失敗時拋出例外。

- [x] 加入以下測試。兩種模式各有兩冊，第一頁成功、第二頁讀取失敗。

```python
import threading
from unittest.mock import Mock
import pytest
import downloader
from downloader import Downloader

@pytest.mark.parametrize("viewer", [True, False])
@pytest.mark.parametrize("outcome", ["error", "success", "cancel", "prepare"])
def test_batch_outcome(tmp_path, monkeypatch, viewer, outcome):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(downloader, "time", Mock())
    driver = Mock(title="book", page_source="test")
    monkeypatch.setattr(Downloader, "get_driver", lambda self: setattr(self, "driver", driver))
    trace = []
    driver.quit.side_effect = lambda: trace.append("quit")
    stop = threading.Event()
    d = Downloader(["one", "two"], "x=y", ["book", "other"], (800, 600),
                   viewer_ids=["1", "2"] if viewer else None,
                   progress_reporter=lambda ev: trace.append(ev["type"]), cancel_event=stop)
    d.check_implementation = Mock()
    d.login = Mock()
    a = d.actions_class = Mock()
    a.get_sum_page_count.return_value = 2
    a.get_now_page.return_value = 2
    a.get_imgdata.return_value = b"page"
    if outcome == "error":
        a.get_imgdata.side_effect = [b"first", TimeoutError("page")]
    if outcome == "prepare":
        a.before_download.side_effect = TimeoutError("prepare")
    if outcome == "cancel":
        stop.set()
    if outcome in ("error", "prepare"):
        with pytest.raises(TimeoutError):
            d.download()
        d.check_implementation.assert_called_once()
        if outcome == "error":
            folder = tmp_path / "downloads" / "book" if viewer else tmp_path / "book"
            assert (folder / "000.png").read_bytes() == b"first"
    else:
        d.download()
    driver.quit.assert_called_once_with()
    expected = {"cancel": "run_cancelled", "success": "run_finished"}.get(outcome, "run_error")
    assert trace[-2:] == ["quit", expected]
    assert [x for x in trace if x in ("run_finished", "run_error", "run_cancelled")] == [expected]
```

- [x] 執行 `python -m pytest -q tests/test_download_outcome.py -k batch`。預期頁面錯誤未拋出，初始化失敗沒呼叫 quit，正常與取消順序顛倒。
- [x] 把現有兩段批次迴圈移入 `_download_batch(self)`，保留開始、書籍、頁面進度，移除迴圈內的結束通知與清理。數量不符改拋 `ValueError`。頁面例外處理保留原除錯輸出，以各自的 try/except 記錄寫入錯誤，最後用裸 `raise` 保留原例外。集中管理下載結果，核心結構如下。

```python
def download(self):
    try:
        try:
            self._download_batch()
        except BaseException:
            self._quit_after_failure()
            raise
        else:
            self.driver.quit()
    except DownloadCancelled:
        emit_progress(self._progress_reporter, {"type": "run_cancelled", "ok": False})
    except Exception as err:
        emit_progress(self._progress_reporter, {"type": "run_error", "message": str(err)[:500]})
        raise
    else:
        emit_progress(self._progress_reporter, {"type": "run_finished", "ok": True})

def _quit_after_failure(self):
    driver = getattr(self, "driver", None)
    if driver is not None:
        try:
            driver.quit()
        except Exception:
            logging.warning("清理瀏覽器失敗，保留原本的下載結果")
```

- [x] 重跑本項命令，確認八個組合通過。整理重複的清理邏輯，確認例外訊息不含設定值或 Cookie。保留取消專用處理，不把取消寫入除錯檔。

## 2. 建構期間已取得的驅動也要清理（R3）

修改 `tests/test_download_outcome.py` 與 `downloader.py:158,211-243`。建構失敗時呼叫端尚未取得 Downloader，無法交給 download 收尾。

- [x] 新增初始化失敗測試，使用第一項所引入的 Mock 與 pytest。

```python
def test_setup_failure_releases_driver(monkeypatch):
    driver = Mock()
    def fail_setup(self):
        self.driver = driver
        raise RuntimeError("setup")
    monkeypatch.setattr(Downloader, "get_driver", fail_setup)
    with pytest.raises(RuntimeError, match="setup"):
        Downloader(["one"], "x=y", ["book"], (800, 600))
    driver.quit.assert_called_once_with()
```

- [x] 執行 `python -m pytest -q tests/test_download_outcome.py -k setup_failure`，預期 quit 呼叫次數為 0。
- [x] 在建構子原呼叫位置包住初始化，重用第一項只在失敗時使用的清理函式。

```python
try:
    self.init_function()
except BaseException:
    self._quit_after_failure()
    raise
```

- [x] 執行 `python -m pytest -q tests/test_download_outcome.py tests/test_downloader_cancel.py`，確認初始化錯誤原樣拋出、只清理一次。整理後重跑。

## 3. Web 釋放工作後才發出唯一結果（R2、R4）

修改 `tests/test_web_app.py` 和 `web_app.py:84-131`。保持 `run_download_from_dotenv(dotenv_path, progress_reporter, cancel_event)` 的參數與現有 API 不變。

- [x] 在既有測試檔利用 `_write_minimal_env`、TestClient 和兩個 Event 控制時序。用佇列檢查重複結果，避免 SSE 在第一個結果就關閉而掩蓋第二筆。

```python
def test_terminal_after_release(tmp_path, monkeypatch):
    import web_app
    monkeypatch.setattr(web_app, "ENV_PATH", tmp_path / ".env")
    _write_minimal_env(web_app.ENV_PATH)
    ready, finish = threading.Event(), threading.Event()
    def run(path, progress_reporter, cancel_event):
        progress_reporter({"type": "run_started", "total_books": 1})
        progress_reporter({"type": "run_error", "message": "first"})
        ready.set()
        assert finish.wait(5)
        raise RuntimeError("first")
    monkeypatch.setattr("download_runner.run_download_from_dotenv", run)
    with TestClient(web_app.app) as client:
        job = client.post("/api/download/start").json()["job_id"]
        q = web_app._job_queues[job]
        try:
            assert ready.wait(3)
            assert q.get(timeout=2)["type"] == "run_started"
            premature = not q.empty()
            assert client.post("/api/download/start").status_code == 409
        finally:
            finish.set()
        response = client.get("/api/download/stream/" + job)
        events = [json.loads(s[6:]) for s in response.text.splitlines() if s.startswith("data: ")]
        assert not premature
        assert [e["type"] for e in events] == ["run_error"]
        assert events[0]["job_id"] == job and q.empty()
        assert job not in web_app._job_cancel_events
        retry = client.post("/api/download/start")
        assert retry.status_code == 200
        new_job = retry.json()["job_id"]
        assert new_job != job
        client.get("/api/download/stream/" + new_job)
```

- [x] 執行 `python -m pytest -q tests/test_web_app.py -k terminal_after_release`。預期工作尚未返回就已經排入錯誤。
- [x] 保留既有啟動鎖與取消 API。將執行緒內的 reporter 改為收下結束事件，普通進度即時傳遞。把下載入口匯入放進受保護的執行區段，避免載入失敗佔住工作。以下為 target 主體。

```python
def target():
    global _active_job_id
    terminal = None

    def reporter(ev):
        nonlocal terminal
        if ev["type"] in ("run_finished", "run_error", "run_cancelled"):
            terminal = dict(ev)
        else:
            q.put({"job_id": job_id, **ev})

    try:
        from download_runner import run_download_from_dotenv
        run_download_from_dotenv(str(ENV_PATH), progress_reporter=reporter, cancel_event=cancel_ev)
    except Exception as err:
        if terminal is None:
            terminal = {"type": "run_error", "message": str(err)[:500]}
    finally:
        with _download_lock:
            if _active_job_id == job_id:
                _active_job_id = None
            _job_cancel_events.pop(job_id, None)
        if terminal is not None:
            q.put({"job_id": job_id, **terminal})
```

- [x] 重跑本項命令與 `python -m pytest -q tests/test_web_app.py tests/test_download_runner.py`。既有停止及取消串流測試也必須通過。整理事件名稱判斷時保留相同的 SSE 結束條件。

## 整合驗證

- [x] 再跑 `python -m pytest -q tests/test_download_outcome.py tests/test_web_app.py tests/test_download_runner.py tests/test_downloader_cancel.py`，執行 implement.md 的完整回歸。
- [x] 在隔離副本以假驅動驗證兩個 CLI 的失敗退出碼。下列命令保留兩條真實下載路徑，只在取圖時觸發模擬失敗。預期兩次皆為非零且包含指定錯誤，排除匯入失敗造成的假陽性。

```bash
python - <<'PY'
import os, subprocess, sys
source = """
import runpy, sys
from unittest.mock import Mock
import downloader
from downloader import Downloader
downloader.time = Mock()
Downloader.get_driver = lambda self: setattr(self, 'driver', Mock(title='book', page_source='test'))
Downloader.login = lambda self: None
def select_site(self, url):
    self.actions_class = Mock()
    self.actions_class.get_sum_page_count.return_value = 1
    self.actions_class.get_imgdata.side_effect = RuntimeError('batch-stop-check')
Downloader.check_implementation = select_site
runpy.run_module(sys.argv[1], run_name='__main__')
"""
os.makedirs("downloads", exist_ok=True)
os.environ.update(MANGA_COOKIES="x=y", MANGA_IDS="1", MANGA_RES="800x600", MANGA_SLEEP_TIME="1")
for entry in ('main', 'main_env'):
    result = subprocess.run([sys.executable, '-c', source, entry], capture_output=True, text=True)
    assert result.returncode != 0 and 'batch-stop-check' in result.stderr, entry
PY
```

- [x] 使用 `git diff --check` 確認格式。於最終審查後依 implement.md 進行驗證及提交核准，以上步驟不自行提交。
